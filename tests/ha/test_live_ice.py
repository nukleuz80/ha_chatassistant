"""STUN/TURN list for calls, in a real Home Assistant (v2.34.1).

Home Assistant's own ICE servers (with Nabu Casa: the Cloudflare TURN relay)
reach the card at registration and through chatassistant/ice_servers.
"""
from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_live_transcripts import DOMAIN, _card
from webrtc_models import RTCIceServer

from homeassistant.components.web_rtc import async_register_ice_servers
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

RELAY = RTCIceServer(
    urls=["turn:turn.example.com:3478?transport=udp", "turns:turn.example.com:443?transport=tcp"],
    username="u1",
    credential="c1",
)


async def test_ha_turn_relay_reaches_card(hass: HomeAssistant, hass_ws_client: Any) -> None:
    assert await async_setup_component(hass, "web_rtc", {})
    login = {"credential": "c1"}
    async_register_ice_servers(hass, lambda: [RTCIceServer(urls=RELAY.urls, username="u1", credential=login["credential"])])
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    try:
        card = await _card(hass_ws_client, "st_a", "iPhone")
        reg = await card.cmd("chatassistant/register", station_id="st_a", name="iPhone")
        servers = reg["result"]["ice_servers"]
        relay = next(s for s in servers if s.get("username") == "u1")
        assert relay == {"urls": RELAY.urls, "username": "u1", "credential": "c1"}
        # Default privacy mode (no_google) omits Google STUN while keeping Cloudflare STUN
        assert not any("stun.l.google.com" in str(s["urls"]) for s in servers)
        assert any(s["urls"] == "stun:stun.cloudflare.com:3478" for s in servers)

        # Rotated credentials: the refresh command hands out the new ones
        login["credential"] = "c2"
        res = await card.cmd("chatassistant/ice_servers")
        assert res["success"], res
        assert any(s.get("credential") == "c2" for s in res["result"]["ice_servers"])
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_ice_privacy_modes_options(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """ICE privacy modes toggle between local_or_own_turn and all."""
    assert await async_setup_component(hass, "web_rtc", {})
    async_register_ice_servers(
        hass,
        lambda: [RTCIceServer(urls="stun:stun.l.google.com:19302")],
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={"ice_privacy_mode": "local_or_own_turn", "turn_server": "turn:own.turn.local:3478"},
        unique_id=DOMAIN,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    try:
        card = await _card(hass_ws_client, "st_p", "Pixel")
        reg = await card.cmd("chatassistant/register", station_id="st_p", name="Pixel")
        servers = reg["result"]["ice_servers"]
        assert not any("stun.l.google.com" in str(s["urls"]) for s in servers)
        assert not any("stun.cloudflare.com" in str(s["urls"]) for s in servers)
        assert any(s["urls"] == "turn:own.turn.local:3478" for s in servers)

        hass.config_entries.async_update_entry(
            entry,
            options={**entry.options, "ice_privacy_mode": "all"},
        )
        await hass.async_block_till_done()
        res = await card.cmd("chatassistant/ice_servers")
        servers_all = res["result"]["ice_servers"]
        assert any(s["urls"] == "stun:stun.l.google.com:19302" for s in servers_all)
        assert any(s["urls"] == "stun:stun.cloudflare.com:3478" for s in servers_all)
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
