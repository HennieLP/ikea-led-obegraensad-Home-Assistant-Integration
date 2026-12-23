"""Services for the IKEA OBEGRÄNSAD LED Control integration."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .const import (
    DEFAULT_MESSAGE_MINUTES,
    DOMAIN,
    MAX_MESSAGE_MINUTES,
    MESSAGE_MAX_TEXT,
    MIN_MESSAGE_MINUTES,
    SERVICE_CLEAR_MESSAGE,
    SERVICE_FIELD_MINUTES,
    SERVICE_FIELD_TEXT,
    SERVICE_SEND_MESSAGE,
)
from .coordinator import IkeaLedCoordinator

SEND_MESSAGE_SCHEMA = vol.Schema(
    {
        vol.Required(SERVICE_FIELD_TEXT): vol.All(
            cv.string, vol.Length(min=1, max=MESSAGE_MAX_TEXT)
        ),
        vol.Optional(
            SERVICE_FIELD_MINUTES, default=DEFAULT_MESSAGE_MINUTES
        ): vol.All(
            cv.positive_int,
            vol.Range(min=MIN_MESSAGE_MINUTES, max=MAX_MESSAGE_MINUTES),
        ),
        vol.Optional(ATTR_DEVICE_ID): cv.string,
    }
)

CLEAR_MESSAGE_SCHEMA = vol.Schema({vol.Optional(ATTR_DEVICE_ID): cv.string})


def _resolve_coordinators(
    hass: HomeAssistant, device_id: str | None
) -> list[IkeaLedCoordinator]:
    """Return the coordinators a service call should act on."""
    coordinators: dict[str, IkeaLedCoordinator] = hass.data.get(DOMAIN, {})
    if not coordinators:
        raise HomeAssistantError("No IKEA OBEGRÄNSAD devices configured")

    if device_id is None:
        return list(coordinators.values())

    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        raise HomeAssistantError(f"Unknown device: {device_id}")
    for identifier in device.identifiers:
        if identifier[0] == DOMAIN and identifier[1] in coordinators:
            return [coordinators[identifier[1]]]
    raise HomeAssistantError(f"Device {device_id} is not an IKEA OBEGRÄNSAD device")


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the message services."""

    async def send_message(call: ServiceCall) -> None:
        """Send a message to the display."""
        for coordinator in _resolve_coordinators(
            hass, call.data.get(ATTR_DEVICE_ID)
        ):
            await coordinator.async_set_message(
                call.data[SERVICE_FIELD_TEXT],
                call.data[SERVICE_FIELD_MINUTES],
            )

    async def clear_message(call: ServiceCall) -> None:
        """Clear the active message from the display."""
        for coordinator in _resolve_coordinators(
            hass, call.data.get(ATTR_DEVICE_ID)
        ):
            await coordinator.async_clear_message()

    hass.services.async_register(
        DOMAIN, SERVICE_SEND_MESSAGE, send_message, schema=SEND_MESSAGE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_CLEAR_MESSAGE, clear_message, schema=CLEAR_MESSAGE_SCHEMA
    )
