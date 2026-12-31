"""One-time texts for messengers and chats without a view-once function.

The text is sent as a normal message and deleted for everyone after a few
minutes, also when Home Assistant restarts in between. Only deletion metadata is
stored, never the text. Archive and family group skip these messages.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
import re
import time
from typing import TYPE_CHECKING, Any, TypedDict

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import ONCE_TEXT_STORE_KEY
from .flush_store import FlushableStore
from .messenger.base import (
    STATUS_CONNECTED,
    MessengerError,
    MessengerSendUnconfirmedError,
    deleted_message,
    deletion_id,
    messenger_action_error,
)
from .messenger.matrix import MatrixModule
from .messenger.whatsapp_waha import WahaWhatsAppModule
from .scheduled import _unclear
from .texts import home_text

if TYPE_CHECKING:
    from .messenger import MessengerHub

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1
SEND_TIMEOUT = 30
ID_TIMEOUT = 10  # wait for the ID of a message the gateway did not name
RETRY_DELAY = 60
MAX_TRIES = 10  # with a connected messenger
GIVE_UP = 86400  # seconds after the planned time, also without a connection
IN_FLIGHT = 600  # a late confirmation still gets deleted
# A code block keeps characters like * and _ that these would use as formatting
_CODE_BLOCKS = {
    "discord": "```\n{}\n```",
    "telegram": "```{}```",
    "whatsapp": "```{}```",
}


class _Deletion(TypedDict):
    module: str
    chat_id: str
    account: str
    message_id: str
    due: float
    next: float
    tries: int
    failed: bool


def _fingerprint(module: str, text: object) -> int:
    """Compare sent and reported texts without the code block."""
    value = str(text or "").strip()
    if module in _CODE_BLOCKS and value.startswith("```") and value.endswith("```"):
        value = value[3:-3].strip()
    # Process-local only. Never retain the secret while waiting for a late echo.
    return hash(value)


class _InFlight:
    """A text on its way whose message ID may still be unknown."""

    def __init__(
        self, module: str, chat_id: str, text: str, due: float, account: str
    ) -> None:
        self.module = module
        self.chat_id = chat_id
        self.account = account
        self.fingerprint = _fingerprint(module, text)
        self.due = due
        self.until = time.time() + IN_FLIGHT
        self.preview = _fingerprint(module, text[:200])
        self.known = asyncio.Event()
        self.echo: str | None = None
        self.masked_ids: set[str] = set()
        self.sending = True


class OnceTexts:
    """Sent one-time texts that still have to be deleted."""

    def __init__(self, hass: HomeAssistant, hub: MessengerHub) -> None:
        """Prepare the store; async_start() loads it and arms the timer."""
        self._hass = hass
        self._hub = hub
        self._store = FlushableStore(
            hass, STORE_VERSION, ONCE_TEXT_STORE_KEY, private=True
        )
        self._items: list[_Deletion] = []
        self._in_flight: list[_InFlight] = []
        self._unsub: CALLBACK_TYPE | None = None
        self._loaded = False
        self._running = False
        self._lock = asyncio.Lock()
        self._tasks: set[asyncio.Task[None]] = set()
        self._sends: set[asyncio.Task[dict[str, Any]]] = set()
        hub.once_texts = self
        hub.archive.skip = self.is_once_text

    async def async_start(self) -> None:
        """Load what still has to be deleted and continue."""
        if not self._loaded:
            data = await self._store.async_load() or {}
            stored = data.get("items")
            if isinstance(stored, list):
                for item in stored:
                    if not isinstance(item, dict):
                        continue
                    self._items.append(
                        _Deletion(
                            module=item["module"],
                            chat_id=item["chat_id"],
                            account=item.get("account", ""),
                            message_id=item["message_id"],
                            due=item["due"],
                            next=item["next"],
                            tries=item["tries"],
                            failed=item.get("failed", False),
                        )
                    )
            self._loaded = True
        self._running = True
        self._arm()

    @callback
    def async_stop(self) -> None:
        """Stop the timer; the next start continues."""
        self._running = False
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        for task in (*self._tasks, *self._sends):
            task.cancel()
        for flight in self._in_flight:
            flight.known.set()

    async def async_send(
        self,
        module_key: str,
        chat_id: str,
        text: str,
        minutes: int,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send a text and plan its deletion for everyone."""
        if type(minutes) is not int or minutes not in (1, 5, 15, 60):
            raise messenger_action_error("messenger_once_text_minutes")
        module = self._hub.modules.get(module_key)
        if (
            not self._running
            or module is None
            or module.status != STATUS_CONNECTED
            or "delete_for_all" not in module.capabilities
            or chat_id.startswith("import_")
            # Signal keeps a local text history. Only use its view-once upload.
            or module_key == "signal"
            or (module_key == "telegram" and not re.fullmatch(r"-[1-9][0-9]*", chat_id))
            or (isinstance(module, MatrixModule) and not module.can_redact_own(chat_id))
        ):
            raise messenger_action_error("messenger_delete_unavailable")
        if block := _CODE_BLOCKS.get(module_key):
            if "`" in text:
                raise messenger_action_error("messenger_once_text_backtick")
            text = block.format(text)
        flight = _InFlight(
            module_key,
            chat_id,
            text,
            time.time() + minutes * 60,
            self._hub.action_account(module),
        )
        self._in_flight.append(flight)
        self._arm()
        send = self._hass.async_create_task(
            module.async_send_text(chat_id, text, reply_to)
        )
        self._sends.add(send)
        try:
            sent = await asyncio.wait_for(send, SEND_TIMEOUT)
        except asyncio.CancelledError as err:
            if self._running:
                raise
            raise MessengerSendUnconfirmedError(
                translation_key="messenger_once_text_unconfirmed"
            ) from err
        except Exception as err:  # gateway errors may echo the text
            if _unclear(err) or flight.echo is not None:
                if flight.echo is not None:
                    self._track(flight, flight.echo)
                raise MessengerSendUnconfirmedError(
                    translation_key="messenger_once_text_unconfirmed"
                ) from err
            self._in_flight.remove(flight)
            self._arm()
            raise messenger_action_error("messenger_once_text_failed") from err
        finally:
            self._sends.discard(send)
            flight.sending = False

        # A concurrent outgoing message can have the same text. Only fall
        # back to the event when the gateway supplied no authoritative ID.
        mid = sent.get("id") or flight.echo
        if mid is not None:
            self._track(flight, mid)
        else:
            try:
                await asyncio.wait_for(flight.known.wait(), ID_TIMEOUT)
            except TimeoutError as err:
                raise messenger_action_error("messenger_once_text_unconfirmed") from err
            mid = flight.echo
        if mid is None or not self._running:
            raise messenger_action_error("messenger_once_text_unconfirmed")
        await self._async_save_confirmed(flight, str(mid))
        return self.masked(
            {**sent, "module": module_key, "chat_id": chat_id, "id": mid}
        )

    async def _async_save_confirmed(self, flight: _InFlight, mid: str) -> None:
        """Store.async_save logs write failures. Verify through a fresh reader."""
        reader: Store[dict[str, Any]] = Store(
            self._hass, STORE_VERSION, ONCE_TEXT_STORE_KEY, private=True
        )
        try:
            await self._store.async_save(self._data())
            saved = await reader.async_load() or {}
        except (HomeAssistantError, OSError):
            saved = {}
        if not self._running or not any(
            item["module"] == flight.module
            and item["account"] == flight.account
            and item["chat_id"] == flight.chat_id
            and item["message_id"] == mid
            and item["due"] == flight.due
            for item in saved.get("items", [])
        ):
            self._save()
            raise messenger_action_error("messenger_once_text_unconfirmed")

    def masked(self, message: dict[str, Any]) -> dict[str, Any]:
        """Keep message position and manual deletion, stripping links and previews."""
        return {
            **deleted_message(message),
            "deleted": False,
            "once_text": True,
            "delete_allowed": message.get("delete_allowed"),
            "delete_until": message.get("delete_until"),
            "text": home_text(self._hass, "once_text_label"),
        }

    def _same_chat(self, key: str, first: str, second: str) -> bool:
        if first == second:
            return True
        module = self._hub.modules.get(key)
        return isinstance(module, WahaWhatsAppModule) and (
            module.canonical_chat_id(first) == module.canonical_chat_id(second)
        )

    def _same_account(self, key: str, account: str) -> bool:
        module = self._hub.modules.get(key)
        if module is None:
            return False
        current = self._hub.action_account(module)
        if current == account:
            return True
        if key != "whatsapp":
            return False
        # WAHA can learn the phone or LID later. Require a common identity
        # in the same slot and reject any conflicting known identity.
        common = [
            a == b for a, b in zip(account.split("."), current.split(".")) if a and b
        ]
        return bool(common) and all(common)

    def _message_key(self, module: str, chat_id: str, mid: int | str) -> str:
        value = deletion_id(module, mid)
        if module == "telegram" and value.isascii() and value.isdecimal():
            return value.lstrip("0") or "0"
        if module == "whatsapp":
            # WAHA quotes carry just the stanza ID. Only strip an outgoing
            # envelope if its embedded chat is a known alias of this chat.
            parts = value.split("_", 2)
            if (
                len(parts) == 3
                and parts[0] == "true"
                and self._same_chat(module, chat_id, parts[1])
            ):
                return parts[2]
        return value

    def tracked(self, module: str, chat_id: str, message_id: int | str) -> bool:
        """Match a known ID, including WhatsApp's different chat aliases."""
        mid = self._message_key(module, chat_id, message_id)
        return any(
            item["module"] == module
            and self._same_chat(module, item["chat_id"], chat_id)
            and self._message_key(module, chat_id, item["message_id"]) == mid
            for item in self._items
        )

    def protected(
        self, module: str, chat_id: str, mid: int | str | None, text: object = None
    ) -> bool:
        """Protect previews and actions without treating them as receipts."""
        if mid is not None and self.tracked(module, chat_id, mid):
            return True
        if not self._in_flight:
            return False
        key = self._message_key(module, chat_id, mid) if mid is not None else None
        fingerprint = _fingerprint(module, text) if text else None
        return any(
            flight.module == module
            and flight.until > time.time()
            and self._same_chat(module, flight.chat_id, chat_id)
            and (
                key in flight.masked_ids
                or fingerprint in (flight.fingerprint, flight.preview)
            )
            for flight in self._in_flight
        )

    @callback
    def is_once_text(self, message: dict[str, Any], *, live: bool = False) -> bool:
        """Only live outgoing events may confirm a send, never a history page."""
        if message.get("once_text"):
            return True
        if message.get("deleted") or message.get("id") in (None, ""):
            return False
        if not self._items and not self._in_flight:
            return False
        module, chat_id = str(message.get("module")), str(message.get("chat_id"))
        if self.tracked(module, chat_id, message["id"]):
            return True
        if not self._in_flight or not message.get("out"):
            return False
        fingerprint = _fingerprint(module, message.get("text"))
        for flight in self._in_flight:
            if (
                flight.until > time.time()
                and flight.module == module
                and flight.fingerprint == fingerprint
                and self._same_chat(module, flight.chat_id, chat_id)
            ):
                # History can hide a provisional ID from edits and forwarding,
                # but only a live event can turn it into a deletion target.
                flight.masked_ids.add(self._message_key(module, chat_id, message["id"]))
                if (
                    live
                    and self._running
                    and self._same_account(module, flight.account)
                ):
                    flight.echo = str(message["id"])
                    if not flight.sending:
                        self._track(flight, flight.echo)
                return True
        return False

    @callback
    def _track(self, flight: _InFlight, message_id: int | str) -> None:
        self._in_flight.remove(flight)
        self._items.append(
            {
                "module": flight.module,
                "chat_id": flight.chat_id,
                "account": flight.account,
                "message_id": str(message_id),
                "failed": False,
                "due": flight.due,
                "next": flight.due,
                "tries": 0,
            }
        )
        flight.known.set()
        self._save()
        self._arm()

    def _data(self) -> dict[str, Any]:
        return {"items": [dict(item) for item in self._items]}

    @callback
    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)

    @callback
    def _arm(self) -> None:
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        # A failed deletion stays protected even when no more retries are due.
        pending = [i["next"] for i in self._items if not i["failed"]]
        pending.extend(flight.until for flight in self._in_flight)
        if not self._running or not pending:
            return
        when = dt_util.utc_from_timestamp(max(min(pending), time.time() + 0.5))
        self._unsub = async_track_point_in_utc_time(self._hass, self._fire, when)

    @callback
    def _fire(self, _now: datetime) -> None:
        self._unsub = None
        task = self._hass.async_create_task(self._async_run_due(), eager_start=True)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _async_run_due(self) -> None:
        async with self._lock:
            now = time.time()
            self._in_flight = [f for f in self._in_flight if f.until > now]
            for item in list(self._items):
                if not item["failed"] and item["next"] <= now:
                    await self._async_delete(item)
        self._save()
        self._arm()

    async def _async_delete(self, item: _Deletion) -> None:
        key, chat_id, mid = item["module"], item["chat_id"], item["message_id"]
        if not self._hub.is_deleted(key, chat_id, mid):
            module = self._hub.modules.get(key)
            connected = (
                module is not None
                and module.status == STATUS_CONNECTED
                and self._same_account(key, item["account"])
            )
            try:
                if module is None or not connected:
                    raise MessengerError("not connected")
                await asyncio.wait_for(
                    module.async_delete_message(chat_id, mid), SEND_TIMEOUT
                )
            except Exception as err:  # noqa: BLE001 - library errors vary, try again
                _LOGGER.debug("One-time text not deleted (%s)", type(err).__name__)
                item["tries"] += connected
                item["next"] = time.time() + RETRY_DELAY
                if item["tries"] >= MAX_TRIES or time.time() > item["due"] + GIVE_UP:
                    self._give_up(item)
                return
            if not self._hub.is_deleted(key, chat_id, mid):
                self._hub.emit_deleted(key, chat_id, mid)
        self._items.remove(item)

    def _give_up(self, item: _Deletion) -> None:
        item["failed"] = True
        _LOGGER.warning("A one-time text in %s could not be deleted", item["module"])
        # Every signed-in user can read notifications: only name the messenger
        persistent_notification.async_create(
            self._hass,
            home_text(self._hass, "once_text_failed", module=item["module"]),
            title="ChatAssistant",
            notification_id=f"chatassistant_once_text_{item['module']}",
        )
