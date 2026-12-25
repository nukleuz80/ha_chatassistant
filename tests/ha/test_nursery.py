"""Night light and room climate shared by the baby monitor."""

from __future__ import annotations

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
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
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
        "lamp": {"on": False, "remaining": 0, "minutes": 0},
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
    assert not await command(cam, "lamp", token=args["token"], on=True)
    with patch.object(nursery, "time", return_value=1000.0) as clock:
        assert await command(mum, "lamp", **on, minutes=15)
        await hass.async_block_till_done()
        assert home.calls[0].data == {"entity_id": LAMP, "brightness_pct": 7}
        assert home.calls[0].context.user_id
        shown = (await rooms(mum))[-1]["lamp"]
        assert shown == {"on": True, "remaining": 900, "minutes": 15}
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
    """Retry an unreachable lamp, but not forever."""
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
        lamp(hass, "on")
        home.works = False
        await home.pass_time(clock, 31)
        assert LAMP in home.monitors.nursery.timers
        home.works = True
        await home.pass_time(clock, 31)
        assert hass.states.get(LAMP).state == "off"
        assert not home.monitors.nursery.timers

        lamp(hass, "unavailable")
        await hass.async_block_till_done()
        room = home.monitors.nursery
        stale = nursery.LampTimer(clock.return_value, "gone")
        room._schedule(LAMP, stale)
        await home.pass_time(clock, 1)
        assert LAMP in room.timers
        await home.pass_time(clock, nursery.LAMP_GIVE_UP + 1)
        assert not room.timers
        await room._finish(LAMP, stale)
        assert not room.timers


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
    shown = (await rooms(mum))[-1]
    assert "lamp" not in shown and shown["temperature"] == 21.0
    assert "lamp" in (await rooms(cam))[-1]
    assert not home.calls
    assert await command(cam, "stop", token=token)
