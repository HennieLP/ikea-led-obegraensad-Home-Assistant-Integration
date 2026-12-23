"""Constants for the IKEA OBEGRÄNSAD LED Control integration."""

DOMAIN = "ikea_obegraensad"

# Configuration
CONF_HOST = "host"

# Default values
DEFAULT_NAME = "IKEA OBEGRÄNSAD LED"
DEFAULT_PORT = 80
# Fallback update interval (WebSocket provides real-time updates)
DEFAULT_UPDATE_INTERVAL = 300  # 5 minutes as fallback only

# Attributes
ATTR_PLUGIN = "plugin"
ATTR_ROTATION = "rotation"
ATTR_SCHEDULE_ACTIVE = "schedule_active"
ATTR_AVAILABLE_PLUGINS = "available_plugins"

# Message feature
CONF_MESSAGE_TEXT = "message_text"
CONF_MESSAGE_MINUTES = "message_minutes"
CONF_MESSAGE_CLEAR_AT = "message_clear_at"

MESSAGE_ID = 1  # the fixed id used on the device; one message at a time
DEFAULT_MESSAGE_MINUTES = 5
MIN_MESSAGE_MINUTES = 1
MAX_MESSAGE_MINUTES = 1440  # one day
MESSAGE_MAX_TEXT = 255  # device scrollText truncates longer strings
MESSAGE_REMAINING_UPDATE_INTERVAL = 30  # seconds between countdown refreshes

# Services
SERVICE_SEND_MESSAGE = "send_message"
SERVICE_CLEAR_MESSAGE = "clear_message"
SERVICE_FIELD_TEXT = "text"
SERVICE_FIELD_MINUTES = "minutes"
