"""Own addresses of this Home Assistant in the card (v2.28.0).

Checked: manual and extra addresses, the external URL, Cloudflared, DuckDNS
and Tailscale (MagicDNS name, HTTPS with serve, IP without a name) and the
home network are listed once each, best first; a remote partner gets none
of them.
"""
from __future__ import annotations

from typing import Any

import pytest
from test_live_call_log import _setup
from test_live_transcripts import _card

from homeassistant.core import HomeAssistant


@pytest.fixture
def fake_net(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    from custom_components.chatassistant import addresses

    state: dict[str, Any] = {"apps": {}, "ips": [], "names": {}}

    async def apps(hass: HomeAssistant) -> dict[str, dict[str, Any]]:
        return state["apps"]

    async def ips(hass: HomeAssistant) -> list[str]:
        return state["ips"]

    async def name(hass: HomeAssistant, ip: str) -> str:
        return state["names"].get(ip, "")

    async def source_ip(hass: HomeAssistant) -> str:
        return "192.168.0.73"

    monkeypatch.setattr(addresses, "_supervisor_addons", apps)
    monkeypatch.setattr(addresses, "_tailnet_ips", ips)
    monkeypatch.setattr(addresses, "_tailnet_name", name)
    monkeypatch.setattr("homeassistant.components.network.async_get_source_ip", source_ip)
    return state


async def test_my_addresses(hass: HomeAssistant, hass_ws_client: Any, fake_net: dict[str, Any]) -> None:
    await hass.config.async_update(external_url="https://haus.example.org", internal_url="http://homeassistant.local:8123")
    await _setup(
        hass,
        my_nabu_url="https://abc.ui.nabu.casa/",
        my_extra_urls="https://ha.meinedomain.de\nkein-link\nhttps://haus.example.org",
    )
    fake_net["apps"] = {
        "cloudflared": {"external_hostname": "ha.tunnel.example"},
        "duckdns": {"domains": ["meinhaus.duckdns.org"]},
        "tailscale": {"share_homeassistant": "serve"},
    }
    fake_net["ips"] = ["100.101.102.103", "100.64.0.9"]
    fake_net["names"] = {"100.101.102.103": "homeassistant.tail1234.ts.net."[:-1]}
    card = await _card(hass_ws_client, "st_a", "Küche")
    res = await card.cmd("chatassistant/my_addresses")
    assert res["success"], res
    got = [(a["kind"], a["source"], a["url"]) for a in res["result"]["addresses"]]
    assert got == [
        ("nabu_casa", "manual", "https://abc.ui.nabu.casa"),
        ("custom", "manual", "https://ha.meinedomain.de"),
        ("custom", "manual", "https://haus.example.org"),
        ("cloudflare", "app", "https://ha.tunnel.example"),
        ("duckdns", "app", "https://meinhaus.duckdns.org:8123"),
        ("tailscale", "app", "https://homeassistant.tail1234.ts.net"),
        ("tailscale", "network", "http://homeassistant.tail1234.ts.net:8123"),
        ("tailscale", "network", "http://100.64.0.9:8123"),
        ("local", "internal_url", "http://homeassistant.local:8123"),
    ]

    # without a home address set, the card guesses it from the network
    await hass.config.async_update(internal_url=None)
    res = await card.cmd("chatassistant/my_addresses")
    assert res["result"]["addresses"][-1] == {"kind": "local", "source": "network", "url": "http://192.168.0.73:8123"}


async def test_no_addresses_to_partners(hass: HomeAssistant, fake_net: dict[str, Any]) -> None:
    await _setup(hass, my_extra_urls="https://geheim.example")
    manager = hass.data["chatassistant"]["session_manager"]
    answer = await manager.async_handle_remote_signal({"action": "my_addresses"})
    assert "geheim" not in str(answer)
