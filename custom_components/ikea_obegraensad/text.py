"""Text platform for IKEA OBEGRÄNSAD LED Control."""
from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MESSAGE_MAX_TEXT
from .coordinator import IkeaLedCoordinator
from .entity import IkeaLedEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the IKEA OBEGRÄNSAD LED text platform."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([IkeaLedMessage(coordinator, entry)])


class IkeaLedMessage(IkeaLedEntity, TextEntity):
    """The message text shown on the display.

    This holds the draft text; nothing is sent to the device until the
    Send button is pressed.
    """

    _attr_name = "IKEA OBEGRÄNSAD Message"
    _attr_icon = "mdi:message-text-outline"
    _attr_native_max = MESSAGE_MAX_TEXT
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: IkeaLedCoordinator, entry: ConfigEntry) -> None:
        """Initialize the message text entity."""
        super().__init__(coordinator, entry, "message_text")

    @property
    def native_value(self) -> str:
        """Return the current draft text."""
        return self.coordinator.message_text

    async def async_set_value(self, value: str) -> None:
        """Update the draft text (no message is sent to the device)."""
        self.coordinator.set_message_text(value)
        self.async_write_ha_state()
