"""Tests for ChatAssistant backup platform (backup.py) (#142)."""

from __future__ import annotations

from datetime import timedelta
import logging
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.chatassistant.backup import (
    BACKUP_TIMEOUT_SECONDS,
    async_post_backup,
    async_pre_backup,
)
from custom_components.chatassistant.const import DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util


async def _setup_loaded_entry(hass: HomeAssistant) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    return entry


@pytest.mark.asyncio
async def test_pre_backup_checkpoints_wal_and_flushes_stores(
    hass: HomeAssistant,
) -> None:
    """pre_backup checkpoints SQLite WAL (empty/absent) and flushes delayed stores."""
    entry = await _setup_loaded_entry(hass)
    archive = entry.runtime_data.messenger_hub.archive
    await archive.async_record(
        {
            "module": "whatsapp",
            "chat_id": "1@c.us",
            "id": "m1",
            "text": "Before backup",
            "ts": "2026-12-10T10:00:00+00:00",
            "sender": "Alice",
            "out": False,
        },
        chat_name="Alice",
    )

    stats_store = entry.runtime_data.messenger_hub.stats._store
    stats_store.async_delay_save(
        lambda: {"days": {"2026-12-10": {"in": 7, "out": 0}}}, 60
    )

    await async_pre_backup(hass)
    try:
        wal_path = Path(f"{archive._path}-wal")
        assert not wal_path.exists() or wal_path.stat().st_size == 0
        persisted = await stats_store.async_load()
        assert persisted == {"days": {"2026-12-10": {"in": 7, "out": 0}}}
    finally:
        await async_post_backup(hass)


@pytest.mark.asyncio
async def test_messages_buffered_during_backup_and_written_on_post(
    hass: HomeAssistant,
) -> None:
    """Messages arriving during backup pause are buffered and flushed on post_backup."""
    entry = await _setup_loaded_entry(hass)
    archive = entry.runtime_data.messenger_hub.archive
    await archive.async_record(
        {
            "module": "telegram",
            "chat_id": "10",
            "id": "m_before",
            "text": "Initial",
            "ts": "2026-12-10T09:00:00+00:00",
            "sender": "Bob",
            "out": False,
        },
        chat_name="Bob",
    )

    await async_pre_backup(hass)
    await archive.async_record(
        {
            "module": "telegram",
            "chat_id": "10",
            "id": "m_during",
            "text": "Buffered message",
            "ts": "2026-12-10T10:00:00+00:00",
            "sender": "Bob",
            "out": False,
        },
        chat_name="Bob",
    )
    # Not written to SQLite while backup is active
    during_msgs = await archive.async_get_messages("telegram", "10", limit=10)
    assert [m["id"] for m in during_msgs] == ["m_before"]

    await async_post_backup(hass)
    after_msgs = await archive.async_get_messages("telegram", "10", limit=10)
    assert [m["id"] for m in after_msgs] == ["m_before", "m_during"]


@pytest.mark.asyncio
async def test_post_backup_without_pre_is_safe(hass: HomeAssistant) -> None:
    """Calling async_post_backup without a preceding pre_backup does not fail."""
    await _setup_loaded_entry(hass)
    await async_post_backup(hass)


@pytest.mark.asyncio
async def test_backup_timeout_releases_lock_and_warns(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """A hanging backup automatically releases the archive lock after timeout."""
    entry = await _setup_loaded_entry(hass)
    archive = entry.runtime_data.messenger_hub.archive

    await async_pre_backup(hass)
    await archive.async_record(
        {
            "module": "signal",
            "chat_id": "s1",
            "id": "m_timeout",
            "text": "After timeout",
            "ts": "2026-12-10T11:00:00+00:00",
            "sender": "Cara",
            "out": False,
        },
        chat_name="Cara",
    )
    assert archive._backup_paused is True

    with caplog.at_level(logging.WARNING):
        async_fire_time_changed(
            hass, dt_util.utcnow() + timedelta(seconds=BACKUP_TIMEOUT_SECONDS + 1)
        )
        await hass.async_block_till_done()

    assert archive._backup_paused is False
    assert "releasing archive lock" in caplog.text
    msgs = await archive.async_get_messages("signal", "s1", limit=10)
    assert [m["id"] for m in msgs] == ["m_timeout"]


@pytest.mark.asyncio
async def test_backup_without_loaded_entry_is_noop(hass: HomeAssistant) -> None:
    """pre_backup and post_backup do nothing when no ConfigEntry is loaded."""
    archive_path = Path(hass.config.path(".storage", "chatassistant_archive.sqlite3"))
    archive_path.unlink(missing_ok=True)
    await async_pre_backup(hass)
    await async_post_backup(hass)
    assert not archive_path.exists()
