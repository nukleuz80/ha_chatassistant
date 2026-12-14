"""Scheduled messenger messages (v2.24.0).

A text is written now and sent at a chosen time through the same module and
chat. Pending messages live in .storage/chatassistant.scheduled and survive a
restart. A message that is due while Home Assistant is down is sent after the
start if it is at most MAX_LATE late; otherwise it is marked as missed. When
the module is not connected yet, sending is retried for a while.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
import logging
import time
from typing import TYPE_CHECKING, Any
import uuid

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import SCHEDULED_STORE_KEY
from .flush_store import FlushableStore
from .messenger.base import MessengerError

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
        self._retry: CALLBACK_TYPE | None = None
        self._loaded = False
        self._running = False
        self._sending: set[str] = set()
        self._tasks: set[asyncio.Task[Any]] = set()

    # ---------------------------------------------------------------- setup
    async def async_start(self) -> None:
        """Load the stored messages and arm the timer."""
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
            if item["status"] == "pending" and item["due"] < now - MAX_LATE:
                item["status"] = "failed"
                item["error"] = "missed"
                changed = True
        if changed:
            self._save()
        self._arm()

    @callback
    def async_stop(self) -> None:
        """Stop the timers and cancel running delivery tasks (entry unload)."""
        self._running = False
        for unsub in (self._unsub, self._retry):
            if unsub is not None:
                unsub()
        self._unsub = self._retry = None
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
        item.update(status="pending", tries=0, error=None, finished=None)
        self._save()
        self._arm()
        return dict(item)

    async def async_send_now(self, item_id: str) -> dict[str, Any]:
        """Send a pending or failed message right away."""
        item = self._find(item_id)
        item["status"] = "pending"
        await self._async_send(item, final=True)
        return dict(item)

    def _find(self, item_id: str) -> dict[str, Any]:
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
        pending = [i["due"] for i in self._items if i["status"] == "pending"]
        if not pending:
            return
        when = dt_util.utc_from_timestamp(max(min(pending), time.time() + 0.5))
        self._unsub = async_track_point_in_utc_time(self._hass, self._fire, when)

    @callback
    def _fire(self, _now: datetime) -> None:
        self._unsub = None
        self._spawn(self._async_run_due())

    async def _async_run_due(self) -> None:
        now = time.time()
        due = [i for i in self._items if i["status"] == "pending" and i["due"] <= now + 0.5]
        for item in due:
            await self._async_send(item, final=False)
        self._arm()

    async def _async_send(self, item: dict[str, Any], final: bool) -> None:
        if item["id"] in self._sending:
            return
        self._sending.add(item["id"])
        try:
            module = self._hub.get(item["module"])
            sent = await asyncio.wait_for(
                module.async_send_text(item["chat_id"], item["text"], None), SEND_TIMEOUT
            )
        except (MessengerError, TimeoutError, OSError) as err:
            item["tries"] = int(item.get("tries") or 0) + 1
            item["error"] = str(err) or type(err).__name__
            if final or item["tries"] >= MAX_TRIES:
                self._failed(item)
            else:
                _LOGGER.debug("Scheduled message %s: retry (%s)", item["id"], err)
                self._schedule_retry()
            self._save()
            return
        finally:
            self._sending.discard(item["id"])
        self._items = [i for i in self._items if i["id"] != item["id"]]
        item["status"] = "sent"
        if isinstance(sent, dict) and sent.get("id") is not None:
            self._hub.emit({"type": "sent", "module": item["module"], "message": sent})
        self._save()

    def _schedule_retry(self) -> None:
        if self._retry is not None or not self._running:
            return

        @callback
        def _again(_now: datetime) -> None:
            self._retry = None
            self._spawn(self._async_retry())

        self._retry = async_call_later(self._hass, RETRY_DELAY, _again)

    async def _async_retry(self) -> None:
        for item in [i for i in self._items if i["status"] == "pending" and i.get("tries")]:
            await self._async_send(item, final=False)

    def _failed(self, item: dict[str, Any]) -> None:
        item["status"] = "failed"
        item["finished"] = time.time()
        _LOGGER.warning(
            "Scheduled %s message to %s could not be sent: %s",
            item["module"], item["chat_name"], item["error"],
        )
        persistent_notification.async_create(
            self._hass,
            f"Die geplante Nachricht an **{item['chat_name']}** ({item['module']}) "
            f"konnte nicht gesendet werden: {item['error']}",
            title="ChatAssistant",
            notification_id=f"chatassistant_scheduled_{item['id']}",
        )
