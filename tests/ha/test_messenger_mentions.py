"""Unit tests for F9 @mentions parsing, sending, and participants listing."""
from __future__ import annotations

from datetime import UTC, datetime
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.messenger.base import mention_entry
from custom_components.chatassistant.messenger.discord import DiscordModule
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import ws_participants, ws_send
from homeassistant.config_entries import ConfigEntryState


def test_mentions_parsing_across_all_modules(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test @mention parsing and mentioned_me across all five messenger modules."""
    assert mention_entry("u1", "Bob", offset=0, length=4, me=True) == {
        "id": "u1",
        "name": "Bob",
        "offset": 0,
        "length": 4,
        "me": True,
    }

    hass = MagicMock()
    hub = MagicMock()
    hub.is_deleted.return_value = False

    # Matrix m.mentions
    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "t", "user_id": "@alice:example.org"},
    )
    mx._room("!r:example.org").members["@alice:example.org"] = "Alice"
    mx._room("!r:example.org").members["@bob:example.org"] = "Bob"
    mx_msg = mx._message(
        {
            "type": "m.room.message",
            "event_id": "$m1",
            "sender": "@bob:example.org",
            "origin_server_ts": 1000,
            "content": {
                "msgtype": "m.text",
                "body": "Hi Alice",
                "m.mentions": {"user_ids": ["@alice:example.org"]},
            },
        },
        "!r:example.org",
    ).to_dict()
    assert mx_msg["mentioned_me"] is True
    assert mx_msg["mentions"][0]["id"] == "@alice:example.org"

    # Discord mentions + mention_everyone
    dc = DiscordModule(hass, hub, {"token": "t", "bot_id": "9001"})
    dc_msg = dc._message(
        {
            "id": "1300000000000000001",
            "content": "Hey <@9001>",
            "author": {"id": "6001", "username": "bob"},
            "mentions": [{"id": "9001", "username": "bot", "global_name": "Bot"}],
        },
        "7001",
    ).to_dict()
    assert dc_msg["mentioned_me"] is True
    assert dc_msg["mentions"] == [{"id": "9001", "name": "Bot", "me": True}]

    # WhatsApp/WAHA mentionedIds
    wa = WahaWhatsAppModule(hass, hub, "http://127.0.0.1:3000", "k", "default")
    wa._own_jids = {"15550000001@c.us"}
    wa_msg = wa._message(
        {
            "id": "false_1203@g.us_M1",
            "fromMe": False,
            "timestamp": 1700000000,
            "body": "Hi @15550000001",
            "mentionedIds": ["15550000001@c.us"],
        },
        "1203@g.us",
    ).to_dict()
    assert wa_msg["mentioned_me"] is True
    assert wa_msg["mentions"][0]["id"] == "15550000001@c.us"

    # Signal mentions
    sig = SignalModule(hass, hub, "http://127.0.0.1:8080", "+15550000001")
    sig.account = "+15550000001"
    sig_msg = sig._message(
        {
            "module": "signal",
            "chat_id": "g:abcd",
            "id": "100",
            "text": "Hi @Alice",
            "ts": "2026-12-01T12:00:00+00:00",
            "out": False,
            "sender": "Bob",
            "read": False,
            "sort": 100,
            "cursor": 100,
            "mentions": [{"start": 3, "length": 6, "number": "+15550000001"}],
        }
    ).to_dict()
    assert sig_msg["mentioned_me"] is True
    assert sig_msg["mentions"][0]["offset"] == 3
    assert sig_msg["mentions"][0]["length"] == 6

    # Telegram MessageEntityMentionName
    class MessageEntityMentionName:
        def __init__(self, offset: int, length: int, user_id: int) -> None:
            self.offset = offset
            self.length = length
            self.user_id = user_id

    tl_types = ModuleType("telethon.tl.types")
    tl_types.MessageEntityMentionName = MessageEntityMentionName  # type: ignore[attr-defined]
    tl_types.MessageEntityMention = type("MessageEntityMention", (), {})  # type: ignore[attr-defined]
    tl_types.MessageEntityTextUrl = type("MessageEntityTextUrl", (), {})  # type: ignore[attr-defined]
    tl = ModuleType("telethon.tl")
    tl.types = tl_types  # type: ignore[attr-defined]
    utils = ModuleType("telethon.utils")
    utils.get_display_name = lambda e: "Bob"  # type: ignore[attr-defined]
    telethon = ModuleType("telethon")
    telethon.tl = tl  # type: ignore[attr-defined]
    telethon.utils = utils  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "telethon", telethon)
    monkeypatch.setitem(sys.modules, "telethon.tl", tl)
    monkeypatch.setitem(sys.modules, "telethon.tl.types", tl_types)
    monkeypatch.setitem(sys.modules, "telethon.utils", utils)

    tg = TelegramUserModule(hass, hub, 1, "h", "s")
    tg._user_id = 100
    tg._reaction_state = MagicMock(return_value=None)  # type: ignore[method-assign]
    tg_raw = SimpleNamespace(
        id=1,
        message="Hi Alice",
        date=datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
        out=False,
        sender=SimpleNamespace(),
        media=None,
        geo=None,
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
        action=None,
        entities=[MessageEntityMentionName(3, 5, 100)],
        reply_to=None,
        fwd_from=None,
        edit_date=None,
        reactions=None,
        via_bot_id=None,
    )
    tg_msg = tg._message(tg_raw, "200").to_dict()
    assert tg_msg["mentioned_me"] is True
    assert tg_msg["mentions"][0] == {"id": "100", "name": "", "offset": 3, "length": 5, "me": True}


@pytest.mark.asyncio
async def test_ws_send_with_mentions_and_participants() -> None:
    """Test sending with mentions and listing chat participants via WebSocket."""
    hass = MagicMock()
    hub = MagicMock()
    hub.is_deleted.return_value = False
    hub.visible_message.side_effect = lambda m: m
    hass.data = {DOMAIN: {}}
    entry = SimpleNamespace(
        state=ConfigEntryState.LOADED,
        runtime_data=ChatAssistantRuntimeData(
            session_manager=MagicMock(),
            stt_bridge=MagicMock(),
            messenger_hub=hub,
            scheduled=MagicMock(),
            transcriber=MagicMock(),
        ),
    )
    hass.config_entries.async_entries.return_value = [entry]

    mx = MatrixModule(
        hass,
        hub,
        {"homeserver": "https://matrix.example.org", "access_token": "t", "user_id": "@alice:example.org"},
    )
    mx.status = "connected"
    mx._room("!r:example.org").members["@bob:example.org"] = "Bob"
    mx._client.request = AsyncMock(return_value={"event_id": "$sent_m"})
    hub.get.return_value = mx

    conn = MagicMock()
    conn.user = SimpleNamespace(is_admin=True)
    await ws_participants.__wrapped__.__wrapped__(
        hass,
        conn,
        {"id": 1, "type": "chatassistant/messenger/participants", "module": "matrix", "chat_id": "!r:example.org"},
    )
    conn.send_result.assert_called_once_with(
        1, {"participants": [{"id": "@bob:example.org", "name": "Bob"}]}
    )

    conn2 = MagicMock()
    conn2.user = SimpleNamespace(is_admin=True)
    await ws_send.__wrapped__.__wrapped__(
        hass,
        conn2,
        {
            "id": 2,
            "type": "chatassistant/messenger/send",
            "module": "matrix",
            "chat_id": "!r:example.org",
            "text": "Hi @Bob",
            "mentions": [{"id": "@bob:example.org", "name": "Bob"}],
        },
    )
    put_body = mx._client.request.call_args.kwargs["json_body"]
    assert put_body["m.mentions"] == {"user_ids": ["@bob:example.org"]}
    conn2.send_result.assert_called_once()
