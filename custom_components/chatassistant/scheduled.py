"""Scheduled messenger messages (v2.24.0).

A text is written now and sent at a chosen time through the same module and
chat. Pending messages live in .storage/chatassistant.scheduled and survive a
restart. A message that is due while Home Assistant is down is sent after the
start if it is at most MAX_LATE late; otherwise it is marked as missed. When
the module is not connected yet, sending is retried for a while. When the
result of a send is unknown (time-out, connection lost after the request,
gateway answer without proof, unload during the send), the message is not
sent again by itself but marked as unclear, because it may have arrived.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
import logging
import time
from typing import TYPE_CHECKING, Any
import uuid

import aiohttp

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SCHEDULED_STORE_KEY
from .flush_store import FlushableStore
from .messenger.base import MessengerError, MessengerSendUnconfirmedError
from .privacy import redact_sensitive_text

if TYPE_CHECKING:
    from .messenger import MessengerHub

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1
MAX_LATE = 12 * 3600  # seconds a message may be late after a restart
RETRY_DELAY = 60
MAX_TRIES = 10
KEEP_DONE = 7 * 86400  # failed messages stay visible this long
MAX_PENDING = 500
SEND_TIMEOUT = 30
# Error code of a message that may or may not have arrived
UNCLEAR = "unclear"
_TEXT = f"component.{DOMAIN}.common.scheduled_"
_FALLBACK = {
    "unclear": "It is unclear whether a scheduled {module} message arrived. "
    "Please check the chat before sending it again from the scheduled messages.",
    "failed": "A scheduled {module} message could not be sent. "
    "The scheduled messages in the chat show why.",
}


def _unclear(err: BaseException) -> bool:
    """Whether a send error leaves open if the message arrived."""
    if isinstance(
        err,
        aiohttp.ClientConnectorError
        | aiohttp.ConnectionTimeoutError
        | ConnectionRefusedError,
    ):
        # No connection was made, so nothing was sent
        return False
    if isinstance(err, MessengerSendUnconfirmedError | TimeoutError | ValueError):
        # ValueError: the answer could not be read
        return True
    # A connection that broke after the request went out
    return isinstance(err, aiohttp.ClientError | OSError)


class ScheduledMessages:
    """Pending and failed scheduled messages of all modules."""

    def __init__(self, hass: HomeAssistant, hub: MessengerHub) -> None:
        """Prepare the store; async_start() loads it and arms the timer."""
        self._hass = hass
        self._hub = hub
        self._store: Store[dict[str, Any]] = FlushableStore(
            hass, STORE_VERSION, SCHEDULED_STORE_KEY, private=True
        )
        self._items: list[dict[str, Any]] = []
        self._unsub: CALLBACK_TYPE | None = None
        self._loaded = False
        self._running = False
        self._sending: set[str] = set()
        self._tasks: set[asyncio.Task[Any]] = set()
        self._texts: dict[str, str] = {}

    # ---------------------------------------------------------------- setup
    async def async_start(self) -> None:
        """Load the stored messages and arm the timer."""
        self._texts = await async_get_translations(
            self._hass, self._hass.config.language, "common", [DOMAIN]
        )
        if not self._loaded:
            data = await self._store.async_load() or {}
            raw_items = data.get("items") if isinstance(data, dict) else None
            self._items = (
                [item for item in raw_items if isinstance(item, dict)]
                if isinstance(raw_items, list)
                else []
            )
            self._loaded = True
        self._running = True
        now = time.time()
        changed = False
        for item in self._items:
            if item["status"] != "pending" or item["id"] in self._sending:
                continue
            if item.get("attempt") is not None:
                # Home Assistant stopped during this send
                self._mark_unclear(item)
                changed = True
            elif item["due"] < now - MAX_LATE:
                item["status"] = "failed"
                item["error"] = "missed"
                changed = True
        if changed:
            self._save()
        self._arm()

    @callback
    def async_stop(self) -> None:
        """Stop the timer and cancel running delivery tasks (entry unload)."""
        self._running = False
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        for task in list(self._tasks):
            if not task.done():
                task.cancel()
        self._tasks.clear()

    def _spawn(self, coro: Any) -> None:
        task = self._hass.async_create_task(coro, eager_start=True)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _save(self) -> None:
        now = time.time()
        self._items = [
            i for i in self._items
            if i["status"] == "pending" or now - (i.get("finished") or now) < KEEP_DONE
        ]
        self._store.async_delay_save(lambda: {"items": self._items}, 1)
        self._hub.emit({"type": "scheduled", "items": self.items()})

    async def _async_save_now(self) -> None:
        """Write at once: the attempt marker must be on disk before a send."""
        self._save()
        await self._store.async_save({"items": self._items})

    # --------------------------------------------------------------- public
    def items(self, module: str | None = None, chat_id: str | None = None) -> list[dict[str, Any]]:
        """Pending and failed messages, soonest first."""
        out = [
            dict(i) for i in self._items
            if (module is None or i["module"] == module)
            and (chat_id is None or i["chat_id"] == chat_id)
        ]
        return sorted(out, key=lambda i: i["due"])

    def add(
        self,
        module: str,
        chat_id: str,
        chat_name: str,
        text: str,
        due: datetime,
        user_id: str | None,
    ) -> dict[str, Any]:
        """Plan a message; raises ValueError for a time in the past."""
        due_ts = dt_util.as_utc(due).timestamp()
        if due_ts < time.time() - 60:
            raise ValueError("past")
        if sum(1 for i in self._items if i["status"] == "pending") >= MAX_PENDING:
            raise ValueError("too_many")
        item = {
            "id": uuid.uuid4().hex[:12],
            "module": module,
            "chat_id": chat_id,
            "chat_name": chat_name or chat_id,
            "text": text,
            "due": due_ts,
            "created": time.time(),
            "user_id": user_id,
            "status": "pending",
            "tries": 0,
            "error": None,
            "finished": None,
        }
        self._items.append(item)
        self._save()
        self._arm()
        return dict(item)

    def cancel(self, item_id: str) -> bool:
        """Remove a pending or failed message."""
        before = len(self._items)
        self._items = [i for i in self._items if i["id"] != item_id or i["id"] in self._sending]
        if len(self._items) == before:
            return False
        self._save()
        self._arm()
        return True

    def update(self, item_id: str, text: str | None, due: datetime | None) -> dict[str, Any]:
        """Change text or time of a pending message (a failed one is planned again)."""
        item = self._find(item_id)
        if due is not None:
            due_ts = dt_util.as_utc(due).timestamp()
            if due_ts < time.time() - 60:
                raise ValueError("past")
            item["due"] = due_ts
        if text is not None:
            item["text"] = text
        item.pop("retry_at", None)
        item.pop("attempt", None)
        item.update(status="pending", tries=0, error=None, finished=None)
        self._save()
        self._arm()
        return dict(item)

    async def async_send_now(self, item_id: str) -> dict[str, Any]:
        """Send a pending or failed message right away."""
        item = self._find(item_id)
        item["status"] = "pending"
        await self._async_send(item, final=True)
        self._arm()
        return dict(item)

    def _find(self, item_id: str) -> dict[str, Any]:
        # Match cancel(): a message already being sent is no longer editable.
        if item_id in self._sending:
            raise KeyError(item_id)
        for item in self._items:
            if item["id"] == item_id:
                return item
        raise KeyError(item_id)

    # --------------------------------------------------------------- timing
    def _arm(self) -> None:
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        if not self._running:
            return
        pending = [
            item.get("retry_at", item["due"])
            for item in self._items
            if item["status"] == "pending" and item["id"] not in self._sending
        ]
        if not pending:
            return
        when = dt_util.utc_from_timestamp(max(min(pending), time.time() + 0.5))
        self._unsub = async_track_point_in_utc_time(self._hass, self._fire, when)

    @callback
    def _fire(self, _now: datetime) -> None:
        self._unsub = None
        self._spawn(self._async_run_due())

    async def _async_run_due(self) -> None:
        for item in list(self._items):
            # A previous delivery may have yielded to cancel, update or send_now.
            if (
                item["status"] == "pending"
                and item.get("retry_at", item["due"]) <= time.time()
                and item in self._items
            ):
                await self._async_send(item, final=False)
        self._arm()

    async def _async_send(self, item: dict[str, Any], final: bool) -> None:
        if item["id"] in self._sending:
            return
        self._sending.add(item["id"])
        # Stored before the send: after a crash it is unknown whether it arrived
        item["attempt"] = time.time()
        try:
            await self._async_save_now()
            module = self._hub.get(item["module"])
            sent = await asyncio.wait_for(
                module.async_send_text(item["chat_id"], item["text"], None), SEND_TIMEOUT
            )
        except asyncio.CancelledError:
            # Unloaded during the send; a reload must not send it again
            self._mark_unclear(item)
            self._save()
            raise
        except (
            MessengerError, TimeoutError, OSError, ValueError, aiohttp.ClientError
        ) as err:
            item.pop("attempt", None)
            item["tries"] = int(item.get("tries") or 0) + 1
            if _unclear(err):
                _LOGGER.debug("Scheduled message unclear (%s)", type(err).__name__)
                self._mark_unclear(item)
                self._save()
                return
            item["error"] = redact_sensitive_text(err) or type(err).__name__
            if final or item["tries"] >= MAX_TRIES:
                item.pop("retry_at", None)
                self._failed(item)
            else:
                _LOGGER.debug("Scheduled message retry (%s)", type(err).__name__)
                item["retry_at"] = time.time() + RETRY_DELAY
            self._save()
            return
        finally:
            self._sending.discard(item["id"])
        item.pop("attempt", None)
        self._items = [i for i in self._items if i["id"] != item["id"]]
        item["status"] = "sent"
        if isinstance(sent, dict) and sent.get("id") is not None:
            self._hub.emit({"type": "sent", "module": item["module"], "message": sent})
        self._save()

    def _mark_unclear(self, item: dict[str, Any]) -> None:
        item.pop("attempt", None)
        item.pop("retry_at", None)
        item["error"] = UNCLEAR
        self._failed(item)

    def _failed(self, item: dict[str, Any]) -> None:
        item["status"] = "failed"
        item["finished"] = time.time()
        # Every signed-in user can read notifications: no chat name, chat ID
        # or gateway text, only the module; the card shows the details.
        if item["error"] == UNCLEAR:
            _LOGGER.warning(
                "Scheduled %s message may not have been sent", item["module"]
            )
            kind = "unclear"
        else:
            _LOGGER.warning("Scheduled %s message could not be sent", item["module"])
            kind = "failed"
        message = self._texts.get(_TEXT + kind, _FALLBACK[kind]).format(
            module=item["module"]
        )
        persistent_notification.async_create(
            self._hass,
            message,
            title="ChatAssistant",
            notification_id=f"chatassistant_scheduled_{item['id']}",
        )
