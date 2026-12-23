"""Number platform for IKEA OBEGRÄNSAD LED Control."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    DOMAIN,
    MAX_MESSAGE_MINUTES,
    MIN_MESSAGE_MINUTES,
)
from .coordinator import IkeaLedCoordinator
from .entity import IkeaLedEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the IKEA OBEGRÄNSAD LED number platform."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([IkeaLedMessageMinutes(coordinator, entry)])


class IkeaLedMessageMinutes(IkeaLedEntity, NumberEntity):
    """How many minutes the message is shown (used when Send is pressed)."""

    _attr_name = "IKEA OBEGRÄNSAD Message Minutes"
    _attr_icon = "mdi:timer-outline"
    _attr_native_unit_of_measurement = "min"
    _attr_native_min_value = MIN_MESSAGE_MINUTES
    _attr_native_max_value = MAX_MESSAGE_MINUTES
    _attr_native_step = 1
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: IkeaLedCoordinator, entry: ConfigEntry) -> None:
        """Initialize the message minutes entity."""
        super().__init__(coordinator, entry, "message_minutes")

    @property
    def native_value(self) -> float:
        """Return the current draft duration in minutes."""
        return float(self.coordinator.message_minutes)

    async def async_set_native_value(self, value: float) -> None:
        """Update the draft duration (no message is sent to the device)."""
        self.coordinator.set_message_minutes(int(value))
        self.async_write_ha_state()
