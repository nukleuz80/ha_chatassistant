"""Buttons and the critical choice on an account's own phone."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from test_babyphone import (
    MUSIC,
    MUSIC_STATE,
    PLAYER,
    PLAYLIST,
    _card,
    _setup,
    command,
    music_events,
)

from custom_components.chatassistant import babyphone
from homeassistant.components.media_player.const import MediaPlayerEntityFeature
from homeassistant.core import Context, CoreState, Event, HomeAssistant, ServiceCall
from homeassistant.util.file import WriteError

ARGS = {"source": "cam", "token": "secret", "video": False}


async def _home(
    hass: HomeAssistant, hass_ws_client: Any, *, legacy: bool = False, **start: Any
) -> Any:
    """A sender and one viewer with a phone and alert extras enabled."""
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
    capabilities = {} if legacy else {"quieter": True}
    assert await command(cam, "ready", token="secret", **capabilities)
    assert await command(viewer, "watch", **ARGS)
    assert await command(viewer, "watch", phone="mobile_app_mine", **ARGS)
    assert await command(
        viewer, "watch", phone="mobile_app_mine", push_actions=True, **ARGS
    )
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
    assert (await command(home.viewer, "watch", **ARGS))["critical"] is None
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
    await _press(hass, "CA_BABY_dance_" + home.session.button.key, home.owner)
    await home.cam.drain()
    assert not music_events(home.cam, "music_command")
    await _press(hass, lullaby["action"], home.owner)
    await home.cam.drain()
    assert music_events(home.cam, "music_command")[-1]["command"] == "play"
    # Each button is good for one press.
    await _press(hass, lullaby["action"], home.owner)
    await home.cam.drain()
    assert len(music_events(home.cam, "music_command")) == 1

    assert await command(home.cam, "music_state", token="secret", state=MUSIC_STATE)
    data = await _cry(hass, home)
    quieter = data["actions"][1]
    assert quieter["title"] == "Quieter"
    # The older notification is dead now.
    await _press(hass, lullaby["action"], home.owner)
    # It cannot be turned into another button.
    await _press(hass, quieter["action"].replace("quieter", "lullaby"), home.owner)
    await _press(hass, quieter["action"], home.owner)
    await home.cam.drain()
    sent = music_events(home.cam, "music_command")
    assert len(sent) == 2 and sent[-1]["command"] == "quieter"
    # A step instead of a level: the sender may already be lower.
    assert sent[-1]["step"] == babyphone.QUIETER_STEP and "volume" not in sent[-1]
    assert "secret" not in str(data["actions"])

    # The phone no longer selected, or the session gone: nothing.
    quieter = (await _cry(hass, home))["actions"][1]
    assert await command(home.viewer, "watch", phone="", **ARGS)
    await _press(hass, quieter["action"], home.owner)
    assert await command(home.viewer, "watch", phone="mobile_app_mine", **ARGS)
    assert await command(
        home.viewer, "watch", phone="mobile_app_mine", push_actions=True, **ARGS
    )
    await _press(hass, quieter["action"], home.owner)
    quieter = (await _cry(hass, home))["actions"][1]
    home.session.ready = False
    await _press(hass, quieter["action"], home.owner)
    home.session.ready = True
    quieter = (await _cry(hass, home))["actions"][1]
    # The music ended meanwhile.
    playing = {**MUSIC_STATE, "playing": False}
    assert await command(home.cam, "music_state", token="secret", state=playing)
    await _press(hass, quieter["action"], home.owner)
    quieter = (await _cry(hass, home))["actions"][1]
    home.monitors.stop("cam")
    await _press(hass, quieter["action"], home.owner)
    await home.cam.drain()
    assert len(music_events(home.cam, "music_command")) == 2


async def _two_accounts(
    hass: HomeAssistant, hass_ws_client: Any, user: Any, token: str
) -> Any:
    """A sender, an administrator and a second account, each with a phone."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    cam, mum = [await _card(hass_ws_client, k, k) for k in ("cam", "mum")]
    dad = await _card(hass_ws_client, "dad", "dad", access_token=token)
    owners = {"one": manager.get_station("mum").user_id, "two": user.id}
    send = AsyncMock()
    hass.data["mobile_app"] = {
        "config_entries": {
            key: SimpleNamespace(
                data={"device_name": key, "device_id": key, "user_id": owner}
            )
            for key, owner in owners.items()
        },
        "notify": SimpleNamespace(
            registered_targets={f"mobile_app_{key}": key for key in owners},
            async_send_message=send,
        ),
    }
    return SimpleNamespace(
        entry=entry,
        manager=manager,
        monitors=manager.babyphones,
        cam=cam,
        mum=mum,
        dad=dad,
        owners=owners,
        send=send,
    )


async def _select_both_phones(home: Any) -> None:
    assert await command(home.cam, "ready", token="secret")
    for card, key in ((home.mum, "one"), (home.dad, "two")):
        assert await command(card, "watch", **ARGS)
        assert await command(card, "watch", phone=f"mobile_app_{key}", **ARGS)
        assert await command(
            card, "watch", phone=f"mobile_app_{key}", push_actions=True, **ARGS
        )
    home.session = home.monitors.sessions["cam"]


def _sent(send: AsyncMock) -> dict[str, dict[str, Any]]:
    return {
        call.kwargs["target"][0]: call.kwargs["data"] for call in send.await_args_list
    }


async def test_buttons_only_for_recipients_of_this_alert(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
) -> None:
    """An account that only gets another sound cannot use the crying alert."""
    home = await _two_accounts(
        hass, hass_ws_client, hass_read_only_user, hass_read_only_access_token
    )
    assert await command(
        home.cam,
        "start",
        token="secret",
        targets=["mum"],
        detect=["baby", "dog"],
        profiles={"dog": {"targets": ["dad"]}},
    )
    await _select_both_phones(home)
    data = await _cry(hass, home)
    assert _sent(home.send).keys() == {"one"}
    action = data["actions"][1]["action"]
    await _press(hass, action, home.owners["two"])
    await home.cam.drain()
    assert not music_events(home.cam, "music_command")
    # The other account did not use it up either.
    await _press(hass, action, home.owners["one"])
    await home.cam.drain()
    assert len(music_events(home.cam, "music_command")) == 1


async def test_without_the_area_no_buttons_and_no_picture(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
) -> None:
    """The alert still arrives, but the area decides about everything else."""
    home = await _two_accounts(
        hass, hass_ws_client, hass_read_only_user, hass_read_only_access_token
    )
    assert await command(home.cam, "start", token="secret", targets=["mum", "dad"])
    await _select_both_phones(home)
    data = await _cry(hass, home)
    action = data["actions"][1]["action"]

    def allows(user_id: str | None, *_areas: str) -> bool:
        return user_id != home.owners["two"]

    with patch.object(home.manager.access, "allows", side_effect=allows):
        await _press(hass, action, home.owners["two"])
        await home.cam.drain()
        assert not music_events(home.cam, "music_command")
        home.session.options["camera"] = "camera.nursery"
        await _cry(hass, home)
    sent = _sent(home.send)
    # Nothing leaks from the message to the other account.
    assert sent["one"]["image"] and sent["one"]["actions"]
    data = sent["two"]
    assert "actions" not in data and "image" not in data
    assert data["push"]["interruption-level"] == "critical"


async def test_picture_and_buttons_stay_on_the_own_phone(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A service target gets neither, nor does the event bus."""
    home = await _home(hass, hass_ws_client)
    calls: list[Any] = []
    hass.services.async_register("notify", "other", calls.append)
    home.session.options.update(camera="camera.nursery", phones=["other"])
    data = await _cry(hass, home)
    assert data["image"] and data["actions"]
    other = calls[0].data["data"]
    assert "image" not in other
    assert [a["action"].split("_")[2] for a in other["actions"]] == ["yes", "no"]
    assert not any("CA_BABY" in str(a) or "uri" in a for a in other.get("actions", []))

    # Neither an outage nor the all-clear carries the camera.
    for state in ("down", "up"):
        assert await home.monitors.async_status_push("cam", home.session, state)
        assert "image" not in home.send.await_args.kwargs["data"]
        assert "camera" not in str(calls[-1].data)
    # An alert from another sensor while the sender is away.
    home.session.ready = False
    home.session.cooldowns.clear()
    await home.monitors.alert("cam", home.session, "frigate", "baby")
    assert "image" not in home.send.await_args.kwargs["data"]
    assert "actions" not in home.send.await_args.kwargs["data"]


async def test_no_button_survives_an_outage(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    home = await _home(hass, hass_ws_client)
    for expired in (True, False):
        old = (await _cry(hass, home))["actions"][1]["action"]
        if expired:
            home.monitors.disconnect("cam")
            home.monitors.stop("cam", expired=True)
            await hass.async_block_till_done()
            assert await command(home.cam, "resume", token="secret")
            assert await command(home.cam, "ready", token="secret")
        else:
            home.session.warned = False
            home.monitors._warn("cam", home.session)
        await hass.async_block_till_done()
        await _press(hass, old, home.owner)
        await home.cam.drain()
        assert not music_events(home.cam, "music_command")


async def test_own_choice_counts_for_a_service_target_too(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """The same phone set up twice still follows its account."""
    home = await _home(hass, hass_ws_client)
    calls: list[Any] = []
    for name in ("mobile_app_mine", "other"):
        hass.services.async_register("notify", name, calls.append)
    home.session.options["phones"] = ["mobile_app_mine", "other"]

    async def levels() -> dict[str, str]:
        calls.clear()
        home.session.cooldowns.clear()
        await _cry_quiet(hass, home)
        return {
            call.service: call.data["data"]["push"]["interruption-level"]
            for call in calls
        }

    assert await levels() == {"mobile_app_mine": "critical", "other": "critical"}
    assert await command(home.viewer, "watch", critical=False, **ARGS)
    assert await levels() == {"mobile_app_mine": "time-sensitive", "other": "critical"}
    home.send.assert_not_awaited()
    # Choices that could not be read at the start are read before the alert.
    home.monitors._loaded = False
    home.monitors._critical = {}
    assert (await levels())["mobile_app_mine"] == "time-sensitive"


async def test_refused_choice_changes_nothing(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    home = await _home(hass, hass_ws_client)
    with patch.object(
        home.monitors.receivers, "async_save", side_effect=OSError("full")
    ):
        result = await home.viewer.cmd(
            "chatassistant/babyphone",
            station_id="viewer",
            action="watch",
            critical=False,
            **ARGS,
        )
    assert not result["success"]
    data = await _cry(hass, home)
    assert data["push"]["interruption-level"] == "critical"

    # The session ends while the change waits for the storage.
    async with home.monitors._receiver_lock:
        change = asyncio.create_task(
            command(home.viewer, "watch", critical=False, **ARGS)
        )
        while not home.monitors._receiver_lock._waiters:
            await asyncio.sleep(0)
        home.monitors.stop("cam")
    assert not await change
    assert home.monitors._critical == {}


async def test_alert_extras_require_explicit_consent(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A plain phone choice stays plain, including on upgrade and after reload."""
    home = await _home(hass, hass_ws_client)
    home.session.options["camera"] = "camera.nursery"
    phone = "mobile_app_mine"
    assert not await command(home.viewer, "watch", push_actions=True, **ARGS)
    assert not await command(home.viewer, "watch", critical_volume=0.5, **ARGS)
    assert not await command(home.viewer, "watch", phone=phone, critical=True, **ARGS)
    assert await command(home.viewer, "watch", phone="", **ARGS)
    assert not await command(
        home.viewer, "watch", phone=phone, push_actions=True, **ARGS
    )
    assert await command(home.viewer, "watch", phone=phone, **ARGS)
    assert not (await command(home.viewer, "resume", **ARGS))["push_actions"]
    data = await _cry(hass, home)
    assert "actions" not in data and "image" not in data
    assert await command(home.viewer, "watch", phone=phone, push_actions=True, **ARGS)
    home.monitors._loaded = False
    home.monitors._phone_choices = {}
    data = await _cry(hass, home)
    assert data["image"] and data["actions"]
    assert (await command(home.viewer, "resume", **ARGS))["push_actions"]
    assert await command(home.viewer, "watch", phone=phone, push_actions=False, **ARGS)
    await _press(hass, data["actions"][1]["action"], home.owner)
    await home.cam.drain()
    assert not music_events(home.cam, "music_command")
    data = await _cry(hass, home)
    assert "actions" not in data and "image" not in data


async def test_only_latest_delivered_cry_allows_music(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    home = await _home(hass, hass_ws_client)
    first = (await _cry(hass, home))["actions"][1]["action"]
    home.send.side_effect = OSError("offline")
    failed = (await _cry(hass, home))["actions"][1]["action"]
    for action in (first, failed):
        await _press(hass, action, home.owner)
    await home.cam.drain()
    assert not music_events(home.cam, "music_command")

    home.send.side_effect = None
    home.session.options["camera"] = "camera.nursery"
    home.session.cooldowns.clear()
    await home.monitors.alert("cam", home.session, "level", "baby")
    data = home.send.await_args.kwargs["data"]
    assert "actions" not in data and "image" not in data
    action = (await _cry(hass, home))["actions"][1]["action"]
    home.session.options["targets"] = []
    await _press(hass, action, home.owner)
    await home.cam.drain()
    assert not music_events(home.cam, "music_command")


async def test_phones_share_one_music_action_but_not_urgency(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: Any,
    hass_read_only_access_token: str,
) -> None:
    home = await _two_accounts(
        hass, hass_ws_client, hass_read_only_user, hass_read_only_access_token
    )
    assert await command(home.cam, "start", token="secret", targets=["mum", "dad"])
    await _select_both_phones(home)
    assert await command(home.dad, "watch", critical=False, **ARGS)
    await _cry(hass, home)
    sent = _sent(home.send)
    assert sent["one"]["push"]["interruption-level"] == "critical"
    assert sent["two"]["push"]["interruption-level"] == "time-sensitive"
    action = sent["one"]["actions"][1]["action"]
    assert sent["two"]["actions"][1]["action"] == action
    await asyncio.gather(
        *(_press(hass, action, owner) for owner in home.owners.values())
    )
    await home.cam.drain()
    assert len(music_events(home.cam, "music_command")) == 1


async def test_old_sender_only_offers_supported_commands(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    home = await _home(hass, hass_ws_client, legacy=True)
    assert (await _cry(hass, home))["actions"][1]["title"] == "Play lullaby"
    assert await command(home.cam, "music_state", token="secret", state=MUSIC_STATE)
    data = await _cry(hass, home)
    assert [action["action"] for action in data["actions"]] == ["URI"]
    assert home.session.button is None


async def test_unreadable_choices_preserve_quiet_service_delivery(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    home = await _home(hass, hass_ws_client)
    assert await command(home.viewer, "watch", critical=False, **ARGS)
    calls = []
    hass.services.async_register("notify", "mobile_app_mine", calls.append)
    home.session.options["phones"] = ["mobile_app_mine"]
    home.monitors._loaded = False
    home.monitors._phone_choices = {}
    home.monitors._critical = {}
    with patch.object(home.monitors.receivers, "async_load", side_effect=OSError):
        await _cry_quiet(hass, home)
    data = calls[0].data["data"]
    assert data["push"] == {"interruption-level": "time-sensitive"}
    assert not data.keys() & {"channel", "priority", "ttl"}
    assert not home.monitors._loaded
    await _cry_quiet(hass, home)
    assert home.monitors._loaded
    assert home.monitors._critical[home.owner] == {"on": False}


async def test_atomic_write_error_cannot_confirm_revocation(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    """Store catches WriteError before async_save returns."""
    home = await _home(hass, hass_ws_client)
    revoke = {"phone": "mobile_app_mine", "push_actions": False}
    with patch.object(
        home.monitors.receivers, "_async_write_data", side_effect=WriteError("full")
    ):
        for change in (revoke, {"phone": ""}, {"critical": False}):
            response = await home.viewer.cmd(
                "chatassistant/babyphone",
                action="watch",
                station_id="viewer",
                **ARGS,
                **change,
            )
            assert not response["success"]
    assert (await command(home.viewer, "watch", **ARGS))["push_actions"]
    assert not home.monitors._critical
    stored = hass_storage["chatassistant.babyphone_receivers"]["data"]
    assert stored["phones"]["cam"][home.owner]["actions"]
    # A deferred write could be read from memory even before the disk write.
    previous = hass.state
    hass.set_state(CoreState.stopping)
    try:
        response = await home.viewer.cmd(
            "chatassistant/babyphone",
            action="watch",
            station_id="viewer",
            **ARGS,
            **revoke,
        )
        assert not response["success"]
    finally:
        hass.set_state(previous)
    assert await command(home.viewer, "watch", **ARGS, **revoke)
    home.monitors._loaded = False
    await home.monitors._load_choices()
    assert not (await command(home.viewer, "watch", **ARGS))["push_actions"]


@pytest.mark.parametrize("fails", [False, True])
async def test_press_while_notification_is_in_flight(
    hass: HomeAssistant, hass_ws_client: Any, fails: bool
) -> None:
    home = await _home(hass, hass_ws_client)
    entered, finish = asyncio.Event(), asyncio.Event()

    async def delayed(*_args: object, **_kwargs: object) -> None:
        entered.set()
        await finish.wait()
        if fails:
            raise OSError("offline")

    home.send.side_effect = delayed
    delivery = asyncio.create_task(_cry(hass, home))
    await asyncio.wait_for(entered.wait(), 5)
    action = home.send.await_args.kwargs["data"]["actions"][1]["action"]
    event = Event(
        "mobile_app_notification_action",
        {"action": action},
        context=Context(user_id=home.owner),
    )
    press = asyncio.create_task(home.monitors.push_action(event))
    await asyncio.sleep(0)
    try:
        assert not press.done()
    finally:
        finish.set()
        await asyncio.gather(delivery, press)
    await home.cam.drain()
    assert len(music_events(home.cam, "music_command")) == (0 if fails else 1)
    if fails:
        assert not home.session.button.pending
        assert not home.session.button.owners


async def test_push_quieter_uses_live_volume(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A physical volume change beats the stale sender and parent sliders."""
    home = await _home(hass, hass_ws_client)
    levels: list[float] = []

    def update(level: float) -> None:
        hass.states.async_set(
            PLAYER,
            "playing",
            {
                "volume_level": level,
                "supported_features": MediaPlayerEntityFeature.STOP,
            },
        )

    async def handle(call: ServiceCall) -> None:
        if call.service == "volume_set":
            levels.append(call.data["volume_level"])
            update(levels[-1])

    for service in ("volume_set", "play_media", "media_stop"):
        hass.services.async_register("media_player", service, handle)
    update(0.7)
    params = {"station_id": "cam", "entity_id": PLAYER, "token": "secret"}
    playlist = {**PLAYLIST, "volume": 0.5}
    assert (await home.cam.cmd(MUSIC, action="start", **params, **playlist))["result"]
    state = {**MUSIC_STATE, "sound": "speaker", "volume": 50, "volume_max": 80}
    assert await command(home.cam, "music_state", token="secret", state=state)
    action = (await _cry(hass, home))["actions"][1]["action"]
    update(0.1)
    user = await hass.auth.async_get_user(home.owner)
    with patch.object(user.permissions, "check_entity", return_value=False):
        await _press(hass, action, home.owner)
    assert levels == [0.5]
    action = (await _cry(hass, home))["actions"][1]["action"]
    await _press(hass, action, home.owner)
    assert levels == [0.5, 0.05]
    await home.cam.drain()
    result = music_events(home.cam, "music_command")[-1]
    assert result["command"] == "speaker_volume" and result["volume"] == 5
    assert (await home.cam.cmd(MUSIC, action="stop", **params))["result"]
    assert levels[-1] == 0.1


async def test_music_press_during_two_deliveries(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    home = await _home(hass, hass_ws_client)
    first, second, finish = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def delayed(*_args: object, **_kwargs: object) -> None:
        (second if first.is_set() else first).set()
        await finish.wait()

    home.send.side_effect = delayed
    night = home.monitors.night
    night.start(home.owner)
    delivery = asyncio.create_task(_cry(hass, home))
    await asyncio.wait_for(first.wait(), 3)
    action = home.send.await_args.kwargs["data"]["actions"][1]["action"]
    event = Event(
        "mobile_app_notification_action",
        {"action": action},
        context=Context(user_id=home.owner),
    )
    press = asyncio.create_task(home.monitors.push_action(event))
    try:
        await asyncio.sleep(0)
        assert not press.done()
        assert night.end(home.owner, admin=False)
        await asyncio.wait_for(second.wait(), 3)
    finally:
        finish.set()
        await asyncio.wait_for(asyncio.gather(delivery, press), 3)
    await home.cam.drain()
    assert len(music_events(home.cam, "music_command")) == 1
