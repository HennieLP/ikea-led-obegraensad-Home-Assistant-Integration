"""Data update coordinator for IKEA OBEGRÄNSAD LED Control."""
from __future__ import annotations

import asyncio
import json
import logging
import math
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_MESSAGE_CLEAR_AT,
    CONF_MESSAGE_MINUTES,
    CONF_MESSAGE_TEXT,
    DEFAULT_MESSAGE_MINUTES,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MAX_MESSAGE_MINUTES,
    MESSAGE_ID,
    MESSAGE_REMAINING_UPDATE_INTERVAL,
    MIN_MESSAGE_MINUTES,
    TOTAL_PIXELS,
)

_LOGGER = logging.getLogger(__name__)

# Keys of the device's info message that the entities use
STATE_KEYS = ("brightness", "rotation", "plugin", "scheduleActive", "schedule", "plugins")

HTTP_TIMEOUT = aiohttp.ClientTimeout(total=10)
WS_HEARTBEAT = 30  # seconds; also detects a device that dropped off the network
WS_RECONNECT_DELAY = 5  # seconds


class IkeaLedCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Keep the device state in sync over its WebSocket, with HTTP as a fallback.

    Everything runs on Home Assistant's own event loop: the WebSocket is an
    aiohttp connection from HA's shared session, read by a background task and
    written to directly by the entities. (The previous version ran the socket in
    its own thread and event loop and sent commands from yet another loop, which
    asyncio does not support and which broke control on some installs.)
    """

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, host: str, config_entry: ConfigEntry) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            # Only a fallback; the WebSocket pushes every change
            update_interval=timedelta(seconds=DEFAULT_UPDATE_INTERVAL),
        )
        self.host = host
        self.base_url = f"http://{host}/api"
        self.ws_url = f"http://{host}/ws"
        self._session = async_get_clientsession(hass)
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._ws_task: asyncio.Task[None] | None = None

        # Message feature state. The draft text/minutes and the active "clear at"
        # deadline are persisted in the config entry so they survive a reboot.
        self._message_text = str(config_entry.data.get(CONF_MESSAGE_TEXT, ""))
        self._message_minutes = int(
            config_entry.data.get(CONF_MESSAGE_MINUTES, DEFAULT_MESSAGE_MINUTES)
        )
        raw_clear_at = config_entry.data.get(CONF_MESSAGE_CLEAR_AT)
        self._message_clear_at = (
            dt_util.parse_datetime(raw_clear_at) if raw_clear_at else None
        )
        self._clear_cancel: Callable[[], None] | None = None
        self._tick_cancel: Callable[[], None] | None = None

        # Camera feature: the most recent 256-byte live frame from the device's
        # /ws socket (one grayscale byte per pixel, index = y * PANEL_SIZE + x).
        self._last_frame: bytes | None = None
        # Set every time a new (different) frame arrives; the camera's MJPEG
        # stream awaits it so it pushes frames the moment they arrive instead of
        # polling on a timer.
        self._frame_event: asyncio.Event = asyncio.Event()

    @property
    def ws_connected(self) -> bool:
        """Return whether the WebSocket is currently open."""
        return self._ws is not None and not self._ws.closed

    @property
    def last_frame(self) -> bytes | None:
        """Return the latest live frame, or None before the first one arrives."""
        return self._last_frame

    @property
    def frame_event(self) -> asyncio.Event:
        """Return the event set whenever a new live frame arrives."""
        return self._frame_event

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the full state over HTTP (first refresh and fallback polling)."""
        try:
            async with self._session.get(
                f"{self.base_url}/info", timeout=HTTP_TIMEOUT
            ) as response:
                response.raise_for_status()
                info = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as ex:
            raise UpdateFailed(f"Error communicating with device at {self.host}: {ex}") from ex

        if not isinstance(info, dict):
            raise UpdateFailed(f"Unexpected response from device at {self.host}: {info!r}")
        return {**(self.data or {}), **_pick_state(info)}

    # WebSocket

    def async_start_websocket(self) -> None:
        """Start the background task that keeps the WebSocket open."""
        if self._ws_task is None:
            self._ws_task = self.config_entry.async_create_background_task(
                self.hass, self._websocket_loop(), f"{DOMAIN} websocket {self.host}"
            )

    async def _websocket_loop(self) -> None:
        """Connect, read messages until the socket drops, then reconnect."""
        while True:
            try:
                async with self._session.ws_connect(self.ws_url, heartbeat=WS_HEARTBEAT) as ws:
                    self._ws = ws
                    _LOGGER.debug("WebSocket connected to %s", self.ws_url)
                    async for message in ws:
                        if message.type in (aiohttp.WSMsgType.TEXT, aiohttp.WSMsgType.BINARY):
                            self._handle_ws_message(message.data)
                        elif message.type == aiohttp.WSMsgType.ERROR:
                            _LOGGER.debug("WebSocket error: %s", ws.exception())
                            break
            except (aiohttp.ClientError, TimeoutError) as ex:
                _LOGGER.debug("WebSocket connection to %s failed: %s", self.ws_url, ex)
            except Exception:  # noqa: BLE001 - keep reconnecting whatever went wrong
                _LOGGER.exception("Unexpected error in the WebSocket loop for %s", self.ws_url)
            finally:
                self._ws = None

            _LOGGER.debug("WebSocket to %s closed, reconnecting in %ss", self.ws_url, WS_RECONNECT_DELAY)
            await asyncio.sleep(WS_RECONNECT_DELAY)

    def _handle_ws_message(self, message: str | bytes) -> None:
        """Merge the state fields of an incoming message into the coordinator data."""
        # The device pushes a 256-byte binary frame whenever the presented frame
        # changes; keep the latest one for the camera entity.
        if isinstance(message, (bytes, bytearray)):
            if len(message) == TOTAL_PIXELS:
                new_frame = bytes(message)
                if new_frame != self._last_frame:
                    self._last_frame = new_frame
                    self._frame_event.set()
            return
        try:
            data = json.loads(message)
        except ValueError:
            # The device can also send non-JSON frames; they carry no state
            _LOGGER.debug("Ignoring non-JSON WebSocket message")
            return
        if not isinstance(data, dict):
            return

        updates = _pick_state(data)
        if not updates:
            return
        new_data = {**(self.data or {}), **updates}
        if new_data != self.data:
            self.async_set_updated_data(new_data)

    async def _async_send_ws(self, payload: dict[str, Any]) -> bool:
        """Send a command over the WebSocket; return False when it is not open."""
        ws = self._ws
        if ws is None or ws.closed:
            return False
        try:
            await ws.send_json(payload)
        except (aiohttp.ClientError, ConnectionError) as ex:
            _LOGGER.debug("Sending %s over the WebSocket failed: %s", payload, ex)
            return False
        return True

    async def _async_http(self, method: str, path: str, params: dict[str, Any] | None = None) -> None:
        """Call one of the device's HTTP endpoints."""
        try:
            async with self._session.request(
                method, f"{self.base_url}/{path}", params=params, timeout=HTTP_TIMEOUT
            ) as response:
                if response.status == 404 and path.startswith("schedule/"):
                    raise HomeAssistantError(
                        "The device has no schedule; set one up in its web interface first"
                    )
                response.raise_for_status()
        except (aiohttp.ClientError, TimeoutError) as ex:
            raise HomeAssistantError(f"Could not reach the device at {self.host}: {ex}") from ex

    # LED control

    async def async_set_brightness(self, brightness: int) -> None:
        """Set the brightness value (0-255)."""
        if not 0 <= brightness <= 255:
            raise ValueError("Brightness must be between 0 and 255")
        if not await self._async_send_ws({"event": "brightness", "brightness": brightness}):
            await self._async_http("PATCH", "brightness", {"value": brightness})
            await self.async_request_refresh()

    async def async_set_plugin(self, plugin_id: int) -> None:
        """Set the active plugin."""
        if not await self._async_send_ws({"event": "plugin", "plugin": plugin_id}):
            await self._async_http("PATCH", "plugin", {"id": plugin_id})
            await self.async_request_refresh()

    async def async_rotate(self, direction: str = "right") -> None:
        """Rotate the display by 90° ('left' or 'right')."""
        if direction not in ("left", "right"):
            raise ValueError("Direction must be either 'left' or 'right'")
        # The firmware only offers rotation over the WebSocket
        if not await self._async_send_ws({"event": "rotate", "direction": direction}):
            raise HomeAssistantError(
                f"Cannot rotate: the WebSocket to {self.host} is not connected"
            )

    async def async_set_schedule_active(self, active: bool) -> None:
        """Start or stop the schedule stored on the device."""
        # The firmware only offers this over HTTP
        await self._async_http("GET", "schedule/start" if active else "schedule/stop")
        if not self.ws_connected:
            await self.async_request_refresh()

    # Message feature

    @property
    def message_text(self) -> str:
        """Return the current (draft) message text."""
        return self._message_text

    @property
    def message_minutes(self) -> int:
        """Return the current (draft) message duration in minutes."""
        return self._message_minutes

    @property
    def message_clear_at(self) -> datetime | None:
        """Return when the active message is cleared, or None when idle."""
        return self._message_clear_at

    def set_message_text(self, value: str) -> None:
        """Update the draft text and persist it (does not send to the device)."""
        value = value[:255]
        if value == self._message_text:
            return
        self._message_text = value
        self._persist_message_state()

    def set_message_minutes(self, value: int) -> None:
        """Update the draft duration and persist it (does not send to the device)."""
        value = max(MIN_MESSAGE_MINUTES, min(MAX_MESSAGE_MINUTES, int(value)))
        if value == self._message_minutes:
            return
        self._message_minutes = value
        self._persist_message_state()

    @property
    def message_remaining_seconds(self) -> float:
        """Return the seconds until the active message clears (0 when idle)."""
        if self._message_clear_at is None:
            return 0.0
        return max(0.0, (self._message_clear_at - dt_util.now()).total_seconds())

    async def async_set_message(self, text: str, minutes: int) -> None:
        """Send a message that loops until HA clears it after `minutes` minutes."""
        text = text.strip()[:255]
        if not text:
            raise HomeAssistantError("Message text must not be empty")
        if not MIN_MESSAGE_MINUTES <= minutes <= MAX_MESSAGE_MINUTES:
            raise HomeAssistantError(
                f"Duration must be between {MIN_MESSAGE_MINUTES} and "
                f"{MAX_MESSAGE_MINUTES} minutes"
            )

        # The device scrolls once per minute; repeat=-1 makes it loop until removed.
        await self._async_http(
            "GET", "message", {"text": text, "repeat": -1, "id": MESSAGE_ID}
        )

        self._message_text = text
        self._message_minutes = minutes
        clear_at = dt_util.now() + timedelta(minutes=minutes)
        self._arm_clear(clear_at)
        self._persist_message_state()
        self._notify_message_changed()

    async def async_clear_message(self) -> None:
        """Remove the active message from the device and reset the bookkeeping."""
        self._cancel_clear()
        self._stop_tick()
        self._message_clear_at = None
        try:
            await self._async_http("GET", "removemessage", {"id": MESSAGE_ID})
        finally:
            self._persist_message_state()
            self._notify_message_changed()

    async def async_restore_message_timer(self) -> None:
        """Re-arm the clear timer after a reboot (called once at setup)."""
        clear_at = self._message_clear_at
        if clear_at is not None and dt_util.now() >= clear_at:
            # HA was down past the deadline; the device kept looping, so stop it now.
            _LOGGER.debug("Message deadline %s already passed; clearing", clear_at)
            await self.async_clear_message()
            return
        if clear_at is not None:
            self._arm_clear(clear_at)
        self._notify_message_changed()

    async def _clear_message(self, *_args: Any) -> None:
        """Timer callback that fires when the deadline is reached."""
        _LOGGER.debug("Message deadline reached; clearing from device")
        await self.async_clear_message()

    def _arm_clear(self, clear_at: datetime) -> None:
        """(Re)schedule the clear timer for the given absolute deadline."""
        self._cancel_clear()
        self._message_clear_at = clear_at
        delay = max(0.0, (clear_at - dt_util.now()).total_seconds())
        self._clear_cancel = async_call_later(self.hass, delay, self._clear_message)
        self._start_tick()

    def _cancel_clear(self) -> None:
        """Cancel the clear timer if it is armed."""
        if self._clear_cancel is not None:
            self._clear_cancel()
            self._clear_cancel = None

    def _start_tick(self) -> None:
        """Refresh the countdown sensor periodically while a message is active."""
        if self._tick_cancel is None:
            self._tick_cancel = async_track_time_interval(
                self.hass,
                self._on_message_tick,
                timedelta(seconds=MESSAGE_REMAINING_UPDATE_INTERVAL),
            )

    def _stop_tick(self) -> None:
        """Stop the countdown refresh."""
        if self._tick_cancel is not None:
            self._tick_cancel()
            self._tick_cancel = None

    @callback
    def _on_message_tick(self, _now: datetime) -> None:
        """Refresh the remaining-countdown state."""
        self._notify_message_changed()

    @callback
    def _notify_message_changed(self) -> None:
        """Push the message state into the coordinator data so entities update."""
        self.async_set_updated_data({**(self.data or {}), **self._message_state()})

    def _message_state(self) -> dict[str, Any]:
        """Return the message state to merge into the coordinator data."""
        remaining = self.message_remaining_seconds
        return {
            "message_clear_at": self._message_clear_at,
            "message_remaining": math.ceil(remaining / 60),
        }

    def _persist_message_state(self) -> None:
        """Write the message state into the config entry data (survives reboot)."""
        data = dict(self.config_entry.data)
        data[CONF_MESSAGE_TEXT] = self._message_text
        data[CONF_MESSAGE_MINUTES] = self._message_minutes
        if self._message_clear_at is not None:
            data[CONF_MESSAGE_CLEAR_AT] = self._message_clear_at.isoformat()
        else:
            data.pop(CONF_MESSAGE_CLEAR_AT, None)
        self.hass.config_entries.async_update_entry(self.config_entry, data=data)

    async def async_shutdown(self) -> None:
        """Stop the WebSocket task and close the connection."""
        self._cancel_clear()
        self._stop_tick()
        if self._ws_task is not None:
            self._ws_task.cancel()
            self._ws_task = None
        if self._ws is not None:
            await self._ws.close()
            self._ws = None
        await super().async_shutdown()


def _pick_state(data: dict[str, Any]) -> dict[str, Any]:
    """Return only the state fields of a device message."""
    return {key: data[key] for key in STATE_KEYS if key in data}
