"""Datetime platform for IKEA OBEGRÄNSAD LED Control."""
from __future__ import annotations

from datetime import datetime

from homeassistant.components.datetime import DateTimeEntity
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
    """Set up the IKEA OBEGRÄNSAD LED datetime platform."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([IkeaLedMessageClearAt(coordinator, entry)])


class IkeaLedMessageClearAt(IkeaLedEntity, DateTimeEntity):
    """When the active message will be cleared (source of the countdown).

    Read-only: the value is maintained by the integration. Set it to ``None``
    when no message is active.
    """

    _attr_name = "IKEA OBEGRÄNSAD Message Clear At"
    _attr_icon = "mdi:clock-end"

    def __init__(self, coordinator: IkeaLedCoordinator, entry: ConfigEntry) -> None:
        """Initialize the clear-at entity."""
        super().__init__(coordinator, entry, "message_clear_at")

    @property
    def native_value(self) -> datetime | None:
        """Return the active-until instant, or None when idle."""
        return (self.coordinator.data or {}).get("message_clear_at")
