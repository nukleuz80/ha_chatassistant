"""Night shift: the parent on duty first, everybody when nobody confirms."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

import pytest
from test_babyphone import command
from test_babyphone_restart import Home

from custom_components.chatassistant import babyphone, night_shift
from custom_components.chatassistant.night_shift import GRACE_S, STORE_KEY
from custom_components.chatassistant.push import PhoneTarget
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError

MOM, DAD = "mobile_app_mom", "mobile_app_dad"
WARM = "sensor.warm"


class Shift(Home):
    """Two parents with a phone each, a watch and an Echo."""

    mom = ""
    echoes: list[str]

    async def open(self) -> None:
        self.calls: list[ServiceCall] = []
        self.refuse: set[str] = set()
        # Pushes to these phones wait for the gate
        self.slow: set[str] = set()
        self.gate = asyncio.Event()
        self.waiting_push = asyncio.Event()
        for service in (MOM, DAD):
            self.hass.services.async_register("notify", service, self.phone)
        self.hass.services.async_register("xplora_watch", "send_message", self.phone)
        await super().open()

    async def start(self) -> None:
        await self.hass.services.async_call(
            "chatassistant",
            "babyphone",
            {
                "station_id": "cam",
                "active": True,
                "targets": ["viewer"],
                "phones": [MOM, DAD],
                "watch": "sensor.watch",
                "echo": ["media_player.kitchen"],
            },
            blocking=True,
        )
        self.token = self.monitors.sessions["cam"].token

    async def phone(self, call: ServiceCall) -> None:
        if call.service in self.slow:
            self.waiting_push.set()
            await self.gate.wait()
        if call.service in self.refuse:
            raise HomeAssistantError("private")
        self.calls.append(call)

    def got(self, alarms: bool = False) -> list[str]:
        """Who received something (only the cry alarm), in order."""
        return [
            "watch" if call.domain == "xplora_watch" else call.service
            for call in self.calls
            if not alarms or "crying" in call.data["message"]
        ]

    async def alerts(self) -> list[dict[str, Any]]:
        """The alarm events the viewer card got so far."""
        await self.viewer.drain()
        return [e for e in self.viewer.of("babyphone") if e["action"] == "alert"]

    def person(self, user_id: str, name: str) -> None:
        self.hass.states.async_set(f"person.{name}", "home", {"user_id": user_id})

    async def cry(self) -> None:
        session = self.monitors.sessions["cam"]
        session.cooldowns.clear()
        await self.monitors.alert("cam", session, "yamnet", "baby")
        await self.hass.async_block_till_done()


async def _home(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> Shift:
    # The first parent is the account of the test client
    targets = [
        PhoneTarget(MOM, "mom", hass_admin_user.id, False),
        PhoneTarget(DAD, "dad", "dad-user", False),
    ]
    monkeypatch.setattr(babyphone, "phone_targets", lambda _hass: targets)
    echoes: list[str] = []

    async def announce(_hass: HomeAssistant, players: list[str], message: str) -> int:
        echoes.append(message)
        return len(players)

    monkeypatch.setattr(babyphone, "async_announce", announce)
    result = Shift(hass, hass_ws_client)
    # The wall clock of the shift follows the test clock
    monkeypatch.setattr(night_shift, "_now", lambda: result.now.timestamp())
    result.echoes = echoes
    result.mom = hass_admin_user.id
    await result.open()
    return result


@pytest.fixture
async def home(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> Shift:
    return await _home(hass, hass_ws_client, hass_admin_user, monkeypatch)


async def tick(home: Home, seconds: float) -> None:
    await home.later(seconds)


async def shift(home: Shift, action: str, **extra: Any) -> dict[str, Any]:
    client = await home.client()
    await client.send_json_auto_id(
        {"type": "chatassistant/night_shift", "action": action, **extra}
    )
    response = await client.receive_json()
    assert response["success"], response
    result: dict[str, Any] = response["result"]
    return result


def stored(hass_storage: dict[str, Any]) -> list[dict[str, Any]]:
    """The saved alarms that still wait."""
    return list(hass_storage[STORE_KEY]["data"]["pending"].values())


async def go(home: Shift) -> dict[str, Any]:
    """Confirm the first alarm this account may confirm, as the card does."""
    alarms = (await shift(home, "status"))["alarms"]
    alarm = alarms[0] if alarms else {"source": "cam", "id": "0" * 32}
    return await shift(home, "go", source=alarm["source"], alarm=alarm["id"])


async def test_without_duty_like_today(home: Shift) -> None:
    """Nobody took the shift: every route at once, nothing waits."""
    assert (await shift(home, "status"))["on_duty"] is None
    await home.cry()
    assert sorted(home.got()) == sorted([MOM, DAD, "watch"])
    assert len(home.echoes) == 1
    assert not home.monitors.night.waiting("cam")


async def test_duty_first_then_everybody(home: Shift) -> None:
    status = await shift(home, "start")
    assert status["mine"] and status["on_duty"] == home.mom
    assert status["grace"] == GRACE_S and status["since"]
    await home.cry()
    assert home.got() == [MOM]
    assert not home.echoes
    # A repeated cry keeps the first deadline
    await tick(home, 60)
    await home.cry()
    assert home.got() == [MOM, MOM]
    assert (await shift(home, "status"))["waiting"] == 1
    # A few seconds of slack: the timers run on the real clock
    await tick(home, GRACE_S - 55)
    assert sorted(home.got()[2:]) == sorted([MOM, DAD, "watch"])
    assert len(home.echoes) == 1
    assert not home.monitors.night.waiting("cam")
    await tick(home, 600)
    assert len(home.got()) == 5


async def test_going_stops_the_alarm(home: Shift) -> None:
    await shift(home, "start")
    await home.cry()
    confirmed = await go(home)
    assert confirmed["confirmed"] and confirmed["waiting"] == 0
    await tick(home, GRACE_S * 3)
    assert home.got() == [MOM]
    # Nothing waiting: going again changes nothing
    assert not (await go(home))["confirmed"]
    # An older card sends no alarm: nothing is confirmed, in doubt loud
    await home.cry()
    assert not (await shift(home, "go"))["confirmed"]
    assert (await shift(home, "status"))["waiting"] == 1


async def test_live_view_extends_once(home: Shift) -> None:
    await shift(home, "start")
    await home.cry()
    night = home.monitors.night
    bind = home.monitors._bind(home.monitors.sessions["cam"])
    await tick(home, 100)
    night.viewed("dad-user", "cam", bind)  # not on duty: no extension
    night.viewed(home.mom, "cam", "other")  # another session: no extension
    night.viewed(home.mom, "cam", bind)
    night.viewed(home.mom, "cam", bind)
    await tick(home, 30)
    assert home.got() == [MOM]
    await tick(home, GRACE_S)
    assert DAD in home.got()
    night.viewed(home.mom, "cam", bind)


async def test_watching_extends_through_the_card(home: Shift) -> None:
    await shift(home, "start")
    await home.cry()
    viewer = home.manager.get_station("viewer")
    assert viewer is not None
    viewer.user_id = home.mom
    assert await command(home.viewer, "watch", source="cam", token=home.token)
    await tick(home, GRACE_S + 30)
    assert home.got() == [MOM]
    await tick(home, GRACE_S)
    assert DAD in home.got()


@pytest.mark.parametrize("cause", ["refused", "no_phone"])
async def test_duty_phone_not_taking_wakes_everybody(home: Shift, cause: str) -> None:
    """In doubt both: the phone on duty did not take the alarm."""
    if cause == "refused":
        home.refuse.add(MOM)
        await shift(home, "start")
    else:
        home.monitors.night.start("nobody-with-a-phone")
    await home.cry()
    expected = [DAD, "watch"] if cause == "refused" else [MOM, DAD, "watch"]
    assert sorted(home.got()) == sorted(expected)
    assert not home.monitors.night.waiting("cam")


async def test_old_duty_wakes_everybody(home: Shift) -> None:
    """In doubt both: a shift older than 14 hours is forgotten."""
    await shift(home, "start")
    await tick(home, 14 * 3600 + 1)
    await home.cry()
    assert sorted(home.got()) == sorted([MOM, DAD, "watch"])
    assert (await shift(home, "status"))["on_duty"] is None


async def test_reload_keeps_the_deadline(
    home: Shift, hass_storage: dict[str, Any]
) -> None:
    """A reload during the deadline does not lose the escalation."""
    await shift(home, "start")
    await home.cry()
    await tick(home, 60)
    await home.restart()
    assert stored(hass_storage)[0]["source"] == "cam"
    await home.started()
    assert home.got() == [MOM]
    await tick(home, GRACE_S - 59)
    assert sorted(home.got(alarms=True)[1:]) == sorted([MOM, DAD, "watch"])
    await tick(home, 1)
    assert not hass_storage[STORE_KEY]["data"]["pending"]


async def test_overdue_after_restart_goes_out_at_once(home: Shift) -> None:
    await shift(home, "start")
    await home.cry()
    await home.hass.async_block_till_done()
    assert await home.hass.config_entries.async_unload(home.entry.entry_id)
    home.now += timedelta(seconds=GRACE_S * 2)
    manager = home.hass.data["chatassistant"]["session_manager"]
    for station in ("cam", "viewer"):
        manager.unregister_station(station)
    manager.babyphones = babyphone.Babyphones(manager)
    assert await home.hass.config_entries.async_setup(home.entry.entry_id)
    await tick(home, 1)
    assert DAD in home.got()


@pytest.mark.parametrize(
    "saved",
    [
        "broken",
        {"duty": "mom"},
        {"duty": {"user": "parent", "since": 10**50}},
        {"duty": None, "pending": []},
        {"duty": None, "pending": {"cam": {"due": "soon"}}},
    ],
)
async def test_unreadable_state_wakes_everybody(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    saved: Any,
) -> None:
    """In doubt both: a restart without a valid state holds nothing back."""
    hass_storage[STORE_KEY] = {"version": 1, "key": STORE_KEY, "data": saved}
    shifted = await _home(hass, hass_ws_client, hass_admin_user, monkeypatch)
    night = shifted.monitors.night
    assert night.lost
    night._duty = {"user": shifted.mom, "since": shifted.now.timestamp()}
    await shifted.cry()
    assert sorted(shifted.got()) == sorted([MOM, DAD, "watch"])
    assert (await shift(shifted, "status"))["lost"]
    # A new shift is valid again
    assert not (await shift(shifted, "start"))["lost"]
    await shifted.cry()
    assert shifted.got()[-1] == MOM


async def test_store_read_error(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def escalate(alarm: str, source: str, bind: str, trigger: str) -> bool:
        return True

    night = night_shift.NightShift(hass, escalate)

    async def broken() -> None:
        raise OSError("private")

    caplog.set_level(logging.INFO)
    monkeypatch.setattr(night._store, "async_load", broken)
    await night.async_load()
    await night.async_load()
    assert night.lost and night.on_duty() is None
    assert "OSError" in caplog.text and "private" not in caplog.text
    assert caplog.text.count("Night shift state unreadable") == 1
    night.start("parent")
    assert night.on_duty() is None

    async def recovered() -> None:
        return None

    monkeypatch.setattr(night._store, "async_load", recovered)
    await night.async_load()
    assert night.on_duty() == "parent"
    assert caplog.text.count("Night shift state readable again") == 1


async def test_ending_the_shift(home: Shift, hass_admin_user: Any) -> None:
    """The alarm still waiting goes to everybody at once."""
    assert (await shift(home, "end"))["on_duty"] is None
    await shift(home, "start")
    await home.cry()
    status = await shift(home, "end")
    await home.hass.async_block_till_done()
    assert status["on_duty"] is None
    assert DAD in home.got()
    # Somebody else's shift: only administrators may end it
    home.monitors.night.start("dad-user")
    assert not home.monitors.night.end(hass_admin_user.id, admin=False)
    hass_admin_user.groups = []
    client = await home.client()
    await client.send_json_auto_id(
        {"type": "chatassistant/night_shift", "action": "end"}
    )
    response = await client.receive_json()
    assert not response["success"]
    assert home.monitors.night.on_duty() == "dad-user"


async def test_warnings_reach_everybody_during_a_shift(home: Shift) -> None:
    """Always both at once: monitor warnings never wait for the shift."""
    await shift(home, "start")
    state = {"level": 50, "charging": False}
    assert await command(home.cam, "battery", token=home.token, battery=state)
    await home.hass.async_block_till_done()
    assert MOM in home.got() and DAD in home.got()
    home.calls.clear()
    home.hass.states.async_set(WARM, "20", {"unit_of_measurement": "°C"})
    room = {"temperature": WARM, "temperature_max": 22.5}
    assert await command(home.cam, "room", token=home.token, room=room)
    home.hass.states.async_set(WARM, "26", {"unit_of_measurement": "°C"})
    await home.hass.async_block_till_done()
    assert MOM in home.got() and DAD in home.got()
    home.calls.clear()
    home.monitors.disconnect("cam")
    await tick(home, 35)
    assert MOM in home.got() and DAD in home.got()
    assert not home.monitors.night.waiting("cam")


async def test_escalation_without_monitor(
    home: Shift, caplog: pytest.LogCaptureFixture
) -> None:
    """A failed escalation stays and is tried again; a stale one ends."""
    caplog.set_level(logging.WARNING)
    assert not await home.monitors._escalate("0" * 32, "gone", "bind", "yamnet")
    assert "without its monitor" in caplog.text
    calls: list[str] = []

    async def failing(alarm: str, source: str, bind: str, trigger: str) -> bool:
        calls.append(trigger)
        raise RuntimeError("private")

    night = night_shift.NightShift(home.hass, failing)
    await night.async_load()
    night.resume()
    night.start("someone")
    night.hold("cam", "bind", "yamnet", {"someone"})
    night.end("someone", admin=False)
    await home.hass.async_block_till_done()
    assert "RuntimeError" in caplog.text and "private" not in caplog.text
    assert calls == ["yamnet"] and night.waiting("cam")
    for pause in night_shift.RETRY_S:
        await tick(home, pause + 10)  # the timers run on the real clock
    assert len(calls) == 1 + len(night_shift.RETRY_S) and night.waiting("cam")
    await tick(home, night_shift.DUTY_MAX_S)
    assert not night.waiting("cam") and "given up" in caplog.text


async def _dad_on_duty(home: Shift) -> None:
    """The viewer card is the account of the parent off duty."""
    home.person(home.mom, "mom")
    home.person("dad-user", "dad")
    home.monitors.night.start("dad-user")


async def test_card_off_duty_stays_silent_until_escalation(home: Shift) -> None:
    await _dad_on_duty(home)
    await home.cry()
    assert home.got() == [DAD]
    [first] = await home.alerts()
    assert first["held"] is True and "escalated" not in first
    # The card closes its silent alarm once nothing waits any more
    assert (await shift(home, "status"))["waiting"] == 1
    await tick(home, GRACE_S + 5)
    loud = (await home.alerts())[-1]
    assert loud["held"] is False and loud["escalated"] is True
    assert loud["trigger"] == "yamnet" and loud["source"] == "cam"
    assert sorted(home.got(alarms=True)[1:]) == sorted([MOM, DAD, "watch"])


async def test_shared_device_rings_at_once(home: Shift) -> None:
    """No person or two persons with this account: in doubt loud."""
    home.person("dad-user", "dad")
    home.monitors.night.start("dad-user")
    await home.cry()
    assert (await home.alerts())[-1]["held"] is False
    home.person(home.mom, "mom")
    home.person(home.mom, "guest")
    await home.cry()
    assert (await home.alerts())[-1]["held"] is False


async def test_card_on_duty_rings_at_once(home: Shift) -> None:
    home.person(home.mom, "mom")
    await shift(home, "start")
    await home.cry()
    assert (await home.alerts())[-1]["held"] is False


async def test_going_during_the_push_counts(home: Shift) -> None:
    """The deadline exists before the push: an early "go" is not lost."""
    await _dad_on_duty(home)
    home.slow.add(DAD)
    session = home.monitors.sessions["cam"]
    task = home.hass.async_create_task(
        home.monitors.alert("cam", session, "yamnet", "baby")
    )
    await home.waiting_push.wait()
    assert home.monitors.night.waiting("cam")
    assert (await go(home))["waiting"] == 0
    home.gate.set()
    await task
    await tick(home, GRACE_S * 3)
    assert home.got() == [DAD]
    assert all(alert["held"] for alert in await home.alerts())


async def test_failed_push_wakes_everybody_loud(home: Shift) -> None:
    await _dad_on_duty(home)
    home.refuse.add(DAD)
    await home.cry()
    assert sorted(home.got()) == sorted([MOM, "watch"])
    held, loud = await home.alerts()
    assert held["held"] is True
    assert loud["held"] is False and loud["escalated"] is True
    assert not home.monitors.night.waiting("cam")


async def test_failed_push_after_going_wakes_nobody(home: Shift) -> None:
    """Somebody already goes: the failed push changes nothing."""
    await _dad_on_duty(home)
    home.slow.add(DAD)
    home.refuse.add(DAD)
    session = home.monitors.sessions["cam"]
    task = home.hass.async_create_task(
        home.monitors.alert("cam", session, "yamnet", "baby")
    )
    await home.waiting_push.wait()
    assert (await go(home))["confirmed"]
    home.gate.set()
    await task
    await home.hass.async_block_till_done()
    assert home.got() == []
    assert len(await home.alerts()) == 1


async def test_reload_during_the_push_keeps_the_deadline(
    home: Shift, hass_storage: dict[str, Any]
) -> None:
    await _dad_on_duty(home)
    home.slow.add(DAD)
    session = home.monitors.sessions["cam"]
    task = home.hass.async_create_task(
        home.monitors.alert("cam", session, "yamnet", "baby")
    )
    await home.waiting_push.wait()
    home.gate.set()
    await home.restart()
    await task
    assert stored(hass_storage)[0]["trigger"] == "yamnet"
    await home.started()
    await tick(home, GRACE_S + 5)
    assert sorted(home.got(alarms=True)[1:]) == sorted([MOM, DAD, "watch"])


async def test_ending_the_shift_rings_loud(home: Shift) -> None:
    await _dad_on_duty(home)
    await home.cry()
    home.monitors.night.end("dad-user", admin=False)
    await home.hass.async_block_till_done()
    assert (await home.alerts())[-1]["escalated"] is True
