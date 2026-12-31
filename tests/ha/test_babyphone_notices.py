"""Battery and climate warnings only count once a phone received them."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from test_babyphone import command
from test_babyphone_restart import Home

from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError

WARM = "sensor.warm"
ROOM = {"temperature": WARM, "temperature_max": 22.5}


class Slow:
    """A push service that answers when told, and can refuse."""

    def __init__(self, home: Home) -> None:
        self.home = home
        self.gate = asyncio.Event()
        self.calls: list[str] = []
        self.broken = False
        home.hass.services.async_register("notify", "mobile_app_test", self.push)

    async def push(self, call: ServiceCall) -> None:
        self.calls.append(call.data["message"])
        await self.gate.wait()
        if self.broken:
            raise HomeAssistantError("private")

    async def begun(self) -> None:
        async with asyncio.timeout(5):
            while not self.calls:
                await asyncio.sleep(0)


@pytest.fixture
async def home(hass: HomeAssistant, hass_ws_client: Any) -> Home:
    result = Home(hass, hass_ws_client)
    await result.open()
    return result


async def battery(home: Home, level: int, charging: bool) -> None:
    state = {"level": level, "charging": charging}
    assert await command(home.cam, "battery", token=home.token, battery=state)


async def room(home: Home, value: float | str) -> None:
    home.hass.states.async_set(WARM, str(value), {"unit_of_measurement": "°C"})
    await asyncio.sleep(0)


async def share(home: Home, config: dict[str, Any]) -> None:
    assert await command(home.cam, "room", token=home.token, room=config)


async def issue(home: Home, kind: str, *, bad: bool, step: int = 0) -> None:
    """Raise or end the cause of one of the two warnings."""
    if kind == "battery":
        await battery(home, 60 - step, charging=not bad)
    else:
        await room(home, 24 + step if bad else 22.2)


async def begin(home: Home, kind: str) -> None:
    if kind == "climate":
        await room(home, 20)
        await share(home, ROOM)
    await issue(home, kind, bad=True)


def messages(home: Home) -> list[str]:
    return [call.data["message"] for call in home.pushes]


both = pytest.mark.parametrize("kind", ["battery", "climate"])


@both
async def test_repeated_until_delivered(home: Home, kind: str) -> None:
    """The retry carries the latest value, and one delivery ends it."""
    home.broken = True
    await begin(home, kind)
    await home.hass.async_block_till_done()
    session = home.monitors.sessions["cam"]
    assert not session.battery_warned and not session.climate_warned
    await issue(home, kind, bad=True, step=2)
    home.broken = False
    await home.later(40)
    assert len(messages(home)) == 1
    assert ("58" if kind == "battery" else "26.0") in messages(home)[0]
    assert home.pushes[0].data["title"] == "Camera"
    assert (session.battery_warned, session.climate_warned) == (
        ({"unplugged"}, set()) if kind == "battery" else (set(), {"hot"})
    )
    assert not session.notices
    await issue(home, kind, bad=True, step=3)
    await home.later(2000)
    assert len(home.pushes) == 1


@both
async def test_retries_end(home: Home, kind: str) -> None:
    slow = Slow(home)
    slow.gate.set()
    slow.broken = True
    await begin(home, kind)
    for _ in range(12):
        await home.later(1000)
    assert len(slow.calls) == 7
    # The parents still see it, but the same cause does not start over.
    await issue(home, kind, bad=True, step=1)
    await home.later(1000)
    assert len(slow.calls) == 7
    session = home.monitors.sessions["cam"]
    if kind == "climate":
        assert home.monitors.nursery.view(session)["issues"] == ["hot"]
    assert not session.battery_warned and not session.climate_warned


@both
async def test_recovered_before_the_retry(home: Home, kind: str) -> None:
    home.broken = True
    await begin(home, kind)
    await home.hass.async_block_till_done()
    await issue(home, kind, bad=False)
    assert not home.monitors.sessions["cam"].notices
    home.broken = False
    await home.later(2000)
    assert not home.pushes
    # Nobody heard of the first one, so the next is reported at once.
    await issue(home, kind, bad=True)
    await home.hass.async_block_till_done()
    assert len(home.pushes) == 1


@both
@pytest.mark.parametrize("broken", [True, False])
async def test_recovered_in_flight(home: Home, kind: str, broken: bool) -> None:
    slow = Slow(home)
    slow.broken = broken
    await begin(home, kind)
    await slow.begun()
    await issue(home, kind, bad=False)
    slow.gate.set()
    await home.hass.async_block_till_done()
    assert not home.monitors.sessions["cam"].notices
    await home.later(2000)
    assert len(slow.calls) == 1
    # A delivered one still keeps a loose plug or a swaying value quiet.
    await issue(home, kind, bad=True)
    await home.hass.async_block_till_done()
    assert len(slow.calls) == (2 if broken else 1)


async def test_reset_in_flight_warns_again(home: Home) -> None:
    """A late delivery must not hide the next rise past the limit."""
    slow = Slow(home)
    await begin(home, "climate")
    await slow.begun()
    await room(home, 20)
    slow.gate.set()
    await home.hass.async_block_till_done()
    session = home.monitors.sessions["cam"]
    assert not session.climate_warned and not session.notices
    await room(home, 24)
    await home.hass.async_block_till_done()
    assert len(slow.calls) == 2
    assert session.climate_warned == {"hot"}


async def test_reset_and_back_in_flight(home: Home) -> None:
    """Gone and back while the first one travels is a second warning."""
    slow = Slow(home)
    await begin(home, "climate")
    await slow.begun()
    await room(home, 20)
    await room(home, 25)
    slow.gate.set()
    await home.hass.async_block_till_done()
    assert len(slow.calls) == 2 and "25" in slow.calls[1]
    assert home.monitors.sessions["cam"].climate_warned == {"hot"}


async def test_battery_recharged_in_flight(home: Home) -> None:
    """Only the reason that ended is armed again, the other stays reported."""
    slow = Slow(home)
    await battery(home, 19, False)
    await slow.begun()
    await battery(home, 30, False)
    slow.gate.set()
    await home.hass.async_block_till_done()
    session = home.monitors.sessions["cam"]
    assert session.battery_warned == {"unplugged"}
    await battery(home, 19, False)
    await home.hass.async_block_till_done()
    assert len(slow.calls) == 2


@both
async def test_recovered_while_waiting(home: Home, kind: str) -> None:
    """Behind another message, a warning is dropped before it is sent."""
    session = home.monitors.sessions["cam"]
    async with session.notifications:
        await begin(home, kind)
        await asyncio.sleep(0)
        await issue(home, kind, bad=False)
    await home.hass.async_block_till_done()
    await home.later(2000)
    assert not home.pushes and not session.notices


@both
@pytest.mark.parametrize("ending", ["stop", "failed", "expired"])
async def test_stopped(home: Home, kind: str, ending: str) -> None:
    """Neither a push in flight nor a planned retry outlives the monitor."""
    slow = Slow(home)
    slow.broken = True
    await begin(home, kind)
    await slow.begun()
    monitors = home.monitors
    session = monitors.sessions["cam"]
    if ending == "expired":
        session.sleeping = True
    monitors.stop("cam", ending == "expired", failed=ending == "failed")
    slow.gate.set()
    await home.hass.async_block_till_done()
    assert not session.notices
    first = slow.calls[0]
    slow.broken = False
    await home.later(2000)
    assert slow.calls.count(first) == 1


@both
async def test_stopped_before_the_retry(home: Home, kind: str) -> None:
    home.broken = True
    await begin(home, kind)
    await home.hass.async_block_till_done()
    assert await command(home.cam, "stop", token=home.token)
    home.broken = False
    await home.later(2000)
    assert not home.pushes


@both
@pytest.mark.parametrize("state", [CoreState.starting, CoreState.running])
@pytest.mark.parametrize("delivered", [True, False])
async def test_restart(
    home: Home, kind: str, state: CoreState, delivered: bool
) -> None:
    """Only a delivered warning is remembered."""
    home.broken = not delivered
    await begin(home, kind)
    await home.restart(state)
    home.broken = False
    await home.started()
    await home.connect()
    await home.resume()
    if kind == "climate":
        await share(home, ROOM)
    await issue(home, kind, bad=True, step=1)
    await home.hass.async_block_till_done()
    assert len(home.pushes) == 1
    await home.later(2000)
    assert len(home.pushes) == 1


@pytest.mark.parametrize("kind", ["battery", "climate", "outage"])
@pytest.mark.parametrize("broken", [True, False])
async def test_reload_in_flight(home: Home, kind: str, broken: bool) -> None:
    """A late answer neither loses the monitor nor repeats the warning."""
    slow = Slow(home)
    slow.broken = broken
    monitors = home.monitors
    if kind == "outage":
        monitors._warn("cam", monitors.sessions["cam"])
    else:
        await begin(home, kind)
    await slow.begun()
    entry = home.entry.entry_id
    assert await home.hass.config_entries.async_unload(entry)
    assert await home.hass.config_entries.async_setup(entry)
    assert not monitors._restored.is_set()
    slow.gate.set()
    await home.hass.async_block_till_done()
    session = monitors.sessions["cam"]
    assert session.token == home.token
    reported = {
        "battery": session.battery_warned,
        "climate": session.climate_warned,
        "outage": session.warned,
    }[kind]
    assert bool(reported) is not broken
    monitors.stop("cam")


async def test_shutdown_sends_nothing(home: Home) -> None:
    home.hass.set_state(CoreState.stopping)
    await battery(home, 60, False)
    await home.hass.async_block_till_done()
    assert not home.pushes and not home.monitors.sessions["cam"].battery_warned
    home.hass.set_state(CoreState.running)


async def test_low_joins_a_failed_warning(home: Home) -> None:
    """A second reason is worth a new attempt at once, in one message."""
    home.broken = True
    await battery(home, 60, False)
    await home.hass.async_block_till_done()
    home.broken = False
    await battery(home, 19, False)
    await home.hass.async_block_till_done()
    session = home.monitors.sessions["cam"]
    assert len(home.pushes) == 1 and session.battery_warned == {"low", "unplugged"}
    await home.later(2000)
    assert len(home.pushes) == 1


async def test_low_while_unplugged_is_in_flight(home: Home) -> None:
    slow = Slow(home)
    await battery(home, 60, False)
    await slow.begun()
    await battery(home, 19, False)
    slow.gate.set()
    await home.hass.async_block_till_done()
    assert len(slow.calls) == 2 and "19" in slow.calls[1]
    session = home.monitors.sessions["cam"]
    assert session.battery_warned == {"low", "unplugged"}


@pytest.mark.parametrize(
    "config",
    [
        {},
        {"temperature": WARM},
        {"humidity": "sensor.damp", "temperature_max": 22.5},
    ],
)
async def test_room_no_longer_watched(home: Home, config: dict[str, Any]) -> None:
    home.broken = True
    await begin(home, "climate")
    await home.hass.async_block_till_done()
    # Without a value the warning stays open, without the sensor it does not.
    await room(home, "unavailable")
    assert home.monitors.sessions["cam"].notices
    await share(home, config)
    assert not home.monitors.sessions["cam"].notices
    home.broken = False
    await home.later(2000)
    assert not home.pushes


async def test_two_crossings_while_queued(home: Home) -> None:
    """A warning waiting behind another message sends what holds then, once."""
    s = home.monitors.sessions["cam"]
    async with s.notifications:
        await begin(home, "climate")
        await asyncio.sleep(0)
        await room(home, 20)
        await room(home, 25)
    await home.hass.async_block_till_done()
    assert len(messages(home)) == 1 and "25" in messages(home)[0], messages(home)


async def test_no_stale_battery(home: Home) -> None:
    s = home.monitors.sessions["cam"]
    async with s.notifications:
        await battery(home, 19, False)
        await asyncio.sleep(0)
        await battery(home, 35, False)
    await home.hass.async_block_till_done()
    assert "35" in messages(home)[0], messages(home)


async def test_new_reason_on_last_attempt(home: Home) -> None:
    """A low battery during the last attempt gets attempts of its own."""
    slow = Slow(home)
    slow.broken = True
    slow.gate.set()
    await battery(home, 60, False)
    await home.hass.async_block_till_done()
    for _ in range(5):
        await home.later(1000)
    assert len(slow.calls) == 6
    slow.gate.clear()
    s = home.monitors.sessions["cam"]
    n = s.notices["battery"]
    assert n.timer and n.retry == 1920
    n.timer.cancel()
    home.monitors._notify("cam", s, "battery", n)
    async with asyncio.timeout(3):
        while len(slow.calls) < 7:
            await asyncio.sleep(0)
    await battery(home, 19, False)
    slow.gate.set()
    await home.hass.async_block_till_done()
    slow.broken = False
    await battery(home, 18, False)
    await home.later(2000)
    assert any("19" in x or "18" in x for x in slow.calls), slow.calls


async def test_cancelled_live_view(home: Home) -> None:
    """The parents never see a warning whose cause already ended."""
    slow = Slow(home)
    slow.broken = True
    await begin(home, "climate")
    await slow.begun()
    await room(home, 20)
    slow.gate.set()
    await home.hass.async_block_till_done()
    await home.viewer.drain()
    events = [e["room"] for e in home.viewer.of("babyphone") if e["action"] == "room"]
    assert events[-1]["issues"] == [], events[-1]


async def test_new_sensor(home: Home) -> None:
    """A repeat never carries the value of a sensor that was replaced."""
    home.broken = True
    await begin(home, "climate")
    await home.hass.async_block_till_done()
    await share(home, {**ROOM, "temperature": "sensor.other"})
    home.broken = False
    await home.later(40)
    assert not messages(home), messages(home)


async def test_no_phone_then_phone(home: Home) -> None:
    """Without a recipient nothing counts as reported."""
    m = home.monitors
    s = m.sessions["cam"]
    phones = s.options.pop("phones")
    await begin(home, "climate")
    await home.hass.async_block_till_done()
    assert not messages(home)
    assert m.nursery.view(s)["issues"] == ["hot"]
    s.options["phones"] = phones
    await room(home, 25)
    await home.later(40)
    assert messages(home), s.climate_warned
