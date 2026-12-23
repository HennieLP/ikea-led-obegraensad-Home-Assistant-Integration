"""The IKEA OBEGRÄNSAD LED Control integration."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import DOMAIN
from .coordinator import IkeaLedCoordinator
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.LIGHT,
    Platform.BUTTON,
    Platform.SELECT,
    Platform.SWITCH,
    Platform.TEXT,
    Platform.NUMBER,
    Platform.DATETIME,
    Platform.SENSOR,
    Platform.CAMERA,
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up IKEA OBEGRÄNSAD LED Control from a config entry."""
    host = entry.data[CONF_HOST]
    
    coordinator = IkeaLedCoordinator(hass, host, entry)
    
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception as ex:
        _LOGGER.exception("Error setting up IKEA OBEGRÄNSAD LED device")
        await coordinator.async_shutdown()
        raise ConfigEntryNotReady from ex

    coordinator.async_start_websocket()

    await coordinator.async_restore_message_timer()

    hass.data.setdefault(DOMAIN, {})
    if not hass.data[DOMAIN]:
        async_setup_services(hass)
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        coordinator = hass.data[DOMAIN][entry.entry_id]
        await coordinator.async_shutdown()
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok