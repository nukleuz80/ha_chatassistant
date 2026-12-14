"""Tests for S-A2: clean background task and listener teardown on unload/failure."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import async_setup_entry, async_unload_entry
from custom_components.chatassistant.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def test_setup_unload_restores_listeners_and_session_continuity(
    hass: HomeAssistant,
) -> None:
    """Unload restores bus listeners and stops background work while SessionManager survives reload."""
    assert await async_setup_component(hass, "http", {})
    await hass.async_block_till_done()
    before_listeners = dict(hass.bus.async_listeners())

    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # SessionManager exists and tracks a station across reload
    mgr = entry.runtime_data.session_manager
    mgr.register_station("st_reload", "Wohnzimmer", MagicMock())
    assert mgr._friend_ping_unsub is not None
    assert entry.runtime_data.transcriber._unsub_messages is not None

    # Schedule a future message and ensure scheduled timer is armed and stopped cleanly
    sched = entry.runtime_data.scheduled
    sched.add(
        "whatsapp",
        "49170@c.us",
        "Alice",
        "Erinnerung",
        datetime.now(UTC) + timedelta(hours=1),
        None,
    )
    assert sched._unsub is not None

    assert await async_unload_entry(hass, entry)
    await hass.async_block_till_done()

    assert mgr._friend_ping_unsub is None
    assert entry.runtime_data.transcriber._unsub_messages is None
    assert entry.runtime_data.transcriber._tasks == set()
    assert sched._unsub is None
    assert sched._retry is None
    assert sched._tasks == set()
    assert entry.runtime_data.weekly_review is None

    # SessionManager intentionally survives reload with registered stations
    assert "st_reload" in mgr.stations
    assert hass.bus.async_listeners() == before_listeners


async def test_mid_setup_failure_cleans_up_background_work(
    hass: HomeAssistant,
) -> None:
    """If setup fails after starting background helpers, cleanup stops them all."""
    assert await async_setup_component(hass, "http", {})
    await hass.async_block_till_done()

    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)

    with (
        patch.object(
            hass.config_entries,
            "async_forward_entry_setups",
            new=AsyncMock(side_effect=RuntimeError("boom")),
        ),
        pytest.raises(RuntimeError, match="boom"),
    ):
        await async_setup_entry(hass, entry)

    await asyncio.sleep(0)
    assert entry.runtime_data.transcriber._unsub_messages is None
    assert entry.runtime_data.transcriber._tasks == set()
    assert entry.runtime_data.scheduled._running is False
    assert entry.runtime_data.session_manager._friend_ping_unsub is None
