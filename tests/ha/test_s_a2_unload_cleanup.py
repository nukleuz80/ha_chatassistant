"""Tests for S-A2: clean background task and listener teardown on unload/failure."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant import async_setup_entry
from custom_components.chatassistant.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def test_setup_unload_restores_listeners_and_session_continuity(
    hass: HomeAssistant,
) -> None:
    """Unload restores bus listeners and stops background work while SessionManager survives reload."""
    assert await async_setup_component(hass, "http", {})
    await hass.async_block_till_done()

    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)

    # First setup initializes HA dependency components (frontend/lovelace) and Stores on hass.data
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    before_listeners = {
        k: v
        for k, v in hass.bus.async_listeners().items()
        if k != "homeassistant_final_write"
    }

    # Second setup/unload cycle must leave bus listeners identical
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # SessionManager exists and tracks a station across reload
    runtime = entry.runtime_data
    mgr = runtime.session_manager
    mgr.register_station("st_reload", "Wohnzimmer", MagicMock())
    assert mgr._friend_ping_unsub is not None
    assert runtime.transcriber._unsub_messages is not None

    # Schedule a future message and ensure scheduled timer is armed and stopped cleanly
    sched = runtime.scheduled
    sched.add(
        "whatsapp",
        "49170@c.us",
        "Alice",
        "Erinnerung",
        datetime.now(UTC) + timedelta(hours=1),
        None,
    )
    assert sched._unsub is not None
    cancel_timer = sched._unsub = MagicMock(wraps=sched._unsub)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert mgr._friend_ping_unsub is None
    assert runtime.transcriber._unsub_messages is None
    assert runtime.transcriber._tasks == set()
    assert sched._unsub is None
    cancel_timer.assert_called_once_with()
    assert sched._tasks == set()
    assert runtime.weekly_review is None

    # SessionManager intentionally survives reload with registered stations
    assert "st_reload" in mgr._stations
    # Exclude HA Core Store's delayed-save shutdown hook (homeassistant_final_write)
    after_listeners = {
        k: v
        for k, v in hass.bus.async_listeners().items()
        if k != "homeassistant_final_write"
    }
    assert after_listeners == before_listeners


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


async def test_storage_failure_removes_listeners_before_retry(
    hass: HomeAssistant,
) -> None:
    """A failed load after manager setup must release listeners before retry."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN, data={}, options={"push_targets": ["mobile_app_test"]}
    )
    entry.add_to_hass(hass)
    action = "mobile_app_notification_action"
    before = hass.bus.async_listeners().get(action, 0)
    with patch(
        "custom_components.chatassistant.SessionManager.async_setup_quiet",
        side_effect=OSError("storage unavailable"),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    manager = hass.data[DOMAIN]["session_manager"]
    after_failure = hass.bus.async_listeners().get(action, 0)
    ping_stopped = manager._friend_ping_unsub is None
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass.bus.async_listeners().get(action, 0) == before
    assert after_failure == before
    assert ping_stopped
