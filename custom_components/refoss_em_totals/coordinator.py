"""Data coordinator for Refoss EM Totals."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ChannelData, DeviceInfo, RefossApi, RefossApiError
from .const import (
    CONF_CHANNELS,
    CONF_CHANNEL_GROUPS,
    CONF_DEV_NAME,
    CONF_DEVICE_IP,
    CONF_DEVICE_TYPE,
    CONF_FIRMWARE,
    CONF_HARDWARE,
    CONF_MAC,
    CONF_UUID,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LOGGER,
)


def parse_channel_groups(groups_str: str) -> dict[str, list[int]]:
    """Parse channel groups from config string.

    Format: "house=1,2,3;battery=4,5,6"
    Returns: {"house": [1, 2, 3], "battery": [4, 5, 6]}
    """
    groups: dict[str, list[int]] = {}

    if not groups_str:
        return groups

    for line in groups_str.replace(";", "\n").split("\n"):
        line = line.strip()
        if not line or "=" not in line:
            continue

        name, channels_str = line.split("=", 1)
        name = name.strip().lower().replace(" ", "_")

        try:
            channels = [int(ch.strip()) for ch in channels_str.split(",") if ch.strip()]
            if channels:
                groups[name] = channels
        except ValueError:
            LOGGER.warning("Invalid channel group format: %s", line)

    return groups


class RefossDataCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator for fetching Refoss EM data."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        self.config_entry = config_entry

        self.ip: str = config_entry.data[CONF_DEVICE_IP]
        self.uuid: str = config_entry.data[CONF_UUID]
        self.channels: list[int] = config_entry.data[CONF_CHANNELS]
        self.groups: dict[str, list[int]] = parse_channel_groups(
            config_entry.data.get(CONF_CHANNEL_GROUPS, "")
        )

        # Create DeviceInfo for the API
        device_info = DeviceInfo(
            uuid=self.uuid,
            dev_name=config_entry.data.get(CONF_DEV_NAME, ""),
            device_type=config_entry.data.get(CONF_DEVICE_TYPE, ""),
            firmware=config_entry.data.get(CONF_FIRMWARE, ""),
            hardware=config_entry.data.get(CONF_HARDWARE, ""),
            ip=self.ip,
            mac=config_entry.data.get(CONF_MAC, ""),
            channels=self.channels,
        )

        self.api = RefossApi(device_info)

        super().__init__(
            hass,
            LOGGER,
            name=f"{DOMAIN}_{self.uuid}",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
            config_entry=config_entry,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from device."""
        try:
            # Get data for all channels
            channel_data = await self.api.get_all_channels_data(self.channels)

            # Build result with channel data
            result: dict[str, Any] = {
                "channels": {},
                "groups": {},
            }

            for channel, data in channel_data.items():
                result["channels"][channel] = {
                    "consumed": data.consumed,
                    "returned": data.returned,
                    "total": data.total,
                }

            # Calculate group totals
            for group_name, group_channels in self.groups.items():
                group_consumed = 0.0
                group_returned = 0.0
                group_total = 0.0

                for ch in group_channels:
                    if ch in channel_data:
                        group_consumed += channel_data[ch].consumed
                        group_returned += channel_data[ch].returned
                        group_total += channel_data[ch].total

                result["groups"][group_name] = {
                    "consumed": group_consumed,
                    "returned": group_returned,
                    "total": group_total,
                }

            return result

        except RefossApiError as err:
            raise UpdateFailed(f"Error fetching data: {err}") from err

    async def async_shutdown(self) -> None:
        """Shutdown the coordinator."""
        await self.api.close()
        await super().async_shutdown()
