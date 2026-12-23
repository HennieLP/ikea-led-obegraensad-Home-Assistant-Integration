"""Camera platform for IKEA OBEGRÄNSAD LED Control."""
from __future__ import annotations

import asyncio
import io

from aiohttp import web
from PIL import Image, ImageDraw

from homeassistant.components.camera import Camera
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONTENT_TYPE_MULTIPART
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CAMERA_CELL_H,
    CAMERA_CELL_W,
    CAMERA_DOT_SIZE,
    CAMERA_JPEG_QUALITY,
    DOMAIN,
    MJPEG_REPEAT_DELAY,
    PANEL_SIZE,
)
from .coordinator import IkeaLedCoordinator

# Map the device's rotation value (0-3) to a PIL transpose. The binary frame is
# the unrotated logical buffer, so rotate it to match what is actually shown on
# the physical panel. Firmware mapping (screen.cpp buildPixelMap): 1 = 90° CW,
# 2 = 180°, 3 = 270° CW.
_ROTATION_TRANSPOSE: dict[int, Image.Transpose | None] = {
    0: None,
    1: Image.Transpose.ROTATE_270,
    2: Image.Transpose.ROTATE_180,
    3: Image.Transpose.ROTATE_90,
}


# The panel drives its LEDs with linear PWM, so a frame byte is a linear light
# fraction (128 = 50% light). The camera image is read back as sRGB by the
# browser/HA frontend, so encode the linear value first — otherwise mid-brightness
# pixels look darker than the real panel. This is the same mapping as the web UI
# preview (led-matrix.tsx linearToSrgb).
def _linear_to_srgb(value: int) -> int:
    x = value / 255.0
    if x <= 0.0031308:
        srgb = 12.92 * x
    else:
        srgb = 1.055 * (x ** (1 / 2.4)) - 0.055
    return round(srgb * 255.0)


_SRGB_LUT = [_linear_to_srgb(v) for v in range(256)]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the IKEA OBEGRÄNSAD LED camera platform."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([IkeaObegraensadCamera(coordinator, entry)])


class IkeaObegraensadCamera(Camera):
    """Live image of the panel's current frame."""

    _attr_name = "IKEA OBEGRÄNSAD Panel"
    _attr_icon = "mdi:grid"

    def __init__(self, coordinator: IkeaLedCoordinator, entry: ConfigEntry) -> None:
        """Initialize the camera entity."""
        super().__init__()
        self.coordinator = coordinator
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_camera"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="IKEA OBEGRÄNSAD LED",
            manufacturer="IKEA (Modified)",
            model="OBEGRÄNSAD",
            configuration_url=f"http://{coordinator.host}",
        )

    @property
    def _rotation(self) -> int:
        """Return the panel's rotation (0-3) from the device state."""
        return int((self.coordinator.data or {}).get("rotation", 0) or 0)

    @property
    def _cell_size(self) -> tuple[int, int]:
        """Return (cell_w, cell_h) for the panel's mount orientation.

        The device's rotation value doubles as the mount orientation: 0 and 2
        are portrait (the 0.78125" short-pitch axis is horizontal), 1 and 3 are
        landscape (the 1.1875" long-pitch axis is horizontal).
        """
        if self._rotation in (1, 3):
            return CAMERA_CELL_H, CAMERA_CELL_W
        return CAMERA_CELL_W, CAMERA_CELL_H

    def camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return a JPEG of the current panel frame (runs in the executor)."""
        cell_w, cell_h = self._cell_size
        size = (PANEL_SIZE * cell_w, PANEL_SIZE * cell_h)

        frame = self.coordinator.last_frame
        if frame is None:
            # Before the first live frame, show a dim gray image.
            return _encode_jpeg(Image.new("L", size, 24))

        image = Image.frombytes("L", (PANEL_SIZE, PANEL_SIZE), frame)
        # frame stores linear PWM brightness; encode to sRGB so the JPEG matches
        # the real panel's light output when displayed
        image = image.point(_SRGB_LUT)
        rotation = self._rotation
        transpose = _ROTATION_TRANSPOSE.get(rotation)
        if transpose is not None:
            image = image.transpose(transpose)

        return _encode_jpeg(_render_dots(image, size, cell_w, cell_h))

    async def handle_async_mjpeg_stream(
        self, request: web.Request
    ) -> web.StreamResponse | None:
        """Serve a live MJPEG stream that pushes frames as they arrive.

        Overrides the base class's timer-based still stream so the dashboard
        shows the panel in near-real-time at its native frame rate. Each HTTP
        connection gets its own stream; while nobody is watching, nothing runs.
        """
        response = web.StreamResponse()
        response.content_type = CONTENT_TYPE_MULTIPART.format("--frameboundary")
        await response.prepare(request)

        # Send the current frame immediately, then block until the coordinator
        # signals that a new one has arrived. Rendering always uses the latest
        # frame, so a burst of updates between renders simply collapses to the
        # newest one — no backlog, no busy-waiting.
        while True:
            jpeg = await self.async_camera_image()
            if jpeg is None:
                break
            await self._write_mjpeg_frame(response, jpeg)
            try:
                await asyncio.wait_for(
                    self.coordinator.frame_event.wait(), timeout=MJPEG_REPEAT_DELAY
                )
                self.coordinator.frame_event.clear()
            except asyncio.TimeoutError:
                # Chrome shows the previous frame, so a lone frame followed by
                # silence (the clock at a switch or minute rollover) is never
                # displayed. Repeat it once so the browser actually shows it.
                await self._write_mjpeg_frame(response, jpeg)
                await self.coordinator.frame_event.wait()
                self.coordinator.frame_event.clear()

        return response

    async def _write_mjpeg_frame(
        self, response: web.StreamResponse, jpeg: bytes
    ) -> None:
        """Write one multipart MJPEG frame to the stream response."""
        await response.write(
            bytes(
                "--frameboundary\r\n"
                f"Content-Type: {self.content_type}\r\n"
                f"Content-Length: {len(jpeg)}\r\n\r\n",
                "utf-8",
            )
            + jpeg
            + b"\r\n"
        )


def _render_dots(
    source: Image.Image, size: tuple[int, int], cell_w: int, cell_h: int
) -> Image.Image:
    """Draw each lit LED as a square dot on a rectangular grid."""
    canvas = Image.new("L", size, 0)
    draw = ImageDraw.Draw(canvas)
    dot = CAMERA_DOT_SIZE
    offset_x = (cell_w - dot) // 2
    offset_y = (cell_h - dot) // 2

    for y in range(PANEL_SIZE):
        for x in range(PANEL_SIZE):
            value = source.getpixel((x, y))
            if value:
                x0 = x * cell_w + offset_x
                y0 = y * cell_h + offset_y
                draw.rectangle((x0, y0, x0 + dot - 1, y0 + dot - 1), fill=value)
    return canvas


def _encode_jpeg(image: Image.Image) -> bytes:
    """Encode a PIL image as JPEG bytes."""
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=CAMERA_JPEG_QUALITY)
    return buffer.getvalue()
