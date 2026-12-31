"""Regression tests for account changes, delayed replies and entry reloads."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.typing import WebSocketGenerator
from test_live_call_log import _setup
from test_live_media import FakeModule
from test_live_presence import _select_entity
from test_live_quiet import _switch
from test_live_transcripts import Card, _card

from custom_components.chatassistant.models import StationInfo
from custom_components.chatassistant.runtime_data import require_runtime_data
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util


@pytest.mark.parametrize("action", ["list", "delete_own"])
async def test_call_history_after_account_change(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    action: str,
) -> None:
    """A shared browser keeps its station ID when a different user signs in."""
    await _setup(hass)
    log = require_runtime_data(hass).session_manager.call_log
    previous = StationInfo("desk", "Desk", user_id="previous")
    assert log.add_external(
        previous, [{"timestamp": dt_util.utcnow().timestamp() * 1000}], "browser"
    ) == 1
    [record] = log.records(None, "previous", False)
    card = Card(await hass_ws_client(hass, hass_read_only_access_token), "desk")
    result = await card.cmd("chatassistant/register", station_id="desk", name="Desk")
    assert result["success"]
    if action == "list":
        result = await card.cmd("chatassistant/call_log/list", station_id="desk")
        assert result["result"]["records"] == []
    else:
        result = await card.cmd(
            "chatassistant/call_log/delete_own",
            station_id="desk",
            record_id=record["id"],
        )
        assert not result["result"]["removed"]
    assert log.delete_own(record["id"], "previous", "other")


async def test_invite_reply_after_conference_replacement(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """An invitation for a finished meeting cannot admit a guest to the next."""
    await _setup(hass)
    await _card(hass_ws_client, "desk", "Desk")
    manager = require_runtime_data(hass).session_manager
    friend = manager.friends.add("Guest", "https://guest.example", "g" * 43, None)
    assert manager.join_conference("desk")[0]

    async def delayed_reply(*args: object, **kwargs: object) -> dict[str, str]:
        manager.leave_conference("desk")
        assert manager.join_conference("desk")[0]
        return {"status": "ok"}

    with patch.object(manager, "_async_post_remote", side_effect=delayed_reply):
        result = await manager.fconf.async_invite("desk", friend)
    assert not manager.fconf._expiry_unsub
    joined = await manager.fconf.async_handle("conf_join", {"from": "guest"}, friend)
    assert joined == {"status": "expired"}
    assert result == "not_in_conference"


@pytest.mark.parametrize("action", ["update", "send_now"])
async def test_scheduled_message_in_flight(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, action: str
) -> None:
    """An in-flight message cannot accept a change that delivery would discard."""
    await _setup(hass)
    runtime = require_runtime_data(hass)
    module = FakeModule()
    runtime.messenger_hub.modules[module.key] = module
    scheduled = runtime.scheduled
    due = dt_util.utcnow() + timedelta(hours=1)
    item = scheduled.add("fake", "chat", "", "original", due, None)
    card = Card(await hass_ws_client(), "desk")
    started = asyncio.Event()
    release = asyncio.Event()

    async def deliver(chat_id: str, text: str, reply_to: str | None) -> None:
        started.set()
        await release.wait()

    with patch.object(module, "async_send_text", side_effect=deliver) as send:
        task = hass.async_create_task(scheduled.async_send_now(item["id"]))
        try:
            await asyncio.wait_for(started.wait(), 5)
            response = await card.cmd(
                "chatassistant/messenger/schedule_update",
                schedule_id=item["id"],
                action=action,
                text="changed",
            )
        finally:
            release.set()
            sent = await task
    assert not response["success"]
    assert response["error"]["code"] == "not_found"
    assert sent["status"] == "sent" and sent["text"] == "original"
    send.assert_awaited_once_with("chat", "original", None)
    assert scheduled.items() == []


async def test_presence_timeout_after_reload(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    freezer: FrozenDateTimeFactory,
) -> None:
    """DND must release connected stations when the original deadline passes."""
    entry = await _setup(hass)
    await _card(hass_ws_client, "desk", "Desk")
    manager = require_runtime_data(hass).session_manager
    manager.set_hub_presence("dnd", 1)
    freezer.tick(timedelta(seconds=20))
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    entity_id = _select_entity(hass, entry.entry_id)
    assert hass.states.get(entity_id).state == "dnd"
    freezer.tick(timedelta(seconds=42))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "online"
    assert manager.get_station("desk").status == "idle"


async def test_quiet_timeout_after_reload(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A quiet switch must turn off at its original deadline across reloads."""
    entry = await _setup(hass)
    await _card(hass_ws_client, "desk", "Desk")
    manager = require_runtime_data(hass).session_manager
    manager.set_station_quiet("desk", 1)
    freezer.tick(timedelta(seconds=20))
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    entity_id = _switch(hass, "desk")
    assert hass.states.get(entity_id).state == "on"
    freezer.tick(timedelta(seconds=42))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "off"
    assert "desk" not in manager.quiet.quiet
