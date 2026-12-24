from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from test_live_reconnect import _setup, _wait_event
from test_live_transcripts import _card

from custom_components.chatassistant import session_manager
from custom_components.chatassistant.const import (
    CONF_ANNOUNCE_ECHOS,
    CONF_ASYMMETRIC_REVERSE,
    CONF_NOTIFY_SERVICE,
    CONF_REMOTE_ENABLED,
    CONF_REMOTE_URL,
    CONF_SHARED_SECRET,
    CONF_TURN_PASSWORD,
    CONF_TURN_SECRET,
    CONF_TURN_SERVER,
    CONF_TURN_USERNAME,
    TURN_CREDENTIAL_TTL,
)
from custom_components.chatassistant.session_manager import (
    REMOTE_PARTNER_ID,
    SessionManager,
    turn_rest_credentials,
)
from homeassistant import components
from homeassistant.components import web_rtc
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component

pytestmark = pytest.mark.usefixtures("german")

RELAY = "turn:relay.example:3478"


async def test_poll_worker_starts_once_and_stops_on_config_change(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A settings refresh reuses the poll worker and disable removes the partner."""
    url = "https://partner.example"
    aioclient_mock.post(f"{url}/api/chatassistant/remote_signal", json={"status": "ok"})
    manager = SessionManager(hass)
    running = asyncio.Event()

    async def poll() -> None:
        running.set()
        await asyncio.Future()

    enabled = {
        CONF_ASYMMETRIC_REVERSE: True,
        CONF_REMOTE_ENABLED: True,
        CONF_REMOTE_URL: url,
        CONF_SHARED_SECRET: "test-shared-secret",
    }
    with patch.object(manager, "_async_asymmetric_poll_loop", side_effect=poll):
        try:
            manager.update_config(enabled)
            task = manager._asymmetric_poll_task
            assert task is not None
            await running.wait()
            assert manager.get_station(REMOTE_PARTNER_ID) is not None

            manager.update_config(enabled)
            assert manager._asymmetric_poll_task is task
            manager.update_config({})
            assert manager._asymmetric_poll_task is None
            assert manager.get_station(REMOTE_PARTNER_ID) is None
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            await manager.async_unload()
            await hass.async_block_till_done()


def test_remote_url_uses_ha_cloud_then_external_url(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pairing uses the active HA Cloud address and falls back on provider errors."""
    manager = SessionManager(hass)
    hass.config.external_url = "https://fallback.example/"
    cloud = SimpleNamespace(
        async_is_logged_in=lambda _hass: True,
        async_remote_ui_url=lambda _hass: "https://cloud.example/",
    )
    monkeypatch.setattr(components, "cloud", cloud, raising=False)
    assert manager.get_my_nabu_url() == "https://cloud.example"

    with patch.object(
        cloud, "async_remote_ui_url", side_effect=ValueError("test error")
    ):
        assert manager.get_my_nabu_url() == "https://fallback.example"


async def test_turn_configuration_handles_failing_ha_provider(
    hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]
) -> None:
    """Configured TURN survives HA ICE provider failure with either auth mode."""
    assert await async_setup_component(hass, "web_rtc", {})
    entry = await _setup(
        hass,
        **{
            CONF_TURN_SERVER: RELAY,
            CONF_TURN_USERNAME: "fixture-user",
            CONF_TURN_PASSWORD: "fixture-password",
        },
    )
    manager = entry.runtime_data.session_manager
    station = await _card(hass_ws_client, "station_a", "Station A")
    now = 1_800_000_000
    with (
        patch.object(
            web_rtc,
            "async_get_ice_servers",
            side_effect=RuntimeError("test provider outage"),
        ),
        patch.object(session_manager, "time", SimpleNamespace(time=lambda: now)),
    ):
        result = await station.cmd("chatassistant/ice_servers")
        assert result["result"]["ice_servers"][0] == {
            "urls": RELAY,
            "username": "fixture-user",
            "credential": "fixture-password",
        }
        manager.update_config(
            {
                CONF_TURN_SERVER: RELAY,
                CONF_TURN_SECRET: "fixture-turn-secret",
                CONF_TURN_PASSWORD: "ignored-static-password",
            }
        )
        result = await station.cmd("chatassistant/ice_servers")
        relay = result["result"]["ice_servers"][0]
    user_id = manager.get_station(station.station_id).user_id
    assert relay["username"] == f"{now + TURN_CREDENTIAL_TTL}:{user_id}"
    assert relay["credential"] != "ignored-static-password"
    assert (
        relay["credential"]
        == turn_rest_credentials("fixture-turn-secret", user_id, now=now)["credential"]
    )


async def test_legacy_call_notification_and_announcement(
    hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]
) -> None:
    """Local calls can use the configured legacy notifier and announcement service."""
    entry = await _setup(
        hass,
        **{
            CONF_NOTIFY_SERVICE: "notify.fixture",
            CONF_ANNOUNCE_ECHOS: "media_player.fixture",
        },
    )
    manager = entry.runtime_data.session_manager
    a = await _card(hass_ws_client, "station_a", "Station A")
    b = await _card(hass_ws_client, "station_b", "Station B")
    notifications = []

    async def notify(call: ServiceCall) -> None:
        notifications.append(call.data)

    hass.services.async_register("notify", "fixture", notify)
    with patch.object(
        session_manager, "async_announce", new_callable=AsyncMock
    ) as announce:
        for target in ("all", b.station_id):
            offered = await a.cmd(
                "chatassistant/call_offer",
                caller_id=a.station_id,
                target_id=target,
                sdp={"type": "offer", "sdp": "v=0"},
            )
            session_id = offered["result"]["session_id"]
            await hass.async_block_till_done()
            payload = notifications[-1]
            assert payload["data"]["tag"] == f"chatassistant_call_{session_id}"
            assert ("Rundumruf" if target == "all" else "Station B") in payload[
                "message"
            ]
            assert (await _wait_event(b, "incoming_call"))["session_id"] == session_id
            assert (
                await a.cmd(
                    "chatassistant/call_end", sender_id=a.station_id, target_id=target
                )
            )["success"]
            assert (await _wait_event(b, "call_ended"))["reason"] == "hangup"
            assert session_id not in manager._sessions
        assert announce.await_count == 2

    await manager.async_clear_push_notification(session_id)
    await hass.async_block_till_done()
    assert notifications[-1]["message"] == "clear_notification"
    assert notifications[-1]["data"]["tag"] == f"chatassistant_call_{session_id}"


async def test_unload_cancels_pending_call_workers(hass: HomeAssistant) -> None:
    """An entry unload cancels both the federation poll and pending call suggestions."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager

    async def pending() -> None:
        await asyncio.Future()

    suggestion = hass.async_create_background_task(pending(), "fixture suggestion")
    manager._brainstorm_tasks.add(suggestion)
    poll = hass.async_create_background_task(pending(), "fixture poll")
    manager._asymmetric_poll_task = poll
    assert await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(asyncio.CancelledError):
        await poll
    assert suggestion.cancelled()
    assert manager._asymmetric_poll_task is None


async def test_legacy_notifier_failure_leaves_call_available(
    hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]
) -> None:
    """An unavailable legacy notification service cannot interrupt signaling."""
    entry = await _setup(
        hass,
        **{
            CONF_NOTIFY_SERVICE: "notify.fixture_unavailable",
            CONF_ANNOUNCE_ECHOS: ["media_player.fixture"],
        },
    )
    manager = entry.runtime_data.session_manager
    a = await _card(hass_ws_client, "station_a", "Station A")
    b = await _card(hass_ws_client, "station_b", "Station B")
    with patch.object(
        session_manager, "async_announce", new_callable=AsyncMock
    ) as announce:
        manager.announce_call("Station A", "Station B", "audio", "removed-session")
        await hass.async_block_till_done()
        announce.assert_not_awaited()

        reply = await a.cmd(
            "chatassistant/call_offer",
            caller_id=a.station_id,
            target_id=b.station_id,
            sdp={"type": "offer", "sdp": "v=0"},
        )
        session_id = reply["result"]["session_id"]
        await hass.async_block_till_done()
        assert (await _wait_event(b, "incoming_call"))["session_id"] == session_id
        await manager.async_clear_push_notification(session_id)

        manager.notify_service = ""
        await manager.async_clear_push_notification(session_id)
