"""Unit tests for the WhatsApp (WAHA) messenger module without network access."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Coroutine
import json
import logging
from pathlib import Path
import sqlite3
from time import time
from typing import Any, Self
from unittest.mock import AsyncMock, MagicMock, call, patch

import aiohttp
import pytest

from custom_components.chatassistant.const import MESSENGER_MEDIA_MAX_BYTES
from custom_components.chatassistant.messenger import MessengerHub, whatsapp_waha
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_PAIRING,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    GroupManagementUnsupportedError,
    MemberTagUnsupportedError,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    OutgoingMedia,
)
from custom_components.chatassistant.messenger.whatsapp_waha import (
    ACK_READ,
    PRESENCE_CACHE,
    REACTION_CACHE,
    SEARCH_SCAN,
    WahaClient,
    WahaNotFoundError,
    WahaWhatsAppModule,
    _chat_kind,
    _file_info,
    _is_forwarded,
    _iso,
    _media_kind,
    _preview,
    _reactor_id,
    _reply,
    _sender_name,
    _shared_contact,
    _skip_chat,
    async_test_connection,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

pytestmark = pytest.mark.usefixtures("german_texts")


def _make_module() -> tuple[WahaWhatsAppModule, MagicMock]:
    hass = MagicMock()
    hub = MagicMock()
    hub.is_deleted.return_value = False
    mod = WahaWhatsAppModule(hass, hub, "http://127.0.0.1:3000", "key", "default")
    return mod, hub


def test_whatsapp_pure_helpers() -> None:
    """Test chat kind, skip rules, media kind, forward, reply, and sender helpers."""
    assert _iso(0) == "1970-01-01T00:00:00+00:00"
    assert _iso("invalid") is None

    assert _skip_chat("") is True
    assert _skip_chat("status@broadcast") is True
    assert _skip_chat("15550000001@c.us") is False

    assert _chat_kind("15550000001@c.us") == "user"
    assert _chat_kind("120363000000@g.us") == "group"
    assert _chat_kind("12345@newsletter") == "channel"

    assert _media_kind({"hasMedia": False}) is None
    assert _media_kind({"hasMedia": True, "media": {"mimetype": "image/webp"}}) == "sticker"
    assert _media_kind({"hasMedia": True, "media": {"mimetype": "image/jpeg"}}) == "photo"
    assert _media_kind({"hasMedia": True, "media": {"mimetype": "video/mp4"}}) == "video"
    assert _media_kind({"hasMedia": True, "media": {"mimetype": "audio/ogg; codecs=opus"}}) == "voice"
    assert _media_kind({"hasMedia": True, "media": {"mimetype": "audio/mpeg"}}) == "audio"
    assert _media_kind({"hasMedia": True, "media": {"mimetype": "application/pdf"}}) == "document"
    assert _media_kind({"hasMedia": True, "media": {}}) == "other"

    assert _is_forwarded({"isForwarded": True}) is True
    assert (
        _is_forwarded(
            {"_data": {"Message": {"extendedTextMessage": {"contextInfo": {"forwardingScore": 2}}}}}
        )
        is True
    )
    assert _is_forwarded({"forwardingScore": 0}) is False

    assert _file_info({"hasMedia": True, "media": {"mimetype": "image/png"}}) is None
    assert _file_info(
        {"hasMedia": True, "media": {"mimetype": "application/pdf", "filename": "a.pdf"}}
    ) == {"name": "a.pdf", "size": 0, "mime": "application/pdf"}

    assert _reply({"replyTo": {"id": "m1", "body": "Orig", "participant": "1555@c.us"}}) == {
        "id": "m1",
        "text": "Orig",
        "sender": "1555",
    }
    assert _reply({"replyTo": {}}) is None

    assert _sender_name({"notifyName": "Alice"}) == "Alice"
    assert _sender_name({"_data": {"Info": {"PushName": "Bob"}}}) == "Bob"
    assert _sender_name({"participant": "1555@c.us"}) == "1555"

    assert _reactor_id("1555@s.whatsapp.net") == "1555@c.us"
    assert _preview({"body": "Hi", "hasMedia": True, "media": {"mimetype": "image/png"}}) == "📷 Hi"


@pytest.mark.asyncio
async def test_whatsapp_handle_events_and_malformed_data() -> None:
    """Test message, reaction, edit, revocation, presence, ack, and broken events."""
    mod, hub = _make_module()
    chat_id = "15550000002@c.us"
    msg_id = f"false_{chat_id}_ABC1"

    # Incoming message with forward + reply
    await mod._handle_event(
        {
            "event": "message.any",
            "session": "default",
            "payload": {
                "id": msg_id,
                "from": chat_id,
                "fromMe": False,
                "timestamp": 1700000000,
                "body": "Hello",
                "notifyName": "Bob",
                "isForwarded": True,
                "replyTo": {"id": "prev", "body": "Q", "participant": "15550000001@c.us"},
            },
        }
    )
    hub.emit.assert_called()
    emitted = hub.emit.call_args.args[0]
    assert emitted["message"]["forwarded"] is True
    assert emitted["message"]["reply"]["text"] == "Q"

    # Reaction
    await mod._handle_event(
        {
            "event": "message.reaction",
            "payload": {
                "from": chat_id,
                "fromMe": False,
                "notifyName": "Bob",
                "reaction": {"messageId": msg_id, "text": "👍"},
            },
        }
    )
    hub.emit_reactions.assert_called_once()

    # Edit
    await mod._handle_event(
        {
            "event": "message.edited",
            "session": "default",
            "payload": {
                "id": f"false_{chat_id}_EDIT1",
                "editedMessageId": "ABC1",
                "body": "Hello edited",
                "editedAt": 1700000060,
            },
        }
    )
    hub.emit_edit.assert_called_once()

    # Revoke
    await mod._handle_event(
        {
            "event": "message.revoked",
            "session": "default",
            "payload": {
                "revokedMessageId": "ABC1",
                "before": {
                    "id": msg_id,
                    "from": chat_id,
                    "fromMe": False,
                    "timestamp": 1700000000,
                    "body": "Hello edited",
                },
            },
        }
    )
    hub.emit_deleted.assert_called_once()

    # Presence and read ack
    await mod._handle_event(
        {
            "event": "presence.update",
            "session": "default",
            "payload": {
                "id": chat_id,
                "presences": [
                    {"participant": chat_id, "lastKnownPresence": "online", "lastSeen": 1700000100}
                ],
            },
        }
    )
    hub.emit_presence.assert_called_once()

    await mod._handle_event(
        {
            "event": "message.ack",
            "payload": {"fromMe": True, "ack": ACK_READ, "to": chat_id, "id": "m_out"},
        }
    )
    assert hub.emit.call_args.args[0]["type"] == "read"

    # Broken/skipped events do not raise
    await mod._handle_event({"event": "message.any", "payload": {"from": "status@broadcast"}})
    await mod._handle_event({"event": "message.edited", "session": "default", "payload": {"id": "bad"}})
    await mod._handle_event({"event": "message.revoked", "session": "default", "payload": {}})


@pytest.mark.asyncio
async def test_whatsapp_mocked_send_and_errors() -> None:
    """Test mocked WAHA HTTP requests and disconnected/invalid-forward error paths."""
    mod, _ = _make_module()
    with pytest.raises(MessengerError):
        mod._require_connected()

    mod.status = "connected"
    with pytest.raises(MessengerError):
        mod._check_forward_id("1555@c.us", "bad_id")

    mod._client.request = AsyncMock(
        return_value={"id": "true_15550000002@c.us_NEW1", "timestamp": 1700000200}
    )
    sent = await mod.async_send_text("15550000002@c.us", "Hi WA")
    assert sent["id"] == "true_15550000002@c.us_NEW1"
    mod._client.request.assert_awaited_once()


class _FakeWahaResp:
    def __init__(
        self,
        status: int = 200,
        json_data: Any = None,
        *,
        text_data: str = "",
        body: bytes = b"",
        content_type: str = "application/json",
        content_length: int | None = None,
    ) -> None:
        self.status = status
        self._json_data = json_data
        self._text = text_data
        self._body = body
        self.content_type = content_type
        self.content_length = content_length

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self) -> Any:
        return self._json_data

    async def text(self) -> str:
        return self._text

    async def read(self) -> bytes:
        return self._body


class _FakeWahaWS:
    def __init__(self, messages: list[Any]) -> None:
        self._messages = list(messages)

    def __aiter__(self) -> Self:
        return self

    async def __anext__(self) -> Any:
        if not self._messages:
            raise StopAsyncIteration
        return self._messages.pop(0)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


@pytest.mark.asyncio
async def test_waha_client_session_run_and_presence_loop() -> None:
    """Test WahaClient errors/raw, async_test_connection, _ensure_session, _run, _listen, and presence loop."""
    assert _preview(None) == ""
    assert (
        _shared_contact(
            {"body": "BEGIN:VCARD\nFN:Alice\nTEL:+15550001\nEND:VCARD"},
            {"contactsArrayMessage": {"contacts": [{"vcard": "BEGIN:VCARD\nFN:Bob\nTEL:+15550002\nEND:VCARD"}]}},
        )
        is not None
    )

    hass = MagicMock()
    client = WahaClient(hass, "http://127.0.0.1:3000", "secret")
    session = MagicMock()
    session.request = MagicMock(
        side_effect=[
            _FakeWahaResp(401),
            _FakeWahaResp(404),
            _FakeWahaResp(500, text_data="boom"),
            _FakeWahaResp(200, content_length=MESSENGER_MEDIA_MAX_BYTES + 1),
            _FakeWahaResp(200, body=b"IMG", content_type="image/png"),
            _FakeWahaResp(200, text_data="ok", content_type="text/plain"),
            _FakeWahaResp(200, json_data=[]),
        ]
    )
    with patch(
        "custom_components.chatassistant.messenger.whatsapp_waha.async_get_clientsession",
        return_value=session,
    ):
        with pytest.raises(MessengerError, match="API key"):
            await client.request("GET", "/a")
        with pytest.raises(WahaNotFoundError):
            await client.request("GET", "/b")
        with pytest.raises(MessengerError, match="WAHA error 500"):
            await client.request("GET", "/c")
        with pytest.raises(MessengerError, match="File too large"):
            await client.request("GET", "/d", raw=True)
        assert await client.request("GET", "/e", raw=True) == (b"IMG", "image/png")
        assert await client.request("GET", "/f") == "ok"
        await async_test_connection(hass, "http://127.0.0.1:3000", "secret")

    err_sess = MagicMock()
    err_sess.request = MagicMock(side_effect=aiohttp.ClientError("offline"))
    with (
        patch(
            "custom_components.chatassistant.messenger.whatsapp_waha.async_get_clientsession",
            return_value=err_sess,
        ),
        pytest.raises(MessengerError, match="WAHA not reachable"),
    ):
        await client.request("GET", "/down")

    # _ensure_session: 404 creates session, STOPPED -> start, FAILED -> restart, sets _own_jids
    mod, _ = _make_module()
    mod._set_status("FAILED")
    mod._set_status("FAILED")  # no-op branch
    mod._client.request = AsyncMock(
        side_effect=[
            WahaNotFoundError("missing"),
            {"status": "STOPPED"},
            {},
            {"status": "WORKING", "me": {"id": "15550000001@s.whatsapp.net", "lid": "999@lid"}},
        ]
    )
    await mod._ensure_session()
    assert mod.status == STATUS_CONNECTED
    assert "15550000001@c.us" in mod._own_jids

    # _run + _listen: working WS (TEXT + CLOSED) -> ClientError -> MessengerError(non-key) -> MessengerError(API key) break
    mod._stopping = False
    mod._subscribe_presence = False
    # Status read after the handshake
    mod._client.request = AsyncMock(return_value={"status": "WORKING"})
    ws_conn = _FakeWahaWS(
        [
            MagicMock(type=aiohttp.WSMsgType.TEXT, data=json.dumps({"event": "session.status", "payload": {"status": "WORKING"}})),
            MagicMock(type=aiohttp.WSMsgType.CLOSED, data=None),
        ]
    )
    ws_sess = MagicMock()
    ws_sess.ws_connect = MagicMock(
        side_effect=[
            ws_conn,
            aiohttp.ClientError("ws drop"),
        ]
    )
    mod._ensure_session = AsyncMock(  # type: ignore[method-assign]
        side_effect=[
            None,
            None,
            MessengerError("gateway error"),
            MessengerError("WAHA rejected the API key"),
        ]
    )
    with (
        patch(
            "custom_components.chatassistant.messenger.whatsapp_waha.async_get_clientsession",
            return_value=ws_sess,
        ),
        patch("custom_components.chatassistant.messenger.whatsapp_waha.asyncio.sleep", AsyncMock()),
    ):
        await mod._run()
    assert mod.status == STATUS_UNAUTHORIZED
    assert mod.error == "invalid_api_key"

    # _async_subscribe_presences generation reset, MessengerError catch, and PRESENCE_CACHE eviction
    mod.status = STATUS_CONNECTED
    mod._presence_generation = 0
    mod._presence_chats = {f"1555{i:07d}@c.us": None for i in range(PRESENCE_CACHE + 2)}
    req_calls = 0

    async def _pres_req(*_args: Any, **_kwargs: Any) -> None:
        nonlocal req_calls
        req_calls += 1
        await asyncio.sleep(0)
        if req_calls == 1:
            raise MessengerError("sub fail")
        if req_calls == PRESENCE_CACHE + 2:
            mod._presence_generation = 1
            mod._presence_wakeup.set()
        elif req_calls > PRESENCE_CACHE + 2:
            mod.status = "STOPPED"

    mod._client.request = _pres_req  # type: ignore[method-assign]
    mod._presence_wakeup.set()
    task = asyncio.create_task(mod._async_subscribe_presences())
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_waha_events_polls_group_events_and_caches() -> None:
    """Test message.any edits/revokes, group events, polls, poll.vote, reaction history, and caches."""
    mod, hub = _make_module()
    hub.archive.enabled = False
    gid = "120363000001@g.us"
    cid = "15550000002@c.us"
    mod._own_jids = {"15550000001@c.us"}

    # message.any editedMessageId & revokedMessageId forwarding
    await mod._handle_event(
        {
            "event": "message.any",
            "session": "default",
            "payload": {"id": f"false_{cid}_E1", "editedMessageId": "E0", "body": "ed", "editedAt": 1700000001},
        }
    )
    await mod._handle_event(
        {
            "event": "message.any",
            "session": "default",
            "payload": {"revokedMessageId": "E0", "from": cid},
        }
    )
    # _handle_presence skipped channel, invalid item, own jid
    await mod._handle_event({"event": "presence.update", "payload": {"id": "1@newsletter"}})
    await mod._handle_event(
        {
            "event": "presence.update",
            "payload": {"id": cid, "presences": ["bad", {"participant": "15550000001@c.us", "lastKnownPresence": "online"}]},
        }
    )

    # _message with mentions, subtypes, poll, expiration, revoked
    for sub in ("add", "remove", "promote", "subject", "description"):
        msg = mod._message(
            {
                "id": f"false_{gid}_{sub}",
                "from": gid,
                "timestamp": 1700000000,
                "subtype": sub,
                "notifyName": "Alice",
                "_data": {
                    "mentionedIds": ["15550000002@c.us"],
                    "Message": {"extendedTextMessage": {"contextInfo": {"mentionedJid": ["15550000003@c.us"], "expiration": 86400}}},
                },
            },
            gid,
        )
        assert msg.group_event is not None

    poll_msg = mod._message(
        {
            "id": f"true_{gid}_POLL1",
            "from": gid,
            "fromMe": True,
            "timestamp": 1700000010,
            "poll": {"name": "Drink?", "options": [{"id": "0", "optionName": "Tea"}, "Coffee"]},
        },
        gid,
    )
    assert poll_msg.text == "Drink?"
    rev_msg = mod._message({"id": f"false_{gid}_REV1", "timestamp": 1700000020, "type": "revoked"}, gid)
    assert rev_msg.deleted is True

    # poll.vote with explicit options & archive lookup fallback & selectedOptions
    await mod._handle_event({"event": "poll.vote", "payload": {"chatId": "status@broadcast", "pollId": "p"}})
    await mod._handle_event({"event": "poll.vote", "payload": {"pollId": ""}})
    await mod._handle_event(
        {
            "event": "poll.vote",
            "payload": {
                "pollId": f"true_{gid}_POLL1",
                "fromMe": True,
                "poll": {"options": [{"id": "0", "text": "Tea", "votes": 2, "voted": True}]},
            },
        }
    )
    hub.archive.enabled = True
    hub.archive.async_get_poll = AsyncMock(
        return_value={"id": "p_arch", "question": "Arch?", "options": [{"id": "0", "text": "Yes", "votes": 0, "voted": False}]}
    )
    await mod._handle_event(
        {
            "event": "poll.vote",
            "payload": {"pollId": f"true_{gid}_ARCH1", "fromMe": True, "selectedOptions": [{"id": "0"}]},
        }
    )
    hub.emit_poll_update.assert_called()

    # group.v2 events: skipped, unknown participant event, description change, empty update
    await mod._handle_event({"event": "group.v2.participants", "payload": {"chatId": "status@broadcast"}})
    await mod._handle_event({"event": "group.v2.participants", "payload": {"chatId": gid, "type": "unknown"}})
    await mod._handle_event({"event": "group.v2.update", "payload": {"chatId": gid, "group": {"description": "Rules"}}})
    await mod._handle_event({"event": "group.v2.update", "payload": {"chatId": gid, "group": {}}})

    # _handle_edit deleted/duplicate + cache eviction for _edits, _message_ids, _reactions, _polls
    hub.is_deleted.return_value = True
    await mod._handle_edit({"id": f"false_{cid}_D1", "editedMessageId": "D0", "body": "x", "editedAt": 100})
    hub.is_deleted.return_value = False
    await mod._handle_edit({"id": f"false_{cid}_D2", "editedMessageId": "D2", "body": "x", "editedAt": 200})
    await mod._handle_edit({"id": f"false_{cid}_D2", "editedMessageId": "D2", "body": "x", "editedAt": 200})

    for idx in range(REACTION_CACHE + 2):
        await mod._handle_edit({"id": f"false_{cid}_ED{idx}", "editedMessageId": f"M{idx}", "body": "e", "editedAt": 1000 + idx})
        mod._message({"id": f"false_{cid}_MSG{idx}", "timestamp": 1000 + idx, "body": "hi"}, cid)
        mod._apply_reaction(cid, f"false_{cid}_RX{idx}", "1555@c.us", "👍", "A")
        mod._remember_poll(cid, f"P{idx}", {"id": f"P{idx}", "question": "q", "options": []})
    assert len(mod._edits) == REACTION_CACHE
    assert len(mod._message_ids) == REACTION_CACHE
    assert len(mod._reactions) == REACTION_CACHE
    assert len(mod._polls) == REACTION_CACHE

    # _load_reactions malformed entries & empty reaction removal
    mod._load_reactions(
        "m1",
        [
            "bad",
            {"key": "bad"},
            {"key": {"remoteJid": "status@broadcast"}},
            {"key": {"participant": cid}, "text": ""},
        ],
        None,
    )


@pytest.mark.asyncio
async def test_waha_actions_media_groups_polls_location_and_errors() -> None:
    """Test WAHA get_messages, send/mentions, participants, chat_info, disappearing/tags, poll vote, location, edit/delete/fwd, media, QR."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    hub.archive.enabled = False
    cid = "15550000002@c.us"
    gid = "120363000001@g.us"
    mid = f"true_{cid}_M1"
    mod._own_jids = {"15550000001@c.us"}

    # async_get_messages cursor + _sent fallback reply + mentions
    with pytest.raises(MessengerError, match="Invalid cursor"):
        await mod.async_get_messages(cid, 10, "not-int")
    mod._client.request = AsyncMock(return_value=[])
    assert await mod.async_get_messages(cid, 10, "1700000000") == []

    mod._client.request = AsyncMock(return_value={"id": mid, "timestamp": 100})
    sent = await mod.async_send_text(cid, "hi", reply_to="prev_id", mentions=[{"id": cid}])
    assert sent["reply"] == {"id": "prev_id", "text": "", "sender": ""}

    # async_react mismatched remove early return
    await mod.async_react(cid, "unreacted_msg", "👍", remove=True)

    # async_list_participants + async_chat_info
    assert await mod.async_list_participants("status@broadcast") == []
    assert (await mod.async_list_participants(cid))[0]["id"] == cid
    mod._client.request = AsyncMock(side_effect=[MessengerError("fail"), "not-list"])
    assert await mod.async_list_participants(gid) == []
    assert await mod.async_list_participants(gid) == []
    mod._client.request = AsyncMock(
        return_value=["bad", {"id": "15550000001@c.us"}, {"id": cid, "name": "Bob"}]
    )
    assert await mod.async_list_participants(gid) == [{"id": cid, "name": "Bob"}]

    mod._client.request = AsyncMock(
        side_effect=[
            MessengerError("chats fail"),
            {"subject": "Fam", "picture": "https://ex/p.jpg", "ephemeralDuration": 86400, "participants": ["bad", {"id": ""}, {"id": "15550000001@c.us", "isSuperAdmin": True}]},
            WahaNotFoundError("no tags"),
        ]
    )
    ginfo = await mod.async_chat_info(gid)
    assert ginfo["avatar"] == "https://ex/p.jpg" and ginfo["chat_timer"] == 86400
    mod._client.request = AsyncMock(side_effect=[[], MessengerError("no grp"), [{"id": cid, "name": "Bob"}]])
    assert (await mod.async_chat_info(gid))["members"] == [{"id": cid, "name": "Bob"}]

    # Disappearing timer & member tags & _require_group_chat errors
    with pytest.raises(GroupManagementUnsupportedError):
        mod._require_group_chat(cid)
    mod._client.request = AsyncMock(side_effect=WahaNotFoundError("no tags"))
    with pytest.raises(MemberTagUnsupportedError):
        await mod.async_set_member_tag(gid, "15550000001@c.us", "VIP")

    # async_vote_poll: missing, by text, invalid option; async_send_location
    with pytest.raises(MessengerError, match="nicht gefunden"):
        await mod.async_vote_poll(gid, "missing_poll", ["0"])
    mod._remember_poll(gid, "poll1", {"id": "poll1", "question": "Q", "options": [{"id": "0", "text": "Yes", "votes": 0, "voted": False}]})
    with pytest.raises(MessengerError, match="Unbekannte Umfrage-Option"):
        await mod.async_vote_poll(gid, "poll1", ["Nope"])
    mod._client.request = AsyncMock(return_value={})
    await mod.async_vote_poll(gid, "poll1", ["Yes"])

    mod._client.request = AsyncMock(return_value={"id": f"true_{cid}_LOC1", "timestamp": 100})
    loc = await mod.async_send_location(cid, 52.5, 13.4, name="Berlin", reply_to="r1")
    assert loc["location"]["lat"] == 52.5

    # Edit / delete / forward / forward_source / typing / contact / sticker / media errors & paths
    mod._client.request = AsyncMock(return_value={"id": "other"})
    with pytest.raises(MessageEditNotAllowed):
        await mod.async_edit_message(cid, mid, "hi")
    with pytest.raises(MessageDeleteNotAllowed):
        await mod.async_delete_message(cid, mid)
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_get_forward_source(cid, mid)

    mod._client.request = AsyncMock(
        return_value={"id": mid, "_data": {"message": {"viewOnceMessageV2": {}}}}
    )
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_get_forward_source(cid, mid)

    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_forward_message(cid, mid, "status@broadcast")
    mod._client.request = AsyncMock(return_value=None)
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_forward_message(cid, mid, cid)

    with pytest.raises(MessengerError):
        await mod.async_send_typing("1@newsletter")

    mod._client.request = AsyncMock(side_effect=WahaNotFoundError("no contact"))
    with pytest.raises(HomeAssistantError):
        await mod.async_send_contact(cid, {"name": "Alice", "numbers": ["+1555"]}, reply_to="r1")

    mod._client.request = AsyncMock(side_effect=WahaNotFoundError("no sticker"))
    with pytest.raises(HomeAssistantError):
        await mod.async_send_sticker(cid, OutgoingMedia(b"webp", "s.webp", "image/webp", "sticker"))

    with patch("custom_components.chatassistant.messenger.whatsapp_waha.async_convert_voice", AsyncMock(return_value=None)):
        mod._client.request = AsyncMock(return_value={"id": mid, "timestamp": 100})
        sent_media = await mod.async_send_media(
            cid, OutgoingMedia(b"wav", "v.wav", "audio/wav", "voice"), "Caption", reply_to="r1"
        )
        assert sent_media["id"] == mid

    # mark_read, get_media (deleted, wrong id, revoked, missing url, too large, ok), get_qr, logout
    mod._client.request = AsyncMock(return_value={})
    await mod.async_mark_read(cid)

    hub.is_deleted.return_value = True
    with pytest.raises(MessengerError):
        await mod.async_get_media(cid, mid)
    hub.is_deleted.return_value = False

    mod._client.request = AsyncMock(
        side_effect=[
            {"id": "wrong"},
            {"id": mid, "type": "revoked", "timestamp": 1},
            {"id": mid, "media": {}},
            {"id": mid, "media": {"url": "http://127.0.0.1/files/big.bin", "mimetype": "application/octet-stream"}},
            (b"x" * (MESSENGER_MEDIA_MAX_BYTES + 1), "application/octet-stream"),
            {"id": mid, "media": {"url": "http://127.0.0.1/files/pic.png", "mimetype": "image/png; charset=utf-8"}},
            (b"PNG", "image/png"),
        ]
    )
    for _ in range(4):
        with pytest.raises(MessengerError):
            await mod.async_get_media(cid, mid)
    assert await mod.async_get_media(cid, mid) == (b"PNG", "image/png")

    assert await mod.async_get_qr() is None
    mod.status = STATUS_PAIRING
    mod._client.request = AsyncMock(return_value=(b"QR", "image/png"))
    qr = await mod.async_get_qr()
    assert qr is not None and qr.startswith("data:image/png;base64,")

    mod._client.request = AsyncMock(return_value={})
    await mod.async_logout()


WAHA_CONTACT = "15550000002@c.us"
WAHA_GROUP = "120363000001@g.us"
WAHA_GROUP_PATH = "/api/default/groups/120363000001%40g.us"
type ConnectedWaha = tuple[WahaWhatsAppModule, MagicMock, AsyncMock]


@pytest.fixture
def connected_waha() -> ConnectedWaha:
    """Provide a connected module with a simulated REST client."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    request = AsyncMock(return_value={})
    mod._client.request = request
    return mod, hub, request


async def test_waha_handshake_error_privacy(caplog: pytest.LogCaptureFixture) -> None:
    """The socket URL in a handshake error contains the gateway API key."""
    mod, _ = _make_module()
    gateway = MagicMock()
    gateway.request.return_value = _FakeWahaResp(200, json_data={"status": "WORKING"})
    info = MagicMock(real_url="wss://example.org/ws?x-api-key=test-secret")
    gateway.ws_connect.side_effect = aiohttp.WSServerHandshakeError(
        info, (), status=503, message="Unavailable"
    )

    async def stop(delay: float) -> None:
        mod._stopping = True

    with (
        caplog.at_level(logging.DEBUG, logger=whatsapp_waha.__name__),
        patch.object(whatsapp_waha, "async_get_clientsession", return_value=gateway),
        patch.object(whatsapp_waha.asyncio, "sleep", stop),
    ):
        await mod._run()
    assert "WAHA event connection lost" in caplog.text
    assert "test-secret" not in caplog.text


async def test_waha_socket_error_reconnects_until_stopped() -> None:
    """Report a broken socket and reconnect while the gateway session is working."""
    mod, hub = _make_module()
    gateway = MagicMock()
    gateway.request.return_value = _FakeWahaResp(200, json_data={"status": "WORKING"})
    gateway.ws_connect.side_effect = [
        aiohttp.ClientConnectionError("simulated disconnect"),
        _FakeWahaWS(
            [
                MagicMock(
                    type=aiohttp.WSMsgType.TEXT,
                    data=json.dumps(
                        {
                            "event": "message.any",
                            "payload": {
                                "id": "test",
                                "from": WAHA_CONTACT,
                                "body": "Hello",
                            },
                        }
                    ),
                ),
                MagicMock(type=aiohttp.WSMsgType.CLOSED),
            ]
        ),
    ]

    def stop_after_message(event: dict[str, Any]) -> None:
        if event["type"] == "message":
            mod._stopping = True

    hub.emit.side_effect = stop_after_message
    with (
        patch.object(whatsapp_waha, "async_get_clientsession", return_value=gateway),
        patch.object(whatsapp_waha.asyncio, "sleep", AsyncMock()) as backoff,
    ):
        await mod._run()

    backoff.assert_awaited_once_with(2)
    assert gateway.ws_connect.call_count == 2
    assert [entry.args[0]["type"] for entry in hub.emit.call_args_list] == [
        "status",
        "status",
        "status",
        "message",
    ]
    assert hub.emit.call_args_list[1].args[0]["status"] == "starting"


async def test_waha_stop_cancels_listener_and_presence_tasks() -> None:
    """Shut down both background tasks when stopping a connected module."""
    mod, hub = _make_module()
    mod._subscribe_presence = True
    listening = asyncio.Event()
    received = {
        "event": "group.v2.participants",
        "payload": {
            "chatId": WAHA_GROUP,
            "type": "add",
            "author": WAHA_CONTACT,
            "participants": [{"id": "15550000003@c.us"}, "15550000004@c.us"],
            "timestamp": 1700000000,
        },
    }

    async def ws_messages() -> AsyncIterator[MagicMock]:
        yield MagicMock(type=aiohttp.WSMsgType.TEXT, data=json.dumps(received))
        listening.set()
        await asyncio.Future()

    socket = MagicMock()
    socket.__aiter__.side_effect = ws_messages
    gateway = MagicMock()
    gateway.request.return_value = _FakeWahaResp(200, json_data={"status": "WORKING"})
    gateway.ws_connect.return_value.__aenter__.return_value = socket
    tasks: dict[str, asyncio.Task[None]] = {}

    def create_task(
        coro: Coroutine[Any, Any, None], *, name: str
    ) -> asyncio.Task[None]:
        task = asyncio.create_task(coro, name=name)
        tasks[name] = task
        return task

    mod.hass.async_create_background_task.side_effect = create_task
    with patch.object(whatsapp_waha, "async_get_clientsession", return_value=gateway):
        await mod.async_start()
        try:
            await asyncio.wait_for(listening.wait(), timeout=2)
            assert mod.status == STATUS_CONNECTED
            event = hub.emit.call_args.args[0]["message"]["group_event"]
            assert event == {
                "type": "joined",
                "actor": WAHA_CONTACT,
                "target": "15550000003@c.us, 15550000004@c.us",
                "value": "add",
            }
        finally:
            await mod.async_stop()

    assert mod.status == STATUS_STOPPED
    assert tasks["chatassistant_waha_events"].cancelled()
    assert tasks["chatassistant_waha_presence"].cancelled()
    gateway.ws_connect.return_value.__aexit__.assert_awaited_once()


async def test_waha_chat_overview_and_direct_chat_info(
    connected_waha: ConnectedWaha,
) -> None:
    """Normalize overview fields and subscribe only to chats with presence."""
    mod, _, request = connected_waha
    mod._subscribe_presence = True
    avatar = "https://waha.example.invalid/profile.png"
    request.return_value = [
        {"id": "status@broadcast"},
        {
            "id": WAHA_CONTACT,
            "name": "Test contact",
            "picture": avatar,
            "_chat": {"unread_count": 3, "pinned": True, "isMuted": True},
            "disappearing": 86400,
            "lastMessage": {
                "body": "Hello",
                "timestamp": 1700000000,
                "id": "msg",
                "fromMe": True,
            },
        },
        {"id": "1@newsletter"},
    ]

    direct, newsletter = await mod.async_list_chats(limit=5)

    assert direct == {
        "module": "whatsapp",
        "id": WAHA_CONTACT,
        "name": "Test contact",
        "unread": 3,
        "last_text": "Hello",
        "last_out": True,
        "last_ts": "2023-11-14T22:13:20+00:00",
        "last_message_id": "msg",
        "kind": "user",
        "pinned": True,
        "muted": True,
        # Not on WhatsApp's own servers: initials instead of a picture
        "avatar_id": "",
    }
    assert newsletter["kind"] == "channel"
    assert mod._presence_chats == (WAHA_CONTACT,)
    assert mod._presence_wakeup.is_set()
    request.assert_awaited_once_with(
        "GET", "/api/default/chats/overview", params={"limit": 5, "offset": 0}
    )
    assert await mod.async_chat_info(WAHA_CONTACT) == {
        "kind": "direct",
        "name": "Test contact",
        "muted": True,
        "pinned": True,
        "avatar": avatar,
        "chat_timer": 86400,
        "members": [{"id": WAHA_CONTACT, "name": "Test contact"}],
    }


async def test_waha_group_creation_and_metadata_requests(
    connected_waha: ConnectedWaha,
) -> None:
    """Use the returned serialized ID for updates to a newly created group."""
    mod, _, request = connected_waha
    request.side_effect = [{"id": {"_serialized": WAHA_GROUP}}, None, None, None, None]
    assert await mod.async_group_create(
        "Test group", [WAHA_CONTACT], description="Test rules"
    ) == {"chat_id": WAHA_GROUP, "name": "Test group", "description": "Test rules"}
    assert await mod.async_group_update(
        WAHA_GROUP, name="New name", description="New rules", avatar=b"avatar"
    ) == {"name": "New name", "description": "New rules", "avatar": True}

    assert request.await_args_list == [
        call(
            "POST",
            "/api/default/groups",
            json_body={"name": "Test group", "participants": [{"id": WAHA_CONTACT}]},
        ),
        call(
            "PUT",
            f"{WAHA_GROUP_PATH}/description",
            json_body={"description": "Test rules"},
        ),
        call("PUT", f"{WAHA_GROUP_PATH}/subject", json_body={"subject": "New name"}),
        call(
            "PUT",
            f"{WAHA_GROUP_PATH}/description",
            json_body={"description": "New rules"},
        ),
        call(
            "PUT",
            f"{WAHA_GROUP_PATH}/picture",
            json_body={"file": {"mimetype": "image/jpeg", "data": "YXZhdGFy"}},
        ),
    ]
    assert mod._names[WAHA_GROUP] == "New name"


@pytest.mark.parametrize(("membership", "admin"), [("add", True), ("remove", False)])
async def test_waha_group_participant_requests(
    connected_waha: ConnectedWaha, membership: str, admin: bool
) -> None:
    """Send membership and admin changes to the corresponding group endpoints."""
    mod, _, request = connected_waha
    assert await mod.async_group_members(WAHA_GROUP, membership, [WAHA_CONTACT]) == {
        "action": membership,
        "member_ids": [WAHA_CONTACT],
    }
    assert await mod.async_group_admin(WAHA_GROUP, WAHA_CONTACT, admin) == {
        "member_id": WAHA_CONTACT,
        "admin": admin,
    }
    action = "promote" if admin else "demote"
    participants = {"participants": [{"id": WAHA_CONTACT}]}
    assert request.await_args_list == [
        call(
            "POST",
            f"{WAHA_GROUP_PATH}/participants/{membership}",
            json_body=participants,
        ),
        call("POST", f"{WAHA_GROUP_PATH}/admin/{action}", json_body=participants),
    ]


async def test_waha_group_chat_info_settings_and_leave(
    connected_waha: ConnectedWaha,
) -> None:
    """Expose the group's description and member tag and update group settings."""
    mod, _, request = connected_waha
    request.side_effect = [
        [],
        {
            "description": " Test rules ",
            "participants": [
                {"id": WAHA_CONTACT, "name": "Test member", "tag": " Helper "}
            ],
        },
        None,
        None,
        None,
    ]
    mod._own_jids = {WAHA_CONTACT}
    info = await mod.async_chat_info(WAHA_GROUP)
    assert info["description"] == "Test rules"
    assert info["members"] == [
        {"id": WAHA_CONTACT, "name": "Test member", "self": True, "tag": "Helper"}
    ]
    assert await mod.async_set_member_tag(WAHA_GROUP, WAHA_CONTACT, " Helper ") == {
        "chat_id": WAHA_GROUP,
        "member_id": WAHA_CONTACT,
        "tag": "Helper",
    }
    await mod.async_group_leave(WAHA_GROUP)
    assert request.await_args_list[-2:] == [
        call(
            "PUT",
            f"{WAHA_GROUP_PATH}/participants/v2/tags/my",
            json_body={"tag": "Helper"},
        ),
        call("POST", f"{WAHA_GROUP_PATH}/leave", json_body={}),
    ]


async def test_waha_created_poll_updates_from_linked_vote(
    connected_waha: ConnectedWaha,
) -> None:
    """Cache the new poll so a linked vote can resolve the selected option."""
    mod, hub, request = connected_waha
    message_id = f"true_{WAHA_GROUP}_POLL"
    request.return_value = {"id": message_id}
    message = await mod.async_create_poll(
        WAHA_GROUP, "Pick an option", ["First", "Second"], multiple_answers=True
    )
    assert message["id"] == message_id
    assert message["poll"]["multiple_answers"] is True
    assert [option["text"] for option in message["poll"]["options"]] == [
        "First",
        "Second",
    ]
    request.assert_awaited_once_with(
        "POST",
        "/api/sendPoll",
        json_body={
            "session": "default",
            "chatId": WAHA_GROUP,
            "poll": {
                "name": "Pick an option",
                "options": ["First", "Second"],
                "multipleAnswers": True,
            },
        },
    )
    await mod._handle_event(
        {
            "event": "poll.vote",
            "payload": {
                "pollId": message_id,
                "fromMe": True,
                "selectedOptions": [{"id": "1"}],
            },
        }
    )
    args = hub.emit_poll_update.call_args.args
    assert args[:3] == ("whatsapp", WAHA_GROUP, message_id)
    assert [option["voted"] for option in args[3]["options"]] == [False, True]


@pytest.mark.parametrize(
    "confirmation", ["response", "fetch", "put-event", "get-event", "refused"]
)
async def test_waha_edit_confirmation(
    connected_waha: ConnectedWaha, confirmation: str
) -> None:
    """Accept an edit only when WAHA confirms the new text."""
    mod, hub, request = connected_waha
    message_id = f"true_{WAHA_CONTACT}_EDIT"
    stamp = int(time())
    original = {
        "id": message_id,
        "body": "Original",
        "fromMe": True,
        "timestamp": stamp,
    }
    edited = {**original, "body": "Corrected", "editedAt": stamp + 1}
    path = "/api/default/chats/15550000002%40c.us/messages/true_15550000002%40c.us_EDIT"
    reads = call("GET", path, params={"downloadMedia": "false"})
    writes = call("PUT", path, json_body={"text": "Corrected"})

    async def gateway_response(
        method: str, *_args: Any, **_kwargs: Any
    ) -> dict[str, Any] | None:
        if request.await_count == 1:
            return original
        if (confirmation, method) in (("put-event", "PUT"), ("get-event", "GET")):
            await mod._handle_event(
                {
                    "event": "message.edited",
                    "payload": {**edited, "editedMessageId": "EDIT"},
                }
            )
        if method == "GET":
            return edited if confirmation == "fetch" else original
        return edited if confirmation == "response" else None

    request.side_effect = gateway_response
    if confirmation == "refused":
        with pytest.raises(MessageEditNotAllowed):
            await mod.async_edit_message(WAHA_CONTACT, message_id, "Corrected")
        hub.emit_edit.assert_not_called()
    else:
        await mod.async_edit_message(WAHA_CONTACT, message_id, "Corrected")
        hub.emit_edit.assert_called_once_with(
            "whatsapp", WAHA_CONTACT, message_id, "Corrected", _iso(stamp + 1)
        )
    expected = [reads, writes]
    if confirmation in ("fetch", "get-event", "refused"):
        expected.append(reads)
    assert request.await_args_list == expected


@pytest.mark.parametrize(
    ("outgoing", "accepted"),
    [(True, True), (True, False), (False, None)],
    ids=["confirmed", "refused", "not-outgoing"],
)
async def test_waha_delete_verifies_original_and_gateway_reply(
    connected_waha: ConnectedWaha, outgoing: bool, accepted: bool | None
) -> None:
    """Emit a deletion only for an outgoing message and a successful request."""
    mod, hub, request = connected_waha
    message_id = f"true_{WAHA_CONTACT}_DELETE"
    original = {
        "id": message_id,
        "body": "Test message",
        "fromMe": outgoing,
        "timestamp": int(time()),
    }
    request.side_effect = [original, accepted]
    if accepted:
        await mod.async_delete_message(WAHA_CONTACT, message_id)
        hub.emit_deleted.assert_called_once()
        assert hub.emit_deleted.call_args.args[:3] == (
            "whatsapp",
            WAHA_CONTACT,
            message_id,
        )
    else:
        with pytest.raises(MessageDeleteNotAllowed):
            await mod.async_delete_message(WAHA_CONTACT, message_id)
        hub.emit_deleted.assert_not_called()
    path = (
        "/api/default/chats/15550000002%40c.us/messages/true_15550000002%40c.us_DELETE"
    )
    expected = [call("GET", path, params={"downloadMedia": "false"})]
    if outgoing:
        expected.append(call("DELETE", path))
    assert request.await_args_list == expected


async def test_waha_search_excludes_revoked_messages_and_orders_hits(
    connected_waha: ConnectedWaha,
) -> None:
    """Search a gateway history page and return the most recent visible hits."""
    mod, _, request = connected_waha
    request.return_value = [
        {"id": "oldest", "timestamp": 1, "body": "Test query"},
        None,
        {"id": "newest", "timestamp": 5, "body": "QUERY results"},
        {"id": "unrelated", "timestamp": 6, "body": "Other text"},
        {"id": "revoked", "timestamp": 7, "body": "Query", "type": "revoked"},
        {"id": "middle", "timestamp": 4, "body": "Another query"},
    ]
    matches = await mod.async_search(WAHA_CONTACT, "query", 2)

    assert [match["id"] for match in matches] == ["newest", "middle"]
    request.assert_awaited_once_with(
        "GET",
        f"/api/default/chats/{WAHA_CONTACT}/messages",
        params={"limit": SEARCH_SCAN, "downloadMedia": "false"},
        timeout=60,
    )


@pytest.mark.parametrize("from_me", [False, None], ids=["known-direction", "unknown"])
async def test_waha_revocation_uses_target_instead_of_action_id(
    connected_waha: ConnectedWaha, from_me: bool | None
) -> None:
    """Resolve NOWEB revocations to the original message or a directionless ID."""
    mod, hub, request = connected_waha
    message_id = f"false_{WAHA_GROUP}_ORIGINAL_{WAHA_CONTACT}"
    request.return_value = [{"id": message_id, "body": "Original", "timestamp": 1}]
    await mod.async_get_messages(WAHA_GROUP, limit=1, before=None)
    key = (
        {"id": "ORIGINAL"} if from_me is None else {"id": "ORIGINAL", "fromMe": from_me}
    )
    await mod._handle_event(
        {
            "event": "message.revoked",
            "payload": {
                "after": {"id": f"true_{WAHA_GROUP}_REVOKE"},
                "revokedMessageId": "ORIGINAL",
                "_data": {"message": {"protocolMessage": {"key": key}}},
            },
        }
    )
    target = message_id if from_me is False else f"_{WAHA_GROUP}_ORIGINAL"
    hub.emit_deleted.assert_called_once_with("whatsapp", WAHA_GROUP, target, None)


@pytest.mark.parametrize(
    ("member_id", "tag", "key"),
    [
        ("15550000009@c.us", "Helper", "messenger_member_tag_self_only"),
        (WAHA_CONTACT, "x", "messenger_member_tag_format"),
        (WAHA_CONTACT, "a" * 31, "messenger_member_tag_format"),
        (WAHA_CONTACT, "50%", "messenger_member_tag_format"),
    ],
)
async def test_waha_member_tag_rejected_before_request(
    connected_waha: ConnectedWaha, member_id: str, tag: str, key: str
) -> None:
    """WhatsApp only accepts the own tag, and only in its own format."""
    mod, _, request = connected_waha
    mod._own_jids = {WAHA_CONTACT}
    with pytest.raises(MemberTagUnsupportedError) as err:
        await mod.async_set_member_tag(WAHA_GROUP, member_id, tag)
    assert err.value.translation_key == key
    request.assert_not_awaited()


@pytest.mark.parametrize(
    ("media", "endpoint", "extra_fields", "message_field", "value"),
    [
        (
            OutgoingMedia(b"image", "clip.gif", "image/gif", "photo"),
            "/api/sendVideo",
            {"convert": True},
            "kind",
            "gif",
        ),
    ],
    ids=["gif"],
)
async def test_waha_send_media_formats(
    connected_waha: ConnectedWaha,
    media: OutgoingMedia,
    endpoint: str,
    extra_fields: dict[str, bool],
    message_field: str,
    value: str | bool,
) -> None:
    """Send each media format with its gateway flags and preserve its display kind."""
    mod, _, request = connected_waha
    request.return_value = {"id": f"true_{WAHA_CONTACT}_MEDIA", "timestamp": 1700000000}
    sent = await mod.async_send_media(WAHA_CONTACT, media, "")

    assert sent[message_field] == value
    request.assert_awaited_once_with(
        "POST",
        endpoint,
        json_body={
            "session": "default",
            "chatId": WAHA_CONTACT,
            "file": {
                "mimetype": media.mime,
                "filename": media.filename,
                "data": "aW1hZ2U=",
            },
            **extra_fields,
        },
        timeout=120,
        send=True,
    )


async def test_waha_qr_code_is_requested_as_picture() -> None:
    """WAHA wraps the QR code in JSON if the request asks for JSON."""
    response = MagicMock(status=200, content_length=4, content_type="image/png")
    response.read = AsyncMock(return_value=b"\x89PNG")
    response.text = AsyncMock(return_value="")
    session = MagicMock()
    session.request.return_value.__aenter__ = AsyncMock(return_value=response)
    session.request.return_value.__aexit__ = AsyncMock(return_value=None)
    client = whatsapp_waha.WahaClient(MagicMock(), "http://waha:3000", "key")

    with patch.object(whatsapp_waha, "async_get_clientsession", return_value=session):
        picture = await client.request("GET", "/api/default/auth/qr", raw=True)
        await client.request("GET", "/api/sessions")

    assert picture == (b"\x89PNG", "image/png")
    accepts = [c.kwargs["headers"]["Accept"] for c in session.request.call_args_list]
    assert accepts == ["*/*", "application/json"]


def _gows(chat: str, key: str, *, own: bool, group: bool = False, **info: Any) -> dict[str, Any]:
    """A message as the GOWS engine sends it: no recipient in private chats."""
    sender = "15550000001@c.us" if own else chat
    return {
        "event": "message.any",
        "session": "default",
        "payload": {
            "id": f"{str(own).lower()}_{chat}_{key}" + (f"_{sender}" if group else ""),
            "from": chat,
            "to": sender if group else None,
            "fromMe": own,
            "timestamp": 1700000000,
            "body": "Hi",
            "_data": {"Info": {"Chat": chat, "IsFromMe": own, "PushName": "S", **info}},
        },
    }


@pytest.mark.asyncio
async def test_one_chat_per_person() -> None:
    """Own messages and internal IDs end up in the listed chat."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    phone, lid, group = "15550000002@c.us", "777000@lid", "999@g.us"
    lookups: list[str] = []
    answers: dict[str, Any] = {"888000@lid": {"lid": "888000@lid", "pn": "15550000003@c.us"}}

    async def request(method: str, path: str, **_kwargs: Any) -> Any:
        if "/lids/" in path:
            wanted = next((k for k in ("888000", "555000", "444000") if k in path), "")
            lookups.append(wanted)
            if wanted == "444000":
                raise MessengerError("down")
            return answers.get(f"{wanted}@lid", {"pn": None})
        return [{"id": phone, "name": "Sam Example"}, {"id": "666000@lid", "name": "Only ID"}]

    mod._client.request = AsyncMock(side_effect=request)
    await mod.async_list_chats(20)

    async def chat(event: dict[str, Any]) -> dict[str, Any]:
        hub.emit.reset_mock()
        await mod._handle_event(event)
        return hub.emit.call_args.args[0]

    # Written on the phone: there is no recipient, only the chat.
    sent = (await chat(_gows(phone, "A", own=True)))["chat"]
    assert (sent["id"], sent["name"]) == (phone, "Sam Example")
    sent = await chat(_gows(group, "B", own=True, group=True))
    assert sent["chat"]["id"] == sent["message"]["chat_id"] == group
    # The same person under the internal ID, in both directions.
    for own, field in ((True, "RecipientAlt"), (False, "SenderAlt")):
        mod._phones.clear()
        event = _gows(lid, "C", own=own, **{field: "15550000002:7@s.whatsapp.net"})
        got = await chat(event)
        assert (got["chat"]["id"], got["chat"]["name"]) == (phone, "Sam Example")
        assert got["message"]["chat_id"] == phone
    assert not lookups
    # Later events only carry the ID.
    ack = {"id": f"true_{lid}_C", "from": lid, "fromMe": True, "ack": ACK_READ}
    assert (await chat({"event": "message.ack", "payload": ack}))["chat_id"] == phone
    await mod._handle_event(
        {"event": "presence.update", "payload": {"id": lid, "presences": [
            {"participant": lid, "lastKnownPresence": "typing"}]}}
    )
    assert hub.emit_typing.call_args.args[1] == phone
    edit = {"id": f"false_{lid}_D", "editedMessageId": "C", "body": "New", "timestamp": 1700000009}
    hub.is_deleted.return_value = False
    await mod._handle_event({"event": "message.edited", "payload": edit})
    assert hub.emit_edit.call_args.args[1:3] == (phone, f"false_{lid}_C")
    await mod._handle_event(
        {"event": "message.revoked", "payload": {
            "after": {"id": f"false_{lid}_E"}, "revokedMessageId": "C"}}
    )
    assert hub.emit_deleted.call_args_list[0].args[1:3] == (phone, f"_{lid}_C")
    # WAHA knows the number, asked once.
    for key in ("F", "G"):
        got = await chat(_gows("888000@lid", key, own=False))
        assert got["chat"]["id"] == "15550000003@c.us"
    # Unknown numbers and a failing gateway keep the ID and do not ask again.
    for unknown in ("555000@lid", "444000@lid"):
        for key in ("H", "I"):
            assert (await chat(_gows(unknown, key, own=False)))["chat"]["id"] == unknown
    # Without an answer, other unknown IDs do not wait for the gateway either.
    assert (await chat(_gows("333000@lid", "K", own=False)))["chat"]["id"] == "333000@lid"
    assert lookups == ["888000", "555000", "444000"]
    # A chat that WAHA lists under its internal ID stays there.
    got = await chat(_gows("666000@lid", "J", own=False, SenderAlt="15550000004@s.whatsapp.net"))
    assert got["chat"]["id"] == "666000@lid"


PERSON, HIDDEN = "15550000002@c.us", "777000@lid"


def _live(chat: str, key: str = "A", *, own: bool = False, known: bool = True) -> dict[str, Any]:
    alt = {"RecipientAlt" if own else "SenderAlt": "15550000002@s.whatsapp.net"}
    event = _gows(chat, key, own=own, **(alt if known else {}))
    event["payload"]["timestamp"] = int(time())
    return event


def _revoke(chat: str) -> dict[str, Any]:
    return {"event": "message.revoked", "payload": {
        "after": _live(chat, "X", known=False)["payload"], "revokedMessageId": "A"}}


@pytest.mark.parametrize("case", ["outage", "race", "other_id", "history", "late"])
async def test_revoked_under_any_id(
    hass: HomeAssistant, tmp_path: Path, case: str
) -> None:
    """A deleted message stays deleted, whichever ID the events use."""
    hub = MessengerHub(hass)
    hub.archive._path = tmp_path / "archive.sqlite"
    hub.archive.configure(True)
    mod = WahaWhatsAppModule(hass, hub, "http://example.org", "", "default")
    mod.status = STATUS_CONNECTED
    hub.modules["whatsapp"] = mod
    listed, answer = [{"id": PERSON}], {"pn": PERSON}
    mod._client.request = gateway = AsyncMock(return_value=listed)
    await mod.async_list_chats(5)
    if case == "outage":
        gateway.side_effect = MessengerError("down")
        await mod._handle_event(_live(HIDDEN, known=False))
        await mod._handle_event(_live(HIDDEN, "B"))
        await mod._handle_event(_revoke(HIDDEN))
    elif case == "race":
        started, go = asyncio.Event(), asyncio.Event()

        async def slow(_method: str, path: str, **_kwargs: Any) -> Any:
            if "/lids/" not in path:
                return [{"id": HIDDEN}]
            started.set()
            await go.wait()
            return answer

        gateway.side_effect = slow
        pending = asyncio.create_task(mod._handle_event(_live(HIDDEN, known=False)))
        await started.wait()
        await mod.async_list_chats(5)
        go.set()
        await pending
        await mod._handle_event(_revoke(HIDDEN))
    elif case == "other_id":
        gateway.return_value = answer
        await mod._handle_event(_live(PERSON))
        await mod._handle_event(_revoke(HIDDEN))
    elif case == "history":
        gateway.return_value = [_live(HIDDEN)["payload"]]
        for message in await mod.async_get_messages(PERSON, 5, None):
            hub.emit({"type": "message", "module": "whatsapp", "chat": {"id": PERSON},
                      "message": message})
        gateway.side_effect = MessengerError("down")
        await mod._handle_event(_revoke(HIDDEN))
    else:
        gateway.side_effect = MessengerError("down")
        await mod._handle_event(_revoke(HIDDEN))
        await mod._handle_event(_live(HIDDEN))
    await hass.async_block_till_done(wait_background_tasks=True)
    with sqlite3.connect(hub.archive._path) as db:
        rows = db.execute("SELECT text, deleted FROM messages WHERE msg_id LIKE '%_A'").fetchall()
    assert all(row == ("", 1) for row in rows)
    assert rows or case == "late"
    # Neither the chat nor a quote brings the text back.
    late = hub.visible_message(mod._message(_live(HIDDEN)["payload"], PERSON).to_dict())
    assert late["deleted"] and not late["text"]
    quote = {**_live(PERSON, "Q")["payload"], "replyTo": {"id": "A", "body": "Hi"}}
    reply = hub.visible_message(mod._message(quote, PERSON).to_dict())["reply"]
    assert reply["deleted"] and not reply["text"]


@pytest.mark.asyncio
async def test_actions_for_a_message_under_the_internal_id() -> None:
    """Edit, delete, forward and download work with the ID that WAHA keeps."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    hub.is_deleted.return_value = False
    mod._client.request = gateway = AsyncMock(return_value=[{"id": PERSON}])
    await mod.async_list_chats(5)
    own = _live(HIDDEN, own=True)
    message_id = f"true_{HIDDEN}_A"
    # Before WAHA links the two IDs, the message belongs to someone else.
    with pytest.raises(MessageDeleteNotAllowed):
        await mod.async_delete_message(PERSON, message_id)
    await mod._handle_event(own)
    message = hub.emit.call_args.args[0]["message"]
    assert (message["chat_id"], message["id"]) == (PERSON, message_id)
    assert message["edit_allowed"] and message["delete_allowed"]
    original = own["payload"]
    gateway.side_effect = [original, {**original, "body": "New"}]
    await mod.async_edit_message(PERSON, message_id, "New")
    assert hub.emit_edit.call_args.args[1:4] == (PERSON, message_id, "New")
    gateway.side_effect = [{"sent": True}]
    await mod.async_forward_message(PERSON, message_id, "15550000003@c.us")
    gateway.side_effect = [
        {"id": message_id, "media": {"url": "/file", "mimetype": "image/png"}},
        (b"x", "image/png"),
    ]
    assert await mod.async_get_media(PERSON, message_id) == (b"x", "image/png")
    # Later events may use the phone number for the same message.
    ack = {"id": f"true_{PERSON}_A", "to": PERSON, "fromMe": True, "ack": ACK_READ}
    await mod._handle_event({"event": "message.ack", "payload": ack})
    assert hub.emit.call_args.args[0]["ids"] == [message_id]
    react = {"from": PERSON, "reaction": {"messageId": f"true_{PERSON}_A", "text": "👍"}}
    await mod._handle_event({"event": "message.reaction", "payload": react})
    assert hub.emit_reactions.call_args.args[1:3] == (PERSON, message_id)
    gateway.side_effect = [original, {}]
    await mod.async_delete_message(PERSON, message_id)
    marks = {call.args[1:3] for call in hub.emit_deleted.call_args_list}
    assert marks == {(c, f"true_{i}_A") for c in (PERSON, HIDDEN) for i in (PERSON, HIDDEN)}
    for other in ("15550000009@c.us", "123@g.us"):
        with pytest.raises(MessageForwardNotAllowed):
            await mod.async_forward_message(other, message_id, PERSON)


@pytest.mark.asyncio
async def test_internal_id_of_a_chat_changes() -> None:
    """The chat list decides, a newer number wins, broken answers are harmless."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    mod._client.request = gateway = AsyncMock(return_value=[{"id": HIDDEN}])

    async def chat(event: dict[str, Any]) -> str:
        await mod._handle_event(event)
        return hub.emit.call_args.args[0]["chat"]["id"]

    await mod.async_list_chats(5)
    assert await chat(_live(HIDDEN)) == HIDDEN
    gateway.return_value = [{"id": PERSON}]
    await mod.async_list_chats(5)
    assert await chat(_live(HIDDEN, known=False)) == PERSON
    moved = _gows(HIDDEN, "M", own=False, SenderAlt="15550000003@s.whatsapp.net")
    mod._listed.clear()
    assert await chat(moved) == "15550000003@c.us"
    # NOWEB names the number in the key, WEBJS as the recipient.
    noweb = _gows("1@lid", "N", own=False)
    noweb["payload"]["_data"] = {"key": {
        "remoteJid": "1@lid", "remoteJidAlt": "15550000004@s.whatsapp.net"}}
    assert await chat(noweb) == "15550000004@c.us"
    webjs = _gows("2@lid", "W", own=True)
    webjs["payload"]["to"] = PERSON
    assert await chat(webjs) == PERSON
    gateway.side_effect = ValueError("no JSON")
    assert await chat(_gows("3@lid", "J", own=False)) == "3@lid"
