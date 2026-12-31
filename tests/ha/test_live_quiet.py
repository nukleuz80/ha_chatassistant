"""Quiet mode per station in a real Home Assistant (v2.31.0).

A quiet station still gets the call, but the Echo announcement is skipped and
the push arrives without sound. Checked: websocket command and station list,
switch per station, service with durations, the end after the chosen time,
ring-all with one quiet station, storage and the unknown station error.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from test_live_call_log import SDP, _setup
from test_live_push import Phones, _user_id
from test_live_transcripts import Card, _card

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

pytestmark = pytest.mark.usefixtures("german")

DOMAIN = "chatassistant"


def _switch(hass: HomeAssistant, station_id: str) -> str:
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    entity_id = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, f"{entry.entry_id}_quiet_{station_id}"
    )
    assert entity_id, f"no quiet switch for {station_id}"
    return entity_id


def _mine(card: Card, station_id: str) -> dict[str, Any]:
    lists = card.of("stations_updated")
    assert lists
    return next(s for s in lists[-1]["stations"] if s["station_id"] == station_id)


async def _env(hass: HomeAssistant, hass_ws_client: Any) -> tuple[Card, Card, list[str], Phones]:
    said: list[str] = []

    async def fake_alexa(call: ServiceCall) -> None:
        said.append(call.data["message"])

    hass.services.async_register("notify", "alexa_media_echo_kuche", fake_alexa)
    entry = await _setup(hass, announce_echos=["media_player.echo_kuche"])
    a = await _card(hass_ws_client, "st_a", "Küche")
    b = await _card(hass_ws_client, "st_b", "Flur")
    phones = Phones(hass)
    phones.add("Jan Handy", "mobile_app_jan_handy", await _user_id(hass, b), "iOS")
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "push_targets": ["mobile_app_jan_handy"]}
    )
    await hass.async_block_till_done()
    return a, b, said, phones


async def test_quiet_rings_without_sound_and_ends(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], freezer: Any
) -> None:
    a, b, said, phones = await _env(hass, hass_ws_client)
    switch_b = _switch(hass, "st_b")
    assert hass.states.get(switch_b).state == "off"

    # Only the own station: another connection may not switch it
    denied = await a.cmd("chatassistant/set_quiet", station_id="st_b", duration="1h")
    assert not denied["success"]
    res = await b.cmd("chatassistant/set_quiet", station_id="st_b", duration="1h")
    assert res["success"] and res["result"]["quiet"] is True, res
    assert abs(res["result"]["quiet_until"] - (dt_util.utcnow().timestamp() + 3600)) < 5
    await hass.async_block_till_done()
    await b.drain()
    assert _mine(b, "st_b")["quiet"] is True
    state = hass.states.get(switch_b)
    assert state.state == "on" and state.attributes["until"], state

    # The call still arrives, but silently
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP, call_mode="audio"))["success"]
    await hass.async_block_till_done()
    await b.drain()
    assert b.of("incoming_call")
    assert said == []
    (push,) = phones.pushes()
    assert push["data"]["push"] == {"sound": "none", "interruption-level": "passive"}
    assert push["data"]["channel"] == "ChatAssistant lautlos" and "priority" not in push["data"]
    assert (await a.cmd("chatassistant/call_end", sender_id="st_a", target_id="st_b"))["success"]
    await hass.async_block_till_done()

    # One hour later quiet mode is over by itself
    freezer.tick(timedelta(hours=1, seconds=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(switch_b).state == "off"
    await b.drain()
    assert _mine(b, "st_b")["quiet"] is False

    phones.sent.clear()
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="st_b", sdp=SDP, call_mode="audio"))["success"]
    await hass.async_block_till_done()
    assert said == ["Anruf von Küche für Flur"], said
    (push,) = phones.pushes()
    assert push["data"]["push"] == {"interruption-level": "time-sensitive"}
    assert (await a.cmd("chatassistant/call_end", sender_id="st_a", target_id="st_b"))["success"]
    await hass.async_block_till_done()


async def test_quiet_switch_service_and_ring_all(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any], freezer: Any
) -> None:
    a, _b, said, _phones = await _env(hass, hass_ws_client)
    c = await _card(hass_ws_client, "st_c", "Bad")
    await hass.async_block_till_done()
    switch_b, switch_c = _switch(hass, "st_b"), _switch(hass, "st_c")

    # Switch on: until switched off
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch_b}, blocking=True)
    state = hass.states.get(switch_b)
    assert state.state == "on" and state.attributes["until"] is None

    # Ring-all: Bad is not quiet, so the house hears it
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="all", sdp=SDP))["success"]
    await hass.async_block_till_done()
    assert len(said) == 1
    assert (await a.cmd("chatassistant/call_end", sender_id="st_a", target_id="all"))["success"]
    await hass.async_block_till_done()

    # Everyone quiet: no announcement, the cards still ring
    await hass.services.async_call(
        DOMAIN, "set_quiet", {"station_id": "st_c", "minutes": 30}, blocking=True
    )
    assert hass.states.get(switch_c).state == "on"
    said.clear()
    assert (await a.cmd("chatassistant/call_offer", caller_id="st_a", target_id="all", sdp=SDP))["success"]
    await hass.async_block_till_done()
    await c.drain()
    assert said == [] and c.of("incoming_call")
    assert (await a.cmd("chatassistant/call_end", sender_id="st_a", target_id="all"))["success"]
    await hass.async_block_till_done()

    # Until 7 o'clock, then off again via the service
    await hass.services.async_call(
        DOMAIN, "set_quiet", {"station_id": "st_b", "duration": "morning"}, blocking=True
    )
    until = dt_util.parse_datetime(hass.states.get(switch_b).attributes["until"])
    local = dt_util.as_local(until)
    assert (local.hour, local.minute) == (7, 0) and until > dt_util.utcnow()
    await hass.services.async_call(
        DOMAIN, "set_quiet", {"station_id": "st_b", "duration": "off"}, blocking=True
    )
    assert hass.states.get(switch_b).state == "off"

    # Stored, the known stations too
    freezer.tick(timedelta(seconds=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    stored = hass_storage["chatassistant.quiet"]["data"]
    assert set(stored["stations"]) == {"st_a", "st_b", "st_c"}
    assert set(stored["quiet"]) == {"st_c"}

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "set_quiet", {"station_id": "st_nope"}, blocking=True
        )


async def test_quiet_for_offline_station_and_rename(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    hass_storage["chatassistant.quiet"] = {
        "version": 1,
        "key": "chatassistant.quiet",
        "data": {
            "quiet": {"st_tablet": None},
            "stations": {"st_tablet": {"name": "Wandtablet", "seen": dt_util.utcnow().timestamp()}},
        },
    }
    await _setup(hass)
    switch = _switch(hass, "st_tablet")
    assert hass.states.get(switch).state == "on"
    assert hass.states.get(switch).attributes["connected"] is False
    # Offline but known: the service still works
    await hass.services.async_call(
        DOMAIN, "set_quiet", {"station_id": "st_tablet", "duration": "off"}, blocking=True
    )
    assert hass.states.get(switch).state == "off"

    # The tablet comes back with a new name: the switch keeps its entity id
    tablet = await _card(hass_ws_client, "st_tablet", "Flur-Tablet")
    await hass.async_block_till_done()
    await hass.async_block_till_done()
    assert _switch(hass, "st_tablet") == switch
    assert "Flur-Tablet" in hass.states.get(switch).attributes["friendly_name"]
    await tablet.drain()
    assert _mine(tablet, "st_tablet")["quiet"] is False


async def test_quiet_cleanup_on_start_and_deletion(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Prune stale and orphaned data, keeping a recent offline switch."""
    key = "chatassistant.quiet"
    now = dt_util.utcnow().timestamp()
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {
            "stations": {
                "old": {"name": "Tablet", "seen": now - 31 * 86400},
                "recent": {
                    "name": "Tablet",
                    "label": "Tablet (User)",
                    "seen": now - 29 * 86400,
                },
            },
            "quiet": {"old": None, "recent": None, "orphan": None},
        },
    }
    entry = await _setup(hass)
    store = entry.runtime_data.session_manager.quiet
    await store.async_flush()
    data = hass_storage[key]["data"]
    assert set(data["stations"]) == set(data["quiet"]) == {"recent"}
    switch = _switch(hass, "recent")
    assert hass.states.get(switch).state == "on"
    assert "User" not in hass.states.get(switch).attributes["friendly_name"]
    registry = er.async_get(hass)
    # Simulate a leftover registry entry from before cleanup.
    stale = registry.async_get_or_create(
        "switch", DOMAIN, f"{entry.entry_id}_quiet_old", config_entry=entry
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(stale.entity_id) is None
    assert _switch(hass, "recent") == switch
    registry.async_remove(switch)
    await hass.async_block_till_done()
    await store.async_flush()
    assert hass_storage[key]["data"] == {"stations": {}, "quiet": {}}
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert registry.async_get(switch) is None


async def test_quiet_active_and_expired(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """A long-lived connection survives cleanup, a disconnected one ages out."""
    entry = await _setup(hass)
    manager = entry.runtime_data.session_manager
    await _card(hass_ws_client, "active", "Desk")
    await _card(hass_ws_client, "old", "Tablet")
    await hass.async_block_till_done()
    active, old = _switch(hass, "active"), _switch(hass, "old")
    manager.set_station_quiet("old", "always")
    manager.unregister_station("old")
    await hass.async_block_till_done()
    assert hass.states.get(old).state == "on"
    freezer.tick(timedelta(days=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert _switch(hass, "active") == active
    assert er.async_get(hass).async_get(old) is None
    assert hass.states.get(old) is None
    assert set(manager.quiet.stations) == {"active"}
    assert not manager.quiet.quiet


async def test_quiet_unique_labels_and_reload(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Use station labels, including the user only when allowed."""
    entry = await _setup(hass, show_user_name=True)
    manager = entry.runtime_data.session_manager
    ids = ("one_123456", "two_123456")
    await _card(hass_ws_client, ids[0], "Tablet")
    await hass.async_block_till_done()
    first = _switch(hass, ids[0])
    label = manager.get_station(ids[0]).label
    assert label.startswith("Tablet (")
    assert label in hass.states.get(first).attributes["friendly_name"]
    await _card(hass_ws_client, ids[1], "Tablet")
    await hass.async_block_till_done()
    switches = [_switch(hass, sid) for sid in ids]
    assert switches[0] == first
    names = {hass.states.get(eid).attributes["friendly_name"] for eid in switches}
    assert len(names) == 2
    assert all(f"{label} [123456" in name for name in names)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert [_switch(hass, sid) for sid in ids] == switches
    assert {hass.states.get(eid).attributes["friendly_name"] for eid in switches} == names
    registry = er.async_get(hass)
    assert {
        item.entity_id
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
        if item.domain == "switch" and item.translation_key == "quiet"
    } == set(switches)
    manager.unregister_station(ids[1])
    manager.quiet.forget({ids[1]})
    await hass.async_block_till_done()
    assert registry.async_get(switches[1]) is None
    assert "[" not in hass.states.get(first).attributes["friendly_name"]
