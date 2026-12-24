"""Local day counters for the statistics tab.

The optional messenger counter records incoming and outgoing messages from
the hub, without text, media or backfill. Babyphone counters always run.
Both private stores use the call log's retention period.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, MESSAGE_STATS_STORE_KEY, SIGNAL_MESSAGE_STATS_UPDATED
from .flush_store import FlushableStore

STORE_VERSION = 1
SEEN_LIMIT = 2000

Days = dict[str, dict[str, dict[str, Any]]]


def _prune_days(days: Days, retention: int) -> bool:
    """Apply the call log retention in local calendar days to both counters."""
    if not retention:
        return False
    limit = (dt_util.now().date() - timedelta(days=retention)).isoformat()
    old = [day for day in days if day < limit]
    for day in old:
        del days[day]
    return bool(old)


class MessageStats:
    """Message counts per local day and chat."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; async_load() reads it."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = FlushableStore(
            hass, STORE_VERSION, MESSAGE_STATS_STORE_KEY, private=True
        )
        self.enabled = False
        self.retention_days = 365
        # {"2026-12-03": {"telegram|123": {"module", "chat", "name", "in", "out"}}}
        self._days: Days = {}
        self._names: dict[str, str] = {}
        # A sent message can come twice (ws "sent" and the module's own event)
        self._seen: OrderedDict[str, None] = OrderedDict()
        self._loaded = False

    async def async_load(self) -> None:
        """Read the stored counts once."""
        if self._loaded:
            return
        data = await self._store.async_load() or {}
        self._days = dict(data.get("days") or {})
        for chats in self._days.values():
            for key, item in chats.items():
                self._names.setdefault(key, str(item.get("name") or item.get("chat")))
        self._loaded = True
        if self.prune():
            self._save()

    def configure(self, enabled: bool, retention_days: int) -> None:
        """Apply the options."""
        self.enabled = enabled
        self.retention_days = max(0, int(retention_days))
        if self._loaded and self.prune():
            self._save()

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"days": self._days}, 5)
        async_dispatcher_send(self._hass, SIGNAL_MESSAGE_STATS_UPDATED)

    def prune(self) -> bool:
        """Drop days past the retention; True when something went."""
        return _prune_days(self._days, self.retention_days)

    @callback
    def prune_now(self, _now: Any = None) -> None:
        """Periodic clean-up."""
        if self._loaded and self.prune():
            self._save()

    async def async_clear(self) -> None:
        """Delete every count."""
        self._days = {}
        self._seen.clear()
        self._save()

    @callback
    def observe(self, event: dict[str, Any]) -> None:
        """Count a hub event when it is a new or sent message."""
        if not self.enabled or not self._loaded:
            return
        kind = event.get("type")
        if kind not in ("message", "sent"):
            return
        message = event.get("message")
        if not isinstance(message, dict):
            return  # e.g. a Matrix invitation
        module = str(event.get("module") or message.get("module") or "")
        chat = event.get("chat")
        if not isinstance(chat, dict):
            chat = {}
        chat_id = str(chat.get("id") or message.get("chat_id") or "")
        if not module or not chat_id:
            return
        key = f"{module}|{chat_id}"
        msg_id = message.get("id")
        if msg_id is not None:
            seen = f"{key}|{msg_id}"
            if seen in self._seen:
                return
            self._seen[seen] = None
            while len(self._seen) > SEEN_LIMIT:
                self._seen.popitem(last=False)
        out = True if kind == "sent" else bool(message.get("out"))
        if chat.get("name"):
            self._names[key] = str(chat["name"])
        day = dt_util.now().date().isoformat()
        item = self._days.setdefault(day, {}).setdefault(
            key, {"module": module, "chat": chat_id, "name": "", "in": 0, "out": 0}
        )
        item["name"] = self._names.get(key) or item["name"] or chat_id
        item["out" if out else "in"] += 1
        self._save()

    def days(self, since: str | None = None) -> Days:
        """Counts per day (ISO date), optionally from a day on."""
        if since is None:
            return self._days
        return {day: chats for day, chats in self._days.items() if day >= since}

    def totals(self, since: str, until: str | None = None) -> dict[str, int]:
        """Received and sent messages in a range of days (inclusive)."""
        received = sent = 0
        for day, chats in self._days.items():
            if day < since or (until is not None and day > until):
                continue
            for item in chats.values():
                received += int(item.get("in", 0))
                sent += int(item.get("out", 0))
        return {"in": received, "out": sent}


@dataclass
class MonitorUsage:
    """Session-local counters for viewers. Only the started flag is recovered."""

    source: str
    name: str
    starter: str | None = None
    started: bool = False
    since: datetime | None = None
    days: Days = field(default_factory=dict)


def _add(
    days: Days,
    day: str,
    source: str,
    name: str,
    *,
    seconds: int = 0,
    starts: int = 0,
    failures: int = 0,
    alarms: dict[str, int] | None = None,
) -> None:
    row = days.setdefault(day, {}).setdefault(
        source, {"seconds": 0, "starts": 0, "failures": 0, "alarms": {}}
    )
    row["name"] = name
    row["seconds"] += seconds
    row["starts"] += starts
    row["failures"] += failures
    for profile, count in (alarms or {}).items():
        row["alarms"][profile] = row["alarms"].get(profile, 0) + count


class BabyphoneStats:
    """Persist only station totals. Client-chosen IDs cannot prove past access."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store = FlushableStore(
            hass, STORE_VERSION, f"{DOMAIN}.babyphone_stats", private=True
        )
        self._days: Days = {}
        # Separate in-memory views prevent a new grant or a reused station ID
        # from revealing unrelated sessions. Never persist accounts or grants.
        self._own: dict[str, Days] = {}
        self._loaded = False
        self.retention_days = 365

    async def async_load(self) -> None:
        """Load once, retaining pending writes across entry reloads."""
        if not self._loaded:
            data = await self._store.async_load() or {}
            self._days = dict(data.get("days") or {})
            self._loaded = True
        self.prune(())

    async def async_flush(self) -> None:
        """Finish pending writes when the entry unloads."""
        await self._store.async_flush()

    def prune(self, sessions: Iterable[MonitorUsage]) -> None:
        """Prune all views, including long-running sessions."""
        if _prune_days(self._days, self.retention_days):
            for user, days in list(self._own.items()):
                _prune_days(days, self.retention_days)
                if not days:
                    del self._own[user]
            for usage in sessions:
                _prune_days(usage.days, self.retention_days)
            self._save()

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"days": self._days}, 5)

    def record(self, usage: MonitorUsage, day: str, **counts: Any) -> None:
        """Count once globally and in the two narrower permission scopes."""
        if not self._loaded:
            return
        _add(self._days, day, usage.source, usage.name, **counts)
        _add(usage.days, day, usage.source, usage.name, **counts)
        if usage.starter:
            own = self._own.setdefault(usage.starter, {})
            _add(own, day, usage.source, usage.name, **counts)
        self._save()

    def ready(self, usage: MonitorUsage) -> None:
        """Start the clock only for a live capture, including after recovery."""
        now = dt_util.utcnow().replace(microsecond=0)
        usage.since = now
        if not usage.started:
            usage.started = True
            self.record(usage, dt_util.as_local(now).date().isoformat(), starts=1)

    def checkpoint(self, usage: MonitorUsage, *, pause: bool = False) -> None:
        """Split at local midnight, subtracting UTC instants even on DST days."""
        start = usage.since
        if start is None:
            return
        now = dt_util.utcnow().replace(microsecond=0)
        while start < now:
            day = dt_util.as_local(start).date()
            midnight = dt_util.start_of_local_day(day + timedelta(days=1))
            end = min(now, dt_util.as_utc(midnight))
            self.record(
                usage, day.isoformat(), seconds=int((end - start).total_seconds())
            )
            start = end
        usage.since = None if pause else start

    def days(self, user: str | None, visible: Iterable[MonitorUsage]) -> Days:
        """Admins get all stations. Others get own starts and current grants."""
        if user is None:
            return self._days
        result: Days = {}
        for days in [
            self._own.get(user, {}),
            *(s.days for s in visible if s.starter != user),
        ]:
            for day, stations in days.items():
                for source, row in stations.items():
                    _add(result, day, source, **row)
        return result

    async def async_clear(self, sessions: Iterable[MonitorUsage]) -> int:
        """Discard all views and restart running clocks at the deletion boundary."""
        removed = len(self._days)
        self._days = {}
        self._own.clear()
        now = dt_util.utcnow().replace(microsecond=0)
        for usage in sessions:
            usage.days.clear()
            if usage.since is not None:
                usage.since = now
        await self._store.async_save({"days": self._days})
        return removed

    def totals(self) -> dict[str, int]:
        """No dates, station identifiers, account data or profile names."""
        totals = {
            "days": len(self._days),
            "seconds": 0,
            "starts": 0,
            "failures": 0,
            "alarms": 0,
        }
        for stations in self._days.values():
            for row in stations.values():
                for key in ("seconds", "starts", "failures"):
                    totals[key] += row[key]
                totals["alarms"] += sum(row["alarms"].values())
        return totals
