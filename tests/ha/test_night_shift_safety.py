"""The night shift never leaves an alarm without anybody waking up."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_babyphone import command
from test_night_shift import (
    DAD,
    GRACE_S,
    MOM,
    STORE_KEY,
    Shift,
    _dad_on_duty,
    _home,
    go,
    shift,
    stored,
    tick,
)

from custom_components.chatassistant import babyphone, night_shift
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.exceptions import HomeAssistantError


@pytest.fixture
async def home(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> Shift:
    return await _home(hass, hass_ws_client, hass_admin_user, monkeypatch)


async def _down(*_args: Any) -> None:
    raise HomeAssistantError("test")


async def test_only_recipients_confirm(
    home: Shift, hass_read_only_user: Any, hass_read_only_access_token: str
) -> None:
    """An account in the area but not among the recipients cannot confirm."""
    await _dad_on_duty(home)
    await home.manager.access.async_update({hass_read_only_user.id: ["babyphone"]})
    await home.cry()
    [alarm] = (await shift(home, "status"))["alarms"]
    client = await home.client(access_token=hass_read_only_access_token)
    for action, extra in (
        ("status", {}),
        ("go", {"source": alarm["source"], "alarm": alarm["id"]}),
    ):
        await client.send_json_auto_id(
            {"type": "chatassistant/night_shift", "action": action, **extra}
        )
        result = (await client.receive_json())["result"]
        assert result["waiting"] == 0 and result["alarms"] == []
        assert not result.get("confirmed")
    assert home.monitors.night.waiting("cam")
    await tick(home, GRACE_S + 5)
    assert MOM in home.got()


async def test_confirming_clears_only_that_alarm(home: Shift) -> None:
    from test_babyphone_server import HIT, REGISTER, UP, Card, send

    await _dad_on_duty(home)
    app = Card(await home.client(), "")
    assert await send(app, {**REGISTER, "phones": [DAD, MOM]})
    assert await send(app, UP)
    await home.cry()
    assert await send(app, HIT)
    assert (await shift(home, "status"))["waiting"] == 2
    assert (await go(home))["waiting"] == 1
    await tick(home, GRACE_S + 5)
    assert MOM in home.got()
    await app.ws.close()


async def test_alarm_kept_when_every_route_fails(home: Shift) -> None:
    await _dad_on_duty(home)
    home.manager.unregister_station("viewer")
    home.refuse.update([MOM, DAD, "send_message"])
    with patch.object(babyphone, "async_announce", _down):
        await home.cry()
    assert not home.calls and home.monitors.night.waiting("cam")
    home.refuse.clear()
    await tick(home, 30)
    assert MOM in home.got() and not home.monitors.night.waiting("cam")


async def test_failed_duty_push_escalates_and_stays(home: Shift) -> None:
    """While the fallback is on its way, the alarm still waits."""
    await _dad_on_duty(home)
    home.refuse.add(DAD)
    home.slow.add(MOM)
    session = home.monitors.sessions["cam"]
    task = home.hass.async_create_task(
        home.monitors.alert("cam", session, "yamnet", "baby")
    )
    await asyncio.wait_for(home.waiting_push.wait(), 3)
    assert home.monitors.night.waiting("cam")
    home.gate.set()
    await task
    await home.hass.async_block_till_done()
    assert MOM in home.got() and not home.monitors.night.waiting("cam")


async def test_deadline_during_unload(home: Shift) -> None:
    """The monitor is gone already, the alarm is not."""
    await shift(home, "start")
    await home.cry()
    monitors = home.monitors
    stopped, done = asyncio.Event(), asyncio.Event()

    async def slow() -> None:
        stopped.set()
        await done.wait()

    with patch.object(monitors, "stop_music", slow):
        unload = asyncio.create_task(
            home.hass.config_entries.async_unload(home.entry.entry_id)
        )
        await asyncio.wait_for(stopped.wait(), 2)
        home.now += timedelta(seconds=GRACE_S + 5)
        async_fire_time_changed(home.hass, home.now)
        for _ in range(10):
            await asyncio.sleep(0)
        done.set()
        assert await unload
    assert monitors.night.waiting("cam")
    assert await home.hass.config_entries.async_setup(home.entry.entry_id)
    await tick(home, 1)
    assert DAD in home.got(alarms=True)


async def test_recovery_read_error_then_later_read(
    home: Shift, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _dad_on_duty(home)
    await home.cry()
    await tick(home, GRACE_S - 5)
    monitors = home.monitors
    load = monitors.recovery.async_load

    async def fail() -> None:
        raise OSError("test")

    monkeypatch.setattr(monitors.recovery, "async_load", fail)
    assert await home.hass.config_entries.async_reload(home.entry.entry_id)
    await home.hass.async_block_till_done()
    await tick(home, 10)
    assert monitors.night.waiting("cam")
    monkeypatch.setattr(monitors.recovery, "async_load", load)
    await monitors._read_again()
    assert monitors._current("cam")
    for pause in night_shift.RETRY_S[:2]:
        await tick(home, pause + 10)
    assert MOM in home.got(alarms=True)
    assert not monitors.night.waiting("cam")


async def test_nothing_sent_before_home_assistant_started(
    home: Shift, hass_storage: dict[str, Any]
) -> None:
    await shift(home, "start")
    await home.cry()
    home.manager.unregister_station("viewer")
    home.refuse.update([MOM, DAD, "send_message"])
    with patch.object(babyphone, "async_announce", _down):
        await home.restart()
        await tick(home, GRACE_S + 5)
        assert home.hass.state is CoreState.starting
        assert home.monitors.night.waiting("cam") and not home.echoes
    home.refuse.clear()
    await home.started()
    await tick(home, 1)
    assert DAD in home.got(alarms=True) and not stored(hass_storage)


async def test_interrupted_load_reads_again(
    home: Shift, hass_storage: dict[str, Any]
) -> None:
    await shift(home, "start")
    await home.cry()
    hass = home.hass
    assert await hass.config_entries.async_unload(home.entry.entry_id)
    manager = hass.data["chatassistant"]["session_manager"]
    manager.babyphones = monitors = babyphone.Babyphones(manager)
    entered = asyncio.Event()

    async def hanging() -> None:
        entered.set()
        await asyncio.Event().wait()

    with patch.object(monitors.night._store, "async_load", hanging):
        assert await hass.config_entries.async_setup(home.entry.entry_id)
        await asyncio.wait_for(entered.wait(), 2)
        assert await hass.config_entries.async_unload(home.entry.entry_id)
    assert stored(hass_storage)
    assert await hass.config_entries.async_setup(home.entry.entry_id)
    await tick(home, GRACE_S + 5)
    assert not monitors.night.lost
    assert DAD in home.got(alarms=True) and not stored(hass_storage)


async def test_read_failure_keeps_the_saved_alarm(
    home: Shift, hass_storage: dict[str, Any]
) -> None:
    await shift(home, "start")
    await home.cry()
    hass = home.hass
    assert await hass.config_entries.async_unload(home.entry.entry_id)
    manager = hass.data["chatassistant"]["session_manager"]
    manager.babyphones = monitors = babyphone.Babyphones(manager)
    with patch.object(monitors.night._store, "async_load", side_effect=OSError("test")):
        assert await hass.config_entries.async_setup(home.entry.entry_id)
        await hass.async_block_till_done()
        # A new shift while unread does not overwrite the saved alarm
        monitors.night.start("dad-user")
        await tick(home, 15)
        assert stored(hass_storage)
    await tick(home, night_shift.LOAD_RETRY_S + 5)
    await tick(home, GRACE_S)
    assert DAD in home.got(alarms=True) and not stored(hass_storage)


async def test_restarted_station_keeps_its_recipients(home: Shift) -> None:
    """An old alarm goes to the people of its own session."""
    await shift(home, "start")
    await home.cry()
    assert await command(home.cam, "stop", token=home.token)
    home.hass.services.async_register("notify", "mobile_app_other", home.phone)
    await home.hass.services.async_call(
        "chatassistant",
        "babyphone",
        {
            "station_id": "cam",
            "active": True,
            "phones": ["mobile_app_other"],
            "detect": ["dog"],
        },
        blocking=True,
    )
    session = home.monitors.sessions["cam"]
    assert session.token != home.token
    assert await command(home.cam, "ready", token=session.token)
    await tick(home, GRACE_S + 5)
    assert DAD in home.got(alarms=True)
    assert "mobile_app_other" not in home.got()
    assert not home.monitors._parting


async def test_stronger_alarm_wins(home: Shift) -> None:
    night = home.monitors.night
    night.start("someone")
    first = night.hold("cam", "b", "frigate", {"someone"})
    assert night.hold("cam", "b", "yamnet", {"other"}) == first
    assert night.hold("cam", "b", "frigate", {"someone"}) == first
    entry = night._pending[first]
    assert entry["trigger"] == "yamnet" and set(entry["users"]) == {
        "someone",
        "other",
    }
    night.end("someone", admin=True)


async def test_automatic_resume_does_not_extend(home: Shift) -> None:
    await shift(home, "start")
    await home.cry()
    assert await command(home.viewer, "resume", source="cam", token=home.token)
    await tick(home, GRACE_S + 5)
    assert DAD in home.got()


async def test_new_alarm_during_escalation_waits_itself(home: Shift) -> None:
    await _dad_on_duty(home)
    await home.cry()
    home.slow.add(MOM)
    home.now += timedelta(seconds=GRACE_S + 5)
    async_fire_time_changed(home.hass, home.now)
    await asyncio.wait_for(home.waiting_push.wait(), 3)
    session = home.monitors.sessions["cam"]
    session.cooldowns.clear()
    await home.monitors.alert("cam", session, "yamnet", "baby")
    home.gate.set()
    await home.hass.async_block_till_done()
    assert home.monitors.night.waiting("cam")
    home.slow.clear()
    await tick(home, GRACE_S + 5)
    assert home.got(alarms=True).count(MOM) == 2
    assert not home.monitors.night.waiting("cam")


async def test_ending_during_escalation_sends_once(home: Shift) -> None:
    await _dad_on_duty(home)
    await home.cry()
    home.slow.add(MOM)
    home.now += timedelta(seconds=GRACE_S + 5)
    async_fire_time_changed(home.hass, home.now)
    await asyncio.wait_for(home.waiting_push.wait(), 2)
    assert home.monitors.night.end("dad-user", admin=False)
    home.gate.set()
    await home.hass.async_block_till_done()
    assert home.got().count(MOM) == 1 and len(home.echoes) == 1


async def test_unload_waits_for_escalation(home: Shift) -> None:
    await shift(home, "start")
    await home.cry()
    home.slow.add(DAD)
    home.now += timedelta(seconds=GRACE_S + 5)
    async_fire_time_changed(home.hass, home.now)
    await asyncio.wait_for(home.waiting_push.wait(), 2)
    monitors = home.monitors
    home.hass.loop.call_later(0.2, home.gate.set)
    assert await home.hass.config_entries.async_unload(home.entry.entry_id)
    assert home.got(alarms=True).count(DAD) == 1
    assert not monitors.night.waiting("cam")
    assert await home.hass.config_entries.async_setup(home.entry.entry_id)
    await tick(home, GRACE_S + 5)
    assert home.got(alarms=True).count(DAD) == 1


async def test_shared_phone_name_is_not_the_duty_phone(home: Shift) -> None:
    from custom_components.chatassistant.push import phone_targets

    await _dad_on_duty(home)
    entries = [
        SimpleNamespace(data={"device_name": "mom", "user_id": user})
        for user in (home.mom, "dad-user")
    ]
    original = home.hass.config_entries.async_entries

    def entries_of(domain: str | None = None, *args: Any, **kwargs: Any) -> Any:
        return entries if domain == "mobile_app" else original(domain, *args, **kwargs)

    with (
        patch.object(home.hass.config_entries, "async_entries", entries_of),
        patch.object(babyphone, "phone_targets", phone_targets),
    ):
        assert "dad-user" not in home.monitors._phone_owners().values()
        await home.cry()
    assert MOM in home.got() and not home.monitors.night.waiting("cam")


async def test_detached_server_session_escalates(
    home: Shift, hass_admin_user: Any
) -> None:
    from test_babyphone_server import HIT, REGISTER, SOURCE, UP, Card, send

    await _dad_on_duty(home)
    hass_admin_user.name = "Viewer Example"
    app = Card(await home.client(), "")
    assert await send(
        app, {**REGISTER, "targets": [{"name": "Viewer Example"}], "phones": [DAD]}
    )
    assert await send(app, UP)
    assert await send(app, HIT)
    assert (await home.alerts())[-1]["held"]
    await app.ws.close()
    await home.hass.async_block_till_done()
    assert SOURCE in home.monitors._detached
    await tick(home, GRACE_S + 5)
    assert len(await home.alerts()) == 2
    assert not home.monitors.night.waiting(SOURCE)


async def test_storage_is_keyed_by_alarm(
    home: Shift, hass_storage: dict[str, Any]
) -> None:
    await shift(home, "start")
    await home.cry()
    await tick(home, 1)
    [alarm] = hass_storage[STORE_KEY]["data"]["pending"]
    assert len(alarm) == 32


async def test_status_tells_confirmed_from_sent(home: Shift) -> None:
    """A silent card closes only for an alarm that somebody confirmed."""
    await _dad_on_duty(home)
    await home.cry()
    [alarm] = (await shift(home, "status"))["alarms"]
    assert (await go(home))["settled"] == [alarm["id"]]
    await home.cry()
    [other] = (await shift(home, "status"))["alarms"]
    await tick(home, GRACE_S + 5)
    status = await shift(home, "status")
    assert status["settled"] == [alarm["id"]] and other["id"] not in status["settled"]
    await tick(home, night_shift.SETTLED_S + 5)
    assert (await shift(home, "status"))["settled"] == []


async def test_selected_phone_keeps_cry_settings(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """The first push and the escalation both use the account's own choices."""
    from test_babyphone_push import ARGS, _cry, _home as phone_home

    parent = await phone_home(hass, hass_ws_client)
    assert await command(
        parent.viewer, "watch", critical=True, critical_volume=0.4, **ARGS
    )
    night = parent.monitors.night
    night.start(parent.owner)
    first = await _cry(hass, parent)
    assert first["push"]["sound"]["volume"] == 0.4
    assert first["actions"][0]["uri"] == first["url"]
    assert night.waiting("cam") and parent.send.await_count == 1
    assert await command(parent.viewer, "watch", critical=False, **ARGS)
    assert night.end(parent.owner, admin=False)
    await hass.async_block_till_done()
    assert not night.waiting("cam") and parent.send.await_count == 2
    second = parent.send.await_args.kwargs["data"]
    assert second["push"] == {"interruption-level": "time-sensitive"}
    assert second["actions"][1] == first["actions"][1]


async def test_reused_token_cannot_redirect_alarm(home: Shift) -> None:
    """A token supplied by a card may be reused for a different session."""
    await shift(home, "start")
    await home.cry()
    assert await command(home.cam, "stop", token=home.token)
    assert await command(home.cam, "start", token=home.token, targets=["viewer"])
    assert await command(home.cam, "ready", token=home.token)
    await tick(home, GRACE_S + 5)
    assert DAD in home.got(alarms=True)
    assert not home.monitors.night.waiting("cam")
    assert not home.monitors._parting


async def test_restricted_account_cannot_take_shift(
    home: Shift, hass_read_only_user: Any, hass_read_only_access_token: str
) -> None:
    await home.manager.access.async_update({hass_read_only_user.id: ["chat"]})
    client = await home.client(access_token=hass_read_only_access_token)
    for action in ("start", "status"):
        await client.send_json_auto_id(
            {"type": "chatassistant/night_shift", "action": action}
        )
        assert not (await client.receive_json())["success"]
    assert home.monitors.night.on_duty() is None


async def test_no_echo_service_retries_without_ringing_again(home: Shift) -> None:
    """An Echo count of zero leaves the external delivery pending."""
    from custom_components.chatassistant.announce import async_announce

    await _dad_on_duty(home)
    home.refuse.update([MOM, DAD, "send_message"])
    with patch.object(babyphone, "async_announce", async_announce):
        await home.cry()
        assert home.monitors.night.waiting("cam")
        await tick(home, 20)
        await tick(home, 35)
        assert not home.calls
        assert home.monitors.night.waiting("cam")
        home.refuse.clear()
        await tick(home, 65)
    assert MOM in home.got() and not home.monitors.night.waiting("cam")
    assert len([a for a in await home.alerts() if a.get("escalated")]) == 1


async def test_camera_permission_checked_on_status_and_go(
    home: Shift, hass_admin_user: Any
) -> None:
    from test_babyphone_server import HIT, REGISTER, SOURCE, UP, Card, send

    await _dad_on_duty(home)
    app = Card(await home.client(), "")
    target = {"station_id": "viewer", "user_id": home.mom}
    config = {
        **REGISTER,
        "targets": [target],
        "camera": "camera.test",
        "phones": [DAD, MOM],
    }
    assert await send(app, config)
    assert await send(app, UP)
    assert await send(app, HIT)
    [alarm] = (await shift(home, "status"))["alarms"]
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert not (await shift(home, "status"))["alarms"]
        result = await shift(home, "go", source=SOURCE, alarm=alarm["id"])
        assert not result["confirmed"] and not result["waiting"]
        await tick(home, GRACE_S + 5)
    assert MOM in home.got()
    await app.ws.close()


async def test_confirmed_id_hidden_after_camera_access_lost(
    home: Shift, hass_admin_user: Any
) -> None:
    from test_babyphone_server import HIT, REGISTER, UP, Card, send

    await _dad_on_duty(home)
    app = Card(await home.client(), "")
    config = {**REGISTER, "camera": "camera.test", "phones": [DAD, MOM]}
    assert await send(app, config)
    assert await send(app, UP)
    assert await send(app, HIT)
    result = await go(home)
    assert result["confirmed"] and result["settled"]
    with patch.object(hass_admin_user.permissions, "check_entity", return_value=False):
        assert not (await shift(home, "status"))["settled"]
    await app.ws.close()


@pytest.mark.parametrize("restart", [False, True])
async def test_server_change_keeps_old_routes(home: Shift, restart: bool) -> None:
    from test_babyphone_server import HIT, REGISTER, SOURCE, UP, Card, send

    await _dad_on_duty(home)
    app = Card(await home.client(), "")
    assert await send(app, {**REGISTER, "phones": [DAD, MOM]})
    assert await send(app, UP)
    assert await send(app, HIT)
    await app.ws.close()
    await home.hass.async_block_till_done()
    assert SOURCE in home.monitors._detached
    home.hass.services.async_register("notify", "mobile_app_other", home.phone)
    other = Card(await home.client(), "")
    assert await send(other, {**REGISTER, "phones": ["mobile_app_other"]})
    assert await send(other, UP)
    if restart:
        await other.ws.close()
        await home.restart()
        await home.started()
    await tick(home, GRACE_S + 5)
    assert MOM in home.got(alarms=True)
    assert "mobile_app_other" not in home.got(alarms=True)
    assert not home.monitors.night.waiting(SOURCE)
    if not restart:
        await other.ws.close()


async def test_stopped_monitor_survives_restart(
    home: Shift, hass_storage: dict[str, Any]
) -> None:
    await shift(home, "start")
    await home.cry()
    assert await command(home.cam, "stop", token=home.token)
    await home.restart()
    await home.started()
    assert home.monitors._current("cam") is None
    [alarm] = stored(hass_storage)
    assert home.token not in str(alarm)
    assert (await shift(home, "status"))["waiting"] == 1
    await tick(home, GRACE_S + 5)
    assert DAD in home.got(alarms=True) and "watch" in home.got(alarms=True)
    forwarded = next(call for call in home.calls if call.service == DAD)
    assert "url" not in forwarded.data["data"]
    assert not home.monitors.night.waiting("cam")
    assert not home.monitors._parting
    assert not stored(hass_storage)


async def test_restore_cannot_restart_deadlines_during_unload(home: Shift) -> None:
    await shift(home, "start")
    await home.cry()
    hass = home.hass
    assert await hass.config_entries.async_unload(home.entry.entry_id)
    manager = hass.data["chatassistant"]["session_manager"]
    manager.babyphones = monitors = babyphone.Babyphones(manager)
    read, resume, stopped, finish = (asyncio.Event() for _ in range(4))
    load = monitors.recovery.async_load

    async def delayed() -> object:
        read.set()
        await resume.wait()
        return await load()

    async def slow() -> None:
        stopped.set()
        await finish.wait()

    with (
        patch.object(monitors.recovery, "async_load", delayed),
        patch.object(monitors, "stop_music", slow),
    ):
        assert await hass.config_entries.async_setup(home.entry.entry_id)
        await asyncio.wait_for(read.wait(), 3)
        unload = asyncio.create_task(
            hass.config_entries.async_unload(home.entry.entry_id)
        )
        try:
            await asyncio.wait_for(stopped.wait(), 3)
            resume.set()
            assert monitors._restoring
            await asyncio.wait_for(monitors._restoring, 3)
            assert not monitors.night._running and not monitors.night._timers
        finally:
            finish.set()
            assert await unload
    assert await hass.config_entries.async_setup(home.entry.entry_id)
    await tick(home, GRACE_S + 5)
    assert home.got(alarms=True).count(DAD) == 1


async def test_confirm_during_link_lookup(home: Shift) -> None:
    await _dad_on_duty(home)
    await home.cry()
    entered, finish = asyncio.Event(), asyncio.Event()

    async def delayed(_session: babyphone.Monitor) -> str:
        entered.set()
        await finish.wait()
        return "/test"

    with patch.object(home.monitors, "_link", delayed):
        assert home.monitors.night.end("dad-user", admin=False)
        try:
            await asyncio.wait_for(entered.wait(), 3)
            assert (await go(home))["confirmed"]
        finally:
            finish.set()
        await home.hass.async_block_till_done()
    assert home.got() == [DAD] and not home.echoes
    assert len(await home.alerts()) == 1


async def test_stale_retry_after_restart_never_sends(home: Shift) -> None:
    await _dad_on_duty(home)
    home.refuse.update([MOM, DAD, "send_message"])
    with patch.object(babyphone, "async_announce", _down):
        await home.cry()
        assert home.monitors.night.waiting("cam")
        await home.restart()
    home.now += timedelta(days=1)
    home.refuse.clear()
    await home.started()
    await tick(home, 1)
    assert not home.got(alarms=True) and not home.echoes
    assert not home.monitors.night.waiting("cam")


async def test_push_link_extends_once(home: Shift) -> None:
    """The card resolves its push link before resuming the live view."""
    await shift(home, "start")
    await home.cry()
    link = home.calls[0].data["data"]["url"].split("ca_babyphone=")[1]
    for _ in range(2):
        assert await command(home.viewer, "list", link=link) == {"cam": home.token}
        assert await command(home.viewer, "resume", source="cam", token=home.token)
    await tick(home, GRACE_S + 5)
    assert home.got() == [MOM]
    await tick(home, GRACE_S)
    assert DAD in home.got()


async def test_interrupted_link_does_not_extend_next_alarm(home: Shift) -> None:
    await shift(home, "start")
    await home.cry()
    link = home.calls[0].data["data"]["url"].split("ca_babyphone=")[1]
    assert await command(home.viewer, "list", link=link) == {"cam": home.token}
    assert (await go(home))["confirmed"]
    await home.cry()
    assert await command(home.viewer, "resume", source="cam", token=home.token)
    await tick(home, GRACE_S + 5)
    assert DAD in home.got()


async def test_escalation_keeps_rating_for_same_incident(home: Shift) -> None:
    await shift(home, "start")
    await home.cry()
    first = home.calls[0].data["data"]["actions"]
    assert len(first) == 2
    await tick(home, GRACE_S + 5)
    other = next(call for call in home.calls if call.service == DAD)
    assert other.data["data"]["actions"] == first
