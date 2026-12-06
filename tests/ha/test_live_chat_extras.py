"""Chat extras in the conference in a real Home Assistant (v2.50.0).

Checked: reactions, typed/spoken and live status travel as cleaned `meta`
beside a conference message; a reaction or live status alone only reaches
cards from 2.50.0 on (older ones would show an empty bubble), real messages
reach everyone; junk in `meta` is dropped; partners learn the new feature.
"""
from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, Card

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def _card(hass_ws_client: Any, station_id: str, name: str, version: str | None) -> Card:
    card = Card(await hass_ws_client(), station_id)
    extra = {"version": version, "protocol": 1} if version else {}
    assert (await card.cmd("chatassistant/register", station_id=station_id, name=name, **extra))["success"]
    assert (await card.cmd("chatassistant/subscribe_events", station_id=station_id))["success"]
    assert (await card.cmd("chatassistant/conference_join", station_id=station_id))["success"]
    return card


async def test_conference_chat_extras(hass: HomeAssistant, hass_ws_client: Any) -> None:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={"ai_summary": False}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    a = await _card(hass_ws_client, "st_a", "Flur", "2.50.0")
    new = await _card(hass_ws_client, "st_b", "Küche", "2.50.1")
    old = await _card(hass_ws_client, "st_c", "Bad", "2.49.0")
    edit_card = await _card(hass_ws_client, "st_d", "Büro", "2.52.0")

    # A real message with id and "spoken" reaches everyone, meta cleaned
    res = await a.cmd(
        "chatassistant/chat_message", sender_id="st_a", target_id="all", text="Essen ist fertig",
        image=None, timestamp=1764675600123,
        meta={"mid": "a1b2c3d4e5f6", "via": "voice", "evil": "<script>"},
    )
    assert res["success"], res
    # Reaction alone and live status alone
    await a.cmd(
        "chatassistant/chat_message", sender_id="st_a", target_id="all", text=None, image=None,
        timestamp=1764675600200, meta={"react": {"mid": "a1b2c3d4e5f6", "emoji": "👍"}},
    )
    await a.cmd(
        "chatassistant/chat_message", sender_id="st_a", target_id="all", text=None, image=None,
        timestamp=1764675600300, meta={"act": "typing", "react": {"mid": "x", "emoji": "<b>"}},
    )
    await hass.async_block_till_done()
    await new.drain()
    await old.drain()

    # An edit only reaches cards from 2.52.0 on (2.50/2.51 would show an empty bubble)
    await a.cmd(
        "chatassistant/chat_message", sender_id="st_a", target_id="all", text=None, image=None,
        timestamp=1764675600400, meta={"edit": {"mid": "a1b2c3d4e5f6", "text": "Essen ist gleich fertig"}},
    )
    await hass.async_block_till_done()
    await new.drain()
    await edit_card.drain()
    edits = [m for m in edit_card.of("chat_message") if (m.get("meta") or {}).get("edit")]
    assert edits and edits[0]["meta"]["edit"]["text"] == "Essen ist gleich fertig", edit_card.events
    assert not [m for m in new.of("chat_message") if (m.get("meta") or {}).get("edit")]

    got_new = new.of("chat_message")
    got_old = old.of("chat_message")
    assert [m.get("meta") for m in got_new] == [
        {"mid": "a1b2c3d4e5f6", "via": "voice"},
        {"react": {"mid": "a1b2c3d4e5f6", "emoji": "👍"}},
        {"act": "typing"},
    ], got_new
    assert len(got_old) == 1 and got_old[0]["text"] == "Essen ist fertig", got_old

    for card in (a, new, old, edit_card):
        await card.cmd("chatassistant/conference_leave", station_id=card.station_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def test_partner_feature_and_meta_cleaning() -> None:
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from custom_components.chatassistant.const import PARTNER_FEATURES
    from custom_components.chatassistant.versioning import (
        clean_chat_meta,
        understands_chat_extras,
    )

    assert "chat_extras" in PARTNER_FEATURES
    assert understands_chat_extras("2.50.0") and understands_chat_extras("3.0.0-beta.1")
    assert not understands_chat_extras("2.49.9") and not understands_chat_extras(None)
    assert clean_chat_meta({"act": "dancing", "via": "fax"}) is None
    # Removing a reaction sends an empty emoji
    assert clean_chat_meta({"react": {"mid": "abcdef12", "emoji": ""}}) == {"react": {"mid": "abcdef12", "emoji": ""}}
    assert clean_chat_meta("x") is None
    # Message menu (v2.51.0): reply quote shortened, forwarded flag only as true
    long = "x" * 500
    meta = clean_chat_meta({"mid": "abcdef12", "reply": {"mid": "<bad>", "name": "Anna", "text": long}, "fwd": True})
    assert meta == {"mid": "abcdef12", "reply": {"mid": None, "name": "Anna", "text": "x" * 140}, "fwd": True}
    assert clean_chat_meta({"fwd": "yes", "reply": {"text": 3}}) is None
    # Stage 2 (v2.52.0)
    assert clean_chat_meta({"edit": {"mid": "abcdef12", "text": "  "}}) is None
    assert clean_chat_meta({"del": {"mid": "abcdef12"}, "pin": {"mid": ""}}) == {"del": {"mid": "abcdef12"}, "pin": {"mid": ""}}
    assert "chat_edit" in PARTNER_FEATURES
