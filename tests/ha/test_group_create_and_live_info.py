"""Tests for F18 group_create, group_changed live event, and Matrix topic in chat_info."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from telethon.tl import types as tl_types

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import STATUS_CONNECTED
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.setup import async_setup_component


def _attach_hub(hass: HomeAssistant, hub: MessengerHub) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    manager = MagicMock()
    manager.async_unload = AsyncMock()
    manager.user_mutes = MagicMock(is_muted=MagicMock(return_value=False))
    entry.runtime_data = ChatAssistantRuntimeData(
        session_manager=manager,
        stt_bridge=MagicMock(),
        messenger_hub=hub,
        scheduled=MagicMock(),
        transcriber=MagicMock(),
    )
    return entry


@pytest.mark.asyncio
async def test_group_create_waha_telegram_matrix_and_unsupported(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    """F18: group_create works for WAHA/Telegram/Matrix and returns localized error for Signal/Discord."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)

    wa = WahaWhatsAppModule(hass, hub, "http://waha.local", "key", "default")
    wa.status = STATUS_CONNECTED
    wa._client.request = AsyncMock(  # type: ignore[method-assign]
        side_effect=[{"id": {"_serialized": "new_grp@g.us"}}, {}]
    )

    tg = TelegramUserModule(hass, hub, 1, "hash", "session")
    tg.status = STATUS_CONNECTED
    tg_client = AsyncMock()
    tg_client.get_input_entity = AsyncMock(side_effect=lambda p: p)
    tg_client.return_value = SimpleNamespace(
        chats=[tl_types.Chat(id=777, title="Familie", photo=tl_types.ChatPhotoEmpty(), participants_count=2, date=None, version=1)]
    )
    tg._client = tg_client

    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "tok", "user_id": "@alice:example.org"},
    )
    mx.status = STATUS_CONNECTED
    mx._client.request = AsyncMock(return_value={"room_id": "!newroom:example.org"})  # type: ignore[method-assign]

    sig = SignalModule(hass, hub, "http://signal.local", "+49170000")
    sig.status = STATUS_CONNECTED

    disc = DiscordModule(hass, hub, {"token": "token"})
    disc.status = STATUS_CONNECTED

    assert "group_create" in wa.capabilities
    assert "group_create" in tg.capabilities
    assert "group_create" in mx.capabilities
    assert "group_create" not in sig.capabilities
    assert "group_create" not in disc.capabilities

    hub.modules = {
        "whatsapp": wa,
        "telegram": tg,
        "matrix": mx,
        "signal": sig,
        "discord": disc,
    }
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)

    admin = await hass_ws_client(hass)

    # 1. WAHA
    await admin.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/group_create",
            "module": "whatsapp",
            "name": "Urlaub",
            "member_ids": ["+49170111@c.us"],
            "description": "Packliste",
        }
    )
    wa_res = await admin.receive_json()
    assert wa_res["success"] is True
    assert wa_res["result"] == {
        "chat_id": "new_grp@g.us",
        "name": "Urlaub",
        "description": "Packliste",
    }

    # 2. Telegram
    await admin.send_json(
        {
            "id": 2,
            "type": "chatassistant/messenger/group_create",
            "module": "telegram",
            "name": "Familie",
            "member_ids": ["42"],
            "description": "Absprachen",
        }
    )
    tg_res = await admin.receive_json()
    assert tg_res["success"] is True
    assert tg_res["result"]["chat_id"] == "-777"
    assert tg_res["result"]["name"] == "Familie"
    assert tg_res["result"]["description"] == "Absprachen"

    # 3. Matrix + chat_info reflects topic
    await admin.send_json(
        {
            "id": 3,
            "type": "chatassistant/messenger/group_create",
            "module": "matrix",
            "name": "Hausrunde",
            "member_ids": ["@bob:example.org"],
            "description": "Wochenend-Thema",
        }
    )
    mx_res = await admin.receive_json()
    assert mx_res["success"] is True
    assert mx_res["result"] == {
        "chat_id": "!newroom:example.org",
        "name": "Hausrunde",
        "description": "Wochenend-Thema",
    }
    mx_info = await mx.async_chat_info("!newroom:example.org")
    assert mx_info["description"] == "Wochenend-Thema"

    # 4. Signal & Discord return localized unsupported error
    for req_id, mod_key in ((4, "signal"), (5, "discord")):
        await admin.send_json(
            {
                "id": req_id,
                "type": "chatassistant/messenger/group_create",
                "module": mod_key,
                "name": "Test",
                "member_ids": ["u1"],
            }
        )
        err_res = await admin.receive_json()
        assert err_res["success"] is False
        assert err_res["error"]["code"] == "messenger_error"
        assert "not supported" in err_res["error"]["message"].lower()

    # 5. Bounds check (> 50 members rejected)
    await admin.send_json(
        {
            "id": 6,
            "type": "chatassistant/messenger/group_create",
            "module": "whatsapp",
            "name": "Zu groß",
            "member_ids": [f"u{i}" for i in range(51)],
        }
    )
    bounds_res = await admin.receive_json()
    assert bounds_res["success"] is False

    # 6. Non-admin rejected
    ro_client = await hass_ws_client(hass, hass_read_only_access_token)
    await ro_client.send_json(
        {
            "id": 7,
            "type": "chatassistant/messenger/group_create",
            "module": "whatsapp",
            "name": "AdminOnly",
            "member_ids": ["u1"],
        }
    )
    ro_res = await ro_client.receive_json()
    assert ro_res["success"] is False
    assert ro_res["error"]["code"] == "unauthorized"


@pytest.mark.asyncio
async def test_group_changed_live_event_and_matrix_topic_update(
    hass: HomeAssistant,
) -> None:
    """Group events emit group_changed with chat_id, and Matrix topic updates appear in chat_info."""
    hub = MessengerHub(hass)
    wa = WahaWhatsAppModule(hass, hub, "http://waha.local", "key", "default")
    events: list[dict[str, Any]] = []

    @callback
    def collect(event: dict[str, Any]) -> None:
        # Without @callback the events run in threads, in any order
        events.append(event)

    unsub = async_dispatcher_connect(hass, "chatassistant_messenger_event", collect)
    try:
        await wa._handle_event(
            {
                "event": "group.v2.update",
                "session": "default",
                "payload": {
                    "id": "evt_topic_1",
                    "chatId": "grp1@g.us",
                    "author": "Admin",
                    "timestamp": 1700000010,
                    "group": {"id": "grp1@g.us", "subject": "Neuer Titel"},
                },
            }
        )
        await hass.async_block_till_done()
    finally:
        unsub()

    changed = [e for e in events if e.get("type") == "group_changed"]
    assert len(changed) == 1
    assert changed[0]["module"] == "whatsapp"
    assert changed[0]["chat_id"] == "grp1@g.us"
    assert changed[0]["group_event"]["type"] == "name_changed"

    # Matrix: async_group_update & m.room.topic state update reflected in async_chat_info
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "tok", "user_id": "@alice:example.org"},
    )
    mx.status = STATUS_CONNECTED
    mx._client.request = AsyncMock(return_value={})  # type: ignore[method-assign]
    room = mx._room("!grp:example.org")
    room.name = "Team"

    await mx.async_group_update("!grp:example.org", description="Erstes Thema")
    assert (await mx.async_chat_info("!grp:example.org"))["description"] == "Erstes Thema"

    mx._apply_state(
        room,
        [
            {
                "type": "m.room.topic",
                "state_key": "",
                "content": {"topic": "Externes Thema"},
            }
        ],
    )
    assert (await mx.async_chat_info("!grp:example.org"))["description"] == "Externes Thema"
