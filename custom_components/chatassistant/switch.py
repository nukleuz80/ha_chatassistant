"""Switch platform for ChatAssistant: quiet mode per station (v2.31.0)."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SIGNAL_QUIET_STATIONS, SIGNAL_STATION_UPDATED
from .quiet import DURATION_ALWAYS, DURATION_OFF
from .runtime_data import ChatAssistantConfigEntry
from .session_manager import SessionManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """One quiet switch per local station that ever connected."""
    manager: SessionManager = entry.runtime_data.session_manager
    prefix = f"{entry.entry_id}_quiet_"
    known: dict[str, QuietSwitch] = {}

    async def _rename(old: QuietSwitch, station_id: str, name: str) -> None:
        # The translated name is fixed once added: add it again, the
        # registry keeps its entity id and settings
        await old.async_remove()
        new = QuietSwitch(manager, entry.entry_id, station_id, name)
        known[station_id] = new
        async_add_entities([new])

    @callback
    def _sync() -> None:
        stations = {sid: info["name"] for sid, info in manager.quiet.stations.items()}
        new: list[QuietSwitch] = []
        for station_id, name in stations.items():
            current = known.get(station_id)
            if current is None:
                current = QuietSwitch(manager, entry.entry_id, station_id, name)
                known[station_id] = current
                new.append(current)
            elif current.station_name != name and current.hass is not None:
                current.station_name = name
                entry.async_create_background_task(
                    hass, _rename(current, station_id, name), "chatassistant_quiet_rename"
                )
        if new:
            async_add_entities(new)
        registry = er.async_get(hass)
        for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
            if not reg_entry.unique_id.startswith(prefix):
                continue
            station_id = reg_entry.unique_id.removeprefix(prefix)
            if station_id not in stations:
                # Station not seen for 30 days
                known.pop(station_id, None)
                registry.async_remove(reg_entry.entity_id)

    _sync()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_QUIET_STATIONS, _sync))


def _iso(stamp: float | None) -> str | None:
    if not stamp:
        return None
    return datetime.fromtimestamp(stamp, UTC).isoformat()


class QuietSwitch(SwitchEntity):
    """On: calls reach the station without ringtone, announcement or push sound."""

    _attr_has_entity_name = True
    _attr_translation_key = "quiet"
    _attr_should_poll = False

    def __init__(
        self, manager: SessionManager, entry_id: str, station_id: str, name: str
    ) -> None:
        self._manager = manager
        self._entry_id = entry_id
        self.station_id = station_id
        self.station_name = name
        self._attr_unique_id = f"{entry_id}_quiet_{station_id}"
        self._attr_translation_placeholders = {"name": name}

    @property
    def device_info(self) -> DeviceInfo:
        """Belongs to the hub device."""
        return DeviceInfo(identifiers={(DOMAIN, self._entry_id)})

    @property
    def is_on(self) -> bool:
        """True while the station is quiet."""
        return self._manager.quiet.is_quiet(self.station_id)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Station id, end of quiet mode and whether the station is connected."""
        station = self._manager.get_station(self.station_id)
        return {
            "station_id": self.station_id,
            "until": _iso(self._manager.quiet.until(self.station_id)),
            "connected": station is not None,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Quiet until switched off; a duration comes from chatassistant.set_quiet."""
        self._manager.set_station_quiet(self.station_id, DURATION_ALWAYS)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Ring normally again."""
        self._manager.set_station_quiet(self.station_id, DURATION_OFF)

    async def async_added_to_hass(self) -> None:
        """Follow station changes, quiet mode included."""
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_STATION_UPDATED, self._handle_update)
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
