"""Switch platform for ChatAssistant: quiet mode and sleep music."""
from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.components.switch.const import SwitchDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from .babyphone_entity import BabyphoneMusicEntity
from .const import SIGNAL_QUIET_STATIONS, SIGNAL_STATION_UPDATED
from .entity import ChatAssistantEntity
from .quiet import DURATION_ALWAYS, DURATION_OFF
from .runtime_data import ChatAssistantConfigEntry
from .session_manager import SessionManager
from .shared_entities import ControlMirror

# Serialize quiet mode actions that write to the shared station store.
PARALLEL_UPDATES = 1


def _station_names(manager: SessionManager) -> dict[str, str]:
    """Keep unique labels intact and disambiguate duplicates deterministically."""
    labels = {
        sid: info.get("label", info["name"]) if manager.show_user_name else info["name"]
        for sid, info in manager.quiet.stations.items()
    }
    counts = Counter(name.casefold() for name in labels.values())
    used = set(counts)
    for sid in sorted(labels):
        name = labels[sid]
        if counts[name.casefold()] == 1:
            continue
        candidate = f"{name} [{sid[-6:]}]"
        index = 1
        while candidate.casefold() in used:
            index += 1
            candidate = f"{name} [{sid[-6:]}-{index}]"
        used.add(candidate.casefold())
        labels[sid] = candidate
    return labels


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """One quiet switch per local station seen within the last 30 days."""
    manager: SessionManager = entry.runtime_data.session_manager
    if sharing := manager.remote.sharing:
        sharing.platforms["switch"] = (SharedSwitch, async_add_entities)
    prefix = f"{entry.entry_id}_quiet_"
    known: dict[str, QuietSwitch] = {}

    async def _rename(old: QuietSwitch) -> None:
        # The translated name is fixed once added: add it again, the
        # registry keeps its entity id and settings
        await old.async_remove()
        if known.get(old.station_id) is not old:
            return
        new = QuietSwitch(manager, entry.entry_id, old.station_id, old.station_name)
        known[old.station_id] = new
        async_add_entities([new])

    @callback
    def _sync() -> None:
        stations = _station_names(manager)
        for sid in known.keys() - stations.keys():
            known.pop(sid)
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
                    hass, _rename(current), "chatassistant_quiet_rename"
                )
        if new:
            async_add_entities(new)
        registry = er.async_get(hass)
        for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
            if not reg_entry.unique_id.startswith(prefix):
                continue
            station_id = reg_entry.unique_id.removeprefix(prefix)
            if station_id not in stations:
                registry.async_remove(reg_entry.entity_id)

    @callback
    def _maintain(_now: datetime) -> None:
        manager.stations.maintain_quiet_stations()

    async_add_entities([BabyphoneMusicSwitch(manager, entry.entry_id)])
    manager.stations.maintain_quiet_stations()
    _sync()
    entry.async_on_unload(async_track_time_interval(hass, _maintain, timedelta(hours=1)))
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_QUIET_STATIONS, _sync))


class BabyphoneMusicSwitch(BabyphoneMusicEntity, SwitchEntity):
    """Start and stop the sleep music where a media player is no choice."""

    _attr_translation_key = "babyphone_music"
    _attr_device_class = SwitchDeviceClass.SWITCH

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        super().__init__(manager, entry_id, "babyphone_music_switch")

    @property
    def is_on(self) -> bool | None:
        """Return whether music is playing in the nursery."""
        music = self._music
        return music["playing"] if music else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Start the music."""
        self._command("play")

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stop the music."""
        self._command("stop")


def _iso(stamp: float | None) -> str | None:
    if not stamp:
        return None
    return datetime.fromtimestamp(stamp, UTC).isoformat()


class QuietSwitch(ChatAssistantEntity, SwitchEntity):
    """On: calls reach the station without ringtone, announcement or push sound."""

    _attr_translation_key = "quiet"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(
        self, manager: SessionManager, entry_id: str, station_id: str, name: str
    ) -> None:
        super().__init__(manager, entry_id, f"quiet_{station_id}")
        self.station_id = station_id
        self.station_name = name
        self._attr_translation_placeholders = {"name": name}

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

    async def async_removed_from_registry(self) -> None:
        """Forget a deleted offline station, but never a temporary disconnect."""
        if (
            self.station_id in self._manager.quiet.stations
            and self._manager.get_station(self.station_id) is None
        ):
            self._manager.quiet.forget({self.station_id})

    async def async_added_to_hass(self) -> None:
        """Follow station changes, quiet mode included."""
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_STATION_UPDATED, self._handle_update)
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()


class SharedSwitch(ControlMirror, SwitchEntity):
    """Only the sharing home reports state changes."""

    _attr_icon = "mdi:toggle-switch-outline"

    @property
    def is_on(self) -> bool | None:
        value = self.reading.value
        return value if isinstance(value, bool) else None

    async def async_turn_on(self, **kwargs: object) -> None:
        await self.command("on")

    async def async_turn_off(self, **kwargs: object) -> None:
        await self.command("off")
