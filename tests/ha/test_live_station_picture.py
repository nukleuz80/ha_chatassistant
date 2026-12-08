"""Caller pictures are delivered only to recipients with entity read access."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser
from test_live_transcripts import DOMAIN, Card, _card

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

PERSON = "person.test_caller"
PICTURE = "/api/image/serve/test-caller/512x512"


@pytest.mark.parametrize(
    ("target_id", "guest_can_read_person"),
    [("st_guest", True), ("st_guest", False), ("all", False)],
    ids=["direct-allowed", "direct-denied", "broadcast-mixed"],
)
async def test_incoming_call_picture_respects_person_read_access(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_admin_user: MockUser,
    hass_read_only_user: MockUser,
    hass_read_only_access_token: str,
    target_id: str,
    guest_can_read_person: bool,
) -> None:
    """Only eligible ring events carry the picture; station metadata stays clean."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN, data={}, options={"ai_summary": False}, unique_id=DOMAIN
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    online = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_online_stations"
    )
    ringing = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_ringing"
    )
    assert online is not None
    assert ringing is not None
    read_policy = {online: {"read": True}, ringing: {"read": True}}
    if guest_can_read_person:
        read_policy[PERSON] = {"read": True}
    hass_read_only_user.mock_policy({"entities": {"entity_ids": read_policy}})
    hass.states.async_set(
        PERSON, "home", {"user_id": hass_admin_user.id, "entity_picture": PICTURE}
    )

    caller = await _card(hass_ws_client, "st_caller", "Flur")
    other = await _card(hass_ws_client, "st_other", "Küche")
    guest = Card(
        await hass_ws_client(access_token=hass_read_only_access_token), "st_guest"
    )
    registered = await guest.cmd(
        "chatassistant/register", station_id=guest.station_id, name="Gast"
    )
    assert registered["success"]
    subscribed = await guest.cmd(
        "chatassistant/subscribe_events", station_id=guest.station_id
    )
    assert subscribed["success"]

    offer = await caller.cmd(
        "chatassistant/call_offer",
        caller_id=caller.station_id,
        target_id=target_id,
        sdp={"type": "offer", "sdp": "test"},
    )
    assert offer["success"], offer
    await hass.async_block_till_done()
    await guest.drain()
    await other.drain()

    (guest_ring,) = guest.of("incoming_call")
    assert guest_ring["caller_id"] == caller.station_id
    if guest_can_read_person:
        assert guest_ring["caller_picture"] == PICTURE
    else:
        assert "caller_picture" not in guest_ring
    if target_id == "all":
        (other_ring,) = other.of("incoming_call")
        assert other_ring["caller_picture"] == PICTURE
    else:
        assert not other.of("incoming_call")

    station_lists = [registered["result"]["stations"]]
    station_lists.extend(event["stations"] for event in guest.of("stations_updated"))
    states_result = await guest.cmd("get_states")
    assert states_result["success"]
    states = {state["entity_id"]: state for state in states_result["result"]}
    assert (PERSON in states) == guest_can_read_person
    station_lists.append(states[online]["attributes"]["stations"])
    station_lists.append(states[ringing]["attributes"]["ringing_stations"])
    for stations in station_lists:
        assert any(station["station_id"] == caller.station_id for station in stations)
        assert all(
            "picture" not in station and "user_id" not in station
            for station in stations
        )
        assert PICTURE not in str(stations)
