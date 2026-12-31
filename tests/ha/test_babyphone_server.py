from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_babyphone import command
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant.binary_sensor import BabyphoneSensor
from homeassistant.auth.models import Credentials
from homeassistant.const import HASSIO_USER_NAME
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

WS = "chatassistant/babyphone_server"
SOURCE = "Server · Test"
REGISTER = {"action": "register", "sensitivity": "medium", "duration": 2}
UP = {"action": "status", "ready": True}
HIT = {"action": "noise", "score": 0.25, "seconds": 2}


async def send(app: Card, data: dict[str, Any]) -> Any:
    response = await app.cmd(WS, name="Test", data=data)
    assert response["success"], response
    return response["result"]


async def test_server(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    monitors = manager.babyphones
    active = BabyphoneSensor(manager, entry.entry_id, "babyphone_active")
    sound = BabyphoneSensor(manager, entry.entry_id, "babyphone_noise")
    app = Card(await hass_ws_client(), "")
    other = Card(await hass_ws_client(), "")
    calls = []
    for domain, service in (
        ("notify", "mobile_app_test"),
        ("xplora_watch", "send_message"),
    ):
        hass.services.async_register(domain, service, calls.append)
    target = {"station_id": "viewer", "user_id": hass_admin_user.id}
    config = {
        **REGISTER,
        "targets": [target],
        "camera": "camera.test",
        "phones": ["mobile_app_test"],
        "watch": "sensor.test",
    }
    await monitors.store.async_save(
        {"weights": {"bias": 17}, "examples": [{"private": True}]}
    )
    assert not await send(app, {**config, "targets": [target, target]})
    assert await send(app, config) == {"weights": {"bias": 17}}
    assert not await send(other, config)
    assert not await send(other, UP)
    assert not await send(app, HIT)
    assert not active.is_on
    assert active.extra_state_attributes == {"listening": 0, "stream_error": 1}
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    assert await command(viewer, "list") == {}
    assert await send(app, UP)
    assert await send(app, UP)
    assert active.is_on
    assert active.extra_state_attributes == {"listening": 1, "stream_error": 0}
    token = (await command(viewer, "list"))[SOURCE]
    invoke = {"source": SOURCE, "token": token}
    assert not await send(other, HIT)
    assert not await send(app, {**HIT, "score": 0.19})
    assert not await send(app, {**HIT, "seconds": 4})
    assert not sound.is_on
    impostor = await _card(hass_ws_client, SOURCE, "Test")
    assert not await command(impostor, "noise", token=token)
    manager.unregister_station(SOURCE)
    assert active.is_on
    with patch.object(manager.get_station("viewer"), "user_id", "other"):
        assert not await command(viewer, "list")
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert not await command(viewer, "watch", **invoke)
    assert await command(viewer, "watch", video=True, **invoke) == {
        "critical": None,
        "push_actions": False,
        "phones": [],
    }
    await app.drain()
    assert app.events[-1]["action"] == "watch" and app.events[-1]["video"]
    assert await send(app, {"action": "offer", "peer": "viewer", "sdp": "offer"})
    assert await command(viewer, "answer", sdp="answer", **invoke)
    await app.drain()
    assert app.events[-1]["sdp"] == "answer"
    assert not await command(viewer, "weights", **invoke)
    await monitors.learn(reset="all")
    await app.drain()
    assert app.events[-1] == {"action": "weights", "weights": None}
    assert await send(app, HIT)
    assert await send(app, HIT)
    await viewer.drain()
    assert sound.is_on and sound.extra_state_attributes == {"source": "yamnet"}
    alerts = [e for e in viewer.of("babyphone") if e["action"] == "alert"]
    assert len(alerts) == 1 and alerts[0]["source"] == SOURCE
    assert sorted(c.domain for c in calls) == ["notify", "xplora_watch"]
    alerts_by_route = {c.domain: c.data for c in calls}
    assert alerts_by_route["notify"]["title"] == "Test"
    assert alerts_by_route["xplora_watch"]["message"] == (
        "Test: " + alerts_by_route["notify"]["message"]
    )
    assert await send(app, {**UP, "ready": False})
    assert not active.is_on
    assert not await send(app, HIT)
    assert await command(viewer, "resume", **invoke) == "offline"
    assert await send(app, UP)
    assert await command(viewer, "resume", **invoke)
    await app.ws.close()
    await hass.async_block_till_done()
    assert not monitors.sessions and not sound.is_on
    assert active.extra_state_attributes == {}
    assert await send(other, REGISTER) == {"weights": None}
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not monitors.sessions


async def test_server_access(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    await _setup(hass)
    app = Card(await hass_ws_client(), "")
    for data in (
        {**REGISTER, "sensitivity": "invalid"},
        {**REGISTER, "duration": True},
        {**REGISTER, "duration": 31},
        {**REGISTER, "phones": ["other"]},
        {**REGISTER, "camera": "switch.test"},
        {**REGISTER, "targets": [{"station_id": "test", "user_id": "bad"}]},
        {**REGISTER, "targets": [{"name": "  "}]},
        {**REGISTER, "targets": [{"name": "test", "station_id": "extra"}]},
        {**REGISTER, "url": "private"},
        {**HIT, "score": 1.1},
        {**HIT, "seconds": 1},
        {**HIT, "trigger": "level"},
        {"action": "status", "ready": 1},
    ):
        assert not (await app.cmd(WS, name="Test", data=data))["success"]
    assert not (await app.cmd(WS, name="rtsp://test", data=REGISTER))["success"]
    admin_groups = hass_admin_user.groups
    hass_admin_user.groups = []
    hass_admin_user.is_owner = False
    for data in (REGISTER, HIT, UP):
        assert (await app.cmd(WS, name="Test", data=data))["error"][
            "code"
        ] == "unauthorized"
    # The Supervisor authenticates as an HA system user in the admin group.
    hass_admin_user.system_generated = True
    hass_admin_user.groups = admin_groups
    assert await send(app, REGISTER) == {"weights": None}
    assert await send(app, UP)
    assert await send(app, HIT)
    await app.ws.close()


@pytest.mark.parametrize("name", ["  HA_LOGIN ", "Display Example"])
async def test_named_viewers(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
    name: str,
) -> None:
    """Resolve names once, then authorize current and future station accounts."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    hass_admin_user.name = "Display Example"
    hass_admin_user.credentials.append(
        Credentials("homeassistant", None, {"username": "ha_login"})
    )
    hass_read_only_user.name = "Ambiguous"
    hass_admin_user.credentials.append(
        Credentials("homeassistant", None, {"username": "ambiguous"})
    )
    app = Card(await hass_ws_client(), "")
    first = await _card(hass_ws_client, "first", "First")
    second = await _card(hass_ws_client, "second", "Second")
    guest = await _card(
        lambda: hass_ws_client(access_token=hass_read_only_access_token),
        "guest",
        "Guest",
    )
    targets = [
        {"name": "unknown"},
        {"name": name},
        {"name": "Ambiguous"},
        {"station_id": "second", "user_id": hass_admin_user.id},
        {"station_id": "late", "user_id": hass_read_only_user.id},
    ]
    config = {**REGISTER, "targets": targets, "camera": "camera.test"}
    assert await send(app, config) == {"weights": None, "skipped_targets": [1, 3]}
    assert await send(app, UP)
    hass_admin_user.name = "Renamed"
    late = await _card(hass_ws_client, "late", "Late")
    token = (await command(first, "list"))[SOURCE]
    invoke = {"source": SOURCE, "token": token}
    assert not await command(guest, "list")
    assert not await command(guest, "watch", **invoke)
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert not await command(late, "list")
        assert not await command(late, "watch", **invoke)
    station = manager.get_station("late")
    with patch.object(station, "subscription_id", None):
        assert not await command(late, "list")
    assert await send(app, HIT)
    for card in (first, second, late):
        assert await command(card, "list") == {SOURCE: token}
        assert len([e for e in card.of("babyphone") if e["action"] == "alert"]) == 1
        assert await command(card, "watch", **invoke)
    assert not guest.of("babyphone")
    # The second account has an explicit grant for this station only.
    # It must start its own viewer instead of inheriting the previous phone.
    await late.ws.close()
    await hass.async_block_till_done()
    replacement = await _card(
        lambda: hass_ws_client(access_token=hass_read_only_access_token),
        "late",
        "Replacement",
    )
    assert await command(replacement, "list") == {SOURCE: token}
    assert not await command(replacement, "resume", **invoke)
    assert await command(replacement, "watch", **invoke)
    await app.ws.close()
    await hass.async_block_till_done()
    assert not await command(replacement, "list")


async def test_camera_source(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_admin_user: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The source stays off the socket and is scoped to the app session."""
    await _setup(hass)
    app = Card(await hass_ws_client(), "")
    client = await hass_client()
    path = "/api/chatassistant/babyphone/stream"
    config = {**REGISTER, "camera": "camera.test"}
    assert (await client.post(path, data="invalid")).status == 403
    hass_admin_user.system_generated = True
    hass_admin_user.name = HASSIO_USER_NAME
    result = await send(app, config)
    key = result["stream_key"]
    assert key and set(result) == {"stream_key", "weights"}
    assert (await client.post(path, data="invalid")).status == 404
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert (await client.post(path, data=key)).status == 403
    url = "rtsp://camera.example/private"
    assert (await client.post(path, data=key)).status == 503
    hass.config.components.add("camera")
    source = AsyncMock(side_effect=[url, None, ValueError(url)])
    with patch.dict(
        "sys.modules",
        {
            "homeassistant.components.camera": SimpleNamespace(
                async_get_stream_source=source
            )
        },
    ):
        response = await client.post(path, data=key)
        assert response.status == 200 and await response.text() == url
        assert response.headers["Cache-Control"] == "no-store"
        source.assert_awaited_once_with(hass, config["camera"])
        assert (await client.post(path, data=key)).status == 404
        assert (await client.post(path, data=key)).status == 503
    assert url not in caplog.text
    await app.ws.close()
    await hass.async_block_till_done()
    assert (await client.post(path, data=key)).status == 404


async def test_server_outage(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """A stream error followed by socket loss is a single incident."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    app = Card(await hass_ws_client(), "")
    calls = []
    hass.services.async_register("notify", "mobile_app_test", calls.append)
    config = {**REGISTER, "phones": ["mobile_app_test"]}
    assert await send(app, config)
    assert await send(app, UP)
    assert await send(app, {"action": "status", "ready": False})
    timer = monitors.sessions[SOURCE].outage
    assert await send(app, UP)
    assert timer.cancelled() and not calls
    assert await send(app, {"action": "status", "ready": False})
    await app.ws.close()
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()
    assert len(calls) == 1 and calls[0].data["data"]["channel"] == "alarm_stream"
    app = Card(await hass_ws_client(), "")
    assert await send(app, config)
    assert await send(app, UP)
    assert await send(app, UP)
    await hass.async_block_till_done()
    assert len(calls) == 2 and calls[1].data["data"] == {}
    await app.ws.close()
    await hass.async_block_till_done()
    app = Card(await hass_ws_client(), "")
    assert await send(app, config)
    assert await send(app, UP)
    await hass.async_block_till_done()
    assert len(calls) == 2
    await app.ws.close()


async def test_server_reload_and_explicit_stop(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """Re-register before the timeout and recheck the current camera grant."""
    entry = await _setup(hass)
    monitors = entry.runtime_data.session_manager.babyphones
    app = Card(await hass_ws_client(), "")
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    calls = []
    hass.services.async_register("notify", "mobile_app_test", calls.append)
    config = {
        **REGISTER,
        "targets": [{"station_id": "viewer", "user_id": hass_admin_user.id}],
        "camera": "camera.test",
        "phones": ["mobile_app_test"],
    }
    assert await send(app, config)
    assert await send(app, UP)
    token = (await command(viewer, "list"))[SOURCE]
    args = {"source": SOURCE, "token": token}
    assert await command(viewer, "watch", **args)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert await command(viewer, "resume", **args) == "offline"
    assert await send(app, config)
    assert await send(app, UP)
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert not await command(viewer, "resume", **args)
    assert await command(viewer, "resume", **args)
    assert await send(app, {"action": "stop"})
    assert not monitors.sessions
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()
    assert not calls
    assert await send(app, config)
    await app.ws.close()
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=31))
    await hass.async_block_till_done()
    assert not calls


async def test_offline_phone_needs_current_camera_access(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """Check permissions at delivery even when the viewer is no longer online."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    app = Card(await hass_ws_client(), "")
    viewer = await _card(hass_ws_client, "viewer", "Viewer")
    push = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": {
            "test": SimpleNamespace(
                data={
                    "device_name": "Test",
                    "device_id": "test",
                    "user_id": hass_admin_user.id,
                }
            )
        },
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_test": "test"}, async_send_message=push
        ),
    }
    config = {
        **REGISTER,
        "targets": [{"station_id": "viewer", "user_id": hass_admin_user.id}],
        "camera": "camera.test",
    }
    assert await send(app, config)
    assert await send(app, UP)
    session = manager.babyphones.sessions[SOURCE]
    args = {"source": SOURCE, "token": session.token}
    assert await command(viewer, "watch", **args)
    assert await command(viewer, "watch", phone="mobile_app_test", **args)
    assert await command(
        viewer, "watch", phone="mobile_app_test", push_actions=True, **args
    )
    manager.unregister_station("viewer")
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert await send(app, HIT)
    session.cooldowns.clear()
    with patch.object(hass.auth, "async_get_user", return_value=None):
        assert await send(app, HIT)
    push.assert_not_awaited()
    session.cooldowns.clear()
    assert await send(app, HIT)
    push.assert_awaited_once()
    assert push.await_args.kwargs["target"] == ["test"]
    data = push.await_args.kwargs["data"]
    assert data["image"] == "/api/camera_proxy/camera.test"
    assert data["actions"] == [{"action": "URI", "title": "Watch", "uri": data["url"]}]
    assert session.button is None
    assert await send(app, {"action": "stop"})
    await app.ws.close()
