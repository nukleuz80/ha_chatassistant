"""Optional encrypted direct-chat history stored exclusively on Home Assistant."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    DIRECT_CHAT_MAX_MESSAGES,
    DIRECT_CHAT_STORE_KEY,
    DIRECT_CHAT_STORE_VERSION,
)
from .privacy import UrlCipher

_LOGGER = logging.getLogger(__name__)


class DirectChatStore:
    """Persist direct-chat threads per local owner on Home Assistant only.

    - Standard mode (default at startup): message payloads are protected at rest
      using Home Assistant's local privacy key (`UrlCipher`).
    - Strict E2EE mode (after mutual consent): only browser-encrypted E2EE
      envelopes (`encrypted`) are stored; Home Assistant never sees plaintext.
    """

    def __init__(self, hass: HomeAssistant, cipher: UrlCipher) -> None:
        """Initialize the direct-chat store."""
        self._hass = hass
        self._cipher = cipher
        self._store: Store[dict[str, Any]] = Store(
            hass,
            DIRECT_CHAT_STORE_VERSION,
            DIRECT_CHAT_STORE_KEY,
            private=True,
        )
        # Structure: {owner_key: {thread_id: {"e2ee_enabled": bool, "pin": str|None, "messages": [...]}}}
        self._data: dict[str, dict[str, dict[str, Any]]] = {}
        self._loaded = False
        self._load_lock = asyncio.Lock()

    async def async_load(self) -> None:
        """Load persisted threads from .storage."""
        async with self._load_lock:
            if self._loaded:
                return
            await self._cipher.async_load()
            raw = await self._store.async_load()
            self._data = (
                raw["owners"]
                if isinstance(raw, dict) and isinstance(raw.get("owners"), dict)
                else {}
            )
            self._loaded = True

    async def _async_save(self) -> None:
        """Persist current threads to .storage."""
        await self._store.async_save({"owners": self._data})

    def _thread(
        self, owner_key: str, thread_id: str, *, create: bool = False
    ) -> dict[str, Any] | None:
        owners = self._data
        if owner_key not in owners:
            if not create:
                return None
            owners[owner_key] = {}
        threads = owners[owner_key]
        if thread_id not in threads:
            if not create:
                return None
            threads[thread_id] = {
                "e2ee_enabled": False,
                "pin": None,
                "messages": [],
            }
        return threads[thread_id]

    def _seal_entry(self, entry: dict[str, Any]) -> dict[str, Any]:
        """Protect standard plaintext fields at rest using HA's local cipher."""
        if entry.get("encrypted"):
            # Strict E2EE envelope: store ciphertext only, strip any plaintext
            return {
                "mid": entry.get("mid"),
                "ts": entry.get("ts"),
                "is_me": bool(entry.get("is_me")),
                "sender_id": entry.get("sender_id"),
                "sender_name": entry.get("sender_name"),
                "target_id": entry.get("target_id"),
                "encrypted": entry["encrypted"],
                "reactions": entry.get("reactions") or {},
                "edited": bool(entry.get("edited")),
                "deleted": bool(entry.get("deleted")),
            }
        raw = json.dumps(entry, ensure_ascii=False)
        return {
            "mid": entry.get("mid"),
            "ts": entry.get("ts"),
            "sealed": self._cipher.encrypt(raw),
        }

    def _open_entry(self, stored: dict[str, Any]) -> dict[str, Any] | None:
        """Restore a stored entry."""
        if not isinstance(stored, dict):
            return None
        if stored.get("encrypted"):
            return dict(stored)
        sealed = stored.get("sealed")
        if not isinstance(sealed, str) or not sealed:
            return None
        plain = self._cipher.decrypt(sealed)
        if not plain:
            return None
        try:
            obj = json.loads(plain)
        except ValueError:
            return None
        return obj if isinstance(obj, dict) else None

    def is_e2ee_enabled(self, owner_key: str, thread_id: str) -> bool:
        """Return whether strict E2EE is currently enabled for a thread."""
        thread = self._thread(owner_key, thread_id)
        return bool(thread and thread.get("e2ee_enabled"))

    async def async_set_e2ee(
        self, threads: list[tuple[str, str]], enabled: bool
    ) -> None:
        """Save the consent state for all affected local threads together."""
        await self.async_load()
        changed = False
        for owner_key, thread_id in threads:
            thread = self._thread(owner_key, thread_id, create=enabled)
            if thread is not None and bool(thread.get("e2ee_enabled")) != enabled:
                thread["e2ee_enabled"] = enabled
                changed = True
        if changed:
            await self._async_save()

    async def async_append(
        self, owner_key: str, thread_id: str, entry: dict[str, Any]
    ) -> bool:
        """Append one message if its storage format matches the loaded consent state."""
        await self.async_load()
        if self.is_e2ee_enabled(owner_key, thread_id) and not entry.get("encrypted"):
            return False
        thread = self._thread(owner_key, thread_id, create=True)
        assert thread is not None
        messages: list[dict[str, Any]] = thread.setdefault("messages", [])
        mid = entry.get("mid")
        if mid and any(isinstance(m, dict) and m.get("mid") == mid for m in messages):
            return True
        messages.append(self._seal_entry(entry))
        if len(messages) > DIRECT_CHAT_MAX_MESSAGES:
            del messages[: len(messages) - DIRECT_CHAT_MAX_MESSAGES]
        await self._async_save()
        return True

    async def async_apply_meta(
        self,
        owner_key: str,
        thread_id: str,
        meta: dict[str, Any],
        *,
        who: str,
    ) -> None:
        """Apply edit, delete, reaction, or pin updates to a persisted thread."""
        await self.async_load()
        thread = self._thread(owner_key, thread_id)
        if thread is None:
            return
        changed = False
        if isinstance(meta.get("pin"), dict):
            thread["pin"] = meta["pin"].get("mid") or None
            changed = True
        messages: list[dict[str, Any]] = thread.get("messages") or []
        react = meta.get("react")
        if isinstance(react, dict) and react.get("mid"):
            mid = react["mid"]
            emoji = str(react.get("emoji") or "")
            for idx, raw in enumerate(messages):
                if raw.get("mid") != mid:
                    continue
                if raw.get("encrypted"):
                    reacts = dict(raw.get("reactions") or {})
                    if emoji:
                        reacts[who] = emoji
                    else:
                        reacts.pop(who, None)
                    raw["reactions"] = reacts
                    changed = True
                else:
                    opened = self._open_entry(raw)
                    if opened is not None:
                        reacts = dict(opened.get("reactions") or {})
                        if emoji:
                            reacts[who] = emoji
                        else:
                            reacts.pop(who, None)
                        opened["reactions"] = reacts
                        messages[idx] = self._seal_entry(opened)
                        changed = True
                break
        edit = meta.get("edit")
        if isinstance(edit, dict) and edit.get("mid") and isinstance(edit.get("text"), str):
            mid = edit["mid"]
            for idx, raw in enumerate(messages):
                if raw.get("mid") != mid or raw.get("encrypted"):
                    continue
                opened = self._open_entry(raw)
                if opened is not None and not opened.get("deleted"):
                    opened["text"] = edit["text"]
                    opened["edited"] = True
                    messages[idx] = self._seal_entry(opened)
                    changed = True
                break
        delete = meta.get("del")
        if isinstance(delete, dict) and delete.get("mid"):
            mid = delete["mid"]
            for idx, raw in enumerate(messages):
                if raw.get("mid") != mid:
                    continue
                if raw.get("encrypted"):
                    raw["deleted"] = True
                    raw["reactions"] = {}
                    if thread.get("pin") == mid:
                        thread["pin"] = None
                    changed = True
                else:
                    opened = self._open_entry(raw)
                    if opened is not None:
                        opened["deleted"] = True
                        opened["text"] = None
                        opened["image"] = None
                        opened["media"] = None
                        opened["reply"] = None
                        opened["reactions"] = {}
                        messages[idx] = self._seal_entry(opened)
                        if thread.get("pin") == mid:
                            thread["pin"] = None
                        changed = True
                break
        if changed:
            await self._async_save()

    async def async_get_thread(
        self, owner_key: str, thread_id: str
    ) -> dict[str, Any]:
        """Return restored thread messages, pin, and E2EE status."""
        await self.async_load()
        thread = self._thread(owner_key, thread_id)
        if thread is None:
            return {"e2ee_enabled": False, "pin": None, "messages": []}
        restored: list[dict[str, Any]] = []
        for raw in thread.get("messages") or []:
            opened = self._open_entry(raw)
            if opened is not None:
                restored.append(opened)
        return {
            "e2ee_enabled": bool(thread.get("e2ee_enabled")),
            "pin": thread.get("pin"),
            "messages": restored,
        }

    async def async_clear_thread(self, owner_key: str, thread_id: str) -> None:
        """Delete one thread for the owner."""
        await self.async_load()
        owners = self._data.get(owner_key)
        if isinstance(owners, dict) and thread_id in owners:
            owners.pop(thread_id, None)
            if not owners:
                self._data.pop(owner_key, None)
            await self._async_save()

    async def async_clear_all(self) -> None:
        """Delete all stored direct-chat histories."""
        self._data = {}
        self._loaded = True
        await self._async_save()
