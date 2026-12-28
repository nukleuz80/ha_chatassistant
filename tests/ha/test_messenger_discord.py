"""Unit tests for the Discord messenger module without network access."""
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
    STATUS_ERROR,
    STATUS_UNAUTHORIZED,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    OutgoingMedia,
)
from custom_components.chatassistant.messenger.discord import (
    DISCORD_EPOCH,
    FLAG_VOICE_MESSAGE,
    MESSAGE_CACHE,
    UPLOAD_MAX,
    DiscordApiError,
    DiscordClient,
    DiscordModule,
    _display_name,
    _is_forwarded,
    _iso_ms,
    _media_kind,
    _message_content,
    _text_of,
    async_check_token,
    async_remove_session,
    snowflake_time,
    split_text,
)
from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("german_texts")


def _make_module() -> tuple[DiscordModule, MagicMock]:
    hass = MagicMock()
    hub = MagicMock()
    hub.is_deleted.return_value = False
    mod = DiscordModule(
        hass,
        hub,
        {"token": "bot-token-test", "bot_id": "900000000000000001", "bot_name": "Bot"},
    )
    return mod, hub


def test_discord_pure_helpers() -> None:
    """Test snowflake time, text splitting, media kind, forward snapshot, and display names."""
    assert snowflake_time("0") == DISCORD_EPOCH
    assert snowflake_time("not-a-snowflake") == 0
    assert _iso_ms(0) is None
    assert _iso_ms(DISCORD_EPOCH) == "2015-01-01T00:00:00+00:00"

    assert split_text("short", size=10) == ["short"]
    parts = split_text("hello world again", size=11)
    assert parts == ["hello", "world again"]

    assert _media_kind({"attachments": [{"content_type": "image/png"}]}) == "photo"
    assert _media_kind({"attachments": [{"content_type": "video/mp4"}]}) == "video"
    assert _media_kind({"attachments": [{"content_type": "audio/ogg"}], "flags": FLAG_VOICE_MESSAGE}) == "voice"
    assert _media_kind({"attachments": [{"content_type": "audio/mpeg"}]}) == "audio"
    assert _media_kind({"attachments": [{"content_type": "application/pdf"}]}) == "document"
    assert _media_kind({"sticker_items": [{"name": "wave"}]}) == "sticker"
    assert _media_kind({}) is None

    forwarded = {
        "message_reference": {"type": 1},
        "message_snapshots": [{"message": {"content": "Snap text"}}],
    }
    assert _is_forwarded(forwarded) is True
    assert _message_content(forwarded) == {"content": "Snap text"}
    assert _is_forwarded({"message_reference": {"type": 0}}) is False

    assert _display_name({"member": {"nick": "Nick"}, "author": {"username": "u"}}) == "Nick"
    assert _display_name({"author": {"global_name": "Global"}}) == "Global"
    assert _display_name({}) == "?"

    assert _text_of({"embeds": [{"title": "T", "description": "D"}]}) == "T – D"
    assert _text_of({"sticker_items": [{"name": "wave"}]}) == "wave"
    assert _text_of({}) == ""


def test_discord_dispatch_messages_edits_deletes_reactions_and_presence() -> None:
    """Test gateway dispatch for channels, messages, replies, edits, deletes, and presence."""
    mod, hub = _make_module()
    mod.status = "connected"
    dm_cid = "700000000000000003"
    chan_cid = "700000000000000001"
    peer_id = "600000000000000001"

    mod._dispatch("READY", {"user": {"id": "900000000000000001"}})
    mod._add_channel(
        {"id": dm_cid, "type": 1, "recipients": [{"id": peer_id, "username": "alice"}]}
    )
    mod._dispatch(
        "GUILD_CREATE",
        {
            "id": "800000000000000001",
            "channels": [
                {"id": chan_cid, "type": 0, "name": "kitchen"},
                {"id": "700000000000000002", "type": 2, "name": "voice-ignored"},
            ],
        },
    )
    assert dm_cid in mod._channels
    assert chan_cid in mod._channels
    assert "700000000000000002" not in mod._channels
    assert mod._dm_channels[peer_id] == dm_cid

    # Presence update maps to DM channel
    mod._dispatch("PRESENCE_UPDATE", {"user": {"id": peer_id}, "status": "online", "guild_id": "800000000000000001"})
    hub.emit_presence.assert_called_once()

    # Incoming message with reply, reactions, and forward snapshot
    msg_data: dict[str, Any] = {
        "id": "1300000000000000001",
        "channel_id": chan_cid,
        "content": "Hi all",
        "author": {"id": peer_id, "global_name": "Alice"},
        "referenced_message": {
            "id": "1299999999999999999",
            "content": "Prev",
            "author": {"username": "bob"},
        },
        "reactions": [
            {"emoji": {"name": "❤"}, "count": 2, "me": True},
            {"emoji": {"name": "blob", "id": "123"}, "count": 1, "me": False},
        ],
    }
    mod._dispatch("MESSAGE_CREATE", msg_data)
    hub.emit.assert_called()
    normalized = mod._message(msg_data, chan_cid).to_dict()
    assert normalized["reply"] == {"id": "1299999999999999999", "text": "Prev", "sender": "bob"}
    assert normalized["reaction_counts"] == {"❤️": 2, "blob:123": 1}
    assert normalized["own_reactions"] == ["❤️"]

    # Edit
    mod._dispatch(
        "MESSAGE_UPDATE",
        {
            "id": "1300000000000000001",
            "channel_id": chan_cid,
            "content": "Hi all!",
            "edited_timestamp": "2026-12-01T12:05:00+00:00",
        },
    )
    hub.emit_edit.assert_called_once_with(
        "discord", chan_cid, "1300000000000000001", "Hi all!", "2026-12-01T12:05:00+00:00"
    )

    # Reaction add/remove
    mod._dispatch(
        "MESSAGE_REACTION_ADD",
        {"channel_id": chan_cid, "message_id": "1300000000000000001"},
    )
    hub.emit_reactions.assert_called_with("discord", chan_cid, "1300000000000000001")

    # Delete
    mod._dispatch(
        "MESSAGE_DELETE",
        {"channel_id": chan_cid, "id": "1300000000000000001"},
    )
    hub.emit_deleted.assert_called_once()


@pytest.mark.asyncio
async def test_discord_mocked_send_and_errors() -> None:
    """Test mocked Discord send/forward error paths."""
    mod, _ = _make_module()
    with pytest.raises(MessengerError):
        mod._require_connected()

    mod.status = "connected"
    with pytest.raises(MessengerError):
        mod._require_channel("missing")

    mod._add_channel({"id": "700000000000000001", "type": 0, "name": "general"})
    mod._client.request = AsyncMock(
        return_value={"id": "1300000000000000099", "channel_id": "700000000000000001", "content": "ok"}
    )
    sent = await mod.async_send_text("700000000000000001", "ok")
    assert sent["id"] == "1300000000000000099"
    mod._client.request.assert_awaited_once()


def _arriving(body: bytes) -> aiohttp.StreamReader:
    """Return a real aiohttp stream that receives the body piece by piece."""
    loop = asyncio.get_running_loop()
    stream = aiohttp.StreamReader(MagicMock(), 2**16, loop=loop)

    def feed(start: int = 0) -> None:
        if start >= len(body):
            stream.feed_eof()
            return
        stream.feed_data(body[start : start + 65536])
        loop.call_soon(feed, start + 65536)

    feed()
    return stream


class _FakeResp:
    def __init__(
        self,
        status: int = 200,
        json_data: Any = None,
        *,
        json_error: Exception | None = None,
        body: bytes = b"",
        content_type: str = "application/json",
        content_length: int | None = None,
    ) -> None:
        self.status = status
        self._json_data = json_data
        self._json_error = json_error
        self.content_type = content_type
        self.content_length = content_length
        self.content = _arriving(body)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self, content_type: Any = None) -> Any:
        if self._json_error is not None:
            raise self._json_error
        return self._json_data


class _FakeWS:
    def __init__(
        self,
        messages: list[Any],
        *,
        close_code: int | None = None,
        closed_after: int = 100,
    ) -> None:
        self._messages = list(messages)
        self.close_code = close_code
        self._closed_checks = 0
        self._closed_after = closed_after
        self.sent: list[Any] = []
        self.close = AsyncMock()

    @property
    def closed(self) -> bool:
        self._closed_checks += 1
        return self._closed_checks > self._closed_after

    def __aiter__(self) -> _FakeWS:
        return self

    async def __anext__(self) -> Any:
        if not self._messages:
            raise StopAsyncIteration
        return self._messages.pop(0)

    async def send_json(self, data: Any) -> None:
        self.sent.append(data)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


@pytest.mark.asyncio
async def test_discord_client_retry_errors_and_session_helpers() -> None:
    """Test DiscordClient 429 retries, 204, HTTP/JSON errors, check_token, and logout."""
    hass = MagicMock()
    client = DiscordClient(hass, "bot-tok")

    responses = [
        _FakeResp(429, {"retry_after": 0.1}),
        _FakeResp(204),
        _FakeResp(429, json_error=ValueError("bad json")),
        _FakeResp(429, {"retry_after": 0.1}),
        _FakeResp(500, json_error=ValueError("not json")),
        _FakeResp(200, {"id": "1", "bot": False}),
    ]
    session = MagicMock()
    session.request = MagicMock(side_effect=responses)

    with (
        patch(
            "custom_components.chatassistant.messenger.discord.async_get_clientsession",
            return_value=session,
        ),
        patch(
            "custom_components.chatassistant.messenger.discord.asyncio.sleep",
            AsyncMock(),
        ),
    ):
        assert await client.request("DELETE", "/ok") is None
        with pytest.raises(DiscordApiError, match="HTTP 429"):
            await client.request("GET", "/rate-limited")
        with pytest.raises(DiscordApiError, match="HTTP 500"):
            await client.request("GET", "/bad-json-err")
        with pytest.raises(DiscordApiError, match="Not a bot token"):
            await async_check_token(hass, "user-tok")

    err_session = MagicMock()
    err_session.request = MagicMock(side_effect=aiohttp.ClientError("down"))
    with (
        patch(
            "custom_components.chatassistant.messenger.discord.async_get_clientsession",
            return_value=err_session,
        ),
        pytest.raises(MessengerError, match="Discord not reachable"),
    ):
        await client.request("GET", "/down")

    store = MagicMock(async_remove=AsyncMock())
    mod, _ = _make_module()
    with patch(
        "custom_components.chatassistant.messenger.discord._store",
        return_value=store,
    ):
        await async_remove_session(hass)
        await mod.async_logout()
    assert store.async_remove.await_count == 2


@pytest.mark.asyncio
async def test_discord_gateway_session_heartbeat_and_run_loops() -> None:
    """Test gateway opcodes, resume/reconnect, heartbeat timeout, and _run error paths."""
    mod, _ = _make_module()
    mod._session_id = "sess-1"
    mod._seq = 42
    assert mod._hello_answer()["op"] == 6

    ws = _FakeWS(
        [
            MagicMock(type=aiohttp.WSMsgType.BINARY, data=b"x"),
            MagicMock(type=aiohttp.WSMsgType.TEXT, data="{bad"),
            MagicMock(
                type=aiohttp.WSMsgType.TEXT,
                data=json.dumps({"op": 10, "s": 43, "d": {"heartbeat_interval": 1000}}),
            ),
            MagicMock(type=aiohttp.WSMsgType.TEXT, data=json.dumps({"op": 11})),
            MagicMock(type=aiohttp.WSMsgType.TEXT, data=json.dumps({"op": 1})),
            MagicMock(
                type=aiohttp.WSMsgType.TEXT,
                data=json.dumps({"op": 9, "d": False}),
            ),
        ],
        close_code=4007,
    )

    def _create_bg(coro: Any, name: str | None = None) -> asyncio.Task[Any]:
        return asyncio.create_task(coro)

    mod.hass.async_create_background_task = _create_bg

    with patch(
        "custom_components.chatassistant.messenger.discord.asyncio.sleep",
        AsyncMock(),
    ):
        assert await mod._session(ws) is None
    assert ws.sent[0]["op"] == 6
    assert {"op": 1, "d": 43} in ws.sent
    assert mod._session_id is None

    # Test op 7 reconnect + ERROR frame break
    ws_op7 = _FakeWS(
        [MagicMock(type=aiohttp.WSMsgType.TEXT, data=json.dumps({"op": 7}))],
        close_code=4009,
    )
    mod._session_id = "sess-2"
    mod._resume_url = "wss://resume.discord.gg"
    assert await mod._session(ws_op7) is None
    assert mod._session_id is None

    ws_err = _FakeWS([MagicMock(type=aiohttp.WSMsgType.ERROR, data=None)])
    assert await mod._session(ws_err) is None

    # Heartbeat ack then timeout closes websocket with 4000
    ws_hb = _FakeWS([], closed_after=5)
    mod._acked = True
    mod._seq = 9
    with patch(
        "custom_components.chatassistant.messenger.discord.asyncio.sleep",
        AsyncMock(),
    ):
        await mod._heartbeat(ws_hb, 1.0)
    ws_hb.close.assert_awaited_once_with(code=4000)

    # _run: first transient error resets CONNECTED -> STARTING, second DiscordApiError(500) -> STATUS_ERROR, then fatal
    mod.status = STATUS_CONNECTED
    mod._stopping = False
    sleep_calls = 0

    async def _sleep_and_stop(delay: float) -> None:
        nonlocal sleep_calls
        sleep_calls += 1
        if sleep_calls >= 2:
            mod._stopping = True

    mod._client.request = AsyncMock(
        side_effect=[
            aiohttp.ClientError("tmp"),
            DiscordApiError(500, 0, "srv err"),
        ]
    )
    with patch(
        "custom_components.chatassistant.messenger.discord.asyncio.sleep",
        _sleep_and_stop,
    ):
        await mod._run()
    assert mod.status == STATUS_ERROR

    # _run: fatal session stops immediately
    mod._stopping = False
    mod._resume_url = None
    mod._client.request = AsyncMock(return_value={"url": "wss://gw.example"})
    ws_session = MagicMock()
    ws_session.ws_connect = MagicMock(return_value=_FakeWS([]))
    with (
        patch(
            "custom_components.chatassistant.messenger.discord.async_get_clientsession",
            return_value=ws_session,
        ),
        patch.object(mod, "_session", AsyncMock(return_value="token_invalid")),
    ):
        await mod._run()
    assert mod.status == STATUS_UNAUTHORIZED

    # _run: clean non-fatal session reconnect resets backoff then stops
    mod._stopping = False
    mod._resume_url = "wss://gw.example"
    mod._session_id = "s"

    async def _stop_on_session(_ws: Any) -> None:
        mod._stopping = True

    with (
        patch(
            "custom_components.chatassistant.messenger.discord.async_get_clientsession",
            return_value=ws_session,
        ),
        patch.object(mod, "_session", _stop_on_session),
    ):
        await mod._run()


def test_discord_dispatch_presence_channels_and_cache_eviction() -> None:
    """Test remaining dispatch events, cache eviction, previews, and poll validation."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    gid = "800000000000000010"
    cid = "700000000000000010"
    dm_id = "700000000000000011"
    peer = "600000000000000010"

    # Populate presences before READY to cover READY presence reset
    mod._presences[peer] = {gid: MagicMock()}
    mod._dispatch("READY", {"user": {"id": "900000000000000001"}})
    assert not mod._presences

    mod._dispatch("RESUMED", {})
    assert mod.status == STATUS_CONNECTED

    assert mod._add_channel({}) is None
    mod._dispatch(
        "GUILD_CREATE",
        {
            "id": gid,
            "name": "Home",
            "channels": [{"id": cid, "type": 0, "name": "general"}],
            "presences": [
                {"user": {"id": peer}, "status": "idle"},
                {"user": {"id": peer}, "status": "bogus"},
            ],
        },
    )
    mod._dispatch("CHANNEL_CREATE", {"id": dm_id, "type": 1, "recipients": [{"id": peer, "username": "bob"}]})
    mod._dispatch("CHANNEL_DELETE", {"id": dm_id})
    assert peer not in mod._dm_channels

    mod._dispatch("GUILD_DELETE", {"id": gid})
    assert cid not in mod._channels

    # Re-create unknown DM from incoming message, skip deleted and guild unknown channels
    mod._dispatch(
        "MESSAGE_CREATE",
        {
            "id": "1300000000000000010",
            "channel_id": dm_id,
            "content": "DM hi",
            "author": {"id": peer, "username": "bob"},
        },
    )
    assert dm_id in mod._channels
    mod._dispatch(
        "MESSAGE_CREATE",
        {"id": "1300000000000000011", "channel_id": "700000000000000099", "guild_id": gid, "content": "thread"},
    )
    hub.is_deleted.return_value = True
    mod._dispatch("MESSAGE_CREATE", {"id": "1300000000000000012", "channel_id": dm_id, "content": "del"})
    hub.is_deleted.return_value = False

    # _on_edit early exits (missing data, unchanged content, mismatched stamp)
    mod._dispatch("MESSAGE_UPDATE", {"id": "1", "channel_id": "missing"})
    mod._remember({"id": "1300000000000000010", "channel_id": dm_id, "content": "same", "edited_timestamp": "t1"})
    mod._dispatch("MESSAGE_UPDATE", {"id": "1300000000000000010", "channel_id": dm_id, "content": "same", "edited_timestamp": "t1"})
    with patch.object(mod, "_remember", return_value={"id": "1300000000000000010", "edited_timestamp": "other"}):
        mod._dispatch("MESSAGE_UPDATE", {"id": "1300000000000000010", "channel_id": dm_id, "content": "changed", "edited_timestamp": "t2"})

    # Media preview label + poll ignoring non-dict answers
    assert mod._preview({"content": "pic", "attachments": [{"content_type": "image/png"}]}) == "📷 pic"
    poll_msg = mod._message(
        {
            "id": "1300000000000000020",
            "channel_id": dm_id,
            "author": {"id": peer, "username": "bob"},
            "poll": {
                "question": {"text": "Q?"},
                "answers": ["bad", {"answer_id": 1, "poll_media": {"text": "Yes"}}],
            },
        },
        dm_id,
    )
    assert len(poll_msg.poll["options"]) == 1

    # Cache eviction on _messages and _presences
    for idx in range(MESSAGE_CACHE + 2):
        mod._remember({"id": str(1400000000000000000 + idx), "channel_id": dm_id, "content": "x"})
        mod._on_presence({"user": {"id": str(500000000000000000 + idx)}, "status": "online"}, "src")
    assert len(mod._messages) == MESSAGE_CACHE
    assert len(mod._presences) == MESSAGE_CACHE


@pytest.mark.asyncio
async def test_discord_actions_media_search_polls_and_errors() -> None:
    """Test participants, edits/deletes/forwards errors, media CDN, search, read, open_chat, chat_info, polls."""
    mod, hub = _make_module()
    mod.status = STATUS_CONNECTED
    cid = "700000000000000001"
    dm_cid = "700000000000000002"
    mid = "1300000000000000001"
    mod._add_channel({"id": cid, "type": 0, "name": "general"})
    mod._channels[cid].topic = "Topics"  # type: ignore[attr-defined]
    mod._channels[cid].unread = 3
    mod._add_channel({"id": dm_cid, "type": 1, "recipients": [{"id": "600000000000000001", "username": "alice"}]})
    mod._remember({"id": mid, "channel_id": cid, "content": "hello", "author": {"id": "600000000000000002", "username": "carol"}})

    # Validation errors on reactions, typing, edit, delete, forward, upload
    with pytest.raises(MessengerError):
        mod._reaction_path(cid, "bad-id")
    with pytest.raises(MessengerError):
        await mod.async_send_typing("bad-channel")
    with pytest.raises(MessageEditNotAllowed):
        await mod.async_edit_message(cid, "bad", "text")
    with pytest.raises(MessageDeleteNotAllowed):
        await mod.async_delete_message(cid, "bad")
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_forward_message(cid, "bad", cid)
    with pytest.raises(MessengerError, match="10 MB"):
        await mod.async_send_media(
            cid,
            OutgoingMedia(b"x" * (UPLOAD_MAX + 1), "big.bin", "application/octet-stream", "document"),
            "",
        )

    # Delete & forward source remote validation errors
    mod._client.request = AsyncMock(return_value={"id": mid, "channel_id": "other"})
    with pytest.raises(MessageDeleteNotAllowed):
        await mod.async_delete_message(cid, mid)
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_get_forward_source(cid, mid)

    hub.is_deleted.return_value = True
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_forward_message(cid, mid, cid)
    hub.is_deleted.return_value = False

    mod._client.request = AsyncMock(return_value={"id": mid, "channel_id": cid, "sticker_items": [{"name": "s"}]})
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_get_forward_source(cid, mid)

    # async_get_messages 403 / other error and before param + async_send_text with mentions + 403
    mod._client.request = AsyncMock(side_effect=[DiscordApiError(403, 0, "no"), DiscordApiError(500, 0, "fail")])
    with pytest.raises(MessengerError, match="Nachrichtenverlauf"):
        await mod.async_get_messages(cid, 10, before=mid)
    with pytest.raises(DiscordApiError):
        await mod.async_get_messages(cid, 10, before=mid)

    mod._client.request = AsyncMock(
        side_effect=[
            {"id": "1300000000000000050", "channel_id": cid, "content": "hi @u"},
            DiscordApiError(403, 50007, "blocked"),
            DiscordApiError(500, 0, "boom"),
        ]
    )
    sent = await mod.async_send_text(cid, "hi", mentions=[{"id": "600000000000000001"}])
    assert sent["id"] == "1300000000000000050"
    with pytest.raises(MessengerError, match="Berechtigung fehlt"):
        await mod.async_send_text(cid, "hi")
    with pytest.raises(DiscordApiError):
        await mod.async_send_text(cid, "hi")

    # async_reaction_details: missing emoji + 100-item cursor break
    mod._client.request = AsyncMock(return_value={"id": mid, "reactions": [{"emoji": {"name": "👍"}, "count": 1}]})
    empty_state = await mod.async_reaction_details(cid, mid, None)
    assert empty_state.counts == {"👍": 1}

    hundred = [{"id": str(500000000000000000 + i), "username": f"u{i}"} for i in range(99)] + [{"id": "bad", "username": "x"}]
    mod._client.request = AsyncMock(
        side_effect=[
            {"id": mid, "reactions": [{"emoji": {"name": "👍"}, "count": 101}]},
            hundred,
            [],
        ]
    )
    state = await mod.async_reaction_details(cid, mid, "👍")
    assert len(state.names["👍"]) == 100

    # Participants, chat_info, mark_read, open_chat, create_poll, search
    assert await mod.async_list_participants("unknown") == []
    dm_parts = await mod.async_list_participants(dm_cid)
    assert dm_parts[0]["id"] == "600000000000000001"
    ch_info = await mod.async_chat_info(cid)
    assert ch_info["description"] == "Topics"
    assert ch_info["members"][0]["id"] == "600000000000000002"

    await mod.async_mark_read(cid)
    assert mod._channels[cid].unread == 0
    hub.emit.assert_called_with({"type": "read", "module": "discord", "chat_id": cid})

    with pytest.raises(MessengerError, match="Benutzer-ID"):
        await mod.async_open_chat("not-a-snowflake")
    mod._client.request = AsyncMock(return_value={})
    with pytest.raises(MessengerError, match="konnte nicht geöffnet"):
        await mod.async_open_chat("600000000000000005")
    mod._client.request = AsyncMock(return_value={"id": "700000000000000090", "type": 1, "recipients": []})
    opened = await mod.async_open_chat("600000000000000005")
    assert opened["id"] == "700000000000000090"

    mod._client.request = AsyncMock(
        side_effect=[
            [{"id": "1300000000000000091", "channel_id": cid, "content": "match"} for _ in range(5)]
            + [{"id": "1300000000000000090", "channel_id": cid, "content": "other"} for _ in range(95)],
            [],
        ]
    )
    assert len(await mod.async_search(cid, "match", 200)) == 5

    mod._client.request = AsyncMock(
        return_value={"id": "1300000000000000092", "channel_id": cid, "poll": {"question": {"text": "Q"}, "answers": []}}
    )
    poll = await mod.async_create_poll(cid, "Q", ["A", "B"], multiple_answers=True)
    assert poll["poll"]["question"] == "Q"

    # async_get_media paths (invalid id, wrong channel, empty attachments, bad host, HTTP error, too large, ClientError, success)
    with pytest.raises(MessengerError, match="No attachment"):
        await mod.async_get_media(cid, "bad-id")
    mod._messages.pop("1300000000000000080", None)
    mod._client.request = AsyncMock(return_value={"id": "1300000000000000080", "channel_id": "other", "attachments": []})
    with pytest.raises(MessengerError, match="No attachment"):
        await mod.async_get_media(cid, "1300000000000000080")
    mod._remember({"id": "1300000000000000081", "channel_id": cid, "attachments": []})
    with pytest.raises(MessengerError, match="No attachment"):
        await mod.async_get_media(cid, "1300000000000000081")
    mod._remember({"id": "1300000000000000082", "channel_id": cid, "attachments": [{"url": "http://evil.example/a"}]})
    with pytest.raises(MessengerError, match="No attachment"):
        await mod.async_get_media(cid, "1300000000000000082")

    cdn_url = "https://cdn.discordapp.com/attachments/1/2/a.png"
    mod._remember(
        {
            "id": "1300000000000000083",
            "channel_id": cid,
            "attachments": [{"url": cdn_url, "content_type": "image/png; charset=utf-8"}],
        }
    )
    cdn_session = MagicMock()
    cdn_session.get = MagicMock(
        side_effect=[
            _FakeResp(404),
            _FakeResp(200, content_length=MESSENGER_MEDIA_MAX_BYTES + 1),
            _FakeResp(200, body=b"a" * (MESSENGER_MEDIA_MAX_BYTES + 1)),
            aiohttp.ClientError("cdn down"),
            _FakeResp(200, body=b"PNG", content_type="image/png"),
        ]
    )
    with patch(
        "custom_components.chatassistant.messenger.discord.async_get_clientsession",
        return_value=cdn_session,
    ):
        with pytest.raises(MessengerError, match="HTTP 404"):
            await mod.async_get_media(cid, "1300000000000000083")
        with pytest.raises(MessengerError, match="too large"):
            await mod.async_get_media(cid, "1300000000000000083")
        with pytest.raises(MessengerError, match="too large"):
            await mod.async_get_media(cid, "1300000000000000083")
        with pytest.raises(MessengerError, match="Download failed"):
            await mod.async_get_media(cid, "1300000000000000083")
        data, mime = await mod.async_get_media(cid, "1300000000000000083")
        assert (data, mime) == (b"PNG", "image/png")

        # A photo is larger than one network packet and must arrive complete
        photo = bytes(range(256)) * 2000
        cdn_session.get.side_effect = [_FakeResp(200, body=photo)]
        assert (await mod.async_get_media(cid, "1300000000000000083"))[0] == photo


async def test_discord_private_store_is_scoped_to_bot(hass: HomeAssistant) -> None:
    session = {"bot_id": "900000000000000001", "token": "test"}
    mod = DiscordModule(hass, MagicMock(), session)
    await mod._restore_dms(mod.bot_id)
    cid = "700000000000000003"
    peer = "600000000000000001"
    mod._client.request = AsyncMock(
        return_value={
            "id": cid,
            "type": 1,
            "recipients": [{"id": peer, "username": "test"}],
        }
    )
    mod.status = STATUS_CONNECTED
    await mod.async_open_chat(peer)
    await mod._restore_dms(mod.bot_id)
    await mod.async_stop()
    other = DiscordModule(hass, MagicMock(), {"token": "other"})
    await other._restore_dms("900000000000000002")
    assert not other._channels
    await other.async_stop()
    restored = DiscordModule(hass, MagicMock(), session)
    await restored._restore_dms(restored.bot_id)
    assert restored._dm_channels[peer] == cid
    restored._dispatch("CHANNEL_DELETE", {"type": 1, "id": cid})
    await restored.async_stop()
    await restored._restore_dms(restored.bot_id)
    assert not restored._channels
    await restored.async_stop()


@pytest.mark.parametrize(
    ("language", "instruction"), [("de", "aktiviere"), ("en", "enable")]
)
async def test_discord_message_content_error(
    hass: HomeAssistant, language: str, instruction: str
) -> None:
    hass.config.language = language
    module = DiscordModule(hass, MagicMock(), {"token": "test"})
    module._client.request = AsyncMock(return_value={"url": "wss://example.org"})
    module._presence_intent = False
    session = MagicMock()
    session.ws_connect.return_value = _FakeWS([], close_code=4014)
    with patch(
        "custom_components.chatassistant.messenger.discord.async_get_clientsession",
        return_value=session,
    ):
        await module._run()
    assert module.status == STATUS_ERROR
    assert instruction in module.error and "Message Content Intent" in module.error
    assert "Privileged Gateway Intents" in module.error
