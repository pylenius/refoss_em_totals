"""API client for Refoss EM devices using refoss-ha library."""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any

from refoss_ha.device import DeviceInfo as RefossDeviceInfo

from .const import (
    LOGGER,
    NAMESPACE_CONSUMPTIONH,
)


@dataclass
class DeviceInfo:
    """Device information."""

    uuid: str
    dev_name: str
    device_type: str
    firmware: str
    hardware: str
    ip: str
    mac: str
    channels: list[int]


@dataclass
class ChannelData:
    """Channel consumption data."""

    channel: int
    consumed: float  # Sum of positive hourly values (Wh)
    returned: float  # Sum of negative hourly values as positive (Wh)
    total: float  # Net total (Wh)


class RefossApiError(Exception):
    """Base exception for API errors."""


class RefossConnectionError(RefossApiError):
    """Connection error."""


class RefossApi:
    """API client for Refoss EM devices using refoss-ha library."""

    def __init__(self, device_info: DeviceInfo) -> None:
        """Initialize the API client."""
        self.device_info = device_info
        self._refoss_device_info: RefossDeviceInfo | None = None

    def _get_refoss_device_info(self) -> RefossDeviceInfo:
        """Get or create RefossDeviceInfo for API calls."""
        if self._refoss_device_info is None:
            self._refoss_device_info = RefossDeviceInfo(
                uuid=self.device_info.uuid,
                dev_name=self.device_info.dev_name,
                device_type=self.device_info.device_type,
                dev_soft_ware=self.device_info.firmware,
                dev_hard_ware=self.device_info.hardware,
                ip=self.device_info.ip,
                port="80",
                mac=self.device_info.mac,
                sub_type="eu",
                channels=json.dumps(self.device_info.channels),
            )
        return self._refoss_device_info

    async def close(self) -> None:
        """Close the session (no-op for refoss-ha)."""

    async def _request(
        self, method: str, namespace: str, payload: dict[str, Any], timeout: int = 20
    ) -> dict[str, Any]:
        """Make API request using refoss-ha library."""
        device_info = self._get_refoss_device_info()

        try:
            result = await device_info.async_execute_cmd(
                device_uuid=self.device_info.uuid,
                method=method,
                namespace=namespace,
                payload=payload,
                timeout=timeout,
            )

            if result is None:
                raise RefossConnectionError(f"No response from device {self.device_info.ip}")

            return result

        except asyncio.TimeoutError as err:
            raise RefossConnectionError(f"Timeout connecting to {self.device_info.ip}") from err
        except Exception as err:
            raise RefossConnectionError(f"Connection error: {err}") from err

    async def get_consumption_data(self, channel: int) -> ChannelData:
        """Get consumption data for a channel."""
        result = await self._request(
            "GET",
            NAMESPACE_CONSUMPTIONH,
            {"consumptionH": [{"channel": channel}]},
        )

        payload = result.get("payload", {})
        consumption_data = payload.get("consumptionH", [])

        if not consumption_data:
            raise RefossApiError(f"No data for channel {channel}")

        ch_data = consumption_data[0]
        hourly_data = ch_data.get("data", [])

        # Calculate consumed (positive) and returned (negative) from hourly data
        consumed = sum(e["value"] for e in hourly_data if e["value"] > 0)
        returned = abs(sum(e["value"] for e in hourly_data if e["value"] < 0))
        # Total is net energy: consumed - returned
        total = consumed - returned

        return ChannelData(
            channel=channel,
            consumed=consumed,
            returned=returned,
            total=total,
        )

    async def get_all_channels_data(self, channels: list[int]) -> dict[int, ChannelData]:
        """Get consumption data for all channels."""
        data: dict[int, ChannelData] = {}

        for channel in channels:
            try:
                channel_data = await self.get_consumption_data(channel)
                data[channel] = channel_data
                # Small delay between requests to avoid overwhelming device
                await asyncio.sleep(0.3)
            except RefossApiError as err:
                LOGGER.warning("Failed to get data for channel %d: %s", channel, err)

        return data


async def discover_device(ip: str, timeout: int = 3) -> DeviceInfo | None:
    """Discover device at IP address using UDP protocol.

    Sends a UDP discovery packet directly to the device IP and waits for response.
    This doesn't require knowing the device UUID beforehand.
    """
    import socket

    LOGGER.debug("Starting UDP discovery for device at %s", ip)

    # Create UDP socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.setblocking(False)

    # Discovery message (same as refoss-ha library uses)
    message = json.dumps({"id": "48cbd88f969eb3c486085cfe7b5eb1e4", "devName": "*"})

    result = None

    # Retry up to 3 times with 15s delay (device rate limits easily)
    for attempt in range(3):
        if attempt > 0:
            await asyncio.sleep(15)

        try:
            # Send directly to device IP on port 9988
            sock.sendto(message.encode("utf-8"), (ip, 9988))
            LOGGER.debug("Sent UDP discovery to %s:9988 (attempt %d)", ip, attempt + 1)

            # Wait for response with asyncio
            loop = asyncio.get_event_loop()
            try:
                data, addr = await asyncio.wait_for(
                    loop.run_in_executor(None, lambda: sock.recvfrom(4096)),
                    timeout=timeout
                )
                if addr[0] == ip:
                    result = json.loads(data.decode("utf-8"))
                    LOGGER.debug("Got UDP response from %s", ip)
                    break
            except asyncio.TimeoutError:
                LOGGER.debug("UDP timeout on attempt %d", attempt + 1)
                continue

        except Exception as err:
            LOGGER.debug("UDP attempt %d failed: %s", attempt + 1, err)

    sock.close()

    # If UDP failed, try HTTP as fallback
    if result is None:
        LOGGER.debug("UDP discovery failed, trying HTTP fallback for %s", ip)
        result = await _discover_device_http(ip, timeout)

    if result is None:
        return None

    # Extract device info - UDP response format
    uuid = result.get("uuid", "")
    device_type = result.get("deviceType", "") or result.get("devName", "")
    channels_str = result.get("channels", "[]")

    # Parse channels
    try:
        if isinstance(channels_str, str):
            channels = json.loads(channels_str)
        else:
            channels = channels_str
    except (json.JSONDecodeError, TypeError):
        # Fallback based on device type
        if device_type == "em06":
            channels = [1, 2, 3, 4, 5, 6]
        elif device_type == "em16":
            channels = list(range(1, 17))
        else:
            channels = [1, 2, 3, 4, 5, 6]

    LOGGER.info("Discovered device: type=%s, uuid=%s", device_type, uuid[:20] if uuid else "empty")

    return DeviceInfo(
        uuid=uuid,
        dev_name=result.get("devName", device_type),
        device_type=device_type,
        firmware=result.get("devSoftWare", "") or result.get("firmware", ""),
        hardware=result.get("devHardWare", "") or result.get("hardware", ""),
        ip=ip,
        mac=result.get("mac", ""),
        channels=channels,
    )


async def _discover_device_http(ip: str, timeout: int = 10) -> dict | None:
    """HTTP fallback discovery - requires device UUID to be known.

    This is a fallback when UDP doesn't work. It tries with a placeholder UUID
    which may work on some firmware versions.
    """
    import hashlib
    import time

    import aiohttp

    # Try with a generic/placeholder UUID - device may respond with its real info
    placeholder_uuid = "00000000000000000000000000000000"

    message_id = "48cbd88f969eb3c486085cfe7b5eb1e4"
    timestamp = int(time.time())
    sign = hashlib.md5(f"{message_id}{timestamp}".encode("utf8")).hexdigest().lower()

    data = {
        "header": {
            "from": "/app/TEST1234567890AB/subscribe",
            "messageId": message_id,
            "method": "GET",
            "namespace": "Appliance.System.All",
            "payloadVersion": 1,
            "sign": sign,
            "timestamp": timestamp,
            "triggerSrc": "HA",
            "uuid": placeholder_uuid,
        },
        "payload": {},
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"http://{ip}:80/public",
                json=data,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as response:
                result = await response.json()

                # Convert HTTP response format to UDP-like format
                header = result.get("header", {})
                payload = result.get("payload", {})
                all_data = payload.get("all", {})
                system = all_data.get("system", {})
                hardware = system.get("hardware", {})
                firmware = system.get("firmware", {})

                device_type = hardware.get("type", "")

                # Determine channels based on device type
                if device_type == "em06":
                    channels = [1, 2, 3, 4, 5, 6]
                elif device_type == "em16":
                    channels = list(range(1, 17))
                else:
                    channels = [1, 2, 3, 4, 5, 6]

                return {
                    "uuid": header.get("uuid", ""),
                    "deviceType": device_type,
                    "devName": device_type,
                    "devSoftWare": firmware.get("version", ""),
                    "devHardWare": hardware.get("version", ""),
                    "mac": hardware.get("macAddress", ""),
                    "channels": channels,
                }
    except Exception as err:
        LOGGER.debug("HTTP fallback failed: %s", err)
        return None
