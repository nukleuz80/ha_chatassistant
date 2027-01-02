"""Verify that splitting websocket.py into ws/* preserves all registered commands (#146)."""

from __future__ import annotations

import pytest

from custom_components.chatassistant import websocket
from custom_components.chatassistant.websocket import async_setup_websocket
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

EXPECTED_WEBSOCKET_COMMANDS = [
    "chatassistant/automations/list",
    "chatassistant/automations/mark",
    "chatassistant/automations/prepare",
    "chatassistant/babyphone",
    "chatassistant/babyphone_music",
    "chatassistant/babyphone_search",
    "chatassistant/babyphone_server",
    "chatassistant/babyphone_stats/clear",
    "chatassistant/babyphone_stats/list",
    "chatassistant/brainstorm/add",
    "chatassistant/brainstorm/extract",
    "chatassistant/brainstorm/suggestions",
    "chatassistant/call_answer",
    "chatassistant/call_end",
    "chatassistant/call_log/add",
    "chatassistant/call_log/clear",
    "chatassistant/call_log/delete_own",
    "chatassistant/call_log/list",
    "chatassistant/call_offer",
    "chatassistant/call_reject",
    "chatassistant/camera_history",
    "chatassistant/camera_picture",
    "chatassistant/camera_picture_keep",
    "chatassistant/camera_picture_send",
    "chatassistant/camera_picture_settings",
    "chatassistant/camera_picture_targets",
    "chatassistant/camera_pictures",
    "chatassistant/camera_pictures_delete",
    "chatassistant/camera_prepare",
    "chatassistant/camera_ring",
    "chatassistant/camera_talk",
    "chatassistant/camera_talk_audio",
    "chatassistant/camera_unlock",
    "chatassistant/cameras",
    "chatassistant/chat_keys",
    "chatassistant/chat_message",
    "chatassistant/conference/decline_friend",
    "chatassistant/conference/invite_friend",
    "chatassistant/conference/join_friend",
    "chatassistant/conference/mute_all",
    "chatassistant/conference_join",
    "chatassistant/conference_leave",
    "chatassistant/delete_snapshot",
    "chatassistant/direct_chat_clear",
    "chatassistant/direct_chat_consent",
    "chatassistant/direct_chat_history",
    "chatassistant/direct_chat_meta",
    "chatassistant/direct_chat_save",
    "chatassistant/door_flow",
    "chatassistant/door_settings",
    "chatassistant/door_sign/call",
    "chatassistant/door_sign/change",
    "chatassistant/door_sign/list",
    "chatassistant/door_sign/messages",
    "chatassistant/door_sign/save",
    "chatassistant/door_translate",
    "chatassistant/door_visit",
    "chatassistant/doorbell_setup/options",
    "chatassistant/doorbell_setup/save",
    "chatassistant/doorbell_setup/test",
    "chatassistant/dream_post",
    "chatassistant/error_report",
    "chatassistant/friends/accept",
    "chatassistant/friends/add_room",
    "chatassistant/friends/control",
    "chatassistant/friends/display",
    "chatassistant/friends/invite",
    "chatassistant/friends/list",
    "chatassistant/friends/remove",
    "chatassistant/friends/update",
    "chatassistant/get_conferences",
    "chatassistant/ice_candidate",
    "chatassistant/ice_servers",
    "chatassistant/message/act",
    "chatassistant/message/targets",
    "chatassistant/mute_state",
    "chatassistant/mutes/list",
    "chatassistant/mutes/set",
    "chatassistant/my_addresses",
    "chatassistant/phone/answered",
    "chatassistant/phone/config",
    "chatassistant/phone/contacts",
    "chatassistant/phone/contacts_refresh",
    "chatassistant/phone/dialing",
    "chatassistant/phone/hold",
    "chatassistant/phone/transcript/consent",
    "chatassistant/phone/transcript/prepare",
    "chatassistant/phone/transcript/save",
    "chatassistant/phone/transfer",
    "chatassistant/ping_remote",
    "chatassistant/privacy/diagnostics",
    "chatassistant/privacy/export_my_data",
    "chatassistant/privacy/overview",
    "chatassistant/register",
    "chatassistant/rename",
    "chatassistant/renegotiate",
    "chatassistant/ringtones/delete",
    "chatassistant/ringtones/list",
    "chatassistant/ringtones/rename",
    "chatassistant/save_snapshot",
    "chatassistant/screen_share",
    "chatassistant/set_dnd",
    "chatassistant/set_presence",
    "chatassistant/set_quiet",
    "chatassistant/snapshots/clear",
    "chatassistant/subscribe_events",
    "chatassistant/tablet_wake/get",
    "chatassistant/tablet_wake/save",
    "chatassistant/transcript/current",
    "chatassistant/transcript/delete",
    "chatassistant/transcript/get",
    "chatassistant/transcript/list",
    "chatassistant/transcript/process",
    "chatassistant/transcript/save_external",
    "chatassistant/transcript/save_test",
    "chatassistant/transcript/search",
    "chatassistant/transcript_consent",
    "chatassistant/transcription",
    "chatassistant/transcripts/clear",
]


@pytest.mark.asyncio
async def test_async_setup_websocket_registers_exact_commands(
    hass: HomeAssistant,
) -> None:
    """All commands from websocket.py remain registered after splitting into ws/."""
    assert await async_setup_component(hass, "websocket_api", {})
    async_setup_websocket(hass)

    registered = sorted(
        cmd
        for cmd in hass.data["websocket_api"]
        if isinstance(cmd, str) and cmd.startswith("chatassistant/")
    )
    assert registered == EXPECTED_WEBSOCKET_COMMANDS
    assert hasattr(websocket, "_message_stats")
    assert hasattr(websocket, "read_transcript")
    assert websocket.__name__ == "custom_components.chatassistant.websocket"
