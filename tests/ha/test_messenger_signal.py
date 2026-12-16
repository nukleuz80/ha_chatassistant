"""Unit tests for the Signal messenger module without network access."""
from __future__ import annotations

import base64
import time
from unittest.mock import AsyncMock, MagicMock

from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.signal_cli import (
    SignalModule,
    _iso,
    _media_kind,
    _message_id,
    group_chat_id,
    recipient_for,
    user_chat_id,
    valid_phone,
)
import pytest

UUID_ALICE = "11111111-1111-1111-1111-111111111111"
UUID_BOB = "22222222-2222-2222-2222-222222222222"
PHONE_ALICE = "+15550000001"
PHONE_BOB = "+15550000002"
GROUP_B64 = base64.b64encode(b"family-group-01").decode()


def _make_module() -> tuple[SignalModule, MagicMock]:
    hass = MagicMock()
    hub = MagicMock()
    hub.is_deleted.return_value = False
    mod = SignalModule(hass, hub, "http://127.0.0.1:8080", PHONE_ALICE)
    mod.account = PHONE_ALICE
    mod._by_number[PHONE_ALICE] = UUID_ALICE
    mod._save = MagicMock()  # type: ignore[method-assign]
    return mod, hub


def test_chat_ids_phone_and_media_helpers() -> None:
    """Test phone validation, chat ID mapping, recipient translation, and media kind."""
    assert valid_phone(PHONE_ALICE) is True
    assert valid_phone("017012345") is False
    assert valid_phone("+12") is False

    assert _iso(0) == "1970-01-01T00:00:00+00:00"
    assert _iso("bad") is None  # type: ignore[arg-type]

    assert _media_kind("image/webp") == "sticker"
    assert _media_kind("image/jpeg") == "photo"
    assert _media_kind("video/mp4") == "video"
    assert _media_kind("audio/ogg") == "voice"
    assert _media_kind("audio/mpeg") == "audio"
    assert _media_kind("application/pdf") == "document"

    assert user_chat_id(UUID_BOB, PHONE_BOB) == f"u:{UUID_BOB}"
    assert user_chat_id(None, PHONE_BOB) == "n:15550000002"
    assert user_chat_id(None, "invalid") is None

    gid = group_chat_id(GROUP_B64)
    assert gid is not None and gid.startswith("g:")
    assert group_chat_id("not-valid-base64!") is None

    assert recipient_for(f"u:{UUID_BOB}") == UUID_BOB
    assert recipient_for("n:15550000002") == PHONE_BOB
    assert recipient_for(gid).startswith("group.")
    for bad in ("", "x:123", "u:short", "n:abc", "g:zz"):
        with pytest.raises(MessengerError):
            recipient_for(bad)

    assert _message_id(f"u:{UUID_BOB}", 1000, UUID_BOB, out=False) == "1000"
    assert _message_id(gid, 1000, UUID_BOB, out=False) == "1000-22222222"
    assert _message_id(gid, 1000, UUID_ALICE, out=True) == "1000"


@pytest.mark.asyncio
async def test_handle_incoming_media_quote_reaction_edit_delete() -> None:
    """Test incoming message, quote, reaction, edit, delete, and view-once handling."""
    mod, hub = _make_module()
    chat_id = f"u:{UUID_BOB}"
    now_ms = int(time.time() * 1000) - 5000

    # Incoming text + attachment
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "sourceNumber": PHONE_BOB,
                "sourceName": "Bob",
                "timestamp": now_ms,
                "dataMessage": {
                    "timestamp": now_ms,
                    "message": "Look!",
                    "attachments": [
                        {
                            "id": "att1",
                            "contentType": "image/png",
                            "filename": "pic.png",
                            "size": 123,
                        }
                    ],
                },
            }
        }
    )
    assert len(mod._chats[chat_id]["messages"]) == 1
    first = mod._message(mod._chats[chat_id]["messages"][0]).to_dict()
    assert first["text"] == "Look!"
    assert first["media"] == "photo"
    assert mod._names[chat_id] == "Bob"

    # Incoming quote reply
    reply_ms = now_ms + 1000
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "sourceName": "Bob",
                "dataMessage": {
                    "timestamp": reply_ms,
                    "message": "Replying",
                    "quote": {
                        "id": now_ms,
                        "authorUuid": UUID_BOB,
                        "text": "Look!",
                    },
                },
            }
        }
    )
    second = mod._message(mod._chats[chat_id]["messages"][1]).to_dict()
    assert second["reply"]["text"] == "📷 Look!"
    assert second["reply"]["sender"] == "Bob"

    # Incoming reaction
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "sourceName": "Bob",
                "dataMessage": {
                    "reaction": {
                        "emoji": "❤️",
                        "targetAuthorUuid": UUID_BOB,
                        "targetSentTimestamp": now_ms,
                        "isRemove": False,
                    }
                },
            }
        }
    )
    reacted = mod._message(mod._chats[chat_id]["messages"][0]).to_dict()
    assert reacted["reaction_counts"] == {"❤️": 1}

    # Incoming edit
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "dataMessage": None,
                "editMessage": {
                    "targetSentTimestamp": reply_ms,
                    "dataMessage": {
                        "timestamp": reply_ms + 500,
                        "message": "Replying edited",
                    },
                },
            }
        }
    )
    edited = mod._message(mod._chats[chat_id]["messages"][1]).to_dict()
    assert edited["text"] == "Replying edited"
    hub.emit_edit.assert_called()

    # Remote delete
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "dataMessage": {
                    "remoteDelete": {"timestamp": now_ms},
                },
            }
        }
    )
    deleted = mod._message(mod._chats[chat_id]["messages"][0]).to_dict()
    assert deleted["deleted"] is True

    # View-once strips attachments
    vo_ms = reply_ms + 1000
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "dataMessage": {
                    "timestamp": vo_ms,
                    "viewOnce": True,
                    "attachments": [{"id": "secret", "contentType": "image/jpeg"}],
                },
            }
        }
    )
    vo_msg = mod._chats[chat_id]["messages"][-1]
    assert vo_msg["att"] is None
    assert "Einmal-Ansicht" in vo_msg["text"]


@pytest.mark.asyncio
async def test_malformed_envelopes_typing_expiry_and_mocked_send() -> None:
    """Test broken envelopes, typing, expiry pruning, and mocked HTTP send."""
    mod, hub = _make_module()
    # Broken inputs do not raise
    await mod._handle("bad")  # type: ignore[arg-type]
    await mod._handle({"envelope": "bad"})
    await mod._handle({"envelope": {"dataMessage": {"message": "no sender"}}})

    # Typing event
    await mod._handle(
        {
            "envelope": {
                "sourceUuid": UUID_BOB,
                "typingMessage": {
                    "action": "STARTED",
                    "timestamp": int(time.time() * 1000),
                },
            }
        }
    )
    hub.emit_typing.assert_called_once()

    # Expired message pruning
    chat_id = f"u:{UUID_BOB}"
    mod._chat(chat_id, "user")["messages"].append(
        {"id": "old", "expires": time.time() - 10}
    )
    mod._prune_expired()
    assert mod._chats[chat_id]["messages"] == []

    # Mocked HTTP send_text
    mod.status = "connected"
    mod._client.request = AsyncMock(return_value={"timestamp": 1700000000000})
    sent = await mod.async_send_text(chat_id, "Hello Signal")
    assert sent["id"] == "1700000000000"
    mod._client.request.assert_awaited_once()


async def test_contacts_for_new_chat() -> None:
    """Linked contacts are offered for a new chat and open without a number (v2.75.9)."""
    mod, _hub = _make_module()
    mod.status = "connected"
    mod._client = MagicMock()
    mod._client.request = AsyncMock(side_effect=[
        [
            {"uuid": UUID_ALICE, "number": PHONE_ALICE, "name": "Ich"},
            {"uuid": UUID_BOB, "number": PHONE_BOB, "profile_name": "bob"},
            {"uuid": None, "number": "+15550000003", "name": "Anna"},
            {"uuid": "33333333-3333-3333-3333-333333333333", "name": "Weg", "blocked": True},
        ],
        [],
    ])
    await mod._refresh_directory()
    contacts = await mod.async_list_contacts()
    assert [c["name"] for c in contacts] == ["Anna", "bob"]
    assert contacts[1] == {"id": f"u:{UUID_BOB}", "name": "bob", "detail": PHONE_BOB}
    chat = await mod.async_open_chat(f"u:{UUID_BOB}")
    assert chat["id"] == f"u:{UUID_BOB}" and chat["name"] == "bob"
    with pytest.raises(MessengerError):
        await mod.async_open_chat("u:unbekannt")


async def test_contact_avatar() -> None:
    """Profile pictures of Signal contacts reach the chat list (v2.75.12)."""
    mod, _hub = _make_module()
    mod.status = "connected"
    mod._client = MagicMock()
    mod._client.request = AsyncMock(side_effect=[
        [
            {"uuid": UUID_BOB, "number": PHONE_BOB, "profile_name": "bob",
             "profile": {"has_avatar": True, "last_updated_timestamp": 5}},
            {"uuid": None, "number": "+15550000003", "name": "Anna"},
        ],
        [],
        (b"\xff\xd8jpeg", "image/jpeg"),
    ])
    await mod._refresh_directory()
    avatar = mod._chat_dict(f"u:{UUID_BOB}")["avatar_id"]
    assert avatar.startswith("avatar-") and len(avatar) == 31
    assert mod._chat_dict("n:15550000003")["avatar_id"] == ""
    data, mime = await mod.async_get_media(f"u:{UUID_BOB}", avatar)
    assert data == b"\xff\xd8jpeg" and mime == "image/jpeg"
    assert mod._client.request.await_args.args[1].endswith(f"/{UUID_BOB}/avatar")
    with pytest.raises(MessengerError):
        await mod.async_get_media(f"u:{UUID_BOB}", "avatar-" + "0" * 24)
