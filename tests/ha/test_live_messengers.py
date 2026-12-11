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
from unittest.mock import AsyncMock, MagicMock, Mock, patch

from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_STARTING,
    MessageEditNotAllowed,
    MessageMedia,
    MessengerMessage,
    MessengerModule,
    MessengerPresence,
    ReactionState,
)
from custom_components.chatassistant.messenger.discord import (
    PRESENCE_INTENT,
    DiscordModule,
)
from custom_components.chatassistant.messenger.matrix import MatrixModule
from custom_components.chatassistant.messenger.signal_cli import SignalModule
from custom_components.chatassistant.messenger.telegram_user import TelegramUserModule
from custom_components.chatassistant.messenger.whatsapp_waha import WahaWhatsAppModule
from custom_components.chatassistant.websocket_messenger import (
    async_setup_messenger_websocket,
)
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

NOW = 1764680000


@pytest.mark.parametrize(
    ("module", "expected"),
    [
        (
            DiscordModule,
            {"edit", "media_send", "presence", "reactions", "typing", "voice_send"},
        ),
        (
            MatrixModule,
            {
                "edit",
                "media_send",
                "presence",
                "reactions",
                "read_receipts",
                "typing",
                "voice_send",
            },
        ),
        (
            SignalModule,
            {"media_send", "reactions", "read_receipts", "typing", "voice_send"},
        ),
        (
            TelegramUserModule,
            {
                "edit",
                "media_send",
                "presence",
                "reactions",
                "read_receipts",
                "typing",
                "voice_send",
            },
        ),
        (
            WahaWhatsAppModule,
            {
                "edit",
                "media_send",
                "presence",
                "reactions",
                "read_receipts",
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
        gateway.return_value = {"timestamp": now_ms + 1000}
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
                return_value={"timestamp": stamp + 1000},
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
    hass.data["chatassistant"] = {"messenger_hub": hub}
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
    hub = Mock(spec=MessengerHub)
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
    hub = Mock(spec=MessengerHub)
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
    hub = Mock(spec=MessengerHub)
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
    hub = Mock(spec=MessengerHub)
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
    hub = Mock(spec=MessengerHub)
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

    hub = Mock(spec=MessengerHub)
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
    hub = Mock(spec=MessengerHub)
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
    hub = Mock(spec=MessengerHub)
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
    module = MatrixModule(hass, Mock(spec=MessengerHub), {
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


async def test_react_websocket_permissions(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    assert await async_setup_component(hass, "websocket_api", {})
    hub = MessengerHub(hass)
    module = Mock(spec=WahaWhatsAppModule)
    module.capabilities = frozenset({"reactions"})
    module.key = "whatsapp"
    hub.modules["whatsapp"] = module
    hass.data["chatassistant"] = {"messenger_hub": hub}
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
    hass.data["chatassistant"] = {"messenger_hub": hub}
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
    hass.data["chatassistant"] = {"messenger_hub": hub}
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
        return web.json_response({"timestamp": str(NOW * 1000 + 30)})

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
            "media_send", "reactions", "read_receipts", "typing", "voice_send",
        ]
        whatsapp_capabilities = sorted([*expected_capabilities, "edit", "presence"])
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
