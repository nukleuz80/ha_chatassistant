from __future__ import annotations

from typing import Any
from unittest.mock import patch

from test_babyphone import command
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant.binary_sensor import BabyphoneSensor
from homeassistant.core import HomeAssistant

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
    assert await command(viewer, "watch", video=True, **invoke) == {"phones": []}
    await app.drain()
    assert app.events[-1]["action"] == "watch" and app.events[-1]["video"]
    assert await send(app, {"action": "offer", "peer": "viewer", "sdp": "offer"})
    assert await command(viewer, "answer", sdp="answer", **invoke)
    await app.drain()
    assert app.events[-1]["sdp"] == "answer"
    assert not await command(viewer, "weights", **invoke)
    await monitors.learn(reset=True)
    await app.drain()
    assert app.events[-1] == {"action": "weights", "weights": None}
    assert await send(app, HIT)
    assert await send(app, HIT)
    await viewer.drain()
    assert sound.is_on and sound.extra_state_attributes == {"source": "yamnet"}
    alerts = [e for e in viewer.of("babyphone") if e["action"] == "alert"]
    assert len(alerts) == 1 and alerts[0]["source"] == SOURCE
    assert [c.domain for c in calls] == ["notify", "xplora_watch"]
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
