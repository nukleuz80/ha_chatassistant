"""Disconnect grace period, active session resume, and v2.36.0 persistent dock checks."""
from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path
from typing import Any

from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from test_live_transcripts import DOMAIN, Card, _card

from custom_components.chatassistant.const import STATUS_CONNECTED, STATUS_IDLE
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util


async def _setup(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ai_summary": False, **options},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _wait_event(card: Card, kind: str) -> dict[str, Any]:
    await card.drain()
    matches = card.of(kind)
    assert matches, f"Expected event {kind!r}, got {[e.get('event_type') for e in card.events]}"
    return matches[-1]


async def _start_p2p_call(caller: Card, callee: Card) -> None:
    res = await caller.cmd(
        "chatassistant/call_offer",
        caller_id=caller.station_id,
        target_id=callee.station_id,
        call_mode="video",
        sdp={"type": "offer", "sdp": "v=0"},
    )
    assert res["success"], res
    offer = await _wait_event(callee, "incoming_call")
    assert offer["caller_id"] == caller.station_id

    ans = await callee.cmd(
        "chatassistant/call_answer",
        callee_id=callee.station_id,
        target_id=caller.station_id,
        accepted_mode="video",
        sdp={"type": "answer", "sdp": "v=0"},
    )
    assert ans["success"], ans
    answered = await _wait_event(caller, "call_answered")
    assert answered["callee_id"] == callee.station_id


async def test_call_survives_brief_ws_disconnect_and_resumes(
    hass: HomeAssistant,
    hass_ws_client: Any,
) -> None:
    """Mid-call WebSocket drops hold the station briefly so resume keeps the call alive."""
    await _setup(hass)
    mgr = hass.data[DOMAIN]["session_manager"]
    card_a = await _card(hass_ws_client, "st_a", "Kueche")
    card_b = await _card(hass_ws_client, "st_b", "Wohnzimmer")

    await _start_p2p_call(card_a, card_b)
    assert mgr.get_station("st_a").status == STATUS_CONNECTED
    assert mgr.get_station("st_b").current_peer_id == "st_a"

    # Drop station A's WebSocket as happens on brief mobile/network hiccups
    await card_a.ws.close()
    await hass.async_block_till_done()

    st_a = mgr.get_station("st_a")
    assert st_a is not None
    assert st_a.connection is None
    assert st_a.current_peer_id == "st_b"
    assert "st_a" in mgr._disconnect_timers
    assert mgr.get_station("st_b").current_peer_id == "st_a"
    await card_b.drain()
    assert not card_b.of("call_ended")

    # Reconnect and resume within the grace window
    card_a2 = Card(await hass_ws_client(hass), "st_a")
    reg = await card_a2.cmd("chatassistant/register", station_id="st_a", name="Kueche", resume=True)
    assert reg["success"]
    sub = await card_a2.cmd("chatassistant/subscribe_events", station_id="st_a")
    assert sub["success"]

    assert "st_a" not in mgr._disconnect_timers
    assert mgr.get_station("st_a").status == STATUS_CONNECTED
    assert mgr.get_station("st_a").current_peer_id == "st_b"

    # Signaling between resumed station and peer still works
    ice = await card_a2.cmd(
        "chatassistant/ice_candidate",
        sender_id="st_a",
        target_id="st_b",
        candidate={"candidate": "cand:1", "sdpMid": "0", "sdpMLineIndex": 0},
    )
    assert ice["success"]
    ev_ice = await _wait_event(card_b, "ice_candidate")
    assert ev_ice["sender_id"] == "st_a"


async def test_expired_grace_window_cleanly_ends_call(
    hass: HomeAssistant,
    hass_ws_client: Any,
    freezer: Any,
) -> None:
    """If a dropped station fails to return within the grace window, the peer hangs up cleanly."""
    await _setup(hass)
    mgr = hass.data[DOMAIN]["session_manager"]
    card_a = await _card(hass_ws_client, "st_a", "Flur")
    card_b = await _card(hass_ws_client, "st_b", "Buero")

    await _start_p2p_call(card_a, card_b)
    await card_a.ws.close()
    await hass.async_block_till_done()
    assert "st_a" in mgr._disconnect_timers

    # Jump past the 30 s grace window (5 s before v2.59.0)
    freezer.move_to(dt_util.utcnow() + timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert mgr.get_station("st_a") is None
    ended = await _wait_event(card_b, "call_ended")
    assert ended["reason"] == "peer_disconnected"
    assert mgr.get_station("st_b").status == STATUS_IDLE


async def test_conference_resume_and_user_isolation_and_idle_cleanup(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: Any,
) -> None:
    """Conferences resume safely, foreign users cannot hijack a session, idle stations drop immediately."""
    await _setup(hass)
    mgr = hass.data[DOMAIN]["session_manager"]
    card_a = await _card(hass_ws_client, "st_a", "Salon")
    card_b = await _card(hass_ws_client, "st_b", "Terasse")

    join_a = await card_a.cmd("chatassistant/conference_join", station_id="st_a", conference_id="hauskonferenz")
    join_b = await card_b.cmd("chatassistant/conference_join", station_id="st_b", conference_id="hauskonferenz")
    assert join_a["success"] and join_b["success"]

    # Station A drops WS while in conference, same user resumes seamlessly
    await card_a.ws.close()
    await hass.async_block_till_done()
    assert "st_a" in mgr._disconnect_timers
    assert mgr.get_station("st_a").conference_id == "hauskonferenz"

    card_a2 = Card(await hass_ws_client(hass), "st_a")
    reg_same = await card_a2.cmd("chatassistant/register", station_id="st_a", name="Salon", resume=True)
    assert reg_same["success"]
    assert "st_a" not in mgr._disconnect_timers
    assert mgr.get_station("st_a").conference_id == "hauskonferenz"

    # Now drop station A again and verify a DIFFERENT HA user cannot hijack its open session
    await card_a2.ws.close()
    await hass.async_block_till_done()
    assert "st_a" in mgr._disconnect_timers

    foreign = Card(await hass_ws_client(hass, hass_read_only_access_token), "st_a")
    reg_foreign = await foreign.cmd("chatassistant/register", station_id="st_a", name="Fake", resume=True)
    assert reg_foreign["success"]
    assert mgr.get_station("st_a").conference_id is None

    # Idle disconnect removes station immediately with no grace timer left behind
    await foreign.ws.close()
    await hass.async_block_till_done()
    assert mgr.get_station("st_a") is None
    assert not mgr._disconnect_timers


def test_card_bundle_has_persistent_call_dock_and_version() -> None:
    """Frontend card defines lazy runtime, floating dock, preview isolation & synced version."""
    import re

    repo_root = Path(__file__).resolve().parents[2]
    manifest = json.loads((repo_root / "custom_components/chatassistant/manifest.json").read_text(encoding="utf-8"))
    ver = manifest["version"]
    # Version numbers restarted at 1.0.0 (20.12.2026); only the format is checked.
    assert re.fullmatch(r"\d+\.\d+\.\d+(-(rc|beta)\.\d+)?", ver)

    js_path = repo_root / "custom_components/chatassistant/cards/chatassistant-card.js"
    src = js_path.read_text(encoding="utf-8")
    m = re.search(r"const CA_VERSION = '([^']+)';", src)
    assert m is not None and m.group(1) == ver

    for required in [
        "CA_SHARED_PROPS",
        "class ChatAssistantRuntime",
        "class ChatAssistantDock extends HTMLElement",
        "customElements.define('chatassistant-dock', ChatAssistantDock)",
        "function caIsPreviewCard",
        "attachPhoneAudio(stream)",
        "_broadcastSync(",
        "chatassistant_rejoin_conf",
        "window.addEventListener('pagehide'",
        "resume:",
        "v${CA_VERSION} geladen",
    ]:
        assert required in src, f"Missing marker in chatassistant-card.js: {required}"


async def test_ring_deadline_survives_reload(
    hass: HomeAssistant,
    hass_ws_client: Any,
    freezer: Any,
) -> None:
    """An unanswered call still ends after a reload, on its original schedule."""
    entry = await _setup(hass)
    mgr = hass.data[DOMAIN]["session_manager"]
    card_a = await _card(hass_ws_client, "st_a", "Flur")
    await _card(hass_ws_client, "st_b", "Buero")
    res = await card_a.cmd(
        "chatassistant/call_offer",
        caller_id="st_a",
        target_id="st_b",
        call_mode="audio",
        sdp={"type": "offer", "sdp": "v=0"},
    )
    assert res["success"], res
    assert "st_a" in mgr._ring_timers
    freezer.move_to(dt_util.utcnow() + timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert mgr.get_station("st_b").current_peer_id == "st_a"
    # The 45 s count on from where they were, the reload does not restart them.
    freezer.move_to(dt_util.utcnow() + timedelta(seconds=16))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert mgr.get_station("st_a").current_peer_id is None
    assert mgr.get_station("st_b").status == STATUS_IDLE
    assert not mgr._ring_timers


async def test_grace_deadline_survives_reload(
    hass: HomeAssistant,
    hass_ws_client: Any,
    freezer: Any,
) -> None:
    """A station that dropped before a reload still leaves its call afterwards."""
    entry = await _setup(hass)
    mgr = hass.data[DOMAIN]["session_manager"]
    card_a = await _card(hass_ws_client, "st_a", "Flur")
    card_b = await _card(hass_ws_client, "st_b", "Buero")
    await _start_p2p_call(card_a, card_b)
    await card_a.ws.close()
    await hass.async_block_till_done()
    assert "st_a" in mgr._disconnect_timers
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert mgr.get_station("st_a") is not None
    freezer.move_to(dt_util.utcnow() + timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert mgr.get_station("st_a") is None
    ended = await _wait_event(card_b, "call_ended")
    assert ended["reason"] == "peer_disconnected"
    assert not mgr._disconnect_timers


async def test_deadlines_paused_while_unloaded(
    hass: HomeAssistant,
    hass_ws_client: Any,
    freezer: Any,
) -> None:
    """Nothing fires while the entry is unloaded; an overdue deadline ends at setup."""
    entry = await _setup(hass)
    mgr = hass.data[DOMAIN]["session_manager"]
    card_a = await _card(hass_ws_client, "st_a", "Flur")
    card_b = await _card(hass_ws_client, "st_b", "Buero")
    await _start_p2p_call(card_a, card_b)
    await card_a.ws.close()
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.move_to(dt_util.utcnow() + timedelta(seconds=60))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert mgr.get_station("st_a") is not None
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # Overdue: due at once, on the next tick of the loop.
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert mgr.get_station("st_a") is None
    assert not mgr._disconnect_timers


async def test_register_tells_whether_the_call_still_exists(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A card that was offline learns that the caller hung up meanwhile."""
    await _setup(hass)
    caller = await _card(hass_ws_client, "st_a", "Handy")
    callee = await _card(hass_ws_client, "st_b", "Kueche")
    register = {"station_id": "st_b", "name": "Kueche", "resume": True}

    async def ring() -> None:
        res = await caller.cmd(
            "chatassistant/call_offer",
            caller_id="st_a",
            target_id="st_b",
            call_mode="audio",
            sdp={"type": "offer", "sdp": "v=0"},
        )
        assert res["success"], res

    await ring()
    await callee.ws.close()
    await hass.async_block_till_done()
    callee = Card(await hass_ws_client(hass), "st_b")
    res = await callee.cmd("chatassistant/register", **register)
    assert res["result"]["in_call"] is True

    await callee.ws.close()
    await hass.async_block_till_done()
    await caller.cmd("chatassistant/call_end", sender_id="st_a", target_id="st_b")
    callee = Card(await hass_ws_client(hass), "st_b")
    res = await callee.cmd("chatassistant/register", **register)
    assert res["result"]["in_call"] is False
