"""Show selected sensors to a friend's Home Assistant, view only (v1.2.0).

One home always sends its whole list, so a lost message is repaired by the
next one and whatever is missing from the list is gone. Concept:
docs/PLAN_entitaeten_teilen.md
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta
import hashlib
import hmac
import logging
import math
import re
import time
from typing import TYPE_CHECKING, Any

# HA 2026.2 defines the class here, newer versions re-export it.
from homeassistant.components.binary_sensor import BinarySensorDeviceClass  # type: ignore[attr-defined]
from homeassistant.components.sensor.const import (
    DEVICE_CLASS_STATE_CLASSES,
    DEVICE_CLASS_UNITS,
    NON_NUMERIC_DEVICE_CLASSES,
    STATE_CLASS_UNITS,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_FRIENDLY_NAME,
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SIGNAL_FRIENDS_UPDATED, SIGNAL_SHARED_ENTITIES
from .family_alerts import shared_friend
from .flush_store import FlushableStore
from .friends import Friend

if TYPE_CHECKING:
    from .runtime_data import ChatAssistantConfigEntry

_LOGGER = logging.getLogger(__name__)

ACTION = "shared_entities"
CONF_SHARED_ENTITIES = "shared_entities"
KINDS = ("binary_sensor", "sensor")
MAX_ENTITIES = 50
STORE_KEY = f"{DOMAIN}.shared_entities"

HEARTBEAT = 300  # The list goes out at least this often
STALE_AFTER = 900  # Nothing heard for so long: the values are unavailable
FAST_GAP = 5  # On/off sensors
SLOW_GAP = 60  # Measurements
BUSY_RETRY = 20  # The other home had too many lists in a short time
LIST_BURST = 4  # The receiver takes so many lists ...
LIST_WINDOW = 15  # ... within so many seconds
# Home Assistant remembers every removed entity, so a friend must not be able
# to invent new ones without end
MAX_NEW_PER_DAY = 150
OUTDATED_RETRY = 3600  # A friend without this function; its ping comes first
MAX_DAYS = 3650

_ID_RE = re.compile(r"[0-9a-f]{16}")
# No spaces: a unit must not be able to carry a sentence
_UNIT_RE = re.compile(r"(?:[^\W_]|[%°€$£₺₽₴₹₩¥₪฿/²³₂·⋅.*^()\-]){1,16}")
_KNOWN_UNITS = {str(u) for units in DEVICE_CLASS_UNITS.values() for u in units if u}
_NAME_SIGNS = " -.,()"
_NAME_LENGTH = 40
_NO_STATE = (STATE_UNAVAILABLE, STATE_UNKNOWN)


@dataclass(frozen=True, slots=True)
class SharedItem:
    """One sensor as the other home sees it; no state means unavailable."""

    id: str
    kind: str
    name: str
    state: float | bool | None = None
    unit: str | None = None
    device_class: str | None = None
    state_class: str | None = None

    @property
    def shape(self) -> SharedItem:
        """Everything but the value; a change needs a new entity."""
        return replace(self, state=None)


def clean_shared_name(value: object) -> str:
    """Letters, digits and a few signs: names are read by people and by AI."""
    text = "".join(
        c if c.isalnum() or c in _NAME_SIGNS else " "
        for c in str(value or "")
    )
    return " ".join(text.split())[:_NAME_LENGTH].strip()


def _number(value: object) -> float | None:
    """A finite number, whole ones stay whole."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(number) or abs(number) > 1e15:
        return None
    return int(number) if number.is_integer() else number


def _sensor_shape(
    unit: object, device_class: object, state_class: object
) -> tuple[str | None, str | None, str | None]:
    """Keep only what this Home Assistant knows and what fits together.

    The other home may run a newer version, so unknown parts are left out
    instead of refusing the sensor.
    """
    clean_unit = (
        unit
        if isinstance(unit, str) and (unit in _KNOWN_UNITS or _UNIT_RE.fullmatch(unit))
        else None
    )
    known: SensorDeviceClass | None = None
    if isinstance(device_class, str) and device_class in {c.value for c in SensorDeviceClass}:
        known = SensorDeviceClass(device_class)
        units = DEVICE_CLASS_UNITS.get(known)
        if known in NON_NUMERIC_DEVICE_CLASSES or (
            units is not None and clean_unit not in units
        ):
            known = None
    statistics: SensorStateClass | None = None
    if isinstance(state_class, str) and state_class in {c.value for c in SensorStateClass}:
        statistics = SensorStateClass(state_class)
        if (
            known and statistics not in DEVICE_CLASS_STATE_CLASSES.get(known, set())
        ) or clean_unit not in STATE_CLASS_UNITS.get(statistics, {clean_unit}):
            statistics = None
    return (
        clean_unit,
        known.value if known else None,
        statistics.value if statistics else None,
    )


def _binary_class(value: object) -> str | None:
    known = {c.value for c in BinarySensorDeviceClass}
    return value if isinstance(value, str) and value in known else None


def is_shareable(state: State | None) -> bool:
    """On/off sensors and sensors with a number, never text."""
    if state is None:
        return True  # Not there at the moment, its value decides later
    if state.domain == "binary_sensor":
        return True
    if state.domain != "sensor":
        return False
    if state.attributes.get(ATTR_DEVICE_CLASS) in {c.value for c in NON_NUMERIC_DEVICE_CLASSES}:
        return False
    if state.state in _NO_STATE:
        return True
    return _number(state.state) is not None


def parse_items(raw: object) -> dict[str, SharedItem] | None:
    """Read the list of another home; None if anything in it is malformed."""
    if not isinstance(raw, list) or len(raw) > MAX_ENTITIES:
        return None
    items: dict[str, SharedItem] = {}
    for entry in raw:
        if not isinstance(entry, dict):
            return None
        key, kind, name, state = (entry.get(k) for k in ("id", "kind", "name", "state"))
        if (
            not isinstance(key, str)
            or not _ID_RE.fullmatch(key)
            or key in items
            or kind not in KINDS
            or not isinstance(name, str)
            or not name
            or clean_shared_name(name) != name
        ):
            return None
        if kind == "binary_sensor":
            if state is not None and not isinstance(state, bool):
                return None
            items[key] = SharedItem(
                key, kind, name, state, device_class=_binary_class(entry.get("device_class"))
            )
            continue
        if state is not None and (isinstance(state, str) or _number(state) is None):
            return None
        unit, device_class, state_class = _sensor_shape(
            entry.get("unit"), entry.get("device_class"), entry.get("state_class")
        )
        items[key] = SharedItem(
            key, kind, name, _number(state), unit, device_class, state_class
        )
    return items


def _until(value: object) -> float | None:
    """The end as a time stamp; ValueError if it is not one."""
    if value is None:
        return None
    end = None if isinstance(value, str) else _number(value)
    if end is None or end > time.time() + (MAX_DAYS + 2) * 86400:
        raise ValueError("until")
    return end


def end_of_day(value: object) -> float | None:
    """The end of the chosen day in this home; what is no day is over."""
    if not value:
        return None
    try:
        day = date.fromisoformat(str(value)) + timedelta(days=1)
        return dt_util.start_of_local_day(day).timestamp()
    except (OverflowError, ValueError):
        return 0.0


@callback
def own_state(hass: HomeAssistant, reference: str) -> tuple[str | None, State | None]:
    """Entity ID and state behind a saved entry, also after a rename.

    Saved by its entity ID means it was not in the registry. An entry with
    this entity ID is therefore another sensor that nobody has shared.
    """
    registry = er.async_get(hass)
    entity_id = er.async_resolve_entity_id(registry, reference)
    if entity_id == reference and registry.async_get(reference):
        entity_id = None
    return entity_id, hass.states.get(entity_id) if entity_id else None


@callback
def reference_for(hass: HomeAssistant, entity_id: str) -> str:
    """What is saved: the registry ID survives a rename of the entity ID."""
    entry = er.async_get(hass).async_get(entity_id)
    return entry.id if entry else entity_id


@callback
def mirrored_entity_ids(hass: HomeAssistant, entry_id: str) -> list[str]:
    """Entities from friends; they are never passed on to a third home."""
    prefix = f"{entry_id}_shared_"
    return [
        entry.entity_id
        for entry in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
        if entry.unique_id.startswith(prefix)
    ]


class _Outbox:
    """The list for one friend: when to send it, and how that went."""

    def __init__(
        self,
        sharing: EntitySharing,
        friend_id: str,
        references: list[str],
        until: float | None,
    ) -> None:
        self.sharing = sharing
        self.hass = sharing.hass
        self.friend_id = friend_id
        self.references = references
        self.until = until
        self.status = "waiting"
        self._entity_ids: dict[str, str] = {}
        self._sent: dict[str, SharedItem] | None = None
        self._shapes: dict[str, SharedItem] = {}
        self._last = -math.inf
        self._measured = -math.inf  # When the friend last got new measurements
        self._failures = 0
        self._busy = False
        self._due = math.inf
        self._timer: CALLBACK_TYPE | None = None
        self._untrack: CALLBACK_TYPE | None = None

    @property
    def friend(self) -> Friend | None:
        """The friend, as long as the whole household shares it."""
        friend = self.sharing.manager.friends.friends.get(self.friend_id)
        return friend if shared_friend(friend) else None

    @property
    def over(self) -> bool:
        """The chosen day has passed."""
        return self.until is not None and time.time() >= self.until

    @callback
    def narrow(self, settings: Mapping[str, Any]) -> None:
        """Take back at once what is no longer shared; more needs a reload."""
        allowed = set(settings.get("entities", []))
        kept = [reference for reference in self.references if reference in allowed]
        ends = [
            end for end in (self.until, end_of_day(settings.get("until"))) if end is not None
        ]
        until = min(ends, default=None)
        if kept == self.references and until == self.until:
            return
        self.references = kept
        self.until = until
        self.track()
        self.schedule(1)

    @callback
    def start(self) -> None:
        self.track()
        self.schedule(1)

    @callback
    def stop(self) -> None:
        self._cancel()
        if self._untrack:
            self._untrack()
            self._untrack = None

    @callback
    def track(self) -> None:
        """Follow the current entity IDs of the chosen sensors."""
        if self._untrack:
            self._untrack()
            self._untrack = None
        self._entity_ids = {}
        for reference in self.references:
            entity_id, _state = own_state(self.hass, reference)
            if entity_id:
                self._entity_ids[entity_id] = reference
        if self._entity_ids:
            self._untrack = async_track_state_change_event(
                self.hass, list(self._entity_ids), self._changed
            )

    @callback
    def uses(self, *keys: str | None) -> bool:
        """Entity IDs in use, or a registry ID that has come back."""
        return any(key in self._entity_ids or key in self.references for key in keys)

    def _item(self, friend: Friend, entity_id: str) -> SharedItem | None:
        reference = self._entity_ids[entity_id]
        if own_state(self.hass, reference)[0] != entity_id:
            return None  # Another sensor has taken over this entity ID
        state = self.hass.states.get(entity_id)
        entry = er.async_get(self.hass).async_get(entity_id)
        if state is None and entry is None:
            return None  # Deleted
        kind = entity_id.partition(".")[0]
        if kind not in KINDS or entity_id in self.sharing.mirrored:
            return None
        # Never state.name: without a friendly name that is the entity ID
        name = state.attributes.get(ATTR_FRIENDLY_NAME) if state else None
        name = name or (entry and (entry.name or entry.original_name))
        # Without the secret of this friendship nobody can tell what it stands for
        key = hmac.new(
            friend.secret.encode(), reference.encode(), hashlib.sha256
        ).hexdigest()[:16]
        if (state is None or state.state in _NO_STATE) and key in self._shapes:
            # Name and unit may be incomplete now, over there nothing changes
            return self._shapes[key]
        item = self._read(key, kind, clean_shared_name(name) or "Sensor", state)
        if state is not None and state.state not in _NO_STATE:
            self._shapes[key] = item.shape
        return item

    @staticmethod
    def _read(key: str, kind: str, name: str, state: State | None) -> SharedItem:
        item = SharedItem(key, kind, name)
        attributes: Mapping[str, Any] = state.attributes if state else {}
        device_class = attributes.get(ATTR_DEVICE_CLASS)
        if kind == "binary_sensor":
            value = {STATE_ON: True, STATE_OFF: False}.get(state.state) if state else None
            return replace(item, state=value, device_class=_binary_class(device_class))
        unit, sensor_class, state_class = _sensor_shape(
            attributes.get(ATTR_UNIT_OF_MEASUREMENT),
            device_class,
            # Without the time of the reset, the statistics would be wrong
            None if attributes.get("last_reset") else attributes.get("state_class"),
        )
        return replace(
            item,
            state=_number(state.state) if state and is_shareable(state) else None,
            unit=unit,
            device_class=sensor_class,
            state_class=state_class,
        )

    def items(self, friend: Friend) -> dict[str, SharedItem]:
        """The current list; empty once the sharing has ended."""
        if self.over:
            return {}
        found = (self._item(friend, entity_id) for entity_id in self._entity_ids)
        return {item.id: item for item in found if item}

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        friend = self.friend
        if friend is None or self._busy or self._sent is None or self.over:
            return  # The next list has it anyway
        item = self._item(friend, event.data["entity_id"])
        if item is None or self._sent.get(item.id) != item:
            self._plan(item is not None and item.kind == "binary_sensor")

    @callback
    def _plan(self, fast: bool) -> None:
        """On/off sensors soon, measurements a minute after the last ones."""
        now = self.hass.loop.time()
        self.schedule(1 if fast else max(1, self._measured + SLOW_GAP - now), FAST_GAP)

    @callback
    def refresh(self) -> None:
        """Send soon, for example because the friend has just started."""
        if self.status != "ended":
            self.schedule(1, SLOW_GAP)

    @callback
    def schedule(self, delay: float, gap: float = 0) -> None:
        """Send after the delay, but not before the gap since the last list."""
        now = self.hass.loop.time()
        due = max(now + delay, self._last + gap)
        if self.until is not None and (left := self.until - time.time()) > 0:
            due = min(due, now + left + 1)
        if due >= self._due:
            return
        self._cancel()
        self._due = due
        self._timer = async_call_later(self.hass, due - now, self._fire)

    @callback
    def _cancel(self) -> None:
        if self._timer:
            self._timer()
            self._timer = None
        self._due = math.inf

    @callback
    def _fire(self, _now: datetime) -> None:
        self._timer = None
        due, self._due = self._due, math.inf
        if self._busy:
            self.schedule(FAST_GAP)
            return
        self._busy = True
        self.sharing.entry.async_create_background_task(
            self.hass, self._send(due < self._measured + SLOW_GAP), "chatassistant_shared_entities"
        )

    async def _send(self, hold: bool) -> None:
        try:
            await self._deliver(hold)
        finally:
            self._busy = False
            if self._due < self._last + FAST_GAP:
                # Planned while the list was on its way
                self._cancel()
                self.schedule(0, FAST_GAP)

    def _held(self, items: dict[str, SharedItem]) -> dict[str, SharedItem]:
        """Keep the last measurements: a door must not reveal them early."""
        sent = self._sent or {}
        return {
            key: old
            if item.kind == "sensor"
            and (old := sent.get(key))
            and old.shape == item.shape
            else item
            for key, item in items.items()
        }

    async def _deliver(self, hold: bool) -> None:
        manager = self.sharing.manager
        friend = self.friend
        if friend is None or self.friend_id in manager._refused_friends:
            # Forgotten on one of the sides, there is nobody left to tell
            self.status = "refused"
            self.sharing.forget_told(self.friend_id)
            return
        hold = hold and self._sent is not None
        items = self.items(friend)
        if hold:
            items = self._held(items)
        if items:
            self.sharing.remember_told(self.friend_id)
        # Bind to this friendship even if another user saved the same URL.
        result = await manager.remote._async_post_remote(
            friend.url,
            friend.secret,
            ACTION,
            {
                "items": [asdict(item) for item in items.values()],
                "until": self.until,
                "sent_at": self.sharing.stamp(),
            },
            timeout=12,
            queueable=False,
            quiet=True,
        )
        self._last = self.hass.loop.time()
        answer = result if isinstance(result, dict) else {}
        if answer.get("status") == "ok":
            self.status = "ok"
            self._failures = 0
            self._sent = items
            if not hold:
                self._measured = self._last
            if not items:
                self._ended()
                return
            self.schedule(HEARTBEAT)
            self._catch_up(friend)
            return
        self._sent = None
        if answer.get("status") == "unauthorized":
            # Like the ping: stop knocking, its IP ban would count every try
            manager._refused_friends.add(self.friend_id)
            self.status = "refused"
            self.sharing.forget_told(self.friend_id)
            return
        error = answer.get("error")
        if error in ("unsupported_action", "not_shared"):
            self.status = "outdated" if error == "unsupported_action" else "not_shared"
            if not items:
                self._ended()
                return
            self.schedule(OUTDATED_RETRY)
            return
        self._failures += 1
        if error == "rate_limited":
            self.schedule(min(HEARTBEAT, BUSY_RETRY * self._failures))
            return
        # "not_ready": it is just starting
        self.status = "rejected" if error and error != "not_ready" else "unreachable"
        self.schedule(min(HEARTBEAT, SLOW_GAP * self._failures))

    @callback
    def _catch_up(self, friend: Friend) -> None:
        """Something may have changed while the list was on its way."""
        now = self.items(friend)
        sent = self._sent or {}
        changed = [now.get(key) or sent[key] for key in now.keys() | sent.keys()
                   if now.get(key) != sent.get(key)]
        if changed:
            self._plan(any(item.kind == "binary_sensor" for item in changed))

    @callback
    def _ended(self) -> None:
        """The other home has removed everything."""
        self.sharing.forget_told(self.friend_id)
        if self.references and not self.over:
            self.schedule(HEARTBEAT)  # The sensors are missing, not the sharing
        else:
            self.status = "ended"


@dataclass(slots=True)
class SharedHome:
    """What one friend shows us."""

    items: dict[str, SharedItem]
    until: float | None = None
    fresh: bool = False
    stop_stale: CALLBACK_TYPE | None = None
    stop_until: CALLBACK_TYPE | None = None

    @callback
    def stop(self) -> None:
        for cancel in (self.stop_stale, self.stop_until):
            if cancel:
                cancel()
        self.stop_stale = self.stop_until = None


class EntitySharing:
    """Both directions, for the lifetime of one config entry."""

    def __init__(self, hass: HomeAssistant, entry: ChatAssistantConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.manager = entry.runtime_data.session_manager
        self.homes: dict[str, SharedHome] = {}
        self.outboxes: dict[str, _Outbox] = {}
        self.mirrored: set[str] = set()
        self._told: set[str] = set()
        self._arrivals: dict[str, deque[float]] = {}
        self._day = ""
        self._new_today: dict[str, set[str]] = {}
        self._stamp = 0
        self._stamps: dict[str, float] = {}
        remote = self.manager.remote
        if remote.sharing_store is None:
            remote.sharing_store = FlushableStore(hass, 1, STORE_KEY, private=True)
        self._store = remote.sharing_store

    async def async_start(self) -> None:
        """Restore what friends showed us and start sending our own lists."""
        data = await self._store.async_load() or {}
        self._told = {key for key in data.get("told", []) if isinstance(key, str)}
        self._day = data.get("day", "")
        self._new_today = {key: set(ids) for key, ids in data.get("new", {}).items()}
        for friend_id, raw in data.get("homes", {}).items():
            items = parse_items(raw.get("items"))
            until = raw.get("until")
            if items and (until is None or until > time.time()):
                self.homes[friend_id] = SharedHome(items, until)
                self._watch_until(friend_id)
            else:
                self._save()  # Ended while this home was off
        self.manager.remote.sharing = self
        self.entry.async_on_unload(self._stop)
        self.entry.async_on_unload(
            async_dispatcher_connect(self.hass, SIGNAL_FRIENDS_UPDATED, self._friends_changed)
        )
        self._friends_changed()
        # Before that, many sensors are missing and would vanish over there
        self.entry.async_on_unload(async_at_started(self.hass, self._start_sending))

    @callback
    def _start_sending(self, _hass: HomeAssistant) -> None:
        self.mirrored = set(mirrored_entity_ids(self.hass, self.entry.entry_id))
        options: Mapping[str, Mapping[str, Any]] = self.entry.options.get(
            CONF_SHARED_ENTITIES, {}
        )
        for friend_id, settings in options.items():
            self.outboxes[friend_id] = _Outbox(
                self,
                friend_id,
                list(settings.get("entities", []))[:MAX_ENTITIES],
                end_of_day(settings.get("until")),
            )
        for friend_id in self._told - self.outboxes.keys():
            # No longer shared: one empty list takes everything back
            self.outboxes[friend_id] = _Outbox(self, friend_id, [], None)
        for outbox in self.outboxes.values():
            outbox.start()
        self.entry.async_on_unload(
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, self._registry_changed
            )
        )

    @callback
    def narrow(self, options: Mapping[str, Any]) -> None:
        """New options: the reload may take a while or fail, this must not."""
        shared: Mapping[str, Mapping[str, Any]] = options.get(CONF_SHARED_ENTITIES, {})
        for friend_id, outbox in self.outboxes.items():
            outbox.narrow(shared.get(friend_id, {}))

    @callback
    def stamp(self) -> int:
        """Milliseconds, always rising, so the friend can sort our lists."""
        self._stamp = max(self._stamp + 1, int(time.time() * 1000))
        return self._stamp

    @callback
    def _stop(self) -> None:
        self.manager.remote.sharing = None
        for outbox in self.outboxes.values():
            outbox.stop()
        for home in self.homes.values():
            home.stop()

    @callback
    def _registry_changed(self, event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        data = event.data
        other = data.get("old_entity_id") if data["action"] == "update" else None
        if data["action"] == "create":
            # The same sensor again, for example a device that was paired anew
            entry = er.async_get(self.hass).async_get(data["entity_id"])
            other = entry.id if entry else None
        for outbox in self.outboxes.values():
            if outbox.uses(data["entity_id"], other):
                outbox.track()
                outbox.refresh()

    @callback
    def status(self, friend_id: str) -> str:
        """How the last delivery to a friend went, for the options."""
        outbox = self.outboxes.get(friend_id)
        return outbox.status if outbox else "none"

    @callback
    def remember_told(self, friend_id: str) -> None:
        """This home has our entities and must hear about the end."""
        if friend_id not in self._told:
            self._told.add(friend_id)
            self._save()

    @callback
    def forget_told(self, friend_id: str) -> None:
        if friend_id in self._told:
            self._told.discard(friend_id)
            self._save()

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)

    def _data(self) -> dict[str, Any]:
        """Names and kinds for the next start; values are never stored."""
        return {
            "told": sorted(self._told),
            "day": self._day,
            "new": {key: sorted(ids) for key, ids in self._new_today.items()},
            "homes": {
                friend_id: {
                    "until": home.until,
                    "items": [asdict(item.shape) for item in home.items.values()],
                }
                for friend_id, home in self.homes.items()
            },
        }

    @callback
    def friend_seen(self, friend: Friend) -> None:
        """A friend pings right after its start, when it knows no values yet."""
        if outbox := self.outboxes.get(friend.friend_id):
            outbox.refresh()

    @callback
    def _over_allowance(self, friend_id: str, items: dict[str, SharedItem]) -> set[str]:
        """Count sensors we did not have today, also over an end or a restart.

        Returns the new ones if they are too many for today.
        """
        today = dt_util.utcnow().date().isoformat()
        if self._day != today:
            self._day = today
            self._new_today = {}
        old = self.homes.get(friend_id)
        known = {f"{i.kind}_{key}" for key, i in old.items.items()} if old else set()
        seen = self._new_today.get(friend_id, set())
        added = {f"{i.kind}_{key}": key for key, i in items.items()}
        added = {name: key for name, key in added.items() if name not in known | seen}
        if len(seen) + len(added) > MAX_NEW_PER_DAY:
            return set(added.values())
        if added:
            self._new_today[friend_id] = seen | added.keys()
        return set()

    @callback
    def receive(self, friend: Friend | None, data: Mapping[str, Any]) -> dict[str, str]:
        """Take over the whole list of an authenticated friend, or nothing."""
        if friend is None or not shared_friend(friend):
            return {"error": "not_shared"}
        friend_id = friend.friend_id
        now = self.hass.loop.time()
        old = self.homes.get(friend_id)
        arrivals = self._arrivals.setdefault(friend_id, deque(maxlen=LIST_BURST))
        if len(arrivals) == LIST_BURST and now - arrivals[0] < LIST_WINDOW:
            return {"error": "rate_limited"}
        arrivals.append(now)
        items = parse_items(data.get("items"))
        try:
            until = _until(data.get("until"))
        except ValueError:
            items = None
        sent_at = _number(data.get("sent_at", 0))
        if items is None or sent_at is None:
            return {"error": "bad_request"}
        # A list that was on its way for long must not bring back what a newer
        # one has removed. Far older means that the clock over there was set.
        if 0 < self._stamps.get(friend_id, 0) - sent_at < STALE_AFTER * 1000:
            return {"error": "old_list"}
        self._stamps[friend_id] = sent_at
        # Too many new ones: those are refused, what is gone is still gone
        refused = self._over_allowance(friend_id, items)
        answer = {"error": "too_many_new"} if refused else {"status": "ok"}
        items = {key: item for key, item in items.items() if key not in refused}
        if not items or (until is not None and until <= time.time()):
            self._drop(friend_id)
            return answer
        same = (
            old is not None
            and old.until == until
            and {k: i.shape for k, i in old.items.items()}
            == {k: i.shape for k, i in items.items()}
        )
        if old:
            old.stop()
        home = SharedHome(items, until, True)
        self.homes[friend_id] = home

        @callback
        def _stale(_now: datetime) -> None:
            home.stop_stale = None
            home.fresh = False
            async_dispatcher_send(self.hass, SIGNAL_SHARED_ENTITIES)

        home.stop_stale = async_call_later(self.hass, STALE_AFTER, _stale)
        self._watch_until(friend_id)
        if not same:
            self._save()
        async_dispatcher_send(self.hass, SIGNAL_SHARED_ENTITIES)
        return answer

    @callback
    def _watch_until(self, friend_id: str) -> None:
        home = self.homes[friend_id]
        if home.until is None:
            return

        @callback
        def _over(_now: datetime) -> None:
            home.stop_until = None
            self._drop(friend_id)

        home.stop_until = async_track_point_in_utc_time(
            self.hass, _over, dt_util.utc_from_timestamp(home.until)
        )

    @callback
    def _drop(self, friend_id: str) -> None:
        """Forget what a friend showed us; the platforms remove the entities."""
        if home := self.homes.pop(friend_id, None):
            home.stop()
            self._save()
            async_dispatcher_send(self.hass, SIGNAL_SHARED_ENTITIES)

    @callback
    def _friends_changed(self) -> None:
        friends = self.manager.friends.friends
        for friend_id in list(self.homes):
            if not shared_friend(friends.get(friend_id)):
                self._drop(friend_id)
        async_dispatcher_send(self.hass, SIGNAL_SHARED_ENTITIES)
