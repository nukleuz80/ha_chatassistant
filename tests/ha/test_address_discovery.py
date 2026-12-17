from __future__ import annotations

import socket
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from custom_components.chatassistant import addresses
from homeassistant.components import network


async def test_supervisor_options(monkeypatch):
    hass = SimpleNamespace(config=SimpleNamespace(components={"hassio"}))
    supervisor = Mock()
    monkeypatch.setitem(sys.modules, "homeassistant.components.hassio", supervisor)
    addons = AsyncMock()
    supervisor.get_supervisor_client.return_value.addons = addons
    addons.list.return_value = [
        SimpleNamespace(slug="test_duckdns", state="stopped"),
        SimpleNamespace(slug="test_other", state="started"),
        SimpleNamespace(slug="test_tailscale", state="AddonState.STARTED"),
    ]
    options = {"share_homeassistant": "serve"}
    addons.addon_info.return_value = SimpleNamespace(options=options)
    assert await addresses._supervisor_addons(hass) == {"tailscale": options}
    addons.addon_info.assert_awaited_once_with("test_tailscale")
    addons.list.side_effect = OSError
    assert await addresses._supervisor_addons(hass) == {}


async def test_tailnet_discovery(hass, monkeypatch):
    ip = "100.64.0.1"
    adapters = AsyncMock(
        return_value=[
            {"ipv4": [{"address": ip}, {"address": "127.0.0.1"}]},
            {"ipv4": [{"address": ip}]},
        ]
    )
    monkeypatch.setattr(network, "async_get_adapters", adapters)
    assert await addresses._tailnet_ips(hass) == [ip]
    lookup = Mock(
        side_effect=[("TEST.TS.NET.", [], []), ("test.invalid", [], []), OSError]
    )
    monkeypatch.setattr(socket, "gethostbyaddr", lookup)
    assert await addresses._tailnet_name(hass, ip) == "test.ts.net"
    assert await addresses._tailnet_name(hass, ip) == ""
    assert await addresses._tailnet_name(hass, ip) == ""


async def test_manual_addresses_without_network(hass, monkeypatch):
    monkeypatch.setattr(network, "async_get_adapters", AsyncMock(side_effect=OSError))
    monkeypatch.setattr(network, "async_get_source_ip", AsyncMock(side_effect=OSError))
    items = await addresses.async_my_addresses(
        hass,
        "https://test.ts.net",
        "https://test.duckdns.org,https://cloudflare.invalid",
    )
    assert [item["kind"] for item in items] == ["tailscale", "duckdns", "cloudflare"]
    assert addresses._kind_of("http://127.0.0.1") == "local"
