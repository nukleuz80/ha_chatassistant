"""Wall tablets wake through Browser Mod, which stays entirely optional."""
from __future__ import annotations

from collections.abc import Generator
from datetime import timedelta
import time
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)
from test_live_call_log import SDP, _setup
from test_live_transcripts import _card

from custom_components.chatassistant.doorbell import DoorbellProfile
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

CARD = "/tablet/intercom"
SENSOR = "sensor.hall_browser_path"
OPTIONS = {"tablet_wake": {"stations": {"hall": "wall-1"}, "back": True}}
PROFILE = DoorbellProfile.from_dict(
    {"id": "front", "name": "Front", "presentation": {"timeout_s": 60}}
)


@pytest.fixture(autouse=True)
def card_path() -> Generator[AsyncMock]:
    with patch(
        "custom_components.chatassistant.tablet_wake.async_card_path",
        AsyncMock(return_value=CARD),
    ) as path:
        yield path


def _browser(hass: HomeAssistant, page: str = "/lovelace/0") -> list[ServiceCall]:
    """A connected Browser Mod browser; navigating changes its path sensor."""
    hass.config.components.add("browser_mod")
    entry = MockConfigEntry(domain="browser_mod")
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={("browser_mod", "wall-1")},
        name="Hall tablet",
    )
    for domain, name, object_id in (
        ("light", "Screen", "hall_screen"),
        ("sensor", "Browser_path", "hall_browser_path"),
    ):
        er.async_get(hass).async_get_or_create(
            domain, "browser_mod", f"wall-1-{name}",
            suggested_object_id=object_id, device_id=device.id,
        )
    hass.states.async_set("light.hall_screen", "off")
    hass.states.async_set(SENSOR, page)
    calls = async_mock_service(hass, "light", "turn_on")

    async def navigate(call: ServiceCall) -> None:
        calls.append(call)
        hass.states.async_set(SENSOR, call.data["path"].partition("?")[0])

    hass.services.async_register("browser_mod", "navigate", navigate)
    return calls


def _pages(calls: list[ServiceCall]) -> list[str]:
    assert all(c.data["browser_id"] == "wall-1" for c in calls if c.service == "navigate")
    return [c.data["path"] for c in calls if c.service == "navigate"]


async def _later(hass: HomeAssistant, freezer: Any, seconds: float) -> None:
    freezer.tick(seconds)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()


async def _call(caller: Any, callee: str) -> str:
    result = await caller.cmd(
        "chatassistant/call_offer", caller_id=caller.station_id, target_id=callee,
        call_mode="audio", sdp=SDP,
    )
    assert result["success"], result
    return str(result["result"]["session_id"])


async def test_call_wakes_and_returns(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    calls = _browser(hass)
    entry = await _setup(hass, **OPTIONS)
    manager = entry.runtime_data.session_manager
    hall = await _card(hass_ws_client, "hall", "Hall")
    kitchen = await _card(hass_ws_client, "kitchen", "Kitchen")

    await _call(hall, "kitchen")
    await hass.async_block_till_done()
    assert calls == [], "an outgoing call is no reason to move the own page"
    manager.end_call("hall")
    await _call(kitchen, "hall")
    await hass.async_block_till_done()
    assert calls[0].data["entity_id"] == "light.hall_screen"
    assert _pages(calls) == [CARD]

    await _later(hass, freezer, 10)
    assert _pages(calls) == [CARD], "stays while it rings"
    manager.end_call("kitchen")
    await hass.async_block_till_done()
    await _later(hass, freezer, 6)
    assert _pages(calls) == [CARD, "/lovelace/0"]


async def test_doorbell_opens_camera_and_stays_for_the_question(
    hass: HomeAssistant, freezer: Any
) -> None:
    calls = _browser(hass)
    entry = await _setup(hass, **OPTIONS)
    tablets = entry.runtime_data.session_manager.tablets
    entry.runtime_data.session_manager._deliver_doorbell(PROFILE, {})
    await hass.async_block_till_done()
    assert _pages(calls) == [f"{CARD}?ca_tab=cam%3Afront"]
    await _later(hass, freezer, 55)
    tablets.doorbell(PROFILE, 15)
    await hass.async_block_till_done()
    await _later(hass, freezer, 10)
    assert len(_pages(calls)) == 1
    await _later(hass, freezer, 6)
    assert _pages(calls)[1:] == ["/lovelace/0"]

    other = DoorbellProfile.from_dict(
        {"id": "back", "name": "Back", "presentation": {"target_stations": ["office"]}}
    )
    calls.clear()
    tablets.doorbell(other)
    await hass.async_block_till_done()
    assert calls == []


async def test_leaves_the_tablet_alone(
    hass: HomeAssistant, freezer: Any, card_path: AsyncMock
) -> None:
    calls = _browser(hass)
    entry = await _setup(hass, **OPTIONS)
    manager = entry.runtime_data.session_manager
    tablets = manager.tablets

    async def ring() -> list[str]:
        calls.clear()
        tablets.doorbell(PROFILE)
        await hass.async_block_till_done()
        return _pages(calls)

    # Somebody opened another page meanwhile.
    assert len(await ring()) == 1
    hass.states.async_set(SENSOR, "/energy")
    await _later(hass, freezer, 61)
    assert len(_pages(calls)) == 1

    # Already on the card, or the card is on no dashboard: only the screen.
    hass.states.async_set(SENSOR, CARD)
    assert await ring() == []
    assert [c.service for c in calls] == ["turn_on"]
    hass.states.async_set(SENSOR, "/energy")
    card_path.return_value = None
    assert await ring() == []
    card_path.return_value = CARD

    # A running baby monitor or call keeps its page.
    with patch.object(tablets, "_on_babyphone", return_value=True):
        assert await ring() == []
    with patch.object(tablets, "_status", return_value="in_call"):
        assert await ring() == []

    manager.quiet.set("hall", "always")
    assert await ring() == []
    assert calls == []
    manager.quiet.set("hall", "off")
    for presence in ("dnd", "invisible"):
        manager.presence.set_station("hall", presence)
        assert await ring() == []
        assert calls == []
    manager.presence.set_station("hall", "online")

    tablets.configure({"tablet_wake": {**OPTIONS["tablet_wake"], "back": False}})
    assert len(await ring()) == 1
    await _later(hass, freezer, 61)
    assert len(_pages(calls)) == 1


async def test_without_browser_mod_or_offline(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    calls = _browser(hass)
    entry = await _setup(hass, **OPTIONS)
    tablets = entry.runtime_data.session_manager.tablets
    hass.config.components.remove("browser_mod")
    tablets.doorbell(PROFILE)
    await hass.async_block_till_done()
    assert calls == []

    hass.config.components.add("browser_mod")
    for entity_id in ("light.hall_screen", SENSOR):
        hass.states.async_set(entity_id, "unavailable")
    tablets.doorbell(PROFILE)
    await hass.async_block_till_done()
    assert calls == []

    hass.states.async_set("light.hall_screen", "off")
    hass.states.async_set(SENSOR, "/energy")

    async def broken(_call: ServiceCall) -> None:
        raise HomeAssistantError("private")

    hass.services.async_register("light", "turn_on", broken)
    hass.services.async_register("browser_mod", "navigate", broken)
    tablets.doorbell(PROFILE)
    await hass.async_block_till_done()
    assert tablets._visits == {}
    assert not [r for r in caplog.records if r.levelname in ("WARNING", "ERROR") and "tablet" in r.name]


async def test_unload_stops_timers(hass: HomeAssistant) -> None:
    _browser(hass)
    entry = await _setup(hass, **OPTIONS)
    tablets = entry.runtime_data.session_manager.tablets
    tablets.doorbell(PROFILE)
    await hass.async_block_till_done()
    assert tablets._timers and tablets._visits["hall"].until > time.time()
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not tablets._timers


@pytest.mark.parametrize("pause", [0, 120])
async def test_reload_still_returns_to_the_previous_page(
    hass: HomeAssistant, freezer: Any, pause: int
) -> None:
    """Not after a long pause: by then somebody may have chosen the page."""
    calls = _browser(hass)
    entry = await _setup(hass, **OPTIONS)
    entry.runtime_data.session_manager.tablets.doorbell(PROFILE)
    await hass.async_block_till_done()
    opened = f"{CARD}?ca_tab=cam%3Afront"
    assert _pages(calls) == [opened]
    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.tick(pause)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _pages(calls) == [opened], "the doorbell time is not over"
    await _later(hass, freezer, 61)
    assert _pages(calls) == ([opened] if pause else [opened, "/lovelace/0"])


async def test_options_only_with_browser_mod(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    entry = await _setup(hass)
    await _card(hass_ws_client, "hall", "Hall")
    options = hass.config_entries.options

    async def menu() -> Any:
        flow = await options.async_init(entry.entry_id)
        return await options.async_configure(flow["flow_id"], {"next_step_id": "house"})

    assert "tablet_wake" not in (await menu())["menu_options"]
    _browser(hass)

    async def save(**values: Any) -> dict[str, Any]:
        house = await menu()
        assert house["menu_options"][-2:] == ["tablet_wake", "init"]
        form = await options.async_configure(
            house["flow_id"], {"next_step_id": "tablet_wake"}
        )
        assert form["type"] is FlowResultType.FORM
        placeholders.append(form["description_placeholders"]["assigned"])
        done = await options.async_configure(form["flow_id"], {"return_page": True, **values})
        assert done["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        return dict(entry.options["tablet_wake"])

    placeholders: list[str] = []
    assert await save(station="hall", browser="wall-1") == OPTIONS["tablet_wake"]
    assert await save(return_page=False) == {"stations": {"hall": "wall-1"}, "back": False}
    assert await save(station="hall") == {"stations": {}, "back": True}
    assert placeholders[0] == "–"
    assert placeholders[1].startswith("- Hall") and placeholders[1].endswith("→ Hall tablet")

    # Removed while the form is open
    house = await menu()
    hass.config.components.remove("browser_mod")
    result = await options.async_configure(house["flow_id"], {"next_step_id": "tablet_wake"})
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "browser_mod_missing")


async def test_qr_doorbell_wakes_the_chosen_tablet(
    hass: HomeAssistant, freezer: Any
) -> None:
    calls = _browser(hass)
    entry = await _setup(hass, **OPTIONS)
    signs = entry.runtime_data.session_manager.door_signs
    other = await signs.async_save_sign(None, name="Garden", stations=["kitchen"], paused=False)
    signs.ring(other, "audio", None)
    await hass.async_block_till_done()
    assert calls == [], "the sign is for another device"

    sign = await signs.async_save_sign(None, name="Front", stations=["hall"], paused=False)
    signs.ring(sign, "audio", None)
    await hass.async_block_till_done()
    assert calls[0].data["entity_id"] == "light.hall_screen"
    assert _pages(calls) == [CARD]
    await _later(hass, freezer, 50)
    assert _pages(calls) == [CARD], "stays while the visitor waits"
    await _later(hass, freezer, 15)
    assert _pages(calls) == [CARD, "/lovelace/0"]


async def test_card_shows_and_changes_the_assignment(
    hass: HomeAssistant, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    _browser(hass)
    entry = await _setup(hass, **OPTIONS)
    admin = await _card(hass_ws_client, "kitchen", "Kitchen")

    async def get(station_id: str) -> Any:
        return (
            await admin.cmd("chatassistant/tablet_wake/get", station_id=station_id)
        )["result"]

    async def save(station_id: str, browser: str) -> bool:
        result = await admin.cmd(
            "chatassistant/tablet_wake/save",
            station_id=station_id, browser=browser, back=False,
        )
        await hass.async_block_till_done()
        return bool(result["success"])

    browsers = {"wall-1": "Hall tablet"}
    assert await get("hall") == {"browser": "wall-1", "back": True, "browsers": browsers}
    assert (await get("kitchen"))["browser"] == ""
    assert not await save("kitchen", "unknown")
    assert not await save("nobody", "wall-1")
    assert entry.options["tablet_wake"] == OPTIONS["tablet_wake"]

    assert await save("kitchen", "wall-1")
    assert entry.options["tablet_wake"] == {
        "stations": {"hall": "wall-1", "kitchen": "wall-1"}, "back": False,
    }
    tablets = entry.runtime_data.session_manager.tablets
    assert tablets._browsers["kitchen"] == "wall-1", "active without a restart"
    assert await save("hall", "")
    assert entry.options["tablet_wake"]["stations"] == {"kitchen": "wall-1"}

    guest = await hass_ws_client(hass, hass_read_only_access_token)
    for number, data in enumerate(
        (
            {"type": "chatassistant/tablet_wake/get"},
            {"type": "chatassistant/tablet_wake/save", "browser": "", "back": True},
        ),
        1,
    ):
        await guest.send_json({"id": number, "station_id": "kitchen", **data})
        assert (await guest.receive_json())["error"]["code"] == "unauthorized"


async def test_card_without_browser_mod(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await _setup(hass)
    admin = await _card(hass_ws_client, "kitchen", "Kitchen")
    result = await admin.cmd("chatassistant/tablet_wake/get", station_id="kitchen")
    assert result["result"] == {"browser": "", "back": True, "browsers": {}}
