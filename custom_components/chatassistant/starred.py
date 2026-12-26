"""Per-user local store for starred messenger messages (F12)."""
from __future__ import annotations

from datetime import timedelta
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers.event import async_track_time_interval

from .const import DOMAIN
from .flush_store import FlushableStore
from .messenger.base import deletion_id
from .runtime_data import get_runtime_data

STARRED_STORE_KEY = f"{DOMAIN}.starred"
STARRED_STORE_VERSION = 1
MAX_STARRED_PER_USER = 2000
TEXT_PREVIEW_MAX = 240


class StarredStore:
    """Persist starred messenger messages separately per Home Assistant user."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; call async_load() before reading or writing."""
        self._hass = hass
        self._store: FlushableStore = FlushableStore(
            hass, STARRED_STORE_VERSION, STARRED_STORE_KEY, private=True
        )
        # user_id -> newest-first list of starred item dicts
        self._users: dict[str, list[dict[str, Any]]] = {}
        self._loaded = False

    async def async_load(self) -> None:
        """Load persisted stars once."""
        if self._loaded:
            return
        raw = await self._store.async_load()
        users = raw.get("users") if isinstance(raw, dict) else None
        loaded: dict[str, list[dict[str, Any]]] = {}
        if isinstance(users, dict):
            for uid, items in users.items():
                if not isinstance(uid, str) or not uid or not isinstance(items, list):
                    continue
                valid = [
                    item
                    for item in items
                    if isinstance(item, dict)
                    and item.get("module")
                    and item.get("chat_id")
                    and item.get("message_id")
                ]
                if valid:
                    loaded[uid] = valid[:MAX_STARRED_PER_USER]
        self._users = loaded
        self._loaded = True

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"users": self._users}, 5)

    async def async_flush(self) -> None:
        """Write a pending delayed save now, so the next instance loads it."""
        await self._store.async_flush()

    def _key(self, module: str, chat_id: str, message_id: str) -> tuple[str, str, str]:
        return str(module), str(chat_id), deletion_id(str(module), message_id)

    def star(
        self,
        user_id: str,
        *,
        module: str,
        chat_id: str,
        message_id: str,
        ts: str | None = None,
        text: str = "",
        sender: str = "",
        media: str | None = None,
        chat_name: str = "",
    ) -> dict[str, Any]:
        """Star a message for one user, dropping oldest entries above the limit."""
        items = self._users.setdefault(user_id, [])
        target = self._key(module, chat_id, message_id)
        items[:] = [
            item
            for item in items
            if self._key(item["module"], item["chat_id"], item["message_id"]) != target
        ]
        entry: dict[str, Any] = {
            "module": str(module),
            "chat_id": str(chat_id),
            "message_id": str(message_id),
            "starred_at": time.time(),
            "ts": ts,
            "text": str(text or "")[:TEXT_PREVIEW_MAX],
            "sender": str(sender or "")[:120],
            "media": str(media) if media else None,
            "chat_name": str(chat_name or "")[:120],
        }
        items.insert(0, entry)
        if len(items) > MAX_STARRED_PER_USER:
            del items[MAX_STARRED_PER_USER:]
        self._save()
        return entry

    def unstar(
        self, user_id: str, module: str, chat_id: str, message_id: str
    ) -> bool:
        """Remove a star for one user; return True when an entry was removed."""
        items = self._users.get(user_id)
        if not items:
            return False
        target = self._key(module, chat_id, message_id)
        kept = [
            item
            for item in items
            if self._key(item["module"], item["chat_id"], item["message_id"]) != target
        ]
        if len(kept) == len(items):
            return False
        if kept:
            self._users[user_id] = kept
        else:
            del self._users[user_id]
        self._save()
        return True

    def starred_ids(self, user_id: str, module: str, chat_id: str) -> set[str]:
        """Return normalized message IDs starred by user_id in one chat."""
        return {
            deletion_id(item["module"], item["message_id"])
            for item in self._users.get(user_id, [])
            if item["module"] == module and item["chat_id"] == chat_id
        }

    def list_starred(
        self,
        user_id: str,
        *,
        module: str | None = None,
        chat_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Return paginated starred messages strictly for user_id."""
        items = [
            item
            for item in self._users.get(user_id, [])
            if (not module or item["module"] == module)
            and (not chat_id or item["chat_id"] == chat_id)
        ]
        total = len(items)
        safe_offset = max(0, offset)
        safe_limit = max(1, min(limit, 200))
        page = items[safe_offset : safe_offset + safe_limit]
        return {
            "items": page,
            "total": total,
            "has_more": safe_offset + len(page) < total,
        }

    def remove_message(self, module: str, chat_id: str, message_id: str) -> int:
        """Remove stars for a deleted message across all users."""
        target = self._key(module, chat_id, message_id)
        removed = 0
        for uid in list(self._users):
            items = self._users[uid]
            kept = [
                item
                for item in items
                if self._key(item["module"], item["chat_id"], item["message_id"]) != target
            ]
            if len(kept) != len(items):
                removed += len(items) - len(kept)
                if kept:
                    self._users[uid] = kept
                else:
                    del self._users[uid]
        if removed:
            self._save()
        return removed

    def remove_chat(self, module: str, chat_id: str) -> int:
        """Remove all stars belonging to a removed chat across all users."""
        removed = 0
        for uid in list(self._users):
            items = self._users[uid]
            kept = [
                item
                for item in items
                if not (item["module"] == module and item["chat_id"] == chat_id)
            ]
            if len(kept) != len(items):
                removed += len(items) - len(kept)
                if kept:
                    self._users[uid] = kept
                else:
                    del self._users[uid]
        if removed:
            self._save()
        return removed

    def remove_user(self, user_id: str) -> int:
        """Delete all stars of a removed Home Assistant user."""
        removed = len(self._users.pop(user_id, []))
        if removed:
            self._save()
        return removed

    def prune_retention(
        self, retention_days: int, now: float | None = None
    ) -> int:
        """Drop starred copies older than retention_days (when > 0)."""
        if retention_days <= 0:
            return 0
        cutoff = (now if now is not None else time.time()) - retention_days * 86400
        removed = 0
        for uid in list(self._users):
            items = self._users[uid]
            kept = [
                item
                for item in items
                if float(item.get("starred_at") or 0) >= cutoff
            ]
            if len(kept) != len(items):
                removed += len(items) - len(kept)
                if kept:
                    self._users[uid] = kept
                else:
                    del self._users[uid]
        if removed:
            self._save()
        return removed


def starred_store(hass: HomeAssistant) -> StarredStore:
    """Return the shared StarredStore instance for this Home Assistant."""
    runtime_data = get_runtime_data(hass)
    if runtime_data is not None:
        if runtime_data.starred_store is None:
            runtime_data.starred_store = StarredStore(hass)
        return runtime_data.starred_store
    domain_data = hass.data.setdefault(DOMAIN, {})
    store: StarredStore | None = domain_data.get("starred_store")
    if store is None:
        store = StarredStore(hass)
        domain_data["starred_store"] = store
    return store


async def async_setup_starred_lifecycle(
    hass: HomeAssistant, entry: ConfigEntry, retention_days: int
) -> None:
    """Load starred messages, prune retention on start/daily, and clean up removed users."""
    store = starred_store(hass)
    await store.async_load()
    # A reload builds a new store that reads the disk: write pending changes
    # before it does, or the two delayed saves overwrite each other.
    entry.async_on_unload(store.async_flush)
    days = max(0, int(retention_days or 0))
    if days > 0:
        store.prune_retention(days)

        async def _prune_daily(_now: Any = None) -> None:
            await store.async_load()
            store.prune_retention(days)

        entry.async_on_unload(
            async_track_time_interval(hass, _prune_daily, timedelta(days=1))
        )

    async def _on_user_removed(event: Event) -> None:
        user_id = str(event.data.get("user_id") or "")
        if not user_id:
            return
        await store.async_load()
        store.remove_user(user_id)

    entry.async_on_unload(hass.bus.async_listen("user_removed", _on_user_removed))
