"""Config flow for Refoss EM Totals."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .api import DeviceInfo, discover_device
from .const import (
    CONF_CHANNEL_GROUPS,
    CONF_CHANNELS,
    CONF_DEV_NAME,
    CONF_DEVICE_IP,
    CONF_DEVICE_TYPE,
    CONF_FIRMWARE,
    CONF_HARDWARE,
    CONF_MAC,
    CONF_UUID,
    DOMAIN,
    LOGGER,
)


class RefossEMConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow for Refoss EM Totals."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._device_info: DeviceInfo | None = None
        self._ip: str = ""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Get the options flow for this handler."""
        return RefossEMOptionsFlow(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle user step - IP input."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._ip = user_input[CONF_DEVICE_IP].strip()
            LOGGER.info("Attempting to discover device at %s", self._ip)

            # Try to discover device
            try:
                device_info = await discover_device(self._ip)
                LOGGER.info("Discovery result: %s", device_info)
            except Exception as err:
                LOGGER.error("Discovery exception: %s", err)
                device_info = None

            if device_info is None:
                LOGGER.warning("Discovery failed - device_info is None")
                errors["base"] = "cannot_connect"
            else:
                self._device_info = device_info

                # Check if already configured
                await self.async_set_unique_id(device_info.uuid)
                self._abort_if_unique_id_configured()

                return await self.async_step_confirm()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_DEVICE_IP): str,
                }
            ),
            errors=errors,
        )

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm device and configure channel groups."""
        if self._device_info is None:
            return await self.async_step_user()

        if user_input is not None:
            # Create the config entry
            return self.async_create_entry(
                title=f"{self._device_info.device_type.upper()} ({self._ip})",
                data={
                    CONF_DEVICE_IP: self._ip,
                    CONF_UUID: self._device_info.uuid,
                    CONF_DEVICE_TYPE: self._device_info.device_type,
                    CONF_CHANNELS: self._device_info.channels,
                    CONF_FIRMWARE: self._device_info.firmware,
                    CONF_HARDWARE: self._device_info.hardware,
                    CONF_MAC: self._device_info.mac,
                    CONF_DEV_NAME: self._device_info.dev_name,
                    CONF_CHANNEL_GROUPS: user_input.get(CONF_CHANNEL_GROUPS, ""),
                },
            )

        # Show device info and channel groups input
        channels_str = ", ".join(str(ch) for ch in self._device_info.channels)

        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_CHANNEL_GROUPS, default=""): str,
                }
            ),
            description_placeholders={
                "device_type": self._device_info.device_type.upper(),
                "firmware": self._device_info.firmware,
                "hardware": self._device_info.hardware,
                "mac": self._device_info.mac,
                "channels": channels_str,
                "channel_count": str(len(self._device_info.channels)),
            },
        )


class RefossEMOptionsFlow(OptionsFlow):
    """Options flow for Refoss EM Totals."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle options flow."""
        if user_input is not None:
            # Update config entry with new channel groups
            new_data = {**self.config_entry.data}
            new_data[CONF_CHANNEL_GROUPS] = user_input.get(CONF_CHANNEL_GROUPS, "")

            self.hass.config_entries.async_update_entry(
                self.config_entry,
                data=new_data,
            )

            # Reload the integration
            await self.hass.config_entries.async_reload(self.config_entry.entry_id)

            return self.async_create_entry(title="", data={})

        current_groups = self.config_entry.data.get(CONF_CHANNEL_GROUPS, "")
        channels = self.config_entry.data.get(CONF_CHANNELS, [])
        channels_str = ", ".join(str(ch) for ch in channels)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_CHANNEL_GROUPS, default=current_groups): str,
                }
            ),
            description_placeholders={
                "channels": channels_str,
            },
        )
