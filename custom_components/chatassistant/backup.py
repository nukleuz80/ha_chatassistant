"""Backup platform for ChatAssistant (pauses and checkpoints the SQLite archive)."""
from __future__ import annotations

import logging
from typing import Any
from weakref import WeakKeyDictionary

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from .runtime_data import get_runtime_data

_LOGGER = logging.getLogger(__name__)

BACKUP_TIMEOUT_SECONDS = 30 * 60
_BACKUP_TIMERS: WeakKeyDictionary[HomeAssistant, CALLBACK_TYPE] = WeakKeyDictionary()


def _cancel_timer(hass: HomeAssistant) -> None:
    unsub = _BACKUP_TIMERS.pop(hass, None)
    if unsub is not None:
        unsub()


async def async_pre_backup(hass: HomeAssistant) -> None:
    """Pause archive writes and checkpoint the SQLite WAL.

    JSON stores are not flushed here: their delayed saves run within 1-5 s
    and Home Assistant offers no public API to force them.
    """
    runtime_data = get_runtime_data(hass)
    if runtime_data is None:
        return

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
