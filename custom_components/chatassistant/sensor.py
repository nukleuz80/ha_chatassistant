"""Sensor platform for ChatAssistant."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .const import (
    CONF_MESSAGE_STATS_ENABLED,
    CONF_STATS_SENSORS,
    DOMAIN,
    SIGNAL_CALL_LOG_UPDATED,
    SIGNAL_MESSAGE_STATS_UPDATED,
    SIGNAL_NIGHT_LIGHT,
    SIGNAL_STATION_UPDATED,
    SIGNAL_SUMMARY_UPDATED,
    STATUS_CONNECTED,
)
from .entity import ChatAssistantEntity
from .messenger import MessengerHub
from .runtime_data import ChatAssistantConfigEntry
from .session_manager import SessionManager
from .shared_entities import Mirror

PARALLEL_UPDATES = 0

STATS_KEYS = (
    "talk_time_today",
    "talk_time_month",
    "calls_today",
    "missed_calls_today",
    "messages_today",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChatAssistantConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ChatAssistant sensors from a config entry."""
    manager: SessionManager = entry.runtime_data.session_manager
    if sharing := manager.remote.sharing:
        sharing.platforms["sensor"] = (SharedSensor, async_add_entities)

    entities: list[SensorEntity] = [
        ChatAssistantOnlineStationsSensor(manager, entry.entry_id),
        ChatAssistantActiveCallsSensor(manager, entry.entry_id),
        ChatAssistantLastCallSummarySensor(manager, entry.entry_id),
        ChatAssistantNightLightSensor(manager, entry.entry_id),
    ]

    options = {**entry.data, **entry.options}
    wanted: set[str] = set()
    if options.get(CONF_STATS_SENSORS, False):
        hub: MessengerHub = entry.runtime_data.messenger_hub
        wanted = set(STATS_KEYS[:4])
        if options.get(CONF_MESSAGE_STATS_ENABLED, False):
            wanted.add("messages_today")
        entities += [
            ChatAssistantStatsSensor(manager, hub, entry.entry_id, key)
            for key in STATS_KEYS
            if key in wanted
        ]
    # Switched off: take the statistics sensors out of the registry as well
    registry = er.async_get(hass)
    for key in STATS_KEYS:
        if key in wanted:
            continue
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
        if entity_id:
            registry.async_remove(entity_id)

    async_add_entities(entities)


class ChatAssistantBaseSensor(ChatAssistantEntity, SensorEntity):
    """Base class for ChatAssistant sensors."""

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
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:tablet-dashboard"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"stations", "station_names"})

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        super().__init__(manager, entry_id, "online_stations")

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
        super().__init__(manager, entry_id, "active_calls")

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
    _attr_entity_registry_enabled_default = False
    _attr_icon = "mdi:text-box-check-outline"
    _unrecorded_attributes = frozenset({"summary", "transcript"})

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        super().__init__(manager, entry_id, "last_call_summary")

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
        """Return the AI summary text (hidden when summary_sensor_privacy is enabled)."""
        if self._manager.summary_sensor_privacy:
            return None
        summary_info = self._manager.last_call_summary
        if not summary_info:
            return None
        text = str(summary_info.get("summary", "")).strip()
        # State strings are limited to 255 characters
        return (text[:250] + "...") if len(text) > 255 else (text or None)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return detailed summary attributes (transcript is not recorded)."""
        if self._manager.summary_sensor_privacy:
            return {"privacy_protected": True}
        info = self._manager.last_call_summary or {}
        return {
            "summary": info.get("summary", ""),
            "caller": info.get("caller", ""),
            "timestamp": info.get("timestamp", 0),
            "transcript": info.get("transcript", ""),
            "agent_used": info.get("agent_used", ""),
        }


class ChatAssistantNightLightSensor(ChatAssistantEntity, SensorEntity):
    """When the timer of the baby monitor switches the next night light off.

    One sensor for all lamps: they are chosen on the device in the nursery and
    change with it, so sensors per lamp would come and go.
    """

    _attr_translation_key = "night_light_off"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"night_lights"})

    def __init__(self, manager: SessionManager, entry_id: str) -> None:
        super().__init__(manager, entry_id, "night_light_off")

    async def async_added_to_hass(self) -> None:
        """Follow the timers of the lamps."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_NIGHT_LIGHT, self.async_write_ha_state
            )
        )

    def _ends(self) -> dict[str, datetime]:
        pending = self._manager.babyphones.nursery.pending()
        return {
            light: dt_util.utc_from_timestamp(round(until))
            for light, until in sorted(pending.items(), key=lambda item: item[1])
        }

    @property
    def native_value(self) -> datetime | None:
        """Return the next end, or nothing without a running timer."""
        return next(iter(self._ends().values()), None)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the end for every lamp, the next one first."""
        return {
            "night_lights": {
                light: until.isoformat() for light, until in self._ends().items()
            }
        }


def _start_of_month(now: datetime) -> datetime:
    return dt_util.start_of_local_day(now).replace(day=1)


class ChatAssistantStatsSensor(ChatAssistantBaseSensor):
    """Call log and message counter figures for dashboards (v2.23.0)."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(
        self, manager: SessionManager, hub: MessengerHub, entry_id: str, key: str
    ) -> None:
        super().__init__(manager, entry_id, key)
        self._hub = hub
        self._key = key
        self._attr_translation_key = key
        if key.startswith("talk_time"):
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = UnitOfTime.MINUTES
            self._attr_suggested_display_precision = 0
        self._attr_icon = {
            "talk_time_today": "mdi:timer-outline",
            "talk_time_month": "mdi:calendar-month-outline",
            "calls_today": "mdi:phone-check-outline",
            "missed_calls_today": "mdi:phone-missed-outline",
            "messages_today": "mdi:message-text-outline",
        }[key]

    async def async_added_to_hass(self) -> None:
        """Follow the call log, the counter and midnight."""
        signal = (
            SIGNAL_MESSAGE_STATS_UPDATED if self._key == "messages_today" else SIGNAL_CALL_LOG_UPDATED
        )
        self.async_on_remove(async_dispatcher_connect(self.hass, signal, self._handle_update))
        self.async_on_remove(
            async_track_time_change(self.hass, self._midnight, hour=0, minute=0, second=1)
        )

    @callback
    def _midnight(self, _now: datetime) -> None:
        self.async_write_ha_state()

    def _records(self, since: float) -> list[dict[str, Any]]:
        return [
            r
            for r in self._manager.call_log.records(None, None, True)
            if (r.get("ended") or r.get("started") or 0) >= since
        ]

    @property
    def native_value(self) -> float | int:
        """Return the figure for today or this month."""
        now = dt_util.now()
        if self._key == "messages_today":
            totals = self._hub.stats.totals(now.date().isoformat())
            return totals["in"] + totals["out"]
        start = _start_of_month(now) if self._key == "talk_time_month" else dt_util.start_of_local_day(now)
        records = self._records(start.timestamp())
        answered = [r for r in records if r.get("status") == "answered"]
        if self._key.startswith("talk_time"):
            return round(sum(int(r.get("talk_s") or 0) for r in answered) / 60, 1)
        if self._key == "calls_today":
            return len(answered)
        return sum(1 for r in records if r.get("status") == "missed")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """A few details for cards and automations."""
        now = dt_util.now()
        if self._key == "messages_today":
            totals = self._hub.stats.totals(now.date().isoformat())
            return {"received": totals["in"], "sent": totals["out"]}
        start = _start_of_month(now) if self._key == "talk_time_month" else dt_util.start_of_local_day(now)
        records = self._records(start.timestamp())
        if self._key == "missed_calls_today":
            missed = [r for r in records if r.get("status") == "missed"]
            last = missed[0] if missed else None
            lookup = self._manager.phone.phonebook.lookup
            return {"last_caller": _caller_name(last, lookup) if last else None}
        answered = [r for r in records if r.get("status") == "answered"]
        return {"calls": len(answered)} if self._key.startswith("talk_time") else {}


def _caller_name(
    record: dict[str, Any], lookup: Callable[[str], str]
) -> str | None:
    """Who called, readable by every user: a landline number never gets in."""
    caller = record.get("caller")
    if str(caller).startswith("tel:"):
        return lookup(str(caller)[4:]) or None
    for part in record.get("participants") or []:
        if part.get("id") == caller:
            name: str | None = part.get("name")
            return name
    return caller


class SharedSensor(Mirror, SensorEntity):
    """Numeric reading without access to the source device."""

    _attr_icon = "mdi:chart-line"

    @property
    def native_value(self) -> float | None:
        value = self.reading.value
        return value if isinstance(value, (float, int)) else None

    @property
    def native_unit_of_measurement(self) -> str | None:
        return self.reading.unit

    @property
    def device_class(self) -> SensorDeviceClass | None:
        value = self.reading.device_class
        return SensorDeviceClass(value) if value else None

    @property
    def state_class(self) -> SensorStateClass | None:
        value = self.reading.state_class
        return SensorStateClass(value) if value else None
