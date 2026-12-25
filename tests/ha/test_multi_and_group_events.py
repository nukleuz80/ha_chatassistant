"""Tests for F19 (multi-select WS) and F22 (group_event normalization & archive)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from telethon.tl import types as tl_types

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    MessageDeleteNotAllowed,
    MessageForwardNotAllowed,
    MessengerModule,
    group_event_dict,
)
from custom_components.chatassistant.messenger.matrix import MatrixModule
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


class _DummyModule(MessengerModule):
    key = "whatsapp"
    name = "WhatsApp"
    capabilities = frozenset({"delete_for_all", "forward"})

    def __init__(self) -> None:
        super().__init__()
        self.status = STATUS_CONNECTED

    async def async_start(self) -> None:
        pass

    async def async_stop(self) -> None:
        pass

    async def async_list_chats(self, limit: int = 50) -> list[dict[str, Any]]:
        return []

    async def async_get_messages(
        self, chat_id: str, limit: int = 50, before: str | None = None
    ) -> list[dict[str, Any]]:
        return []

    async def async_send_text(
        self, chat_id: str, text: str, reply_to: str | None = None
    ) -> dict[str, Any]:
        return {}

    async def async_get_media(
        self, chat_id: str, message_id: str
    ) -> tuple[bytes, str, str | None] | None:
        return None

    async def async_mark_read(self, chat_id: str, message_id: str | None = None) -> None:
        pass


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


@pytest.mark.usefixtures("german_texts")
@pytest.mark.asyncio
async def test_f19_delete_forward_copy_many_and_limits(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    """F19: delete_many, forward_many, copy_many handle partial errors, max 50, and admin check."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    hub.archive.configure(True, 30)
    mod = _DummyModule()

    async def fake_delete(chat_id: str, message_id: str) -> None:
        if message_id == "m2":
            raise MessageDeleteNotAllowed
        if message_id == "m3":
            raise RuntimeError("boom")

    async def fake_forward(chat_id: str, message_id: str, target_chat_id: str) -> dict[str, Any]:
        if message_id == "m2":
            raise MessageForwardNotAllowed
        return {"id": f"fwd_{message_id}", "chat_id": target_chat_id, "text": "hi", "out": True}

    mod.async_delete_message = AsyncMock(side_effect=fake_delete)  # type: ignore[method-assign]
    mod.async_forward_message = AsyncMock(side_effect=fake_forward)  # type: ignore[method-assign]
    hub.modules["whatsapp"] = mod
    _attach_hub(hass, hub)
    async_setup_messenger_websocket(hass)

    await hub.archive.async_record_many(
        [
            {
                "module": "whatsapp",
                "chat_id": "c1",
                "id": "m1",
                "text": "Hallo Welt",
                "ts": "2026-12-10T10:00:00+00:00",
                "out": False,
                "sender": "Alice",
            },
            {
                "module": "whatsapp",
                "chat_id": "c1",
                "id": "m2",
                "text": "Zweite Nachricht",
                "ts": "2026-12-10T10:01:00+00:00",
                "out": True,
                "sender": "",
            },
        ]
    )

    admin_client = await hass_ws_client(hass)

    # delete_many with partial failure
    await admin_client.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/delete_many",
            "module": "whatsapp",
            "chat_id": "c1",
            "message_ids": ["m1", "m2", "m3"],
        }
    )
    del_res = await admin_client.receive_json()
    assert del_res["success"] is True
    assert del_res["result"]["results"] == [
        {"id": "m1", "ok": True},
        {"id": "m2", "ok": False, "error": "not_allowed"},
        {"id": "m3", "ok": False, "error": "failed"},
    ]

    # forward_many with partial failure
    await admin_client.send_json(
        {
            "id": 2,
            "type": "chatassistant/messenger/forward_many",
            "module": "whatsapp",
            "chat_id": "c1",
            "message_ids": ["m1", "m2"],
            "target_module": "whatsapp",
            "target_chat_id": "c2",
        }
    )
    fwd_res = await admin_client.receive_json()
    assert fwd_res["success"] is True
    assert fwd_res["result"]["results"] == [
        {"id": "m1", "ok": True},
        {"id": "m2", "ok": False, "error": "not_allowed"},
    ]

    # copy_many without network calls
    await admin_client.send_json(
        {
            "id": 3,
            "type": "chatassistant/messenger/copy_many",
            "module": "whatsapp",
            "chat_id": "c1",
            "message_ids": ["m1", "m2", "m_missing"],
        }
    )
    copy_res = await admin_client.receive_json()
    assert copy_res["success"] is True
    assert copy_res["result"]["count"] == 2
    assert copy_res["result"]["missing"] == ["m_missing"]
    assert "Alice: Hallo Welt" in copy_res["result"]["text"]
    assert "Ich: Zweite Nachricht" in copy_res["result"]["text"]

    # Limit > 50 rejected
    await admin_client.send_json(
        {
            "id": 4,
            "type": "chatassistant/messenger/delete_many",
            "module": "whatsapp",
            "chat_id": "c1",
            "message_ids": [f"id_{i}" for i in range(51)],
        }
    )
    limit_res = await admin_client.receive_json()
    assert limit_res["success"] is False

    # Non-admin rejected
    ro_client = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await ro_client.send_json(
        {
            "id": 5,
            "type": "chatassistant/messenger/copy_many",
            "module": "whatsapp",
            "chat_id": "c1",
            "message_ids": ["m1"],
        }
    )
    ro_res = await ro_client.receive_json()
    assert ro_res["success"] is False
    assert ro_res["error"]["code"] == "unauthorized"


@pytest.mark.asyncio
async def test_f22_group_events_waha_telegram_matrix_and_archive(
    hass: HomeAssistant,
) -> None:
    """F22: group system events normalize cleanly across modules and persist in archive."""
    hub = MessengerHub(hass)
    hub.archive.configure(True, 30)

    # 1. WhatsApp WAHA webhook + _message gp2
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
                "event": "group.v2.participants",
                "session": "default",
                "payload": {
                    "id": "evt_join_1",
                    "chatId": "grp1@g.us",
                    "type": "join",
                    "author": "Admin",
                    "timestamp": 1700000000,
                    "participants": ["+49170111"],
                },
            }
        )
        await wa._handle_event(
            {
                "event": "group.v2.update",
                "session": "default",
                "payload": {
                    "id": "evt_name_1",
                    "chatId": "grp1@g.us",
                    "author": "Admin",
                    "timestamp": 1700000010,
                    "group": {"id": "grp1@g.us", "subject": "Familienchat"},
                },
            }
        )
        await hass.async_block_till_done()
    finally:
        unsub()

    msg_events = [e for e in events if e.get("type") == "message"]
    assert len(msg_events) == 2
    assert msg_events[0]["message"]["group_event"] == group_event_dict(
        "joined", actor="Admin", target="+49170111", value="join"
    )
    assert msg_events[1]["message"]["group_event"] == group_event_dict(
        "name_changed", actor="Admin", value="Familienchat"
    )
    await hub.archive.async_record_many(
        [msg_events[0]["message"], msg_events[1]["message"]]
    )
    archived = await hub.archive.async_get_messages("whatsapp", "grp1@g.us", limit=10)
    assert [m["group_event"]["type"] for m in archived] == ["joined", "name_changed"]

    # 2. Telegram MessageAction
    tg = TelegramUserModule(hass, hub, 1, "hash", "session")

    class MessageActionChatEditTitle:
        title = "Neue Runde"

    raw_tg = SimpleNamespace(
        id=90,
        text="",
        message="",
        date=datetime(2026, 12, 10, 10, 0, tzinfo=UTC),
        out=False,
        sender=tl_types.User(id=5, first_name="Tom", last_name="", username="tom"),
        media=None,
        entities=None,
        reply_to=None,
        edit_date=None,
        fwd_from=None,
        reactions=None,
        via_bot_id=None,
        mentioned=False,
        action=MessageActionChatEditTitle(),
        web_preview=None,
        photo=None,
        sticker=None,
        voice=None,
        video=None,
        video_note=None,
        gif=None,
        audio=None,
        document=None,
        file=None,
        geo=None,
    )
    tg_msg = tg._message(raw_tg, "200").to_dict()
    assert tg_msg["group_event"] == {"type": "name_changed", "actor": "Tom", "value": "Neue Runde"}

    # 3. Matrix room state events
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "t", "user_id": "@alice:example.org"},
    )
    mx._room("!grp:example.org")
    mx_ev = {
        "type": "m.room.topic",
        "event_id": "$topic1",
        "sender": "@bob:example.org",
        "origin_server_ts": 1700000000000,
        "content": {"topic": "Wochenendplanung"},
    }
    mx_msg = mx._message(mx_ev, "!grp:example.org").to_dict()
    assert mx_msg["group_event"] == {
        "type": "description_changed",
        "actor": "bob",
        "value": "Wochenendplanung",
    }
