"""Sensor platform for ChatAssistant."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.loader import async_get_loaded_integration

from .const import DOMAIN, SIGNAL_STATION_UPDATED, SIGNAL_SUMMARY_UPDATED, STATUS_CONNECTED
from .session_manager import SessionManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ChatAssistant sensors from a config entry."""
    manager: SessionManager = hass.data[DOMAIN]["session_manager"]

    entities: list[SensorEntity] = [
        ChatAssistantOnlineStationsSensor(manager, entry.entry_id),
        ChatAssistantActiveCallsSensor(manager, entry.entry_id),
        ChatAssistantLastCallSummarySensor(manager, entry.entry_id),
    ]

    async_add_entities(entities)


class ChatAssistantBaseSensor(SensorEntity):
    """Base class for ChatAssistant sensors."""

    _attr_has_entity_name = True

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        """Initialize the sensor."""
        self._manager = manager
        self._entry_id = entry_id

    @property
    def device_info(self) -> DeviceInfo:
        """Return device registry info."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name="ChatAssistant Hub",
            manufacturer="Home Assistant Community",
            model="ChatAssistant E2EE Intercom",
            sw_version=str(async_get_loaded_integration(self.hass, DOMAIN).version),
        )

    async def async_added_to_hass(self) -> None:
        """Register dispatcher callback when added to hass."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_STATION_UPDATED,
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        """Handle state update from SessionManager."""
        self.async_write_ha_state()


class ChatAssistantOnlineStationsSensor(ChatAssistantBaseSensor):
    """Sensor reporting the number of online ChatAssistant stations."""

    _attr_translation_key = "online_stations"
    _attr_icon = "mdi:tablet-dashboard"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        super().__init__(manager, entry_id)
        self._attr_unique_id = f"{entry_id}_online_stations"

    @property
    def native_value(self) -> int:
        """Return the count of registered stations."""
        return len(self._manager.list_stations())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return station details as attributes."""
        stations = self._manager.list_stations()
        return {
            "stations": stations,
            "station_names": [s["name"] for s in stations],
        }


class ChatAssistantActiveCallsSensor(ChatAssistantBaseSensor):
    """Sensor reporting active ongoing calls."""

    _attr_translation_key = "active_calls"
    _attr_icon = "mdi:phone-in-talk"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        super().__init__(manager, entry_id)
        self._attr_unique_id = f"{entry_id}_active_calls"

    @property
    def native_value(self) -> int:
        """Return the count of stations currently connected in calls."""
        connected_count = sum(
            1 for s in self._manager.list_stations() if s.get("status") == STATUS_CONNECTED
        )
        return connected_count // 2


class ChatAssistantLastCallSummarySensor(ChatAssistantBaseSensor):
    """Sensor reporting the AI summary of the last call or visitor message."""

    _attr_translation_key = "last_call_summary"
    _attr_icon = "mdi:text-box-check-outline"
    _unrecorded_attributes = frozenset({"summary", "transcript"})

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        super().__init__(manager, entry_id)
        self._attr_unique_id = f"{entry_id}_last_call_summary"

    async def async_added_to_hass(self) -> None:
        """Register dispatcher callback when added to hass."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_SUMMARY_UPDATED,
                self._handle_update,
            )
        )

    @property
    def native_value(self) -> str | None:
        """Return the AI summary text (unknown until a summary exists)."""
        summary_info = self._manager.last_call_summary
        if not summary_info:
            return None
        text = str(summary_info.get("summary", "")).strip()
        # State strings are limited to 255 characters
        return (text[:250] + "...") if len(text) > 255 else (text or None)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return detailed summary attributes (transcript is not recorded)."""
        info = self._manager.last_call_summary or {}
        return {
            "summary": info.get("summary", ""),
            "caller": info.get("caller", ""),
            "timestamp": info.get("timestamp", 0),
            "transcript": info.get("transcript", ""),
            "agent_used": info.get("agent_used", ""),
        }
