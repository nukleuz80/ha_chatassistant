"""Presence modes (online, away, dnd, invisible), select entity and service (v2.35.2)."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from test_live_friends import B_URL, KEY, SDP
from test_live_transcripts import DOMAIN, _card

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util


def _select_entity(hass: HomeAssistant, entry_id: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(
        "select", DOMAIN, f"{entry_id}_hub_presence"
    )
    assert entity_id
    return entity_id


async def test_presence_invisible_hides_status_and_blocks_incoming_calls(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client_no_auth: Any,
    aioclient_mock: Any,
) -> None:
    """Invisible mode hides online status, omits location_name, and refuses incoming calls."""
    aioclient_mock.post(f"{B_URL}/api/chatassistant/remote_signal", json={"status": "ok"})
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, "my_nabu_url": "https://me.ui.nabu.casa"},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    card = await _card(hass_ws_client, "st_a", "Flur")
    manager = hass.data[DOMAIN]["session_manager"]
    friend = manager.friends.add("Alex", B_URL, "f" * 40, None)
    manager.sync_friend_stations()
    await hass.async_block_till_done()

    http = await hass_client_no_auth()
    url = "/api/chatassistant/remote_signal"
    headers = {KEY: "f" * 40}

    # Normal ping: minimal payload (no location_name, no remote_provider)
    ping_ok = await (await http.post(url, json={"action": "ping"}, headers=headers)).json()
    version = {k: ping_ok.pop(k) for k in ("version", "protocol", "min_protocol", "features")}
    assert ping_ok == {"status": "ok", "availability": "online", "state": "idle"}
    assert version["protocol"] == 1 and "chat" in version["features"]  # v2.49.0
    assert "name" not in ping_ok and "remote_provider" not in ping_ok

    # Switch hub to invisible via select entity
    sel_id = _select_entity(hass, entry.entry_id)
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": sel_id, "option": "invisible"},
        blocking=True,
    )
    assert hass.states.get(sel_id).state == "invisible"

    # External ping returns offline/hidden and incoming calls + conference invites are refused
    ping_hidden = await (await http.post(url, json={"action": "ping"}, headers=headers)).json()
    assert ping_hidden == {"status": "offline", "availability": "hidden"}

    offer = {
        "action": "call_offer",
        "caller_name": "Alex",
        "call_mode": "audio",
        "sdp": SDP,
        "session_id": "inv_1",
    }
    call_resp = await (await http.post(url, json=offer, headers=headers)).json()
    assert call_resp["status"] == "offline"
    conf_resp = await (
        await http.post(url, json={"action": "conf_invite", "inviter_name": "Alex"}, headers=headers)
    ).json()
    assert conf_resp["status"] == "offline"
    await card.drain()
    assert not card.of("incoming_call")
    assert not card.of("conference_invite")

    # Outgoing call while invisible still succeeds
    aioclient_mock.mock_calls.clear()
    out = await card.cmd(
        "chatassistant/call_offer",
        caller_id="st_a",
        target_id=friend.station_id,
        sdp=SDP,
        call_mode="audio",
    )
    assert out["success"], out
    await hass.async_block_till_done()
    assert any(c[2] and c[2].get("action") == "call_offer" for c in aioclient_mock.mock_calls)
    ended = await card.cmd(
        "chatassistant/call_end", sender_id="st_a", target_id=friend.station_id
    )
    assert ended["success"], ended

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_presence_away_timed_and_per_friend_hide(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client_no_auth: Any,
    aioclient_mock: Any,
) -> None:
    """Away expires cleanly after duration, and per-friend visibility hides status."""
    aioclient_mock.post(f"{B_URL}/api/chatassistant/remote_signal", json={"status": "ok"})
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, "away_behavior": "auto_reject"},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    card = await _card(hass_ws_client, "st_a", "Küche")
    manager = hass.data[DOMAIN]["session_manager"]
    friend = manager.friends.add("Oma", B_URL, "g" * 40, None)
    manager.sync_friend_stations()
    await hass.async_block_till_done()

    http = await hass_client_no_auth()
    url = "/api/chatassistant/remote_signal"
    headers = {KEY: "g" * 40}

    # Set hub away for 1h via service
    await hass.services.async_call(
        DOMAIN, "set_presence", {"presence": "away", "duration": "1h"}, blocking=True
    )
    ping_away = await (await http.post(url, json={"action": "ping"}, headers=headers)).json()
    assert {k: v for k, v in ping_away.items() if k not in ("version", "protocol", "min_protocol", "features")} == {
        "status": "ok", "availability": "away", "state": "away"
    }
    call_away = await (
        await http.post(
            url,
            json={"action": "call_offer", "call_mode": "audio", "sdp": SDP, "session_id": "a1"},
            headers=headers,
        )
    ).json()
    assert call_away["status"] == "away"

    # After 1h it returns to online automatically
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=1, seconds=5))
    await hass.async_block_till_done()
    assert manager.presence.hub() == "online"

    # Per-friend hide blocks only that friend while hub remains online
    upd = await card.cmd(
        "chatassistant/friends/update", friend_id=friend.friend_id, visibility="hide"
    )
    assert upd["success"], upd
    ping_hidden = await (await http.post(url, json={"action": "ping"}, headers=headers)).json()
    assert ping_hidden == {"status": "offline", "availability": "hidden"}

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
