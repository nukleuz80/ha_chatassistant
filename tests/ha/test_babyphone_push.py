"""Buttons and the critical choice on an account's own phone."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from test_babyphone import MUSIC_STATE, _card, _setup, command, music_events

from custom_components.chatassistant import babyphone
from homeassistant.core import Context, HomeAssistant

ARGS = {"source": "cam", "token": "secret", "video": False}


async def _home(hass: HomeAssistant, hass_ws_client: Any, **start: Any) -> Any:
    """A sender, one viewer with its own phone and a stranger."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam, viewer = [await _card(hass_ws_client, k, k) for k in ("cam", "viewer")]
    owner = manager.get_station("viewer").user_id
    send = AsyncMock()
    registrations = {
        "mine": SimpleNamespace(
            data={"device_name": "mine", "device_id": "mine", "user_id": owner}
        )
    }
    hass.data["mobile_app"] = {
        "config_entries": registrations,
        "notify": SimpleNamespace(
            registered_targets={"mobile_app_mine": "mine"}, async_send_message=send
        ),
    }
    assert await command(cam, "start", token="secret", targets=["viewer"], **start)
    assert await command(cam, "ready", token="secret")
    assert await command(viewer, "watch", **ARGS)
    assert await command(viewer, "watch", phone="mobile_app_mine", **ARGS)
    return SimpleNamespace(
        manager=manager,
        monitors=manager.babyphones,
        session=manager.babyphones.sessions["cam"],
        cam=cam,
        viewer=viewer,
        owner=owner,
        send=send,
    )


async def _cry(hass: HomeAssistant, home: Any) -> dict[str, Any]:
    home.session.cooldowns.clear()
    with patch.object(babyphone, "async_card_path", return_value="/c"):
        assert await command(
            home.cam, "noise", trigger="yamnet", token="secret", seconds=2, score=0.9
        )
    await hass.async_block_till_done()
    data: dict[str, Any] = home.send.await_args.kwargs["data"]
    return data


async def _press(hass: HomeAssistant, action: str, user: str | None) -> None:
    hass.bus.async_fire(
        "mobile_app_notification_action",
        {"action": action},
        context=Context(user_id=user),
    )
    await hass.async_block_till_done()


async def test_without_choice_nothing_changes(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    """No stored choice: the main switch decides, at full volume, as before."""
    home = await _home(hass, hass_ws_client)
    assert "critical" not in await command(home.viewer, "watch", **ARGS)
    data = await _cry(hass, home)
    assert {k: data[k] for k in ("push", "channel", "priority", "ttl")} == (
        babyphone.critical_push_data()
    )
    home.monitors.urgent = False
    data = await _cry(hass, home)
    assert data["push"] == {"interruption-level": "time-sensitive"}
    assert "channel" not in data


async def test_own_choice_overrides_the_main_switch(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    home = await _home(hass, hass_ws_client)
    stranger = await _card(hass_ws_client, "stranger", "stranger")
    assert not await command(stranger, "watch", critical=True, **ARGS)
    # A volume belongs to "on" only.
    assert not await command(
        home.viewer, "watch", critical=False, critical_volume=0.5, **ARGS
    )
    response = await home.viewer.cmd(
        "chatassistant/babyphone",
        station_id="viewer",
        action="watch",
        critical=True,
        critical_volume=0.1,
        **ARGS,
    )
    assert not response["success"]
    home.monitors.urgent = False
    assert await command(
        home.viewer, "watch", critical=True, critical_volume=0.4, **ARGS
    )
    stored = hass_storage["chatassistant.babyphone_receivers"]["data"]["critical"]
    assert stored == {home.owner: {"on": True, "volume": 0.4}}
    assert (await command(home.viewer, "watch", **ARGS))["critical"]["on"]
    data = await _cry(hass, home)
    assert data["push"]["interruption-level"] == "critical"
    assert data["push"]["sound"]["volume"] == 0.4
    assert data["channel"] == "alarm_stream"
    home.monitors.urgent = True
    assert await command(home.viewer, "watch", critical=False, **ARGS)
    data = await _cry(hass, home)
    assert data["push"] == {"interruption-level": "time-sensitive"}
    assert "channel" not in data and "ttl" not in data
    assert await command(home.viewer, "watch", critical=None, **ARGS)
    data = await _cry(hass, home)
    assert data["push"]["sound"]["volume"] == 1.0
    assert not hass_storage["chatassistant.babyphone_receivers"]["data"]["critical"]


async def test_camera_picture_only_for_readers(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    hass.states.async_set("camera.nursery", "idle")
    home = await _home(hass, hass_ws_client)
    # Only a server-side monitor has a camera; the push path is the same.
    home.session.options["camera"] = "camera.nursery"
    data = await _cry(hass, home)
    assert data["image"] == "/api/camera_proxy/camera.nursery"
    user = await hass.auth.async_get_user(home.owner)
    with patch.object(type(user.permissions), "check_entity", return_value=False):
        home.send.reset_mock()
        await _cry_quiet(hass, home)
    home.send.assert_not_awaited()


async def _cry_quiet(hass: HomeAssistant, home: Any) -> None:
    home.session.cooldowns.clear()
    assert await command(
        home.cam, "noise", trigger="yamnet", token="secret", seconds=2, score=0.9
    )
    await hass.async_block_till_done()


async def test_buttons(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """Lullaby, then quieter, only for the current alert and its account."""
    home = await _home(hass, hass_ws_client)
    data = await _cry(hass, home)
    view, lullaby = data["actions"]
    assert view["uri"] == data["url"] and lullaby["title"] == "Play lullaby"
    await home.cam.drain()
    for user in (None, "someone_else"):
        await _press(hass, lullaby["action"], user)
    await _press(hass, "CA_BABY_dance_" + home.session.push_id, home.owner)
    await home.cam.drain()
    assert not music_events(home.cam, "music_command")
    await _press(hass, lullaby["action"], home.owner)
    await home.cam.drain()
    assert music_events(home.cam, "music_command")[-1]["command"] == "play"
    # Quieter with nothing playing does nothing.
    await _press(hass, "CA_BABY_quieter_" + home.session.push_id, home.owner)
    await home.cam.drain()
    assert len(music_events(home.cam, "music_command")) == 1

    assert await command(home.cam, "music_state", token="secret", state=MUSIC_STATE)
    data = await _cry(hass, home)
    quieter = data["actions"][1]
    assert quieter["title"] == "Quieter"
    # The older notification is dead now.
    await _press(hass, lullaby["action"], home.owner)
    await _press(hass, quieter["action"], home.owner)
    await home.cam.drain()
    sent = music_events(home.cam, "music_command")
    assert len(sent) == 2 and sent[-1]["command"] == "volume"
    assert sent[-1]["volume"] == MUSIC_STATE["volume"] - babyphone.QUIETER_STEP
    assert "secret" not in str(data["actions"])

    # The phone no longer selected, or the session gone: nothing.
    assert await command(home.viewer, "watch", phone="", **ARGS)
    await _press(hass, quieter["action"], home.owner)
    assert await command(home.viewer, "watch", phone="mobile_app_mine", **ARGS)
    home.session.ready = False
    await _press(hass, quieter["action"], home.owner)
    home.session.ready = True
    home.monitors.stop("cam")
    await _press(hass, quieter["action"], home.owner)
    await home.cam.drain()
    assert len(music_events(home.cam, "music_command")) == 2


async def test_quieter_keeps_the_floor(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    home = await _home(hass, hass_ws_client)
    state = {**MUSIC_STATE, "volume": 10}
    assert await command(home.cam, "music_state", token="secret", state=state)
    data = await _cry(hass, home)
    await home.cam.drain()
    await _press(hass, data["actions"][1]["action"], home.owner)
    await home.cam.drain()
    assert music_events(home.cam, "music_command")[-1]["volume"] == 5
