"""Unit tests for the WhatsApp (WAHA) messenger module without network access."""
from __future__ import annotations

import asyncio
import json
from typing import Any, Self
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from custom_components.chatassistant.const import MESSENGER_MEDIA_MAX_BYTES
from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_PAIRING,
    STATUS_UNAUTHORIZED,
    DisappearingUnsupportedError,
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
from homeassistant.exceptions import HomeAssistantError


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
    mod._handle_edit({"id": f"false_{cid}_D1", "editedMessageId": "D0", "body": "x", "editedAt": 100})
    hub.is_deleted.return_value = False
    mod._handle_edit({"id": f"false_{cid}_D2", "editedMessageId": "D2", "body": "x", "editedAt": 200})
    mod._handle_edit({"id": f"false_{cid}_D2", "editedMessageId": "D2", "body": "x", "editedAt": 200})

    for idx in range(REACTION_CACHE + 2):
        mod._handle_edit({"id": f"false_{cid}_ED{idx}", "editedMessageId": f"M{idx}", "body": "e", "editedAt": 1000 + idx})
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
        ]
    )
    ginfo = await mod.async_chat_info(gid)
    assert ginfo["avatar"] == "https://ex/p.jpg" and ginfo["chat_timer"] == 86400
    mod._client.request = AsyncMock(side_effect=[[], MessengerError("no grp"), [{"id": cid, "name": "Bob"}]])
    assert (await mod.async_chat_info(gid))["members"] == [{"id": cid, "name": "Bob"}]

    # Disappearing timer & member tags & _require_group_chat errors
    with pytest.raises(GroupManagementUnsupportedError):
        mod._require_group_chat(cid)
    with pytest.raises(DisappearingUnsupportedError):
        await mod.async_set_chat_timer("1@newsletter", 86400)
    with pytest.raises(HomeAssistantError):
        await mod.async_set_chat_timer(cid, 12345)
    mod._client.request = AsyncMock(side_effect=WahaNotFoundError("no endpoint"))
    with pytest.raises(DisappearingUnsupportedError):
        await mod.async_set_chat_timer(cid, 86400)
    mod._client.request = AsyncMock(side_effect=WahaNotFoundError("no tags"))
    with pytest.raises(MemberTagUnsupportedError):
        await mod.async_set_member_tag(gid, cid, "VIP")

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
