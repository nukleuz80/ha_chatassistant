"""Unit tests for the Discord messenger module without network access."""
from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.messenger.discord import (
    DISCORD_EPOCH,
    FLAG_VOICE_MESSAGE,
    DiscordModule,
    _display_name,
    _is_forwarded,
    _iso_ms,
    _media_kind,
    _message_content,
    _text_of,
    snowflake_time,
    split_text,
)
import pytest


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

    mod._dispatch(
        "READY",
        {
            "user": {"id": "900000000000000001"},
            "private_channels": [
                {"id": dm_cid, "type": 1, "recipients": [{"id": peer_id, "username": "alice"}]}
            ],
        },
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
