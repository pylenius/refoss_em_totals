"""Constants for Refoss EM Totals integration."""
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "refoss_em_totals"

# Config keys
CONF_DEVICE_IP = "device_ip"
CONF_CHANNEL_GROUPS = "channel_groups"

# Device info keys
CONF_UUID = "uuid"
CONF_DEVICE_TYPE = "device_type"
CONF_CHANNELS = "channels"
CONF_FIRMWARE = "firmware"
CONF_HARDWARE = "hardware"
CONF_MAC = "mac"
CONF_DEV_NAME = "dev_name"

# API
API_PORT = 80
DISCOVERY_PORT_SEND = 9988
DISCOVERY_PORT_RECV = 9989
DISCOVERY_TIMEOUT = 5

# Namespaces
NAMESPACE_CONSUMPTIONH = "Appliance.Control.ConsumptionH"
NAMESPACE_SYSTEM_ALL = "Appliance.System.All"

# Update interval (seconds)
DEFAULT_SCAN_INTERVAL = 3600  # 1 hour
