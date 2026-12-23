# IKEA OBEGRÄNSAD LED Control

⚠️⚠️ **Warning: This integration is in active development and may not yet support all features or devices. Use at your own risk.** ⚠️⚠️

_Note: This only works with modified IKEA OBEGRÄNSAD LED panels that use [this request](https://github.com/ph1p/ikea-led-obegraensad/pull/165) or later of the [IKEA OBEGRÄNSAD Hack/Mod
](https://github.com/ph1p/ikea-led-obegraensad) by [@ph1p](https://github.com/ph1p)_

A Home Assistant custom integration for controlling IKEA OBEGRÄNSAD LED displays via local network communication. This integration provides real-time control and monitoring of your modified IKEA OBEGRÄNSAD LED panel through WebSocket connections.

## Overview

![HA preview](preview.png)
![HA light](light.png)

The IKEA OBEGRÄNSAD LED Control integration enables seamless integration of modified IKEA OBEGRÄNSAD LED panels with Home Assistant. It communicates directly with the device over your local network using HTTP API calls and WebSocket connections for real-time updates.

### Features

- **Real-time Control**: Instant brightness adjustments and plugin switching
- **WebSocket Integration**: Live updates without polling delays
- **Multiple Entity Types**: Light, select, button and switch
- **Device Management**: Plugin selection and rotation control
- **Schedule Monitoring**: Track active schedules and their status
- **Message Display**: Show a custom text message on the panel for a set duration, with automatic clearing (survives Home Assistant restarts)
- **Live Panel View**: A camera entity that shows a live image of the panel's current frame
- **Local Communication**: No cloud dependency, works entirely on your local network

## Supported Entities

This integration creates the following entities in Home Assistant:

### Light Entity

- **IKEA OBEGRÄNSAD LED Light**: Main light control with brightness adjustment
  - Brightness control (0-255)
  - On/Off state management
  - Shows plugin, rotation, and schedule status as attributes

### Select Entity

- **Plugin Select**: Dropdown to choose from available plugins/effects

### Button Entity

- **Rotate Button**: Rotate the display 90° clockwise per click

### Switch Entity

- **Schedule Switch**: Start or stop the schedule stored on the device (set one up in the device's web interface first)

### Message Display

Show a scrolling text message on the panel for a chosen number of minutes. The
integration (not the device) tracks when to clear it, so the message survives a
Home Assistant restart.

- **Message** (`text`): The message text to show (draft; nothing is sent until you press Send)
- **Message Minutes** (`number`): How many minutes the message is shown (1–1440)
- **Send Message** (`button`): Sends the text with the chosen duration to the panel
- **Clear Message** (`button`): Removes the active message before its deadline
- **Message Clear At** (`datetime`): When the active message will be cleared (read-only)
- **Message Remaining** (`sensor`): Whole minutes remaining until the message clears

Alternatively, the `ikea_obegraensad.send_message` and `clear_message` services
send or clear a message in a single action (see [Usage Examples](#usage-examples)).

### Camera Entity

- **IKEA OBEGRÄNSAD Panel**: A camera entity that renders the 16×16 LED panel as an image. A live stream appears automatically on the dashboard. The image follows the panel's rotation setting — portrait for rotation 0/2, landscape for 1/3.

## Prerequisites

- Home Assistant 2024.11.0 or later
- A modified IKEA OBEGRÄNSAD LED panel with network connectivity
- The device must be accessible on your local network
- The device should have a web API endpoint available (typically on port 80)

## Installation

### HACS Installation (Recommended)

1. Open HACS in your Home Assistant instance
2. Navigate to "Integrations"
3. Click the three dots in the top right corner and select "Custom repositories"
4. Add this repository URL: `https://github.com/HennieLP/ikea-led-obegraensad-python-control`
5. Select "Integration" as the category
6. Click "Add"
7. Search for "IKEA OBEGRÄNSAD LED Control" in HACS
8. Click "Download"
9. Restart Home Assistant

### Manual Installation

1. Download the latest release from the [releases page](https://github.com/HennieLP/ikea-led-obegraensad-python-control/releases)
2. Extract the contents
3. Copy the `custom_components/ikea_obegraensad` folder to your Home Assistant's `custom_components` directory
4. The final path should be: `config/custom_components/ikea_obegraensad/`
5. Restart Home Assistant

## Configuration

### Adding the Integration

1. Go to **Settings** → **Devices & Services** in Home Assistant
2. Click **"+ ADD INTEGRATION"**
3. Search for **"IKEA OBEGRÄNSAD LED Control"**
4. Enter the IP address of your IKEA OBEGRÄNSAD LED device
   - Example: `192.168.1.100` or `192.168.5.60`
5. Click **Submit**

The integration will automatically discover and set up all available entities for your device.

### Finding Your Device IP Address

You can find your device's IP address through:

- Your router's admin interface
- Network scanning tools like `nmap`
- Home Assistant's network discovery
- Your device's configuration interface (if available)

## Usage Examples

### Basic Light Control

```yaml
# Turn on the light
service: light.turn_on
target:
  entity_id: light.ikea_obegraensad_led
data:
  brightness: 200

# Turn off the light
service: light.turn_off
target:
  entity_id: light.ikea_obegraensad_led
```

### Plugin Selection

```yaml
# Change to a specific plugin
service: select.select_option
target:
  entity_id: select.ikea_obegraensad_plugin
data:
  option: "Matrix Rain"
```

### Rotation Control

```yaml
# Rotate display 90° clockwise
service: button.press
target:
  entity_id: button.ikea_obegraensad_rotate
```

### Scheduler Control

```yaml
# Turn on scheduler
service: switch.turn_on
target:
  entity_id: switch.ikea_obegraensad_schedule

# Turn off scheduler
service: switch.turn_off
target:
  entity_id: switch.ikea_obegraensad_schedule
```

### Message Display

```yaml
# Show a message for 30 minutes
service: text.set_value
target:
  entity_id: text.ikea_obegraensad_message
data:
  value: "Welcome home!"

service: number.set_value
target:
  entity_id: number.ikea_obegraensad_message_minutes
data:
  value: 30

service: button.press
target:
  entity_id: button.ikea_obegraensad_send_message

# Remove the message early
service: button.press
target:
  entity_id: button.ikea_obegraensad_clear_message
```

### Message Display Services

A single action sends a message in one call — no need to set the text and
minutes entities first:

```yaml
# Show a message for 10 minutes
service: ikea_obegraensad.send_message
data:
  text: "Welcome home!"
  minutes: 10

# Remove the message early
service: ikea_obegraensad.clear_message
```

`minutes` is optional and defaults to 5. Add a `device_id` field to target a
specific panel when more than one is configured.

### Camera Snapshot

```yaml
# Save a snapshot of the panel's current frame
service: camera.snapshot
target:
  entity_id: camera.ikea_obegraensad_panel
data:
  filename: /config/www/obegraensad.jpg
```

### Automation Example

```yaml
automation:
  - alias: "LED Panel Evening Mode"
    trigger:
      - platform: sun
        event: sunset
    action:
      - service: select.select_option
        target:
          entity_id: select.ikea_obegraensad_plugin
        data:
          option: "1: Clock"
      - service: light.turn_on
        target:
          entity_id: light.ikea_obegraensad_led
        data:
          brightness: 100
      - service: switch.turn_on
        target:
          entity_id: switch.ikea_obegraensad_schedule

  - alias: "LED Panel Night Mode"
    trigger:
      - platform: time
        at: "22:00:00"
    action:
      - service: light.turn_on
        target:
          entity_id: light.ikea_obegraensad_led
        data:
          brightness: 50
```

## API Endpoints

The integration communicates with your device using these endpoints:

- **HTTP API Base**: `http://[device_ip]/api`
- **WebSocket**: `ws://[device_ip]/ws`
- **Send message**: `GET http://[device_ip]/api/message?text=...&repeat=-1&id=1`
- **Remove message**: `GET http://[device_ip]/api/removemessage?id=1`

### Expected Device API Response Format

The device should respond with JSON data containing:

```json
{
  "brightness": 150,
  "rotation": 0,
  "plugin": "Clock",
  "scheduleActive": false,
  "schedule": [],
  "plugins": ["Clock", "Matrix Rain", "Fire", "Rainbow"]
}
```

## Troubleshooting

### Connection Issues

1. **Cannot connect to device**:
   - Verify the IP address is correct
   - Ensure the device is powered on and connected to your network
   - Check that your Home Assistant can reach the device's network
   - Verify the device's web interface is accessible

2. **WebSocket connection problems**:
   - Check device logs for WebSocket server issues
   - Ensure no firewall is blocking WebSocket connections
   - Verify the device supports WebSocket on `/ws` endpoint

### Entity Not Updating

1. **Entities not reflecting changes**:
   - Check WebSocket connection status in logs
   - Verify device is sending proper JSON format
   - Look for network connectivity issues

2. **Controls not working**:
   - Brightness and plugin changes fall back to HTTP when the WebSocket is down; rotation needs the WebSocket
   - Check device logs for API errors
   - Verify correct JSON payload format

### Debugging

Enable debug logging by adding this to your `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.ikea_obegraensad: debug
```

Then check Home Assistant logs for detailed connection and communication information.

## Device Requirements

Your IKEA OBEGRÄNSAD LED device must:

1. Be connected to your local network
2. Run a web server (typically on port 80)
3. Provide HTTP API endpoints for control
4. Support WebSocket connections for real-time updates
5. Return JSON responses in the expected format

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License. See the LICENSE file for details.

## Support

- **Issues**: [GitHub Issues](https://github.com/HennieLP/ikea-led-obegraensad-python-control/issues)
- **Discussions**: [GitHub Discussions](https://github.com/HennieLP/ikea-led-obegraensad-python-control/discussions)
- **Documentation**: [Project Wiki](https://github.com/HennieLP/ikea-led-obegraensad-python-control/wiki)

## Credits

- **Maintainers**: [@HennieLP](https://github.com/HennieLP), [@Pytonballoon810](https://github.com/Pytonballoon810)
- **Based on**: IKEA OBEGRÄNSAD LED hardware modifications
- **Home Assistant Integration**: Built using the official Home Assistant integration framework

---

**Note**: This integration requires a modified IKEA OBEGRÄNSAD LED panel with network connectivity. Standard IKEA OBEGRÄNSAD panels do not support network communication out of the box.
