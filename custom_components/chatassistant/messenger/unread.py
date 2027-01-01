from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
from time import monotonic
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from ..const import SIGNAL_ARCHIVED_CHATS, SIGNAL_MESSENGER_EVENT
from ..mute_store import MUTE_KIND_CHATS
from ..runtime_data import get_runtime_data, require_runtime_data
from .base import STATUS_CONNECTED, MessengerModule

if TYPE_CHECKING:
    from . import MessengerHub
    from .read_markers import ReadMarkers

_LOGGER = logging.getLogger(__name__)
BATCH_SECONDS = 1.0
MAX_AGE = 600


class UnreadCounter:
    """Share provider counts across tabs, without each user's muted and archived chats."""

    def __init__(self, hub: MessengerHub) -> None:
        self._hub = hub
        self._subscribers: dict[Callable[[int], None], str] = {}
        # None denotes a provider mute, distinct from an unknown chat.
        self._counts: dict[str, dict[str, int | None]] = {}
        self._listeners: list[Callable[[], None]] = []
        self._timer: asyncio.TimerHandle | None = None
        self._task: asyncio.Task[None] | None = None
        self._loaded_at: float | None = None
        self._refresh = False
        # Only routing and message IDs, never message bodies. None means read.
        self._pending: dict[tuple[str, str], list[str | None]] = {}

    def subscribe(self, uid: str, send: Callable[[int], None]) -> Callable[[], None]:
        """Send an initial total and return the WebSocket unsubscribe callback."""
        self._subscribers[send] = uid
        if not self._listeners:
            self.start()
        elif not self._task:
            if self._loaded_at is None or monotonic() - self._loaded_at > MAX_AGE:
                self._load()
            else:
                send(self._total(uid))

        @callback
        def unsubscribe() -> None:
            self._subscribers.pop(send, None)
            if not self._subscribers:
                self.stop()

        return unsubscribe

    def start(self) -> None:
        """Attach on first use or resume existing subscriptions after reload."""
        if not self._subscribers or self._listeners:
            return
        hass = self._hub.hass
        mutes = require_runtime_data(hass).session_manager.user_mutes
        self._listeners = [
            mutes.async_listen(self._schedule),
            async_dispatcher_connect(hass, SIGNAL_MESSENGER_EVENT, self._event),
            async_dispatcher_connect(hass, SIGNAL_ARCHIVED_CHATS, self._archived),
        ]
        self._load()

    def stop(self) -> asyncio.Task[None] | None:
        """Release all resources except the WebSocket callbacks across reloads."""
        for remove in self._listeners:
            remove()
        self._listeners.clear()
        if self._timer:
            self._timer.cancel()
            self._timer = None
        task, self._task = self._task, None
        if task:
            task.cancel()
        self._pending.clear()
        self._counts.clear()
        self._loaded_at = None
        self._refresh = False
        return task

    def _total(self, uid: str) -> int:
        data = require_runtime_data(self._hub.hass)
        mutes = data.session_manager.user_mutes
        archived = data.archived_chats
        return sum(
            count
            for key, chats in self._counts.items()
            for cid, count in chats.items()
            if count
            and not mutes.is_muted(uid, MUTE_KIND_CHATS, f"{key}:{cid}")
            and not (archived and archived.is_archived(uid, key, cid))
        )

    @callback
    def _archived(self, _uid: str, _event: dict[str, Any]) -> None:
        self._schedule()

    def _schedule(self) -> None:
        if not self._timer:
            self._timer = self._hub.hass.loop.call_later(BATCH_SECONDS, self._flush)

    def _flush(self) -> None:
        self._timer = None
        if self._task or get_runtime_data(self._hub.hass) is None:
            return
        for send, uid in self._subscribers.items():
            send(self._total(uid))
        if self._refresh:
            self._load()

    def _load(self) -> None:
        self._refresh = False
        manager = require_runtime_data(self._hub.hass).session_manager
        markers = (
            None if manager.messenger_send_read_receipts else self._hub.read_markers
        )
        self._task = self._hub.hass.async_create_task(
            self._async_load(markers), "chatassistant_unread", eager_start=False
        )

    async def _async_load(self, markers: ReadMarkers | None) -> None:
        modules = list(self._hub.modules.values())
        try:
            if markers:
                await markers.async_load()
            await asyncio.gather(*(self._load_module(mod, markers) for mod in modules))
        except Exception as err:  # noqa: BLE001 - keep counts on storage failure
            _LOGGER.debug("Unread markers unavailable (%s)", type(err).__name__)
        self._task = None
        self._loaded_at = monotonic()
        for (key, cid), events in self._pending.items():
            for mid in events:
                self._apply(key, cid, mid)
        self._pending.clear()
        if not self._timer:
            self._flush()

    async def _load_module(
        self, module: MessengerModule, markers: ReadMarkers | None
    ) -> None:
        key = module.key
        try:
            rows = await asyncio.wait_for(module.async_list_chats(80), 30)
            chats = [dict(row) for row in rows]
            if markers:
                markers.apply(chats)
            counts: dict[str, int | None] = {}
            for row in chats:
                cid = str(row["id"])
                if cid.startswith("import_"):
                    continue
                counts[cid] = None if row.get("muted") else int(row.get("unread") or 0)
        except Exception as err:  # noqa: BLE001 - retain this module's last snapshot
            _LOGGER.debug("Unread list of %s failed (%s)", key, type(err).__name__)
            return
        self._counts[key] = counts
        # Skip messages already included in this snapshot. A local read and
        # everything after it take precedence over the provider's count.
        for row in chats:
            events = self._pending.get((key, str(row["id"])))
            if (
                events
                and events[0] is not None
                and row.get("last_message_id") is not None
            ):
                last = str(row["last_message_id"])
                if last in events:
                    del events[: events.index(last) + 1]

    @callback
    def _event(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        mid: str | None
        if kind == "status" and event.get("status") == STATUS_CONNECTED:
            self._refresh = True
            self._schedule()
            return
        if kind == "message":
            msg = event.get("message")
            if (
                not msg
                or msg.get("out")
                or msg.get("deleted")
                or (msg.get("group_event") or {}).get("type") == "member_tag_changed"
            ):
                return
            mid = str(msg.get("id", ""))
        elif kind == "read" and not event.get("outbox"):
            msg = event
            mid = None
        else:
            return
        key = msg.get("module") or event.get("module")
        cid = str(msg.get("chat_id") or "")
        if not key or not cid or cid.startswith("import_"):
            return
        if self._task:
            events = self._pending.setdefault((key, cid), [])
            if mid is None:
                events.clear()
            events.append(mid)
        else:
            self._apply(key, cid, mid)
        self._schedule()

    def _apply(self, key: str, cid: str, mid: str | None) -> None:
        chats = self._counts.get(key, {})
        if cid not in chats:
            self._refresh = True
        elif (count := chats[cid]) is not None:
            chats[cid] = 0 if mid is None else count + 1
