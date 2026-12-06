"""v2.59.0: calls survive a Wi-Fi <-> mobile data switch."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

from test_live_reconnect import _setup, _start_p2p_call, _wait_event
from test_live_transcripts import DOMAIN, Card, _card

from custom_components.chatassistant.session_manager import (
    DISCONNECT_GRACE_SECONDS,
)
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from homeassistant.util import dt as dt_util

RESTART = {"type": "offer", "sdp": "v=0\r\na=ice-ufrag:new\r\n"}


async def test_grace_window_is_long_enough_for_a_network_switch(
    hass: HomeAssistant, hass_ws_client: Any, freezer: Any
) -> None:
    """20 s without Home Assistant still resumes the call."""
    assert DISCONNECT_GRACE_SECONDS >= 30
    await _setup(hass)
    mgr = hass.data[DOMAIN]["session_manager"]
    card_a = await _card(hass_ws_client, "st_a", "Handy")
    card_b = await _card(hass_ws_client, "st_b", "Kueche")
    await _start_p2p_call(card_a, card_b)

    await card_a.ws.close()
    await hass.async_block_till_done()
    freezer.move_to(dt_util.utcnow() + timedelta(seconds=20))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert mgr.get_station("st_a") is not None
    await card_b.drain()
    assert not card_b.of("call_ended")

    # Kitchen restarts ICE while the phone is still away: held, not lost
    res = await card_b.cmd(
        "chatassistant/renegotiate", sender_id="st_b", target_id="st_a", sdp=RESTART
    )
    assert res["success"] and res["result"]["success"] is True

    card_a2 = Card(await hass_ws_client(hass), "st_a")
    assert (await card_a2.cmd(
        "chatassistant/register", station_id="st_a", name="Handy", resume=True
    ))["success"]
    assert (await card_a2.cmd("chatassistant/subscribe_events", station_id="st_a"))["success"]
    held = await _wait_event(card_a2, "renegotiate")
    assert held["sender_id"] == "st_b"
    assert held["sdp"] == RESTART
    assert mgr.get_station("st_a").current_peer_id == "st_b"


async def test_renegotiate_only_between_call_partners(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Offer and answer reach the partner; strangers and bad SDP are refused."""
    await _setup(hass)
    card_a = await _card(hass_ws_client, "st_a", "Handy")
    card_b = await _card(hass_ws_client, "st_b", "Kueche")
    card_c = await _card(hass_ws_client, "st_c", "Bad")
    await _start_p2p_call(card_a, card_b)

    res = await card_a.cmd(
        "chatassistant/renegotiate", sender_id="st_a", target_id="st_b", sdp=RESTART
    )
    assert res["result"]["success"] is True
    ev = await _wait_event(card_b, "renegotiate")
    assert ev == {"event_type": "renegotiate", "sender_id": "st_a", "sdp": RESTART}

    answer = {"type": "answer", "sdp": "v=0"}
    res = await card_b.cmd(
        "chatassistant/renegotiate", sender_id="st_b", target_id="st_a", sdp=answer
    )
    assert res["result"]["success"] is True
    assert (await _wait_event(card_a, "renegotiate"))["sdp"] == answer

    # Not in the call: refused, nothing delivered
    res = await card_c.cmd(
        "chatassistant/renegotiate", sender_id="st_c", target_id="st_a", sdp=RESTART
    )
    assert res["result"]["success"] is False
    for bad in ({"type": "rollback", "sdp": ""}, {"type": "offer", "sdp": "x" * 40_000}):
        res = await card_a.cmd(
            "chatassistant/renegotiate", sender_id="st_a", target_id="st_b", sdp=bad
        )
        assert res["result"]["success"] is False


async def test_idle_station_events_are_not_held(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Only stations in a call keep events while away."""
    await _setup(hass)
    mgr = hass.data[DOMAIN]["session_manager"]
    card_a = await _card(hass_ws_client, "st_a", "Handy")
    await card_a.ws.close()
    await hass.async_block_till_done()
    assert mgr.send_to_station("st_a", {"event_type": "x"}) is False
    assert "st_a" not in mgr._held_events


def test_card_restarts_ice_instead_of_hanging_up() -> None:
    """The card negotiates a new path and waits 30 s before giving up."""
    card = (
        Path(__file__).parents[2]
        / "custom_components/chatassistant/cards/chatassistant-card.js"
    ).read_text(encoding="utf-8")
    assert "const CA_RECONNECT_MS = 30000;" in card
    assert "pc.createOffer({ iceRestart: true })" in card
    assert "type: 'chatassistant/renegotiate'" in card
    assert "event_type: 'signaling_resumed'" in card
    assert "case 'renegotiate':" in card
    assert "'RENEGO'" in card
    assert "Verbindung wird wiederhergestellt" in card
    assert "_widenIce(pc)" in card
    # The old instant hang-up on 'failed' is gone
    assert "if ((state === 'failed' || state === 'closed') && current())" not in card
