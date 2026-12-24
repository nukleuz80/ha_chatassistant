"""Unread texts for the child messenger account.

The child may share its Telegram account with the parents. The child could not
clear Telegram's own unread count and should not see what others have read. So
incoming texts are counted here.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from ..const import DOMAIN, SIGNAL_MESSENGER_EVENT
from ..flush_store import FlushableStore

if TYPE_CHECKING:
    from . import MessengerHub

BLOCKED = (
    "forwarded",
    "deleted",
    "media",
    "contact",
    "poll",
    "location",
    "group_event",
    "link",
)


def is_child_text(item: dict[str, Any]) -> bool:
    """Accept only plain texts, the same ones the child's history shows."""
    return (
        item.get("module") == "telegram"
        and bool(item.get("text"))
        and not any(item.get(key) for key in BLOCKED)
    )


class ChildUnread:
    """Count per contact for one child. Stores numbers, never message content."""

    def __init__(self, hub: MessengerHub) -> None:
        self._hub = hub
        self._store = FlushableStore(hub.hass, 1, f"{DOMAIN}.child_unread", private=True)
        # {"user": HA user, "account": Telegram account, "counts": {contact: n}}
        self._data: dict[str, Any] = {}
        self._subscribers: dict[Callable[[int], None], str] = {}
        self._remove: Callable[[], None] | None = None

    async def async_start(self) -> None:
        """Load before the modules connect, so no message is missed."""
        if self._remove:
            return
        self._data = await self._store.async_load() or {}
        self._remove = async_dispatcher_connect(
            self._hub.hass, SIGNAL_MESSENGER_EVENT, self._event
        )
        self._notify()

    async def async_stop(self) -> None:
        """Keep the WebSocket callbacks for the time after a reload."""
        if self._remove:
            self._remove()
            self._remove = None
        await self._store.async_flush()

    def subscribe(self, uid: str, send: Callable[[int], None]) -> Callable[[], None]:
        """Send the total now and after every change."""
        self._subscribers[send] = uid
        send(self.total(uid))

        @callback
        def unsubscribe() -> None:
            self._subscribers.pop(send, None)

        return unsubscribe

    def counts(self, uid: str) -> dict[str, int]:
        """Return the counts for the contacts shared right now."""
        account = self._account()
        if self._data.get("user") != uid or self._data.get("account") != account:
            return {}
        allowed = self._hub.child_contacts(uid, account)
        return {
            cid: count
            for cid, count in self._data.get("counts", {}).items()
            if cid in allowed
        }

    def total(self, uid: str) -> int:
        """Return the number for the sidebar."""
        return sum(self.counts(uid).values())

    def mark_read(self, uid: str, chat_id: str) -> None:
        """Clear the child's own count. Telegram does not learn about it."""
        if self.counts(uid).get(chat_id):
            del self._data["counts"][chat_id]
            self._changed()

    def _account(self) -> int | None:
        return getattr(self._hub.modules.get("telegram"), "account_id", None)

    def _notify(self) -> None:
        for send, uid in list(self._subscribers.items()):
            send(self.total(uid))

    def _changed(self) -> None:
        self._store.async_delay_save(lambda: self._data, 2)
        self._notify()

    @callback
    def _event(self, event: dict[str, Any]) -> None:
        if event.get("type") == "status":
            # Grants only apply while the shared account is connected.
            self._notify()
            return
        if event.get("type") != "message" or event.get("module") != "telegram":
            return
        item = event.get("message") or {}
        uid = self._hub.child_user
        account = self._account()
        chat_id = item.get("chat_id")
        if (
            item.get("out")
            or not is_child_text(item)
            or uid is None
            or chat_id not in self._hub.child_contacts(uid, account)
        ):
            return
        if self._data.get("user") != uid or self._data.get("account") != account:
            self._data = {"user": uid, "account": account, "counts": {}}
        counts = self._data["counts"]
        counts[chat_id] = counts.get(chat_id, 0) + 1
        self._changed()
