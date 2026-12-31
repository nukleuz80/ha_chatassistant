"""WhatsApp (WAHA) and Signal (signal-cli-rest-api) modules in a real Home Assistant.

Both gateways are replaced by small local aiohttp servers that answer like the
real ones (REST + event websocket). Checked through the card's websocket API:
module status, chat list, incoming message pushed to subscribed cards, history,
sending a text (request body as the gateway expects it).
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
import json
import sys
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, Mock, call, patch

from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.archived_chats import ArchivedChats
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_STARTING,
    TGS_MIME,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessageMedia,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    MessengerPresence,
    ReactionState,
    messenger_action_error,
)
from custom_components.chatassistant.messenger.discord import (
    PRESENCE_INTENT,
    DiscordApiError,
    DiscordModule,
)
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.transcription import (
    Transcriber,
    TranscriptionError,
)
from custom_components.chatassistant.views import ChatAssistantMessengerMediaView
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


def _attach_runtime_data(
    hass: HomeAssistant,
    *,
    messenger_hub: MessengerHub,
    transcriber: Transcriber | None = None,
) -> MockConfigEntry:
    entry = MockConfigEntry(domain="chatassistant", data={}, unique_id="chatassistant")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    entry.runtime_data = ChatAssistantRuntimeData(
        session_manager=MagicMock(),
        stt_bridge=MagicMock(),
        messenger_hub=messenger_hub,
        scheduled=MagicMock(),
        transcriber=transcriber or MagicMock(),
    )
    return entry

NOW = 1764680000


@pytest.mark.parametrize(
    ("module", "expected"),
    [
        (
            DiscordModule,
            {"any_reaction", "contact_send", "delete_for_all", "edit", "forward", "media_send",
             "mentions", "presence", "reactions", "typing", "voice_send"},
        ),
        (
            MatrixModule,
            {
                "any_reaction",
                "contact_send",
                "delete_for_all",
                "edit",
                "group_create",
                "location",
                "media_send",
                "mentions",
                "presence",
                "reactions",
                "read_receipts",
                "sticker_send",
                "typing",
                "voice_send",
            },
        ),
        (
            SignalModule,
            {"any_reaction", "contact_send", "media_send", "mentions", "reactions",
             "read_receipts", "typing", "voice_send"},
        ),
        (
            TelegramUserModule,
            {
                "contact_send",
                "delete_for_all",
                "disappearing",
                "edit",
                "forward",
                "group_create",
                "location",
                "media_send",
                "member_tags",
                "mentions",
                "presence",
                "reactions",
                "read_receipts",
                "status",
                "status_photo",
                "sticker_send",
                "typing",
                "view_once",
                "voice_send",
            },
        ),
        (
            WahaWhatsAppModule,
            {
                "any_reaction",
                "contact_send",
                "delete_for_all",
                "edit",
                "forward",
                "group_create",
                "location",
                "media_send",
                "member_tags",
                "mentions",
                "presence",
                "reactions",
                "read_receipts",
                "status",
                "status_photo",
                "status_text",
                "sticker_send",
                "typing",
                "voice_send",
            },
        ),
    ],
)
def test_module_capabilities(
    module: type[MessengerModule], expected: set[str]
) -> None:
    assert isinstance(module.capabilities, frozenset)
    assert module.capabilities == expected


async def test_waha_message_edit(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    module = WahaWhatsAppModule(hass, hub, "http://example.org", "", "default")
    module.status = STATUS_CONNECTED
    chat_id = "123@g.us"
    incoming = {
        "id": f"false_{chat_id}_ORIGINAL_456@lid",
        "body": "Alter Text",
        "timestamp": NOW - 10,
        "fromMe": False,
    }
    edit = {
        "id": f"false_{chat_id}_ACTION",
        "editedMessageId": "ORIGINAL",
        "timestamp": NOW,
        "body": "Neuer Text",
    }
    outgoing = {
        "id": f"true_{chat_id}_OWN",
        "body": "Entwurf",
        "timestamp": NOW - 899,
        "fromMe": True,
    }
    with (
        patch.object(hub, "emit", wraps=hub.emit) as dispatch,
        patch.object(module._client, "request", new_callable=AsyncMock) as gateway,
        patch("custom_components.chatassistant.messenger.base.time", return_value=NOW),
    ):
        await module._handle_event(
            {"event": "message.edited", "session": "other", "payload": edit}
        )
        dispatch.assert_not_called()
        module._message(incoming, chat_id)
        await module._handle_event({"event": "message.edited", "payload": edit})
        event = dispatch.call_args.args[0]
        assert event["type"] == "edited"
        assert event["message_id"] == incoming["id"]
        gateway.return_value = [incoming]
        [message] = await module.async_get_messages(chat_id, 40, None)
        assert message["text"] == "Neuer Text"
        assert message["edited_at"] == event["edited_at"]
        assert not await module.async_search(chat_id, "Alter", 10)
        assert (await module.async_search(chat_id, "Neuer", 10))[0]["id"] == incoming[
            "id"
        ]
        gateway.reset_mock()
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, incoming["id"], "Text")
        gateway.assert_not_awaited()

        gateway.return_value = {**outgoing, "timestamp": NOW - 900}
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, outgoing["id"], "Text")
        assert gateway.await_count == 1
        gateway.reset_mock()
        gateway.side_effect = [outgoing, {**outgoing, "body": "Veröffentlicht"}]
        await module.async_edit_message(chat_id, outgoing["id"], "Veröffentlicht")
        method, path = gateway.await_args.args
        assert method == "PUT"
        assert path.endswith("/123%40g.us/messages/true_123%40g.us_OWN")
        assert gateway.await_args.kwargs["json_body"] == {"text": "Veröffentlicht"}
        assert dispatch.call_args.args[0]["text"] == "Veröffentlicht"


async def test_waha_refused_edit_does_not_change_archive(
    hass: HomeAssistant,
    tmp_path: Any,
) -> None:
    hub = MessengerHub(hass)
    hub.archive.configure(True)
    hub.archive._path = tmp_path / "archive.sqlite3"
    module = WahaWhatsAppModule(hass, hub, "http://example.org", "", "default")
    module.status = STATUS_CONNECTED
    chat_id = "123@c.us"
    message_id = f"true_{chat_id}_OWN"
    original = {
        "id": message_id,
        "body": "Original",
        "timestamp": NOW - 10,
        "fromMe": True,
    }
    await hub.archive.async_record(module._message(original, chat_id).to_dict())
    with (
        patch.object(hub, "emit", wraps=hub.emit) as dispatch,
        patch.object(
            module._client,
            "request",
            AsyncMock(
                side_effect=[original, None, original],
            ),
        ) as gateway,
        patch("custom_components.chatassistant.messenger.base.time", return_value=NOW),
    ):
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, message_id, "Abgelehnt")
        dispatch.assert_not_called()
        assert [call.args[0] for call in gateway.await_args_list] == [
            "GET",
            "PUT",
            "GET",
        ]
        gateway.side_effect = [original, None, {**original, "body": "Bestätigt"}]
        await module.async_edit_message(chat_id, message_id, "Bestätigt")
        assert dispatch.call_args.args[0]["text"] == "Bestätigt"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not await hub.archive.async_search("Abgelehnt")
    [stored] = await hub.archive.async_search("Bestätigt")
    assert stored["id"] == message_id


async def test_telegram_message_edit(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    module = TelegramUserModule(hass, hub, 1, "hash", "session")
    module.status = STATUS_CONNECTED
    module._user_id = 1
    module._edit_window = 100
    client = module._client = AsyncMock()
    stamp = datetime.fromtimestamp(NOW, UTC)
    original = SimpleNamespace(
        id=42,
        out=True,
        message="Entwurf",
        action=None,
        date=stamp - timedelta(seconds=99),
        sender=None,
        media=None,
        document=None,
        web_preview=None,
        entities=[],
        reply_to=None,
    )
    changed = SimpleNamespace(
        **{**vars(original), "edit_date": stamp, "message": "Korrektur"}
    )
    with (
        patch.object(hub, "emit", wraps=hub.emit) as dispatch,
        patch.object(module, "_entity", AsyncMock(return_value="entity")),
        patch.dict(
            sys.modules, {"telethon.tl": SimpleNamespace(types=SimpleNamespace())}
        ),
        patch("custom_components.chatassistant.messenger.base.time", return_value=NOW),
    ):
        client.get_messages.return_value = original
        client.edit_message.return_value = changed
        await module.async_edit_message("2", "42", "Korrektur")
        client.edit_message.assert_awaited_once_with(
            "entity", 42, "Korrektur", parse_mode=None
        )
        assert dispatch.call_args.args[0]["edited_at"] == stamp.isoformat()

        await module._on_edit(SimpleNamespace(chat_id=2, message=changed))
        assert dispatch.call_args.args[0]["message_id"] == 42
        client.get_messages.return_value = [changed]
        [message] = await module.async_get_messages("2", 40, None)
        assert message["edited_at"] == stamp.isoformat()
        assert message["edit_until"] == (NOW + 1) * 1000
        assert (await module.async_search("2", "Korrektur", 10))[0][
            "text"
        ] == "Korrektur"

        client.edit_message.reset_mock()
        client.get_messages.return_value = original
        original.out = False
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message("2", "42", "Text")
        original.out = True
        original.date = stamp - timedelta(seconds=100)
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message("2", "42", "Text")
        client.edit_message.assert_not_awaited()
        await module.async_edit_message("1", "42", "Korrektur")
        client.edit_message.assert_awaited_once()


@pytest.mark.parametrize(
    ("broadcast", "right", "default_ban", "personal_ban", "unlimited"),
    [
        (True, "creator", True, False, True),
        (True, "edit_messages", True, False, True),
        (True, "post_messages", True, False, False),
        (False, "pin_messages", True, False, True),
        (False, None, False, False, True),
        (False, None, False, True, False),
        (False, None, True, False, False),
    ],
)
async def test_telegram_channel_edit_deadlines(
    hass: HomeAssistant,
    broadcast: bool,
    right: str | None,
    default_ban: bool,
    personal_ban: bool,
    unlimited: bool,
) -> None:
    module = TelegramUserModule(hass, MessengerHub(hass), 1, "hash", "session")
    module.status = STATUS_CONNECTED
    module._edit_window = 100
    client = module._client = AsyncMock()
    stamp = datetime.fromtimestamp(NOW, UTC)
    message = SimpleNamespace(
        id=42,
        out=True,
        message="Entwurf",
        action=None,
        date=stamp - timedelta(seconds=101),
        sender=None,
        media=None,
        document=None,
        web_preview=None,
        entities=[],
        reply_to=None,
        is_channel=True,
        chat=SimpleNamespace(min=True),
    )
    channel = SimpleNamespace(
        broadcast=broadcast,
        megagroup=not broadcast,
        creator=right == "creator",
        admin_rights=SimpleNamespace(**({right: True} if right else {})),
        default_banned_rights=SimpleNamespace(pin_messages=default_ban),
        banned_rights=SimpleNamespace(pin_messages=personal_ban),
    )
    client.get_entity.return_value = channel
    client.get_messages.return_value = [message]
    client.edit_message.return_value = SimpleNamespace(
        **{**vars(message), "edit_date": stamp, "message": "Korrektur"}
    )
    with (
        patch.object(module, "_entity", AsyncMock(return_value="entity")),
        patch.dict(
            sys.modules, {"telethon.tl": SimpleNamespace(types=SimpleNamespace())}
        ),
        patch("custom_components.chatassistant.messenger.base.time", return_value=NOW),
    ):
        [stored] = await module.async_get_messages("-100123", 40, None)
        assert stored.get("edit_until") == (None if unlimited else (NOW - 1) * 1000)
        client.get_messages.return_value = message
        if unlimited:
            await module.async_edit_message("-100123", "42", "Korrektur")
            client.edit_message.assert_awaited_once()
        else:
            with pytest.raises(MessageEditNotAllowed):
                await module.async_edit_message("-100123", "42", "Korrektur")
            client.edit_message.assert_not_awaited()


async def test_signal_message_edit(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    module = SignalModule(hass, hub, "http://example.org", "")
    module.status = STATUS_CONNECTED
    module.account = "+12025550101"
    contact = "+12025550102"
    chat_id = "n:12025550102"
    now_ms = NOW * 1000
    source = {"sourceNumber": contact, "timestamp": now_ms}
    await module._handle(
        {
            "envelope": {
                **source,
                "dataMessage": {"message": "Alter Text", "timestamp": now_ms},
            },
        }
    )
    with patch.object(hub, "emit", wraps=hub.emit) as dispatch:
        await module._handle(
            {
                "envelope": {
                    **source,
                    "timestamp": now_ms + 1000,
                    "editMessage": {
                        "targetSentTimestamp": now_ms,
                        "dataMessage": {
                            "message": "Neuer Text",
                            "timestamp": now_ms + 1000,
                        },
                    },
                },
            }
        )
        assert dispatch.call_args.args[0]["type"] == "edited"
    [message] = await module.async_get_messages(chat_id, 40, None)
    assert message["text"] == "Neuer Text"
    assert (await module.async_search(chat_id, "Neuer", 10))[0]["id"] == str(now_ms)
    assert not await module.async_search(chat_id, "Alter", 10)
    assert module._chats[chat_id]["unread"] == 1

    sent_ms = now_ms - 1000
    original = module._add_message(
        chat_id,
        "user",
        ts=sent_ms,
        text="Entwurf",
        out=True,
        author=None,
        sender="",
        attachments=[],
    )
    with (
        patch.object(
            module._client,
            "about",
            AsyncMock(
                side_effect=[
                    {"version": "0.81"},
                    {"version": "0.82"},
                ]
            ),
        ),
        patch.object(module._client, "request", new_callable=AsyncMock) as gateway,
        patch("custom_components.chatassistant.messenger.base.time", return_value=NOW),
    ):
        await module._refresh_edit_capability()
        assert "edit" not in module.capabilities
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, str(sent_ms), "Text")
        await module._refresh_edit_capability()
        assert "edit" in module.capabilities
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, str(now_ms), "Text")
        gateway.assert_not_awaited()
        gateway.return_value = [{"timestamp": str(now_ms + 1000)}]
        await module.async_edit_message(chat_id, str(sent_ms), "Erste Fassung")
        assert gateway.await_args.kwargs["json_body"]["edit_timestamp"] == sent_ms
        assert original["edit_count"] == 1

        await module._handle(
            {
                "envelope": {
                    "syncMessage": {
                        "sentMessage": {
                            "destinationNumber": contact,
                            "editMessage": {
                                "targetSentTimestamp": sent_ms,
                                "dataMessage": {
                                    "message": "Zweite Fassung",
                                    "timestamp": now_ms + 2000,
                                },
                            },
                        }
                    }
                }
            }
        )
        assert original["text"] == "Zweite Fassung"
        assert original["edit_count"] == 2
        original["edit_count"] = 10
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, str(sent_ms), "Text")
        original["edit_count"] = 2
        original["sort"] = now_ms - 24 * 60 * 60 * 1000
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, str(sent_ms), "Text")
        assert gateway.await_count == 1
    await module.async_stop()


async def test_signal_edits_reply_when_quoted_source_is_missing(
    hass: HomeAssistant,
) -> None:
    module = SignalModule(hass, MessengerHub(hass), "http://example.org", "")
    module.status = STATUS_CONNECTED
    module.account = "+12025550101"
    module.capabilities |= {"edit"}
    contact = "+12025550102"
    chat_id = "n:12025550102"
    stamp = NOW * 1000
    quote_text = "Ursprüngliches Zitat " * 12
    module._handle_sync(
        {
            "sentMessage": {
                "destinationNumber": contact,
                "message": "Antwort",
                "timestamp": stamp,
                "quote": {
                    "id": stamp - 1000,
                    "authorNumber": contact,
                    "text": quote_text,
                },
            }
        }
    )
    [original] = module._chats[chat_id]["messages"]
    assert module._message(original).edit_allowed
    with (
        patch.object(
            module._client,
            "request",
            AsyncMock(
                return_value=[{"timestamp": str(stamp + 1000)}],
            ),
        ) as gateway,
        patch("custom_components.chatassistant.messenger.base.time", return_value=NOW),
    ):
        await module.async_edit_message(chat_id, str(stamp), "Bearbeitete Antwort")
        request = gateway.await_args.kwargs["json_body"]
        assert request["quote_timestamp"] == stamp - 1000
        assert request["quote_author"] == contact
        assert request["quote_message"] == quote_text
        assert original["text"] == "Bearbeitete Antwort"
        assert original["reply"]["id"] == str(stamp - 1000)

        # Previously stored replies may have lost the author with the original.
        original.pop("edit_quote")
        assert not module._message(original).edit_allowed
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, str(stamp), "Weitere Änderung")
        gateway.assert_awaited_once()
    await module.async_stop()


async def test_discord_message_edit(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    module = DiscordModule(hass, hub, {"token": "test", "bot_id": "1"})
    module.status = STATUS_CONNECTED
    chat_id, message_id = "123456789012345", "123456789012346"
    module._add_channel({"id": chat_id, "type": 1, "recipients": [{"id": "2"}]})
    original = {
        "channel_id": chat_id,
        "id": message_id,
        "author": {"id": "2"},
        "content": "Alter Text",
    }
    module._dispatch("MESSAGE_CREATE", original)
    stamp = datetime.fromtimestamp(NOW, UTC).isoformat()
    with (
        patch.object(hub, "emit", wraps=hub.emit) as dispatch,
        patch.object(module._client, "request", new_callable=AsyncMock) as gateway,
    ):
        module._dispatch(
            "MESSAGE_UPDATE",
            {
                "channel_id": chat_id,
                "id": message_id,
                "content": "Neuer Text",
                "edited_timestamp": stamp,
            },
        )
        assert dispatch.call_args.args[0]["message_id"] == message_id
        assert module._channels[chat_id].unread == 1
        gateway.return_value = [original]  # A history response can be in flight.
        [message] = await module.async_get_messages(chat_id, 40, None)
        assert message["text"] == "Neuer Text"
        assert message["edited_at"] == stamp
        assert not await module.async_search(chat_id, "Alter", 10)
        assert (await module.async_search(chat_id, "Neuer", 10))[0]["id"] == message_id
        gateway.reset_mock()
        gateway.return_value = original
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, message_id, "Text")
        assert gateway.await_count == 1

        own = {**original, "id": "123456789012347", "author": {"id": "1"}}
        result = {**own, "edited_timestamp": stamp, "content": "Korrigiert"}
        gateway.side_effect = [own, result]
        await module.async_edit_message(chat_id, own["id"], "Korrigiert")
        assert gateway.await_args.args[0] == "PATCH"
        assert gateway.await_args.kwargs["json_body"] == {
            "content": "Korrigiert",
            "allowed_mentions": {"parse": []},
        }
        assert dispatch.call_args.args[0]["text"] == "Korrigiert"


async def test_matrix_message_edit(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    user, peer = "@self:example.org", "@peer:example.org"
    chat_id = "!room:example.org"
    module = MatrixModule(
        hass,
        hub,
        {
            "homeserver": "http://example.org",
            "access_token": "test",
            "user_id": user,
        },
    )
    module.status = STATUS_CONNECTED
    module._room(chat_id)
    original = {
        "event_id": "$original",
        "type": "m.room.message",
        "sender": peer,
        "origin_server_ts": NOW * 1000,
        "content": {"msgtype": "m.text", "body": "Alter Text"},
    }
    edit = {
        **original,
        "event_id": "$edit",
        "origin_server_ts": NOW * 1000 + 500,
        "content": {
            "msgtype": "m.text",
            "body": "* Neuer Text",
            "m.new_content": {"msgtype": "m.text", "body": "Neuer Text"},
            "m.relates_to": {"rel_type": "m.replace", "event_id": "$original"},
        },
    }
    module._apply_joined(chat_id, {"timeline": {"events": [original]}}, False, set())
    with (
        patch.object(hub, "emit", wraps=hub.emit) as dispatch,
        patch.object(module._client, "request", new_callable=AsyncMock) as gateway,
    ):
        module._apply_joined(
            chat_id,
            {
                "timeline": {
                    "events": [
                        {**edit, "sender": user},
                    ]
                }
            },
            True,
            set(),
        )
        dispatch.assert_not_called()
        module._apply_joined(chat_id, {"timeline": {"events": [edit]}}, True, set())
        event = dispatch.call_args.args[0]
        assert (event["type"], event["message_id"], event["text"]) == (
            "edited",
            "$original",
            "Neuer Text",
        )
        module._edits.clear()
        bundled = {**original, "unsigned": {"m.relations": {"m.replace": edit}}}
        gateway.return_value = {"chunk": [bundled]}
        [message] = await module.async_get_messages(chat_id, 40, None)
        assert message["text"] == "Neuer Text"
        assert message["edited_at"] == event["edited_at"]
        gateway.return_value = {
            "search_categories": {"room_events": {"results": [{"result": bundled}]}},
        }
        assert not await module.async_search(chat_id, "Alter", 10)
        gateway.return_value = {
            "search_categories": {"room_events": {"results": [{"result": edit}]}},
        }
        assert (await module.async_search(chat_id, "Neuer", 10))[0]["id"] == "$original"
        gateway.return_value = {"search_categories": {"room_events": {"results": []}}}
        assert (await module.async_search(chat_id, "Neuer", 10))[0]["id"] == "$original"

        gateway.return_value = original
        with pytest.raises(MessageEditNotAllowed):
            await module.async_edit_message(chat_id, "$original", "Text")
        own = {**original, "event_id": "$own", "sender": user}
        gateway.side_effect = [own, {"event_id": "$own-edit"}]
        await module.async_edit_message(chat_id, "$own", "Eigene Änderung")
        body = gateway.await_args.kwargs["json_body"]
        assert body["m.relates_to"] == {"rel_type": "m.replace", "event_id": "$own"}
        assert body["m.new_content"]["body"] == "Eigene Änderung"
        assert dispatch.call_args.args[0]["text"] == "Eigene Änderung"


def _matrix_edit_event(
    original: dict[str, Any], event_id: str, text: str, stamp: int
) -> dict[str, Any]:
    return {
        **original,
        "event_id": event_id,
        "origin_server_ts": stamp,
        "content": {
            "msgtype": "m.text",
            "body": f"* {text}",
            "m.new_content": {"msgtype": "m.text", "body": text},
            "m.relates_to": {"rel_type": "m.replace", "event_id": original["event_id"]},
        },
    }


async def test_matrix_live_edit_fetches_evicted_original_without_archive(
    hass: HomeAssistant,
) -> None:
    hub = MessengerHub(hass)
    module = MatrixModule(
        hass,
        hub,
        {
            "homeserver": "http://example.org",
            "access_token": "test",
            "user_id": "@self:example.org",
        },
    )
    module._since = "previous"
    room = "!room:example.org"
    original = {
        "event_id": "$evicted",
        "type": "m.room.message",
        "sender": "@peer:example.org",
        "origin_server_ts": NOW * 1000,
        "content": {"msgtype": "m.text", "body": "Original"},
    }
    edit = _matrix_edit_event(original, "$edit", "Live", NOW * 1000 + 500)

    async def gateway(_method: str, path: str, **_kwargs: Any) -> dict[str, Any]:
        if path.endswith("/sync"):
            module._stopping = True
            return {
                "next_batch": "next",
                "rooms": {
                    "join": {room: {"timeline": {"events": [edit]}}},
                },
            }
        assert path.endswith("/event/%24evicted")
        return {**original, "unsigned": {"m.relations": {"m.replace": edit}}}

    assert not hub.archive.enabled
    with (
        patch.object(
            module._client, "request", AsyncMock(side_effect=gateway)
        ) as request,
        patch.object(hub, "emit", wraps=hub.emit) as dispatch,
    ):
        await module._run()
    assert request.await_count == 2
    [update] = [
        call.args[0]
        for call in dispatch.call_args_list
        if call.args[0]["type"] == "edited"
    ]
    assert (update["message_id"], update["text"]) == ("$evicted", "Live")


async def test_matrix_redactions_restore_live_history_search_and_archive(
    hass: HomeAssistant,
    tmp_path: Any,
) -> None:
    hub = MessengerHub(hass)
    hub.archive.configure(True)
    hub.archive._path = tmp_path / "archive.sqlite3"
    module = MatrixModule(
        hass,
        hub,
        {
            "homeserver": "http://example.org",
            "access_token": "test",
            "user_id": "@self:example.org",
        },
    )
    module.status = STATUS_CONNECTED
    room = "!room:example.org"
    stamp = NOW * 1000
    original = {
        "event_id": "$original",
        "type": "m.room.message",
        "sender": "@peer:example.org",
        "origin_server_ts": stamp,
        "content": {"msgtype": "m.text", "body": "Erste Fassung"},
    }
    older = _matrix_edit_event(original, "$older", "Zweite Fassung", stamp + 1000)
    latest = _matrix_edit_event(original, "$latest", "Dritte Fassung", stamp + 2000)
    bundled_latest = {**original, "unsigned": {"m.relations": {"m.replace": latest}}}
    module._apply_joined(room, {"timeline": {"events": [bundled_latest]}}, False, set())
    archived = module._message(bundled_latest, room).to_dict()
    await hub.archive.async_record(archived)

    async def apply_redaction(
        event: dict[str, Any],
        rebuilt: dict[str, Any],
        expected: str,
    ) -> dict[str, Any]:
        sync = {"rooms": {"join": {room: {"timeline": {"events": [event]}}}}}
        with (
            patch.object(module._client, "request", AsyncMock(return_value=rebuilt)),
            patch.object(hub, "emit", wraps=hub.emit) as dispatch,
        ):
            await module._fetch_edit_targets(sync)
            module._apply_sync(sync, emit=True)
        [update] = [
            call.args[0]
            for call in dispatch.call_args_list
            if call.args[0]["type"] == "edited"
        ]
        assert update["text"] == expected
        await hass.async_block_till_done(wait_background_tasks=True)
        # In-flight pages and events can still contain the redacted version.
        await hub.archive.async_record(archived)
        await hub.archive.async_edit(
            "matrix", room, "$original", archived["text"], archived["edited_at"]
        )
        [saved] = await hub.archive.async_get_messages("matrix", room)
        assert saved["text"] == expected
        assert saved["edited_at"] == update["edited_at"]
        assert saved["edit_updated_at"] == update["edit_updated_at"]
        return update

    first_redaction = {
        "type": "m.room.redaction",
        "content": {"redacts": "$latest"},
        "origin_server_ts": stamp + 3000,
    }
    bundled_older = {**original, "unsigned": {"m.relations": {"m.replace": older}}}
    updated = await apply_redaction(first_redaction, bundled_older, "Zweite Fassung")
    assert updated["edited_at"] == module._message(bundled_older, room).edited_at
    assert updated["edited_at"] < updated["edit_updated_at"]
    assert module._message(bundled_latest, room).text == "Zweite Fassung"

    second_redaction = {
        "type": "m.room.redaction",
        "redacts": "$older",
        "origin_server_ts": stamp + 4000,
    }
    updated = await apply_redaction(second_redaction, original, "Erste Fassung")
    assert updated["edited_at"] is None
    assert not await hub.archive.async_search("Dritte")
    assert not await hub.archive.async_search("Zweite")
    assert (await hub.archive.async_search("Erste"))[0]["id"] == "$original"
    with patch.object(module._client, "request", AsyncMock()) as gateway:
        gateway.return_value = {"chunk": [bundled_latest, latest, older]}
        [history] = await module.async_get_messages(room, 40, None)
        assert history["text"] == "Erste Fassung"
        assert "edited_at" not in history
        gateway.return_value = {
            "search_categories": {
                "room_events": {
                    "results": [{"result": latest}, {"result": bundled_latest}],
                }
            }
        }
        assert not await module.async_search(room, "Dritte", 10)
        assert not await module.async_search(room, "Zweite", 10)
        gateway.return_value = {"search_categories": {"room_events": {"results": []}}}
        assert (await module.async_search(room, "Erste", 10))[0]["id"] == "$original"


async def test_edit_websocket_permissions(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    module = Mock(spec=WahaWhatsAppModule)
    module.key = "whatsapp"
    module.status = STATUS_CONNECTED
    hub.modules[module.key] = module
    _attach_runtime_data(hass, messenger_hub=hub)
    async_setup_messenger_websocket(hass)
    admin = await hass_ws_client(hass)
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    request = {
        "id": 1,
        "type": "chatassistant/messenger/edit",
        "module": module.key,
        "chat_id": "123@c.us",
        "message_id": "42",
        "text": "Korrektur",
    }
    await guest.send_json(request)
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"
    for ident, flags, chat in ((1, set(), "123@c.us"), (2, {"edit"}, "import_demo")):
        module.capabilities = frozenset(flags)
        await admin.send_json({**request, "id": ident, "chat_id": chat})
        assert (await admin.receive_json())["error"]["code"] == "messenger_error"
    module.async_edit_message.assert_not_awaited()
    await admin.send_json({**request, "id": 3})
    assert (await admin.receive_json())["success"]
    module.async_edit_message.assert_awaited_once_with("123@c.us", "42", "Korrektur")


async def test_archive_updates_edits_in_history_and_search(
    hass: HomeAssistant,
    tmp_path: Any,
) -> None:
    archive = MessengerHub(hass).archive
    archive._path = tmp_path / "archive.sqlite3"
    key = ("telegram", "123", "42")
    later = "2025-12-02T13:02:00+00:00"
    earlier = "2025-12-02T13:01:00+00:00"
    message = dict(zip(("module", "chat_id", "id"), key, strict=True))
    message.update(ts="2025-12-02T13:00:00+00:00", out=True, text="Alte Fassung")
    await archive.async_edit(*key, "Vorläufige Fassung", earlier)
    assert await archive.async_record(message) == 1
    await archive.async_edit(*key, "Neue Fassung", later)
    await archive.async_edit(*key, "Vorläufige Fassung", earlier)
    assert await archive.async_record(message) == 0
    [stored] = await archive.async_get_messages("telegram", "123")
    assert stored["text"] == "Neue Fassung"
    assert stored["edited_at"] == later
    assert not await archive.async_search("Alte")
    assert not await archive.async_search("Vorläufige")
    assert await archive.async_search("Neue") == [stored]


def test_message_model_to_dict() -> None:
    message = MessengerMessage(
        module="signal",
        chat_id="group",
        id="msg",
        text="Dateien",
        out=False,
        media=[
            MessageMedia(
                "document", {"name": "a.txt", "size": 1, "mime": "text/plain"}
            ),
            MessageMedia("photo"),
        ],
        forwarded=True,
        edited_at="2025-12-02T13:00:00+00:00",
        deleted=False,
        reactions={"👍": ["Kontakt"]},
        location={"latitude": 10.0, "longitude": 20.0},
    )
    assert message.to_dict() == {
        "module": "signal",
        "chat_id": "group",
        "id": "msg",
        "text": "Dateien",
        "out": False,
        "sender": "",
        "ts": None,
        "media": "document",
        "file": {"name": "a.txt", "size": 1, "mime": "text/plain"},
        "reply": None,
        "read": False,
        "sort": 0,
        "cursor": None,
        "anchor": None,
        "forwarded": True,
        "edited_at": "2025-12-02T13:00:00+00:00",
        "deleted": False,
        "reactions": {"👍": ["Kontakt"]},
        "location": {"latitude": 10.0, "longitude": 20.0},
    }


def test_signal_stored_message_to_dict(hass: HomeAssistant) -> None:
    module = SignalModule(hass, MessengerHub(hass), "http://example.org", "")
    stored = {
        "module": "signal",
        "chat_id": "g:test",
        "id": "1764680000000-contact",
        "text": "Datei",
        "ts": "2025-12-02T12:53:20+00:00",
        "out": False,
        "sender": "Kontakt",
        "media": "document",
        "read": False,
        "sort": NOW * 1000,
        "cursor": NOW * 1000,
        "author": "contact",
        "att": {"id": "attachment", "name": "a.txt", "size": 1, "type": "text/plain"},
        "expires": NOW + 60,
    }
    assert module._message(stored).to_dict() == {
        "module": "signal",
        "chat_id": "g:test",
        "id": "1764680000000-contact",
        "text": "Datei",
        "ts": "2025-12-02T12:53:20+00:00",
        "out": False,
        "sender": "Kontakt",
        "media": "document",
        "read": False,
        "sort": NOW * 1000,
        "cursor": NOW * 1000,
        "anchor": NOW * 1000 + 1,
        "reply": None,
        "file": {"name": "a.txt", "size": 1, "mime": "text/plain"},
    }


def test_whatsapp_send_ack_to_dict(hass: HomeAssistant) -> None:
    module = WahaWhatsAppModule(hass, MessengerHub(hass), "http://example.org", "", "default")
    assert module._sent({}, "123@c.us", "Hallo", None) == {
        "module": "whatsapp",
        "chat_id": "123@c.us",
        "id": None,
        "text": "Hallo",
        "out": True,
    }


def test_telegram_message_to_dict(hass: HomeAssistant) -> None:
    module = TelegramUserModule(hass, MessengerHub(hass), 1, "hash", "session")
    msg = SimpleNamespace(
        id=42,
        message="Info",
        date=datetime.fromtimestamp(NOW, UTC),
        action=None,
        out=True,
        media=None,
        document=None,
        web_preview=None,
        entities=[SimpleNamespace(offset=0, length=4, url="https://example.org")],
        reply_to=SimpleNamespace(reply_to_msg_id=41),
    )
    tl = SimpleNamespace(types=SimpleNamespace(MessageEntityTextUrl=SimpleNamespace))
    with patch.dict(sys.modules, {"telethon.tl": tl}):
        message = module._message(msg, "123")

    assert message.to_dict() == {
        "module": "telegram",
        "chat_id": "123",
        "id": 42,
        "text": "Info",
        "ts": "2025-12-02T12:53:20+00:00",
        "out": True,
        "sender": "",
        "media": None,
        "edit_allowed": True,
        "edit_until": (NOW + 48 * 60 * 60) * 1000,
        "delete_allowed": True,
        "link": None,
        "links": [{"offset": 0, "length": 4, "url": "https://example.org"}],
        "read": False,
        "sort": 42,
        "cursor": 42,
        "anchor": 43,
        "reply": {"id": 41, "text": "", "sender": ""},
        "file": None,
    }


async def test_whatsapp_reactions(hass: HomeAssistant) -> None:
    hub = Mock(spec=MessengerHub, is_deleted=Mock(return_value=False))
    module = WahaWhatsAppModule(hass, hub, "http://example.org", "", "default")
    module.status = STATUS_CONNECTED
    chat_id = "demo@g.us"
    message_id = f"true_{chat_id}_demo"
    payload = {
        "from": chat_id,
        "participant": "contact@c.us",
        "pushName": "Kontakt",
        "reaction": {"messageId": message_id, "text": "❤️"},
    }
    await module._handle_event({"event": "message.reaction", "payload": payload})
    state = module._message({"id": message_id}, chat_id).to_dict()
    assert state["reactions"] == {"❤️": ["Kontakt"]}
    assert state["reaction_counts"] == {"❤️": 1}
    assert hub.emit_reactions.call_args.args[1:3] == (chat_id, message_id)
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        await module.async_react(chat_id, message_id, "❤️", remove=False)
        gateway.assert_awaited_once_with(
            "PUT", "/api/reaction",
            json_body={"session": "default", "messageId": message_id, "reaction": "❤️"},
        )
        assert module._message({"id": message_id}, chat_id).to_dict()["own_reactions"] == [
            "❤️"
        ]
        await module.async_react(chat_id, message_id, "❤️", remove=True)
        assert gateway.call_args.kwargs["json_body"]["reaction"] == ""
    payload["reaction"]["text"] = ""
    await module._handle_event({"event": "message.reaction", "payload": payload})
    assert module._message({"id": message_id}, chat_id).to_dict()["reaction_counts"] == {}


@pytest.mark.parametrize("removed_during_fetch", [False, True])
async def test_whatsapp_noweb_reaction_history(
    hass: HomeAssistant, removed_during_fetch: bool
) -> None:
    hub = Mock(spec=MessengerHub, is_deleted=Mock(return_value=False))
    module = WahaWhatsAppModule(hass, hub, "http://example.org", "", "default")
    module.status = STATUS_CONNECTED
    chat_id = "demo@g.us"
    message_id = f"true_{chat_id}_demo"
    module._names["contact@c.us"] = "Kontakt"
    snapshot = {
        "id": message_id,
        "_data": {"reactions": [
            {"key": {"remoteJid": chat_id, "fromMe": True}, "text": "❤️"},
            {"key": {
                "remoteJid": chat_id, "participant": "contact@s.whatsapp.net",
                "fromMe": False,
            }, "text": "👍"},
        ]},
    }

    async def gateway(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        if removed_during_fetch:
            await module._handle_event({"event": "message.reaction", "payload": {
                "fromMe": True, "reaction": {"messageId": message_id, "text": ""},
            }})
        return [snapshot]

    with patch.object(module._client, "request", side_effect=gateway):
        [message] = await module.async_get_messages(chat_id, 10, None)
    assert message["reactions"] == {"👍": ["Kontakt"]}
    assert message["own_reactions"] == ([] if removed_during_fetch else ["❤️"])
    assert message["reaction_counts"] == (
        {"👍": 1} if removed_during_fetch else {"❤️": 1, "👍": 1}
    )
    await module._handle_event({"event": "message.reaction", "payload": {
        "participant": "contact@c.us",
        "reaction": {"messageId": message_id, "text": ""},
    }})
    assert hub.emit_reactions.call_args.args[3].names == {}


async def test_signal_reactions(hass: HomeAssistant) -> None:
    hub = Mock(spec=MessengerHub, is_deleted=Mock(return_value=False))
    account = "+12025550101"
    module = SignalModule(hass, hub, "http://example.org", account)
    module.status = STATUS_CONNECTED
    module.account = account
    chat_id = "g:64656d6f"
    group = {"groupId": "ZGVtbw=="}
    stamp = NOW * 1000
    message = module._add_message(
        chat_id, "group", ts=stamp, text="Nachricht", out=True,
        author=None, sender="", attachments=[],
    )
    reaction = {"emoji": "👍", "targetAuthorNumber": account, "targetSentTimestamp": stamp}
    await module._handle({
        "envelope": {
            "sourceUuid": "contact", "sourceName": "Kontakt",
            "dataMessage": {"groupInfo": group, "reaction": reaction},
        },
    })
    assert module._message(message).to_dict()["reactions"] == {"👍": ["Kontakt"]}
    hub.emit_reactions.assert_called_once()
    await module._handle({"envelope": {"syncMessage": {"sentMessage": {
        "groupInfo": group, "reaction": {**reaction, "emoji": "🙏"},
    }}}})
    assert module._message(message).to_dict()["own_reactions"] == ["🙏"]
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        await module.async_react(chat_id, message["id"], "👍", remove=False)
        assert gateway.call_args.args[0] == "POST"
        assert gateway.call_args.kwargs["json_body"] == {
            "recipient": "group.WkdWdGJ3PT0=",
            "reaction": "👍", "target_author": account, "timestamp": stamp,
        }
        assert module._message(message).to_dict()["reaction_counts"] == {"👍": 2}
        await module.async_react(chat_id, message["id"], "👍", remove=True)
        assert gateway.call_args.args[0] == "DELETE"
    assert module._message(message).to_dict()["own_reactions"] == []


async def test_signal_group_reaction_to_own_aci(hass: HomeAssistant) -> None:
    hub = Mock(spec=MessengerHub, is_deleted=Mock(return_value=False))
    number = "+12025550101"
    aci = "11111111-1111-4111-8111-111111111111"
    module = SignalModule(hass, hub, "http://example.org", number)
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        gateway.return_value = [
            "+12025550102", {"number": number, "aci": aci},
        ]
        module.account = await module._find_account()
        gateway.assert_awaited_once_with("GET", "/v1/accounts", timeout=10)
    assert module.account == number
    chat_id = "g:64656d6f"
    stamp = NOW * 1000
    message = module._add_message(
        chat_id, "group", ts=stamp, text="Nachricht", out=True,
        author=None, sender="", attachments=[],
    )
    await module._handle({"envelope": {
        "sourceUuid": "contact", "sourceName": "Kontakt", "dataMessage": {
            "groupInfo": {"groupId": "ZGVtbw=="},
            "reaction": {
                "emoji": "👍", "targetAuthorUuid": aci, "targetSentTimestamp": stamp,
            },
        },
    }})
    assert module._message(message).to_dict()["reactions"] == {"👍": ["Kontakt"]}
    hub.emit_reactions.assert_called_once()


async def test_telegram_reactions(hass: HomeAssistant) -> None:
    hub = Mock(spec=MessengerHub, is_deleted=Mock(return_value=False))
    module = TelegramUserModule(hass, hub, 1, "hash", "session")
    module.status = STATUS_CONNECTED
    own = SimpleNamespace(emoticon="❤")
    other = SimpleNamespace(emoticon="😂")
    state = SimpleNamespace(
        results=[
            SimpleNamespace(reaction=own, count=2, chosen_order=0),
            SimpleNamespace(reaction=other, count=1, chosen_order=1),
        ],
        recent_reactions=[SimpleNamespace(reaction=own, peer_id=44, my=False)],
    )
    utils = SimpleNamespace(get_peer_id=lambda peer: peer, get_display_name=lambda e: e.name)
    send = Mock(side_effect=SimpleNamespace)
    types = SimpleNamespace(ReactionEmoji=SimpleNamespace, UpdateMessageReactions=SimpleNamespace)
    telegram = SimpleNamespace(
        types=types, functions=SimpleNamespace(messages=SimpleNamespace(SendReactionRequest=send))
    )
    client = AsyncMock(return_value=SimpleNamespace(updates=[]))
    client.get_input_entity.return_value = "peer"
    client.get_messages.return_value = SimpleNamespace(reactions=state)
    module._client = client
    with patch.dict(sys.modules, {"telethon": SimpleNamespace(utils=utils), "telethon.tl": telegram}):
        await module._on_reactions(SimpleNamespace(
            peer=123, msg_id=42, reactions=state, _entities={44: SimpleNamespace(name="Kontakt")},
        ))
        snapshot = hub.emit_reactions.call_args.args[3].to_dict()
        assert snapshot["reactions"] == {"❤️": ["Kontakt"]}
        assert snapshot["reaction_counts"] == {"❤️": 2, "😂": 1}
        await module.async_react("123", "42", "❤️", remove=False)
        assert send.call_args.kwargs["reaction"][0].emoticon == "❤"
        await module.async_react("123", "42", "❤️", remove=True)
        assert send.call_args.kwargs["reaction"] == [other]


async def test_telegram_reaction_poll_without_push(hass: HomeAssistant) -> None:
    class ReactionUpdate(SimpleNamespace):
        """A mocked MTProto message reaction update."""

    hub = Mock(spec=MessengerHub, is_deleted=Mock(return_value=False))
    module = TelegramUserModule(hass, hub, 1, "hash", "session")
    module.status = STATUS_CONNECTED
    emoji = SimpleNamespace(emoticon="❤")
    state = SimpleNamespace(
        results=[SimpleNamespace(reaction=emoji, count=3, chosen_order=None)],
        recent_reactions=[SimpleNamespace(reaction=emoji, peer_id=44, my=False)],
    )
    utils = SimpleNamespace(
        get_peer_id=lambda peer: getattr(peer, "id", peer),
        get_display_name=lambda entity: entity.name,
    )
    request = Mock(side_effect=SimpleNamespace)
    telegram = SimpleNamespace(
        types=SimpleNamespace(UpdateMessageReactions=ReactionUpdate),
        functions=SimpleNamespace(
            messages=SimpleNamespace(GetMessagesReactionsRequest=request)
        ),
    )
    client = AsyncMock(return_value=SimpleNamespace(
        users=[SimpleNamespace(id=44, name="Kontakt")], chats=[],
        updates=[
            ReactionUpdate(peer=123, msg_id=42, reactions=state),
            ReactionUpdate(peer=123, msg_id=43, reactions=None),
            ReactionUpdate(peer=456, msg_id=42, reactions=None),
            ReactionUpdate(peer=123, msg_id=99, reactions=None),
        ],
    ))
    client.get_input_entity.return_value = "peer"
    module._client = client
    with patch.dict(
        sys.modules, {"telethon": SimpleNamespace(utils=utils), "telethon.tl": telegram}
    ):
        updates = await module.async_poll_reactions("123", [42, 43, 42, 45])
    request.assert_called_once_with(peer="peer", id=[42, 43, 45])
    assert set(updates) == {42, 43, 45}
    assert updates[42].counts == {"❤️": 3}
    assert updates[42].names == {"❤️": ["Kontakt"]}
    assert updates[43].counts == {}
    assert updates[45].counts == {}
    hub.emit_reactions.assert_not_called()


async def test_discord_reactions(hass: HomeAssistant) -> None:
    hub = Mock(spec=MessengerHub, is_deleted=Mock(return_value=False))
    module = DiscordModule(hass, hub, {"token": "token", "bot_id": "bot"})
    module.status = STATUS_CONNECTED
    chat_id, message_id = "111111111111111111", "222222222222222222"
    module._add_channel({"type": 0, "id": chat_id, "name": "demo"})
    data = {"id": message_id, "reactions": [
        {"emoji": {"name": "❤", "id": None}, "count": 2, "me": True},
    ]}
    state = module._message(data, chat_id).to_dict()
    assert state["reaction_counts"] == {"❤️": 2}
    assert state["own_reactions"] == ["❤️"]
    module._dispatch("MESSAGE_REACTION_ADD", {"channel_id": chat_id, "message_id": message_id})
    hub.emit_reactions.assert_called_once_with("discord", chat_id, message_id)
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        gateway.side_effect = [data, [{"id": "bot"}, {"id": "other", "username": "Kontakt"}], None, None]
        details = await module.async_reaction_details(chat_id, message_id, "❤️")
        assert details.names == {"❤️": ["Kontakt"]}
        assert gateway.call_args.args[1].endswith("/reactions/%E2%9D%A4")
        await module.async_react(chat_id, message_id, "👍", remove=False)
        assert gateway.call_args.args[0] == "PUT"
        await module.async_react(chat_id, message_id, "👍", remove=True)
        assert gateway.call_args.args[0] == "DELETE"
        assert gateway.call_args.args[1].endswith("/reactions/%F0%9F%91%8D/@me")


async def test_discord_reaction_senders_paginate_each_type(hass: HomeAssistant) -> None:
    bot_id = "100000000000000001"
    module = DiscordModule(
        hass, Mock(spec=MessengerHub), {"token": "token", "bot_id": bot_id}
    )
    module.status = STATUS_CONNECTED
    chat_id, message_id = "111111111111111111", "222222222222222222"
    module._add_channel({"type": 0, "id": chat_id, "name": "demo"})
    data = {"id": message_id, "reactions": [
        {"emoji": {"name": "👍"}, "count": 202, "me": True,
         "count_details": {"normal": 101, "burst": 101}},
    ]}
    normal = [
        {"id": str(100000000000000001 + index), "username": f"Normal {index}"}
        for index in range(101)
    ]
    burst = [
        {"id": str(200000000000000001 + index), "username": f"Burst {index}"}
        for index in range(101)
    ]
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        gateway.side_effect = [
            data, normal[:100], normal[100:], burst[:100], burst[100:],
        ]
        details = await module.async_reaction_details(chat_id, message_id, "👍")
    assert details.mine == ["👍"]
    assert details.names["👍"] == [user["username"] for user in normal[1:] + burst]
    pages = [call.kwargs["params"] for call in gateway.call_args_list[1:]]
    assert pages == [
        {"limit": 100, "type": 0},
        {"limit": 100, "type": 0, "after": normal[99]["id"]},
        {"limit": 100, "type": 1},
        {"limit": 100, "type": 1, "after": burst[99]["id"]},
    ]


async def test_matrix_reactions(hass: HomeAssistant) -> None:
    hub = Mock(spec=MessengerHub, is_deleted=Mock(return_value=False))
    own, other = "@me:example.org", "@other:example.org"
    module = MatrixModule(hass, hub, {
        "homeserver": "http://example.org", "access_token": "token", "user_id": own,
    })
    module.status = STATUS_CONNECTED
    chat_id, message_id = "!demo:example.org", "$message"
    event = {
        "type": "m.room.message", "event_id": message_id, "sender": other,
        "content": {"msgtype": "m.text", "body": "Nachricht"},
    }
    relation = {"rel_type": "m.annotation", "event_id": message_id, "key": "👍"}
    reaction = {
        "type": "m.reaction", "event_id": "$reaction", "sender": other,
        "content": {"m.relates_to": relation},
    }
    module._apply_joined(chat_id, {"timeline": {"events": [event, reaction]}}, True, set())
    assert hub.emit.call_count == 1
    assert hub.emit_reactions.call_args.args[3].names == {"👍": ["other"]}
    redaction = {"type": "m.room.redaction", "content": {"redacts": "$reaction"}}
    module._apply_joined(chat_id, {"timeline": {"events": [redaction]}}, True, set())
    assert hub.emit_reactions.call_args.args[3].counts == {}
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        gateway.return_value = {"event_id": "$own"}
        await module.async_react(chat_id, message_id, "👍", remove=False)
        assert gateway.call_args.kwargs["json_body"] == {"m.relates_to": relation}
        assert hub.emit_reactions.call_args.args[3].mine == ["👍"]
        gateway.side_effect = [{"chunk": []}, {"event_id": "$redacted"}]
        await module.async_react(chat_id, message_id, "👍", remove=True)
        assert "/redact/%24own/" in gateway.call_args.args[1]
        assert hub.emit_reactions.call_args.args[3].counts == {}


async def test_matrix_context_uses_later_reactions(hass: HomeAssistant) -> None:
    module = MatrixModule(hass, MessengerHub(hass), {
        "homeserver": "http://example.org",
        "access_token": "token",
        "user_id": "@me:example.org",
    })
    module.status = STATUS_CONNECTED
    room, message_id = "!demo:example.org", "$old"
    module._room(room)
    target = {
        "type": "m.room.message",
        "event_id": message_id,
        "sender": "@other:example.org",
        "content": {"msgtype": "m.text", "body": "Alter Suchtreffer"},
    }
    annotation = {
        "type": "m.reaction", "event_id": "$keep", "sender": "@other:example.org",
        "content": {"m.relates_to": {
            "rel_type": "m.annotation", "event_id": message_id, "key": "👍",
        }},
    }
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        gateway.return_value = {
            "event": target, "start": "cursor", "events_after": [
                annotation,
                {**annotation, "event_id": "$removed", "sender": "@me:example.org"},
                {"type": "m.room.redaction", "content": {"redacts": "$removed"}},
                {**target, "event_id": "$new"},
            ],
        }
        [message] = await module.async_get_messages(room, 10, f"ev:{message_id}")
    assert gateway.call_args.args[1].endswith("/context/%24old")
    assert message["id"] == message_id
    assert message["reactions"] == {"👍": ["other"]}
    assert message["reaction_counts"] == {"👍": 1}
    assert message["own_reactions"] == []


async def test_react_with_any_emoji(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Free emoji only where the messenger takes them, and never plain text."""
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    module = Mock(spec=WahaWhatsAppModule)
    module.key = "whatsapp"
    hub.modules["whatsapp"] = module
    _attach_runtime_data(hass, messenger_hub=hub)
    async_setup_messenger_websocket(hass)
    client = await hass_ws_client(hass)

    async def react(emoji: str) -> bool:
        await client.send_json_auto_id({
            "type": "chatassistant/messenger/react", "module": "whatsapp",
            "chat_id": "example@c.us", "message_id": "demo", "emoji": emoji,
        })
        return bool((await client.receive_json())["success"])

    module.capabilities = frozenset({"reactions"})
    assert await react("👍")
    assert not await react("🦊")
    module.capabilities = frozenset({"any_reaction", "reactions"})
    for emoji in ("🦊", "👍🏽", "👩‍🚀", "🇩🇪", "❤️"):
        assert await react(emoji), emoji
    for text in ("a", "1", "🦊 ok", "party:42", "🦊" * 17, "\u200d"):
        assert not await react(text), text
    assert module.async_react.await_count == 6


async def test_react_websocket_permissions(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    module = Mock(spec=WahaWhatsAppModule)
    module.capabilities = frozenset({"reactions"})
    module.key = "whatsapp"
    hub.modules["whatsapp"] = module
    _attach_runtime_data(hass, messenger_hub=hub)
    async_setup_messenger_websocket(hass)
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    admin = await hass_ws_client(hass)
    request = {
        "id": 1, "type": "chatassistant/messenger/react", "module": "whatsapp",
        "chat_id": "example@c.us", "message_id": "demo", "emoji": "👍",
    }
    await guest.send_json(request)
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"
    module.async_react.assert_not_awaited()
    await admin.send_json(request)
    assert (await admin.receive_json())["success"]
    module.async_react.assert_awaited_once_with("example@c.us", "demo", "👍", remove=False)
    module.capabilities = frozenset()
    await admin.send_json({**request, "id": 2})
    assert (await admin.receive_json())["error"]["code"] == "messenger_error"
    module.async_react.assert_awaited_once()


@pytest.mark.parametrize(
    ("module_type", "command", "arguments", "method"),
    [
        (DiscordModule, "reaction_details", {"message_id": "42", "emoji": "👍"},
         "async_reaction_details"),
        (
            TelegramUserModule, "poll_reactions", {"message_ids": [42]},
            "async_poll_reactions",
        ),
    ],
)
async def test_reaction_reads_require_admin(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str,
    module_type: type[MessengerModule], command: str, arguments: dict[str, Any],
    method: str,
) -> None:
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    module = Mock(spec=module_type)
    module.capabilities = frozenset({"reactions"})
    hub.modules[module_type.key] = module
    _attach_runtime_data(hass, messenger_hub=hub)
    async_setup_messenger_websocket(hass)
    gateway = getattr(module, method)
    state = ReactionState(counts={"👍": 2})
    gateway.return_value = state if module_type is DiscordModule else {42: state}
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    admin = await hass_ws_client(hass)
    request = {
        "id": 1,
        "type": f"chatassistant/messenger/{command}",
        "module": module_type.key,
        "chat_id": "123",
        **arguments,
    }
    await guest.send_json(request)
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"
    gateway.assert_not_awaited()
    await admin.send_json(request)
    response = await admin.receive_json()
    assert response["success"]
    snapshot = state.to_dict()
    expected = snapshot if module_type is DiscordModule else {"42": snapshot}
    assert response["result"] == expected
    gateway.assert_awaited_once_with("123", *arguments.values())


def _activity(hub: MessengerHub, module: str, chat_id: str) -> dict[str, Any]:
    chat = {"module": module, "id": chat_id, "kind": "user"}
    hub.enrich_chat_activity(chat)
    return chat


async def test_typing_expiry_and_concurrent_actors(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    with patch(
        "custom_components.chatassistant.messenger.monotonic", return_value=NOW
    ) as clock:
        hub.emit_typing("signal", "group", {"one": True, "two": True})
        hub.emit_typing("signal", "group", {"one": False})
        assert _activity(hub, "signal", "group")["typing_remaining_ms"] == 8000
        assert "typing_remaining_ms" not in _activity(hub, "matrix", "group")
        clock.return_value += 6
        hub.emit_typing("signal", "group", {"three": True})
        clock.return_value += 3
        hub.emit_typing("signal", "group", {"three": False})
        assert "typing_remaining_ms" not in _activity(hub, "signal", "group")
        hub.emit_typing("signal", "group", {"one": True})
        clock.return_value += 8
        assert "typing_remaining_ms" not in _activity(hub, "signal", "group")


async def test_typing_heartbeats_coalesce_per_chat(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    typing_field = "typing_remaining_ms"
    with (
        patch.object(hub, "emit", wraps=hub.emit) as dispatch,
        patch("custom_components.chatassistant.messenger.TYPING_UPDATE_INTERVAL", 0.05),
        patch(
            "custom_components.chatassistant.messenger.monotonic", return_value=10
        ) as clock,
    ):
        hub.emit_typing("telegram", "one", {"contact": True}, timeout=6)
        assert dispatch.call_args.args[0][typing_field] == 6000
        for _ in range(50):
            clock.return_value += 0.0005
            hub.emit_typing("telegram", "one", {"contact": True}, timeout=6)
        dispatch.assert_called_once()
        hub.emit_typing("telegram", "two", {"contact": True}, timeout=6)
        assert dispatch.call_count == 2  # A separate chat starts immediately.
        clock.return_value = 10.05
        await _wait(lambda: dispatch.call_count >= 3, "coalesced typing heartbeat")
        latest = dispatch.call_args.args[0]
        assert latest["chat_id"] == "one"
        assert 5950 < latest[typing_field] <= 6000

        clock.return_value += 0.01
        hub.emit_typing("telegram", "one", {"contact": True}, timeout=6)
        assert dispatch.call_count == 3
        hub.emit_typing("telegram", "one", {"contact": False})
        assert dispatch.call_count == 4
        assert dispatch.call_args.args[0][typing_field] == 0
        await asyncio.sleep(0.06)
        assert dispatch.call_count == 4
    await hub.async_stop()


async def test_typing_requires_admin_and_opt_in(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
) -> None:
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    await hub.async_start({})
    module = Mock(spec=WahaWhatsAppModule)
    module.key = "whatsapp"
    module.status = STATUS_CONNECTED
    module.capabilities = frozenset({"typing"})
    hub.modules[module.key] = module
    _attach_runtime_data(hass, messenger_hub=hub)
    async_setup_messenger_websocket(hass)
    admin = await hass_ws_client(hass)
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    request = {
        "id": 1,
        "type": "chatassistant/messenger/typing",
        "module": module.key,
        "chat_id": "example@c.us",
    }
    await guest.send_json({"id": 1, "type": "chatassistant/messenger/subscribe"})
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"
    await admin.send_json(request)
    assert (await admin.receive_json())["result"] == {"sent": False}
    module.async_send_typing.assert_not_awaited()

    await hub.async_stop()
    await hub.async_start({"messenger_send_typing": True})
    hub.modules[module.key] = module
    await guest.send_json({**request, "id": 2})
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"
    module.async_send_typing.assert_not_awaited()
    with patch(
        "custom_components.chatassistant.messenger.monotonic", return_value=100
    ) as clock:
        await admin.send_json({**request, "id": 2})
        assert (await admin.receive_json())["result"] == {"sent": True}
        await admin.send_json({**request, "id": 3})
        assert (await admin.receive_json())["result"] == {"sent": False}
        module.async_send_typing.assert_awaited_once_with(request["chat_id"])
        clock.return_value += 4
        await admin.send_json({**request, "id": 4})
        assert (await admin.receive_json())["result"] == {"sent": True}
        module.capabilities = frozenset()
        clock.return_value += 4
        await admin.send_json({**request, "id": 5})
        assert (await admin.receive_json())["result"] == {"sent": False}
    assert module.async_send_typing.await_count == 2


async def test_waha_typing_and_presence(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    module = WahaWhatsAppModule(hass, hub, "http://example.org", "", "default")
    module.status = STATUS_CONNECTED
    chat = "contact@lid"
    module._listed.add(chat)
    payload = {
        "id": chat,
        "presences": [{"participant": chat, "lastKnownPresence": "online"}],
    }
    event = {"event": "presence.update", "session": "default", "payload": payload}
    await module._handle_event(event)
    assert (
        _activity(hub, module.key, chat)["presence"]
        == MessengerPresence(True).to_dict()
    )
    payload["presences"][0]["lastKnownPresence"] = "typing"
    await module._handle_event(event)
    assert "typing_remaining_ms" in _activity(hub, module.key, chat)
    payload["presences"][0].update(lastKnownPresence="offline", lastSeen=NOW)
    await module._handle_event(event)
    snapshot = _activity(hub, module.key, chat)
    assert "typing_remaining_ms" not in snapshot
    assert (
        snapshot["presence"]
        == MessengerPresence(
            False, datetime.fromtimestamp(NOW, UTC).isoformat()
        ).to_dict()
    )
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        await module.async_send_typing(chat)
        gateway.assert_awaited_once_with(
            "POST",
            "/api/default/presence",
            json_body={"chatId": chat, "presence": "typing"},
        )


async def test_signal_typing(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    module = SignalModule(hass, hub, "http://example.org", "")
    module.status = STATUS_CONNECTED
    module.account = "+12025550101"
    typing = {"action": "STARTED", "groupId": "ZGVtbw=="}
    envelope = {"sourceUuid": "contact", "typingMessage": typing}
    await module._handle({"envelope": envelope})
    chat = "g:64656d6f"
    assert "typing_remaining_ms" in _activity(hub, module.key, chat)
    typing["action"] = "STOPPED"
    await module._handle({"envelope": envelope})
    assert "typing_remaining_ms" not in _activity(hub, module.key, chat)
    await module._handle(
        {
            "envelope": {
                **envelope,
                "sourceNumber": module.account,
                "typingMessage": {**typing, "action": "STARTED"},
            }
        }
    )
    assert "typing_remaining_ms" not in _activity(hub, module.key, chat)
    assert module._chats == {}
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        await module.async_send_typing("n:12025550102")
        gateway.assert_awaited_once_with(
            "PUT",
            "/v1/typing-indicator/+12025550101",
            json_body={"recipient": "+12025550102"},
        )


async def test_telegram_typing_and_presence(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    module = TelegramUserModule(hass, hub, 1, "hash", "session")
    module.status = STATUS_CONNECTED
    module._user_id = 1
    client = AsyncMock()
    client.get_input_entity.return_value = "peer"
    module._client = client
    contexts = (
        "UpdateUserStatus",
        "UserStatusOnline",
        "UserStatusOffline",
        "User",
        "UpdateUserTyping",
        "UpdateChatUserTyping",
        "UpdateChannelUserTyping",
        "SendMessageTypingAction",
    )
    types = SimpleNamespace(
        **{name: type(name, (SimpleNamespace,), {}) for name in contexts}
    )
    types.PeerChat = lambda chat: -chat
    utils = SimpleNamespace(get_peer_id=lambda peer: peer)
    send = Mock(side_effect=SimpleNamespace)
    tl = SimpleNamespace(
        types=types,
        functions=SimpleNamespace(messages=SimpleNamespace(SetTypingRequest=send)),
    )
    with patch.dict(
        sys.modules, {"telethon": SimpleNamespace(utils=utils), "telethon.tl": tl}
    ):
        started = types.SendMessageTypingAction()
        await module._on_activity(
            types.UpdateChatUserTyping(chat_id=8, from_id=2, action=started)
        )
        assert "typing_remaining_ms" in _activity(hub, module.key, "-8")
        await module._on_activity(types.UpdateUserTyping(user_id=1, action=started))
        assert "typing_remaining_ms" not in _activity(hub, module.key, "1")
        await module._on_activity(
            types.UpdateUserStatus(
                user_id=2, status=types.UserStatusOnline(
                    expires=datetime.now(UTC) + timedelta(seconds=30),
                ),
            )
        )
        assert _activity(hub, module.key, "2")["presence"]["online"]
        stamp = datetime.fromtimestamp(NOW, UTC)
        await module._on_activity(
            types.UpdateUserStatus(
                user_id=2,
                status=types.UserStatusOffline(was_online=stamp),
            )
        )
        assert (
            _activity(hub, module.key, "2")["presence"]["last_seen"]
            == stamp.isoformat()
        )
        await module._on_activity(types.UpdateUserStatus(user_id=2, status=None))
        assert _activity(hub, module.key, "2")["presence"] is None
        await module.async_send_typing("2")
        assert send.call_args.kwargs["peer"] == "peer"
        assert isinstance(
            send.call_args.kwargs["action"], types.SendMessageTypingAction
        )
        client.assert_awaited_once()


async def test_telegram_presence_expires_and_reconciles_dialogs(
    hass: HomeAssistant,
) -> None:
    hub = MessengerHub(hass)
    module = TelegramUserModule(hass, hub, 1, "hash", "session")
    module.status = STATUS_CONNECTED
    module._client = Mock()
    types = SimpleNamespace(
        **{
            name: type(name, (SimpleNamespace,), {})
            for name in (
                "UpdateUserStatus",
                "UserStatusOnline",
                "UserStatusOffline",
                "User",
            )
        }
    )
    stamp = datetime.fromtimestamp(NOW, UTC)
    offline = types.UserStatusOffline(was_online=stamp)
    dialog = SimpleNamespace(
        id=2,
        entity=types.User(bot=False, status=offline),
        message=None,
        date=None,
        name="Kontakt",
        unread_count=0,
        pinned=False,
        dialog=SimpleNamespace(read_outbox_max_id=0, notify_settings=None),
    )

    async def push_online(seconds: float) -> None:
        await module._on_activity(
            types.UpdateUserStatus(
                user_id=2,
                status=types.UserStatusOnline(
                    expires=stamp + timedelta(seconds=seconds)
                ),
            )
        )

    async def dialogs(*, limit: int) -> AsyncIterator[SimpleNamespace]:
        yield dialog

    async def dialogs_with_newer_event(*, limit: int) -> AsyncIterator[SimpleNamespace]:
        await push_online(30)
        yield dialog

    with (
        patch.dict(
            sys.modules,
            {
                "telethon": SimpleNamespace(utils=SimpleNamespace()),
                "telethon.tl": SimpleNamespace(types=types),
            },
        ),
        patch("custom_components.chatassistant.messenger.time", return_value=NOW),
        patch.object(hub, "emit", wraps=hub.emit) as dispatch,
    ):
        await push_online(0.03)
        assert _activity(hub, module.key, "2")["presence"]["online"]
        await _wait(lambda: dispatch.call_count == 2, "expiry presence event")
        assert dispatch.call_args.args[0]["presence"] is None
        assert _activity(hub, module.key, "2")["presence"] is None

        await push_online(30)
        module._client.iter_dialogs.side_effect = dialogs
        # A fresh snapshot replaces an earlier push and cancels its expiry.
        [chat] = await module.async_list_chats(10)
        hub.enrich_chat_activity(chat)
        assert chat["presence"] == {"online": False, "last_seen": stamp.isoformat()}

        module._client.iter_dialogs.side_effect = dialogs_with_newer_event
        [chat] = await module.async_list_chats(10)
        hub.enrich_chat_activity(chat)
        assert chat["presence"]["online"]

        with patch("custom_components.chatassistant.messenger.ACTIVITY_CACHE", 1):
            dispatch.reset_mock()
            hub.emit_presence(module.key, "3", MessengerPresence(True))
            assert dispatch.call_args_list[0].args[0] == {
                "type": "presence", "module": module.key, "chat_id": "2",
                "presence": None,
            }
    await hub.async_stop()


async def test_discord_typing_and_presence(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    module = DiscordModule(hass, hub, {"token": "test", "bot_id": "1"})
    module.status = STATUS_CONNECTED
    chat = "123456789012345"
    module._add_channel({"id": chat, "type": 1, "recipients": [{"id": "2"}]})
    module._dispatch("TYPING_START", {"channel_id": chat, "user_id": "1"})
    assert "typing_remaining_ms" not in _activity(hub, module.key, chat)
    module._dispatch("TYPING_START", {"channel_id": chat, "user_id": "2"})
    assert "typing_remaining_ms" in _activity(hub, module.key, chat)
    module._dispatch(
        "PRESENCE_UPDATE", {"guild_id": "3", "user": {"id": "2"}, "status": "online"}
    )
    assert _activity(hub, module.key, chat)["presence"]["online"]
    module._dispatch(
        "PRESENCE_UPDATE", {"guild_id": "4", "user": {"id": "2"}, "status": "online"}
    )
    module._dispatch("GUILD_DELETE", {"id": "4"})
    assert _activity(hub, module.key, chat)["presence"]["online"]
    [snapshot] = await module.async_list_chats(10)
    assert snapshot["presence"]["online"]
    module._dispatch("GUILD_DELETE", {"id": "3"})
    assert _activity(hub, module.key, chat)["presence"] is None
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        await module.async_send_typing(chat)
        gateway.assert_awaited_once_with("POST", f"/channels/{chat}/typing")


async def test_discord_connects_without_privileged_presence(
    hass: HomeAssistant,
) -> None:
    module = DiscordModule(hass, MessengerHub(hass), {"token": "test"})
    assert module._hello_answer()["d"]["intents"] & PRESENCE_INTENT
    gateway = MagicMock(close_code=4014)
    assert await module._session(gateway) is None
    assert not module._hello_answer()["d"]["intents"] & PRESENCE_INTENT
    assert await module._session(gateway) == "intents_disallowed"


async def test_matrix_typing_and_presence(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    user, peer = "@self:example.org", "@peer:example.org"
    room = "!direct:example.org"
    module = MatrixModule(
        hass,
        hub,
        {
            "homeserver": "http://example.org",
            "access_token": "test",
            "user_id": user,
        },
    )
    module.status = STATUS_CONNECTED
    typing = {"type": "m.typing", "content": {"user_ids": [user, peer]}}
    module._apply_sync(
        {
            "rooms": {
                "join": {
                    room: {
                        "summary": {"m.heroes": [peer], "m.joined_member_count": 2},
                        "ephemeral": {"events": [typing]},
                    }
                }
            },
            "presence": {
                "events": [
                    {
                        "type": "m.presence",
                        "sender": peer,
                        "content": {"presence": "offline", "last_active_ago": 3600000},
                    }
                ]
            },
        },
        emit=False,
    )
    snapshot = _activity(hub, module.key, room)
    assert "typing_remaining_ms" in snapshot
    assert not snapshot["presence"]["online"]
    assert snapshot["presence"]["last_seen"]
    typing["content"]["user_ids"] = [user]
    module._apply_sync(
        {
            "rooms": {
                "join": {
                    room: {
                        "ephemeral": {"events": [typing]},
                    }
                }
            }
        },
        emit=True,
    )
    assert "typing_remaining_ms" not in _activity(hub, module.key, room)
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        await module.async_send_typing(room)
        gateway.assert_awaited_once_with(
            "PUT",
            "/_matrix/client/v3/rooms/%21direct%3Aexample.org"
            "/typing/%40self%3Aexample.org",
            json_body={"typing": True, "timeout": 8000},
        )


async def test_matrix_presence_survives_incremental_reconnect(
    hass: HomeAssistant,
) -> None:
    hub = MessengerHub(hass)
    room, peer = "!direct:example.org", "@peer:example.org"
    module = MatrixModule(
        hass,
        hub,
        {
            "homeserver": "http://example.org",
            "access_token": "test",
            "user_id": "@self:example.org",
        },
    )
    initial = {
        "next_batch": "initial",
        "rooms": {
            "join": {
                room: {
                    "summary": {"m.heroes": [peer], "m.joined_member_count": 2},
                }
            }
        },
        "presence": {
            "events": [
                {
                    "type": "m.presence",
                    "sender": peer,
                    "content": {"presence": "online"},
                }
            ]
        },
    }
    calls = []

    async def sync(
        method: str,
        path: str,
        *,
        params: dict[str, Any],
        timeout: float,
    ) -> dict[str, Any]:
        calls.append(params)
        if len(calls) == 1:
            return initial
        if len(calls) == 2:
            assert _activity(hub, module.key, room)["presence"]["online"]
            raise TimeoutError
        assert module.status == STATUS_STARTING
        assert "presence" not in _activity(hub, module.key, room)
        assert params["since"] == "initial"
        module._stopping = True
        return {"next_batch": "resumed"}

    with patch.object(module._client, "request", side_effect=sync):
        await module._run()
    assert len(calls) == 3
    [chat] = await module.async_list_chats(10)
    hub.enrich_chat_activity(chat)
    assert chat["presence"] == {"online": True, "last_seen": None}


def _waha_app(log: list[Any], sockets: list[web.WebSocketResponse]) -> web.Application:
    async def session(request: web.Request) -> web.Response:
        return web.json_response({"name": "default", "status": "WORKING"})

    async def overview(request: web.Request) -> web.Response:
        return web.json_response(
            [
                {
                    "id": "4915112345678@c.us",
                    "name": "Oma",
                    "_chat": {"unreadCount": 2},
                    "lastMessage": {"body": "Kommst du?", "timestamp": NOW, "fromMe": False},
                },
                {"id": "status@broadcast", "name": "Status"},
            ]
        )

    async def messages(request: web.Request) -> web.Response:
        return web.json_response(
            [
                {"id": "m2", "body": "Kommst du?", "timestamp": NOW, "fromMe": False, "from": "4915112345678@c.us"},
                {"id": "m1", "body": "Hallo Oma", "timestamp": NOW - 60, "fromMe": True, "ack": 3},
            ]
        )

    async def send_text(request: web.Request) -> web.Response:
        body = await request.json()
        log.append(("sendText", body, request.headers.get("X-Api-Key")))
        return web.json_response({"id": "m3", "timestamp": NOW + 5, "body": body["text"]})

    async def ws(request: web.Request) -> web.WebSocketResponse:
        log.append(("ws", dict(request.query)))
        sock = web.WebSocketResponse()
        await sock.prepare(request)
        sockets.append(sock)
        async for _ in sock:
            pass
        return sock

    async def subscribe_presence(request: web.Request) -> web.Response:
        chat = request.match_info["chat"]
        log.append(("subscribe_presence", chat))
        for state in ("online", "typing"):
            await sockets[-1].send_json(
                {
                    "event": "presence.update",
                    "session": "default",
                    "payload": {
                        "id": chat,
                        "presences": [
                            {"participant": chat, "lastKnownPresence": state}
                        ],
                    },
                }
            )
        return web.Response(status=204)

    app = web.Application()
    app.router.add_get("/api/sessions/default", session)
    app.router.add_get("/api/default/chats/overview", overview)
    app.router.add_get("/api/default/chats/{chat}/messages", messages)
    app.router.add_post("/api/default/presence/{chat}/subscribe", subscribe_presence)
    app.router.add_post("/api/sendText", send_text)
    app.router.add_get("/ws", ws)
    return app


def _signal_app(log: list[Any], sockets: list[web.WebSocketResponse]) -> web.Application:
    number = "+491701234567"

    async def accounts(request: web.Request) -> web.Response:
        return web.json_response([number])

    async def contacts(request: web.Request) -> web.Response:
        return web.json_response([{"uuid": "2f1c6a0e-7b3d-4c9a-9e51-0d8f4b6a1c22", "number": "+491709999999", "name": "Anna"}])

    async def groups(request: web.Request) -> web.Response:
        return web.json_response([])

    async def send(request: web.Request) -> web.Response:
        body = await request.json()
        log.append(("send", body))
        return web.json_response([{"timestamp": str(NOW * 1000 + 30)}], status=201)

    async def receive(request: web.Request) -> web.WebSocketResponse:
        sock = web.WebSocketResponse()
        await sock.prepare(request)
        sockets.append(sock)
        async for _ in sock:
            pass
        return sock

    app = web.Application()
    app.router.add_get("/v1/accounts", accounts)
    app.router.add_get(f"/v1/contacts/{number}", contacts)
    app.router.add_get(f"/v1/groups/{number}", groups)
    app.router.add_post("/v2/send", send)
    app.router.add_get(f"/v1/receive/{number}", receive)
    return app


async def _wait(cond: Any, what: str) -> None:
    for _ in range(100):
        if cond():
            return
        await asyncio.sleep(0.05)
    raise AssertionError(f"timeout waiting for {what}")


@pytest.mark.parametrize("subscribe_presence", [False, True])
async def test_whatsapp_and_signal(
    hass: HomeAssistant, hass_ws_client: Any, subscribe_presence: bool,
) -> None:
    waha_log: list[Any] = []
    waha_ws: list[web.WebSocketResponse] = []
    sig_log: list[Any] = []
    sig_ws: list[web.WebSocketResponse] = []
    waha = TestServer(_waha_app(waha_log, waha_ws), host="127.0.0.1")
    signal = TestServer(_signal_app(sig_log, sig_ws), host="127.0.0.1")
    await waha.start_server()
    await signal.start_server()
    try:
        assert await async_setup_component(hass, "http", {})
        entry = MockConfigEntry(
            domain="chatassistant",
            data={},
            options={
                "messenger_whatsapp_enabled": True,
                "waha_url": f"http://127.0.0.1:{waha.port}",
                "waha_api_key": "geheim",
                **({"waha_subscribe_presence": True} if subscribe_presence else {}),
                "messenger_signal_enabled": True,
                "signal_url": f"http://127.0.0.1:{signal.port}",
            },
            unique_id="chatassistant",
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        await _wait(lambda: waha_ws and sig_ws, "gateway websockets")

        ws = await hass_ws_client()
        await ws.send_json({"id": 1, "type": "chatassistant/messenger/modules"})
        modules = {m["key"]: m for m in (await ws.receive_json())["result"]}
        assert modules["whatsapp"]["status"] == "connected", modules
        assert modules["signal"]["status"] == "connected", modules
        expected_capabilities = [
            "any_reaction", "contact_send", "media_send", "mentions", "reactions", "read_receipts",
            "typing", "voice_send",
        ]
        whatsapp_capabilities = sorted([
            *expected_capabilities, "delete_for_all", "edit",
            "forward", "group_create", "location", "member_tags", "presence",
            "status", "status_photo", "status_text", "sticker_send",
        ])
        assert modules["whatsapp"]["capabilities"] == whatsapp_capabilities
        assert modules["signal"]["capabilities"] == expected_capabilities
        assert ("ws", {"session": "default", "x-api-key": "geheim"}) == (
            waha_log[0][0],
            {k: v for k, v in waha_log[0][1].items() if k in ("session", "x-api-key")},
        )

        presence_ws = await hass_ws_client()
        await presence_ws.send_json(
            {"id": 1, "type": "chatassistant/messenger/subscribe"}
        )
        assert (await presence_ws.receive_json())["success"]
        await ws.send_json({"id": 2, "type": "chatassistant/messenger/chats"})
        chats = (await ws.receive_json())["result"]
        assert chats["errors"] == {}, chats
        assert chats["capabilities"] == {
            "signal": expected_capabilities,
            "whatsapp": whatsapp_capabilities,
        }
        by_id = {c["id"]: c for c in chats["chats"]}
        assert by_id["4915112345678@c.us"]["name"] == "Oma"
        assert by_id["4915112345678@c.us"]["unread"] == 2
        assert "status@broadcast" not in by_id

        chat_id = "4915112345678@c.us"
        if subscribe_presence:
            presence = (await asyncio.wait_for(presence_ws.receive_json(), 5))["event"]
            typing = (await asyncio.wait_for(presence_ws.receive_json(), 5))["event"]
            assert presence == {
                "type": "presence",
                "module": "whatsapp",
                "chat_id": chat_id,
                "presence": {"online": True, "last_seen": None},
            }
            assert typing["chat_id"] == chat_id and typing["type"] == "typing"
            assert 0 < typing["typing_remaining_ms"] <= 8000

        await ws.send_json({"id": 3, "type": "chatassistant/messenger/subscribe"})
        assert (await ws.receive_json())["success"]

        # incoming messages from both gateways reach the card
        await waha_ws[0].send_str(json.dumps({"event": "message.any", "payload": {
            "id": "m9", "from": "4915112345678@c.us", "fromMe": False, "body": "Essen ist fertig",
            "timestamp": NOW + 10, "_data": {"notifyName": "Oma"}}}))
        await sig_ws[0].send_str(json.dumps({"envelope": {
            "sourceUuid": "2f1c6a0e-7b3d-4c9a-9e51-0d8f4b6a1c22", "sourceNumber": "+491709999999", "sourceName": "Anna",
            "timestamp": NOW * 1000 + 20, "dataMessage": {"timestamp": NOW * 1000 + 20, "message": "Bin gleich da"}}}))
        got: dict[str, dict[str, Any]] = {}
        anna: dict[str, Any] = {}
        while len(got) < 2:
            event = (await asyncio.wait_for(ws.receive_json(), 5))["event"]
            if event.get("type") == "message":
                got[event["module"]] = event["message"]
                if event["module"] == "signal":
                    anna = event["chat"]
        assert anna["name"] == "Anna", anna  # name from the contact list
        assert got["whatsapp"] == {
            "module": "whatsapp",
            "chat_id": "4915112345678@c.us",
            "id": "m9",
            "text": "Essen ist fertig",
            "ts": "2025-12-02T12:53:30+00:00",
            "out": False,
            "sender": "Oma",
            "media": None,
            "read": False,
            "sort": (NOW + 10) * 1000,
            "cursor": NOW + 10,
            "anchor": NOW + 10,
            "reply": None,
            "file": None,
        }
        assert got["signal"] == {
            "module": "signal",
            "chat_id": anna["id"],
            "id": str(NOW * 1000 + 20),
            "text": "Bin gleich da",
            "ts": "2025-12-02T12:53:20.020000+00:00",
            "out": False,
            "sender": "",
            "media": None,
            "read": False,
            "sort": NOW * 1000 + 20,
            "cursor": NOW * 1000 + 20,
            "anchor": NOW * 1000 + 21,
            "reply": None,
            "file": None,
        }

        await ws.send_json({"id": 4, "type": "chatassistant/messenger/messages", "module": "whatsapp", "chat_id": "4915112345678@c.us"})
        msg = await ws.receive_json()
        while msg.get("type") == "event":
            msg = await ws.receive_json()
        texts = [m["text"] for m in msg["result"]["messages"]]
        assert texts == ["Hallo Oma", "Kommst du?"], texts  # oldest first

        await ws.send_json({"id": 5, "type": "chatassistant/messenger/send", "module": "whatsapp", "chat_id": "4915112345678@c.us", "text": "Bin unterwegs"})
        msg = await ws.receive_json()
        while msg.get("type") == "event":
            msg = await ws.receive_json()
        assert msg["success"] and msg["result"]["message"]["text"] == "Bin unterwegs", msg
        assert waha_log[-1] == ("sendText", {"session": "default", "chatId": "4915112345678@c.us", "text": "Bin unterwegs"}, "geheim")

        await ws.send_json({"id": 6, "type": "chatassistant/messenger/send", "module": "signal", "chat_id": anna["id"], "text": "Okay"})
        msg = await ws.receive_json()
        while msg.get("type") == "event":
            msg = await ws.receive_json()
        assert msg["success"], msg
        await ws.send_json({"id": 7, "type": "chatassistant/messenger/chats"})
        msg = await ws.receive_json()
        while msg.get("type") == "event":
            msg = await ws.receive_json()
        signal_chats = [c for c in msg["result"]["chats"] if c["module"] == "signal"]
        assert [c["name"] for c in signal_chats] == ["Anna"], signal_chats
        assert signal_chats[0]["last_text"] == "Okay" and signal_chats[0]["last_out"], signal_chats
        body = sig_log[-1][1]
        assert body["message"] == "Okay" and body["number"] == "+491701234567", body
        assert body["recipients"] in (["2f1c6a0e-7b3d-4c9a-9e51-0d8f4b6a1c22"], ["+491709999999"]), body

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        subscriptions = [
            record for record in waha_log if record[0] == "subscribe_presence"
        ]
        expected = [("subscribe_presence", chat_id)] if subscribe_presence else []
        assert subscriptions == expected
    finally:
        for sock in waha_ws + sig_ws:
            await sock.close()
        await waha.close()
        await signal.close()


@pytest.fixture
def deletion_hub(hass: HomeAssistant, tmp_path: Any) -> MessengerHub:
    """Use a writable Home Assistant config for deletion persistence."""
    hass.config.config_dir = str(tmp_path)
    return MessengerHub(hass)


async def test_waha_forward(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    module = WahaWhatsAppModule(hass, hub, "http://example.org", "", "default")
    module.status = STATUS_CONNECTED
    chat_id, target = "123@g.us", "456@c.us"
    message_id = f"false_{chat_id}_ORIGINAL"
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        with pytest.raises(MessageForwardNotAllowed):
            await module.async_forward_message(target, message_id, chat_id)
        gateway.assert_not_awaited()
        gateway.return_value = {"sent": True}
        assert await module.async_forward_message(chat_id, message_id, target) is None
        gateway.assert_awaited_once_with(
            "POST", "/api/forwardMessage",
            json_body={"session": "default", "chatId": target, "messageId": message_id},
        )
        gateway.return_value = {"sent": False}
        with pytest.raises(MessageForwardNotAllowed):
            await module.async_forward_message(chat_id, message_id, target)
        gateway.return_value = {"id": f"true_{target}_SENT", "_data": {}}
        assert await module.async_forward_message(chat_id, message_id, target) is None
        gateway.return_value = {
            "id": f"true_{target}_SENT", "timestamp": NOW, "body": "Original",
            "_data": {"message": {"extendedTextMessage": {"contextInfo": {
                "isForwarded": True,
            }}}},
        }
        sent = await module.async_forward_message(chat_id, message_id, target)
        assert sent and sent["forwarded"] and sent["chat_id"] == target
        gateway.return_value = {
            "id": message_id, "body": "Original", "timestamp": NOW,
            "_data": {"message": {"extendedTextMessage": {"contextInfo": {
                "forwardingScore": 1,
            }}}},
        }
        source = await module.async_get_forward_source(chat_id, message_id)
        assert source.forwarded and source.text == "Original"
        assert module._message({
            "id": message_id, "_data": {"isForwarded": True},
        }, chat_id).forwarded


async def test_telegram_forward(hass: HomeAssistant) -> None:
    module = TelegramUserModule(hass, MessengerHub(hass), 1, "", "test")
    module.status = STATUS_CONNECTED
    client = module._client = AsyncMock()
    original = SimpleNamespace(
        id=42, chat_id=-2, sender=None, media=None, document=None,
        web_preview=None, entities=[], reply_to=None, action=None,
        out=False, message="Original", date=datetime.fromtimestamp(NOW, UTC),
    )
    client.get_messages.return_value = original
    client.get_entity.return_value = SimpleNamespace(noforwards=False)
    client.forward_messages.return_value = SimpleNamespace(
        **{**vars(original), "id": 43, "chat_id": 3, "out": True, "fwd_from": object()},
    )
    with (
        patch.object(
            module, "_entity", AsyncMock(side_effect=lambda chat: f"peer{chat}")
        ),
        patch.dict(
            sys.modules, {
                "telethon": SimpleNamespace(utils=SimpleNamespace()),
                "telethon.tl": SimpleNamespace(types=SimpleNamespace()),
            }
        ),
    ):
        with pytest.raises(MessageForwardNotAllowed):
            await module.async_forward_message("-4", "42", "3")
        client.forward_messages.assert_not_awaited()
        sent = await module.async_forward_message("-2", "42", "3")
        client.forward_messages.assert_awaited_once_with(
            "peer3", 42, from_peer="peer-2"
        )
        assert sent["forwarded"] and sent["text"] == "Original" and sent["id"] == 43
        assert (await module.async_get_forward_source("-2", "42")).text == "Original"
        client.get_entity.return_value.noforwards = True
        with pytest.raises(MessageForwardNotAllowed):
            await module.async_get_forward_source("-2", "42")


@pytest.mark.parametrize(
    ("name", "mime", "kind"),
    [("demo.pdf", "application/pdf", "document"), ("demo.png", "image/png", "photo")],
)
async def test_discord_forward(
    hass: HomeAssistant, name: str, mime: str, kind: str
) -> None:
    module = DiscordModule(hass, MessengerHub(hass), {"token": "test", "bot_id": "1"})
    module.status = STATUS_CONNECTED
    source, target, original_id, sent_id = (
        "123456789012345", "123456789012346", "123456789012347", "123456789012348",
    )
    for chat_id in (source, target):
        module._add_channel({"id": chat_id, "type": 1})
    reference = {"type": 1, "message_id": original_id, "channel_id": source}
    message = {
        "id": sent_id, "channel_id": target, "author": {"id": "1"}, "content": "",
        "message_reference": reference,
        "message_snapshots": [{"message": {
            "content": "Original", "attachments": [{
                "filename": name, "size": 20, "content_type": mime,
            }],
        }}],
    }
    with patch.object(
        module._client, "request", AsyncMock(return_value=message)
    ) as gateway:
        sent = await module.async_forward_message(source, original_id, target)
        gateway.assert_awaited_once_with(
            "POST", f"/channels/{target}/messages",
            json_body={
                "message_reference": reference, "allowed_mentions": {"parse": []},
            },
        )
        assert sent["forwarded"] and sent["text"] == "Original"
        assert sent["media"] == kind
        if kind == "photo":
            assert sent["file"] is None
        source_message = await module.async_get_forward_source(target, sent_id)
        [attachment] = source_message.media
        assert attachment.kind == kind
        assert attachment.file and attachment.file["name"] == name


@pytest.mark.parametrize("source_key", ["signal", "matrix"])
async def test_messenger_forward_copy(
    hass: HomeAssistant, deletion_hub: MessengerHub, hass_ws_client: Any,
    hass_read_only_access_token: str, source_key: str,
) -> None:
    hub = deletion_hub
    signal = SignalModule(hass, hub, "http://example.org", "+12025550100")
    signal.account = "+12025550100"
    signal.status = STATUS_CONNECTED
    hub.modules["signal"] = signal
    target_chat = "n:12025550101"
    content = "Original für den Zielchat"
    matrix = MatrixModule(hass, hub, {
        "homeserver": "http://example.org", "access_token": "test",
        "user_id": "@self:example.org",
    })
    matrix.status = STATUS_CONNECTED
    hub.modules["matrix"] = matrix
    room_id = "!room:example.org"
    matrix._room(room_id)
    event = {
        "event_id": "$original", "room_id": room_id, "type": "m.room.message",
        "origin_server_ts": NOW * 1000, "sender": "@peer:example.org",
        "content": {
            "msgtype": "m.file", "body": content, "filename": "demo.pdf",
            "url": "mxc://example.org/demo", "info": {"mimetype": "application/pdf"},
        },
    }
    if source_key == "matrix":
        chat_id, message_id = room_id, "$original"
    else:
        chat_id = "n:12025550102"
        original = signal._add_message(
            chat_id, "user", ts=NOW * 1000, text=content, out=False,
            author="+12025550102", sender="Demo", attachments=[],
        )
        assert original is not None
        message_id = original["id"]
    assert await async_setup_component(hass, "websocket_api", {})
    _attach_runtime_data(hass, messenger_hub=hub)
    async_setup_messenger_websocket(hass)
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    admin = await hass_ws_client(hass)
    request = {
        "id": 1, "type": "chatassistant/messenger/forward", "module": source_key,
        "chat_id": chat_id, "message_id": message_id, "target_module": "signal",
        "target_chat_id": target_chat, "mode": "copy",
    }
    with (
        patch.object(
            signal._client, "request",
            AsyncMock(return_value=[{"timestamp": str(NOW * 1000 + 1)}]),
        ) as sent,
        patch.object(matrix._client, "request", AsyncMock(return_value=event)),
        patch.object(
            matrix, "_download_media",
            AsyncMock(return_value=(b"pdf", "application/pdf")),
        ) as download,
    ):
        await guest.send_json(request)
        assert (await guest.receive_json())["error"]["code"] == "unauthorized"
        await admin.send_json({**request, "mode": "native"})
        assert (await admin.receive_json())["error"]["code"] == "messenger_error"
        sent.assert_not_awaited()
        download.assert_not_awaited()
        await admin.send_json({**request, "id": 2})
        assert (await admin.receive_json())["success"]
        body = {
            "number": signal.account, "recipients": ["+12025550101"], "message": content,
        }
        if source_key == "matrix":
            download.assert_awaited_once_with("mxc://example.org/demo")
            body["base64_attachments"] = [
                "data:application/pdf;filename=demo.pdf;base64,cGRm",
            ]
        else:
            download.assert_not_awaited()
        sent.assert_awaited_once_with(
            "POST", "/v2/send", json_body=body, timeout=120, send=True
        )
        [copy] = await signal.async_get_messages(target_chat, 1, None)
        assert not copy.get("forwarded")
    await signal.async_stop()


async def test_messenger_forward_native_websocket(
    hass: HomeAssistant, deletion_hub: MessengerHub, hass_ws_client: Any,
    hass_read_only_access_token: str, caplog: pytest.LogCaptureFixture,
) -> None:
    assert await async_setup_component(hass, "websocket_api", {})
    hub = deletion_hub
    module = Mock(
        spec=WahaWhatsAppModule, key="whatsapp", status=STATUS_CONNECTED,
        capabilities=WahaWhatsAppModule.capabilities,
    )
    hub.modules["whatsapp"] = module
    _attach_runtime_data(hass, messenger_hub=hub)
    async_setup_messenger_websocket(hass)
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    admin = await hass_ws_client(hass)
    chat_id, message_id, target = "123@c.us", "false_123@c.us_MSG", "456@c.us"
    request = {
        "id": 1, "type": "chatassistant/messenger/forward", "module": "whatsapp",
        "chat_id": chat_id, "message_id": message_id, "target_module": "whatsapp",
        "target_chat_id": target, "mode": "native",
    }
    await guest.send_json(request)
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"
    for number, overrides in enumerate((
        {"mode": "copy"}, {"target_chat_id": "import_demo"},
        {"target_module": "matrix"}, {"chat_id": "import_demo"},
    ), start=1):
        await admin.send_json({**request, **overrides, "id": number})
        assert (await admin.receive_json())["error"]["code"] == "messenger_error"
    module.async_forward_message.assert_not_awaited()
    module.async_forward_message.return_value = None
    await admin.send_json({**request, "id": 5})
    assert (await admin.receive_json())["success"]
    module.async_forward_message.assert_awaited_once_with(chat_id, message_id, target)
    module.async_forward_message.side_effect = RuntimeError("Vertraulicher Beispieltext")
    await admin.send_json({**request, "id": 6})
    error = (await admin.receive_json())["error"]
    assert error["code"] == "messenger_error"
    assert "Vertraulicher Beispieltext" not in error["message"] + caplog.text
    hub.emit_deleted("whatsapp", chat_id, message_id)
    await admin.send_json({**request, "id": 7})
    assert (await admin.receive_json())["error"]["code"] == "messenger_error"
    assert module.async_forward_message.await_count == 2
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_waha_delete_for_all(
    hass: HomeAssistant, deletion_hub: MessengerHub,
) -> None:
    hub = deletion_hub
    module = WahaWhatsAppModule(hass, hub, "http://example.org", "", "default")
    module.status = STATUS_CONNECTED
    chat = "123@g.us"
    incoming_id = f"false_{chat}_ORIGINAL_456@lid"
    own_id = f"true_{chat}_OWN"
    incoming = {
        "id": incoming_id, "timestamp": NOW - 10, "body": "Anhang", "hasMedia": True,
    }
    own = {"id": own_id, "timestamp": NOW - 10, "fromMe": True, "body": "Eigener Text"}
    hub.visible_message(module._message(incoming, chat).to_dict(), remember=True)
    event = {"event": "message.revoked", "payload": {
        "after": {"id": f"false_{chat}_ACTION"}, "revokedMessageId": "ORIGINAL",
    }}
    await module._handle_event({**event, "session": "other"})
    assert not hub.is_deleted("whatsapp", chat, incoming_id)
    await module._handle_event(event)
    assert hub.is_deleted("whatsapp", chat, incoming_id)
    with (
        patch.object(module._client, "request", new_callable=AsyncMock) as gateway,
        patch("custom_components.chatassistant.messenger.base.time", return_value=NOW),
    ):
        gateway.return_value = [incoming]
        [message] = await module.async_get_messages(chat, 40, None)
        assert message["deleted"] and message["text"] == "" and message["media"] is None
        assert not await module.async_search(chat, "Anhang", 10)
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message(chat, incoming_id)
        gateway.reset_mock()
        gateway.return_value = {**own, "timestamp": NOW - 48 * 3600}
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message(chat, own_id)
        assert [call.args[0] for call in gateway.await_args_list] == ["GET"]
        gateway.side_effect = [own, False, own, True]
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message(chat, own_id)
        assert not hub.is_deleted("whatsapp", chat, own_id)
        await module.async_delete_message(chat, own_id)
        assert gateway.await_args.args == (
            "DELETE", "/api/default/chats/123%40g.us/messages/true_123%40g.us_OWN",
        )
        assert hub.is_deleted("whatsapp", chat, own_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_telegram_delete_for_all(
    hass: HomeAssistant, deletion_hub: MessengerHub,
) -> None:
    hub = deletion_hub
    module = TelegramUserModule(hass, hub, 1, "", "test")
    module.status = STATUS_CONNECTED
    client = module._client = AsyncMock()
    stamp = datetime.fromtimestamp(NOW, UTC)
    original = SimpleNamespace(
        id=42, chat_id=-2, sender=None, media=None, document=None,
        web_preview=None, entities=[], reply_to=None, action=None,
        out=True, message="Text", date=stamp - timedelta(seconds=1),
    )
    channel = "-1000000000005"
    for chat in ("1", channel):
        await hub.archive.async_record({
            "module": "telegram", "chat_id": chat, "id": 17,
            "text": "Sichtbarer Text", "ts": stamp.isoformat(),
        })
    await module._on_delete(SimpleNamespace(chat_id=None, deleted_ids=[17]))
    assert hub.is_deleted("telegram", "1", 17)
    assert not hub.is_deleted("telegram", channel, 17)
    await module._on_delete(SimpleNamespace(chat_id=int(channel), deleted_ids=[18]))
    assert hub.is_deleted("telegram", channel, 18)
    assert not hub.is_deleted("telegram", "1", 18)
    with (
        patch.object(module, "_entity", AsyncMock(return_value="peer")),
        patch("custom_components.chatassistant.messenger.base.time", return_value=NOW),
        patch.dict(
            sys.modules, {"telethon.tl": SimpleNamespace(types=SimpleNamespace())}
        ),
    ):
        client.get_messages.return_value = original
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message("-3", "42")
        original.out = False
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message("-2", "42")
        original.out = True
        module._delete_window = 1
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message("-2", "42")
        client.delete_messages.assert_not_awaited()
        module._delete_window = 2
        await module.async_delete_message("-2", "42")
        client.delete_messages.assert_awaited_once_with("peer", [42], revoke=True)
    await hass.async_block_till_done(wait_background_tasks=True)
    items = await hub.archive.async_search("Sichtbarer")
    assert [item["chat_id"] for item in items] == [channel]


async def test_signal_delete_for_all(
    hass: HomeAssistant, deletion_hub: MessengerHub,
) -> None:
    hub = deletion_hub
    module = SignalModule(hass, hub, "http://example.org", "+12025550100")
    module.status = STATUS_CONNECTED
    module.account = "+12025550100"
    peer = "+12025550101"
    chat = "n:12025550101"
    now = NOW * 1000
    old, own, incoming = now - 86400000, now - 1000, now - 2000
    for stamp, out in ((old, True), (own, True), (incoming, False)):
        module._add_message(
            chat, "user", ts=stamp, text="Audiodatei", out=out,
            author=None if out else peer, sender="", attachments=[
                {
                    "id": f"local:{stamp}" if out else "received",
                    "contentType": "audio/mp4",
                },
            ],
        )
    await hass.async_add_executor_job(module._write_sent, own, b"audio")
    with (
        patch.object(module._client, "about", AsyncMock(side_effect=[
            {"version": "0.94"}, {"version": "0.95"},
        ])),
        patch.object(module._client, "request", new_callable=AsyncMock) as gateway,
        patch("custom_components.chatassistant.messenger.base.time", return_value=NOW),
    ):
        await module._refresh_edit_capability()
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message(chat, str(own))
        await module._refresh_edit_capability()
        for stamp in (old, incoming):
            with pytest.raises(MessageDeleteNotAllowed):
                await module.async_delete_message(chat, str(stamp))
        gateway.assert_not_awaited()
        await module.async_delete_message(chat, str(own))
        gateway.assert_awaited_once_with(
            "DELETE", "/v1/remote-delete/+12025550100",
            json_body={"recipient": peer, "timestamp": own},
        )
        await module._handle({"envelope": {"sourceNumber": peer, "dataMessage": {
            "remoteDelete": {"timestamp": incoming},
        }}})
        await module._handle({"envelope": {"syncMessage": {"sentMessage": {
            "destinationNumber": peer, "remoteDelete": {"targetTimestamp": old},
        }}}})
        await hass.async_block_till_done(wait_background_tasks=True)
        assert gateway.await_args.args == ("DELETE", "/v1/attachments/received")
    assert not await module.async_search(chat, "Audiodatei", 10)
    history = await module.async_get_messages(chat, 10, None)
    assert len(history) == 3 and all(m["deleted"] and not m["media"] for m in history)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await hass.async_add_executor_job(module._read_sent, str(own)) is None
    await module.async_stop()


async def test_discord_delete_for_all(
    hass: HomeAssistant, deletion_hub: MessengerHub,
) -> None:
    hub = deletion_hub
    module = DiscordModule(hass, hub, {"token": "test", "bot_id": "1"})
    module.status = STATUS_CONNECTED
    chat, incoming, own = "123456789012345", "123456789012346", "123456789012347"
    module._add_channel({"id": chat, "type": 1})
    original = {
        "id": incoming, "channel_id": chat, "author": {"id": "2"}, "content": "Text",
    }
    module._dispatch("MESSAGE_CREATE", original)
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        gateway.return_value = original
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message(chat, incoming)
        assert gateway.await_args.args[0] == "GET"
        own_message = {**original, "id": own, "author": {"id": "1"}}
        gateway.side_effect = [own_message, None]
        await module.async_delete_message(chat, own)
        assert gateway.await_args.args == ("DELETE", f"/channels/{chat}/messages/{own}")
        module._dispatch("MESSAGE_DELETE", {"channel_id": chat, "id": incoming})
        module._dispatch(
            "MESSAGE_DELETE_BULK", {"channel_id": chat, "ids": [own, "123456789012348"]}
        )
        assert not module._messages
        gateway.side_effect = None
        gateway.return_value = [original, own_message]
        assert not await module.async_search(chat, "Text", 10)
        history = await module.async_get_messages(chat, 10, None)
        assert len(history) == 2 and all(m["deleted"] for m in history)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_matrix_delete_for_all(
    hass: HomeAssistant, deletion_hub: MessengerHub,
) -> None:
    hub = deletion_hub
    user, room_id = "@self:example.org", "!room:example.org"
    module = MatrixModule(hass, hub, {
        "homeserver": "http://example.org", "access_token": "test", "user_id": user,
    })
    module.status = STATUS_CONNECTED
    room = module._room(room_id)
    original = {
        "event_id": "$own", "type": "m.room.message", "sender": user,
        "origin_server_ts": NOW * 1000,
        "content": {
            "msgtype": "m.image", "body": "Bild", "url": "mxc://example.org/image",
        },
    }
    foreign = {**original, "event_id": "$foreign", "sender": "@peer:example.org"}
    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        gateway.return_value = foreign
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message(room_id, "$foreign")
        room.power_levels = {"events": {"m.room.redaction": 50}}
        gateway.return_value = original
        with pytest.raises(MessageDeleteNotAllowed):
            await module.async_delete_message(room_id, "$own")
        assert all(call.args[0] == "GET" for call in gateway.await_args_list)
        room.power_levels = {}
        gateway.side_effect = [original, {"event_id": "$redaction"}]
        await module.async_delete_message(room_id, "$own")
        assert gateway.await_args.args[0] == "PUT"
        assert "/redact/%24own/" in gateway.await_args.args[1]
        assert "content" not in module._events["$own"]
        redacted = {**foreign, "content": {}, "unsigned": {"redacted_because": {
            "type": "m.room.redaction", "content": {"redacts": "$foreign"},
        }}}
        gateway.side_effect = None
        gateway.return_value = {"chunk": [redacted, original]}
        history = await module.async_get_messages(room_id, 10, None)
        assert len(history) == 2 and all(m["deleted"] and not m["media"] for m in history)
        assert hub.is_deleted("matrix", room_id, "$foreign")
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_delete_updates_archive_and_blocks_media_and_transcripts(
    hass: HomeAssistant, deletion_hub: MessengerHub,
) -> None:
    hub = deletion_hub
    chat, mid = "19", "42"
    original = {
        "module": "telegram", "chat_id": chat, "id": mid, "ts": NOW,
        "sender": "Demo", "text": "Suchtext", "media": "voice",
        "file": {"name": "Dateiname"},
    }
    await hub.archive.async_record(original)
    module = Mock(spec=TelegramUserModule)
    module.async_get_media.return_value = (b"data", "audio/ogg")
    hub.modules["telegram"] = module
    transcriber = Transcriber(hass)
    _attach_runtime_data(hass, messenger_hub=hub, transcriber=transcriber)
    transcriber.async_start()
    cache = await transcriber._async_cache()
    cache[transcriber.key("telegram", chat, mid)] = {"text": "Alter Inhalt"}
    view = ChatAssistantMessengerMediaView(hass)
    request = {"hass_user": SimpleNamespace(is_admin=True)}
    before = await view.get(request, "telegram", chat, mid)
    assert before.status == 200 and "no-store" in before.headers["Cache-Control"]
    module.async_get_media.reset_mock()
    hub.emit_deleted("telegram", None, mid)
    response = await view.get(request, "telegram", chat, mid)
    assert response.status == 404
    module.async_get_media.assert_not_awaited()
    await hass.async_block_till_done(wait_background_tasks=True)
    await hub.archive.async_record(original)
    await hub.archive.async_edit(
        "telegram", chat, mid, "Späte Änderung", "2026-01-15T12:00:00Z"
    )
    assert not await hub.archive.async_search("Suchtext")
    assert not await hub.archive.async_search("Demo")
    [message] = await hub.archive.async_get_messages(
        "telegram", chat, deleted_only=True
    )
    assert message["deleted"] and not message["text"] and not message["file"]
    assert not cache
    restored = MessengerHub(hass)
    restored.archive._path = hub.archive._path
    await restored.async_start({})
    assert restored.is_deleted("telegram", chat, mid)
    transcriber.async_stop()


async def test_delete_websocket_permissions_and_stale_gateway_responses(
    hass: HomeAssistant, deletion_hub: MessengerHub,
    hass_ws_client: Any, hass_read_only_access_token: str,
) -> None:
    assert await async_setup_component(hass, "websocket_api", {})
    hub = deletion_hub
    module = Mock(spec=WahaWhatsAppModule, key="whatsapp", status=STATUS_CONNECTED)
    hub.modules["whatsapp"] = module
    transcriber = Transcriber(hass)
    _attach_runtime_data(hass, messenger_hub=hub, transcriber=transcriber)
    async_setup_messenger_websocket(hass)
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    admin = await hass_ws_client(hass)
    chat, mid = "123@c.us", "true_123@c.us_MSG"
    request = {
        "id": 1, "type": "chatassistant/messenger/delete_for_all", "module": "whatsapp",
        "chat_id": chat, "message_id": mid,
    }
    await guest.send_json(request)
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"
    module.capabilities = frozenset()
    await admin.send_json(request)
    assert (await admin.receive_json())["error"]["code"] == "messenger_error"
    module.capabilities = frozenset({"delete_for_all"})
    await admin.send_json({**request, "id": 2, "chat_id": "import_demo"})
    assert (await admin.receive_json())["error"]["code"] == "messenger_error"
    module.async_delete_message.assert_not_awaited()
    await admin.send_json({**request, "id": 3})
    assert (await admin.receive_json())["success"]
    module.async_delete_message.assert_awaited_once_with(chat, mid)
    original = {
        "module": "whatsapp", "chat_id": chat, "id": mid, "ts": NOW,
        "text": "Suchtext", "media": "photo", "out": True,
    }
    hub.visible_message(original, remember=True)
    hub.emit_deleted("whatsapp", chat, mid)
    await hass.async_block_till_done(wait_background_tasks=True)
    module.async_search.return_value = [original]
    module.async_list_media.return_value = {"items": [original], "next": None}
    module.async_get_messages.return_value = [original]
    for number, action, field, params in (
        (4, "search", "messages", {"query": "Suchtext"}),
        (5, "media", "items", {"kind": "media"}),
        (6, "messages", "messages", {}),
    ):
        await admin.send_json({
            "id": number, "type": f"chatassistant/messenger/{action}",
            "module": "whatsapp", "chat_id": chat, **params,
        })
        response = await admin.receive_json()
        assert response["success"], response
        entries = response["result"][field]
        if action == "messages":
            [entry] = entries
            assert entry["deleted"] and not entry["media"] and not entry["text"]
        else:
            assert not entries
    module.async_get_messages.return_value = []
    await admin.send_json({
        "id": 7, "type": "chatassistant/messenger/messages",
        "module": "whatsapp", "chat_id": chat,
    })
    response = await admin.receive_json()
    assert response["result"]["messages"][0]["deleted"]


@pytest.mark.parametrize("payload_kind", ["fallback", "own_action", "foreign_action"])
async def test_waha_admin_revocation_of_archived_message(
    hass: HomeAssistant, deletion_hub: MessengerHub, payload_kind: str,
) -> None:
    hub = deletion_hub
    module = WahaWhatsAppModule(hass, hub, "http://example.org", "", "default")
    chat = "123@g.us"
    mid = f"false_{chat}_ORIGINAL_456@lid"
    archived = {
        "module": "whatsapp", "chat_id": chat, "id": mid, "ts": NOW,
        "text": "Geheimer Bildtitel", "media": "photo",
    }
    await hub.archive.async_record(archived)
    outgoing_action = payload_kind != "foreign_action"
    direction = str(outgoing_action).lower()
    payload = {
        "before": None, "after": {"id": f"{direction}_{chat}_ADMIN_ACTION"},
        "revokedMessageId": "ORIGINAL",
    }
    if payload_kind != "fallback":
        payload["_data"] = {"message": {"protocolMessage": {
            "key": {"id": "ORIGINAL", "fromMe": not outgoing_action},
        }}}
    if payload_kind == "own_action":
        await hub.archive.async_record({
            **archived, "id": f"true_{chat}_ORIGINAL", "text": "Eigener Text",
        })
    await module._handle_event({"event": "message.revoked", "payload": payload})
    assert hub.is_deleted("whatsapp", chat, mid)
    reply = module._message({
        "id": f"false_{chat}_REPLY", "timestamp": NOW + 1,
        "replyTo": {"id": "ORIGINAL", "body": "Geheimer Bildtitel"},
    }, chat).to_dict()["reply"]
    assert reply["deleted"] and not reply["text"]
    await hass.async_block_till_done(wait_background_tasks=True)
    await hub.archive.async_record(archived)
    assert not await hub.archive.async_search("Geheimer")
    if payload_kind == "own_action":
        assert len(await hub.archive.async_search("Eigener Text")) == 1
    restarted = MessengerHub(hass)
    await restarted.async_load_deletions()
    assert restarted.is_deleted("whatsapp", chat, mid)
    assert not restarted.is_deleted("whatsapp", "456@g.us", mid)


async def test_matrix_redaction_found_while_fetching_a_quote(
    hass: HomeAssistant, deletion_hub: MessengerHub,
) -> None:
    hub = deletion_hub
    room = "!room:example.org"
    module = MatrixModule(hass, hub, {
        "homeserver": "http://example.org", "access_token": "test",
        "user_id": "@self:example.org",
    })
    module.status = STATUS_CONNECTED
    module._room(room)
    original = {
        "event_id": "$original", "type": "m.room.message", "room_id": room,
        "sender": "@peer:example.org", "origin_server_ts": NOW * 1000,
        "content": {"msgtype": "m.text", "body": "Alter Zitattext"},
    }
    await hub.archive.async_record(module._message(original, room).to_dict())
    reply = {**original, "event_id": "$reply", "content": {
        "msgtype": "m.text", "body": "> <@peer:example.org> Alter Zitattext\n\nAntwort",
        "m.relates_to": {"m.in_reply_to": {"event_id": "$original"}},
    }}
    redacted = {**original, "content": {}, "unsigned": {
        "redacted_because": {"type": "m.room.redaction", "redacts": "$original"},
    }}
    with patch.object(module._client, "request", AsyncMock(side_effect=[
        {"chunk": [reply]}, redacted,
    ])) as gateway:
        [result] = await module.async_get_messages(room, 10, None)
        assert gateway.await_args.args[1].endswith("/event/%24original")
    assert result["text"] == "Antwort"
    assert result["reply"]["deleted"] and not result["reply"]["text"]
    assert hub.is_deleted("matrix", room, "$original")
    search = {"search_categories": {"room_events": {"results": [{"result": reply}]}}}
    with patch.object(module._client, "request", AsyncMock(return_value=search)):
        assert not await module.async_search(room, "Alter Zitattext", 10)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not await hub.archive.async_search("Alter Zitattext")


async def test_signal_admin_delete_and_late_group_quotes_and_attachments(
    hass: HomeAssistant, deletion_hub: MessengerHub,
) -> None:
    module = SignalModule(hass, deletion_hub, "http://example.org", "+12025550100")
    module.status = STATUS_CONNECTED
    module.account = "+12025550100"
    author = "12345678-4321-1234-4321-123456789012"
    admin = "87654321-4321-1234-4321-123456789012"
    group = {"groupId": "ZGVtby1ncm91cA=="}
    chat = "g:64656d6f2d67726f7570"
    stamp = NOW * 1000

    async def receive(actor: str, data: dict[str, Any]) -> None:
        await module._handle({"envelope": {"sourceUuid": actor, "dataMessage": {
            "groupInfo": group, **data,
        }}})

    with patch.object(module._client, "request", new_callable=AsyncMock) as gateway:
        await receive(author, {
            "timestamp": stamp, "message": "Alter Inhalt",
            "attachments": [
                {"id": "primary", "contentType": "image/jpeg"}, {"id": "extra"},
            ],
        })
        await receive(admin, {"timestamp": stamp, "message": "Anderer Absender"})
        await receive(admin, {"adminDelete": {
            "targetAuthorUuid": author, "targetTimestamp": stamp,
        }})
        assert not await module.async_search(chat, "Alter Inhalt", 10)
        assert len(await module.async_search(chat, "Anderer Absender", 10)) == 1
        await receive(author, {"remoteDelete": {"timestamp": stamp + 1}})
        await module._handle({"envelope": {"syncMessage": {"sentMessage": {
            "groupInfo": group, "timestamp": stamp + 2, "message": "Neue Antwort",
            "quote": {
                "id": stamp + 1, "authorUuid": author, "text": "Vorheriges Zitat",
            },
        }}}})
        reply = module._chats[chat]["messages"][-1]
        assert reply["reply"] == {
            "id": f"{stamp + 1}-12345678", "text": "", "sender": "", "deleted": True,
        }
        assert "edit_quote" not in reply
        assert module._edit_quote_fields(reply) is None
        await receive(author, {"timestamp": stamp + 1, "message": "Vorheriges Zitat",
                              "attachments": [{"id": "late"}]})
        await hass.async_block_till_done(wait_background_tasks=True)
        assert {call.args for call in gateway.await_args_list} == {
            ("DELETE", "/v1/attachments/primary"), ("DELETE", "/v1/attachments/extra"),
            ("DELETE", "/v1/attachments/late"),
        }
        assert not await module.async_search(chat, "Vorheriges Zitat", 10)
    await module.async_stop()


async def test_transcript_cache_scrubs_persisted_deletions_on_restart(
    hass: HomeAssistant, deletion_hub: MessengerHub,
) -> None:
    await deletion_hub.archive.async_delete("whatsapp", "1@g.us", "_1@g.us_TARGET", [])
    transcriber = Transcriber(hass)
    restarted = MessengerHub(hass)
    _attach_runtime_data(hass, messenger_hub=restarted, transcriber=transcriber)
    dead = transcriber.key("whatsapp", "1@g.us", "false_1@g.us_TARGET_A")
    good = transcriber.key("whatsapp", "1@g.us", "false_1@g.us_KEPT_A")
    retained = {good: {"text": "Bleibt erhalten"}}
    await transcriber._store.async_save({
        "items": {dead: {"text": "Alter Text"}, **retained},
    })
    transcriber.async_start()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await transcriber._async_cache() == retained
    assert await Transcriber(hass)._store.async_load() == {"items": retained}
    with pytest.raises(TranscriptionError, match="not_found"):
        await transcriber.async_transcribe_message(
            "whatsapp", "1@g.us", "false_1@g.us_TARGET_A",
        )
    transcriber.async_stop()


@pytest.mark.parametrize("native", ["discord", "telegram"])
async def test_archive_search_checks_ids_after_a_missed_gateway_delete(
    hass: HomeAssistant, deletion_hub: MessengerHub, hass_ws_client: Any, native: str,
) -> None:
    assert await async_setup_component(hass, "websocket_api", {})
    async_setup_messenger_websocket(hass)
    hub = deletion_hub
    _attach_runtime_data(hass, messenger_hub=hub)
    if native == "discord":
        module = DiscordModule(hass, hub, {"token": "test", "bot_id": "1"})
        chat, dead, kept = "123456789012345", "123456789012346", "123456789012347"
        module._add_channel({"id": chat, "type": 1})

        async def lookup(_method: str, path: str, **_kwargs: Any) -> None:
            if path.endswith(dead):
                raise DiscordApiError(404, 10008, "Unknown Message")
            raise DiscordApiError(403, 50013, "Missing Permissions")

        module._client.request = AsyncMock(side_effect=lookup)
    else:
        module = TelegramUserModule(hass, hub, 1, "", "test")
        chat, dead, kept = "12", "21", "22"
        module._entity = AsyncMock(return_value="peer")
        module._client = AsyncMock()
        module._client.get_messages.return_value = [SimpleNamespace(id=22), None]
    module.status = STATUS_CONNECTED
    hub.modules[native] = module
    for mid in (dead, kept):
        await hub.archive.async_record({
            "module": native, "chat_id": chat, "id": mid, "ts": NOW, "text": "Suchtext",
        })
    admin = await hass_ws_client(hass)
    await admin.send_json({
        "id": 1, "type": "chatassistant/messenger/archive/search", "query": "Suchtext",
    })
    result = await admin.receive_json()
    assert result["success"]
    assert [item["id"] for item in result["result"]["messages"]] == [kept]
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hub.is_deleted(native, chat, dead)
    assert not hub.is_deleted(native, chat, kept)
    assert [item["id"] for item in await hub.archive.async_search("Suchtext")] == [kept]


@pytest.fixture
async def telegram_websocket(
    hass: HomeAssistant, hass_ws_client: Any
) -> tuple[MessengerHub, Mock, Any]:
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    module = Mock(
        spec=TelegramUserModule,
        key="telegram",
        status=STATUS_CONNECTED,
        capabilities=TelegramUserModule.capabilities,
    )
    hub.modules["telegram"] = module
    _attach_runtime_data(hass, messenger_hub=hub)
    async_setup_messenger_websocket(hass)
    return hub, module, await hass_ws_client(hass)


@pytest.mark.parametrize(
    ("command", "fields", "error_code"),
    [
        ("delete_many", {"message_ids": []}, "messenger_error"),
        (
            "forward_many",
            {
                "message_ids": [str(i) for i in range(51)],
                "target_module": "telegram",
                "target_chat_id": "201",
            },
            "messenger_error",
        ),
        ("poll_reactions", {"message_ids": [0]}, "invalid_format"),
        ("group_update", {}, "messenger_error"),
        ("group_update", {"avatar_base64": "%%%"}, "messenger_error"),
        ("send_contact", {"chat_id": "import_test"}, "messenger_error"),
        ("send_contact", {}, "messenger_error"),
        (
            "send_contact",
            {"name": "Test contact", "numbers": ["+12025550101", "invalid"]},
            "messenger_error",
        ),
        (
            "send_contact",
            {"contact_id": "0" * 64, "name": "Test contact"},
            "messenger_error",
        ),
        (
            "send_sticker",
            {"filename": "invalid.webp", "content_base64": "%%%"},
            "messenger_error",
        ),
        (
            "send_sticker",
            {"filename": "invalid.webp", "content_base64": ""},
            "invalid_format",
        ),
        (
            "send_sticker",
            {"filename": "invalid.webp", "content_base64": "dGVzdA=="},
            "messenger_error",
        ),
        (
            "send_sticker",
            {
                "chat_id": "import_test",
                "filename": "test.tgs",
                "content_base64": "H4sI",
            },
            "messenger_error",
        ),
        ("react", {"message_id": "10", "emoji": "invalid"}, "messenger_error"),
        (
            "forward",
            {
                "message_id": "10",
                "target_module": "telegram",
                "target_chat_id": "201",
                "mode": "copy",
            },
            "messenger_error",
        ),
    ],
)
async def test_messenger_websocket_rejects_invalid_commands(
    telegram_websocket: tuple[MessengerHub, Mock, Any],
    command: str,
    fields: dict[str, Any],
    error_code: str,
) -> None:
    _, module, client = telegram_websocket
    await client.send_json(
        {
            "id": 1,
            "type": f"chatassistant/messenger/{command}",
            "module": "telegram",
            "chat_id": "200",
            **fields,
        }
    )
    response = await client.receive_json()
    assert response["success"] is False
    assert response["error"]["code"] == error_code
    assert module.mock_calls == []


@pytest.mark.parametrize(
    ("command", "method", "fields"),
    [
        ("react", "async_react", {"message_id": "10", "emoji": "👍"}),
        ("edit", "async_edit_message", {"message_id": "10", "text": "Edited text"}),
        ("delete_for_all", "async_delete_message", {"message_id": "10"}),
        (
            "forward",
            "async_forward_message",
            {
                "message_id": "10",
                "target_module": "telegram",
                "target_chat_id": "201",
                "mode": "native",
            },
        ),
        (
            "send_contact",
            "async_send_contact",
            {"name": "Test contact", "numbers": ["+12025550101"]},
        ),
        (
            "send_sticker",
            "async_send_sticker",
            {"filename": "test.webp", "content_base64": "UklGRgAAAABXRUJQ"},
        ),
        ("poll_reactions", "async_poll_reactions", {"message_ids": [10]}),
    ],
)
async def test_messenger_websocket_sanitizes_gateway_action_errors(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    telegram_websocket: tuple[MessengerHub, Mock, Any],
    command: str,
    method: str,
    fields: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _, module, admin = telegram_websocket
    guest = await hass_ws_client(hass, hass_read_only_access_token)
    operation = getattr(module, method)
    operation.side_effect = ValueError("private gateway response")
    request = {
        "id": 1,
        "type": f"chatassistant/messenger/{command}",
        "module": "telegram",
        "chat_id": "200",
        **fields,
    }
    await guest.send_json(request)
    assert (await guest.receive_json())["error"]["code"] == "unauthorized"
    operation.assert_not_awaited()

    await admin.send_json(request)
    response = await admin.receive_json()
    assert response["success"] is False
    assert response["error"]["code"] == "messenger_error"
    assert "private gateway response" not in response["error"]["message"]
    assert "private gateway response" not in caplog.text
    operation.assert_awaited_once()


@pytest.mark.parametrize(
    ("command", "method", "denied", "fields"),
    [
        ("delete_many", "async_delete_message", MessageDeleteNotAllowed, {}),
        (
            "forward_many",
            "async_forward_message",
            MessageForwardNotAllowed,
            {"target_module": "telegram", "target_chat_id": "201"},
        ),
    ],
)
async def test_batch_actions_report_individual_failures(
    telegram_websocket: tuple[MessengerHub, Mock, Any],
    command: str,
    method: str,
    denied: type[MessengerError],
    fields: dict[str, Any],
) -> None:
    _, module, client = telegram_websocket
    operation = getattr(module, method)
    operation.side_effect = [denied(), TimeoutError(), None]
    await client.send_json(
        {
            "id": 1,
            "type": f"chatassistant/messenger/{command}",
            "module": "telegram",
            "chat_id": "200",
            "message_ids": ["10", "10", "11", "12"],
            **fields,
        }
    )
    response = await client.receive_json()
    assert response["success"] is True
    assert response["result"]["results"] == [
        {"id": "10", "ok": False, "error": "not_allowed"},
        {"id": "11", "ok": False, "error": "failed"},
        {"id": "12", "ok": True},
    ]
    target = (fields["target_chat_id"],) if fields else ()
    assert operation.await_args_list == [
        call("200", mid, *target) for mid in ("10", "11", "12")
    ]


@pytest.mark.usefixtures("german")
async def test_copy_many_reports_missing_and_formats_media_placeholder(
    telegram_websocket: tuple[MessengerHub, Mock, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hub, module, client = telegram_websocket
    read_archive = AsyncMock(
        return_value=[
            {
                "id": "11",
                "sender": "Test sender",
                "text": "Test message",
                "ts": "2026-01-01",
            },
            {"id": "10", "out": True, "media": "photo"},
        ]
    )
    monkeypatch.setattr(hub.archive, "async_get_messages_by_ids", read_archive)
    await client.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/copy_many",
            "module": "telegram",
            "chat_id": "200",
            "message_ids": ["10", "12", "11", "11"],
        }
    )
    response = await client.receive_json()
    assert response["result"] == {
        "text": "Ich: [photo]\n[2026-01-01] Test sender: Test message",
        "count": 2,
        "missing": ["12"],
    }
    read_archive.assert_awaited_once_with("telegram", "200", ["10", "12", "11"])
    assert module.mock_calls == []


async def test_chats_websocket_keeps_working_module_when_others_fail(
    hass: HomeAssistant, telegram_websocket: tuple[MessengerHub, Mock, Any],
) -> None:
    hub, telegram, client = telegram_websocket
    telegram.async_list_chats.return_value = [{"module": "telegram", "id": "200"}]
    timed_out = Mock(spec=WahaWhatsAppModule, key="whatsapp", capabilities=frozenset())
    timed_out.async_list_chats.side_effect = TimeoutError
    broken = Mock(spec=SignalModule, key="signal", capabilities=frozenset())
    broken.async_list_chats.side_effect = OSError("test failure")
    hub.modules.update(whatsapp=timed_out, signal=broken)

    runtime = SimpleNamespace(session_manager=None, archived_chats=ArchivedChats(hass))
    with patch(
        "custom_components.chatassistant.websocket_messenger.get_runtime_data",
        return_value=runtime,
    ):
        await client.send_json({"id": 1, "type": "chatassistant/messenger/chats"})
        result = (await client.receive_json())["result"]
    assert [chat["id"] for chat in result["chats"]] == ["200"]
    assert result["errors"] == {"whatsapp": "TimeoutError", "signal": "OSError"}


async def test_hub_drops_pending_contact_event_after_module_replacement(
    hass: HomeAssistant,
) -> None:
    hub = MessengerHub(hass)
    started = asyncio.Event()
    replaced = asyncio.Event()
    events: list[dict[str, Any]] = []

    async def download(chat_id: str, message_id: str) -> tuple[bytes, str]:
        assert (chat_id, message_id) == ("200", "10")
        started.set()
        await replaced.wait()
        return (
            b"BEGIN:VCARD\r\nFN:Test contact\r\nTEL:+12025550101\r\nEND:VCARD\r\n",
            "text/vcard",
        )

    original = Mock(spec=TelegramUserModule)
    original.async_get_media.side_effect = download
    hub.modules["telegram"] = original
    with patch(
        "custom_components.chatassistant.messenger.async_dispatcher_send",
        side_effect=lambda _hass, _signal, event: events.append(event),
    ):
        hub.emit(
            {
                "type": "message",
                "module": "telegram",
                "chat": {"id": "200"},
                "message": {"id": 10, "file": {"name": "test.vcf"}},
            }
        )
        await asyncio.wait_for(started.wait(), 2)
        hub.modules["telegram"] = Mock(spec=TelegramUserModule)
        replaced.set()
        await hass.async_block_till_done(wait_background_tasks=True)
        assert events == []


async def test_hub_handles_archive_lookup_errors_and_bounds_deleted_history(
    hass: HomeAssistant,
    deletion_hub: MessengerHub,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    hub = deletion_hub
    module = Mock(spec=TelegramUserModule, status=STATUS_CONNECTED)
    module.async_missing_messages.side_effect = ValueError("test lookup failure")
    hub.modules["telegram"] = module
    cached = {"module": "telegram", "chat_id": "200", "id": 10, "ts": NOW, "cursor": 10}
    archive = AsyncMock(return_value=[{**cached, "deleted": True}])
    monkeypatch.setattr(hub.archive, "async_get_messages", archive)
    await hub.async_recheck_archive([cached])
    assert not hub.is_deleted("telegram", "200", 10)
    module.async_missing_messages.assert_awaited_once_with("200", ["10"])
    assert "test lookup failure" not in caplog.text

    hub.visible_message(cached, remember=True)
    hub.emit_deleted("telegram", "200", 10)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await hub.async_deleted_history("telegram", "200", 10, "opaque", []) == []
    archive.assert_not_awaited()
    assert await hub.async_deleted_history("telegram", "200", 10, "10", []) == [
        {**cached, "deleted": True}
    ]
    archive.assert_awaited_once_with("telegram", "200", 10, NOW + 1, deleted_only=True)


async def test_hub_suppresses_updates_for_deleted_messages(
    hass: HomeAssistant,
    deletion_hub: MessengerHub,
) -> None:
    hub = deletion_hub
    hub.emit_deleted("telegram", "200", 10)
    with patch.object(hub, "emit") as publish:
        hub.emit_reactions("telegram", "200", 10, ReactionState())
        hub.emit_edit("telegram", "200", 10, "edited text", None)
        hub.emit_poll_update("telegram", "200", 10, {"question": "Test poll?"})
        publish.assert_not_called()
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_hub_marks_poll_update_in_archive_and_notifies_card(
    hass: HomeAssistant,
    deletion_hub: MessengerHub,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hub = deletion_hub
    hub.archive.configure(enabled=True, retention_days=7)
    update_archive = AsyncMock()
    monkeypatch.setattr(hub.archive, "async_update_poll", update_archive)
    poll = {"question": "Test poll?", "total_votes": 2}
    with patch.object(hub, "emit") as publish:
        hub.emit_poll_update("telegram", "200", 10, poll)
        publish.assert_called_once_with(
            {
                "type": "poll_update",
                "module": "telegram",
                "chat_id": "200",
                "message_id": 10,
                "poll": poll,
            }
        )
    await hass.async_block_till_done(wait_background_tasks=True)
    update_archive.assert_awaited_once_with("telegram", "200", "10", poll)


async def test_search_all_websocket_reports_per_source_failures(
    telegram_websocket: tuple[MessengerHub, Mock, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hub, telegram, client = telegram_websocket
    telegram.async_search_all.side_effect = TimeoutError
    whatsapp = Mock(spec=WahaWhatsAppModule, status=STATUS_CONNECTED)
    whatsapp.async_search_all.side_effect = MessengerError("test search failed")
    hub.modules.update(
        whatsapp=whatsapp,
        signal=Mock(spec=SignalModule, status=STATUS_STARTING),
    )
    archive_search = AsyncMock(side_effect=OSError)
    monkeypatch.setattr(hub.archive, "async_search", archive_search)
    await client.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/search_all",
            "query": "Test",
            "modules": ["telegram", "whatsapp", "signal"],
            "before": str(NOW),
        }
    )
    response = await client.receive_json()
    assert response["success"] is True
    assert response["result"]["messages"] == []
    assert response["result"]["errors"] == {
        "telegram": "timeout",
        "whatsapp": "test search failed",
        "signal": STATUS_STARTING,
        "archive": "OSError",
    }
    telegram.async_search_all.assert_awaited_once_with("Test", 90, before=NOW)


async def test_missing_open_chat_reply_times_out_and_pairing_qr_stays_available(
    telegram_websocket: tuple[MessengerHub, Mock, Any],
) -> None:
    hub, _, client = telegram_websocket
    module = Mock(spec=WahaWhatsAppModule)
    module.async_open_chat.side_effect = TimeoutError
    module.async_get_qr.return_value = "data:image/png;base64,dGVzdA=="
    hub.modules["whatsapp"] = module

    await client.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/new_chat",
            "module": "whatsapp",
            "address": "+12025550101",
        }
    )
    response = await client.receive_json()
    assert response["error"]["code"] == "timeout"
    module.async_open_chat.assert_awaited_once_with("+12025550101")

    await client.send_json(
        {"id": 2, "type": "chatassistant/messenger/qr", "module": "whatsapp"}
    )
    assert (await client.receive_json())["result"] == {
        "qr": "data:image/png;base64,dGVzdA=="
    }
    module.async_get_qr.assert_awaited_once()


async def test_import_websocket_reports_invalid_archive(
    telegram_websocket: tuple[MessengerHub, Mock, Any],
) -> None:
    _, _, client = telegram_websocket
    await client.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/archive/import_whatsapp",
            "filename": "test.txt",
            "content_base64": "%%%",
        }
    )
    response = await client.receive_json()
    assert response["success"] is False
    assert response["error"]["code"] == "invalid_export"


async def test_tgs_sticker_websocket_sends_attachment_and_emits_message(
    telegram_websocket: tuple[MessengerHub, Mock, Any],
) -> None:
    hub, module, client = telegram_websocket
    message = {"id": 10, "chat_id": "200", "module": "telegram", "out": True}
    module.async_send_sticker.side_effect = [
        message,
        messenger_action_error("messenger_sticker_format"),
    ]
    request = {
        "id": 1,
        "type": "chatassistant/messenger/send_sticker",
        "module": "telegram",
        "chat_id": "200",
        "filename": "test.tgs",
        "content_base64": "H4sI",
        "reply_to": "9",
    }
    with patch.object(hub, "emit", wraps=hub.emit) as publish:
        await client.send_json(request)
        response = await client.receive_json()
        assert response["result"]["message"] == message
        chat_id, media, reply_to = module.async_send_sticker.await_args.args
        assert (chat_id, reply_to) == ("200", "9")
        assert (media.filename, media.mime, media.kind) == (
            "test.tgs",
            TGS_MIME,
            "sticker",
        )
        publish.assert_called_once_with(
            {"type": "sent", "module": "telegram", "message": message}
        )

        await client.send_json({**request, "id": 2})
        response = await client.receive_json()
        assert response["error"]["code"] == "messenger_error"
        publish.assert_called_once()


@pytest.mark.parametrize(
    "failure", ["", "deleted", "empty_text", "oversize", "empty_attachment"]
)
async def test_batch_cross_messenger_forward_validates_original_and_attachment(
    telegram_websocket: tuple[MessengerHub, Mock, Any],
    failure: str,
) -> None:
    hub, source, client = telegram_websocket
    destination = Mock(
        spec=SignalModule,
        key="signal",
        status=STATUS_CONNECTED,
        capabilities=frozenset({"media_send", "voice_send"}),
    )
    destination.async_send_media.return_value = None
    hub.modules["signal"] = destination
    original = MessengerMessage(
        module="telegram",
        chat_id="200",
        id=10,
        text="",
        out=False,
        deleted=failure == "deleted",
        media=[]
        if failure == "empty_text"
        else [
            MessageMedia("voice", {"size": 10**9} if failure == "oversize" else None)
        ],
    )
    source.async_get_forward_source.return_value = original
    source.async_get_media.return_value = (
        b"" if failure == "empty_attachment" else b"audio",
        "bad-mime",
    )
    await client.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/forward_many",
            "module": "telegram",
            "chat_id": "200",
            "message_ids": ["10"],
            "target_module": "signal",
            "target_chat_id": "201",
        }
    )
    response = await client.receive_json()
    if failure:
        assert response["result"]["results"] == [
            {"id": "10", "ok": False, "error": "not_allowed"}
        ]
        destination.async_send_media.assert_not_awaited()
    else:
        assert response["result"]["results"] == [{"id": "10", "ok": True}]
        chat_id, media, caption = destination.async_send_media.await_args.args
        assert (chat_id, caption) == ("201", "")
        assert (media.filename, media.mime, media.kind, media.data) == (
            "file.octet-stream",
            "application/octet-stream",
            "voice",
            b"audio",
        )
    if failure not in {"", "empty_attachment"}:
        source.async_get_media.assert_not_awaited()


async def test_discord_reaction_detail_failure_is_sanitized(
    telegram_websocket: tuple[MessengerHub, Mock, Any],
) -> None:
    hub, _, client = telegram_websocket
    module = Mock(
        spec=DiscordModule, key="discord", capabilities=frozenset({"reactions"})
    )
    module.async_reaction_details.side_effect = ValueError("private gateway response")
    hub.modules["discord"] = module
    await client.send_json(
        {
            "id": 1,
            "type": "chatassistant/messenger/reaction_details",
            "module": "discord",
            "chat_id": "200",
            "message_id": "10",
            "emoji": "👍",
        }
    )
    response = await client.receive_json()
    assert response["error"]["code"] == "messenger_error"
    assert "private gateway response" not in response["error"]["message"]
    module.async_reaction_details.assert_awaited_once_with("200", "10", "👍")


async def test_hub_keeps_message_when_contact_attachment_download_fails(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
) -> None:
    hub = MessengerHub(hass)
    module = Mock(spec=TelegramUserModule)
    module.async_get_media.side_effect = OSError("private gateway response")
    hub.modules["telegram"] = module
    message = {
        "module": "telegram",
        "chat_id": "200",
        "id": 10,
        "file": {"name": "test.vcf"},
    }
    await hub.async_attach_contacts([message])
    assert message["file"] == {"name": "test.vcf"}
    assert "contact" not in message
    assert "private gateway response" not in caplog.text
    module.async_get_media.assert_awaited_once_with("200", "10")


async def test_hub_ignores_gateway_events_after_stop(hass: HomeAssistant) -> None:
    hub = MessengerHub(hass)
    await hub.async_stop()
    with patch(
        "custom_components.chatassistant.messenger.async_dispatcher_send"
    ) as publish:
        hub.emit({"type": "status", "key": "telegram", "status": STATUS_CONNECTED})
    publish.assert_not_called()
