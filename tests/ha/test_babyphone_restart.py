"""A baby monitor survives restarts, lost warnings and a late sender."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_babyphone import command
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant import babyphone
from custom_components.chatassistant.session_manager import SessionManager
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util


class Home:
    """One household with a sender, a viewer and one phone."""

    def __init__(self, hass: HomeAssistant, client: Any) -> None:
        self.hass = hass
        self.client = client
        self.pushes: list[ServiceCall] = []
        self.broken = False
        self.now = dt_util.utcnow()

    async def open(self) -> None:
        self.entry = await _setup(self.hass)
        self.hass.services.async_register("notify", "mobile_app_test", self.push)
        await self.connect()
        await self.start()
        assert await command(self.cam, "ready", token=self.token)
        assert await command(self.viewer, "watch", source="cam", token=self.token)
        await self.hass.async_block_till_done()

    async def start(self) -> None:
        await self.hass.services.async_call(
            "chatassistant",
            "babyphone",
            {
                "station_id": "cam",
                "active": True,
                "targets": ["viewer"],
                "phones": ["mobile_app_test"],
            },
            blocking=True,
        )
        self.token = self.monitors.sessions["cam"].token

    async def push(self, call: ServiceCall) -> None:
        if self.broken:
            raise HomeAssistantError("private")
        self.pushes.append(call)

    async def connect(self) -> None:
        self.cam: Card = await _card(self.client, "cam", "Camera")
        self.viewer: Card = await _card(self.client, "viewer", "Viewer")

    @property
    def manager(self) -> SessionManager:
        return self.entry.runtime_data.session_manager

    @property
    def monitors(self) -> babyphone.Babyphones:
        return self.manager.babyphones

    @property
    def urgent(self) -> list[bool]:
        """True for each outage warning, False for each all-clear."""
        return ["channel" in c.data["data"] for c in self.pushes]

    async def later(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)
        async_fire_time_changed(self.hass, self.now)
        await self.hass.async_block_till_done()

    async def restart(self, state: CoreState = CoreState.starting) -> None:
        """Come back with empty memory, like a new Home Assistant process."""
        await self.hass.async_block_till_done()
        assert await self.hass.config_entries.async_unload(self.entry.entry_id)
        self.manager_after = self.hass.data["chatassistant"]["session_manager"]
        for station in ("cam", "viewer"):
            self.manager_after.unregister_station(station)
        self.manager_after.babyphones = babyphone.Babyphones(self.manager_after)
        self.hass.set_state(state)
        assert await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.hass.async_block_till_done()

    async def started(self) -> None:
        self.hass.set_state(CoreState.running)
        self.hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
        await self.hass.async_block_till_done()

    async def resume(self) -> None:
        assert await command(self.cam, "resume", token=self.token)
        assert await command(self.cam, "ready", token=self.token)
        await self.hass.async_block_till_done()


@pytest.fixture
async def home(hass: HomeAssistant, hass_ws_client: Any) -> Home:
    result = Home(hass, hass_ws_client)
    await result.open()
    return result


async def _end(home: Home) -> None:
    assert await command(home.cam, "stop", token=home.token)
    await home.hass.async_block_till_done()
    assert not await home.monitors.recovery.async_load()


async def test_slow_start(home: Home) -> None:
    """No deadline runs before HA has started, then both are longer."""
    await home.restart()
    session = home.monitors.sessions["cam"]
    await home.later(600)
    assert not session.pending and not session.outage and not home.pushes
    await home.started()
    loop = home.hass.loop
    assert session.pending.when() - loop.time() == pytest.approx(300, abs=2)
    assert session.outage.when() - loop.time() == pytest.approx(90, abs=2)
    await home.connect()
    await home.resume()
    assert session.ready and not home.pushes
    await _end(home)


async def test_sender_returns_while_starting(home: Home) -> None:
    await home.restart()
    await home.connect()
    await home.resume()
    await home.started()
    session = home.monitors.sessions["cam"]
    assert session.ready and not session.pending and not session.outage
    await _end(home)


async def test_entry_reload_keeps_the_short_deadline(home: Home) -> None:
    await home.restart(CoreState.running)
    session = home.monitors.sessions["cam"]
    loop = home.hass.loop
    assert session.pending.when() - loop.time() == pytest.approx(120, abs=2)
    assert session.outage.when() - loop.time() == pytest.approx(30, abs=2)
    await home.connect()
    await home.resume()
    await _end(home)


async def test_unload_before_started(home: Home) -> None:
    await home.restart()
    monitors = home.monitors
    assert await home.hass.config_entries.async_unload(home.entry.entry_id)
    await home.started()
    assert not monitors.sessions and not home.pushes


async def test_early_resume_waits_for_the_session(home: Home) -> None:
    """A card that is faster than the entry setup must not lose its session."""
    reached, gate = asyncio.Event(), asyncio.Event()
    setup = SessionManager.async_setup_presence

    async def slow(manager: SessionManager) -> None:
        reached.set()
        await gate.wait()
        await setup(manager)

    async def reload(check: Callable[[], Any]) -> Any:
        reached.clear()
        gate.clear()
        assert await home.hass.config_entries.async_unload(home.entry.entry_id)
        with patch.object(SessionManager, "async_setup_presence", slow):
            task = home.hass.async_create_task(
                home.hass.config_entries.async_setup(home.entry.entry_id)
            )
            await reached.wait()
            result = await check()
            gate.set()
            assert await task
        return result

    async def early() -> Any:
        return await home.cam.cmd(
            "chatassistant/babyphone",
            station_id="cam",
            action="resume",
            token=home.token,
        )

    async def opened() -> Any:
        home.hass.loop.call_later(0.1, gate.set)
        return await early()

    # An error lets the card try again. Only a plain "no" ends its session.
    with patch.object(babyphone, "RESTORE_TIMEOUT", 0):
        assert not (await reload(early))["success"]
    answer = await reload(opened)
    assert answer["success"] and answer["result"] is True
    assert await command(home.cam, "ready", token=home.token)
    await _end(home)


async def test_shutdown_does_not_use_up_the_warning(
    home: Home, caplog: pytest.LogCaptureFixture
) -> None:
    home.manager.unregister_station("cam")
    home.hass.set_state(CoreState.stopping)
    home.broken = True
    await home.later(31)
    await home.later(121)
    assert "alert failed" not in caplog.text
    session = home.monitors.sessions["cam"]
    assert not session.warned
    home.hass.set_state(CoreState.running)
    await home.restart()
    home.broken = False
    await home.started()
    await home.later(91)
    assert home.urgent == [True]
    await home.later(301)
    assert home.urgent == [True] and not home.monitors.sessions
    await home.connect()
    await home.resume()
    assert home.urgent == [True, False]
    await _end(home)


async def test_failed_warning_is_repeated_once_delivered(home: Home) -> None:
    home.manager.unregister_station("cam")
    home.broken = True
    session = home.monitors.sessions["cam"]
    await home.later(31)
    assert not session.warned and session.outage
    home.broken = False
    await home.later(31)
    assert home.urgent == [True] and session.warned
    for _ in range(3):
        await home.later(1000)
    assert home.urgent == [True]
    home.cam = await _card(home.client, "cam", "Camera")
    await home.resume()
    assert home.urgent == [True, False]
    await _end(home)


async def test_no_all_clear_without_a_warning(home: Home) -> None:
    home.manager.unregister_station("cam")
    home.broken = True
    await home.later(31)
    home.broken = False
    home.cam = await _card(home.client, "cam", "Camera")
    await home.resume()
    await home.later(1000)
    assert not home.pushes
    # The same holds for a new monitor after one that could not warn anybody.
    home.broken = True
    assert await command(home.cam, "stop", token=home.token, failed=True)
    await home.hass.async_block_till_done()
    home.broken = False
    await home.start()
    assert await command(home.cam, "ready", token=home.token)
    await home.later(1000)
    assert not home.pushes
    await _end(home)


async def test_retries_end(home: Home) -> None:
    home.manager.unregister_station("cam")
    home.broken = True
    with patch.object(
        home.monitors, "_send_warning", wraps=home.monitors._send_warning
    ) as send:
        for _ in range(20):
            await home.later(1000)
    assert 5 < send.call_count < 10
    assert not home.monitors._lapsed["cam"].outage


@pytest.mark.parametrize("ending", ["back", "stopped"])
async def test_warning_in_flight(home: Home, ending: str) -> None:
    """A slow push service neither doubles a warning nor hides the all-clear."""
    gate = asyncio.Event()
    received = home.pushes

    async def slow(call: ServiceCall) -> None:
        await gate.wait()
        received.append(call)

    home.hass.services.async_register("notify", "mobile_app_test", slow)
    home.manager.unregister_station("cam")
    session = home.monitors.sessions["cam"]
    async_fire_time_changed(home.hass, dt_util.utcnow() + timedelta(seconds=31))
    await asyncio.sleep(0)
    home.monitors._warn("cam", session)
    home.cam = await _card(home.client, "cam", "Camera")
    if ending == "back":
        assert await command(home.cam, "resume", token=home.token)
        assert await command(home.cam, "ready", token=home.token)
    else:
        assert await command(home.cam, "stop", token=home.token)
    gate.set()
    await home.hass.async_block_till_done()
    # A stop on purpose lifts the warning as well, with its own text.
    assert home.urgent == [True, False]
    if ending == "back":
        await _end(home)
    assert not home.monitors._failed


@pytest.mark.parametrize("ending", ["stopped", "new", "expired", "failed"])
async def test_warning_fails_after_the_end(home: Home, ending: str) -> None:
    """Only a failure repeats a lost warning, never a monitor ended on purpose."""
    gate = asyncio.Event()
    attempts = 0

    async def slow(call: ServiceCall) -> None:
        nonlocal attempts
        attempts += 1
        await gate.wait()
        raise HomeAssistantError("private")

    home.hass.services.async_register("notify", "mobile_app_test", slow)
    monitors = home.monitors
    monitors.disconnect("cam")
    session = monitors.sessions["cam"]
    monitors.stop("cam", True)
    while not attempts:
        await asyncio.sleep(0)
    assert session.warning and monitors._lapsed["cam"] is session
    if ending == "new":
        await home.start()
        assert await command(home.cam, "ready", token=home.token)
        assert await command(home.cam, "stop", token=home.token)
    elif ending == "expired":
        session.expires = 1
        monitors._prune_lapsed()
    else:
        assert await command(
            home.cam, "stop", token=home.token, failed=ending == "failed"
        )
    gate.set()
    await home.hass.async_block_till_done()
    home.hass.services.async_register("notify", "mobile_app_test", home.push)
    await home.later(1000)
    assert attempts == 1
    assert home.urgent == ([True] if ending == "failed" else [])
    assert not monitors.sessions and not monitors._lapsed


@pytest.mark.parametrize("failed", [True, False])
async def test_pending_repeat_after_the_end(home: Home, failed: bool) -> None:
    home.broken = True
    home.monitors.disconnect("cam")
    home.monitors.stop("cam", True)
    await home.hass.async_block_till_done()
    assert home.monitors._lapsed["cam"].outage
    assert await command(home.cam, "stop", token=home.token, failed=failed)
    home.broken = False
    await home.later(1000)
    assert home.urgent == ([True] if failed else [])


async def test_late_sender(home: Home) -> None:
    """The same tab and account may continue after the deadline, others not."""
    home.manager.unregister_station("cam")
    await home.later(31)
    await home.later(121)
    assert not home.monitors.sessions and home.urgent == [True]
    await home.viewer.drain()
    last = home.viewer.of("babyphone")[-1]
    assert last["action"] == "stop" and last["failed"]
    # Still true after another restart.
    await home.restart(CoreState.running)
    await home.connect()
    assert not home.monitors.sessions
    assert not await command(home.cam, "resume", token="other")
    assert not await command(home.cam, "resume", token=home.token, probe=True)
    assert not await command(home.cam, "ready", token=home.token)
    args = {"source": "cam", "token": home.token}
    assert await command(home.viewer, "resume", **args) == "offline"
    assert not await command(home.viewer, "watch", **args)
    with patch.object(home.manager.get_station("cam"), "user_id", "other"):
        assert not await command(home.cam, "resume", token=home.token)
    assert not home.monitors.sessions
    assert await command(home.cam, "resume", token=home.token)
    # The browser prompt stays open: it lapses again, without a second warning.
    await home.later(121)
    assert not home.monitors.sessions and home.urgent == [True]
    assert await command(home.cam, "ready", token=home.token)
    await home.hass.async_block_till_done()
    assert home.urgent == [True, False]
    with patch.object(home.manager.get_station("viewer"), "user_id", "other"):
        assert not await command(home.viewer, "resume", **args)
    await home.viewer.drain()
    assert home.viewer.of("babyphone")[-1]["action"] == "online"
    assert await command(home.viewer, "resume", **args)
    days = home.monitors.stats.days(None, ())
    assert sum(c["failures"] for d in days.values() for c in d.values()) == 1
    await _end(home)


async def test_lost_connection_ends_a_late_resume(home: Home) -> None:
    home.manager.unregister_station("cam")
    await home.later(121)
    home.cam = await _card(home.client, "cam", "Camera")
    assert await command(home.cam, "resume", token=home.token)
    await home.later(121)
    home.monitors.disconnect("cam")
    assert not await command(home.cam, "ready", token=home.token)
    await home.resume()
    await _end(home)


@pytest.mark.parametrize("how", ["sender", "service", "new", "expired"])
async def test_stopped_never_returns(home: Home, how: str) -> None:
    home.manager.unregister_station("cam")
    await home.later(31)
    await home.later(121)
    home.cam = await _card(home.client, "cam", "Camera")
    session = home.monitors._lapsed["cam"]
    if how == "sender":
        assert await command(home.cam, "stop", token=home.token)
    elif how == "service":
        await home.hass.services.async_call(
            "chatassistant",
            "babyphone",
            {"station_id": "cam", "active": False},
            blocking=True,
        )
    elif how == "new":
        old = home.token
        await home.start()
        assert not await command(home.cam, "resume", token=old)
        assert await command(home.cam, "ready", token=home.token)
        await home.hass.async_block_till_done()
        assert home.urgent == [True, False]
        assert await command(home.cam, "stop", token=home.token)
    else:
        session.expires = 1
        home.monitors._prune_stats(dt_util.utcnow())
    await home.hass.async_block_till_done()
    assert not home.monitors._lapsed
    assert not await command(home.cam, "resume", token=home.token)
    assert not (await home.monitors.recovery.async_load() or {}).get("sessions")
    await home.restart()
    await home.started()
    await home.connect()
    assert not await command(home.cam, "resume", token=home.token)


async def test_warning_goes_to_the_running_monitor(home: Home) -> None:
    """A new monitor started during a slow push owns the later all-clear."""
    monitors = home.monitors
    old = monitors.sessions["cam"]
    assert await command(home.cam, "stop", token=home.token)
    old.down = True
    assert await command(home.cam, "start", token="next", targets=["viewer"])
    new = monitors.sessions["cam"]
    monitors._warn("cam", old)
    assert not old.warning
    monitors._warning_done("cam", old, True)
    assert new.warned
    assert await command(home.cam, "ready", token="next")
    home.token = "next"
    assert not new.warned
    await _end(home)


@pytest.mark.parametrize("window", ["unloaded", "restoring"])
@pytest.mark.parametrize("broken", [True, False])
async def test_warning_answered_during_reload(
    home: Home, broken: bool, window: str
) -> None:
    """A late answer neither loses the saved monitor nor repeats the warning."""
    gate = asyncio.Event()
    answered = asyncio.Event()
    attempts = 0

    async def slow(call: ServiceCall) -> None:
        nonlocal attempts
        attempts += 1
        await gate.wait()
        if broken:
            raise HomeAssistantError("private")
        home.pushes.append(call)

    home.hass.services.async_register("notify", "mobile_app_test", slow)
    monitors = home.monitors
    done = monitors._warning_done
    load = monitors._load_choices

    def finished(*args: Any) -> None:
        done(*args)
        answered.set()

    async def loading() -> None:
        await load()
        if window == "restoring":
            gate.set()
            await answered.wait()

    monitors._warning_done = finished  # type: ignore[method-assign]
    monitors._load_choices = loading  # type: ignore[method-assign]
    monitors._warn("cam", monitors.sessions["cam"])
    async with asyncio.timeout(5):
        while not attempts:
            await asyncio.sleep(0)
    entry = home.entry.entry_id
    assert await home.hass.config_entries.async_unload(entry)
    if window == "unloaded":
        gate.set()
        await home.hass.async_block_till_done()
    assert await home.hass.config_entries.async_setup(entry)
    await home.hass.async_block_till_done()
    assert answered.is_set()
    session = monitors.sessions["cam"]
    assert session.token == home.token
    assert session.warned is not broken
    assert len(home.pushes) == (0 if broken else 1)
    await home.later(2000)
    assert len(home.pushes) == (0 if broken else 1)
    monitors.stop("cam")
