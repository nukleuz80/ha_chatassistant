"""Unit tests for the Matrix messenger module without network access."""
from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.matrix import (
    ENCRYPTED_TEXT,
    INVITE_TEXT,
    MatrixModule,
    _caption,
    _edit_order,
    _edit_redaction,
    _edit_target,
    _file_info,
    _is_edit_or_redacted,
    _iso,
    _localpart,
    _media_kind,
    _mxc_parts,
    _strip_reply_fallback,
    normalize_homeserver,
)
import pytest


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
    assert inv_chat["last_text"] == INVITE_TEXT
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
    assert enc_msg["text"] == ENCRYPTED_TEXT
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
