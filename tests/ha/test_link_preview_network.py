from __future__ import annotations

import socket
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.chatassistant import link_preview as preview


def test_cache_eviction_and_error_expiry():
    cache = preview.LinkPreviewCache(2)
    cache.set_ok("a", {}, now=0)
    cache.set_ok("b", {}, now=0)
    assert cache.get("a", now=1)[0]
    cache.set_error("c", "dns_failed", now=1)
    assert not cache.get("b", now=1)[0]
    assert cache.get("c", now=1) == (True, None, "dns_failed")
    assert not cache.get("c", now=1 + preview.CACHE_TTL_ERR_S)[0]


async def test_local_network_exclusions(hass, monkeypatch):
    assert preview.link_preview_cache(hass) is preview.link_preview_cache(hass)
    invalid = {"address": "broken", "network_prefix": 1}
    adapters = AsyncMock(
        return_value=[
            {
                "ipv4": [invalid, {"address": "8.8.8.1", "network_prefix": 24}],
                "ipv6": [invalid, {"address": "2001:db8::1", "network_prefix": 64}],
            }
        ]
    )
    monkeypatch.setattr(preview.network, "async_get_adapters", adapters)
    nets = await preview._ha_local_networks(hass)
    assert [str(n) for n in nets] == ["8.8.8.0/24", "2001:db8::/64"]
    assert not preview.is_public_ip("8.8.8.8", nets)
    assert not preview.is_public_ip("::ffff:127.0.0.1")
    assert not preview.is_public_ip("invalid")
    adapters.side_effect = OSError
    assert await preview._ha_local_networks(hass) == []


async def test_literal_address_pinned_for_one_hop(hass):
    resolver = preview._SSRFPinnedResolver()
    url = "https://8.8.8.8/"
    assert await preview._validate_and_pin_url(hass, url, resolver=resolver) == url
    (record,) = await resolver.resolve("8.8.8.8", 443)
    assert record["host"] == "8.8.8.8" and record["family"] == socket.AF_INET
    resolver.clear()
    with pytest.raises(preview.LinkPreviewError, match="blocked_address"):
        await resolver.resolve("8.8.8.8", 443)


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("file:///invalid", "unsupported_scheme"),
        ("https:///missing", "invalid_url"),
        ("https://missing.invalid", "dns_failed"),
        ("https://error.invalid", "dns_failed"),
    ],
)
async def test_unresolvable_urls(hass, monkeypatch, url, reason):
    lookup = Mock(return_value=[], side_effect=OSError if "error" in url else None)
    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    with pytest.raises(preview.LinkPreviewError, match=reason):
        await preview.validate_public_url(hass, url)
