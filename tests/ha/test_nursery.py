"""Night light and room climate shared by the baby monitor."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_babyphone import command
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant import nursery
from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

LAMP = "light.night"
WARM = "sensor.warm"
DAMP = "sensor.damp"
ROOM = {
    "light": LAMP,
    "brightness": 7,
    "temperature": WARM,
    "temperature_min": 16,
    "temperature_max": 22.5,
    "humidity": DAMP,
    "humidity_min": 40,
}


async def warm(hass: HomeAssistant, value: Any, unit: str = "°C") -> None:
    hass.states.async_set(WARM, str(value), {"unit_of_measurement": unit})
    await hass.async_block_till_done()


async def damp(hass: HomeAssistant, value: Any) -> None:
    hass.states.async_set(DAMP, str(value), {"unit_of_measurement": "%"})
    await hass.async_block_till_done()


def lamp(hass: HomeAssistant, state: str) -> None:
    hass.states.async_set(LAMP, state, {"supported_color_modes": ["brightness"]})


async def rooms(card: Card) -> list[Any]:
    await card.drain()
    return [e["room"] for e in card.of("babyphone") if e["action"] == "room"]


class Home:
    """A nursery with two parents, a lamp that follows its services and a phone."""

    def __init__(self, hass: HomeAssistant, entry: Any) -> None:
        self.hass = hass
        self.entry = entry
        self.calls: list[ServiceCall] = []
        self.pushes: list[str] = []
        self.works = True
        self.passed = 0.0
        for service, state in (("turn_on", "on"), ("turn_off", "off")):
            hass.services.async_register("light", service, self._switch(state))
        hass.services.async_register(
            "notify",
            "mobile_app_test",
            lambda call: self.pushes.append(call.data["message"]),
        )

    def _switch(self, state: str) -> Callable[[ServiceCall], None]:
        def switch(call: ServiceCall) -> None:
            self.calls.append(call)
            if not self.works:
                raise HomeAssistantError("secret")
            self.hass.loop.call_soon_threadsafe(lamp, self.hass, state)

        return switch

    @property
    def monitors(self) -> Any:
        return self.entry.runtime_data.session_manager.babyphones

    async def start(self, cam: Card) -> dict[str, Any]:
        await self.hass.services.async_call(
            "chatassistant",
            "babyphone",
            {
                "station_id": "cam",
                "active": True,
                "targets": ["mum", "dad"],
                "phones": ["mobile_app_test"],
            },
            blocking=True,
        )
        token = self.monitors.sessions["cam"].token
        assert not await command(cam, "room", token=token, room=ROOM)
        assert await command(cam, "ready", token=token)
        return {"source": "cam", "token": token}

    async def pass_time(self, clock: Any, seconds: float) -> None:
        clock.return_value += seconds
        # Handles count from their real start, so earlier steps add up.
        self.passed += seconds
        async_fire_time_changed(
            self.hass, dt_util.utcnow() + timedelta(seconds=self.passed + 1)
        )
        await self.settle()

    async def settle(self) -> None:
        """Let the lamp answer and everybody hear of it, without any time passing.

        No task waits for either: the lamp reports in one round of the event loop,
        and older versions of Home Assistant tell the listeners in the next.
        """
        for _ in range(3):
            await self.hass.async_block_till_done()


@pytest.fixture
async def home(hass: HomeAssistant) -> Home:
    lamp(hass, "off")
    await warm(hass, 21.04)
    await damp(hass, 50.4)
    return Home(hass, await _setup(hass))


async def test_climate(home: Home, hass_ws_client: Any) -> None:
    """Warn once per limit, stay silent without values and never leak entities."""
    hass = home.hass
    cam, mum, dad = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    token = args["token"]
    for wrong in ({"light": "lock.door"}, {"temperature_min": 151}):
        result = await cam.cmd(
            "chatassistant/babyphone",
            station_id="cam",
            action="room",
            token=token,
            room=wrong,
        )
        assert not result["success"]
    assert not await command(cam, "room", token=token)
    assert not await command(
        cam, "room", token=token, room={**ROOM, "temperature_max": 16}
    )
    assert await command(mum, "watch", **args)
    assert await rooms(mum) == []
    assert await command(cam, "room", token=token, room=ROOM)
    expected = {
        "temperature": 21.0,
        "unit": "°C",
        "humidity": 50,
        "issues": [],
        "lamp": {"on": False, "brightness": None, "remaining": 0, "minutes": 0},
    }
    assert await rooms(mum) == [expected]
    assert await rooms(cam) == [expected]
    assert not await command(mum, "room", **args, room=ROOM)

    async def push_count() -> int:
        await hass.async_block_till_done()
        return len(home.pushes)

    await warm(hass, 22.5)
    assert await push_count() == 0
    await warm(hass, 22.6)
    assert await push_count() == 1
    assert "22.6 °C" in home.pushes[0]
    assert (await rooms(mum))[-1]["issues"] == ["hot"]
    # Around the limit, and without a value, nothing repeats or ends.
    for value in (22.1, 23, "unavailable", 24):
        await warm(hass, value)
    assert await push_count() == 1
    await warm(hass, "nan")
    await push_count()
    assert (await rooms(mum))[-1]["temperature"] is None
    assert (await rooms(mum))[-1]["issues"] == []
    await warm(hass, 22)
    await warm(hass, 23)
    assert await push_count() == 2
    await warm(hass, 59, "°F")
    assert await push_count() == 3
    assert (await rooms(mum))[-1]["temperature"] == 15.0
    assert (await rooms(mum))[-1]["issues"] == ["cold"]
    with patch.object(hass.config, "language", "de"):
        await warm(hass, 23)
        await damp(hass, 39)
        assert await push_count() == 5
    assert any("23,0 °C" in message for message in home.pushes)
    assert any("39 %" in message for message in home.pushes)
    await damp(hass, 42)
    await damp(hass, 39)
    assert await push_count() == 5
    await damp(hass, 43)
    await damp(hass, 39)
    assert await push_count() == 6

    # Only new states count, and a later viewer gets the current values at once.
    before = len(await rooms(mum))
    hass.states.async_set(LAMP, "off", {"color": "red"})
    await push_count()
    assert len(await rooms(mum)) == before
    assert await command(dad, "watch", **args)
    assert await rooms(dad) == [(await rooms(mum))[-1]]

    # A restart keeps the warnings, the sender brings its choice again.
    home.monitors.disconnect("cam")
    await warm(hass, 23.5)
    assert await push_count() == 6
    assert await hass.config_entries.async_reload(home.entry.entry_id)
    await hass.async_block_till_done()
    assert await command(cam, "resume", token=token)
    assert await command(cam, "ready", token=token)
    assert await command(cam, "room", token=token, room=ROOM)
    assert await push_count() == 6
    # Nothing shared any more: the parents' panel goes, and so do the warnings.
    assert await command(mum, "resume", **args)
    assert await command(cam, "room", token=token, room={})
    assert (await rooms(mum))[-1] is None
    assert not home.monitors.sessions["cam"].climate_warned
    count = len(await rooms(mum))
    await warm(hass, 30)
    await push_count()
    assert len(await rooms(mum)) == count
    assert await command(cam, "stop", token=token)


async def test_fahrenheit(home: Home, hass_ws_client: Any) -> None:
    hass = home.hass
    hass.config.units = US_CUSTOMARY_SYSTEM
    cam, *_ = [await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")]
    token = (await home.start(cam))["token"]
    await warm(hass, 25)
    room = {"temperature": WARM, "temperature_max": 72}
    assert await command(cam, "room", token=token, room=room)
    assert (await rooms(cam))[-1] == {
        "temperature": 77.0,
        "unit": "°F",
        "issues": ["hot"],
    }
    # Missing sensors are unknown, not zero degrees.
    room = {"temperature": "sensor.gone", "temperature_min": 60, "humidity": DAMP}
    assert await command(cam, "room", token=token, room=room)
    assert (await rooms(cam))[-1]["temperature"] is None
    assert (await rooms(cam))[-1]["issues"] == []
    assert await command(cam, "stop", token=token)


async def test_lamp(home: Home, hass_ws_client: Any) -> None:
    """Switch with a timer that belongs to the lamp, not to the viewer."""
    hass = home.hass
    cam, mum, _ = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    on = {**args, "on": True}
    assert not await command(mum, "lamp", **on)
    assert await command(mum, "watch", **args)
    assert not await command(mum, "lamp", **on)
    assert await command(cam, "room", token=args["token"], room=ROOM)
    assert not await command(mum, "lamp", **args)
    assert not await command(cam, "lamp", token=args["token"])
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        assert await command(mum, "lamp", **on, minutes=15)
        await hass.async_block_till_done()
        assert home.calls[0].data == {"entity_id": LAMP, "brightness_pct": 7}
        assert home.calls[0].context.user_id
        shown = (await rooms(mum))[-1]["lamp"]
        assert shown == {
            "on": True,
            "brightness": None,
            "remaining": 900,
            "minutes": 15,
        }
        # A new time neither switches again nor keeps the old timer.
        assert await command(mum, "lamp", **on, minutes=30)
        assert len(home.calls) == 1
        await home.pass_time(clock, 1000)
        assert hass.states.get(LAMP).state == "on"
        # The lamp goes off although the monitor has ended.
        assert await command(cam, "stop", token=args["token"])
        await home.pass_time(clock, 801)
        assert hass.states.get(LAMP).state == "off"
        assert home.calls[1].service == "turn_off"
        assert not home.monitors.nursery.timers


async def test_lamp_states(home: Home, hass_ws_client: Any) -> None:
    hass = home.hass
    cam, mum, _ = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    assert await command(mum, "watch", **args)
    assert await command(cam, "room", token=args["token"], room=ROOM)
    on = {**args, "on": True}
    timers = home.monitors.nursery.timers

    # Switching off by hand, here or elsewhere, ends the timer.
    assert await command(mum, "lamp", **on, minutes=15)
    await hass.async_block_till_done()
    lamp(hass, "off")
    await hass.async_block_till_done()
    assert not timers
    assert await command(mum, "lamp", **on)
    await hass.async_block_till_done()
    assert not timers and (await rooms(mum))[-1]["lamp"]["minutes"] == 0
    assert await command(mum, "lamp", **args, on=False)
    await hass.async_block_till_done()
    assert hass.states.get(LAMP).state == "off"

    home.works = False
    assert not await command(mum, "lamp", **on, minutes=15)
    assert not timers
    home.works = True
    for state in ("unavailable", None):
        if state:
            lamp(hass, state)
        else:
            hass.states.async_remove(LAMP)
        await hass.async_block_till_done()
        assert not await command(mum, "lamp", **on)
        assert (await rooms(mum))[-1]["lamp"]["on"] is None

    # A socket has no brightness.
    hass.states.async_set("switch.night", "off")
    switched: list[ServiceCall] = []
    hass.services.async_register("switch", "turn_on", switched.append)
    assert await command(
        cam, "room", token=args["token"], room={"light": "switch.night"}
    )
    assert await command(mum, "lamp", **on)
    assert switched[0].data == {"entity_id": "switch.night"}
    assert await command(cam, "stop", token=args["token"])


async def test_lamp_restart(home: Home, hass_ws_client: Any) -> None:
    """Overdue after a restart, a lamp that does not respond is tried again."""
    hass = home.hass
    cam, mum, _ = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    assert await command(mum, "watch", **args)
    assert await command(cam, "room", token=args["token"], room=ROOM)
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        assert await command(mum, "lamp", **args, on=True, minutes=15)
        await hass.async_block_till_done()
        before = home.monitors.nursery
        assert await hass.config_entries.async_unload(home.entry.entry_id)
        assert not before.timers
        # Home Assistant comes back later than the lamp should have gone off.
        clock.return_value += 5000
        lamp(hass, "unavailable")
        assert await hass.config_entries.async_setup(home.entry.entry_id)
        await hass.async_block_till_done()
        await home.pass_time(clock, 1)
        assert LAMP in home.monitors.nursery.timers
        home.works = False
        lamp(hass, "on")
        await home.pass_time(clock, 31)
        assert LAMP in home.monitors.nursery.timers
        home.works = True
        await home.pass_time(clock, 31)
        assert hass.states.get(LAMP).state == "off"
        assert not home.monitors.nursery.timers


async def overdue(home: Home, hass_ws_client: Any, clock: Any) -> Any:
    """A timer that ended while its lamp was away."""
    hass = home.hass
    cam, mum, _ = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    assert await command(mum, "watch", **args)
    assert await command(cam, "room", token=args["token"], room=ROOM)
    assert await command(mum, "lamp", **args, on=True, minutes=15)
    await hass.async_block_till_done()
    lamp(hass, "unavailable")
    await home.pass_time(clock, 901)
    home.calls.clear()
    return cam, mum, args


async def test_lamp_away(home: Home, hass_ws_client: Any) -> None:
    """Hours later and after a restart, the lamp goes off once it is back."""
    hass = home.hass
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        await overdue(home, hass_ws_client, clock)
        await home.pass_time(clock, 4 * 3600)
        assert await hass.config_entries.async_unload(home.entry.entry_id)
        clock.return_value += 3600
        hass.states.async_remove(LAMP)
        assert await hass.config_entries.async_setup(home.entry.entry_id)
        await hass.async_block_till_done()
        room = home.monitors.nursery
        # The restart does not extend the wait.
        assert room.timers[LAMP].until == 1900
        for state in ("unavailable", "unknown"):
            lamp(hass, state)
            await hass.async_block_till_done()
        assert not home.calls, "nobody asks for a lamp that is away"
        # On by itself, for example after a power cut.
        lamp(hass, "on")
        await home.settle()
        assert [call.service for call in home.calls] == ["turn_off"]
        assert hass.states.get(LAMP).state == "off"
        assert not room.timers
        # From now on it belongs to whoever switches it on.
        lamp(hass, "on")
        await home.pass_time(clock, 60)
        assert len(home.calls) == 1


async def test_lamp_away_forever(home: Home, hass_ws_client: Any) -> None:
    """The wait ends, also for a lamp that was deleted."""
    hass = home.hass
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        await overdue(home, hass_ws_client, clock)
        room = home.monitors.nursery
        hass.states.async_remove(LAMP)
        await home.pass_time(clock, nursery.LAMP_WAIT - 60)
        stale = room.timers[LAMP]
        await home.pass_time(clock, 120)
        assert not room.timers
        await room._tick(LAMP, stale)
        lamp(hass, "on")
        await hass.async_block_till_done()
        assert not home.calls
        # Nor does a restart days later touch a burning lamp.
        room.restore({LAMP: {"until": 1.0, "owner": "gone", "minutes": 15}})
        await home.pass_time(clock, 1)
        assert not room.timers and not home.calls


async def test_lamp_wanted(home: Home, hass_ws_client: Any) -> None:
    """Whoever switches the lamp after the end of the timer keeps it."""
    hass = home.hass
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        _, mum, args = await overdue(home, hass_ws_client, clock)
        timers = home.monitors.nursery.timers
        # Off already when it comes back
        lamp(hass, "off")
        await hass.async_block_till_done()
        assert not timers and not home.calls

        for context in (Context(user_id="someone"), Context(parent_id="automation")):
            assert await command(mum, "lamp", **args, on=True, minutes=15)
            await hass.async_block_till_done()
            lamp(hass, "unavailable")
            await home.pass_time(clock, 901)
            assert timers
            home.calls.clear()
            hass.states.async_set(
                LAMP, "on", {"supported_color_modes": ["brightness"]}, context=context
            )
            await hass.async_block_till_done()
            assert not timers and not home.calls
            lamp(hass, "off")
            await hass.async_block_till_done()


async def test_lamp_off_while_switching(home: Home, hass_ws_client: Any) -> None:
    """Off is reported before the service returns: nothing is left to try again."""
    hass = home.hass
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        await overdue(home, hass_ws_client, clock)
        timers = home.monitors.nursery.timers
        timer = timers[LAMP]
        ended: list[bool] = []

        async def switch(call: ServiceCall) -> None:
            home.calls.append(call)
            lamp(hass, "off")
            for _ in range(3):
                await asyncio.sleep(0)
            ended.append(not timers)

        hass.services.async_register("light", "turn_off", switch)
        lamp(hass, "on")
        await home.settle()
        assert ended == [True]
        assert not timers
        assert timer.handle and timer.handle.cancelled()
        # Whoever switches it on now keeps the light.
        lamp(hass, "on")
        await home.pass_time(clock, nursery.LAMP_RETRY + 1)
        assert len(home.calls) == 1
        assert hass.states.get(LAMP).state == "on"


async def test_lamp_off_unheard(home: Home, hass_ws_client: Any) -> None:
    """Even if nobody heard of it, the next try finds the lamp off and ends."""
    hass = home.hass
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        await overdue(home, hass_ws_client, clock)
        timers = home.monitors.nursery.timers
        home.works = False
        lamp(hass, "on")
        await home.settle()
        assert len(home.calls) == 1
        timer = timers[LAMP]
        assert timer.unsubscribe
        timer.unsubscribe()
        timer.unsubscribe = None
        lamp(hass, "off")
        await home.settle()
        assert LAMP in timers
        await home.pass_time(clock, nursery.LAMP_RETRY + 1)
        assert not timers
        assert len(home.calls) == 1, "a lamp that is off is not switched again"


async def test_lamp_stubborn(home: Home, hass_ws_client: Any) -> None:
    """A lamp that stays on gets a few tries, then one more when it is back."""
    hass = home.hass
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        _, mum, _ = await overdue(home, hass_ws_client, clock)
        silent: list[ServiceCall] = []
        hass.services.async_register("light", "turn_off", silent.append)
        lamp(hass, "on")
        await hass.async_block_till_done()
        await hass.async_block_till_done()
        assert len(silent) == 1
        assert (await rooms(mum))[-1]["lamp"]["remaining"] == 0
        # Its other values are no reason to try more often.
        hass.states.async_set(
            LAMP, "on", {"supported_color_modes": ["brightness"], "color": "red"}
        )
        await hass.async_block_till_done()
        assert len(silent) == 1
        for _ in range(nursery.LAMP_TRIES + 5):
            await home.pass_time(clock, nursery.LAMP_RETRY + 1)
        assert len(silent) == nursery.LAMP_TRIES
        lamp(hass, "unavailable")
        lamp(hass, "on")
        await hass.async_block_till_done()
        await hass.async_block_till_done()
        assert len(silent) == nursery.LAMP_TRIES + 1
        lamp(hass, "off")
        await hass.async_block_till_done()
        assert not home.monitors.nursery.timers


async def test_sensor(home: Home, hass_ws_client: Any) -> None:
    """The next end as a timestamp, with every lamp in the attribute."""
    hass = home.hass
    registry = er.async_get(hass)
    entity = registry.async_get_entity_id(
        "sensor", "chatassistant", f"{home.entry.entry_id}_night_light_off"
    )
    assert entity and registry.async_get(entity).disabled
    assert hass.states.get(entity) is None
    registry.async_update_entity(entity, disabled_by=None)
    assert await hass.config_entries.async_reload(home.entry.entry_id)
    await hass.async_block_till_done()

    def shown() -> tuple[str, dict[str, str]]:
        state = hass.states.get(entity)
        assert state.attributes["device_class"] == "timestamp"
        return state.state, state.attributes["night_lights"]

    cam, mum, _ = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    assert await command(mum, "watch", **args)
    assert await command(cam, "room", token=args["token"], room=ROOM)
    assert shown() == ("unknown", {})
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        assert await command(mum, "lamp", **args, on=True, minutes=30)
        await hass.async_block_till_done()
        late = "1970-01-01T00:46:40+00:00"
        assert shown() == (late, {LAMP: late})
        # A second lamp that ends earlier
        hass.states.async_set("switch.night", "on")
        room = {"light": "switch.night"}
        assert await command(cam, "room", token=args["token"], room=room)
        assert await command(mum, "lamp", **args, on=True, minutes=15)
        await hass.async_block_till_done()
        early = "1970-01-01T00:31:40+00:00"
        assert shown() == (early, {"switch.night": early, LAMP: late})
        hass.states.async_set("switch.night", "off")
        await hass.async_block_till_done()
        assert shown() == (late, {LAMP: late})
        # Timers survive a restart, but one that is overdue has no time.
        assert await hass.config_entries.async_reload(home.entry.entry_id)
        await hass.async_block_till_done()
        assert shown() == (late, {LAMP: late})
        lamp(hass, "unavailable")
        await home.pass_time(clock, 1801)
        assert shown() == ("unknown", {})
        assert home.monitors.nursery.timers


def shine(hass: HomeAssistant, level: int | None, **more: Any) -> None:
    hass.states.async_set(
        LAMP,
        "on" if level else "off",
        {"supported_color_modes": ["brightness"], "brightness": level, **more},
    )


class Dimmer:
    """A lamp that reports the brightness it was asked for."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.sent: list[int] = []
        self.works = True
        for service in ("turn_on", "turn_off"):
            hass.services.async_register("light", service, self._call)

    async def _call(self, call: ServiceCall) -> None:
        if not self.works:
            raise HomeAssistantError("secret")
        if call.service == "turn_off":
            return shine(self.hass, None)
        level = call.data.get("brightness") or round(call.data["brightness_pct"] * 2.55)
        self.sent.append(level)
        shine(self.hass, level)


async def fading(home: Home, hass_ws_client: Any, **room: Any) -> tuple[Any, ...]:
    dimmer = Dimmer(home.hass)
    cam, mum, _ = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    assert await command(mum, "watch", **args)
    setup = {"light": LAMP, "brightness": 50, **room}
    assert await command(cam, "room", token=args["token"], room=setup)
    return dimmer, cam, mum, args


async def test_fade(home: Home, hass_ws_client: Any) -> None:
    """The nursery switches the lamp itself, which then dims evenly until off."""
    hass = home.hass
    dimmer, cam, mum, args = await fading(home, hass_ws_client)
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        assert await command(cam, "lamp", token=args["token"], on=True, minutes=15)
        await hass.async_block_till_done()
        assert (await rooms(cam))[-1]["lamp"]["brightness"] == 50
        # Colors are nobody's business, a new brightness is.
        count = len(await rooms(mum))
        shine(hass, 128, hs_color=(30, 50))
        await hass.async_block_till_done()
        assert len(await rooms(mum)) == count
        for _ in range(15):
            await home.pass_time(clock, 30)
        half = (await rooms(mum))[-1]["lamp"]
        assert half["brightness"] == 25
        assert half["remaining"] == 450
        # The monitor may end, the lamp goes on.
        assert await command(cam, "stop", token=args["token"])
        for _ in range(14):
            await home.pass_time(clock, 30)
        assert hass.states.get(LAMP).state == "on"
        await home.pass_time(clock, 30)
        assert hass.states.get(LAMP).state == "off"
    assert not home.monitors.nursery.timers
    steps = [a - b for a, b in zip(dimmer.sent, dimmer.sent[1:], strict=False)]
    assert len(dimmer.sent) <= nursery.FADE_STEPS
    assert min(steps) >= 3 and max(steps) <= 5


async def test_fade_by_hand(home: Home, hass_ws_client: Any) -> None:
    """A brightness set by hand is never undone, the lamp goes on from there."""
    hass = home.hass
    dimmer, _, mum, args = await fading(home, hass_ws_client)
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        assert await command(mum, "lamp", **args, on=True, minutes=15)
        await hass.async_block_till_done()
        await home.pass_time(clock, 300)
        dimmed = dimmer.sent[-1]
        assert 80 <= dimmed <= 90
        shine(hass, 200)
        await home.pass_time(clock, 30)
        assert dimmer.sent[-1] == dimmed
        for _ in range(9):
            await home.pass_time(clock, 30)
        assert 100 <= dimmer.sent[-1] <= 110
        assert min(dimmer.sent[2:]) > dimmed
        # A little darker by hand: it waits until its own line is darker still.
        count = len(dimmer.sent)
        shine(hass, dimmer.sent[-1] - 7)
        await home.pass_time(clock, 15)
        assert len(dimmer.sent) == count
        # A new time starts at the current brightness.
        shine(hass, 60)
        await hass.async_block_till_done()
        assert await command(mum, "lamp", **args, on=True, minutes=60)
        await home.pass_time(clock, 1800)
        assert dimmer.sent[-1] == 30
        assert await command(mum, "lamp", **args, on=False)
        await hass.async_block_till_done()
        count = len(dimmer.sent)
        await home.pass_time(clock, 1800)
        assert len(dimmer.sent) == count
        assert hass.states.get(LAMP).state == "off"


async def test_fade_outage(
    home: Home, hass_ws_client: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """Neither a restart nor a lamp that was away makes the light jump."""
    hass = home.hass
    dimmer, _, mum, args = await fading(home, hass_ws_client)
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        assert await command(mum, "lamp", **args, on=True, minutes=30)
        await hass.async_block_till_done()
        dimmer.works = False
        for _ in range(3):
            await home.pass_time(clock, 60)
        assert caplog.text.count("Night light did not respond") == 1
        assert "secret" not in caplog.text
        dimmer.works = True
        await home.pass_time(clock, 60)
        assert caplog.text.count("Night light responds again") == 1

        lamp(hass, "unavailable")
        count = len(dimmer.sent)
        await home.pass_time(clock, 600)
        assert len(dimmer.sent) == count
        shine(hass, 110)
        await home.pass_time(clock, 60)
        assert len(dimmer.sent) == count
        await home.pass_time(clock, 60)
        assert 95 <= dimmer.sent[-1] < 110

        assert await hass.config_entries.async_unload(home.entry.entry_id)
        clock.return_value += 300
        left = dimmer.sent[-1]
        assert await hass.config_entries.async_setup(home.entry.entry_id)
        await hass.async_block_till_done()
        assert home.monitors.nursery.timers[LAMP].fade
        await home.pass_time(clock, 60)
        assert dimmer.sent[-1] == left
        await home.pass_time(clock, 60)
        assert left * 0.7 < dimmer.sent[-1] < left
        await home.pass_time(clock, 600)
        assert hass.states.get(LAMP).state == "off"


async def test_no_fade(home: Home, hass_ws_client: Any) -> None:
    """Switched off, or without a brightness, the lamp just goes off in the end."""
    hass = home.hass
    dimmer, cam, mum, args = await fading(home, hass_ws_client, fade=False)
    timers = home.monitors.nursery.timers
    assert await command(mum, "lamp", **args, on=True, minutes=15)
    assert not timers[LAMP].fade
    assert await command(mum, "lamp", **args, on=False)
    # Cards from before the fading do not mention it.
    room = {"light": LAMP, "brightness": 50}
    assert await command(cam, "room", token=args["token"], room=room)
    assert await command(mum, "lamp", **args, on=True, minutes=15)
    assert timers[LAMP].fade
    assert await command(mum, "lamp", **args, on=False)
    hass.states.async_set(LAMP, "off", {"supported_color_modes": ["onoff"]})
    await hass.async_block_till_done()
    count = len(dimmer.sent)
    hass.states.async_set(LAMP, "on", {"supported_color_modes": ["onoff"]})
    await hass.async_block_till_done()
    assert await command(mum, "lamp", **args, on=True, minutes=15)
    assert not timers[LAMP].fade
    assert len(dimmer.sent) == count
    assert await command(mum, "lamp", **args, on=False)
    assert not timers
    # Timers saved by an earlier version still load.
    home.monitors.nursery.restore(
        {LAMP: {"until": 1.0, "owner": "gone", "minutes": 15}}
    )
    assert not timers[LAMP].fade
    assert await command(cam, "stop", token=args["token"])


async def test_lamp_rights(home: Home, hass_ws_client: Any) -> None:
    """The sender shares only its own rights, a parent needs them as well."""
    cam, mum, _ = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    manager = home.entry.runtime_data.session_manager
    assert await command(mum, "watch", **args)

    def allow(station: str, *denied: tuple[str, str]) -> Any:
        connection = manager.get_station(station).connection
        user = SimpleNamespace(
            id=connection.user.id,
            is_active=True,
            permissions=SimpleNamespace(
                check_entity=lambda entity, policy: (entity, policy) not in denied
            ),
        )
        return patch.object(connection, "user", user)

    token = args["token"]
    nights = home.monitors.nursery
    session = home.monitors.sessions["cam"]
    for denied in ((LAMP, POLICY_CONTROL), (WARM, "read"), (DAMP, "read")):
        with allow("cam", denied):
            assert not nights.configure("cam", session, dict(ROOM))
    assert not nights.configure("absent", session, dict(ROOM))
    assert await command(cam, "room", token=token, room=ROOM)
    with allow("mum", (LAMP, POLICY_CONTROL)):
        nights.publish("cam", session)
        assert not await nights.lamp("cam", session, "mum", True, 0)
    with allow("cam", (LAMP, POLICY_CONTROL)):
        assert not await nights.lamp("cam", session, "cam", True, 0)
    shown = (await rooms(mum))[-1]
    assert "lamp" not in shown and shown["temperature"] == 21.0
    assert "lamp" in (await rooms(cam))[-1]
    assert not home.calls
    assert await command(cam, "stop", token=token)


async def test_lamp_answers_after_unload(home: Home, hass_ws_client: Any) -> None:
    """A lamp that answers after a reload must not change what was saved."""
    hass = home.hass
    cam, mum, _ = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    assert await command(mum, "watch", **args)
    assert await command(cam, "room", token=args["token"], room=ROOM)
    monitors = home.monitors
    answer = asyncio.Event()

    async def slow(call: ServiceCall) -> None:
        home.calls.append(call)
        await answer.wait()
        lamp(hass, "on")

    hass.services.async_register("light", "turn_on", slow)
    switching = asyncio.create_task(command(mum, "lamp", **args, on=True, minutes=15))
    async with asyncio.timeout(5):
        while not home.calls:
            await asyncio.sleep(0.01)
    assert await hass.config_entries.async_unload(home.entry.entry_id)
    answer.set()
    await switching
    await home.settle()
    assert not monitors.nursery.timers
    saved = await monitors.recovery.async_load()
    assert "cam" in saved["sessions"]
    assert await hass.config_entries.async_setup(home.entry.entry_id)
    await hass.async_block_till_done()
    assert "cam" in home.monitors.sessions


@pytest.mark.parametrize(
    "lamps",
    [
        {LAMP: {"until": "soon", "owner": "x", "minutes": 15}},
        {LAMP: None, "light.other": {"until": 1.0, "owner": "x", "minutes": 1}},
        ["not", "a", "mapping"],
    ],
)
async def test_lamp_damaged(home: Home, hass_ws_client: Any, lamps: Any) -> None:
    """Damaged lamp data costs that lamp, not the monitors or their deadlines."""
    hass = home.hass
    cam, mum, _ = [
        await _card(hass_ws_client, key, key) for key in ("cam", "mum", "dad")
    ]
    args = await home.start(cam)
    assert await command(mum, "watch", **args)
    monitors = home.monitors
    assert await hass.config_entries.async_unload(home.entry.entry_id)
    saved = await monitors.recovery.async_load()
    await monitors.recovery.async_save({**saved, "lamps": lamps})
    assert await hass.config_entries.async_setup(home.entry.entry_id)
    await hass.async_block_till_done()
    assert "cam" in home.monitors.sessions
    assert home.monitors._at_started is not None
    assert LAMP not in home.monitors.nursery.timers
    if isinstance(lamps, dict) and "light.other" in lamps:
        assert "light.other" in home.monitors.nursery.timers
