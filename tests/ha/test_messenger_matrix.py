"""Unit tests for the Matrix messenger module without network access."""
from __future__ import annotations

import asyncio
from typing import Any, Self
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from custom_components.chatassistant.messenger.base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    GroupManagementUnsupportedError,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    OutgoingMedia,
    PollUnsupportedError,
)
from custom_components.chatassistant.messenger.matrix import (
    EDIT_HISTORY_LIMIT,
    EVENT_CACHE,
    MatrixApiError,
    MatrixClient,
    MatrixDiscoveryError,
    MatrixModule,
    _caption,
    _edit_order,
    _edit_redaction,
    _edit_target,
    _file_info,
    _is_edit_or_redacted,
    _iso,
    _localpart,
    _matrix_group_event,
    _media_kind,
    _mxc_parts,
    _strip_reply_fallback,
    async_discover_homeserver,
    async_load_session,
    async_login,
    async_remove_session,
    async_save_session,
    normalize_homeserver,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

pytestmark = pytest.mark.usefixtures("german_texts")


def _make_module() -> tuple[MatrixModule, MagicMock]:
    hass = MagicMock()
    hub = MagicMock()
    hub.is_deleted.return_value = False
    mod = MatrixModule(
        hass,
        hub,
        {
            "homeserver": "https://matrix.example.org",
            "access_token": "tok-test",
            "user_id": "@alice:example.org",
        },
    )
    return mod, hub


def test_helpers_normalization_and_text() -> None:
    """Test timestamp, localpart, homeserver URL, and reply fallback helpers."""
    assert _iso(0) == "1970-01-01T00:00:00+00:00"
    assert _iso("invalid") is None
    assert _iso(None) is None

    assert _localpart("@bob:example.org") == "bob"
    assert _localpart("plainuser") == "plainuser"

    assert normalize_homeserver("matrix.example.org/") == "https://matrix.example.org"
    assert normalize_homeserver("@alice:chat.example.org") == "https://chat.example.org"
    assert normalize_homeserver("http://127.0.0.1:8008/") == "http://127.0.0.1:8008"

    quoted = "> <@bob:example.org> Hi\n> line 2\n\nActual reply"
    assert _strip_reply_fallback(quoted) == "Actual reply"
    assert _strip_reply_fallback("No quote") == "No quote"


def test_media_caption_file_info_and_mxc() -> None:
    """Test media kind detection, captions, file info, and mxc URI parsing."""
    assert _media_kind({"type": "m.sticker", "content": {}}) == "sticker"
    assert (
        _media_kind({"type": "m.room.message", "content": {"msgtype": "m.image"}})
        == "photo"
    )
    assert (
        _media_kind(
            {
                "type": "m.room.message",
                "content": {"msgtype": "m.audio", "org.matrix.msc3245.voice": {}},
            }
        )
        == "voice"
    )
    assert (
        _media_kind({"type": "m.room.message", "content": {"msgtype": "m.audio"}})
        == "audio"
    )
    assert (
        _media_kind({"type": "m.room.message", "content": {"msgtype": "m.text"}})
        is None
    )

    assert _caption({"body": "pic.jpg", "filename": "pic.jpg"}) == ""
    assert _caption({"body": "Holiday", "filename": "pic.jpg"}) == "Holiday"

    assert _file_info({"content": {}}, "photo") is None
    assert _file_info(
        {
            "content": {
                "filename": "doc.pdf",
                "info": {"size": "not-an-int", "mimetype": "application/pdf"},
            }
        },
        "document",
    ) == {"name": "doc.pdf", "size": 0, "mime": "application/pdf"}

    assert _mxc_parts("mxc://example.org/abc123") == ("example.org", "abc123")
    for bad in ("", "https://example.org/a", "mxc://example.org/", "mxc://host/a/b"):
        with pytest.raises(MessengerError):
            _mxc_parts(bad)


def test_edit_and_redaction_helpers() -> None:
    """Test edit target extraction, ordering, and redaction detection."""
    assert _is_edit_or_redacted({"content": {}}) is True
    assert _is_edit_or_redacted({"content": None}) is True
    assert _is_edit_or_redacted(
        {"content": {"m.relates_to": {"rel_type": "m.replace"}}}
    ) is True
    assert _is_edit_or_redacted({"content": {"msgtype": "m.text", "body": "hi"}}) is False

    edit_ev = {
        "type": "m.room.message",
        "event_id": "$e2",
        "origin_server_ts": 2000,
        "content": {
            "m.relates_to": {"rel_type": "m.replace", "event_id": "$e1"},
            "m.new_content": {"msgtype": "m.text", "body": "fixed"},
        },
    }
    assert _edit_target(edit_ev) == "$e1"
    assert _edit_target({**edit_ev, "state_key": ""}) is None
    assert _edit_target("not-a-dict") is None
    assert _edit_order(edit_ev) == (2000, "$e2")

    assert _edit_redaction(
        {"type": "m.room.redaction", "origin_server_ts": 3000, "redacts": "$e2"}
    ) == ("$e2", 3000)
    assert _edit_redaction(
        {
            "type": "m.room.message",
            "event_id": "$e2",
            "unsigned": {"redacted_because": {"origin_server_ts": 4000}},
        }
    ) == ("$e2", 4000)
    assert _edit_redaction("bad") == (None, 0)


def test_sync_messages_edits_reactions_deletes_and_presence() -> None:
    """Test full in-memory sync processing for rooms, edits, reactions, and deletes."""
    mod, hub = _make_module()
    room_id = "!family:example.org"
    invite_id = "!invite:example.org"

    sync_data: dict[str, Any] = {
        "account_data": {
            "events": [
                {
                    "type": "m.direct",
                    "content": {"@bob:example.org": [room_id]},
                }
            ]
        },
        "presence": {
            "events": [
                {
                    "type": "m.presence",
                    "sender": "@bob:example.org",
                    "content": {"presence": "online", "last_active_ago": 1000},
                }
            ]
        },
        "rooms": {
            "join": {
                room_id: {
                    "summary": {
                        "m.joined_member_count": 2,
                        "m.heroes": ["@bob:example.org"],
                    },
                    "state": {
                        "events": [
                            {
                                "type": "m.room.member",
                                "state_key": "@bob:example.org",
                                "content": {"displayname": "Bob"},
                            },
                            {
                                "type": "m.room.name",
                                "state_key": "",
                                "content": {"name": "Family"},
                            },
                        ]
                    },
                    "timeline": {
                        "events": [
                            {
                                "type": "m.room.message",
                                "event_id": "$m1",
                                "sender": "@bob:example.org",
                                "origin_server_ts": 1000,
                                "content": {"msgtype": "m.text", "body": "Hello"},
                            },
                            {
                                "type": "m.room.message",
                                "event_id": "$m2",
                                "sender": "@alice:example.org",
                                "origin_server_ts": 2000,
                                "content": {
                                    "msgtype": "m.text",
                                    "body": "> <@bob:example.org> Hello\n\nHi Bob",
                                    "m.relates_to": {
                                        "m.in_reply_to": {"event_id": "$m1"}
                                    },
                                },
                            },
                            {
                                "type": "m.reaction",
                                "event_id": "$r1",
                                "sender": "@bob:example.org",
                                "origin_server_ts": 2500,
                                "content": {
                                    "m.relates_to": {
                                        "rel_type": "m.annotation",
                                        "event_id": "$m2",
                                        "key": "👍",
                                    }
                                },
                            },
                            {
                                "type": "m.room.message",
                                "event_id": "$edit1",
                                "sender": "@alice:example.org",
                                "origin_server_ts": 3000,
                                "content": {
                                    "msgtype": "m.text",
                                    "body": "* Hi Bob!",
                                    "m.relates_to": {
                                        "rel_type": "m.replace",
                                        "event_id": "$m2",
                                    },
                                    "m.new_content": {
                                        "msgtype": "m.text",
                                        "body": "Hi Bob!",
                                    },
                                },
                            },
                        ]
                    },
                    "unread_notifications": {"notification_count": 1},
                }
            },
            "invite": {
                invite_id: {
                    "invite_state": {
                        "events": [
                            {
                                "type": "m.room.member",
                                "state_key": "@alice:example.org",
                                "sender": "@bob:example.org",
                                "content": {"membership": "invite"},
                            }
                        ]
                    }
                }
            },
        },
    }

    mod._apply_sync(sync_data, emit=True)

    chat = mod._chat_dict(room_id, mod._rooms[room_id])
    assert chat["name"] == "Family"
    assert chat["kind"] == "user"
    assert chat["presence"]["online"] is True

    inv_chat = mod._chat_dict(invite_id, mod._rooms[invite_id])
    assert inv_chat["last_text"] == "📩 Einladung – Öffnen nimmt sie an"
    assert inv_chat["unread"] == 1

    msg2 = mod._message(mod._events["$m2"], room_id).to_dict()
    assert msg2["text"] == "Hi Bob!"
    assert msg2["edited_at"] == _iso(3000)
    assert msg2["reply"] == {"id": "$m1", "text": "Hello", "sender": "Bob"}
    assert msg2["reaction_counts"] == {"👍": 1}
    assert msg2["reactions"] == {"👍": ["Bob"]}

    # Redact the edit -> restores original text and sets edit_updated_at
    mod._apply_sync(
        {
            "rooms": {
                "join": {
                    room_id: {
                        "timeline": {
                            "events": [
                                {
                                    "type": "m.room.redaction",
                                    "event_id": "$red_edit",
                                    "origin_server_ts": 4000,
                                    "redacts": "$edit1",
                                }
                            ]
                        }
                    }
                }
            }
        },
        emit=True,
    )
    restored = mod._message(mod._events["$m2"], room_id).to_dict()
    assert restored["text"] == "Hi Bob"
    assert restored["edit_updated_at"] == _iso(4000)

    # Encrypted message and usable filtering with malformed entries
    usable = mod._usable(
        ["bad", {"type": "m.room.encrypted", "event_id": "$enc", "content": {"ciphertext": "x"}}],
        room_id,
    )
    assert len(usable) == 1
    enc_msg = mod._message(usable[0], room_id).to_dict()
    assert enc_msg["text"] == (
        "🔒 Verschlüsselte Nachricht – in ChatAssistant nicht lesbar"
    )
    assert enc_msg.get("edit_allowed") is None
    assert enc_msg["reaction_allowed"] is False

    # Redact original message -> marks deleted in hub
    mod._apply_sync(
        {
            "rooms": {
                "join": {
                    room_id: {
                        "timeline": {
                            "events": [
                                {
                                    "type": "m.room.redaction",
                                    "event_id": "$red_m1",
                                    "origin_server_ts": 5000,
                                    "redacts": "$m1",
                                }
                            ]
                        }
                    }
                }
            }
        },
        emit=True,
    )
    hub.emit_deleted.assert_called_once()
    assert hub.emit_deleted.call_args.args[:3] == ("matrix", room_id, "$m1")


@pytest.mark.asyncio
async def test_send_edit_and_writable_errors() -> None:
    """Test mocked HTTP send/edit calls and writable room validation."""
    mod, _ = _make_module()
    mod.status = "connected"
    room = mod._room("!r1:example.org")
    room.encrypted = True

    with pytest.raises(MessengerError):
        mod._check_writable("!missing:example.org")
    with pytest.raises(MessengerError):
        mod._check_writable("!r1:example.org")

    room.encrypted = False
    mod._client.request = AsyncMock(return_value={"event_id": "$new1"})
    sent = await mod.async_send_text("!r1:example.org", "Hello", reply_to="$prev")
    assert sent["id"] == "$new1"
    call_args = mod._client.request.call_args
    assert call_args.kwargs["json_body"]["m.relates_to"] == {
        "m.in_reply_to": {"event_id": "$prev"}
    }


class _FakeMatrixResp:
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
        self._body = body
        self.content_type = content_type
        self.content_length = content_length
        self.content = None

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self, content_type: Any = None) -> Any:
        if self._json_error is not None:
            raise self._json_error
        return self._json_data

    async def read(self) -> bytes:
        return self._body


@pytest.mark.asyncio
async def test_matrix_client_discovery_login_session_and_run_loop() -> None:
    """Test MatrixClient raw/error handling, .well-known discovery, login, session store, and _run."""
    hass = MagicMock()
    client = MatrixClient(hass, "https://matrix.example.org", "tok")
    session = MagicMock()
    session.request = MagicMock(
        side_effect=[
            _FakeMatrixResp(502, json_error=ValueError("bad")),
            _FakeMatrixResp(200, content_length=100),
            _FakeMatrixResp(200, body=b"x" * 11),
            _FakeMatrixResp(200, body=b"ok", content_type="image/png"),
        ]
    )
    with patch(
        "custom_components.chatassistant.messenger.matrix.async_get_clientsession",
        return_value=session,
    ):
        with pytest.raises(MatrixApiError, match="HTTP 502"):
            await client.request("POST", "/_matrix/media/v3/upload", data=b"a", content_type="image/jpeg")
        assert session.request.call_args.kwargs["headers"]["Content-Type"] == "image/jpeg"
        with pytest.raises(MessengerError, match="File too large"):
            await client.request("GET", "/media", raw=True, max_bytes=10)
        with pytest.raises(MessengerError, match="File too large"):
            await client.request("GET", "/media", raw=True, max_bytes=10)
        assert await client.request("GET", "/media", raw=True, max_bytes=10) == (b"ok", "image/png")

    err_session = MagicMock()
    err_session.request = MagicMock(side_effect=aiohttp.ClientError("unreachable"))
    with (
        patch(
            "custom_components.chatassistant.messenger.matrix.async_get_clientsession",
            return_value=err_session,
        ),
        pytest.raises(MessengerError, match="Matrix server not reachable"),
    ):
        await client.request("GET", "/down")

    # Delegation and a direct homeserver without discovery.
    with patch.object(
        MatrixClient,
        "request",
        AsyncMock(
            side_effect=[
                {"m.homeserver": {"base_url": "https://api.example.org/"}},
                {"versions": ["v1.13"]},
                MatrixApiError(404, "M_NOT_FOUND", "no well-known"),
                {"versions": ["v1.13"]},
            ]
        ),
    ):
        assert await async_discover_homeserver(hass, "example.org") == "https://api.example.org"
        assert await async_discover_homeserver(hass, "fallback.example.org") == "https://fallback.example.org"

    # async_login with token and with password + well_known override
    with (
        patch(
            "custom_components.chatassistant.messenger.matrix.async_discover_homeserver",
            AsyncMock(return_value="https://matrix.example.org"),
        ),
        patch.object(
            MatrixClient,
            "request",
            AsyncMock(
                side_effect=[
                    {"user_id": "@alice:example.org", "device_id": "DEV1"},
                    {
                        "access_token": "pw-tok",
                        "well_known": {"m.homeserver": {"base_url": "https://hs2.example.org/"}},
                    },
                    {"versions": ["v1.13"]},
                    {"user_id": "@alice:hs2.example.org", "device_id": "DEV2"},
                ]
            ),
        ),
    ):
        tok_res = await async_login(hass, "https://matrix.example.org", "@alice:example.org", "", "tok-1")
        assert tok_res["owns_session"] is False
        assert tok_res["device_id"] == "DEV1"
        pw_res = await async_login(hass, "", "alice:example.org", "secret", "")
        assert pw_res["owns_session"] is True
        assert pw_res["homeserver"] == "https://hs2.example.org"
        assert pw_res["access_token"] == "pw-tok"

    # Session store helpers and async_logout
    store = MagicMock(
        async_load=AsyncMock(
            side_effect=[
                None,
                {
                    "homeserver": "https://matrix.example.org",
                    "access_token": "t",
                    "owns_session": True,
                },
            ]
        ),
        async_save=AsyncMock(),
        async_remove=AsyncMock(),
    )
    with (
        patch("custom_components.chatassistant.messenger.matrix._store", return_value=store),
        patch.object(MatrixClient, "request", AsyncMock(side_effect=MessengerError("logout failed"))),
    ):
        assert await async_load_session(hass) is None
        await async_save_session(hass, {"homeserver": "https://matrix.example.org", "access_token": "t"})
        store.async_save.assert_awaited_once()
        await async_remove_session(hass)
        store.async_remove.assert_awaited_once()

    mod, _ = _make_module()
    with patch("custom_components.chatassistant.messenger.matrix.async_remove_session", AsyncMock()) as rem:
        await mod.async_logout()
        rem.assert_awaited_once_with(mod.hass)

    # _run error path sleeps once on transient error, then stops cleanly when _stopping turns True
    mod._stopping = False
    calls = 0

    async def _run_req(*_args: Any, **_kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TimeoutError("tmp")
        mod._stopping = True
        raise MatrixApiError(500, "M_UNKNOWN", "server err")

    mod._client.request = _run_req  # type: ignore[method-assign]
    with patch("custom_components.chatassistant.messenger.matrix.asyncio.sleep", AsyncMock()):
        await mod._run()
    assert mod.status == STATUS_ERROR


@pytest.mark.parametrize("invalid", [None, [], {}, {"next_batch": ""}])
async def test_matrix_empty_sync_retries_initial_history(invalid: Any) -> None:
    """A broken first response must not turn old history into new messages."""
    mod, hub = _make_module()
    hub.archive.enabled = False
    history = {
        "type": "m.room.message",
        "event_id": "$old",
        "sender": "@peer:example.org",
        "content": {"msgtype": "m.text", "body": "history"},
    }

    async def sync(*args: Any, **kwargs: Any) -> Any:
        if request.await_count == 1:
            return invalid
        mod._stopping = True
        room = {"timeline": {"events": [history]}}
        return {
            "next_batch": "s1",
            "rooms": {"join": {"!room:example.org": room}},
        }

    request = AsyncMock(side_effect=sync)
    wait = AsyncMock()
    with (
        patch.object(mod._client, "request", request),
        patch("custom_components.chatassistant.messenger.matrix.asyncio.sleep", wait),
    ):
        await mod._run()
    assert mod._since == "s1"
    assert mod.status == STATUS_CONNECTED
    assert "$old" in mod._events
    assert not any(c.args[0]["type"] == "message" for c in hub.emit.call_args_list)
    wait.assert_awaited_once_with(2)


def test_matrix_group_events_sync_state_receipts_and_evictions() -> None:
    """Test _matrix_group_event, room state/leave/receipt/unread handling, polls, reactions, and caches."""
    assert _matrix_group_event({"type": "m.room.name", "content": {"name": "New"}}, "Alice")["type"] == "name_changed"
    assert _matrix_group_event({"type": "m.room.power_levels", "content": {}}, "Alice")["type"] == "admin_changed"
    assert _matrix_group_event({"type": "m.room.member", "state_key": "@b:ex", "content": {"membership": "join"}}, "A")["type"] == "joined"
    assert _matrix_group_event({"type": "m.room.member", "state_key": "@b:ex", "content": {"membership": "ban"}}, "A")["type"] == "left"

    mod, hub = _make_module()
    room_id = "!grp:example.org"
    left_id = "!left:example.org"
    mod._room(left_id)
    room = mod._room(room_id)
    room.unread = 2
    room.presence = ("@old:example.org", MagicMock())
    room.heroes = ["@bob:example.org"]

    # Sync with state, m.direct clearing stale presence, leave, group events, receipts, unread->0, emote, encrypted, media
    sync_payload: dict[str, Any] = {
        "account_data": {
            "events": [{"type": "m.direct", "content": {"@bob:example.org": [room_id]}}]
        },
        "presence": {
            "events": [
                {"type": "other"},
                {"type": "m.presence", "sender": "@alice:example.org", "content": {"presence": "online"}},
                {"type": "m.presence", "sender": "@carol:example.org", "content": {"presence": "online"}},
            ]
        },
        "rooms": {
            "leave": {left_id: {}},
            "join": {
                room_id: {
                    "state": {
                        "events": [
                            "not-a-dict",
                            {"type": "m.room.canonical_alias", "content": {"alias": "#grp:example.org"}},
                            {"type": "m.room.encryption", "content": {}},
                            {"type": "m.room.power_levels", "content": {"users_default": 0, "users": {"@alice:example.org": 100, "@bob:example.org": 50}}},
                            {
                                "type": "m.room.member",
                                "state_key": "@bob:example.org",
                                "content": {"membership": "join", "displayname": "Bob", "avatar_url": "mxc://example.org/av1"},
                            },
                        ]
                    },
                    "timeline": {
                        "events": [
                            {
                                "type": "m.room.name",
                                "event_id": "$ge1",
                                "sender": "@bob:example.org",
                                "origin_server_ts": 1000,
                                "content": {"name": "New Name"},
                            },
                            {
                                "type": "m.room.message",
                                "event_id": "$emote1",
                                "sender": "@bob:example.org",
                                "origin_server_ts": 1500,
                                "content": {"msgtype": "m.emote", "body": "waves"},
                            },
                            {
                                "type": "m.room.message",
                                "event_id": "$del1",
                                "sender": "@bob:example.org",
                                "origin_server_ts": 1600,
                                "content": {"msgtype": "m.text", "body": "gone"},
                            },
                        ]
                    },
                    "ephemeral": {
                        "events": [
                            "bad-ephem",
                            {"type": "m.other", "content": {}},
                            {
                                "type": "m.receipt",
                                "content": {
                                    "$emote1": {
                                        "m.read": {"@alice:example.org": {"ts": 1500}},
                                        "m.read.private": {"@bob:example.org": {"ts": 1500}},
                                    }
                                },
                            },
                        ]
                    },
                    "unread_notifications": {"notification_count": 0},
                }
            },
        },
    }
    hub.is_deleted.side_effect = lambda _m, _c, mid: mid == "$del1"
    mod._apply_sync(sync_payload, emit=True)
    hub.is_deleted.side_effect = None
    hub.is_deleted.return_value = False

    assert left_id not in mod._rooms
    assert room.encrypted is True
    assert room.alias == "#grp:example.org"
    assert room.unread == 0
    assert mod._message(mod._events["$emote1"], room_id).text.startswith("* Bob waves")

    # _clear_changed_presence triggers when peer changes
    room.heroes = ["@carol:example.org"]
    mod._clear_changed_presence(room_id, room)
    assert room.presence is None

    # Direct room fallback for _presence_peer, _room_name via alias, _room_avatar via member mxc, _preview helpers
    room2 = mod._room("!dir:example.org")
    room2.direct = True
    room2.alias = "#dir:example.org"
    room2.member_avatars["@bob:example.org"] = "mxc://example.org/av2"
    mod._direct["@bob:example.org"] = ["!dir:example.org"]
    assert mod._presence_peer("!dir:example.org", room2) == "@bob:example.org"
    assert mod._room_name("!dir:example.org", room2) == "#dir:example.org"
    assert mod._avatar_source("!dir:example.org", room2) == "mxc://example.org/av2"
    assert mod._preview({"type": "m.room.encrypted"}) == "🔒"
    assert mod._preview({"type": "m.room.message", "content": {"msgtype": "m.image", "filename": "x.png", "body": "x.png"}}) == "📷"
    assert mod._reply_ref({}) is None
    mod._remember({"content": {}}, room_id)  # no event_id -> ignored

    # _apply_reactions edge cases and _apply_poll_responses edge cases
    mod._apply_reactions(
        room_id,
        [
            "not-dict",
            {"type": "m.reaction", "content": "bad"},
            {"type": "m.reaction", "event_id": "$r_empty", "sender": "@b:e", "content": {"m.relates_to": {"rel_type": "x"}}},
            {"type": "m.reaction", "event_id": "$r_bad", "sender": "", "content": {"m.relates_to": {"rel_type": "m.annotation"}}},
            {"type": "m.reaction", "event_id": "$r_long", "sender": "@b:e", "content": {"m.relates_to": {"rel_type": "m.annotation", "event_id": "$m", "key": "x" * 129}}},
            {"type": "m.room.redaction", "content": {}},
            {"type": "m.reaction", "event_id": "$r_other", "unsigned": {"redacted_because": {"type": "m.room.redaction"}}, "content": {}},
            {"type": "m.reaction", "event_id": "$r_x", "sender": "@b:e", "content": {"m.relates_to": {"rel_type": "m.annotation", "event_id": "$m", "key": "👍"}}},
        ],
    )
    mod._apply_reactions("!other:example.org", [{"type": "m.room.redaction", "redacts": "$r_x", "content": {}}])

    assert mod._recompute_poll(room_id, "$unknown_poll") is None
    mod._apply_polls(
        room_id,
        [
            "bad",
            {"type": "m.poll.response", "content": "bad"},
            {"type": "m.poll.response", "sender": "", "content": {"m.relates_to": {}}},
            {
                "type": "m.poll.response",
                "sender": "@bob:example.org",
                "content": {
                    "m.relates_to": {"rel_type": "m.reference", "event_id": "$missing"},
                    "m.poll.response": {"answers": ["a"]},
                },
            },
        ],
    )
    # Poll with non-dict answer + cached vote triggering _recompute_poll during _message
    mod._poll_votes[(room_id, "$poll1")] = {"@bob:example.org": (1500, ["0"])}
    poll_msg = mod._message(
        {
            "type": "m.poll.start",
            "event_id": "$poll1",
            "sender": "@bob:example.org",
            "origin_server_ts": 2000,
            "content": {
                "m.poll": {
                    "question": {"m.text": "Lunch?"},
                    "answers": ["bad-ans", {"id": "0", "m.text": "Pizza"}],
                }
            },
        },
        room_id,
    )
    assert poll_msg.poll["question"] == "Lunch?"

    # _apply_deletions updates last_event + deletes cached edits; _replacement edge cases; _emit_edit non-msg
    room.last_event = {"event_id": "$emote1"}
    mod._edits[(room_id, "$emote1", "@bob:example.org")] = {"$e": {}}
    mod._apply_deletions(room_id, [{"type": "m.room.redaction", "redacts": "$emote1", "origin_server_ts": 5000}])
    assert (room_id, "$emote1", "@bob:example.org") not in mod._edits
    assert mod._replacement({"type": "m.room.message", "content": {"msgtype": "m.text", "body": "a"}}, room_id) is None
    bundled_newer = mod._replacement(
        {
            "type": "m.room.message",
            "event_id": "$target1",
            "sender": "@bob:example.org",
            "content": {"msgtype": "m.text", "body": "orig"},
            "unsigned": {
                "m.relations": {
                    "m.replace": {
                        "type": "m.room.message",
                        "event_id": "$b2",
                        "origin_server_ts": 9000,
                        "sender": "@bob:example.org",
                        "content": {
                            "m.relates_to": {"rel_type": "m.replace", "event_id": "$target1"},
                            "m.new_content": {"msgtype": "m.text", "body": "b"},
                        },
                    }
                }
            },
        },
        room_id,
    )
    assert bundled_newer is not None and bundled_newer["event_id"] == "$b2"
    mod._emit_edit(room_id, "$missing_evt")

    # _cache_edit over EDIT_HISTORY_LIMIT + EVENT_CACHE eviction across caches
    for i in range(EDIT_HISTORY_LIMIT + 3):
        mod._cache_edit(
            room_id,
            {
                "type": "m.room.message",
                "event_id": f"$ed{i}",
                "sender": "@bob:example.org",
                "origin_server_ts": 100 + i,
                "content": {
                    "m.relates_to": {"rel_type": "m.replace", "event_id": "$target_many"},
                    "m.new_content": {"msgtype": "m.text", "body": f"v{i}"},
                },
            },
        )
    assert len(mod._edits[(room_id, "$target_many", "@bob:example.org")]) == EDIT_HISTORY_LIMIT

    for idx in range(EVENT_CACHE + 2):
        mod._remember({"type": "m.room.message", "event_id": f"$c{idx}", "content": {"body": "x"}}, room_id)
        mod._remember_poll(room_id, f"$p{idx}", {"question": "q", "options": []})
        mod._cache_edit(
            room_id,
            {
                "type": "m.room.message",
                "event_id": f"$ce{idx}",
                "sender": "@bob:example.org",
                "origin_server_ts": idx,
                "content": {
                    "m.relates_to": {"rel_type": "m.replace", "event_id": f"$ct{idx}"},
                    "m.new_content": {"msgtype": "m.text", "body": "v"},
                },
            },
        )
        mod._apply_reactions(
            room_id,
            [{"type": "m.reaction", "event_id": f"$rx{idx}", "sender": "@b:e", "content": {"m.relates_to": {"rel_type": "m.annotation", "event_id": "$m", "key": "👍"}}}],
        )
    for idx in range(EVENT_CACHE + 2):
        mod._redact_edit(room_id, f"$ce{idx}", idx + 1)
    assert len(mod._events) == EVENT_CACHE
    assert len(mod._polls) == EVENT_CACHE
    assert len(mod._edits) == EVENT_CACHE
    assert len(mod._redacted_edits) == EVENT_CACHE
    assert len(mod._edit_restorations) == EVENT_CACHE
    assert len(mod._reaction_events) == EVENT_CACHE


@pytest.mark.asyncio
async def test_matrix_actions_media_groups_search_polls_and_errors() -> None:
    """Test disconnected/permission checks, search fallback, media v3/v1, groups, open_chat, polls."""
    mod, _ = _make_module()
    with pytest.raises(MessengerError, match="not connected"):
        mod._require_connected()

    mod.status = STATUS_CONNECTED
    room_id = "!grp:example.org"
    inv_id = "!inv:example.org"
    enc_id = "!enc:example.org"
    dir_id = "!dir:example.org"
    room = mod._room(room_id)
    room.name = "Group"
    room.topic = "Info"
    room.members = {"@alice:example.org": "Alice", "@bob:example.org": "Bob", "@carol:example.org": "Carol"}
    room.power_levels = {"users_default": 0, "users": {"@alice:example.org": 100, "@bob:example.org": 50}}
    room.last_event = {"event_id": "$last1"}
    room.unread = 4

    inv = mod._room(inv_id)
    inv.invite = True
    inv.direct = True
    inv.inviter = "@bob:example.org"

    enc = mod._room(enc_id)
    enc.encrypted = True

    direct = mod._room(dir_id)
    direct.direct = True

    # _ensure_joined + _add_direct (including error suppression and duplicate short-circuit)
    mod._client.request = AsyncMock(side_effect=[{}, MessengerError("m.direct failed")])
    await mod._ensure_joined(inv_id)
    assert inv.invite is False
    assert inv_id in mod._direct["@bob:example.org"]
    await mod._add_direct("@bob:example.org", inv_id)  # already added -> returns early

    # _fetch_event error path + redaction trigger
    mod._remember({"type": "m.room.message", "event_id": "$orig1", "sender": "@bob:example.org", "origin_server_ts": 10, "content": {"msgtype": "m.text", "body": "Orig"}}, room_id)
    mod._cache_edit(room_id, {"type": "m.room.message", "event_id": "$ed_orig", "sender": "@bob:example.org", "origin_server_ts": 20, "content": {"m.relates_to": {"rel_type": "m.replace", "event_id": "$orig1"}, "m.new_content": {"msgtype": "m.text", "body": "Edited"}}})
    mod._client.request = AsyncMock(
        side_effect=[
            TimeoutError("slow"),
            {"type": "m.room.redaction", "event_id": "$red_fetch", "redacts": "$ed_orig", "origin_server_ts": 30},
        ]
    )
    await mod._fetch_event(room_id, "$missing_evt", index_bundle=True)
    await mod._fetch_event(room_id, "$red_fetch", index_bundle=True)

    # Validation / unsupported error paths
    assert await mod.async_get_messages(room_id, 10, "$already") == []
    mod._client.request = AsyncMock(side_effect=[{"chunk": [], "end": "tok2"}, {"chunk": [], "end": None}])
    await mod.async_get_messages(room_id, 10, "ev:tok1")

    assert await mod.async_list_participants("!none:example.org") == []
    with pytest.raises(MessageEditNotAllowed):
        await mod.async_edit_message(room_id, "not-ev", "x")
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_forward_message(room_id, "not-ev", room_id)
    mod._client.request = AsyncMock(return_value={"type": "m.room.message", "event_id": "$x1", "room_id": "!other:example.org", "content": {"body": "x"}})
    with pytest.raises(MessageForwardNotAllowed):
        await mod.async_forward_message(room_id, "$x1", room_id)
    with pytest.raises(MessageDeleteNotAllowed):
        await mod.async_delete_message(room_id, "not-ev")
    with pytest.raises(MessengerError):
        await mod.async_send_typing(enc_id)
    with pytest.raises(MessengerError):
        await mod.async_react(room_id, "bad", "👍", remove=False)
    with pytest.raises(HomeAssistantError):
        await mod.async_send_sticker(room_id, OutgoingMedia(b"png", "s.png", "image/png", "sticker"))

    # Reaction removal pagination
    mod._client.request = AsyncMock(
        side_effect=[
            {"chunk": [], "next_batch": "nb1"},
            {"chunk": [{"type": "m.reaction", "event_id": "$rx_del", "sender": mod.user_id, "content": {"m.relates_to": {"rel_type": "m.annotation", "event_id": "$orig1", "key": "👍"}}}]},
            {},
        ]
    )
    await mod.async_react(room_id, "$orig1", "👍", remove=True)

    # async_send_media: voice fallback (converted is None) + converted voice with duration + async_search fallback to _scan
    ogg = OutgoingMedia(b"ogg", "v.ogg", "audio/ogg", "voice", duration=5)
    with patch("custom_components.chatassistant.messenger.matrix.async_convert_voice", AsyncMock(side_effect=[None, ogg])):
        mod._client.request = AsyncMock(
            side_effect=[
                {"m.upload.size": 1024},
                {"content_uri": "mxc://example.org/u1"},
                {"event_id": "$sent_v1"},
                {"content_uri": "mxc://example.org/u2"},
                {"event_id": "$sent_v2"},
            ]
        )
        sent_media = await mod.async_send_media(room_id, OutgoingMedia(b"wav", "v.wav", "audio/wav", "voice", duration=5), "Voice")
        assert sent_media["id"] == "$sent_v1"
        sent_voice = await mod.async_send_media(room_id, ogg, "Voice")
        assert sent_voice["id"] == "$sent_v2"

    mod._client.request = AsyncMock(
        side_effect=[
            MatrixApiError(500, "M_UNKNOWN", "search disabled"),
            {"chunk": [{"type": "m.room.message", "event_id": "$s1", "sender": "@bob:example.org", "origin_server_ts": 50, "content": {"msgtype": "m.text", "body": "needle hit"}}], "end": "end1"},
            {"chunk": []},
        ]
    )
    hits = await mod.async_search(room_id, "needle", 5)
    assert len(hits) == 1 and hits[0]["id"] == "$s1"

    # async_mark_read (skips empty/missing, then marks read)
    await mod.async_mark_read("!missing:example.org")
    mod._client.request = AsyncMock(return_value={})
    await mod.async_mark_read(room_id)
    assert room.unread == 0

    # async_get_media error paths + avatar unsupported mime + v1->v3 download fallback
    mod._hub.is_deleted.return_value = True
    with pytest.raises(MessengerError):
        await mod.async_get_media(room_id, "$deleted")
    mod._hub.is_deleted.return_value = False

    room.avatar = "mxc://example.org/av"
    av_id = mod._avatar_id(room.avatar)
    mod._client.request = AsyncMock(return_value=(b"txt", "text/plain"))
    with pytest.raises(MessengerError, match="Unsupported avatar"):
        await mod.async_get_media(room_id, av_id)

    mod._client.request = AsyncMock(
        return_value={"type": "m.room.message", "event_id": "$uncached", "room_id": "!other:example.org", "content": {}}
    )
    with pytest.raises(MessengerError):
        await mod.async_get_media(room_id, "$uncached")

    mod._client.request = AsyncMock(
        side_effect=[
            MatrixApiError(404, "M_NOT_FOUND", "no v1"),
            (b"JPEG", "image/jpeg"),
        ]
    )
    assert await mod._download_media("mxc://example.org/m1") == (b"JPEG", "image/jpeg")

    # async_open_chat, async_chat_info, group management (including avatar upload!), and polls errors
    with pytest.raises(MessengerError, match="Matrix ID"):
        await mod.async_open_chat("not-an-id")
    mod._direct["@dave:example.org"] = [dir_id]
    assert (await mod.async_open_chat("@dave:example.org"))["id"] == dir_id

    mod._client.request = AsyncMock(return_value={})
    with pytest.raises(MessengerError, match="did not create"):
        await mod.async_open_chat("@newuser:example.org")
    mod._client.request = AsyncMock(side_effect=[{"room_id": "!newdm:example.org"}, {}])
    created_dm = await mod.async_open_chat("@newuser:example.org")
    assert created_dm["id"] == "!newdm:example.org"

    with pytest.raises(MessengerError, match="Unknown Matrix room"):
        await mod.async_chat_info("!unknown:example.org")
    info = await mod.async_chat_info(room_id)
    assert info["description"] == "Info"
    assert info["is_admin"] is True

    with pytest.raises(MessengerError, match="Unknown Matrix room"):
        mod._require_unencrypted_room("!unknown:example.org")
    with pytest.raises(GroupManagementUnsupportedError):
        mod._require_unencrypted_room(dir_id)

    # Real MatrixClient path for async_group_update with avatar upload + name/description/members/admin/leave
    mod._client.request = MatrixClient.request.__get__(mod._client, MatrixClient)  # type: ignore[method-assign]
    http_session = MagicMock()
    http_session.request = MagicMock(
        side_effect=[
            _FakeMatrixResp(200, {}),
            _FakeMatrixResp(200, {}),
            _FakeMatrixResp(200, {"content_uri": "mxc://example.org/newav"}),
            _FakeMatrixResp(200, {}),
            _FakeMatrixResp(200, {}),
            _FakeMatrixResp(200, {}),
            _FakeMatrixResp(200, {"users": {}}),
            _FakeMatrixResp(200, {}),
            _FakeMatrixResp(200, {}),
        ]
    )
    with patch(
        "custom_components.chatassistant.messenger.matrix.async_get_clientsession",
        return_value=http_session,
    ):
        updated = await mod.async_group_update(room_id, name="Renamed", description="New desc", avatar=b"JPG")
        assert updated == {"name": "Renamed", "description": "New desc", "avatar": True}
        members_res = await mod.async_group_members(room_id, "add", ["@eve:example.org"])
        assert members_res == {"action": "add", "member_ids": ["@eve:example.org"]}
        admin_res = await mod.async_group_admin(room_id, "@eve:example.org", True)
        assert admin_res == {"member_id": "@eve:example.org", "admin": True}
        await mod.async_group_leave(room_id)

    with pytest.raises(MessengerError, match="Unknown Matrix room"):
        await mod.async_create_poll("!unknown:example.org", "Q", ["A", "B"])
    with pytest.raises(MessengerError, match="Unknown Matrix room"):
        await mod.async_vote_poll("!unknown:example.org", "$p", ["0"])
    with pytest.raises(PollUnsupportedError):
        await mod.async_vote_poll(enc_id, "$p", ["0"])


@pytest.mark.parametrize(
    ("responses", "limit"),
    [
        ([{"m.upload.size": 1024}], 1024),
        ([MessengerError("legacy"), {"m.upload.size": 512}], 512),
        ([{"m.upload.size": 2**30}], 15 * 1024**2),
        ([{"m.upload.size": True}, ValueError()], 15 * 1024**2),
    ],
)
async def test_matrix_upload_limit(responses: list[Any], limit: int) -> None:
    """Expose the cached bound to the card and enforce it before POST."""
    mod, _ = _make_module()
    mod.status = STATUS_CONNECTED
    mod._room("!room:example.org")
    request = mod._client.request = AsyncMock(side_effect=responses)
    for _ in range(2):
        assert (await mod.async_list_chats(1))[0]["upload_max_bytes"] == limit
    if limit <= 1024:
        media = OutgoingMedia(bytes(limit + 1), "x.jpg", "image/jpeg", "photo")
        with pytest.raises(HomeAssistantError) as exc:
            await mod.async_send_media("!room:example.org", media, "")
        assert exc.value.translation_key == "messenger_upload_too_large"
    paths = ["/_matrix/client/v1/media/config", "/_matrix/media/v3/config"]
    assert [c.args for c in request.await_args_list] == [
        ("GET", path) for path in paths[: len(responses)]
    ]


@pytest.mark.parametrize("owned", [True, False, None])
async def test_matrix_log_out_only_owned_devices(
    hass: HomeAssistant, owned: bool | None
) -> None:
    session: dict[str, Any] = {
        "homeserver": "https://example.org",
        "access_token": "fixture",
    }
    if owned is not None:
        session["owns_session"] = owned
    await async_save_session(hass, session)
    with patch.object(MatrixClient, "request", return_value={}) as request:
        await async_remove_session(hass)
        if owned:
            request.assert_awaited_once_with(
                "POST", "/_matrix/client/v3/logout", json_body={}, timeout=10
            )
        else:
            request.assert_not_awaited()
    assert await async_load_session(hass) is None


@pytest.mark.parametrize("valid", [True, False])
@pytest.mark.parametrize(
    "reply",
    [
        _FakeMatrixResp(json_error=ValueError(), content_type="text/html"),
        _FakeMatrixResp(json_data=[]),
        _FakeMatrixResp(json_data={"m.homeserver": "invalid"}),
        _FakeMatrixResp(json_data={"m.homeserver": {"base_url": "https://"}}),
        _FakeMatrixResp(json_data={"m.homeserver": {"base_url": "http://example.org"}}),
        _FakeMatrixResp(
            json_data={"m.homeserver": {"base_url": "https://example.org"}}
        ),
        _FakeMatrixResp(403),
        _FakeMatrixResp(404),
        _FakeMatrixResp(502),
        TimeoutError(),
    ],
)
async def test_matrix_discovery_checks_input(
    reply: _FakeMatrixResp | TimeoutError, valid: bool
) -> None:
    """Only a verified API can receive the token after discovery fails."""
    base = "https://example.org"
    session = MagicMock()
    session.request.side_effect = [
        reply,
        _FakeMatrixResp(json_data={"versions": ["v1.13"] if valid else []}),
        _FakeMatrixResp(json_data={"user_id": "@me:example.org"}),
    ]
    with patch(
        "custom_components.chatassistant.messenger.matrix.async_get_clientsession",
        return_value=session,
    ):
        if valid:
            login = await async_login(MagicMock(), base, "", "", "fixture")
            assert login["homeserver"] == base
        else:
            with pytest.raises(MatrixDiscoveryError):
                await async_login(MagicMock(), base, "", "", "fixture")
    calls = session.request.call_args_list
    assert len(calls) == (3 if valid else 2)
    assert calls[0].args == ("GET", f"{base}/.well-known/matrix/client")
    assert calls[1].args == ("GET", f"{base}/_matrix/client/versions")
    assert all("Authorization" not in c.kwargs["headers"] for c in calls[:2])


async def test_matrix_invalid_delegate_uses_verified_input() -> None:
    """Keep the supplied path prefix when the delegated API is invalid."""
    base = "https://example.org/chat"
    session = MagicMock()
    session.request.side_effect = [
        _FakeMatrixResp(
            json_data={"m.homeserver": {"base_url": "https://api.example.org"}}
        ),
        _FakeMatrixResp(json_data={"versions": []}),
        _FakeMatrixResp(json_data={"versions": ["v1.13"]}),
    ]
    with patch(
        "custom_components.chatassistant.messenger.matrix.async_get_clientsession",
        return_value=session,
    ):
        assert await async_discover_homeserver(MagicMock(), base) == base
    assert [c.args[1] for c in session.request.call_args_list] == [
        "https://example.org/.well-known/matrix/client",
        "https://api.example.org/_matrix/client/versions",
        f"{base}/_matrix/client/versions",
    ]


@pytest.mark.parametrize("kind", ["invite", "direct", "group"])
@pytest.mark.parametrize("encrypted", [False, True])
async def test_matrix_waits_for_joined_state(kind: str, encrypted: bool) -> None:
    mod, _ = _make_module()
    mod.status = STATUS_CONNECTED
    room_id = "!new:example.org"
    mod._refresh_upload_limit = AsyncMock()
    request = mod._client.request = AsyncMock(return_value={"room_id": room_id})
    if kind == "invite":
        invite = {"invite_state": {"events": []}}
        mod._apply_sync({"rooms": {"invite": {room_id: invite}}}, emit=False)
        await mod._ensure_joined(room_id)
    elif kind == "direct":
        await mod.async_open_chat("@peer:example.org")
    else:
        await mod.async_group_create("Group", ["@peer:example.org"])

    request.reset_mock()
    request.side_effect = MatrixApiError(503, "M_UNKNOWN", "Unavailable")
    with pytest.raises(HomeAssistantError) as pending:
        await mod.async_send_text(room_id, "test")
    assert pending.value.translation_key == "matrix_encryption_pending"
    request.assert_awaited_once_with(
        "GET", "/_matrix/client/v3/rooms/%21new%3Aexample.org/state/m.room.encryption"
    )
    request.reset_mock(side_effect=True)
    mod._apply_joined(room_id, {"timeline": {"events": []}}, False, set())
    with pytest.raises(PollUnsupportedError):
        await mod.async_create_poll(room_id, "Question", ["A", "B"])
    with pytest.raises(MessengerError):
        await mod.async_send_typing(room_id)
    request.assert_not_awaited()
    state = [
        {"type": "m.room.create", "state_key": "", "content": {"room_version": "11"}}
    ]
    if encrypted:
        state.append(
            {
                "type": "m.room.encryption",
                "state_key": "",
                "content": {"algorithm": "m.megolm.v1.aes-sha2"},
            }
        )
    mod._apply_joined(room_id, {"state": {"events": state}}, False, set())
    if encrypted:
        with pytest.raises(MessengerError, match="encrypted"):
            await mod.async_send_text(room_id, "test")
        request.assert_not_awaited()
    else:
        request.return_value = {"event_id": "$sent"}
        assert (await mod.async_send_text(room_id, "test"))["id"] == "$sent"


@pytest.mark.parametrize("encrypted", [False, True])
async def test_matrix_partial_join_checks_encryption_once(encrypted: bool) -> None:
    """Concurrent sends share the lookup when sync lacks the creation event."""
    mod, _ = _make_module()
    mod.status = STATUS_CONNECTED
    room_id = "!new:example.org"
    mod._apply_sync({"rooms": {"invite": {room_id: {}}}}, emit=False)
    mod._client.request = AsyncMock(return_value={"room_id": room_id})
    await mod._ensure_joined(room_id)
    partial = {"timeline": {"limited": True, "events": []}}
    mod._apply_sync({"rooms": {"join": {room_id: partial}}}, emit=False)

    async def request(method: str, path: str, **kwargs: Any) -> dict[str, str]:
        if method == "GET":
            assert path == (
                "/_matrix/client/v3/rooms/%21new%3Aexample.org/state/m.room.encryption"
            )
            await asyncio.sleep(0)
            if encrypted:
                return {"algorithm": "m.megolm.v1.aes-sha2"}
            raise MatrixApiError(404, "M_NOT_FOUND", "State event not found")
        assert method == "PUT" and "/send/m.room.message/" in path
        return {"event_id": "$sent"}

    client = mod._client.request = AsyncMock(side_effect=request)

    async def send() -> None:
        if encrypted:
            with pytest.raises(MessengerError, match="encrypted"):
                await mod.async_send_text(room_id, "test")
        else:
            assert (await mod.async_send_text(room_id, "test"))["id"] == "$sent"

    await asyncio.gather(send(), send())
    assert [c.args[0] for c in client.await_args_list] == (
        ["GET"] if encrypted else ["GET", "PUT", "PUT"]
    )


async def test_matrix_encryption_sync_during_lookup() -> None:
    """A late response must preserve encryption learned from sync."""
    mod, _ = _make_module()
    mod.status = STATUS_CONNECTED
    room_id = "!new:example.org"
    mod._room(room_id, pending=True)

    async def lookup(method: str, path: str) -> None:
        event = {"type": "m.room.encryption", "state_key": "", "content": {}}
        mod._apply_joined(room_id, {"state": {"events": [event]}}, False, set())
        raise MatrixApiError(404, "M_NOT_FOUND", "State event not found")

    mod._client.request = AsyncMock(side_effect=lookup)
    media = OutgoingMedia(b"data", "x", "image/png", "photo")
    with pytest.raises(MessengerError, match="encrypted"):
        await mod.async_send_media(room_id, media, "")
    assert mod._client.request.await_count == 1


async def test_matrix_unconfirmed_encryption_retries_on_send() -> None:
    """A non-Matrix 404 leaves the room pending until a conclusive answer."""
    mod, _ = _make_module()
    mod.status = STATUS_CONNECTED
    room_id = "!new:example.org"
    mod._room(room_id, pending=True)
    request = mod._client.request = AsyncMock(
        side_effect=[
            MatrixApiError(404, "", "HTTP 404"),
            MatrixApiError(404, "M_NOT_FOUND", "State event not found"),
            {"event_id": "$sent"},
        ]
    )
    with pytest.raises(HomeAssistantError) as pending:
        await mod.async_send_location(room_id, 0, 0)
    assert pending.value.translation_key == "matrix_encryption_pending"
    assert (await mod.async_send_location(room_id, 0, 0))["id"] == "$sent"
    assert [c.args[0] for c in request.await_args_list] == ["GET", "GET", "PUT"]


@pytest.mark.parametrize(
    "responses",
    [
        [MatrixApiError(404, "M_NOT_FOUND", "Missing"), {"versions": ["v1.13"]}, {}],
        [
            MatrixApiError(404, "M_NOT_FOUND", "Missing"),
            {"versions": ["v1.13"]},
            {"access_token": "fixture"},
            [],
        ],
        [
            {"m.homeserver": {"base_url": "https://api.example.org"}},
            MatrixApiError(503, "M_UNKNOWN", "Unavailable"),
            MatrixApiError(503, "M_UNKNOWN", "Unavailable"),
        ],
        [{"m.homeserver": {"base_url": "https://example.org:invalid"}}, {}],
        [{"m.homeserver": {}}, {}],
    ],
)
async def test_matrix_unverified_login(responses: list[Any]) -> None:
    with (
        patch.object(MatrixClient, "request", side_effect=responses),
        pytest.raises(MatrixDiscoveryError),
    ):
        await async_login(MagicMock(), "example.org", "test", "password", "")
