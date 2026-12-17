"""The addresses this Home Assistant can be reached at (v2.28.0).

Shown only in the card of this Home Assistant, to its own users: to pass on
to friends or open from outside. Nothing here is sent to partners or friends.
"""
from __future__ import annotations

import asyncio
from collections.abc import Iterable
import ipaddress
import logging
import socket
from typing import Any
from urllib.parse import urlsplit

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

_TAILNET = ipaddress.ip_network("100.64.0.0/10")


def _kind_of(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    if host.endswith(".ui.nabu.casa"):
        return "nabu_casa"
    if host.endswith(".ts.net") or _in_tailnet(host):
        return "tailscale"
    if host.endswith(".duckdns.org"):
        return "duckdns"
    if "cloudflare" in host:
        return "cloudflare"
    try:
        if ipaddress.ip_address(host).is_private:
            return "local"
    except ValueError:
        pass
    return "custom"


def _in_tailnet(host: str) -> bool:
    try:
        return ipaddress.ip_address(host) in _TAILNET
    except ValueError:
        return False


class _Collector:
    def __init__(self) -> None:
        self.items: list[dict[str, str]] = []
        self._seen: set[str] = set()

    def add(self, kind: str, source: str, url: str | None) -> None:
        url = (url or "").strip().rstrip("/")
        if not url.startswith(("http://", "https://")) or not urlsplit(url).hostname:
            return
        if url.lower() in self._seen:
            return
        self._seen.add(url.lower())
        self.items.append({"kind": kind, "source": source, "url": url})


def _scheme_port(hass: HomeAssistant) -> tuple[str, int]:
    http = getattr(hass, "http", None)
    port = getattr(http, "server_port", None) or 8123
    api = getattr(hass.config, "api", None)
    return ("https" if api is not None and api.use_ssl else "http"), int(port)


async def _supervisor_addons(hass: HomeAssistant) -> dict[str, dict[str, Any]]:
    """Options of the running remote-access apps (Tailscale, Cloudflared, DuckDNS)."""
    if "hassio" not in hass.config.components:
        return {}
    try:
        from homeassistant.components.hassio import get_supervisor_client

        client = get_supervisor_client(hass)
        found: dict[str, dict[str, Any]] = {}
        for addon in await client.addons.list():
            slug = addon.slug
            name = next((k for k in ("tailscale", "cloudflared", "duckdns") if slug.endswith(k)), None)
            if name is None or str(addon.state) not in ("started", "AddonState.STARTED"):
                continue
            info = await client.addons.addon_info(slug)
            found[name] = dict(info.options or {})
    except Exception as err:  # noqa: BLE001 - the Supervisor is optional
        _LOGGER.debug("Apps for remote access not readable: %s", err)
        return {}
    return found


async def _tailnet_ips(hass: HomeAssistant) -> list[str]:
    try:
        from homeassistant.components import network

        adapters = await network.async_get_adapters(hass)
    except Exception as err:  # noqa: BLE001 - the network integration is optional
        _LOGGER.debug("Network adapters not readable: %s", err)
        return []
    ips: list[str] = []
    for adapter in adapters:
        for entry in adapter.get("ipv4") or []:
            address = str(entry.get("address") or "")
            if _in_tailnet(address) and address not in ips:
                ips.append(address)
    return ips


async def _tailnet_name(hass: HomeAssistant, ip: str) -> str:
    """MagicDNS name of a tailnet address, or "" (reverse lookup, 2 s)."""
    try:
        name, _aliases, _ips = await asyncio.wait_for(
            hass.async_add_executor_job(socket.gethostbyaddr, ip), timeout=2
        )
    except (OSError, TimeoutError):
        return ""
    name = name.rstrip(".").lower()
    return name if name.endswith(".ts.net") else ""


def _lines(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        return [line.strip() for line in value.replace(",", "\n").splitlines()]
    return []


async def async_my_addresses(
    hass: HomeAssistant, manual_url: str, extra: str
) -> list[dict[str, str]]:
    """Every address found for this Home Assistant, best first."""
    out = _Collector()
    scheme, port = _scheme_port(hass)

    try:
        from homeassistant.components import cloud

        if cloud.async_is_logged_in(hass):
            out.add("nabu_casa", "nabu_casa", cloud.async_remote_ui_url(hass))
    except Exception as err:  # noqa: BLE001 - cloud is optional
        _LOGGER.debug("Nabu Casa remote URL not available: %s", err)

    out.add(_kind_of(manual_url), "manual", manual_url)
    for line in _lines(extra):
        out.add(_kind_of(line), "manual", line)

    external = str(hass.config.external_url or "")
    out.add(_kind_of(external), "external_url", external)

    apps = await _supervisor_addons(hass)
    if host := str(apps.get("cloudflared", {}).get("external_hostname") or "").strip():
        out.add("cloudflare", "app", host if "://" in host else f"https://{host}")
    for domain in apps.get("duckdns", {}).get("domains") or []:
        if isinstance(domain, str) and domain.strip():
            out.add("duckdns", "app", f"https://{domain.strip()}:{port}")

    share = str(apps.get("tailscale", {}).get("share_homeassistant") or "").lower()
    for ip in await _tailnet_ips(hass):
        name = await _tailnet_name(hass, ip)
        if name and share in ("serve", "funnel"):
            out.add("tailscale", "app", f"https://{name}")
        out.add("tailscale", "network", f"{scheme}://{name or ip}:{port}")

    internal = str(hass.config.internal_url or "")
    out.add("local", "internal_url", internal)
    if any(item["kind"] == "local" for item in out.items):
        # A set home address beats a guessed one (in Docker that is the container IP)
        return out.items
    try:
        from homeassistant.components import network

        source_ip = await network.async_get_source_ip(hass)
        out.add("local", "network", f"{scheme}://{source_ip}:{port}")
    except Exception as err:  # noqa: BLE001 - the network integration is optional
        _LOGGER.debug("Local address not readable: %s", err)
    return out.items
