"""Backup platform for ChatAssistant (flushes stores and checkpoints SQLite WAL)."""
from __future__ import annotations

import logging
from typing import Any
from weakref import WeakKeyDictionary

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from .runtime_data import ChatAssistantRuntimeData, get_runtime_data

_LOGGER = logging.getLogger(__name__)

BACKUP_TIMEOUT_SECONDS = 30 * 60
_BACKUP_TIMERS: WeakKeyDictionary[HomeAssistant, CALLBACK_TYPE] = WeakKeyDictionary()


def _cancel_timer(hass: HomeAssistant) -> None:
    unsub = _BACKUP_TIMERS.pop(hass, None)
    if unsub is not None:
        unsub()


def _delayed_stores(runtime_data: ChatAssistantRuntimeData) -> list[Any]:
    """Collect all Store instances that may hold pending async_delay_save writes."""
    stores: list[Any] = []
    manager = runtime_data.session_manager
    if manager is not None:
        for attr in ("call_log", "friends", "quiet", "presence", "user_mutes", "_transcript_index"):
            obj = getattr(manager, attr, None)
            if obj is not None and getattr(obj, "_store", None) is not None:
                stores.append(obj._store)
    hub = runtime_data.messenger_hub
    if (
        hub is not None
        and getattr(hub, "stats", None) is not None
        and getattr(hub.stats, "_store", None) is not None
    ):
        stores.append(hub.stats._store)
    for owner in (runtime_data.scheduled, runtime_data.transcriber, runtime_data.starred_store):
        if owner is not None and getattr(owner, "_store", None) is not None:
            stores.append(owner._store)
    return stores


async def _flush_delayed_stores(runtime_data: ChatAssistantRuntimeData) -> None:
    """Immediately persist any pending Store.async_delay_save payloads."""
    for store in _delayed_stores(runtime_data):
        data_cb = getattr(store, "_data_to_save", None)
        if callable(data_cb):
            await store.async_save(data_cb())
            continue
        if getattr(store, "_unsub_delay_listener", None) is not None:
            handle_write = getattr(store, "_async_handle_write_data", None)
            if callable(handle_write):
                await handle_write()


async def async_pre_backup(hass: HomeAssistant) -> None:
    """Pause archive writes, checkpoint SQLite WAL, and flush pending stores."""
    runtime_data = get_runtime_data(hass)
    if runtime_data is None:
        return

    await _flush_delayed_stores(runtime_data)
    hub = runtime_data.messenger_hub
    if hub is not None and getattr(hub, "archive", None) is not None:
        await hub.archive.async_begin_backup()

    _cancel_timer(hass)

    @callback
    def _on_timeout(_now: Any) -> None:
        _BACKUP_TIMERS.pop(hass, None)
        _LOGGER.warning(
            "ChatAssistant backup did not finish within %s seconds; releasing archive lock",
            BACKUP_TIMEOUT_SECONDS,
        )
        hass.async_create_task(async_post_backup(hass))

    _BACKUP_TIMERS[hass] = async_call_later(
        hass, BACKUP_TIMEOUT_SECONDS, _on_timeout
    )


async def async_post_backup(hass: HomeAssistant) -> None:
    """Release archive backup lock and flush any buffered messages."""
    _cancel_timer(hass)
    runtime_data = get_runtime_data(hass)
    if runtime_data is None:
        return

    hub = runtime_data.messenger_hub
    if hub is not None and getattr(hub, "archive", None) is not None:
        await hub.archive.async_end_backup()
