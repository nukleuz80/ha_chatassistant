"""One-time texts for messengers and chats without a view-once function.

The text is sent as a normal message and deleted for everyone after a few
minutes, also when Home Assistant restarts in between. Only the message ID is
stored, never the text. Archive and family group skip these messages.
"""
from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from datetime import datetime
import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from .const import ONCE_TEXT_STORE_KEY
from .flush_store import FlushableStore
from .messenger.base import (
    STATUS_CONNECTED,
    MessengerError,
    deletion_id,
    messenger_action_error,
)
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
KEEP_FAILED = 30 * 86400  # stays out of the archive this long
IN_FLIGHT = 600  # a late confirmation still gets deleted
# A code block keeps characters like * and _ that these would use as formatting
_CODE_BLOCKS = {"discord": "```\n{}\n```", "telegram": "```{}```", "whatsapp": "```{}```"}


def _plain(text: object) -> str:
    """Compare sent and reported texts without the code block."""
    return str(text or "").replace("```", "").strip()


class _InFlight:
    """A text on its way whose message ID may still be unknown."""

    def __init__(self, module: str, chat_id: str, text: str, due: float) -> None:
        self.key = module, chat_id, _plain(text)
        self.due = due
        self.until = time.time() + IN_FLIGHT
        self.known = asyncio.Event()


class OnceTexts:
    """Sent one-time texts that still have to be deleted."""

    def __init__(self, hass: HomeAssistant, hub: MessengerHub) -> None:
        """Prepare the store; async_start() loads it and arms the timer."""
        self._hass = hass
        self._hub = hub
        self._store = FlushableStore(
            hass, STORE_VERSION, ONCE_TEXT_STORE_KEY, private=True
        )
        self._items: list[dict[str, Any]] = []
        self._in_flight: list[_InFlight] = []
        self._unsub: CALLBACK_TYPE | None = None
        self._loaded = False
        self._running = False
        self._lock = asyncio.Lock()
        self._tasks: set[asyncio.Task[None]] = set()
        hub.once_texts = self
        hub.archive.skip = self.is_once_text

    async def async_start(self) -> None:
        """Load what still has to be deleted and continue."""
        if not self._loaded:
            data = await self._store.async_load() or {}
            stored = data.get("items")
            if isinstance(stored, list):
                self._items = [i for i in stored if isinstance(i, dict)] + self._items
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
        for task in list(self._tasks):
            task.cancel()

    async def async_send(
        self, module_key: str, chat_id: str, text: str, minutes: int,
        reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send a text and plan its deletion for everyone."""
        module = self._hub.get(module_key)
        if (
            module.status != STATUS_CONNECTED
            or "delete_for_all" not in module.capabilities
            or chat_id.startswith("import_")
        ):
            raise messenger_action_error("messenger_delete_unavailable")
        if block := _CODE_BLOCKS.get(module_key):
            if "`" in text:
                raise messenger_action_error("messenger_once_text_backtick")
            text = block.format(text)
        flight = _InFlight(module_key, chat_id, text, time.time() + minutes * 60)
        self._in_flight.append(flight)
        # After an error the text may have arrived: its report starts the deletion
        sent = await asyncio.wait_for(
            module.async_send_text(chat_id, text, reply_to), SEND_TIMEOUT
        )
        if sent.get("id") is not None:
            self._track(flight, sent["id"])
        else:
            try:
                await asyncio.wait_for(flight.known.wait(), ID_TIMEOUT)
            except TimeoutError as err:
                raise messenger_action_error("messenger_once_text_unconfirmed") from err
        # On disk before anything else: a restart must not forget the deletion
        await self._store.async_save(self._data())
        return sent

    @callback
    def is_once_text(self, message: dict[str, Any]) -> bool:
        """Recognize a one-time text, also before its send call returned."""
        if message.get("deleted") or message.get("id") is None:
            return False
        if not self._items and not self._in_flight:
            return False
        module, chat_id = str(message.get("module")), str(message.get("chat_id"))
        mid = deletion_id(module, message["id"])
        if any(
            (i["module"], i["chat_id"], deletion_id(module, i["message_id"]))
            == (module, chat_id, mid)
            for i in self._items
        ):
            return True
        now = time.time()
        self._in_flight = [f for f in self._in_flight if f.until > now]
        if not message.get("out"):
            return False
        key = module, chat_id, _plain(message.get("text"))
        for flight in self._in_flight:
            if flight.key == key:
                self._track(flight, message["id"])
                return True
        return False

    @callback
    def _track(self, flight: _InFlight, message_id: int | str) -> None:
        if flight not in self._in_flight:
            return  # the event was faster than the send call
        self._in_flight.remove(flight)
        module, chat_id, _ = flight.key
        self._items.append({
            "module": module, "chat_id": chat_id, "message_id": str(message_id),
            "due": flight.due, "next": flight.due, "tries": 0,
        })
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
        pending = [i["next"] for i in self._items if not i.get("failed")]
        if not self._running or not pending:
            return
        when = dt_util.utc_from_timestamp(max(min(pending), time.time() + 0.5))
        self._unsub = async_track_point_in_utc_time(self._hass, self._fire, when)

    @callback
    def _fire(self, _now: datetime) -> None:
        self._unsub = None
        self._spawn(self._async_run_due())

    def _spawn(self, coro: Coroutine[Any, Any, None]) -> None:
        task = self._hass.async_create_task(coro, eager_start=True)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _async_run_due(self) -> None:
        async with self._lock:
            now = time.time()
            self._items = [
                i for i in self._items
                if not i.get("failed") or i["due"] > now - KEEP_FAILED
            ]
            for item in list(self._items):
                if not item.get("failed") and item["next"] <= now:
                    await self._async_delete(item)
        self._save()
        self._arm()

    async def _async_delete(self, item: dict[str, Any]) -> None:
        key, chat_id, mid = item["module"], item["chat_id"], item["message_id"]
        if not self._hub.is_deleted(key, chat_id, mid):
            module = self._hub.modules.get(key)
            connected = module is not None and module.status == STATUS_CONNECTED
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

    def _give_up(self, item: dict[str, Any]) -> None:
        item["failed"] = True
        _LOGGER.warning("A one-time text in %s could not be deleted", item["module"])
        # Every signed-in user can read notifications: only name the messenger
        persistent_notification.async_create(
            self._hass,
            home_text(self._hass, "once_text_failed", module=item["module"]),
            title="ChatAssistant",
            notification_id=f"chatassistant_once_text_{item['module']}",
        )
