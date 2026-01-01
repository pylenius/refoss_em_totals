"""Sensor entities for Refoss EM Totals."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_DEV_NAME,
    CONF_DEVICE_TYPE,
    CONF_FIRMWARE,
    CONF_HARDWARE,
    CONF_MAC,
    CONF_UUID,
    DOMAIN,
)
from .coordinator import RefossDataCoordinator


@dataclass(frozen=True, kw_only=True)
class RefossSensorDescription(SensorEntityDescription):
    """Sensor entity description for Refoss."""

    value_key: str  # "consumed", "returned", or "total"


SENSOR_TYPES: tuple[RefossSensorDescription, ...] = (
    RefossSensorDescription(
        key="consumed",
        translation_key="consumed",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_display_precision=0,
        suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_key="consumed",
    ),
    RefossSensorDescription(
        key="returned",
        translation_key="returned",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_display_precision=0,
        suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_key="returned",
    ),
    RefossSensorDescription(
        key="total",
        translation_key="total",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        suggested_display_precision=0,
        suggested_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_key="total",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Refoss EM sensors."""
    coordinator: RefossDataCoordinator = hass.data[DOMAIN][config_entry.entry_id]

    entities: list[SensorEntity] = []

    # Create per-channel sensors
    for channel in coordinator.channels:
        for description in SENSOR_TYPES:
            entities.append(
                RefossChannelSensor(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    description=description,
                    channel=channel,
                )
            )

    # Create group sensors
    for group_name in coordinator.groups:
        for description in SENSOR_TYPES:
            entities.append(
                RefossGroupSensor(
                    coordinator=coordinator,
                    config_entry=config_entry,
                    description=description,
                    group_name=group_name,
                )
            )

    async_add_entities(entities)


class RefossBaseSensor(CoordinatorEntity[RefossDataCoordinator], SensorEntity):
    """Base sensor for Refoss EM."""

    entity_description: RefossSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: RefossDataCoordinator,
        config_entry: ConfigEntry,
        description: RefossSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description

        # Device info
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, config_entry.data[CONF_UUID])},
            name=config_entry.data.get(CONF_DEV_NAME, "Refoss EM"),
            manufacturer="Refoss",
            model=config_entry.data.get(CONF_DEVICE_TYPE, "EM").upper(),
            sw_version=config_entry.data.get(CONF_FIRMWARE),
            hw_version=config_entry.data.get(CONF_HARDWARE),
        )

        # Add MAC to connections if available
        mac = config_entry.data.get(CONF_MAC)
        if mac:
            self._attr_device_info["connections"] = {("mac", mac)}


class RefossChannelSensor(RefossBaseSensor):
    """Sensor for a specific channel."""

    def __init__(
        self,
        coordinator: RefossDataCoordinator,
        config_entry: ConfigEntry,
        description: RefossSensorDescription,
        channel: int,
    ) -> None:
        """Initialize the channel sensor."""
        super().__init__(coordinator, config_entry, description)
        self._channel = channel

        self._attr_unique_id = (
            f"{config_entry.data[CONF_UUID]}_channel_{channel}_{description.key}"
        )
        self._attr_translation_placeholders = {"channel": str(channel)}

    @property
    def name(self) -> str:
        """Return the name of the sensor."""
        return f"Channel {self._channel} {self.entity_description.key.title()}"

    @property
    def native_value(self) -> float | None:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None

        channels = self.coordinator.data.get("channels", {})
        channel_data = channels.get(self._channel, {})
        return channel_data.get(self.entity_description.value_key)


class RefossGroupSensor(RefossBaseSensor):
    """Sensor for a channel group."""

    def __init__(
        self,
        coordinator: RefossDataCoordinator,
        config_entry: ConfigEntry,
        description: RefossSensorDescription,
        group_name: str,
    ) -> None:
        """Initialize the group sensor."""
        super().__init__(coordinator, config_entry, description)
        self._group_name = group_name

        self._attr_unique_id = (
            f"{config_entry.data[CONF_UUID]}_group_{group_name}_{description.key}"
        )

    @property
    def name(self) -> str:
        """Return the name of the sensor."""
        # Capitalize group name nicely
        display_name = self._group_name.replace("_", " ").title()
        return f"{display_name} {self.entity_description.key.title()}"

    @property
    def native_value(self) -> float | None:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None

        groups = self.coordinator.data.get("groups", {})
        group_data = groups.get(self._group_name, {})
        return group_data.get(self.entity_description.value_key)
