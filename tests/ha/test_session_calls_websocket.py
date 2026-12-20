from __future__ import annotations

import base64
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from test_live_camera_tabs import UNLOCK, _profile
from test_live_reconnect import _setup, _wait_event
from test_live_transcripts import Card, _card

from custom_components.chatassistant import snapshots
from custom_components.chatassistant.const import (
    AWAY_BEHAVIOR_REJECT,
    CONF_AWAY_BEHAVIOR,
    CONF_DIRECT_CHAT_HISTORY,
    CONF_DOORBELL_PROFILES,
    PRESENCE_AWAY,
    PRESENCE_INVISIBLE,
    PRESENCE_ONLINE,
    STATUS_CONFERENCE,
    STATUS_IDLE,
)
from custom_components.chatassistant.session_manager import REMOTE_PARTNER_ID
from custom_components.chatassistant.ws import calls as ws_calls
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError

PUBLIC_KEY = {"kty": "EC", "crv": "P-256", "x": "A" * 43, "y": "B" * 43}


async def test_register_rename_and_unsubscribe_station(
    hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]
) -> None:
    """Only valid station registration changes the publicly visible station list."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    a = Card(await hass_ws_client(), "station_a")
    b = await _card(hass_ws_client, "station_b", "Station B")

    for reserved_id in ("all", REMOTE_PARTNER_ID):
        result = await a.cmd("chatassistant/register", station_id=reserved_id, name="")
        assert result["error"]["code"] == "invalid_station"
        assert manager.get_station(reserved_id) is None

    invalid = await a.cmd(
        "chatassistant/register",
        station_id=a.station_id,
        name="Station A",
        public_key={**PUBLIC_KEY, "y": "!" * 43},
    )
    assert invalid["error"]["code"] == "invalid_public_key"
    assert manager.get_station(a.station_id) is None
    assert (
        await a.cmd(
            "chatassistant/register",
            station_id=a.station_id,
            name=" ",
            public_key=PUBLIC_KEY,
        )
    )["success"]
    assert manager.get_station(a.station_id).name == a.station_id
    subscribed = await a.cmd("chatassistant/subscribe_events", station_id=a.station_id)

    denied = await b.cmd("chatassistant/rename", station_id=a.station_id, name="Other")
    assert not denied["success"]
    blank = await a.cmd("chatassistant/rename", station_id=a.station_id, name=" ")
    assert blank["error"]["code"] == "invalid_name"
    renamed = await a.cmd("chatassistant/rename", station_id=a.station_id, name=" New ")
    assert renamed["result"] == {"success": True, "name": "New"}
    update = await _wait_event(b, "stations_updated")
    assert any(
        s["station_id"] == a.station_id and s["device_name"] == "New"
        for s in update["stations"]
    )

    assert (await a.cmd("unsubscribe_events", subscription=subscribed["id"]))["success"]
    assert manager.get_station(a.station_id) is None
    update = await _wait_event(b, "stations_updated")
    assert all(s["station_id"] != a.station_id for s in update["stations"])


@pytest.mark.parametrize("history_enabled", [False, True])
async def test_direct_chat_metadata_and_clear(
    hass: HomeAssistant,
    hass_ws_client: Callable[..., Awaitable[Any]],
    history_enabled: bool,
) -> None:
    """History settings govern persistence and the thread can be cleared."""
    await _setup(hass, **{CONF_DIRECT_CHAT_HISTORY: history_enabled})
    a = await _card(hass_ws_client, "station_a", "Station A")
    b = await _card(hass_ws_client, "station_b", "Station B")
    thread = {"station_id": a.station_id, "thread_id": b.station_id}

    missing = await a.cmd(
        "chatassistant/chat_keys", sender_id=a.station_id, target_id=b.station_id
    )
    assert missing["error"]["code"] == "chat_target_unavailable"
    saved = await a.cmd(
        "chatassistant/direct_chat_save", entry={"mid": "m1", "text": "Test"}, **thread
    )
    assert saved["result"] == {"saved": history_enabled}
    pinned = await a.cmd(
        "chatassistant/direct_chat_meta", meta={"pin": {"mid": "m1"}}, **thread
    )
    assert pinned["result"] == {"saved": history_enabled}
    history = (await a.cmd("chatassistant/direct_chat_history", **thread))["result"]
    assert history["enabled"] is history_enabled
    assert [message["mid"] for message in history["messages"]] == (
        ["m1"] if history_enabled else []
    )
    assert history["pin"] == ("m1" if history_enabled else None)
    assert (await a.cmd("chatassistant/direct_chat_clear", **thread))["result"] == {
        "cleared": True
    }
    cleared = (await a.cmd("chatassistant/direct_chat_history", **thread))["result"]
    assert cleared["messages"] == []
    assert cleared["pin"] is None


async def test_snapshot_validation_storage_and_bridge_dispatch(
    hass: HomeAssistant,
    hass_ws_client: Callable[..., Awaitable[Any]],
    tmp_path: Path,
) -> None:
    """The snapshot API validates uploads and dispatches saved files to each bridge."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    a = await _card(hass_ws_client, "station_a", "Station A")

    with patch.object(ws_calls, "SNAPSHOT_MAX_BYTES", 32):
        for image, message in (
            ("a" * (48), "Image too large"),
            ("not base64", "Invalid base64 image"),
            ("dGVzdA==", "Not a JPEG image"),
        ):
            result = await a.cmd(
                "chatassistant/save_snapshot", station_id=a.station_id, image=image
            )
            assert result["error"] == {"code": "invalid_image", "message": message}

    invalid = await a.cmd(
        "chatassistant/delete_snapshot", station_id=a.station_id, filename="../fixture.jpg"
    )
    assert invalid["error"]["code"] == "invalid_filename"

    jpeg = b"\xff\xd8\xff\xd9"
    for channel in ("telegram", "whatsapp", "signal"):
        setattr(manager, f"{channel}_enabled", True)
        setattr(manager, f"{channel}_send_snapshot", True)
    with (
        patch.object(snapshots, "snapshot_dir", return_value=tmp_path),
        patch.object(
            manager, "async_send_telegram_snapshot", new_callable=AsyncMock
        ) as tg,
        patch.object(
            manager, "async_send_whatsapp_snapshot", new_callable=AsyncMock
        ) as wa,
        patch.object(
            manager, "async_send_signal_snapshot", new_callable=AsyncMock
        ) as sg,
    ):
        saved = await a.cmd(
            "chatassistant/save_snapshot",
            station_id=a.station_id,
            image=f"data:image/jpeg;base64,{base64.b64encode(jpeg).decode()}",
            peer_name="Visitor",
        )
        assert saved["success"], saved
        filename = saved["result"]["filename"]
        path = tmp_path / filename
        assert saved["result"]["url"] == snapshots.snapshot_url(filename)
        assert path.read_bytes() == jpeg
        await hass.async_block_till_done()
        for bridge in (tg, wa, sg):
            bridge.assert_awaited_once_with(str(path), "Visitor")

        for removed in (True, False):
            deleted = await a.cmd(
                "chatassistant/delete_snapshot", station_id=a.station_id, filename=filename
            )
            assert deleted["result"] == {"success": removed}


async def test_call_offer_and_answer_after_caller_hangs_up(
    hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]
) -> None:
    """Cancelling ring-all resets the peer and prevents an answer to a stale offer."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    a = await _card(hass_ws_client, "station_a", "Station A")
    b = await _card(hass_ws_client, "station_b", "Station B")
    offer = {"type": "offer", "sdp": "v=0"}
    candidate = {"candidate": "fixture-candidate"}

    reply = await a.cmd(
        "chatassistant/call_offer",
        caller_id=a.station_id,
        target_id=a.station_id,
        sdp=offer,
    )
    assert reply["error"]["code"] == "call_failed"
    assert not manager._sessions

    reply = await a.cmd(
        "chatassistant/call_offer", caller_id=a.station_id, target_id="all", sdp=offer
    )
    session_id = reply["result"]["session_id"]
    assert session_id in manager._sessions
    assert (await _wait_event(b, "incoming_call"))["is_broadcast"]
    assert (
        await a.cmd(
            "chatassistant/ice_candidate",
            sender_id=a.station_id,
            target_id="all",
            candidate=candidate,
        )
    )["success"]
    assert (await _wait_event(b, "ice_candidate"))["candidate"] == candidate
    assert (
        await a.cmd("chatassistant/call_end", sender_id=a.station_id, target_id="all")
    )["success"]
    assert (await _wait_event(b, "call_ended"))["reason"] == "hangup"

    stale = await b.cmd(
        "chatassistant/call_answer",
        callee_id=b.station_id,
        target_id=a.station_id,
        sdp={"type": "answer", "sdp": "v=0"},
    )
    assert stale["error"]["code"] == "caller_disconnected"
    assert all(
        manager.get_station(card.station_id).current_peer_id is None for card in (a, b)
    )
    assert not manager._ring_timers
    assert not manager._sessions


async def test_camera_unlock_scopes_scripts_and_translates_failures(
    hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]
) -> None:
    """Only a station with the profile may use its configured script."""
    profile_id = "fixture-door"
    await _setup(
        hass,
        **{
            CONF_DOORBELL_PROFILES: [
                _profile(profile_id, presentation={"target_stations": ["station_a"]})
            ],
        },
    )
    a = await _card(hass_ws_client, "station_a", "Station A")
    b = await _card(hass_ws_client, "station_b", "Station B")
    calls: list[str] = []

    async def turn_on(call: ServiceCall) -> None:
        calls.append(call.data["entity_id"])
        if len(calls) == 2:
            raise HomeAssistantError("simulated failure")

    hass.services.async_register("script", "turn_on", turn_on)
    denied = await b.cmd(
        "chatassistant/camera_unlock", station_id=b.station_id, profile_id=profile_id
    )
    assert denied["error"]["code"] == "not_found"
    assert not calls

    allowed = await a.cmd(
        "chatassistant/camera_unlock", station_id=a.station_id, profile_id=profile_id
    )
    assert allowed["success"]
    assert calls == [UNLOCK]

    failed = await a.cmd(
        "chatassistant/camera_unlock", station_id=a.station_id, profile_id=profile_id
    )
    assert not failed["success"]
    assert failed["error"]["translation_key"] == "camera_unlock_failed"
    assert calls == [UNLOCK, UNLOCK]


async def test_conference_offer_and_answer_leave_only_conference_state(
    hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]
) -> None:
    """Mesh signaling does not create a point-to-point session or a ring timer."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    a = await _card(hass_ws_client, "station_a", "Station A")
    b = await _card(hass_ws_client, "station_b", "Station B")
    conference = "fixture-conference"
    for card in (a, b):
        result = await card.cmd(
            "chatassistant/conference_join",
            station_id=card.station_id,
            conference_id=conference,
        )
        assert result["result"]["success"]

    for command, card, key, peer, sdp_type, event in (
        ("call_offer", a, "caller_id", b, "offer", "incoming_call"),
        ("call_answer", b, "callee_id", a, "answer", "call_answered"),
    ):
        sdp = {"type": sdp_type, "sdp": "v=0"}
        result = await card.cmd(
            f"chatassistant/{command}",
            target_id=peer.station_id,
            sdp=sdp,
            **{key: card.station_id},
        )
        assert result["success"], result
        relayed = await _wait_event(peer, event)
        assert relayed["is_conference"]
        assert relayed["conference_id"] == conference
        assert relayed["sdp"] == sdp

    assert not manager._sessions
    assert not manager._ring_timers
    for card in (a, b):
        assert manager.get_station(card.station_id).status == STATUS_CONFERENCE
        assert manager.get_station(card.station_id).current_peer_id is None


async def test_call_declines_unavailable_station_and_late_signals(
    hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]
) -> None:
    """Unavailable targets and stale commands cannot create a new call."""
    entry = await _setup(hass, **{CONF_AWAY_BEHAVIOR: AWAY_BEHAVIOR_REJECT})
    manager = entry.runtime_data.session_manager
    a = await _card(hass_ws_client, "station_a", "Station A")
    b = await _card(hass_ws_client, "station_b", "Station B")

    async def offer() -> dict[str, Any]:
        return await a.cmd(
            "chatassistant/call_offer",
            caller_id=a.station_id,
            target_id=b.station_id,
            sdp={"type": "offer", "sdp": "v=0"},
        )

    for presence in (PRESENCE_INVISIBLE, PRESENCE_AWAY):
        manager.set_station_presence(b.station_id, presence)
        assert (await offer())["error"]["code"] == "call_failed"
        assert not manager._sessions
    manager.set_station_presence(b.station_id, PRESENCE_ONLINE)
    assert (await offer())["success"]
    assert (await offer())["error"]["code"] == "call_failed"
    assert (
        await a.cmd(
            "chatassistant/call_end", sender_id=a.station_id, target_id=b.station_id
        )
    )["success"]
    assert (await _wait_event(b, "call_ended"))["reason"] == "hangup"

    late = await b.cmd(
        "chatassistant/call_answer",
        callee_id=b.station_id,
        target_id="missing",
        sdp={"type": "answer", "sdp": "v=0"},
    )
    assert late["error"]["code"] == "caller_disconnected"
    renegotiate = await b.cmd(
        "chatassistant/renegotiate",
        sender_id=b.station_id,
        target_id="missing",
        sdp={"type": "offer", "sdp": "v=0"},
    )
    assert renegotiate["result"] == {"success": False}
    assert (
        await b.cmd(
            "chatassistant/call_reject", callee_id=b.station_id, target_id=a.station_id
        )
    )["success"]
    assert (
        await a.cmd(
            "chatassistant/call_end", sender_id=a.station_id, target_id=b.station_id
        )
    )["success"]
    assert manager.get_station(a.station_id).status == STATUS_IDLE
    assert manager.get_station(b.station_id).status == STATUS_IDLE
    assert not manager._sessions
    assert not manager._ring_timers


async def test_manual_station_name_survives_reload(
    hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]
) -> None:
    """A stale registration cannot replace an explicit name after a reload."""
    entry = await _setup(hass, show_user_name=False)
    card = await _card(hass_ws_client, "station_a", "Tablet")
    renamed = await card.cmd(
        "chatassistant/rename", station_id=card.station_id, name="Kitchen"
    )
    assert renamed["result"]["success"]
    assert await hass.config_entries.async_reload(entry.entry_id)
    fresh = Card(await hass_ws_client(), card.station_id)
    reg = await fresh.cmd(
        "chatassistant/register", station_id=card.station_id, name="Tablet"
    )
    assert reg["result"]["my_label"] == "Kitchen"
    assert reg["result"]["manual_name"] == "Kitchen"
    known = entry.runtime_data.session_manager.quiet.stations
    assert known[card.station_id]["name"] == "Kitchen"

    reset = await fresh.cmd(
        "chatassistant/rename", station_id=card.station_id, name="Tablet", manual=False
    )
    assert reset["result"]["success"]
    assert await hass.config_entries.async_reload(entry.entry_id)
    reg = await fresh.cmd(
        "chatassistant/register", station_id=card.station_id, name="Tablet 2"
    )
    assert reg["result"]["my_label"] == "Tablet 2"
    assert reg["result"]["manual_name"] is None
