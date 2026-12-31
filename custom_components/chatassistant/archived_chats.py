"""Messenger chats a user has archived in the card.

Only ChatAssistant knows about it: nothing is sent to the messenger services.
Not to be confused with the message archive (SQLite), which keeps messages.
"""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import DOMAIN, SIGNAL_ARCHIVED_CHATS
from .flush_store import FlushableStore

ARCHIVED_CHATS_STORE_KEY = f"{DOMAIN}.archived_chats"
ARCHIVED_CHATS_STORE_VERSION = 1
MAX_ARCHIVED_PER_USER = 1000
_FIELDS = ("module", "id", "name", "kind")


class ArchivedChats:
    """Remember the archived chats of every Home Assistant user."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; call async_load() before use."""
        self._hass = hass
        self._store = FlushableStore(
            hass, ARCHIVED_CHATS_STORE_VERSION, ARCHIVED_CHATS_STORE_KEY, private=True
        )
        # user_id -> (module, chat id) -> chat, oldest first
        self._users: dict[str, dict[tuple[str, str], dict[str, str]]] = {}

    async def async_load(self) -> None:
        """Load the saved chats, ignoring damaged entries."""
        raw = await self._store.async_load()
        users = raw.get("users") if isinstance(raw, dict) else None
        self._users = {}
        for uid, chats in (users if isinstance(users, dict) else {}).items():
            valid = [
                {field: str(chat.get(field) or "") for field in _FIELDS}
                for chat in (chats if isinstance(chats, list) else [])
                if isinstance(chat, dict) and chat.get("module") and chat.get("id")
            ]
            if valid:
                self._users[str(uid)] = {
                    (chat["module"], chat["id"]): chat
                    for chat in valid[-MAX_ARCHIVED_PER_USER:]
                }

    def _save(self) -> None:
        self._store.async_delay_save(
            lambda: {
                "users": {uid: list(chats.values()) for uid, chats in self._users.items()}
            },
            1,
        )

    async def async_flush(self) -> None:
        """Write a pending change now, so the next instance loads it."""
        await self._store.async_flush()

    def is_archived(self, user_id: str, module: str, chat_id: str) -> bool:
        """Return True if this user has archived the chat."""
        return (module, chat_id) in self._users.get(user_id, {})

    def list_for(self, user_id: str) -> list[dict[str, str]]:
        """Return copies of the user's archived chats."""
        return [dict(chat) for chat in self._users.get(user_id, {}).values()]

    @callback
    def archive(
        self, user_id: str, module: str, chat_id: str, name: str = "", kind: str = "user"
    ) -> None:
        """Archive a chat; above the limit the oldest one returns to the list."""
        chats = self._users.setdefault(user_id, {})
        chats.pop((module, chat_id), None)
        chats[module, chat_id] = {
            "module": module,
            "id": chat_id,
            "name": name,
            "kind": kind,
        }
        self._save()
        self._notify(user_id, module, chat_id, True)
        while len(chats) > MAX_ARCHIVED_PER_USER:
            self.unarchive(user_id, *next(iter(chats)))

    @callback
    def unarchive(self, user_id: str, module: str, chat_id: str) -> None:
        """Put a chat back into the normal list."""
        chats = self._users.get(user_id, {})
        if chats.pop((module, chat_id), None) is None:
            return
        if not chats:
            del self._users[user_id]
        self._save()
        self._notify(user_id, module, chat_id, False)

    @callback
    def remove_user(self, user_id: str) -> None:
        """Forget a removed Home Assistant user."""
        if self._users.pop(user_id, None) is not None:
            self._save()

    @callback
    def keep_users(self, user_ids: set[str]) -> None:
        """Forget all users that are not in user_ids."""
        for user_id in self._users.keys() - user_ids:
            self.remove_user(user_id)

    def _notify(self, user_id: str, module: str, chat_id: str, archived: bool) -> None:
        """Tell the user's open cards and the unread counters."""
        async_dispatcher_send(
            self._hass,
            SIGNAL_ARCHIVED_CHATS,
            user_id,
            {
                "type": "chat_archived",
                "module": module,
                "chat_id": chat_id,
                "archived": archived,
            },
        )


async def async_setup_archived_chats(
    hass: HomeAssistant, entry: ConfigEntry
) -> ArchivedChats:
    """Return the loaded archived chats without those of removed users.

    Runs before the runtime data exists: a change that arrives while the
    entry is loading must not replace the saved chats.
    """
    store = ArchivedChats(hass)
    await store.async_load()
    # A user may have been removed while the entry was not loaded
    store.keep_users({user.id for user in await hass.auth.async_get_users()})
    entry.async_on_unload(store.async_flush)

    @callback
    def user_removed(event: Event) -> None:
        store.remove_user(str(event.data.get("user_id") or ""))

    entry.async_on_unload(hass.bus.async_listen("user_removed", user_removed))
    return store
