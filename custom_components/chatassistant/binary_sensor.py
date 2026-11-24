"""Binary sensor platform for ChatAssistant."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.loader import async_get_loaded_integration

from .const import DOMAIN, SIGNAL_STATION_UPDATED, STATUS_RINGING
from .session_manager import SessionManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ChatAssistant binary sensors from a config entry."""
    manager: SessionManager = hass.data[DOMAIN]["session_manager"]
    async_add_entities([ChatAssistantRingingBinarySensor(manager, entry.entry_id)])


class ChatAssistantRingingBinarySensor(BinarySensorEntity):
    """Binary sensor indicating if an intercom call is ringing anywhere in the house."""

    _attr_has_entity_name = True
    _attr_translation_key = "ringing"
    _attr_icon = "mdi:phone-ring"

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        self._manager = manager
        self._entry_id = entry_id
        self._attr_unique_id = f"{entry_id}_ringing"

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

    @property
    def is_on(self) -> bool:
        """Return true if any station is currently in ringing state."""
        return any(
            s.get("status") == STATUS_RINGING for s in self._manager.list_stations()
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return ringing details."""
        ringing_stations = [
            s for s in self._manager.list_stations() if s.get("status") == STATUS_RINGING
        ]
        return {
            "ringing_stations": ringing_stations,
        }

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
