"""SSRF-safe local link preview fetcher and LRU cache (F13)."""
from __future__ import annotations

import asyncio
import base64
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from html.parser import HTMLParser
import ipaddress
import logging
import socket
import time
from typing import Any
from urllib.parse import urljoin, urlsplit

import aiohttp
from aiohttp.abc import AbstractResolver
from yarl import URL

from homeassistant.components import network
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .const import DOMAIN
from .runtime_data import get_runtime_data

_LOGGER = logging.getLogger(__name__)

MAX_REDIRECTS = 3
REQUEST_TIMEOUT_S = 5.0
MAX_HTML_BYTES = 512 * 1024
MAX_IMAGE_DATA_URL_BYTES = 64 * 1024
MAX_IMAGE_RAW_BYTES = 45 * 1024
CACHE_MAX_ENTRIES = 200
CACHE_TTL_OK_S = 86400.0
CACHE_TTL_ERR_S = 300.0
USER_AGENT = "ChatAssistant-LinkPreview/1.0"

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


class LinkPreviewError(Exception):
    """Raised when a link preview cannot be fetched safely."""


class _LinkMetadataParser(HTMLParser):
    """Extract OpenGraph, Twitter Card, and HTML fallback metadata."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self._in_title = False
        self._title_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l == "title":
            self._in_title = True
            return
        if tag_l != "meta":
            return
        attr_map = {k.lower(): (v or "").strip() for k, v in attrs if k}
        key = (attr_map.get("property") or attr_map.get("name") or "").lower()
        content = attr_map.get("content", "")
        if key and content and key not in self.meta:
            self.meta[key] = content

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_parts.append(data)

    @property
    def title_tag(self) -> str:
        return "".join(self._title_parts).strip()


class LinkPreviewCache:
    """In-memory LRU cache with separate TTLs for results and errors."""

    def __init__(self, max_entries: int = CACHE_MAX_ENTRIES) -> None:
        self._max = max(1, max_entries)
        self._items: OrderedDict[str, tuple[float, dict[str, Any] | None, str | None]] = (
            OrderedDict()
        )

    def get(
        self, url: str, now: float | None = None
    ) -> tuple[bool, dict[str, Any] | None, str | None]:
        """Return (hit, payload, error_msg) if cached and not expired."""
        entry = self._items.get(url)
        if entry is None:
            return False, None, None
        expires_at, payload, err = entry
        ts = now if now is not None else time.monotonic()
        if ts >= expires_at:
            self._items.pop(url, None)
            return False, None, None
        self._items.move_to_end(url)
        return True, payload, err

    def set_ok(
        self, url: str, payload: dict[str, Any], now: float | None = None
    ) -> None:
        ts = now if now is not None else time.monotonic()
        self._put(url, (ts + CACHE_TTL_OK_S, payload, None))

    def set_error(self, url: str, error: str, now: float | None = None) -> None:
        ts = now if now is not None else time.monotonic()
        self._put(url, (ts + CACHE_TTL_ERR_S, None, error))

    def _put(
        self, url: str, value: tuple[float, dict[str, Any] | None, str | None]
    ) -> None:
        self._items[url] = value
        self._items.move_to_end(url)
        while len(self._items) > self._max:
            self._items.popitem(last=False)


def _unwrap_ip(ip_str: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    ip = ipaddress.ip_address(ip_str.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def is_public_ip(ip_str: str, ha_networks: list[IPNetwork] | None = None) -> bool:
    """Return True only when ip_str is a global public address outside HA networks."""
    try:
        ip = _unwrap_ip(ip_str)
    except ValueError:
        return False
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    ):
        return False
    for net in ha_networks or ():
        if ip.version == net.version and ip in net:
            return False
    return True


async def _ha_local_networks(hass: HomeAssistant) -> list[IPNetwork]:
    """Collect Home Assistant's configured adapter networks for SSRF blocking."""
    nets: list[IPNetwork] = []
    try:
        adapters = await network.async_get_adapters(hass)
    except (OSError, RuntimeError, TypeError, ValueError):
        return nets
    for adapter in adapters or ():
        for info in adapter.get("ipv4", ()):
            addr = info.get("address")
            prefix = info.get("network_prefix")
            if addr and prefix is not None:
                try:
                    nets.append(ipaddress.ip_network(f"{addr}/{prefix}", strict=False))
                except ValueError:
                    pass
        for info in adapter.get("ipv6", ()):
            addr = info.get("address")
            prefix = info.get("network_prefix")
            if addr and prefix is not None:
                try:
                    nets.append(ipaddress.ip_network(f"{addr}/{prefix}", strict=False))
                except ValueError:
                    pass
    return nets


class _SSRFPinnedResolver(AbstractResolver):
    """Resolver serving only pre-validated IPs for the current request hop."""

    def __init__(self) -> None:
        self._pinned: dict[tuple[str, int], list[dict[str, Any]]] = {}

    @staticmethod
    def _key(host: str, port: int) -> tuple[str, int]:
        cleaned = host.strip("[]")
        try:
            ascii_host = cleaned.encode("idna").decode("ascii").lower()
        except UnicodeError:
            ascii_host = cleaned.lower()
        return ascii_host, port

    def pin(self, host: str, port: int, results: list[dict[str, Any]]) -> None:
        """Pin pre-validated address records for a single hop."""
        self._pinned[self._key(host, port)] = [dict(item) for item in results]

    def clear(self) -> None:
        """Drop pinned addresses so the next hop re-validates DNS."""
        self._pinned.clear()

    async def resolve(
        self, host: str, port: int = 0, family: int = socket.AF_INET
    ) -> list[Any]:
        entries = self._pinned.get(self._key(host, port))
        if not entries:
            raise LinkPreviewError("blocked_address")
        if family in (0, socket.AF_UNSPEC):
            return [dict(item) for item in entries]
        filtered = [dict(item) for item in entries if item["family"] == family]
        if not filtered:
            raise LinkPreviewError("blocked_address")
        return filtered

    async def close(self) -> None:
        self._pinned.clear()


def _build_resolve_results(
    host: str, port: int, infos: list[Any]
) -> tuple[list[str], list[dict[str, Any]]]:
    """Convert getaddrinfo records into (raw_ips, aiohttp ResolveResult list)."""
    ips: list[str] = []
    results: list[dict[str, Any]] = []
    for info in infos:
        if not info or len(info) < 5 or not info[4]:
            continue
        raw_ip = str(info[4][0])
        ips.append(raw_ip)
        clean_ip = raw_ip.split("%", 1)[0]
        results.append(
            {
                "hostname": host,
                "host": clean_ip,
                "port": port,
                "family": int(info[0]),
                "proto": int(info[2]) if len(info) > 2 else socket.IPPROTO_TCP,
                "flags": socket.AI_NUMERICHOST,
            }
        )
    return ips, results


async def _validate_and_pin_url(
    hass: HomeAssistant,
    url: str,
    ha_networks: list[IPNetwork] | None = None,
    resolver: _SSRFPinnedResolver | None = None,
) -> str:
    """Validate http/https URL, verify all resolved IPs, and pin them for this hop."""
    parsed = urlsplit(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise LinkPreviewError("unsupported_scheme")
    if not parsed.hostname:
        raise LinkPreviewError("invalid_url")
    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "https" else 80)

    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError:
        try:
            infos = await hass.async_add_executor_job(
                socket.getaddrinfo, host, port, 0, socket.SOCK_STREAM
            )
        except OSError as err:
            raise LinkPreviewError("dns_failed") from err
        ips, resolve_results = _build_resolve_results(host, port, infos)
        if not ips:
            raise LinkPreviewError("dns_failed")
        if not all(is_public_ip(ip, ha_networks) for ip in ips):
            raise LinkPreviewError("blocked_address")
        if resolver is not None:
            resolver.pin(host, port, resolve_results)
    else:
        if not is_public_ip(host, ha_networks):
            raise LinkPreviewError("blocked_address")
        if resolver is not None:
            family = socket.AF_INET6 if ip_obj.version == 6 else socket.AF_INET
            resolver.pin(
                host,
                port,
                [
                    {
                        "hostname": host,
                        "host": str(ip_obj),
                        "port": port,
                        "family": family,
                        "proto": socket.IPPROTO_TCP,
                        "flags": socket.AI_NUMERICHOST,
                    }
                ],
            )
    return parsed.geturl()


async def validate_public_url(
    hass: HomeAssistant, url: str, ha_networks: list[IPNetwork] | None = None
) -> str:
    """Validate http/https URL and verify all resolved DNS IPs are public."""
    return await _validate_and_pin_url(hass, url, ha_networks)


async def _read_limited(resp: aiohttp.ClientResponse, limit: int) -> bytes:
    """Read up to limit bytes from response; raise LinkPreviewError if exceeded."""
    chunks: list[bytes] = []
    total = 0
    async for chunk in resp.content.iter_chunked(16384):
        total += len(chunk)
        if total > limit:
            raise LinkPreviewError("response_too_large")
        chunks.append(chunk)
    return b"".join(chunks)


@asynccontextmanager
async def _pinned_get(
    session: aiohttp.ClientSession,
    current: str,
    accept: str,
    resolver: _SSRFPinnedResolver,
) -> AsyncIterator[aiohttp.ClientResponse]:
    """Dial only validated IPs while retaining the original HTTP and TLS host."""
    url = URL(current)
    host = url.raw_host
    authority = url.host_port_subcomponent
    if not host or not authority or url.port is None:
        raise LinkPreviewError("invalid_url")
    records = await resolver.resolve(host, url.port, socket.AF_UNSPEC)
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": accept,
        "Host": authority,
        "Connection": "close",
    }
    # HA owns the connector. Never let it resolve the original name a second time.
    async with asyncio.timeout(REQUEST_TIMEOUT_S), AsyncExitStack() as stack:
        for index, record in enumerate(records):
            try:
                response = await stack.enter_async_context(
                    session.get(
                        url.with_host(record["host"]),
                        server_hostname=host,
                        allow_redirects=False,
                        headers=headers,
                    )
                )
            except aiohttp.ClientSSLError:
                raise
            except aiohttp.ClientConnectorError:
                if index + 1 == len(records):
                    raise
                continue
            yield response
            return
    raise LinkPreviewError("dns_failed")


async def _request_with_redirects(
    hass: HomeAssistant,
    session: aiohttp.ClientSession,
    url: str,
    *,
    accept: str,
    max_bytes: int,
    ha_networks: list[IPNetwork],
    resolver: _SSRFPinnedResolver,
) -> tuple[str, str, bytes]:
    """Perform GET with per-hop SSRF validation (max MAX_REDIRECTS)."""
    current = url
    for hop in range(MAX_REDIRECTS + 1):
        resolver.clear()
        current = await _validate_and_pin_url(hass, current, ha_networks, resolver)
        try:
            async with _pinned_get(session, current, accept, resolver) as resp:
                if resp.status in (301, 302, 303, 307, 308):
                    location = resp.headers.get("Location")
                    if not location or hop >= MAX_REDIRECTS:
                        raise LinkPreviewError("too_many_redirects")
                    current = urljoin(current, location)
                    continue
                if resp.status >= 400:
                    raise LinkPreviewError(f"http_{resp.status}")
                ctype = (resp.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
                body = await _read_limited(resp, max_bytes)
                return current, ctype, body
        except TimeoutError as err:
            raise LinkPreviewError("timeout") from err
        except aiohttp.ClientError as err:
            raise LinkPreviewError("fetch_failed") from err
    raise LinkPreviewError("too_many_redirects")


def parse_html_metadata(html_text: str, final_url: str) -> dict[str, str]:
    """Parse OpenGraph, Twitter Card, and HTML fallback metadata."""
    parser = _LinkMetadataParser()
    parser.feed(html_text)
    parser.close()
    meta = parser.meta
    title = (
        meta.get("og:title")
        or meta.get("twitter:title")
        or parser.title_tag
        or ""
    )[:300]
    description = (
        meta.get("og:description")
        or meta.get("twitter:description")
        or meta.get("description")
        or ""
    )[:600]
    site_name = (meta.get("og:site_name") or urlsplit(final_url).hostname or "")[:120]
    image_raw = meta.get("og:image") or meta.get("twitter:image") or ""
    image_url = urljoin(final_url, image_raw) if image_raw else ""
    canonical = meta.get("og:url") or final_url
    return {
        "title": title,
        "description": description,
        "site_name": site_name,
        "image_url": image_url,
        "url": canonical,
    }


def link_preview_cache(hass: HomeAssistant) -> LinkPreviewCache:
    """Return shared in-memory LinkPreviewCache for this HA instance."""
    runtime_data = get_runtime_data(hass)
    if runtime_data is not None:
        if runtime_data.link_preview_cache is None:
            runtime_data.link_preview_cache = LinkPreviewCache()
        return runtime_data.link_preview_cache
    domain_data = hass.data.setdefault(DOMAIN, {})
    cache: LinkPreviewCache | None = domain_data.get("link_preview_cache")
    if cache is None:
        cache = LinkPreviewCache()
        domain_data["link_preview_cache"] = cache
    return cache


async def async_get_link_preview(
    hass: HomeAssistant,
    url: str,
    *,
    enabled: bool = True,
    session: aiohttp.ClientSession | None = None,
) -> dict[str, Any]:
    """Fetch and cache SSRF-safe link preview metadata for one URL."""
    clean_url = str(url or "").strip()
    if not enabled:
        return {
            "enabled": False,
            "url": clean_url,
            "title": "",
            "description": "",
            "site_name": "",
            "image": None,
        }
    cache = link_preview_cache(hass)
    hit, cached, err = cache.get(clean_url)
    if hit:
        if err is not None:
            raise LinkPreviewError(err)
        assert cached is not None
        return cached

    ha_networks = await _ha_local_networks(hass)
    pinned_resolver = _SSRFPinnedResolver()
    client = session
    if client is None:
        client = async_create_clientsession(
            hass,
            auto_cleanup=False,
            cookie_jar=aiohttp.DummyCookieJar(),
            timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_S),
        )
    try:
        final_url, ctype, body = await _request_with_redirects(
            hass,
            client,
            clean_url,
            accept="text/html,application/xhtml+xml",
            max_bytes=MAX_HTML_BYTES,
            ha_networks=ha_networks,
            resolver=pinned_resolver,
        )
        if ctype not in ("text/html", "application/xhtml+xml"):
            raise LinkPreviewError("unsupported_content_type")
        parsed = parse_html_metadata(body.decode("utf-8", errors="replace"), final_url)
        image_data_url: str | None = None
        if parsed["image_url"]:
            try:
                _, img_ctype, img_bytes = await _request_with_redirects(
                    hass,
                    client,
                    parsed["image_url"],
                    accept="image/*",
                    max_bytes=MAX_IMAGE_RAW_BYTES,
                    ha_networks=ha_networks,
                    resolver=pinned_resolver,
                )
                if img_ctype.startswith("image/") and img_bytes:
                    encoded = base64.b64encode(img_bytes).decode("ascii")
                    candidate = f"data:{img_ctype};base64,{encoded}"
                    if len(candidate.encode("ascii")) <= MAX_IMAGE_DATA_URL_BYTES:
                        image_data_url = candidate
            except LinkPreviewError:
                image_data_url = None

        result: dict[str, Any] = {
            "enabled": True,
            "url": parsed["url"],
            "title": parsed["title"],
            "description": parsed["description"],
            "site_name": parsed["site_name"],
            "image": image_data_url,
        }
        cache.set_ok(clean_url, result)
        return result
    except LinkPreviewError as exc:
        cache.set_error(clean_url, str(exc))
        raise
    finally:
        if session is None:
            client.detach()
        await pinned_resolver.close()
