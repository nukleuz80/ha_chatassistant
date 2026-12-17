"""Messenger counter for the statistics tab (v2.23.0).

Optional and off by default. Once switched on, every message that passes the
messenger hub (received or sent, any module) is counted per day and chat.
Only numbers and the chat name are stored, never text or media. History from
before the switch-on is not fetched.

Data: .storage/chatassistant.message_stats, pruned after the call log's
retention days.
"""
from __future__ import annotations

from collections import OrderedDict
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import MESSAGE_STATS_STORE_KEY, SIGNAL_MESSAGE_STATS_UPDATED
from .flush_store import FlushableStore

STORE_VERSION = 1
SEEN_LIMIT = 2000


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
        self._days: dict[str, dict[str, dict[str, Any]]] = {}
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
        if not self.retention_days:
            return False
        limit = (dt_util.now().date() - timedelta(days=self.retention_days)).isoformat()
        old = [day for day in self._days if day < limit]
        for day in old:
            del self._days[day]
        return bool(old)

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

    def days(self, since: str | None = None) -> dict[str, dict[str, dict[str, Any]]]:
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
