"""Tests for F13 SSRF-safe local link preview fetcher and WebSocket command."""
from __future__ import annotations

import socket
from types import SimpleNamespace
from typing import Any, Self
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from custom_components.chatassistant.const import CONF_LINK_PREVIEW, DOMAIN
from custom_components.chatassistant.link_preview import (
    MAX_HTML_BYTES,
    LinkPreviewError,
    _SSRFPinnedResolver,
    async_get_link_preview,
)
from custom_components.chatassistant.runtime_data import ChatAssistantRuntimeData
from custom_components.chatassistant.websocket_messenger import ws_link_preview
from homeassistant.config_entries import ConfigEntryState


class _FakeContent:
    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks

    async def iter_chunked(self, _size: int):
        for chunk in self._chunks:
            yield chunk


class _FakeResponse:
    def __init__(
        self,
        status: int = 200,
        headers: dict[str, str] | None = None,
        chunks: list[bytes] | None = None,
    ) -> None:
        self.status = status
        self.headers = headers or {}
        self.content = _FakeContent(chunks or [])

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None


def _fake_hass() -> MagicMock:
    hass = MagicMock()
    hass.data = {DOMAIN: {}}
    entry = SimpleNamespace(
        state=ConfigEntryState.LOADED,
        runtime_data=ChatAssistantRuntimeData(
            session_manager=MagicMock(),
            stt_bridge=MagicMock(),
            messenger_hub=MagicMock(),
            scheduled=MagicMock(),
            transcriber=MagicMock(),
        ),
    )
    hass.config_entries.async_entries.return_value = [entry]

    async def run_exec(fn, *args):
        return fn(*args)

    hass.async_add_executor_job = AsyncMock(side_effect=run_exec)
    return hass


def _dns_public(_host: str, _port: int, *_args: Any):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]


@pytest.mark.asyncio
async def test_link_preview_og_and_cache() -> None:
    """OpenGraph tags and small image are returned and cached."""
    hass = _fake_hass()
    html = (
        b'<html><head>'
        b'<meta property="og:title" content="Example Title" />'
        b'<meta property="og:description" content="Example Desc" />'
        b'<meta property="og:site_name" content="ExampleSite" />'
        b'<meta property="og:image" content="https://example.com/thumb.png" />'
        b"</head></html>"
    )
    png = b"\x89PNG\r\n\x1a\n1234"
    session = MagicMock()
    session.get = MagicMock(
        side_effect=[
            _FakeResponse(200, {"Content-Type": "text/html; charset=utf-8"}, [html]),
            _FakeResponse(200, {"Content-Type": "image/png"}, [png]),
        ]
    )

    with (
        patch("custom_components.chatassistant.link_preview.socket.getaddrinfo", side_effect=_dns_public),
        patch("custom_components.chatassistant.link_preview.network.async_get_adapters", AsyncMock(return_value=[])),
    ):
        res = await async_get_link_preview(hass, "https://example.com/article", session=session)
        assert res["title"] == "Example Title"
        assert res["description"] == "Example Desc"
        assert res["site_name"] == "ExampleSite"
        assert res["image"].startswith("data:image/png;base64,")
        assert session.get.call_count == 2
        for request in session.get.call_args_list:
            assert request.args[0].host == "93.184.216.34"
            assert request.kwargs["headers"]["Host"] == "example.com"
            assert request.kwargs["server_hostname"] == "example.com"
            assert request.kwargs["allow_redirects"] is False

        # Second call hits in-memory LRU cache without new HTTP requests
        cached = await async_get_link_preview(hass, "https://example.com/article", session=session)
        assert cached == res
        assert session.get.call_count == 2


@pytest.mark.asyncio
async def test_link_preview_fallback_without_og() -> None:
    """Pages without OpenGraph fall back to <title> and meta description."""
    hass = _fake_hass()
    html = (
        b"<html><head><title>Plain Page</title>"
        b'<meta name="description" content="Fallback description">'
        b"</head></html>"
    )
    session = MagicMock()
    session.get = MagicMock(
        return_value=_FakeResponse(200, {"Content-Type": "text/html"}, [html])
    )
    with (
        patch("custom_components.chatassistant.link_preview.socket.getaddrinfo", side_effect=_dns_public),
        patch("custom_components.chatassistant.link_preview.network.async_get_adapters", AsyncMock(return_value=[])),
    ):
        res = await async_get_link_preview(hass, "https://example.org/plain", session=session)
    assert res["title"] == "Plain Page"
    assert res["description"] == "Fallback description"
    assert res["site_name"] == "example.org"
    assert res["image"] is None


@pytest.mark.asyncio
async def test_link_preview_blocks_private_ip_and_redirect() -> None:
    """Private IPs are rejected directly and when targeted via HTTP redirect."""
    hass = _fake_hass()
    session = MagicMock()
    with patch("custom_components.chatassistant.link_preview.network.async_get_adapters", AsyncMock(return_value=[])):
        with pytest.raises(LinkPreviewError, match="blocked_address"):
            await async_get_link_preview(hass, "http://127.0.0.1/secret", session=session)
        session.get.assert_not_called()

        # Redirect from public host to private IP must be blocked before second GET
        session.get = MagicMock(
            return_value=_FakeResponse(302, {"Location": "http://192.168.1.10/admin"})
        )
        with (
            patch("custom_components.chatassistant.link_preview.socket.getaddrinfo", side_effect=_dns_public),
            pytest.raises(LinkPreviewError, match="blocked_address"),
        ):
            await async_get_link_preview(hass, "https://example.com/redir", session=session)
        assert session.get.call_count == 1


@pytest.mark.asyncio
async def test_link_preview_rejects_oversized_response() -> None:
    """Responses exceeding 512 KB are aborted."""
    hass = _fake_hass()
    big_chunk = b"a" * (MAX_HTML_BYTES + 10)
    session = MagicMock()
    session.get = MagicMock(
        return_value=_FakeResponse(200, {"Content-Type": "text/html"}, [big_chunk])
    )
    with (
        patch("custom_components.chatassistant.link_preview.socket.getaddrinfo", side_effect=_dns_public),
        patch("custom_components.chatassistant.link_preview.network.async_get_adapters", AsyncMock(return_value=[])),
        pytest.raises(LinkPreviewError, match="response_too_large"),
    ):
        await async_get_link_preview(hass, "https://example.com/huge", session=session)


@pytest.mark.asyncio
async def test_link_preview_timeout() -> None:
    """Timeouts raise LinkPreviewError('timeout')."""
    hass = _fake_hass()
    session = MagicMock()
    session.get = MagicMock(side_effect=TimeoutError())
    with (
        patch("custom_components.chatassistant.link_preview.socket.getaddrinfo", side_effect=_dns_public),
        patch("custom_components.chatassistant.link_preview.network.async_get_adapters", AsyncMock(return_value=[])),
        pytest.raises(LinkPreviewError, match="timeout"),
    ):
        await async_get_link_preview(hass, "https://example.com/slow", session=session)


@pytest.mark.asyncio
async def test_link_preview_option_off_and_ws_auth() -> None:
    """Disabled option skips HTTP; unauthenticated WS callers are rejected."""
    hass = _fake_hass()
    conn_anon = MagicMock()
    conn_anon.user = None
    handler = getattr(ws_link_preview, "__wrapped__", ws_link_preview)
    await handler(
        hass, conn_anon, {"id": 1, "type": "chatassistant/messenger/link_preview", "url": "https://example.com"}
    )
    conn_anon.send_error.assert_called_once()

    conn_user = MagicMock()
    conn_user.user = SimpleNamespace(id="u1")
    with patch(
        "custom_components.chatassistant.websocket_messenger.read_options",
        return_value={CONF_LINK_PREVIEW: False},
    ):
        await handler(
            hass, conn_user, {"id": 2, "type": "chatassistant/messenger/link_preview", "url": "https://example.com"}
        )
    res = conn_user.send_result.call_args.args[1]
    assert res["enabled"] is False
    assert res["title"] == ""


@pytest.mark.asyncio
async def test_ssrf_pinned_resolver_blocks_unpinned_and_after_clear() -> None:
    """_SSRFPinnedResolver serves only pre-validated IPs for the current hop."""
    resolver = _SSRFPinnedResolver()
    with pytest.raises(LinkPreviewError, match="blocked_address"):
        await resolver.resolve("rebind.example", 443)

    resolver.pin(
        "Example.COM",
        443,
        [
            {
                "hostname": "example.com",
                "host": "93.184.216.34",
                "port": 443,
                "family": socket.AF_INET,
                "proto": socket.IPPROTO_TCP,
                "flags": socket.AI_NUMERICHOST,
            }
        ],
    )
    resolved = await resolver.resolve("example.com", 443, family=socket.AF_UNSPEC)
    assert len(resolved) == 1
    assert resolved[0]["host"] == "93.184.216.34"
    assert resolved[0]["port"] == 443

    with pytest.raises(LinkPreviewError, match="blocked_address"):
        await resolver.resolve("example.com", 443, family=socket.AF_INET6)

    resolver.clear()
    with pytest.raises(LinkPreviewError, match="blocked_address"):
        await resolver.resolve("example.com", 443)


@pytest.mark.asyncio
async def test_link_preview_dns_rebinding_uses_pinned_ip(hass) -> None:
    """Real ClientSession connects to the pre-validated IP without re-resolving DNS."""
    dns_calls = 0

    def rebinding_dns(_host: str, port: int, *_args: Any):
        nonlocal dns_calls
        dns_calls += 1
        ip = "93.184.216.34" if dns_calls == 1 else "127.0.0.1"
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (ip, port))]

    connected: list[tuple[Any, Any]] = []

    async def fake_start_connection(addr_infos: Any, **_kwargs: Any):
        for info in addr_infos:
            connected.append((info[4][0], info[4][1]))
        raise OSError("stop_after_connect")

    with (
        patch("custom_components.chatassistant.link_preview.socket.getaddrinfo", side_effect=rebinding_dns),
        patch("custom_components.chatassistant.link_preview.network.async_get_adapters", AsyncMock(return_value=[])),
        patch("aiohappyeyeballs.start_connection", side_effect=fake_start_connection),
        pytest.raises(LinkPreviewError, match="fetch_failed"),
    ):
        await async_get_link_preview(hass, "https://rebind.example/page")

    assert dns_calls == 1
    assert connected == [("93.184.216.34", 443)]


@pytest.mark.asyncio
async def test_link_preview_dns_rebinding_second_lookup_blocked() -> None:
    """Resolver returning private IP on 2nd lookup raises blocked_address with no request."""
    hass = _fake_hass()
    dns_calls = 0

    def rebinding_dns(_host: str, port: int, *_args: Any):
        nonlocal dns_calls
        dns_calls += 1
        ip = "93.184.216.34" if dns_calls == 1 else "127.0.0.1"
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (ip, port))]

    session = MagicMock()
    session.get = MagicMock(
        return_value=_FakeResponse(302, {"Location": "https://rebind.example/hop2"})
    )
    with (
        patch("custom_components.chatassistant.link_preview.socket.getaddrinfo", side_effect=rebinding_dns),
        patch("custom_components.chatassistant.link_preview.network.async_get_adapters", AsyncMock(return_value=[])),
        pytest.raises(LinkPreviewError, match="blocked_address"),
    ):
        await async_get_link_preview(hass, "https://rebind.example/hop1", session=session)
    assert dns_calls == 2
    assert session.get.call_count == 1

    # Second independent call (same host, different URL) must not trust stale DNS
    dns_calls = 0
    session2 = MagicMock()
    session2.get = MagicMock(
        return_value=_FakeResponse(200, {"Content-Type": "text/html"}, [b"<title>OK</title>"])
    )
    with (
        patch("custom_components.chatassistant.link_preview.socket.getaddrinfo", side_effect=rebinding_dns),
        patch("custom_components.chatassistant.link_preview.network.async_get_adapters", AsyncMock(return_value=[])),
    ):
        ok = await async_get_link_preview(hass, "https://rebind.example/first", session=session2)
        assert ok["title"] == "OK"
        assert session2.get.call_count == 1
        with pytest.raises(LinkPreviewError, match="blocked_address"):
            await async_get_link_preview(hass, "https://rebind.example/second", session=session2)
        assert session2.get.call_count == 1


@pytest.mark.asyncio
async def test_preview_ha_session_fallback_and_redirect() -> None:
    """Retry validated IPs, revalidate redirects and detach the HA connector."""
    hass = _fake_hass()
    session = MagicMock()
    session.get.side_effect = [
        aiohttp.ClientConnectorError(MagicMock(), OSError("unreachable")),
        _FakeResponse(302, {"Location": "https://other.example:8443/page"}),
        _FakeResponse(200, {"Content-Type": "text/html"}, [b"<title>OK</title>"]),
    ]
    first = _dns_public("example.com", 443)
    second = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
    with (
        patch(
            "custom_components.chatassistant.link_preview.async_create_clientsession",
            return_value=session,
        ) as create,
        patch(
            "custom_components.chatassistant.link_preview.socket.getaddrinfo",
            side_effect=[[*first, second], first],
        ),
        patch(
            "custom_components.chatassistant.link_preview.network.async_get_adapters",
            AsyncMock(return_value=[]),
        ),
    ):
        result = await async_get_link_preview(hass, "https://example.com/start")

    assert result["url"] == "https://other.example:8443/page"
    assert create.call_args.kwargs["auto_cleanup"] is False
    assert isinstance(create.call_args.kwargs["cookie_jar"], aiohttp.DummyCookieJar)
    initial, retry, redirected = session.get.call_args_list
    assert initial.args[0].host == "93.184.216.34"
    assert retry.args[0].host == "8.8.8.8"
    assert str(redirected.args[0]) == "https://93.184.216.34:8443/page"
    assert redirected.kwargs["headers"]["Host"] == "other.example:8443"
    assert redirected.kwargs["server_hostname"] == "other.example"
    session.detach.assert_called_once_with()
    session.close.assert_not_called()
