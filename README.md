# Refoss EM Energy Totals

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

A Home Assistant custom integration for Refoss Energy Monitors (EM06, EM16, etc.) that provides **all-time energy totals** with separate consumed/returned tracking per channel.

## Features

- **Per-channel sensors**: Consumed, Returned, and Total energy for each channel
- **Dynamic channel detection**: Automatically detects channels from device (works with EM06, EM16, etc.)
- **Custom channel groups**: Combine channels into named groups (e.g., "house", "battery")
- **Local polling**: No cloud dependency, communicates directly with device
- **Hourly updates**: Data refreshes every 60 minutes

## Sensors Created

For each channel on your device (e.g., 6 channels on EM06):

| Sensor | Description |
|--------|-------------|
| `sensor.em06_channel_X_consumed` | Sum of all positive hourly values (energy consumed) |
| `sensor.em06_channel_X_returned` | Sum of all negative hourly values (energy returned/exported) |
| `sensor.em06_channel_X_total` | Net total (consumed - returned) |

### Channel Groups (Optional)

Define custom groups to combine channels:

```
house=1,2,3
battery=4,5,6
```

This creates additional sensors:
- `sensor.em06_house_consumed`
- `sensor.em06_house_returned`
- `sensor.em06_house_total`
- `sensor.em06_battery_consumed`
- `sensor.em06_battery_returned`
- `sensor.em06_battery_total`

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Click the three dots in the top right → **Custom repositories**
3. Add `https://github.com/pylenius/refoss_em_totals` as an **Integration**
4. Click **Install**
5. Restart Home Assistant

### Manual Installation

1. Copy the `custom_components/refoss_em_totals` folder to your Home Assistant config directory:

```bash
scp -r custom_components/refoss_em_totals root@<HA_IP>:/config/custom_components/
```

2. Restart Home Assistant:
   - Via UI: Settings → System → Restart
   - Via SSH: `ha core restart`

3. Add the integration:
   - Go to Settings → Devices & Services → Add Integration
   - Search for "Refoss EM Energy Totals"
   - Enter your device IP address
   - Optionally configure channel groups
   - Submit

## Configuration

### Step 1: Enter Device IP
Enter the IP address of your Refoss EM device.

### Step 2: Confirm Device
The integration will discover the device and show:
- Device Type (e.g., EM06)
- Firmware version
- Hardware version
- MAC address
- Available channels

### Step 3: Channel Groups (Optional)
Define custom groups using the format:
```
groupname=channel1,channel2,channel3
```

Example:
```
house=1,2,3
battery=4,5,6
```

Groups can be edited later via the integration's Options.

## API Details

This integration uses the local Refoss API:

- **Discovery**: UDP broadcast on port 9988/9989
- **Data endpoint**: `POST http://<device_ip>/public`
- **Namespace**: `Appliance.Control.ConsumptionH`

The `ConsumptionH` endpoint returns:
- `total`: All-time net energy (Wh)
- `data`: Array of hourly consumption records with timestamps

## Supported Devices

- Refoss EM06 (6 channels)
- Refoss EM16 (16 channels)
- Other Refoss EM devices with `ConsumptionH` support

## File Structure

```
custom_components/refoss_em_totals/
├── __init__.py          # Integration setup
├── api.py               # Device discovery & API client
├── config_flow.py       # Configuration UI
├── const.py             # Constants
├── coordinator.py       # Data update coordinator
├── manifest.json        # Integration metadata
├── sensor.py            # Sensor entities
└── strings.json         # UI translations
```

## Troubleshooting

### Integration not found
- Ensure the folder is in `/config/custom_components/refoss_em_totals/`
- Restart Home Assistant after copying files

### Cannot connect to device
- Verify the device IP is correct
- Ensure device is on the same network as HA
- Check that UDP ports 9988/9989 are not blocked

### Sensors show "unavailable"
- Check Home Assistant logs for errors
- Verify device is responding (try pinging the IP)

## Development

Tested with:
- Device: Refoss EM06
- Firmware: 2.3.11
- Hardware: 2.0.0

## License

MIT
