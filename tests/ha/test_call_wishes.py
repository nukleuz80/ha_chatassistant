"""Waiting calls: ask when both are free, tell the caller nothing else."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.typing import WebSocketGenerator
from test_live_call_log import _setup
from test_live_transcripts import Card, _card

from custom_components.chatassistant import call_wishes
from custom_components.chatassistant.call_wishes import WISH_STORE_KEY, Wish
from custom_components.chatassistant.runtime_data import require_runtime_data
from custom_components.chatassistant.session_manager import SessionManager
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

# 21:30 and 22:30 in the time zone of the test instance (US/Pacific)
EVENING = "2026-12-27 05:30:00+00:00"
LATE = "2026-12-27 06:30:00+00:00"
NOON = "2026-12-26 12:00:00+00:00"



class Clock:
    """The time of the wishes only: a frozen loop ends the websockets."""

    def __init__(self) -> None:
        self.now = datetime.fromisoformat(NOON).timestamp()

    def time(self) -> float:
        return self.now


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(call_wishes, "time", clock)
    return clock


async def _home(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> tuple[Card, Card, SessionManager]:
    await _setup(hass)
    caller = await _card(hass_ws_client, "kid", "Kids room")
    callee = await _card(hass_ws_client, "dad", "Office")
    return caller, callee, require_runtime_data(hass).session_manager


async def _pass(hass: HomeAssistant, clock: Clock, seconds: int) -> None:
    for _ in range(0, seconds, 10):
        clock.now += 10
        require_runtime_data(hass).session_manager.call_wishes.check()
    await hass.async_block_till_done()


async def _wish(card: Card, target: str = "dad", mode: str = "audio") -> dict:
    return await card.cmd(
        "chatassistant/call_wish/add",
        station_id=card.station_id,
        target_id=target,
        call_mode=mode,
    )


async def _answer(card: Card, wish_id: str, answer: str) -> dict:
    return await card.cmd(
        "chatassistant/call_wish/answer",
        station_id=card.station_id,
        wish_id=wish_id,
        answer=answer,
    )


async def _events(card: Card, action: str) -> list[dict]:
    await card.drain()
    return [e for e in card.of("call_wish") if e["action"] == action]


async def _list(card: Card) -> dict:
    res = await card.cmd("chatassistant/call_wish/list", station_id=card.station_id)
    return res["result"]


async def test_asks_only_after_both_were_free_for_a_while(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    clock: Clock,
) -> None:
    """A short gap between two calls is no reason to ask."""
    caller, callee, manager = await _home(hass, hass_ws_client)
    manager.set_station_presence("dad", "dnd")
    wish_id = (await _wish(caller, mode="video"))["result"]["wish_id"]
    await _pass(hass, clock, 200)
    assert not await _events(callee, "ask")

    manager.set_station_presence("dad", "online")
    await _pass(hass, clock, 60)
    manager.set_station_presence("dad", "dnd")
    manager.set_station_presence("dad", "online")
    await _pass(hass, clock, 100)
    assert not await _events(callee, "ask")

    await _pass(hass, clock, 30)
    [question] = await _events(callee, "ask")
    assert question["caller_name"] == "Kids room"
    assert question["call_mode"] == "video"
    assert (await _list(callee))["question"]["wish_id"] == wish_id

    result = await _answer(callee, wish_id, "now")
    assert result["result"]["call"] == {"target_id": "kid", "call_mode": "video"}
    # A second tap must not place a second call
    again = await _answer(callee, wish_id, "now")
    assert again["error"]["code"] == "wish_over"
    assert await _list(caller) == {"wishes": [], "question": None}


@pytest.mark.parametrize("state", ["dnd", "away", "invisible", "quiet", "gone"])
async def test_the_caller_never_learns_the_reason(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    clock: Clock,
    state: str,
) -> None:
    """Every kind of being busy looks the same."""
    caller, callee, manager = await _home(hass, hass_ws_client)
    if state == "quiet":
        manager.set_station_quiet("dad", 60)
    elif state != "gone":
        manager.set_station_presence("dad", state)
    result = await _wish(caller)
    assert result["success"]
    if state == "gone":
        await callee.ws.close()
    await _pass(hass, clock, 200)
    if state != "gone":
        assert not await _events(callee, "ask")
    events = [e for e in caller.of("call_wish")]
    assert [e["action"] for e in events] == ["list"]
    assert set(events[0]["wishes"][0]) == {
        "wish_id",
        "target_id",
        "target_name",
        "call_mode",
    }


async def test_later_no_answer_and_not_today(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    clock: Clock,
) -> None:
    """Later and silence ask again after ten minutes, a no counts for the day."""
    caller, callee, _ = await _home(hass, hass_ws_client)
    wish_id = (await _wish(caller))["result"]["wish_id"]
    await _pass(hass, clock, 130)
    assert (await _answer(callee, wish_id, "later"))["result"] == {"call": None}
    await _pass(hass, clock, 580)
    assert len(await _events(callee, "ask")) == 1
    await _pass(hass, clock, 40)
    assert len(await _events(callee, "ask")) == 2

    await _pass(hass, clock, 70)
    assert len(await _events(callee, "close")) == 1
    assert (await _answer(callee, wish_id, "now"))["error"]["code"] == "wish_waiting"
    await _pass(hass, clock, 620)
    assert len(await _events(callee, "ask")) == 3

    await _answer(callee, wish_id, "not_today")
    assert len(await _events(caller, "over")) == 1
    assert (await _list(caller))["wishes"] == []
    assert (await _wish(caller))["error"]["code"] == "wish_not_today"
    assert not (
        await caller.cmd(
            "chatassistant/call_wish/cancel", station_id="kid", wish_id=wish_id
        )
    )["result"]["cancelled"]
    clock.now += 86400
    assert (await _wish(caller))["success"]


async def test_busy_caller_cancel_and_evening(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    clock: Clock,
) -> None:
    """A caller who is on the phone now keeps waiting; cancelling closes the question."""
    caller, callee, manager = await _home(hass, hass_ws_client)
    wish_id = (await _wish(caller))["result"]["wish_id"]
    assert (await _wish(caller, mode="video"))["result"]["wish_id"] == wish_id
    await _pass(hass, clock, 130)
    manager.set_station_presence("kid", "dnd")
    assert (await _answer(callee, wish_id, "now"))["error"]["code"] == "wish_waiting"
    assert len((await _list(caller))["wishes"]) == 1
    manager.set_station_presence("kid", "online")
    await _pass(hass, clock, 130)
    assert len(await _events(callee, "ask")) == 2
    cancelled = await caller.cmd(
        "chatassistant/call_wish/cancel", station_id="kid", wish_id=wish_id
    )
    assert cancelled["result"]["cancelled"]
    assert len(await _events(callee, "close")) == 2

    manager.set_station_presence("dad", "dnd")
    await _wish(caller)
    clock.now = datetime.fromisoformat(EVENING).timestamp()
    manager.call_wishes.check()
    assert await _events(caller, "over") == []
    clock.now = datetime.fromisoformat(LATE).timestamp()
    manager.call_wishes.check()
    assert len(await _events(caller, "over")) == 1
    assert manager.call_wishes._timer is None


async def test_limits_and_foreign_stations(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Unknown targets, the own station and too many wishes are refused."""
    caller, callee, _ = await _home(hass, hass_ws_client)
    for target in ("kid", "nobody"):
        assert (await _wish(caller, target))["error"]["code"] == "wish_not_possible"
    for number in range(5):
        await _card(hass_ws_client, f"extra{number}", f"Extra {number}")
        assert (await _wish(caller, f"extra{number}"))["success"]
    assert (await _wish(caller))["error"]["code"] == "wish_limit"
    foreign = await callee.cmd(
        "chatassistant/call_wish/cancel",
        station_id="dad",
        wish_id=(await _list(caller))["wishes"][0]["wish_id"],
    )
    assert not foreign["result"]["cancelled"]
    denied = await callee.cmd("chatassistant/call_wish/list", station_id="kid")
    assert denied["error"]["code"] == "not_owner"


async def test_another_user_on_the_same_browser(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    clock: Clock,
) -> None:
    """Whoever signs in next neither sees the wish nor gets the question."""
    caller, callee, manager = await _home(hass, hass_ws_client)
    await _wish(caller)
    station = manager.get_station("dad")
    assert station is not None
    station.user_id = "somebody else"
    await _pass(hass, clock, 200)
    assert not await _events(callee, "ask")
    kid = manager.get_station("kid")
    assert kid is not None
    kid.user_id = "somebody else"
    assert (await _list(caller))["wishes"] == []


async def test_reload_and_restart(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    clock: Clock,
    hass_storage: dict[str, dict],
) -> None:
    """Wishes survive, an open question comes again, damaged rows do not matter."""
    good = {
        "wish_id": "a" * 32,
        "caller_id": "kid",
        "caller_user": None,
        "callee_id": "dad",
        "callee_user": None,
        "callee_name": "Office",
        "mode": "audio",
        "until": clock.now + 5000,
    }
    hass_storage[WISH_STORE_KEY] = {
        "version": 1,
        "key": WISH_STORE_KEY,
        "data": {
            "wishes": [
                good,
                "nonsense",
                {**good, "wish_id": ""},
                {**good, "wish_id": "b" * 32, "until": "soon"},
                {**good, "wish_id": "c" * 32, "until": 5},
            ]
        },
    }
    entry = await _setup(hass)
    manager = require_runtime_data(hass).session_manager
    assert list(manager.call_wishes._wishes) == ["a" * 32]
    manager.call_wishes._wishes.clear()

    caller = await _card(hass_ws_client, "kid", "Kids room")
    callee = await _card(hass_ws_client, "dad", "Office")
    wish_id = (await _wish(caller))["result"]["wish_id"]
    await _pass(hass, clock, 130)
    assert len(await _events(callee, "ask")) == 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert len(await _events(callee, "close")) == 1
    assert manager.call_wishes._timer is None
    manager.call_wishes.check()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await _pass(hass, clock, 130)
    assert len(await _events(callee, "ask")) == 2

    [stored] = manager.call_wishes._data()["wishes"]
    assert stored["wish_id"] == wish_id
    assert "asked_at" not in stored and "free_since" not in stored
    assert Wish.restore(stored) is not None


async def test_the_clock_runs_only_while_someone_waits(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    clock: Clock,
) -> None:
    """The question comes by itself, and nothing ticks without a wish."""
    caller, _, manager = await _home(hass, hass_ws_client)
    wishes = manager.call_wishes
    assert wishes._timer is None
    wish_id = (await _wish(caller))["result"]["wish_id"]
    assert wishes._timer is not None
    clock.now += 130
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
    await hass.async_block_till_done()
    assert wishes._wishes[wish_id].asked_at is not None


async def _asked(
    hass: HomeAssistant, clock: Clock, caller: Card, callee: Card
) -> str:
    wish_id = (await _wish(caller))["result"]["wish_id"]
    await _pass(hass, clock, 130)
    assert (await _events(callee, "ask"))[-1]["wish_id"] == wish_id
    return wish_id


async def test_a_new_mode_changes_the_open_question(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, clock: Clock
) -> None:
    """Nobody agrees to audio and gets a video call."""
    caller, callee, _ = await _home(hass, hass_ws_client)
    await _asked(hass, clock, caller, callee)
    await _wish(caller)
    assert len(await _events(callee, "ask")) == 1
    await _wish(caller, mode="video")
    questions = await _events(callee, "ask")
    assert [q["call_mode"] for q in questions] == ["audio", "video"]


async def test_another_user_during_the_question(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, clock: Clock
) -> None:
    """The new user learns nothing, and is not shown as the caller."""
    caller, callee, manager = await _home(hass, hass_ws_client)
    wish_id = await _asked(hass, clock, caller, callee)
    kid = manager.get_station("kid")
    assert kid is not None
    kid.user_id = "somebody else"
    await _answer(callee, wish_id, "not_today")
    assert not await _events(caller, "over")
    assert all(not e["wishes"] for e in (await _events(caller, "list"))[1:])


async def test_a_busy_caller_closes_the_question(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, clock: Clock
) -> None:
    """It comes again after the usual wait, without the longer break."""
    caller, callee, manager = await _home(hass, hass_ws_client)
    await _asked(hass, clock, caller, callee)
    manager.set_station_presence("kid", "dnd")
    await _pass(hass, clock, 10)
    assert len(await _events(callee, "close")) == 1
    assert (await _list(callee))["question"] is None
    manager.set_station_presence("kid", "online")
    await _pass(hass, clock, 140)
    assert len(await _events(callee, "ask")) == 2


async def test_two_stations_say_now(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, clock: Clock
) -> None:
    """The second one keeps its wish instead of hearing a busy tone."""
    caller, callee, _ = await _home(hass, hass_ws_client)
    mum = await _card(hass_ws_client, "mum", "Kitchen")
    first = (await _wish(caller))["result"]["wish_id"]
    second = (await _wish(caller, target="mum"))["result"]["wish_id"]
    await _pass(hass, clock, 130)
    assert (await _answer(callee, first, "now"))["result"]["call"]
    answer = await _answer(mum, second, "now")
    assert answer["error"]["code"] == "wish_waiting"
    assert [w["wish_id"] for w in (await _list(caller))["wishes"]] == [second]
    await _pass(hass, clock, 160)
    assert len(await _events(mum, "ask")) == 2


async def test_losing_the_right_to_call_closes_the_question(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, clock: Clock
) -> None:
    """The name of the caller does not stay on the screen."""
    caller, callee, manager = await _home(hass, hass_ws_client)
    await _asked(hass, clock, caller, callee)
    dad = manager.get_station("dad")
    assert dad is not None
    dad.user_id = "restricted"
    manager.access._areas["restricted"] = frozenset({"chat"})
    await _pass(hass, clock, 10)
    assert len(await _events(callee, "close")) == 1


async def test_damaged_store(
    hass: HomeAssistant, hass_storage: dict[str, dict]
) -> None:
    """A list instead of an object must not stop the integration."""
    hass_storage[WISH_STORE_KEY] = {
        "version": 1, "key": WISH_STORE_KEY, "data": ["nonsense"]
    }
    await _setup(hass)
    assert require_runtime_data(hass).session_manager.call_wishes._wishes == {}
