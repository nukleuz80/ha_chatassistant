from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_live_privacy_v3 import _setup
from test_live_transcripts import DOMAIN, Card

from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.read_aloud import async_mark_read
from homeassistant.auth.const import GROUP_ID_ADMIN
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

SUBSCRIBE = "chatassistant/messenger/subscribe_unread"


def _module(hub: MessengerHub, key: str, count: int) -> AsyncMock:
    module = AsyncMock(key=key, enabled=True, connected=True)
    module.async_list_chats.return_value = [{"module": key, "id": "a", "unread": count}]
    hub.modules[key] = module
    return module


async def _flush(hass: HomeAssistant, *cards: Card) -> None:
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    await hass.async_block_till_done()
    for card in cards:
        await card.drain()


async def _subscribe(card: Card, total: int) -> int:
    result = await card.cmd(SUBSCRIBE)
    assert result["success"] and not card.events
    event = await asyncio.wait_for(card.ws.receive_json(), 3)
    assert event == {"id": result["id"], "type": "event", "event": {"total": total}}
    return result["id"]


async def test_personal_mutes_and_lifetime(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    freezer: Any,
) -> None:
    """Only admins receive totals, sharing one list but with personal mutes."""
    await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    mutes = hass.data[DOMAIN]["session_manager"].user_mutes
    previous = mutes.on_change = Mock(wraps=mutes.on_change)
    module = _module(hub, "fake", 3)
    module.async_list_chats.return_value.extend(
        [{"id": "b", "unread": 4, "muted": True}, {"id": "import_c", "unread": 5}]
    )
    reader = Card(await hass_ws_client(access_token=hass_read_only_access_token), "r")
    # Without shared contacts the subscription is accepted but stays silent.
    assert (await reader.cmd(SUBSCRIBE))["success"]
    hub.emit({"type": "status", "key": "fake", "status": "connected"})
    await _flush(hass, reader)
    assert not reader.events
    module.async_list_chats.assert_not_awaited()

    user = await hass.auth.async_create_user("Test", group_ids=[GROUP_ID_ADMIN])
    refresh = await hass.auth.async_create_refresh_token(user, "https://example.test/")
    token = hass.auth.async_create_access_token(refresh)
    first = Card(await hass_ws_client(), "first")
    second = Card(await hass_ws_client(access_token=token), "second")
    third = Card(await hass_ws_client(), "third")
    first_id = await _subscribe(first, 3)
    second_id = await _subscribe(second, 3)
    module.async_list_chats.assert_awaited_once_with(80)

    mutes.set_mute(user.id, "chats", "fake:a", "8h")
    await _flush(hass, first, second)
    assert not first.events and second.events == [{"total": 0}]
    previous.assert_called_once_with(user.id)
    freezer.tick(timedelta(hours=8, seconds=1))
    async_fire_time_changed(hass)
    await _flush(hass, first, second)
    assert not first.events and second.events == [{"total": 0}, {"total": 3}]
    module.async_list_chats.assert_awaited_once()

    third_id = await _subscribe(third, 3)
    assert module.async_list_chats.await_count == 2
    for card, sid in ((first, first_id), (second, second_id), (third, third_id)):
        assert (await card.cmd("unsubscribe_events", subscription=sid))["success"]
        assert mutes.on_change is previous
        assert len(mutes._listeners) == (0 if card is third else 1)
    hub.emit({"type": "status", "key": "other", "status": "connected"})
    await _flush(hass)
    assert module.async_list_chats.await_count == 2
    await _subscribe(first, 3)
    assert module.async_list_chats.await_count == 3


@pytest.mark.parametrize("receipts", [True, False])
async def test_messages_and_read(
    hass: HomeAssistant, hass_ws_client: Any, receipts: bool
) -> None:
    """Count only incoming messages, apply local markers and suppress brief changes."""
    await _setup(hass, messenger_send_read_receipts=receipts)
    hub = hass.data[DOMAIN]["messenger_hub"]
    module = _module(hub, "fake", 5)
    module.async_unread_count.return_value = 5
    await hub.read_markers.async_load()
    hub.read_markers.mark("fake", "a", 3)
    card = Card(await hass_ws_client(), "reader")
    initial = 5 if receipts else 2
    await _subscribe(card, initial)
    for mid, extra in enumerate(
        (
            {},
            {"out": True},
            {"deleted": True},
            {"group_event": {"type": "member_tag_changed"}},
        )
    ):
        hub.emit(
            {
                "type": "message",
                "module": "fake",
                "message": {"chat_id": "a", "id": mid, **extra},
            }
        )
    hub.emit({"type": "read", "module": "fake", "chat_id": "a", "outbox": True})
    await _flush(hass, card)
    assert card.events == [{"total": initial + 1}]
    await async_mark_read(hass, module, "a")
    await _flush(hass, card)
    assert card.events[-1] == {"total": 0}
    assert module.async_mark_read.await_count == int(receipts)
    hub.emit({"type": "message", "module": "fake", "message": {"chat_id": "a"}})
    await async_mark_read(hass, module, "a")
    await _flush(hass, card)
    assert len(card.events) == 2


async def test_loading_and_refresh(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Replay concurrent messages once and keep failed modules on a batched refresh."""
    await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    slow = _module(hub, "slow", 1)
    other = _module(hub, "other", 4)

    async def during_load(limit: int) -> list[dict[str, Any]]:
        hub.emit({"type": "read", "module": "other", "chat_id": "a"})
        for mid in (1, 2):
            hub.emit(
                {
                    "type": "message",
                    "module": "slow",
                    "message": {"chat_id": "a", "id": mid},
                }
            )
        return [{"module": "slow", "id": "a", "unread": 1, "last_message_id": 1}]

    slow.async_list_chats.side_effect = during_load
    card = Card(await hass_ws_client(), "subscriber")
    assert (await card.cmd(SUBSCRIBE))["success"]
    await _flush(hass, card)
    assert card.events == [{"total": 2}]
    slow.async_list_chats.side_effect = TimeoutError
    other.async_list_chats.return_value.append(
        {"module": "other", "id": "b", "unread": 2}
    )
    hub.emit({"type": "message", "module": "other", "message": {"chat_id": "b"}})
    hub.emit({"type": "status", "key": "other", "status": "connected"})
    await _flush(hass, card)
    assert card.events == [{"total": 2}, {"total": 8}]
    assert slow.async_list_chats.await_count == other.async_list_chats.await_count == 2


async def test_entry_reload(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any, freezer: Any
) -> None:
    """Keep the live WebSocket across reload, with exactly one listener."""
    entry = await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    _module(hub, "fake", 2)
    card = Card(await hass_ws_client(), "subscriber")
    await _subscribe(card, 2)
    mutes = hass.data[DOMAIN]["session_manager"].user_mutes
    mutes.set_mute(hass_admin_user.id, "chats", "fake:a", "8h")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await _flush(hass, card)
    assert card.events == [{"total": 0}]
    _module(hub, "fake", 1)
    hub.emit({"type": "status", "key": "fake", "status": "connected"})
    await _flush(hass, card)
    assert card.events == [{"total": 0}]
    freezer.tick(timedelta(hours=8, seconds=1))
    async_fire_time_changed(hass)
    await _flush(hass, card)
    hub.emit({"type": "message", "module": "fake", "message": {"chat_id": "a"}})
    await _flush(hass, card)
    assert card.events == [{"total": 0}, {"total": 1}, {"total": 2}]


async def test_cancel_pending_load(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """The last unsubscribe cancels an outstanding request and any pending send."""
    await _setup(hass)
    hub = hass.data[DOMAIN]["messenger_hub"]
    module = _module(hub, "fake", 3)
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def blocked(limit: int) -> list[dict[str, Any]]:
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()
        return []

    module.async_list_chats.side_effect = blocked
    card = Card(await hass_ws_client(), "subscriber")
    result = await card.cmd(SUBSCRIBE)
    await asyncio.wait_for(started.wait(), 3)
    hub.emit({"type": "read", "module": "fake", "chat_id": "a"})
    assert (await card.cmd("unsubscribe_events", subscription=result["id"]))["success"]
    await _flush(hass, card)
    assert cancelled.is_set() and not card.events
    module.async_list_chats.side_effect = None
    await _subscribe(card, 3)
