"""Per-user mutes for contacts and messenger chats (v2.35.5)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .flush_store import FlushableStore

USER_MUTES_STORE_KEY = f"{DOMAIN}.user_mutes"
USER_MUTES_STORE_VERSION = 1

MUTE_8H = "8h"
MUTE_1W = "1w"
MUTE_ALWAYS = "always"
MUTE_OFF = "off"
MUTE_DURATIONS = [MUTE_8H, MUTE_1W, MUTE_ALWAYS, MUTE_OFF]

MUTE_KIND_CONTACTS = "contacts"
MUTE_KIND_CHATS = "chats"
MUTE_KINDS = [MUTE_KIND_CONTACTS, MUTE_KIND_CHATS]


def mute_until(duration: str, now: datetime | None = None) -> float | None:
    """Calculate the UTC expiry timestamp for a mute duration (None = always)."""
    current = now or dt_util.utcnow()
    if duration == MUTE_8H:
        return (current + timedelta(hours=8)).timestamp()
    if duration == MUTE_1W:
        return (current + timedelta(days=7)).timestamp()
    if duration == MUTE_ALWAYS:
        return None
    raise ValueError(f"Unknown mute duration: {duration!r}")


class UserMuteStore:
    """Stores per-user mutes for contacts and messenger chats."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; call async_load before use."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = FlushableStore(
            hass, USER_MUTES_STORE_VERSION, USER_MUTES_STORE_KEY, private=True
        )
        # user_key -> {"contacts": {id: until_ts_or_None}, "chats": {key: until_ts_or_None}}
        self._users: dict[str, dict[str, dict[str, float | None]]] = {}
        self.loaded = False
        self.on_change: Callable[[str], None] | None = None
        self._listeners: set[Callable[[], None]] = set()
        self._timer: CALLBACK_TYPE | None = None

    @staticmethod
    def _user_key(user_id: str | None) -> str:
        return user_id or "anonymous"

    async def async_load(self) -> None:
        """Load persisted mutes from .storage and arm expiration timer."""
        raw = await self._store.async_load() or {}
        self._users = {}
        for uid, kinds in (raw.get("users") or {}).items():
            if not isinstance(kinds, dict):
                continue
            bucket: dict[str, dict[str, float | None]] = {
                MUTE_KIND_CONTACTS: {},
                MUTE_KIND_CHATS: {},
            }
            for kind in MUTE_KINDS:
                entries = kinds.get(kind) or {}
                if isinstance(entries, dict):
                    for target, until in entries.items():
                        if until is None or isinstance(until, (int, float)):
                            bucket[kind][str(target)] = (
                                None if until is None else float(until)
                            )
            self._users[str(uid)] = bucket
        self.loaded = True
        self._expire()

    def _data(self) -> dict[str, Any]:
        return {"users": self._users}

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)

    @callback
    def async_stop(self) -> None:
        """Cancel the pending expiration timer on unload."""
        if self._timer is not None:
            self._timer()
            self._timer = None

    @callback
    def async_listen(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Observe changes alongside the existing per-user station callback."""
        if self._timer is None:
            # The loaded store survives entry reload, its expiry timer does not.
            self._expire()
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    def _notify(self, uid: str) -> None:
        if self.on_change:
            self.on_change(uid)
        for listener in tuple(self._listeners):
            listener()

    def _arm_timer(self) -> None:
        self.async_stop()
        now = dt_util.utcnow().timestamp()
        deadlines = [
            ts
            for kinds in self._users.values()
            for entries in kinds.values()
            for ts in entries.values()
            if ts is not None and ts > now
        ]
        if not deadlines:
            return
        self._timer = async_track_point_in_utc_time(
            self._hass,
            self._on_timer,
            dt_util.utc_from_timestamp(min(deadlines) + 0.05),
        )

    @callback
    def _on_timer(self, _now: datetime) -> None:
        self._timer = None
        self._expire()

    def _expire(self) -> None:
        now = dt_util.utcnow().timestamp()
        changed_users: list[str] = []
        for uid, kinds in list(self._users.items()):
            user_changed = False
            for kind in MUTE_KINDS:
                entries = kinds[kind]
                expired = [
                    target for target, until in entries.items() if until is not None and until <= now
                ]
                for target in expired:
                    entries.pop(target, None)
                    user_changed = True
            if user_changed:
                changed_users.append(uid)
        self._arm_timer()
        if changed_users:
            self._save()
            for uid in changed_users:
                self._notify(uid)

    def set_mute(
        self,
        user_id: str | None,
        kind: str,
        target: str,
        duration: str,
    ) -> dict[str, dict[str, float | None]]:
        """Mute or unmute a contact or messenger chat for a single user."""
        if kind not in MUTE_KINDS:
            raise ValueError(f"Unknown mute kind: {kind!r}")
        if duration not in MUTE_DURATIONS:
            raise ValueError(f"Unknown mute duration: {duration!r}")
        uid = self._user_key(user_id)
        bucket = self._users.setdefault(
            uid, {MUTE_KIND_CONTACTS: {}, MUTE_KIND_CHATS: {}}
        )
        entries = bucket[kind]
        target_key = str(target).strip()
        if duration == MUTE_OFF:
            entries.pop(target_key, None)
        else:
            entries[target_key] = mute_until(duration)
        self._arm_timer()
        self._save()
        self._notify(uid)
        return self.list_for(user_id)

    def is_muted(self, user_id: str | None, kind: str, target: str) -> bool:
        """True if this contact or chat is currently muted for this user."""
        if kind not in MUTE_KINDS:
            return False
        uid = self._user_key(user_id)
        bucket = self._users.get(uid)
        if not bucket:
            return False
        entries = bucket.get(kind) or {}
        if target not in entries:
            return False
        until = entries[target]
        if until is None:
            return True
        if until > dt_util.utcnow().timestamp():
            return True
        # Lazily clean up if clock passed deadline before callback ran
        entries.pop(target, None)
        return False

    def list_for(self, user_id: str | None) -> dict[str, dict[str, float | None]]:
        """Return active mutes (filtered of expired ones) for one user."""
        now = dt_util.utcnow().timestamp()
        uid = self._user_key(user_id)
        bucket = self._users.get(uid)
        if not bucket:
            return {MUTE_KIND_CONTACTS: {}, MUTE_KIND_CHATS: {}}
        return {
            kind: {
                target: until
                for target, until in bucket[kind].items()
                if until is None or until > now
            }
            for kind in MUTE_KINDS
        }
