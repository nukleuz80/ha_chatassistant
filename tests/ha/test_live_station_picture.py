"""Stations carry the caller's HA person picture for the ring card (G3)."""
from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def test_station_list_has_person_picture_not_user_id(
    hass: HomeAssistant, hass_ws_client: Any, hass_admin_user: Any
) -> None:
    """A local station gets its user's person picture; the user id never leaves."""
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN, data={}, options={"ai_summary": False}, unique_id=DOMAIN
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await _card(hass_ws_client, "st_a", "Flur")
    manager = hass.data[DOMAIN]["session_manager"]
    user_id = manager.get_station("st_a").user_id
    assert user_id

    # No person yet: no picture
    station = next(s for s in manager.list_stations() if s["station_id"] == "st_a")
    assert station["picture"] is None

    hass.states.async_set(
        "person.test",
        "home",
        {"user_id": user_id, "entity_picture": "/api/image/serve/abc/512x512"},
    )
    hass.states.async_set(
        "person.other", "home", {"user_id": "someone-else", "entity_picture": "/x.png"}
    )
    station = next(s for s in manager.list_stations() if s["station_id"] == "st_a")
    assert station["picture"] == "/api/image/serve/abc/512x512"
    assert "user_id" not in station
    assert user_id not in str(manager.list_stations())
