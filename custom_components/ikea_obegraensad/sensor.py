"""Sensor platform for IKEA OBEGRÄNSAD LED Control."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import IkeaLedCoordinator
from .entity import IkeaLedEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the IKEA OBEGRÄNSAD LED sensor platform."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([IkeaLedMessageRemaining(coordinator, entry)])


class IkeaLedMessageRemaining(IkeaLedEntity, SensorEntity):
    """Whole minutes remaining until the active message clears (0 when idle)."""

    _attr_name = "IKEA OBEGRÄNSAD Message Remaining"
    _attr_icon = "mdi:timer-sand"
    _attr_native_unit_of_measurement = "min"

    def __init__(self, coordinator: IkeaLedCoordinator, entry: ConfigEntry) -> None:
        """Initialize the remaining sensor."""
        super().__init__(coordinator, entry, "message_remaining")

    @property
    def native_value(self) -> int:
        """Return the remaining minutes, rounded up."""
        return (self.coordinator.data or {}).get("message_remaining", 0) or 0
