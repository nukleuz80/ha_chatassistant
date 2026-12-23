"""Remember read chats locally when read receipts are off (v2.56.1).

Without read receipts nothing tells the messenger that a chat was read, so it
keeps reporting the old unread count and every reload brought it back. We
store the count at the time of reading and show only what came after.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from ..flush_store import FlushableStore

STORAGE_KEY = "chatassistant.read_markers"
STORAGE_VERSION = 1
MAX_MARKERS = 500


class ReadMarkers:
    """Per chat: the server's unread count when the user read it here."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the markers."""
        self._store: Store[dict[str, Any]] = FlushableStore(hass, STORAGE_VERSION, STORAGE_KEY)
        self._base: dict[str, int] = {}
        self._seen: dict[str, int] = {}
        self._loaded = False
        self._cleared: set[str] = set()

    @staticmethod
    def key(module: str, chat_id: str) -> str:
        """Return the storage key of one chat."""
        return f"{module}:{chat_id}"

    async def async_load(self) -> None:
        """Load once."""
        if self._loaded:
            return
        data = await self._store.async_load() or {}
        base = data.get("base") or {}
        self._base = {
            str(k): int(v)
            for k, v in base.items()
            if isinstance(v, int) and v > 0 and str(k) not in self._cleared
        }
        self._loaded = True
        if self._cleared:
            self._cleared.clear()
            self._save()

    def _save(self) -> None:
        if len(self._base) > MAX_MARKERS:
            self._base = dict(list(self._base.items())[-MAX_MARKERS:])
        self._store.async_delay_save(lambda: {"base": self._base}, 2)

    def apply(self, chats: list[dict[str, Any]]) -> None:
        """Lower each chat's unread count by what was read here (in place)."""
        changed = False
        for chat in chats:
            key = self.key(str(chat.get("module")), str(chat.get("id")))
            server = int(chat.get("unread") or 0)
            self._seen[key] = server
            base = self._base.get(key)
            if base is None:
                continue
            if server < base:
                # Read on another device: the server count is right again
                self._base.pop(key)
                changed = True
                continue
            chat["unread"] = server - base
        if changed:
            self._save()

    def clear(self, module: str, chat_id: str) -> None:
        """Drop the marker: the chat was read elsewhere, the server count is right."""
        key = self.key(module, chat_id)
        if not self._loaded:
            self._cleared.add(key)
        elif self._base.pop(key, None) is not None:
            self._save()

    def mark(self, module: str, chat_id: str, server_unread: int | None) -> None:
        """Remember that everything up to now was read here."""
        key = self.key(module, chat_id)
        count = server_unread if server_unread is not None else self._seen.get(key, 0)
        if count > 0:
            self._base[key] = count
            self._seen[key] = count
            self._save()
