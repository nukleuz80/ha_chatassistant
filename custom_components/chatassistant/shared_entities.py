from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, time, timedelta
import hmac
import json
import logging
import math
import re
import secrets
from typing import TYPE_CHECKING, NotRequired, TypedDict

from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components.cover import CoverEntityFeature, CoverState
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.components.sensor.const import (
    DEVICE_CLASS_STATE_CLASSES,
    DEVICE_CLASS_UNITS,
    NON_NUMERIC_DEVICE_CLASSES,
    STATE_CLASS_UNITS,
)
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import (
    async_track_entity_registry_updated_event,
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util, slugify

from .const import DOMAIN, SIGNAL_FRIENDS_UPDATED
from .family_alerts import shared_friend
from .flush_store import FlushableStore
from .friends import Friend
from .messenger.base import AvailabilityLogger
from .texts import home_text

if TYPE_CHECKING:
    from homeassistant.auth.models import User
    from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass

    from .runtime_data import ChatAssistantConfigEntry
else:
    # HA 2026.2 defines the class here. Later versions re-export it.
    from homeassistant.components.binary_sensor import BinarySensorDeviceClass

_LOGGER = logging.getLogger(__name__)
SHARING = "shared_entities"
CONTROL = "shared_control"
EVENT_CONTROL = f"{DOMAIN}_shared_control"
CONTROL_DOMAINS = ("light", "switch", "input_boolean", "fan", "cover")
_ACTIONS = {"on": "turn_on", "off": "turn_off"}
_COVER_ACTIONS = {"open": "open_cover", "close": "close_cover", "stop": "stop_cover"}
_COVER_FEATURES = {
    "open": CoverEntityFeature.OPEN,
    "close": CoverEntityFeature.CLOSE,
    "stop": CoverEntityFeature.STOP,
}
_COVER_MASK = sum(_COVER_FEATURES.values())
_MIRROR_CONTROLS = ("switch", "cover")
_EXCLUDED = ("door", "garage", "gate")
LIMIT = 50
_MAX_BYTES = 24 * 1024
# HA also retains deleted registry entries. Bound churn, not just live IDs.
_DAILY_ADDITIONS = 3 * LIMIT
_BINARY = "binary_sensor"
_SENSOR = "sensor"
_MIN_INTERVAL = timedelta(seconds=5)
_MINUTE = timedelta(minutes=1)
_REFRESH = timedelta(minutes=5)
_STALE = timedelta(minutes=15)
_UNITS = set().union(*DEVICE_CLASS_UNITS.values())
_FIELDS = {"key", "domain", "name", "value", "device_class", "unit", "state_class"}
_COVER_FIELDS = _FIELDS | {"cover_features"}


def deadline(day: str | None) -> int | None:
    """Exclusive instant after the last local calendar day, including DST changes."""
    if not day:
        return None
    tomorrow = date.fromisoformat(day) + timedelta(days=1)
    midnight = datetime.combine(tomorrow, time.min, dt_util.get_default_time_zone())
    return int(midnight.timestamp())


@dataclass(frozen=True)
class Reading:
    """Only numeric, binary and fixed cover states. None means unavailable."""

    key: str
    domain: str
    name: str
    value: float | bool | str | None
    device_class: str | None
    unit: str | None
    state_class: str | None
    cover_features: int = 0

    def fields(self) -> dict[str, object]:
        """Keep view-only snapshots compatible with older receivers."""
        fields = asdict(self)
        if self.domain != "cover":
            del fields["cover_features"]
        return fields

    def actions(self) -> list[str]:
        if self.domain == "cover":
            return [
                op for op, flag in _COVER_FEATURES.items() if self.cover_features & flag
            ]
        return list(_ACTIONS) if self.domain == "switch" else []

    def valid(self) -> bool:
        if not (
            _opaque(self.key)
            and type(self.cover_features) is int
            and not self.cover_features & ~_COVER_MASK
            and isinstance(self.name, str)
            and 1 <= len(self.name) <= 40
            and self.name.strip()
            and all(c.isalpha() or c.isdecimal() or c in " -.,()" for c in self.name)
            and all(
                x is None or isinstance(x, str)
                for x in (self.device_class, self.unit, self.state_class)
            )
        ):
            return False
        if self.domain in _MIRROR_CONTROLS:
            return (
                self.unit is None
                and self.state_class is None
                and self.device_class is None
                and (
                    self.value is None
                    or (self.domain == "switch" and isinstance(self.value, bool))
                    or (self.domain == "cover" and self.value in CoverState)
                )
            )
        if self.domain == _BINARY:
            return (
                (self.value is None or isinstance(self.value, bool))
                and self.unit is None
                and self.state_class is None
                and (
                    self.device_class is None
                    or self.device_class in BinarySensorDeviceClass
                )
            )
        if self.domain != _SENSOR or (
            self.value is not None
            and (
                not isinstance(self.value, (int, float))
                or isinstance(self.value, bool)
                or not math.isfinite(self.value)
                or len(str(self.value)) > 255
            )
        ):
            return False
        if self.state_class is not None:
            if self.state_class not in SensorStateClass:
                return False
            units = STATE_CLASS_UNITS.get(SensorStateClass(self.state_class))
            if units is not None and self.unit not in units:
                return False
        if self.device_class is None:
            return self.unit is None or self.unit in _UNITS
        if self.device_class not in SensorDeviceClass:
            return False
        kind = SensorDeviceClass(self.device_class)
        return (
            kind not in NON_NUMERIC_DEVICE_CLASSES
            and self.unit in DEVICE_CLASS_UNITS.get(kind, set())
            and (
                self.state_class is None
                or self.state_class in DEVICE_CLASS_STATE_CLASSES.get(kind, set())
            )
        )


def _opaque(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{32}", value) is not None


def _parse(data: Mapping[str, object]) -> tuple[int | None, list[Reading]]:
    """Validate a whole snapshot before making any change to the registry."""
    items = data.get("entities")
    end = data.get("expires")
    session = data.get("session")
    if (
        data.keys() - {"action", "entities", "expires", "secret", "sent_at", "session"}
        or ("session" in data and not _opaque(session))
        or "expires" not in data
        or (end is not None and (type(end) is not int or not 0 < end <= 253402300799))
        or not isinstance(items, list)
        or len(items) > LIMIT
        or len(json.dumps(dict(data), ensure_ascii=False, allow_nan=False).encode())
        > _MAX_BYTES
    ):
        raise ValueError
    readings: dict[str, Reading] = {}
    for item in items:
        if not isinstance(item, dict) or (
            item.keys() != _FIELDS
            and (item.get("domain") != "cover" or item.keys() != _COVER_FIELDS)
        ):
            raise ValueError
        reading = Reading(**item)
        if not reading.valid() or reading.key in readings:
            raise ValueError
        readings[reading.key] = reading
    return end, list(readings.values())


def source_key(hass: HomeAssistant, entity_id: str) -> str:
    """Follow registry renames, never a replacement using a former entity ID."""
    entry = er.async_get(hass).async_get(entity_id)
    return entry.id if entry else entity_id


def source_id(hass: HomeAssistant, key: str) -> str | None:
    if "." in key:
        return key if er.async_get(hass).async_get(key) is None else None
    entry = er.async_get(hass).async_get(key)
    return entry.entity_id if entry else None


def _cover_features(state: State) -> int:
    features = state.attributes.get("supported_features", 0)
    return int(features) & _COVER_MASK if isinstance(features, int) else 0


def _eligible(hass: HomeAssistant, state: State) -> bool:
    """Check both the live class and registry overrides, including the original."""
    entry = er.async_get(hass).async_get(state.entity_id)
    return bool(
        state.domain in CONTROL_DOMAINS
        and entry
        and not entry.disabled
        and entry.platform not in (DOMAIN, "group")
        and not state.attributes.get("is_group")
        and not state.attributes.get("is_hue_group")
        and not isinstance(state.attributes.get("entity_id"), (list, tuple, set))
        # Homematic IP Cloud only attaches physical entities to HA devices.
        and (entry.platform != "homematicip_cloud" or entry.device_id)
        and state.attributes.get("device_class") not in _EXCLUDED
        and entry.device_class not in _EXCLUDED
        and entry.original_device_class not in _EXCLUDED
    )


def controllable(hass: HomeAssistant, entity_id: str) -> bool:
    state = hass.states.get(entity_id)
    return bool(
        state
        and _eligible(hass, state)
        and (
            state.state in CoverState and _cover_features(state)
            if state.domain == "cover"
            else state.state in (STATE_ON, STATE_OFF)
        )
    )


def _source_state(hass: HomeAssistant, entity_id: str) -> State | None:
    """Represent a registered actuator even before its platform publishes state."""
    if state := hass.states.get(entity_id):
        return state
    entry = er.async_get(hass).async_get(entity_id)
    if entry and entry.domain in CONTROL_DOMAINS:
        return State(entity_id, STATE_UNAVAILABLE)
    return None


def offline_source(hass: HomeAssistant, entity_id: str) -> bool:
    """Only existing grants can be retained while a device is offline."""
    state = _source_state(hass, entity_id)
    return bool(
        state
        and state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)
        and _eligible(hass, state)
    )


def local_reading(
    hass: HomeAssistant, state: State, key: str, *, control: bool = False
) -> Reading | None:
    """Build only from explicitly public fields, never State.name's ID fallback."""
    attrs = state.attributes
    name = attrs.get("friendly_name", "")
    offline = state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE)
    features = _cover_features(state) if state.domain == "cover" else 0
    if (
        offline
        and state.domain in CONTROL_DOMAINS
        and (entry := er.async_get(hass).async_get(state.entity_id))
    ):
        name = name or entry.name or entry.original_name
        if state.domain == "cover" and "supported_features" not in attrs:
            features = int(entry.supported_features) & _COVER_MASK
    if not isinstance(name, str) or name == state.entity_id:
        name = ""
    name = "".join(
        c if c.isalpha() or c.isdecimal() or c in " -.,()" else " " for c in name
    )
    name = " ".join(name.split())[:40].strip()
    if not name:
        name = home_text(hass, "shared_unnamed")
    if state.domain in CONTROL_DOMAINS:
        if not (
            _eligible(hass, state) if offline else controllable(hass, state.entity_id)
        ):
            return None
        cover = state.domain == "cover"
        binary = state.state != "closed" if cover else state.state == STATE_ON
        if control:
            reported = state.state if cover else binary
            return Reading(
                key,
                "cover" if cover else "switch",
                name,
                None if offline else reported,
                None,
                None,
                None,
                features,
            )
        # Old peers and view-only grants get plain binary sensors.
        return Reading(
            key,
            _BINARY,
            name,
            None if offline else binary,
            "opening" if cover else None,
            None,
            None,
        )
    value: bool | float | None = None
    if not offline:
        if state.domain == _BINARY:
            if state.state not in (STATE_ON, STATE_OFF):
                return None
            value = state.state == STATE_ON
        else:
            try:
                value = float(state.state)
            except ValueError:
                return None
    reading = Reading(
        key,
        state.domain,
        name,
        value,
        attrs.get("device_class"),
        attrs.get("unit_of_measurement"),
        attrs.get("state_class"),
    )
    return reading if reading.valid() else None


def selectable(hass: HomeAssistant, entity_id: str) -> bool:
    state = hass.states.get(entity_id)
    if not state or state.domain not in (_BINARY, _SENSOR, *CONTROL_DOMAINS):
        return False
    entry = er.async_get(hass).async_get(entity_id)
    if entry and entry.platform == DOMAIN and entry.translation_key == "shared_reading":
        return False
    reading = local_reading(hass, state, "0" * 32)
    return reading is not None and reading.value is not None


class Mirror(Entity):
    """Primary measurement or control on a separate device for this friend."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "shared_reading"

    def __init__(self, prefix: str, friend: Friend, reading: Reading) -> None:
        device = prefix + friend.friend_id
        self._attr_device_info = dr.DeviceInfo(
            identifiers={(DOMAIN, device)}, name=friend.name
        )
        self._attr_unique_id = f"{device}_{reading.key}"
        # Readable ID from the source name and the friend. HA keeps it afterwards
        # and numbers a second sensor of the same name.
        self.entity_id = (
            f"{reading.domain}.{slugify(reading.name)}_guest_{slugify(friend.name)}"
        )
        self._attr_translation_placeholders = {"name": reading.name}
        self.reading = reading
        self.friend_id = friend.friend_id

    async def async_added_to_hass(self) -> None:
        """Opt out before the first state write, preserving later admin choices."""
        registry = er.async_get(self.hass)
        entry = registry.async_get(self.entity_id)
        if entry:
            for assistant in ("conversation", "cloud.alexa", "cloud.google_assistant"):
                options: Mapping[str, object] = entry.options.get(assistant, {})
                if "should_expose" not in options:
                    registry.async_update_entity_options(
                        self.entity_id, assistant, {**options, "should_expose": False}
                    )

    @property
    def available(self) -> bool:
        return self.reading.value is not None

    @callback
    def update_value(self, reading: Reading) -> None:
        if self.reading != reading:
            if self.reading.name != reading.name:
                # Avoid an unavailable → on transition just for a rename.
                self._attr_name = reading.name
            self.reading = reading
            if (
                self.hass is not None
                and self.registry_entry
                and not self.registry_entry.disabled
            ):
                self.async_write_ha_state()


class ControlMirror(Mirror):
    """HA service access requires a separate receiving administrator opt-in."""

    _attr_translation_key = "shared_control"
    sharing: SharedEntities

    @property
    def exposure_key(self) -> str:
        """A receiving grant belongs to this mirror domain within one friendship."""
        return f"{self.reading.domain}:{self.reading.key}"

    async def command(self, operation: str, user: User | None = None) -> None:
        sharing = self.sharing
        fid = self.friend_id
        key = self.reading.key
        if user is None:
            options = sharing.entry.options.get(SHARING, {}).get(fid, {})
            if self.exposure_key not in options.get("expose", []):
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="share_not_exposed"
                )
        elif not all(
            user.permissions.check_entity(self.entity_id, policy)
            for policy in (POLICY_READ, POLICY_CONTROL)
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="share_command_failed"
            )
        friend = sharing.manager.friends.friends.get(fid)
        session = sharing.sessions.get(fid)
        expires = sharing.received.get(fid, {}).get("expires")
        now = dt_util.utcnow()
        if (
            sharing.ready
            and friend
            and shared_friend(friend)
            and session
            and sharing.mirrors.get(fid, {}).get(key) is self
            and self.available
            and self.registry_entry
            and not self.registry_entry.disabled
            and (
                expires is None
                or isinstance(expires, int)
                and expires > now.timestamp()
            )
            and operation in self.reading.actions()
        ):
            result = await sharing.manager._async_post_remote(
                friend.url,
                friend.secret,
                CONTROL,
                {
                    "key": key,
                    "operation": operation,
                    "session": session,
                    "sent_at": int(now.timestamp() * 1000),
                    "nonce": secrets.token_hex(16),
                },
                10,
                queueable=False,
                quiet=True,
            )
            if result == {"status": "ok"}:
                return
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="share_command_failed"
        )


def sharing_store(hass: HomeAssistant, entry_id: str) -> FlushableStore:
    """Keep local delivery state outside the backwards-compatible friend store."""
    return FlushableStore(hass, 1, f"{DOMAIN}.{SHARING}.{entry_id}", private=True)


class ChatReading(TypedDict):
    key: str
    name: str
    entity_id: str
    control: NotRequired[str]
    actions: NotRequired[list[str]]


class SharedEntities:
    """Own incoming lists, registry cleanup and per-friend senders for one entry."""

    def __init__(self, hass: HomeAssistant, entry: ChatAssistantConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.manager = entry.runtime_data.session_manager
        self.prefix = f"{entry.entry_id}_shared_"
        self.store = sharing_store(hass, entry.entry_id)
        self.salt = ""
        self.received: dict[str, dict[str, object]] = {}
        self.sessions: dict[str, str] = {}
        self.tile_users: set[str] = set()
        self.orders: dict[str, dict[str, list[str]]] = {}
        self.outgoing: set[str] = set()
        self.latest: dict[str, int] = {}
        self.additions: dict[str, list[int]] = {}
        self.retired: dict[str, list[str]] = {}
        self.platforms: dict[str, tuple[type[Mirror], AddEntitiesCallback]] = {}
        self.mirrors: dict[str, dict[str, Mirror]] = {}
        self.last: dict[str, datetime] = {}
        self.timers: dict[str, CALLBACK_TYPE] = {}
        self.senders: dict[str, Sender] = {}
        self.lock = asyncio.Lock()
        self.ready = False

    async def async_load(self) -> None:
        data = await self.store.async_load() or {}
        self.salt = data.get("salt") or secrets.token_hex(32)
        self.received = data.get("received", {})
        self.tile_users = set(data.get("tile_users", []))
        self.orders = data.get("orders", {})
        self.outgoing = set(data.get("outgoing", []))
        self.latest = data.get("latest", {})
        self.additions = data.get("additions", {})
        self.retired = data.get("retired", {})
        self.manager.remote.sharing = self
        self.entry.async_on_unload(self.stop)

    def _save(self) -> None:
        self.store.async_delay_save(
            lambda: {
                "salt": self.salt,
                "received": self.received,
                "tile_users": sorted(self.tile_users),
                "orders": self.orders,
                "outgoing": sorted(self.outgoing),
                "latest": self.latest,
                "additions": self.additions,
                "retired": self.retired,
            },
            1,
        )

    def chat_sensors(self, friend: Friend, user: User) -> list[ChatReading]:
        """Resolve only incoming mirrors. HA supplies their live, formatted states."""
        if not shared_friend(friend):
            return []
        fid = friend.friend_id
        mirrors = self.mirrors.get(fid, {})
        order = self.orders.get(fid, {}).get(user.id, [])
        registry = er.async_get(self.hass)
        result = []
        for key in dict.fromkeys([*order, *mirrors]):
            if not (mirror := mirrors.get(key)):
                continue
            entity_id = registry.async_get_entity_id(
                mirror.reading.domain, DOMAIN, f"{self.prefix}{fid}_{key}"
            )
            if (
                entity_id
                and (item := registry.async_get(entity_id))
                and not item.disabled
                and user.permissions.check_entity(item.entity_id, POLICY_READ)
            ):
                row: ChatReading = {
                    "key": key,
                    "name": mirror.reading.name,
                    "entity_id": entity_id,
                }
                if isinstance(mirror, ControlMirror) and user.permissions.check_entity(
                    entity_id, POLICY_CONTROL
                ):
                    row["control"] = mirror.reading.domain
                    row["actions"] = mirror.reading.actions()
                result.append(row)
        return result

    def set_tiles(self, user_id: str, enabled: bool) -> None:
        """Remember the viewing user's contact layout across devices."""
        if enabled:
            self.tile_users.add(user_id)
        else:
            self.tile_users.discard(user_id)
        self._save()

    def set_order(self, friend: Friend, user: User, order: list[str]) -> bool:
        """Reject stale lists and keys belonging to other contacts or hidden sensors."""
        keys = {item["key"] for item in self.chat_sensors(friend, user)}
        if len(keys) <= 3 or len(order) != len(keys) or set(order) != keys:
            return False
        self.orders.setdefault(friend.friend_id, {})[user.id] = order
        self._save()
        return True

    async def async_start(self) -> None:
        """Rebuild unavailable mirrors only after all platforms have registered."""
        for fid, snapshot in list(self.received.items()):
            friend = self.manager.friends.friends.get(fid)
            try:
                expires, readings = _parse(snapshot)
            except (TypeError, ValueError, OverflowError, RecursionError):
                _LOGGER.warning("Discarded invalid shared sensor metadata")
                self._drop(fid)
                continue
            if (
                friend
                and shared_friend(friend)
                and (expires is None or expires > dt_util.utcnow().timestamp())
            ):
                await self._replace(
                    friend, expires, [replace(r, value=None) for r in readings]
                )
            else:
                self._drop(fid)
        self._cleanup()
        self.entry.async_on_unload(
            async_dispatcher_connect(
                self.hass, SIGNAL_FRIENDS_UPDATED, self._friends_changed
            )
        )
        self.entry.async_on_unload(
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, self._mirror_changed
            )
        )
        settings = self.entry.options.get(SHARING, {})
        # Remember destinations until an empty list has been acknowledged.
        # This also retries revocations after an offline period or a reload.
        for fid in self.outgoing | settings.keys():
            friend = self.manager.friends.friends.get(fid)
            if friend and shared_friend(friend):
                sender = Sender(self, friend, settings.get(fid, {}))
                if fid in self.outgoing or sender.active(dt_util.utcnow()):
                    self.senders[fid] = sender
        if self.outgoing != self.senders.keys():
            self.outgoing = set(self.senders)
            self._save()
            await self.store.async_flush()
        self.ready = True
        self.entry.async_on_unload(async_at_started(self.hass, self._start_senders))

    @callback
    def _start_senders(self, hass: HomeAssistant) -> None:
        for sender in self.senders.values():
            sender.start()

    @callback
    def stop(self) -> None:
        self.ready = False
        self.manager.remote.sharing = None
        for cancel in self.timers.values():
            cancel()
        self.timers.clear()
        for sender in self.senders.values():
            sender.stop()
        self.senders.clear()

    def changing_grant(self, fid: str) -> None:
        """Invalidate the old permission before an options reload can block."""
        if sender := self.senders.pop(fid, None):
            sender.stop()
        if self.retired.pop(fid, None):
            self._save()

    @callback
    def _mirror_changed(self, event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        """Invalidate card mappings on a local rename or a change of visibility."""
        data = event.data
        if data["action"] != "update" or (
            "old_entity_id" not in data and "disabled_by" not in data["changes"]
        ):
            return
        item = er.async_get(self.hass).async_get(data["entity_id"])
        if item and item.platform == DOMAIN and item.unique_id.startswith(self.prefix):
            self.manager.notify_friends_changed()

    @callback
    def _friends_changed(self) -> None:
        for fid in self.latest.keys() | self.senders.keys() | self.last.keys():
            friend = self.manager.friends.friends.get(fid)
            if shared_friend(friend):
                continue
            if sender := self.senders.pop(fid, None):
                sender.stop()
            self.outgoing.discard(fid)
            self.latest.pop(fid, None)
            self.retired.pop(fid, None)
            self.additions.pop(fid, None)
            self.last.pop(fid, None)
            self._drop(fid)
        self._cleanup()

    def _cleanup(self) -> None:
        """Only touch our own namespaced registry entries, including disabled ones."""
        registry = er.async_get(self.hass)
        wanted = {
            (mirror.reading.domain, mirror.unique_id)
            for mirrors in self.mirrors.values()
            for mirror in mirrors.values()
        }
        for item in er.async_entries_for_config_entry(registry, self.entry.entry_id):
            if (
                item.platform == DOMAIN
                and item.unique_id.startswith(self.prefix)
                and (item.domain, item.unique_id) not in wanted
            ):
                registry.async_remove(item.entity_id)
        devices = dr.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(devices, self.entry.entry_id):
            for domain, identifier in device.identifiers:
                if domain == DOMAIN and identifier.startswith(self.prefix):
                    fid = identifier.removeprefix(self.prefix)
                    if fid not in self.mirrors:
                        devices.async_remove_device(device.id)
                    elif (
                        friend := self.manager.friends.friends.get(fid)
                    ) and device.name != friend.name:
                        devices.async_update_device(device.id, name=friend.name)

    def _drop(self, fid: str) -> None:
        if cancel := self.timers.pop(fid, None):
            cancel()
        self.sessions.pop(fid, None)
        self.mirrors.pop(fid, None)
        self.orders.pop(fid, None)
        self.received.pop(fid, None)
        self._save()

    def _schedule(self, fid: str, expires: int | None) -> None:
        if cancel := self.timers.pop(fid, None):
            cancel()
        times = []
        if fid in self.last:
            times.append(self.last[fid] + _STALE)
        if expires is not None:
            times.append(dt_util.utc_from_timestamp(expires))

        @callback
        def check(now: datetime) -> None:
            self.timers.pop(fid, None)
            if expires is not None and now.timestamp() >= expires:
                self._drop(fid)
                self._cleanup()
                self.manager.notify_friends_changed()
            else:
                self.last.pop(fid, None)
                _LOGGER.info(
                    "Shared sensors unavailable after 15 minutes without updates"
                )
                for mirror in self.mirrors[fid].values():
                    mirror.update_value(replace(mirror.reading, value=None))
                self._schedule(fid, expires)

        if times:
            self.timers[fid] = async_track_point_in_utc_time(
                self.hass, check, min(times)
            )

    async def receive(
        self, friend: Friend | None, data: Mapping[str, object]
    ) -> dict[str, str]:
        """The HTTP view has already matched the secret to this exact friend."""
        if (
            not friend
            or not shared_friend(friend)
            or not friend.secret
            or self.manager.friends.friends.get(friend.friend_id) is not friend
        ):
            return {"error": "forbidden"}
        if "secret" in data and data["secret"] != friend.secret:
            return {"error": "forbidden"}
        if data.get("action") == CONTROL:
            sender = self.senders.get(friend.friend_id)
            result = {"error": "forbidden"}
            target = None
            if self.ready and sender and sender.friend is friend:
                result, target = await sender.command(data)
            operation = data.get("operation")
            self.hass.bus.async_fire(
                EVENT_CONTROL,
                {
                    "friend_id": friend.friend_id,
                    "operation": operation
                    if operation in (*_ACTIONS, *_COVER_ACTIONS)
                    else None,
                    "result": result.get("error", "ok"),
                    "entity_id": target,
                },
            )
            return result
        if data.get("probe") is True:
            if data.keys() - {"action", "probe", "secret"}:
                return {"error": "invalid_snapshot"}
            return {"status": "ok", "control": "v1"}
        if not self.ready:
            return {"error": "not_ready"}
        fid = friend.friend_id
        now = dt_util.utcnow()
        if fid in self.last and now - self.last[fid] < _MIN_INTERVAL:
            return {"error": "rate_limited"}
        sent = data.get("sent_at")
        if type(sent) is not int or not 0 < sent <= 253402300799999:
            return {"error": "invalid_snapshot"}
        if sent <= self.latest.get(fid, 0):
            return {"error": "out_of_order"}
        try:
            expires, readings = _parse(data)
        except (ValueError, TypeError, RecursionError, OverflowError):
            return {"error": "invalid_snapshot"}
        if expires is not None and expires <= now.timestamp():
            return {"error": "expired"}
        session = data.get("session")
        if any(r.domain in _MIRROR_CONTROLS for r in readings) != isinstance(
            session, str
        ):
            return {"error": "invalid_snapshot"}
        recovered = fid in self.received and fid not in self.last
        self.last[fid] = now
        async with self.lock:
            if not self.ready or self.manager.friends.friends.get(fid) is not friend:
                return {"error": "forbidden"}
            if expires is not None and expires <= dt_util.utcnow().timestamp():
                return {"error": "expired"}
            if isinstance(session, str):
                self.sessions[fid] = session
            else:
                self.sessions.pop(fid, None)
            self.latest[fid] = sent
            previous = self.received.get(fid)
            readings = self._limit_additions(fid, now, readings)
            await self._replace(friend, expires, readings)
            if previous is not self.received.get(fid):
                self._cleanup()
                await self.store.async_flush()
                # Only membership or metadata changed. Value updates travel
                # via HA states and never require a directory refresh.
                self.manager.notify_friends_changed()
        if recovered and readings:
            _LOGGER.info("Shared sensors receiving updates again")
        return {"status": "ok"}

    def _limit_additions(
        self, fid: str, now: datetime, readings: list[Reading]
    ) -> list[Reading]:
        """Honor removals even when the daily budget for new IDs is exhausted."""
        day = now.date().toordinal()
        counts = self.additions.setdefault(fid, [day, 0])
        if counts[0] != day:
            counts[:] = [day, 0]
        old = self.mirrors.get(fid, {})
        allowed = []
        for reading in readings:
            previous = old.get(reading.key)
            if not previous or previous.reading.domain != reading.domain:
                if counts[1] >= _DAILY_ADDITIONS:
                    continue
                counts[1] += 1
            allowed.append(reading)
        return allowed

    async def _replace(
        self, friend: Friend, expires: int | None, readings: list[Reading]
    ) -> None:
        fid = friend.friend_id
        if not readings:
            self._drop(fid)
            return
        old = self.mirrors.get(fid, {})
        current: dict[str, Mirror] = {}
        metadata = []
        # Preserve the first-seen order across snapshots and restarts. Append
        # each new batch by name, breaking ties with the opaque source key.
        if self.ready:
            rank = {key: i for i, key in enumerate(old)}
            readings.sort(
                key=lambda r: (rank.get(r.key, len(old)), r.name.casefold(), r.key)
            )
        for reading in readings:
            blank = replace(reading, value=None)
            metadata.append(blank.fields())
            mirror = old.get(reading.key)
            if (
                mirror
                and replace(mirror.reading, value=None, name=reading.name) == blank
            ):
                mirror.update_value(reading)
            else:
                # Re-register metadata changes with the same unique ID. HA keeps
                # entity IDs, user names, exposure preferences and disabled flags.
                if (
                    mirror
                    and mirror.hass is not None
                    and mirror.registry_entry
                    and not mirror.registry_entry.disabled
                ):
                    await mirror.async_remove()
                cls, add = self.platforms[reading.domain]
                mirror = cls(self.prefix, friend, reading)
                if isinstance(mirror, ControlMirror):
                    mirror.sharing = self
                add([mirror])
            current[reading.key] = mirror
        self.mirrors[fid] = current
        snapshot: dict[str, object] = {"expires": expires, "entities": metadata}
        if self.received.get(fid) != snapshot:
            for uid, order in self.orders.get(fid, {}).items():
                self.orders[fid][uid] = [key for key in order if key in current]
            self.received[fid] = snapshot
            self._save()
        self._schedule(fid, expires)


class Sender:
    """One coalescing timer and at most one in-flight request per household."""

    def __init__(
        self, owner: SharedEntities, friend: Friend, settings: Mapping[str, object]
    ) -> None:
        self.owner = owner
        self.friend = friend
        self.hass = owner.hass
        keys = settings.get("sources")
        retired = owner.retired.get(friend.friend_id, [])
        self.keys = (
            [key for key in keys if key not in retired]
            if isinstance(keys, list)
            else []
        )
        controls = settings.get("controls")
        self.controls = set(controls) if isinstance(controls, list) else set()
        self.session = secrets.token_hex(16)
        self.supported: bool | None = None
        self.next_probe = datetime.min.replace(tzinfo=dt_util.UTC)
        self.commands: dict[str, int] = {}
        day = settings.get("until")
        self.expires = deadline(day if isinstance(day, str) else None)
        self.last = self.numeric = datetime.min.replace(tzinfo=dt_util.UTC)
        self.cache: dict[str, Reading] = {}
        self.listeners: list[CALLBACK_TYPE] = []
        self.cancel: CALLBACK_TYPE | None = None
        self.due: datetime | None = None
        self.busy = False
        self.stopped = False
        self.availability = AvailabilityLogger(_LOGGER, "Shared sensor delivery")

    def active(self, now: datetime) -> bool:
        return bool(self.keys) and (
            self.expires is None or self.expires > now.timestamp()
        )

    async def command(
        self, data: Mapping[str, object]
    ) -> tuple[dict[str, str], str | None]:
        """Resolve the current local target without ever accepting service data."""
        now = dt_util.utcnow()
        now_ms = int(now.timestamp() * 1000)
        sent = data.get("sent_at")
        operation = data.get("operation")
        nonce = data.get("nonce")
        key = data.get("key")
        if (
            self.stopped
            or not self.active(now)
            or not self.supported
            or self.friend.secret == self.owner.manager.shared_secret
            or any(
                other is not self.friend and other.secret == self.friend.secret
                for other in self.owner.manager.friends.friends.values()
            )
            or data.keys()
            - {"action", "secret", "key", "operation", "session", "sent_at", "nonce"}
            or data.get("session") != self.session
            or not _opaque(key)
            or not isinstance(operation, str)
            or not isinstance(nonce, str)
            or not _opaque(nonce)
            or type(sent) is not int
            or abs(now_ms - sent) > 30_000
        ):
            return {"error": "forbidden"}, None
        # The session changes on reload. Retain nonces for the whole clock-skew
        # window and reserve the slot before yielding to the service handler.
        self.commands = {n: t for n, t in self.commands.items() if now_ms - t <= 60_000}
        if nonce in self.commands:
            return {"error": "replay"}, None
        if len(self.commands) >= 10:
            return {"error": "rate_limited"}, None
        self.commands[nonce] = now_ms
        source = next(
            (
                src
                for src, r in self.cache.items()
                if r.key == key and r.domain in _MIRROR_CONTROLS
            ),
            None,
        )
        current = self.owner.entry.options.get(SHARING, {}).get(
            self.friend.friend_id, {}
        )
        if (
            not source
            or "." in source
            or source not in self.controls
            or source not in current.get("controls", [])
            or source not in current.get("sources", [])
            or deadline(current.get("until")) != self.expires
            or not (entity_id := source_id(self.hass, source))
            or not controllable(self.hass, entity_id)
        ):
            return {"error": "forbidden"}, None
        domain = entity_id.split(".", 1)[0]
        actions = _COVER_ACTIONS if domain == "cover" else _ACTIONS
        if operation not in actions or operation not in self.cache[source].actions():
            return {"error": "forbidden"}, None
        if domain == "cover" and not (
            (state := self.hass.states.get(entity_id))
            and _cover_features(state) & _COVER_FEATURES[operation]
        ):
            return {"error": "forbidden"}, None
        try:
            async with asyncio.timeout(8):
                await self.hass.services.async_call(
                    domain, actions[operation], {"entity_id": entity_id}, blocking=True
                )
        except Exception:  # noqa: BLE001 - shield private third-party errors
            return {"error": "failed"}, entity_id
        self._schedule(dt_util.utcnow() + timedelta(seconds=1))
        return {"status": "ok"}, entity_id

    def start(self) -> None:
        self._listen()
        self._schedule(dt_util.utcnow())

    def stop(self) -> None:
        self.stopped = True
        if self.cancel:
            self.cancel()
        self._unsubscribe()

    def _unsubscribe(self) -> None:
        for unsubscribe in self.listeners:
            unsubscribe()
        self.listeners.clear()

    def _listen(self) -> None:
        self._unsubscribe()
        ids = [eid for key in self.keys if (eid := source_id(self.hass, key))]
        if ids:
            self.listeners = [
                async_track_state_change_event(self.hass, ids, self._changed),
                async_track_entity_registry_updated_event(
                    self.hass, ids, self._registry_changed
                ),
            ]

    @callback
    def _registry_changed(
        self, event: Event[er.EventEntityRegistryUpdatedData]
    ) -> None:
        if event.data["action"] == "remove" or "old_entity_id" in event.data:
            self._listen()
            self._schedule(dt_util.utcnow() + timedelta(seconds=1))

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        due = dt_util.utcnow() + timedelta(seconds=1)
        entity_id = event.data["entity_id"]
        if event.data["new_state"] is None and entity_id in self.keys:
            # Without a registry UUID we cannot identify a replacement safely.
            self.keys.remove(entity_id)
            self.owner.retired.setdefault(self.friend.friend_id, []).append(entity_id)
            self.owner._save()
            self._listen()
        elif entity_id.startswith("sensor."):
            due = max(due, self.numeric + _MINUTE)
        self._schedule(due)

    def ping(self) -> None:
        """A startup ping can repair a restart, even with invisible presence."""
        if dt_util.utcnow() >= self.last + _MINUTE:
            self._schedule(dt_util.utcnow())

    def _schedule(self, when: datetime) -> None:
        if self.stopped:
            return
        if self.expires is not None and self.expires > dt_util.utcnow().timestamp():
            when = min(when, dt_util.utc_from_timestamp(self.expires))
        when = max(when, self.last + _MIN_INTERVAL)
        if self.due and self.due <= when:
            return
        self.due = when
        if self.cancel:
            self.cancel()
        self.cancel = async_track_point_in_utc_time(self.hass, self._run, when)

    @callback
    def _run(self, now: datetime) -> None:
        self.due = self.cancel = None
        if self.busy:
            self._schedule(now + _MIN_INTERVAL)
            return
        self.owner.entry.async_create_task(
            self.hass, self._send(), "chatassistant_share"
        )

    def _snapshot(self, now: datetime) -> list[dict[str, object]]:
        fresh = now >= self.numeric + _MINUTE
        readings: dict[str, Reading] = {}
        for source in self.keys:
            entity_id = source_id(self.hass, source)
            if not entity_id:
                continue
            state = _source_state(self.hass, entity_id)
            if not state:
                continue
            key = hmac.digest(
                self.owner.salt.encode(),
                f"{self.friend.friend_id}:{source}".encode(),
                "sha256",
            ).hex()[:32]
            previous = self.cache.get(source)
            reading = local_reading(
                self.hass,
                state,
                key,
                control=bool(self.supported and source in self.controls),
            )
            if (
                state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)
                and previous
                and (
                    state.domain not in CONTROL_DOMAINS
                    or (reading and reading.domain == previous.domain)
                )
            ):
                reading = replace(previous, value=None)
            elif state.domain == _SENSOR and not fresh and previous and reading:
                if reading != previous:
                    # An earlier binary change displaced the pending numeric timer.
                    self._schedule(self.numeric + _MINUTE)
                reading = previous
            if reading:
                readings[source] = reading
        if fresh:
            self.numeric = now
        self.cache = readings
        return [r.fields() for r in readings.values()]

    async def _send(self) -> None:
        manager = self.owner.manager
        fid = self.friend.friend_id
        if (
            self.stopped
            or manager.friends.friends.get(fid) is not self.friend
            or not shared_friend(self.friend)
        ):
            return
        self.last = now = dt_util.utcnow()
        revoke = not self.active(now)
        if revoke:
            self._unsubscribe()
        self.busy = True
        try:
            if (
                not revoke
                and self.controls
                and not self.supported
                and now >= self.next_probe
            ):
                probe = await manager._async_post_remote(
                    self.friend.url,
                    self.friend.secret,
                    SHARING,
                    {"probe": True},
                    8,
                    queueable=False,
                    quiet=True,
                )
                if (
                    self.stopped
                    or not shared_friend(self.friend)
                    or manager.friends.friends.get(fid) is not self.friend
                ):
                    return
                if isinstance(probe, dict) and probe.get("status") == "ok":
                    self.supported = probe.get("control") == "v1"
                    self.next_probe = now + _REFRESH
                now = dt_util.utcnow()
                revoke = not self.active(now)
            entities = [] if revoke else self._snapshot(now)
            payload: dict[str, object] = {
                "sent_at": int(now.timestamp() * 1000),
                "entities": entities,
                "expires": None if revoke else self.expires,
            }
            if any(row["domain"] in _MIRROR_CONTROLS for row in entities):
                payload["session"] = self.session
            result = await manager._async_post_remote(
                self.friend.url,
                self.friend.secret,
                SHARING,
                payload,
                10,
                queueable=False,
                quiet=True,
            )
        finally:
            self.busy = False
        if self.stopped:
            return
        success = isinstance(result, dict) and result.get("status") == "ok"
        if success:
            self.availability.set_available()
        elif self.supported and result == {"error": "invalid_snapshot"}:
            # A downgraded peer can still display all binary readings.
            self.supported = False
            self.next_probe = now + _REFRESH
            self.cache.clear()
            self._schedule(dt_util.utcnow() + _MIN_INTERVAL)
            return
        elif isinstance(result, dict) and result.get("error") == "rate_limited":
            self._schedule(dt_util.utcnow() + _MIN_INTERVAL)
            return
        else:
            self.availability.set_unavailable()
        if success and revoke:
            self.stop()
            self.owner.outgoing.discard(fid)
            self.owner._save()
        elif result == {"status": "unauthorized"}:
            self.stop()
        else:
            self._schedule(now + _REFRESH)
