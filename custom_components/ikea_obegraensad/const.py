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

# Camera feature (live panel image)
PANEL_SIZE = 16
TOTAL_PIXELS = PANEL_SIZE * PANEL_SIZE  # 256

# Image geometry: a rectangular grid whose cells match the physical LED pitch
# — 0.78125" on one axis, 1.1875" on the other (aspect 27:40). The device's
# rotation value decides which axis is horizontal: rotation 0/2 = portrait
# (27x40 cells), rotation 1/3 = landscape (40x27 cells).
CAMERA_CELL_W = 27   # px per cell on the 0.78125" (short-pitch) axis
CAMERA_CELL_H = 40   # px per cell on the 1.1875" (long-pitch) axis
LED_DOT_FRACTION = 0.64  # 0.5" dot / 0.78125" short pitch
# The LED is a fixed 0.5" square, so its pixel size is the same in both
# orientations: 0.64 * the 27 px that represents the short pitch (17 px).
CAMERA_DOT_SIZE = round(CAMERA_CELL_W * LED_DOT_FRACTION)
CAMERA_JPEG_QUALITY = 85
# Seconds to wait for the next frame before re-sending the current one. Chrome's
# MJPEG decoder shows the previous frame, so a single frame followed by silence
# (e.g. the clock at a plugin switch or minute rollover) would otherwise be
# invisible; repeating it once makes the browser display it.
MJPEG_REPEAT_DELAY = 0.4
