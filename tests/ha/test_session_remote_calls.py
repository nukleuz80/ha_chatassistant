from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta
from http import HTTPStatus
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from test_live_reconnect import _setup, _wait_event
from test_live_transcripts import Card, _card

from custom_components.chatassistant.const import (
    CONF_MY_NABU_URL,
    CONF_REMOTE_ENABLED,
    CONF_REMOTE_URL,
    CONF_SHARED_SECRET,
    HEADER_AUTH_KEY,
    POLL_QUEUE_MAX,
    POLL_QUEUE_TTL,
    PRESENCE_DND,
    PRESENCE_INVISIBLE,
    STATUS_CONNECTED,
    STATUS_IDLE,
    STATUS_RINGING,
)
from custom_components.chatassistant.friends import Friend
from custom_components.chatassistant.session import calls, remote_link
from custom_components.chatassistant.session_manager import (
    REMOTE_PARTNER_ID,
    SessionManager,
)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

PARTNER_URL = "https://partner.example"
LOCAL_URL = "https://local.example"
ENDPOINT = f"{PARTNER_URL}/api/chatassistant/remote_signal"
SECRET = "test-shared-secret"
OFFER = {"type": "offer", "sdp": "v=0"}
ANSWER = {"type": "answer", "sdp": "v=0"}
RESTART = {"type": "offer", "sdp": "v=0\r\na=ice-ufrag:restart\r\n"}


@pytest.fixture
async def federation(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> SessionManager:
    """Load a configured federation with a fully simulated partner endpoint."""
    aioclient_mock.post(ENDPOINT, json={"status": "ok"})
    entry = await _setup(
        hass,
        **{
            CONF_REMOTE_ENABLED: True,
            CONF_REMOTE_URL: PARTNER_URL,
            CONF_SHARED_SECRET: SECRET,
            CONF_MY_NABU_URL: LOCAL_URL,
        },
    )
    aioclient_mock.mock_calls.clear()
    return entry.runtime_data.session_manager


@pytest.fixture
async def stations(
    hass_ws_client: Callable[..., Awaitable[Any]], federation: SessionManager
) -> tuple[Card, Card]:
    return (
        await _card(hass_ws_client, "station_a", "Station A"),
        await _card(hass_ws_client, "station_b", "Station B"),
    )


async def _offer_from_partner(mgr: SessionManager) -> None:
    assert await mgr.async_handle_remote_signal(
        {"action": "call_offer", "session_id": "partner-call", "sdp": OFFER}
    ) == {"status": "ringing", "session_id": "partner-call"}


async def test_partner_signaling_survives_station_reconnect(
    hass: HomeAssistant,
    hass_ws_client: Callable[..., Awaitable[Any]],
    federation: SessionManager,
    stations: tuple[Card, Card],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The answering station resumes with held ICE signaling and can hang up."""
    a, b = stations
    await _offer_from_partner(federation)
    for card in stations:
        assert (await _wait_event(card, "incoming_call"))[
            "session_id"
        ] == "partner-call"
    assert (
        await a.cmd(
            "chatassistant/call_answer",
            callee_id=a.station_id,
            target_id=REMOTE_PARTNER_ID,
            accepted_mode="audio",
            sdp=ANSWER,
        )
    )["success"]
    assert (await _wait_event(b, "call_claimed_by_peer"))["claimed_by"] == a.station_id
    await hass.async_block_till_done()
    assert aioclient_mock.mock_calls[-1][2]["sdp"] == ANSWER

    await a.ws.close()
    await hass.async_block_till_done()
    assert a.station_id in federation._disconnect_timers
    assert federation.get_station(a.station_id).status == STATUS_CONNECTED
    for signal in (
        {"action": "renegotiate", "sdp": RESTART},
        {"action": "ice_candidate", "candidate": {"candidate": "fixture-candidate"}},
    ):
        assert await federation.async_handle_remote_signal(signal) == {"status": "ok"}

    resumed = Card(await hass_ws_client(hass), a.station_id)
    assert (
        await resumed.cmd(
            "chatassistant/register",
            station_id=a.station_id,
            name="Station A",
            resume=True,
        )
    )["success"]
    assert (
        await resumed.cmd("chatassistant/subscribe_events", station_id=a.station_id)
    )["success"]
    assert (await _wait_event(resumed, "renegotiate"))["sdp"] == RESTART
    assert (await _wait_event(resumed, "ice_candidate"))["candidate"] == {
        "candidate": "fixture-candidate"
    }
    assert a.station_id not in federation._held_events

    for command, payload in (
        ("renegotiate", {"sdp": ANSWER}),
        ("ice_candidate", {"candidate": {"candidate": "station-candidate"}}),
        ("mute_state", {"muted": True}),
        ("call_end", {}),
    ):
        assert (
            await resumed.cmd(
                f"chatassistant/{command}",
                sender_id=a.station_id,
                target_id="all" if command == "mute_state" else REMOTE_PARTNER_ID,
                **payload,
            )
        )["success"]
        await hass.async_block_till_done()
        body = aioclient_mock.mock_calls[-1][2]
        assert body["action"] == command
        assert all(body[key] == value for key, value in payload.items())

    for station_id in (a.station_id, b.station_id, REMOTE_PARTNER_ID):
        station = federation.get_station(station_id)
        assert station.status == STATUS_IDLE
        assert station.current_peer_id is None
    assert not federation._sessions
    assert not federation._ring_timers
    assert not federation._disconnect_timers
    assert not b.of("renegotiate")


async def test_incoming_partner_ring_timeout_after_one_station_declines(
    hass: HomeAssistant,
    federation: SessionManager,
    stations: tuple[Card, Card],
    aioclient_mock: AiohttpClientMocker,
    freezer: Any,
) -> None:
    """One decline leaves the other station ringing until the partner times out."""
    a, b = stations
    with patch.object(calls, "CALL_RING_TIMEOUT", 1):
        await _offer_from_partner(federation)
    assert (
        await a.cmd(
            "chatassistant/call_reject",
            callee_id=a.station_id,
            target_id=REMOTE_PARTNER_ID,
        )
    )["success"]
    assert federation.get_station(a.station_id).status == STATUS_IDLE
    assert federation.get_station(b.station_id).status == STATUS_RINGING
    assert not aioclient_mock.mock_calls

    freezer.move_to(dt_util.utcnow() + timedelta(seconds=17))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert (await _wait_event(b, "call_ended"))["reason"] == "no_answer"
    body = aioclient_mock.mock_calls[-1][2]
    assert (body["action"], body["reason"]) == ("call_reject", "no_answer")
    assert federation.get_station(b.station_id).current_peer_id is None
    assert federation.get_station(REMOTE_PARTNER_ID).status == STATUS_IDLE
    assert not federation._ring_timers


async def test_partner_outage_buffers_and_expires_signals(
    federation: SessionManager,
    aioclient_mock: AiohttpClientMocker,
    freezer: Any,
) -> None:
    """Gateway failure and transport loss buffer events for the next partner poll."""
    federation.asymmetric_reverse = True
    aioclient_mock.clear_requests()
    aioclient_mock.post(ENDPOINT, status=HTTPStatus.BAD_GATEWAY)
    assert (
        await federation.async_send_to_remote("call_offer", {"session_id": "expired"})
        is None
    )
    freezer.move_to(dt_util.utcnow() + timedelta(seconds=POLL_QUEUE_TTL + 1))

    aioclient_mock.clear_requests()
    aioclient_mock.post(ENDPOINT, exc=TimeoutError("simulated outage"))
    for action in ("call_offer", "ice_candidate", "call_end"):
        assert (
            await federation.async_send_to_remote(action, {"session_id": "finished"})
            is None
        )
    assert await federation.async_handle_remote_signal({"action": "poll_signals"}) == {
        "status": "ok",
        "signals": [{"action": "call_end", "session_id": "finished"}],
        "remote_provider": federation.remote_provider,
    }
    assert await federation.async_ping_remote()
    assert federation._asymmetric_poll_queue == {}

    for index in range(POLL_QUEUE_MAX + 1):
        assert await federation.async_send_to_remote(
            "ice_candidate", {"candidate": {"index": index}}
        ) == {"status": "queued"}
    reply = await federation.async_handle_remote_signal({"action": "poll_signals"})
    assert [signal["candidate"]["index"] for signal in reply["signals"]] == list(
        range(1, POLL_QUEUE_MAX + 1)
    )
    assert (await federation.async_handle_remote_signal({"action": "poll_signals"}))[
        "signals"
    ] == []


async def test_partner_http_auth_and_reachability(
    federation: SessionManager,
    stations: tuple[Card, Card],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Authorization failures remain explicit and a later ping restores reachability."""
    aioclient_mock.clear_requests()
    aioclient_mock.post(ENDPOINT, status=HTTPStatus.UNAUTHORIZED)
    federation.cf_client_id = "fixture-client"
    federation.cf_client_secret = "fixture-access-secret"
    assert await federation.async_send_to_remote("call_offer", OFFER) == {
        "status": "unauthorized"
    }
    _, _, body, headers = aioclient_mock.mock_calls[-1]
    assert body["sender_nabu_url"] == LOCAL_URL
    assert headers[HEADER_AUTH_KEY] == SECRET
    assert headers["CF-Access-Client-Id"] == "fixture-client"
    assert headers["CF-Access-Client-Secret"] == "fixture-access-secret"

    a, _ = stations
    ping = await a.cmd("chatassistant/ping_remote")
    assert ping["result"]["success"] is False
    partner = federation.get_station(REMOTE_PARTNER_ID)
    assert partner.last_seen == 0
    aioclient_mock.clear_requests()
    aioclient_mock.post(ENDPOINT, json={"status": "ok"})
    ping = await a.cmd("chatassistant/ping_remote")
    assert ping["result"]["success"] is True
    assert partner.last_seen > 0
    assert partner.status == STATUS_IDLE


async def test_partner_poll_loop_recovers_after_failures(
    federation: SessionManager,
    stations: tuple[Card, Card],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Polling continues after an exception and handles only structured signals."""
    federation.asymmetric_reverse = True
    aioclient_mock.clear_requests()
    aioclient_mock.post(ENDPOINT, exc=TimeoutError("simulated outage"))
    assert await federation.async_send_to_remote("poll_signals", {}) is None
    assert not federation._poll_partner_online
    a, _ = stations
    await _offer_from_partner(federation)
    clock = SimpleNamespace(
        CancelledError=asyncio.CancelledError,
        sleep=AsyncMock(side_effect=[None, None, asyncio.CancelledError()]),
    )
    with (
        patch.object(
            federation,
            "async_send_to_remote",
            new=AsyncMock(
                side_effect=[
                    None,
                    RuntimeError("simulated poll failure"),
                    {"signals": [None, {"action": "call_end", "reason": "hangup"}]},
                ]
            ),
        ) as send,
        patch.object(remote_link, "asyncio", clock),
    ):
        await federation._async_asymmetric_poll_loop()

    assert send.await_count == 3
    assert federation._poll_partner_online
    assert (await _wait_event(a, "call_ended"))["reason"] == "hangup"
    assert federation.get_station(a.station_id).current_peer_id is None


@pytest.mark.parametrize("final_action", ["call_reject", "call_end"])
async def test_remote_termination_clears_outgoing_session(
    hass: HomeAssistant,
    federation: SessionManager,
    stations: tuple[Card, Card],
    aioclient_mock: AiohttpClientMocker,
    final_action: str,
) -> None:
    """A partner's terminal signal should release stations and remove the session."""
    a, _ = stations
    offered = await a.cmd(
        "chatassistant/call_offer",
        caller_id=a.station_id,
        target_id=REMOTE_PARTNER_ID,
        sdp=OFFER,
    )
    session_id = offered["result"]["session_id"]
    await hass.async_block_till_done()
    assert aioclient_mock.mock_calls[-1][2]["session_id"] == session_id
    assert federation._sessions[session_id].is_remote

    if final_action == "call_end":
        assert await federation.async_handle_remote_signal(
            {"action": "call_answer", "accepted_mode": "audio", "sdp": ANSWER}
        ) == {"status": "connected"}
        assert (await _wait_event(a, "call_answered"))["sdp"] == ANSWER
        assert federation.get_station(a.station_id).status == STATUS_CONNECTED

    ending, event, reason = {
        "call_reject": ("rejected", "call_rejected", "declined"),
        "call_end": ("ended", "call_ended", "hangup"),
    }[final_action]
    assert await federation.async_handle_remote_signal(
        {"action": final_action, "reason": reason}
    ) == {"status": ending}
    assert (await _wait_event(a, event))["reason"] == reason
    assert federation.get_station(a.station_id).current_peer_id is None
    assert federation.get_station(REMOTE_PARTNER_ID).status == STATUS_IDLE
    if session_id in federation._sessions:
        pytest.fail("The outgoing session remains after terminal partner signaling")


async def test_partner_signal_updates_remote_station(
    federation: SessionManager, stations: tuple[Card, Card]
) -> None:
    """The first polled signal restores a partner with no reachable inbound URL."""
    federation.remote_url = ""
    a, _ = stations
    federation.sync_remote_station()
    assert federation.get_station(REMOTE_PARTNER_ID) is None
    assert await federation.async_send_to_remote("ping", {}) is None
    signal = {
        "action": "poll_signals",
        "sender_nabu_url": PARTNER_URL,
        "remote_provider": "cloudflare",
    }
    assert (await federation.async_handle_remote_signal(signal))["status"] == "ok"
    station = federation.get_station(REMOTE_PARTNER_ID)
    assert station.remote_url == PARTNER_URL
    assert station.remote_provider == "cloudflare"
    station.online = False

    ping = await federation.async_handle_remote_signal({"action": "ping"})
    assert ping["status"] == "ok"
    assert station.online
    assert any(
        item["station_id"] == REMOTE_PARTNER_ID and item["online"]
        for item in (await _wait_event(a, "stations_updated"))["stations"]
    )


@pytest.mark.parametrize(
    "signal",
    [
        {"action": "renegotiate", "sdp": {"type": "offer", "sdp": False}},
        {"action": "transcription", "text": []},
        {"action": "chat_message", "text": "x" * 4001},
        {"action": "chat_message", "image": "data:text/plain;base64,dGVzdA=="},
        {"action": "chat_message", "media": {"kind": "voice", "data": None}},
        {"action": "chat_message", "direct": True, "text": "Plaintext"},
        {"action": "chat_message"},
        {"action": "chat_e2ee_consent", "consent": "accept", "request_id": "invalid"},
        {"action": "chat_e2ee_consent", "consent": "unknown"},
    ],
)
async def test_partner_rejects_malformed_signals(
    federation: SessionManager, signal: dict[str, Any]
) -> None:
    result = await federation.async_handle_remote_signal(signal)
    expected = (
        {"status": "invalid"}
        if signal["action"] == "renegotiate"
        else {"error": "bad_request"}
    )
    assert result == expected


async def test_peer_chat_and_transcription_survive_until_remote_hangup(
    hass: HomeAssistant, federation: SessionManager, stations: tuple[Card, Card]
) -> None:
    """Only call participants receive partner messages and the final transcript."""
    a, b = stations
    await _offer_from_partner(federation)
    assert (
        await a.cmd(
            "chatassistant/call_answer",
            callee_id=a.station_id,
            target_id=REMOTE_PARTNER_ID,
            sdp=ANSWER,
        )
    )["success"]

    for signal in (
        {"action": "chat_message", "text": " Message ", "timestamp": True},
        {"action": "transcription", "text": " Draft ", "is_final": False},
        {"action": "transcription", "text": " Spoken "},
        {"action": "transcript_consent", "consent": "request", "analysis_notice": True},
    ):
        assert await federation.async_handle_remote_signal(signal) == {"status": "ok"}
    assert (await _wait_event(a, "chat_message"))["timestamp"] > 1
    assert (await _wait_event(a, "transcript_consent"))["analysis_notice"]
    assert [event["is_final"] for event in a.of("transcription")] == [False, True]
    transcript = federation.current_transcript(a.station_id)
    assert [line["text"] for line in transcript] == ["Message", "Spoken"]
    await b.drain()
    assert not b.of("chat_message")
    assert not b.of("transcription")

    assert await federation.async_handle_remote_signal({"action": "call_end"}) == {
        "status": "ended"
    }
    assert (await _wait_event(a, "call_ended"))["reason"] == "hangup"
    await hass.async_block_till_done()
    assert federation.current_transcript(a.station_id) is None
    assert not federation._session_transcripts
    assert not federation._transcript_consents
    assert a.of("call_ended") and not b.of("call_ended")


async def test_partner_consent_correlates_responses_and_clears_requests(
    federation: SessionManager,
    stations: tuple[Card, Card],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """An obsolete consent response cannot enable encryption for a remote thread."""
    a, b = stations
    source = {"sender_id": a.station_id, "target_id": REMOTE_PARTNER_ID}

    async def consent(action: str) -> bool:
        result = await a.cmd(
            "chatassistant/direct_chat_consent", action=action, **source
        )
        return result["result"]["delivered"]

    assert not await consent("accept")
    assert await consent("request")
    stale_id = aioclient_mock.mock_calls[-1][2]["request_id"]
    clock = SimpleNamespace(monotonic=lambda: time.monotonic() + 601, time=time.time)
    with patch.object(remote_link, "time", clock):
        assert await federation.async_handle_remote_signal(
            {"action": "chat_e2ee_consent", "consent": "accept", "request_id": stale_id}
        ) == {"error": "unavailable"}
    assert not federation._chat_consent_requests

    request_id = "1" * 32
    assert await federation.async_handle_remote_signal(
        {"action": "chat_e2ee_consent", "consent": "request", "request_id": request_id}
    ) == {"status": "ok"}
    assert (await _wait_event(b, "chat_e2ee_consent"))["action"] == "request"
    assert await consent("accept")
    assert aioclient_mock.mock_calls[-1][2]["request_id"] == request_id
    assert not federation._chat_consent_requests

    owner = federation.owner_key_for_station(a.station_id)
    assert federation.direct_chats.is_e2ee_enabled(owner, REMOTE_PARTNER_ID)
    assert await federation.async_handle_remote_signal(
        {"action": "chat_e2ee_consent", "consent": "disable"}
    ) == {"status": "ok"}
    assert not federation.direct_chats.is_e2ee_enabled(owner, REMOTE_PARTNER_ID)
    assert (await _wait_event(a, "chat_e2ee_consent"))["action"] == "disable"


async def test_partner_key_discovery_filters_invalid_keys(
    federation: SessionManager,
    stations: tuple[Card, Card],
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Only public keys with the expected curve and shape reach the card."""
    a, _ = stations
    key = {"kty": "EC", "crv": "P-256", "x": "A" * 43, "y": "B" * 43}
    args = {"sender_id": a.station_id, "target_id": REMOTE_PARTNER_ID}

    for reply in (
        {"keys": []},
        {"keys": {str(index): key for index in range(101)}},
    ):
        aioclient_mock.clear_requests()
        aioclient_mock.post(ENDPOINT, json=reply)
        result = await a.cmd("chatassistant/chat_keys", **args)
        assert result["error"]["code"] == "chat_target_unavailable"

    aioclient_mock.clear_requests()
    aioclient_mock.post(
        ENDPOINT,
        json={
            "keys": {
                "valid": key,
                "wrong-curve": {**key, "crv": "P-384"},
                "wrong-coordinates": {**key, "x": "!" * 43},
                "": key,
                "wrong-type": [],
            },
        },
    )
    result = await a.cmd("chatassistant/chat_keys", **args)
    assert result["result"]["keys"] == {"valid": key}


async def test_incoming_call_rejected_when_no_station_can_answer(
    hass: HomeAssistant,
    federation: SessionManager,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The partner is notified immediately when no local station is listening."""
    reply = await federation.async_handle_remote_signal(
        {
            "action": "call_offer",
            "session_id": "unanswered",
            "caller_name": 123,
            "sdp": OFFER,
        }
    )
    assert reply == {"status": "busy", "session_id": "unanswered"}
    await hass.async_block_till_done()
    body = aioclient_mock.mock_calls[-1][2]
    assert (body["action"], body["reason"]) == ("call_reject", "busy")
    assert not federation._ring_timers


async def test_partner_keys_follow_station_subscription_and_presence(
    hass: HomeAssistant,
    hass_ws_client: Callable[..., Awaitable[Any]],
    federation: SessionManager,
) -> None:
    """Key discovery exposes only subscribed local stations while the hub is visible."""
    card = Card(await hass_ws_client(), "station_keys")
    public_key = {"kty": "EC", "crv": "P-256", "x": "A" * 43, "y": "B" * 43}
    assert (
        await card.cmd(
            "chatassistant/register",
            station_id=card.station_id,
            name="Station",
            public_key=public_key,
        )
    )["success"]
    assert await federation.async_handle_remote_signal({"action": "chat_keys"}) == {
        "status": "ok",
        "keys": {},
    }
    assert (
        await card.cmd("chatassistant/subscribe_events", station_id=card.station_id)
    )["success"]
    assert await federation.async_handle_remote_signal({"action": "chat_keys"}) == {
        "status": "ok",
        "keys": {card.station_id: public_key},
    }
    owner = federation._stations[card.station_id].user_id
    assert owner is not None
    friend = Friend("friend", "Friend", PARTNER_URL, SECRET, owner=owner)
    for account, expected in (
        (owner, {card.station_id: public_key}),
        ("other-user", {}),
        (None, {card.station_id: public_key}),
    ):
        friend.owner = account
        assert await federation.async_handle_remote_signal(
            {"action": "chat_keys"}, friend
        ) == {"status": "ok", "keys": expected}
    federation.set_hub_presence(PRESENCE_DND)
    assert (await federation.async_handle_remote_signal({"action": "ping"}))[
        "state"
    ] == "dnd"
    federation.set_hub_presence(PRESENCE_INVISIBLE)
    assert await federation.async_handle_remote_signal({"action": "chat_keys"}) == {
        "status": "offline",
        "keys": {},
    }
    await hass.async_block_till_done()


@pytest.mark.parametrize("action", ["chat_e2ee_consent", "transcript_consent"])
async def test_friend_consent_label(
    federation: SessionManager, stations: tuple[Card, Card], action: str
) -> None:
    """Both consent dialogs use the saved contact label."""
    friend = federation.friends.add("Tablet", PARTNER_URL, SECRET, None)
    federation.sync_friend_stations()
    local = federation.get_station("station_a")
    local.current_peer_id = friend.station_id
    local.status = STATUS_CONNECTED
    result = await federation.async_handle_remote_signal(
        {
            "action": action,
            "consent": "request",
            "request_id": "a" * 32,
            "sender_name": "Mama",
        },
        friend,
    )
    assert result == {"status": "ok"}
    event = await _wait_event(stations[0], action)
    assert event["sender_name"] == "Tablet"


def test_media_quota_per_station(monkeypatch: pytest.MonkeyPatch) -> None:
    """The rolling quota is independent for each remote station."""
    link = remote_link.RemoteLink(SimpleNamespace())
    clock = SimpleNamespace(monotonic=lambda: 0)
    monkeypatch.setattr(remote_link, "time", clock)
    for _ in range(remote_link.REMOTE_MEDIA_PER_HOUR):
        assert link._reserve_media("first")
    assert not link._reserve_media("first")
    assert link._reserve_media("second")
    clock.monotonic = lambda: 3600
    assert link._reserve_media("first")
