"""Archived messenger chats: per user, kept over restarts, only in ChatAssistant."""
from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockUser
from test_live_privacy_v3 import _setup
from test_live_transcripts import DOMAIN, Card
from test_messenger_unread import _flush, _subscribe

from custom_components.chatassistant.archived_chats import (
    ARCHIVED_CHATS_STORE_KEY,
    MAX_ARCHIVED_PER_USER,
    ArchivedChats,
)
from custom_components.chatassistant.call_log import CallLog
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.runtime_data import require_runtime_data
from custom_components.chatassistant.websocket_messenger import ws_archived_chats_set
from homeassistant.auth.const import GROUP_ID_ADMIN, GROUP_ID_READ_ONLY
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

SET = "chatassistant/messenger/archived_chats/set"
CHATS = "chatassistant/messenger/chats"


def _module(hub: MessengerHub) -> AsyncMock:
    module = AsyncMock(key="fake", capabilities=frozenset())
    module.async_list_chats.return_value = [
        {"module": "fake", "id": "a", "name": "Alex", "unread": 2},
        {"module": "fake", "id": 7, "name": "Bo", "unread": 3},
    ]
    hub.modules["fake"] = module
    return module


def _store(hass: HomeAssistant) -> ArchivedChats:
    store = require_runtime_data(hass).archived_chats
    assert store is not None
    return store


async def _archived(card: Card) -> list[tuple[str, str]]:
    result = (await card.cmd(CHATS))["result"]
    return [(chat["module"], chat["id"]) for chat in result["archived"]]


async def test_archive_is_personal_and_live(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """All cards of the same user follow; other users and services do not notice."""
    await _setup(hass)
    module = _module(hass.data[DOMAIN]["messenger_hub"])
    user = await hass.auth.async_create_user("Test", group_ids=[GROUP_ID_ADMIN])
    refresh = await hass.auth.async_create_refresh_token(user, "https://example.test/")
    token = hass.auth.async_create_access_token(refresh)
    phone = Card(await hass_ws_client(), "phone")
    tablet = Card(await hass_ws_client(), "tablet")
    other = Card(await hass_ws_client(access_token=token), "other")
    for card in (tablet, other):
        assert (await card.cmd("chatassistant/messenger/subscribe"))["success"]

    answer = await phone.cmd(SET, module="fake", chat_id=7, archived=True, name="Bo")
    assert answer["result"] == {"archived": True}
    await tablet.drain()
    await other.drain()
    assert tablet.events == [
        {"type": "chat_archived", "module": "fake", "chat_id": "7", "archived": True}
    ]
    assert not other.events
    assert await _archived(phone) == [("fake", "7")]
    assert await _archived(other) == []
    assert not module.async_send_text.called

    await phone.cmd(SET, module="fake", chat_id="7", archived=False)
    await phone.cmd(SET, module="fake", chat_id="7", archived=False)
    await tablet.drain()
    assert [event["archived"] for event in tablet.events] == [True, False]
    assert await _archived(phone) == []


async def test_unread_total_leaves_out_archived_chats(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """The sidebar number changes without asking the messenger again."""
    await _setup(hass)
    module = _module(hass.data[DOMAIN]["messenger_hub"])
    card = Card(await hass_ws_client(), "card")
    await _subscribe(card, 5)
    await card.cmd(SET, module="fake", chat_id="7", archived=True)
    await _flush(hass, card)
    assert card.events[-1] == {"total": 2}
    await card.cmd(SET, module="fake", chat_id="7", archived=False)
    await _flush(hass, card)
    assert card.events[-1] == {"total": 5}
    module.async_list_chats.assert_awaited_once()


async def test_old_chat_stays_in_the_archive(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A chat that is too old for the list is still shown, unless its service fails."""
    await _setup(hass)
    module = _module(hass.data[DOMAIN]["messenger_hub"])
    card = Card(await hass_ws_client(), "card")
    await card.cmd(SET, module="fake", chat_id="old", archived=True, name="Choir", kind="group")
    await card.cmd(SET, module="gone", chat_id="x", archived=True)
    chats = (await card.cmd(CHATS))["result"]["chats"]
    assert [chat["id"] for chat in chats] == ["a", 7, "old"]
    assert chats[-1]["name"] == "Choir" and chats[-1]["kind"] == "group"
    assert chats[-1]["unread"] == 0
    module.async_list_chats.side_effect = MessengerError("offline")
    assert (await card.cmd(CHATS))["result"]["chats"] == []
    # The card still knows them when a new message arrives before the list is back
    assert await _archived(card) == [("fake", "old"), ("gone", "x")]


async def test_kept_over_reload_and_removed_with_the_user(
    hass: HomeAssistant, hass_storage: dict[str, Any], hass_admin_user: MockUser
) -> None:
    """A change right before a reload is saved; a deleted user leaves nothing."""
    entry = await _setup(hass)
    first = _store(hass)
    user_1, user_2, user_3 = [
        (await hass.auth.async_create_user(f"Test {number}")).id for number in range(3)
    ]
    first.archive(user_1, "signal", "u:1", "Alex")
    first.archive(user_2, "signal", "u:2")
    first.archive(user_3, "signal", "u:3")
    assert await hass.config_entries.async_unload(entry.entry_id)
    # Deleted while nobody listens
    third = await hass.auth.async_get_user(user_3)
    assert third is not None
    await hass.auth.async_remove_user(third)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    store = _store(hass)
    assert store is not first
    assert store.is_archived(user_1, "signal", "u:1")
    assert not store.is_archived(user_3, "signal", "u:3")
    hass.bus.async_fire("user_removed", {"user_id": user_1})
    hass.bus.async_fire("user_removed", {"user_id": "unknown"})
    await hass.async_block_till_done()
    await store.async_flush()
    assert list(hass_storage[ARCHIVED_CHATS_STORE_KEY]["data"]["users"]) == [user_2]


async def test_change_while_loading_keeps_the_saved_chats(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: MockUser
) -> None:
    """Until the saved chats are there, a change is refused instead of replacing them."""
    entry = await _setup(hass)
    _store(hass).archive(hass_admin_user.id, "signal", "u:1", "Alex")
    card = Card(await hass_ws_client(), "card")
    assert await hass.config_entries.async_unload(entry.entry_id)
    loading, proceed = asyncio.Event(), asyncio.Event()
    load = ArchivedChats.async_load

    async def slow_load(self: ArchivedChats) -> None:
        loading.set()
        await proceed.wait()
        await load(self)

    with patch.object(ArchivedChats, "async_load", slow_load):
        setup = hass.async_create_task(hass.config_entries.async_setup(entry.entry_id))
        await loading.wait()
        answer = await card.cmd(SET, module="signal", chat_id="u:2", archived=True)
        proceed.set()
        assert await setup
    assert answer["error"]["code"] == "not_loaded"
    assert _store(hass).is_archived(hass_admin_user.id, "signal", "u:1")


async def test_change_after_a_failed_setup_is_not_lost(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: MockUser
) -> None:
    """The archive of a failed setup takes no changes while the next one loads."""
    entry = await _setup(hass)
    uid = hass_admin_user.id
    _store(hass).archive(uid, "signal", "u:1", "Alex")
    card = Card(await hass_ws_client(), "card")
    with patch.object(CallLog, "async_load", side_effect=OSError("disk")):
        assert not await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert not (await card.cmd(CHATS))["success"]
    loading, proceed = asyncio.Event(), asyncio.Event()
    load = ArchivedChats.async_load

    async def slow_load(self: ArchivedChats) -> None:
        await load(self)
        loading.set()
        await proceed.wait()

    with patch.object(ArchivedChats, "async_load", slow_load):
        setup = hass.async_create_task(hass.config_entries.async_reload(entry.entry_id))
        await loading.wait()
        answer = await card.cmd(SET, module="signal", chat_id="u:2", archived=True)
        proceed.set()
        assert await setup
    assert answer["error"]["code"] == "not_loaded"
    assert (await card.cmd(SET, module="signal", chat_id="u:3", archived=True))["success"]
    assert await _archived(card) == [("signal", "u:1"), ("signal", "u:3")]


async def test_storage_error_is_tried_again(hass: HomeAssistant) -> None:
    """A read error of the archive must not switch the integration off for good."""
    entry = await _setup(hass)
    with patch.object(
        ArchivedChats, "async_load", side_effect=HomeAssistantError("disk")
    ):
        assert not await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert await hass.config_entries.async_reload(entry.entry_id)


async def test_chat_list_after_unloading_is_no_empty_archive(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A slow list that ends after the unload fails instead of forgetting the archive."""
    entry = await _setup(hass)
    module = _module(hass.data[DOMAIN]["messenger_hub"])
    card = Card(await hass_ws_client(), "card")
    await card.cmd(SET, module="fake", chat_id="a", archived=True)

    async def slow_list(limit: int) -> list[dict[str, Any]]:
        assert await hass.config_entries.async_unload(entry.entry_id)
        return [{"module": "fake", "id": "a", "name": "Alex", "unread": 2}]

    module.async_list_chats.side_effect = slow_list
    answer = await card.cmd(CHATS)
    assert answer["error"]["code"] == "not_loaded"


async def test_no_change_after_losing_admin_rights(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: MockUser
) -> None:
    """An open connection cannot archive any more."""
    await _setup(hass)
    card = Card(await hass_ws_client(), "card")
    assert (await card.cmd(SET, module="signal", chat_id="1", archived=True))["success"]
    await hass.auth.async_update_user(hass_admin_user, group_ids=[GROUP_ID_READ_ONLY])
    answer = await card.cmd(SET, module="signal", chat_id="2", archived=True)
    assert answer["error"]["code"] == "unauthorized"
    assert not _store(hass).is_archived(hass_admin_user.id, "signal", "2")


async def test_limit_and_damaged_storage(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """The oldest chat returns to the list; unusable entries are skipped."""
    good = {"module": "signal", "id": "u:1", "name": None}
    hass_storage[ARCHIVED_CHATS_STORE_KEY] = {
        "version": 1,
        "data": {"users": {"a": [good, "x", {"module": "signal"}], "b": 5, "c": ["x"]}},
    }
    store = ArchivedChats(hass)
    await store.async_load()
    assert store.list_for("a") == [
        {"module": "signal", "id": "u:1", "name": "", "kind": ""}
    ]
    assert not store.list_for("b") and not store.list_for("c")
    for number in range(MAX_ARCHIVED_PER_USER):
        store.archive("a", "matrix", str(number))
    assert len(store.list_for("a")) == MAX_ARCHIVED_PER_USER
    assert not store.is_archived("a", "signal", "u:1")
    await store.async_flush()


async def test_only_for_administrators(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """Accounts without the messenger tabs cannot use the archive."""
    await _setup(hass)
    client = await hass_ws_client(access_token=hass_read_only_access_token)
    answer = await Card(client, "kid").cmd(SET, module="fake", chat_id="a", archived=True)
    assert not answer["success"]


async def test_not_loaded(hass: HomeAssistant, hass_admin_user: MockUser) -> None:
    """Without the integration the command answers with an error."""
    connection = AsyncMock(user=hass_admin_user)
    connection.send_error = lambda *args: errors.append(args[1])
    errors: list[str] = []
    message = {"id": 1, "module": "x", "chat_id": "y", "archived": True, "name": "", "kind": ""}
    ws_archived_chats_set(hass, connection, message)
    assert errors == ["not_loaded"]
