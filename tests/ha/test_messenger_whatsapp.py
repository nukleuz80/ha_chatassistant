"""Unit tests for the WhatsApp (WAHA) messenger module without network access."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.whatsapp_waha import (
    ACK_READ,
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
    _skip_chat,
)
import pytest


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
