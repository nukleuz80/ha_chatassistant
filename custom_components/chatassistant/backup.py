"""Flush stores and pause the SQLite archive during Home Assistant backups."""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from weakref import WeakKeyDictionary

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from .archive import MessageArchive
from .flush_store import async_flush_all
from .privacy import redact_sensitive_text
from .runtime_data import get_runtime_data

_LOGGER = logging.getLogger(__name__)

BACKUP_TIMEOUT_SECONDS = 30 * 60
_ACTIVE_BACKUPS: WeakKeyDictionary[
    HomeAssistant, tuple[MessageArchive, CALLBACK_TYPE]
] = WeakKeyDictionary()


def _log_failure(action: str, err: Exception) -> None:
    """Avoid logging message content or storage paths from exceptions."""
    _LOGGER.warning(
        "Backup could not %s (%s)", action, redact_sensitive_text(type(err).__name__)
    )


async def async_pre_backup(hass: HomeAssistant) -> None:
    """Flush pending JSON stores, pause archive writes, checkpoint the WAL."""
    runtime_data = get_runtime_data(hass)
    if runtime_data is None:
        return

    try:
        await async_flush_all(hass)
    except Exception as err:  # noqa: BLE001 - still checkpoint the archive
        _log_failure("flush pending stores", err)

    archive = getattr(runtime_data.messenger_hub, "archive", None)
    if archive is None or not archive.enabled or hass in _ACTIVE_BACKUPS:
        return

    @callback
    def _on_timeout(_now: Any) -> None:
        _LOGGER.warning(
            "Backup did not finish within %s seconds, releasing archive lock",
            BACKUP_TIMEOUT_SECONDS,
        )
        hass.async_create_task(async_post_backup(hass))

    # Keep the paused instance even if the entry is unloaded during the backup.
    cancel = async_call_later(hass, BACKUP_TIMEOUT_SECONDS, _on_timeout)
    _ACTIVE_BACKUPS[hass] = (archive, cancel)
    try:
        await archive.async_begin_backup()
    except asyncio.CancelledError:
        await async_post_backup(hass)
        raise
    except Exception as err:  # noqa: BLE001 - release even on unexpected errors
        _log_failure("checkpoint archive", err)
        await async_post_backup(hass)


async def async_post_backup(hass: HomeAssistant) -> None:
    """Release the paused archive and flush any buffered messages."""
    active = _ACTIVE_BACKUPS.pop(hass, None)
    if active is None:
        return

    archive, cancel = active
    cancel()
    try:
        await archive.async_end_backup()
    except Exception as err:  # noqa: BLE001 - keep HA backup independent
        _log_failure("flush archive buffer", err)
