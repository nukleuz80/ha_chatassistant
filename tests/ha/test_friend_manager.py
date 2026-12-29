"""Unit tests for FriendsMixin (friend_manager.py)."""
from __future__ import annotations

from contextlib import asynccontextmanager
import socket
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from yarl import URL

from custom_components.chatassistant.friend_manager import (
    FriendsMixin,
    _async_friend_addresses,
    friend_origin,
    invite_warning,
)
from custom_components.chatassistant.friends import (
    FriendStore,
    decode_invite,
    encode_invite,
)
from custom_components.chatassistant.link_preview import LinkPreviewError
from custom_components.chatassistant.session.remote_link import RemoteLink
from homeassistant.exceptions import HomeAssistantError


def _addresses(*ips: str) -> list[tuple]:
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in ips]


class _DummyManager(FriendsMixin):
    def __init__(self) -> None:
        self.hass = MagicMock()
        self.friends = FriendStore(self.hass)
        self.friends._save = MagicMock()  # type: ignore[method-assign]
        self.friends._loaded = True
        self._stations: dict[str, MagicMock] = {}
        self.fconf = MagicMock()
        self.broadcast = MagicMock()
        self.broadcast_station_list = MagicMock()
        self._refused_friends: set[str] = set()
        self.sync_friend_stations = MagicMock()  # type: ignore[method-assign]
        self._cancel_ring_timer = MagicMock()
        self._async_post_remote = AsyncMock()
        self._remote_url = "https://local.example.org"

    def get_my_nabu_url(self) -> str:
        return self._remote_url

    def _station_list_payload(self) -> dict[str, object]:
        return {"stations": []}


def test_friend_invite_request_and_permissions() -> None:
    """Test creating invites, redeeming requests, owner permissions, and updates."""
    mgr = _DummyManager()
    invite = mgr.create_friend_invite("user-1", shared=False, my_name="Home")
    assert invite["code"].startswith("CAF2.")
    decoded = decode_invite(invite["code"], pin=invite["pin"])
    assert decoded is not None
    token = decoded["token"]

    # Invalid token or URL rejected
    assert mgr.handle_friend_request({"token": "bad", "url": "https://peer.example.org"}) is None
    assert mgr.handle_friend_request({"token": token, "url": "ftp://bad"}) is None

    # Valid redemption adds friend and returns secret; reuse is rejected
    res = mgr.handle_friend_request(
        {"token": token, "url": "https://peer.example.org", "name": "Peer"}
    )
    assert res is not None
    assert "secret" in res
    assert mgr.handle_friend_request({"token": token, "url": "https://peer.example.org"}) is None

    friend = mgr.friends.by_url("https://peer.example.org")
    assert friend is not None
    assert mgr.friend_for_user(friend.friend_id, "user-1") is friend
    assert mgr.friend_for_user(friend.friend_id, "user-2") is None

    mgr.update_friend(friend, name="Updated Peer", shared=True)
    assert friend.name == "Updated Peer"
    assert mgr.friend_for_user(friend.friend_id, "user-2") is friend


@pytest.mark.asyncio
async def test_accept_and_remove_friend() -> None:
    """Test accepting an invite with mocked HTTP and removing a friend cleanly."""
    mgr = _DummyManager()
    # The fake scheduler does not run the background ping.
    mgr.hass.async_create_task.side_effect = lambda coro: coro.close()
    mgr.hass.async_add_executor_job = AsyncMock(return_value=_addresses("8.8.8.8"))
    session = MagicMock()
    resp = MagicMock()
    resp.status = 200
    resp.json = AsyncMock(return_value={"name": "Remote", "secret": "sec-" + "x" * 32})
    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=resp)
    ctx.__aexit__ = AsyncMock(return_value=False)
    session.post = MagicMock(return_value=ctx)

    code = encode_invite("https://remote.example.org", "tok-12345678901234567890", "Remote")
    with patch(
        "custom_components.chatassistant.friend_manager.async_get_clientsession",
        return_value=session,
    ):
        friend = await mgr.async_accept_friend_invite(
            code, user_id="user-1", shared=False, my_name="Local"
        )
    assert session.post.call_args.args[0].host == "8.8.8.8"
    assert session.post.call_args.kwargs["server_hostname"] == "remote.example.org"
    assert session.post.call_args.kwargs["headers"]["Host"] == "remote.example.org"
    assert session.post.call_args.kwargs["allow_redirects"] is False
    assert friend.name == "Remote"

    await mgr.async_remove_friend(friend)
    mgr.fconf.forget_friend.assert_called_once_with(friend)
    assert mgr.friends.by_station(friend.station_id) is None


@pytest.mark.parametrize(
    "url",
    [
        "http://peer.example.org",
        "https://192.168.1.1",
        "https://[::1]",
        "https://localhost",
        "https://peer.local",
        "https://127.1",
        "https://peer.example.org:99999",
    ],
)
def test_friend_request_address(url: str) -> None:
    """Only public HTTPS addresses are eligible for a friendship."""
    mgr = _DummyManager()
    token = mgr.friends.create_invite(None)
    assert mgr.handle_friend_request({"token": token, "url": url}) is None
    assert not mgr.friends.friends
    assert mgr.friends.redeem_invite(token) is not None


@pytest.mark.parametrize("owner", [None, "user-1"])
def test_friend_request_keeps_contact(owner: str | None) -> None:
    """An existing contact keeps its identity and settings."""
    mgr = _DummyManager()
    friend = mgr.friends.add("Tablet", "https://peer.example.org", "old", owner)
    token = mgr.friends.create_invite(None)
    request = {"token": token, "url": "https://PEER.example.org:443/"}
    assert mgr.handle_friend_request(request) is None
    assert list(mgr.friends.friends.values()) == [friend]
    assert friend.secret == "old"
    assert mgr.friends.redeem_invite(token) is not None


@pytest.mark.asyncio
async def test_friend_addresses_checked_per_request() -> None:
    """Only send when every address in the current lookup is public."""
    mgr = MagicMock()
    mgr.hass.async_add_executor_job = AsyncMock(
        side_effect=[
            _addresses("8.8.8.8"),
            _addresses("192.168.1.1"),
            _addresses("8.8.8.8", "192.168.1.1"),
            OSError(),
        ]
    )
    remote = RemoteLink(mgr)
    url = "https://peer.example.org"
    with patch(
        "custom_components.chatassistant.session.remote_link.async_get_clientsession"
    ) as client:
        post = client.return_value.post
        response = post.return_value.__aenter__.return_value
        response.status = 200
        response.json.return_value = {"status": "ok"}
        assert await remote._async_post_remote(url, "key", "ping", {}, 8, False)
        post.assert_called_once()
        post.reset_mock()
        for action in ("ping", "call_offer", "friend_removed"):
            if action == "friend_removed":
                mgr.friends.by_url.return_value = None
            result = await remote._async_post_remote(url, "key", action, {}, 8, False)
            assert result is None
            post.assert_not_called()
    assert mgr.hass.async_add_executor_job.await_count == 4


@pytest.mark.parametrize("value", [
    "http://host.example", "https://*.example", "https://10.0.0.0/8",
    "https://10.0.0.1-10.0.0.2", "https://user@host.example",
    "https://host.example/path", "https://host.example?query", "https://host.example#",
    "https://host.example:0", "https://host.example:65536", "https://localhost",
    "https://[::1]", "https://127.1", "https://169.254.169.254",
])
def test_invalid_origin(value: str) -> None:
    assert friend_origin(value) is None


@pytest.mark.parametrize("allowed", [False, True])
@pytest.mark.parametrize("ip", [
    "127.0.0.1", "::1", "::ffff:127.0.0.1", "169.254.1.1", "fe80::1",
    "0.0.0.0", "::", "224.0.0.1", "ff02::1", "169.254.169.254",
    "100.100.100.200", "fd00:ec2::254", "168.63.129.16", "192.0.2.1",
])
async def test_forbidden_answers(ip: str, allowed: bool) -> None:
    hass = MagicMock()
    origin = "https://peer.example.org"
    grants = [origin] if allowed else []
    hass.config_entries.async_entries.return_value = [
        MagicMock(options={"friend_origins": grants})
    ]
    hass.async_add_executor_job = AsyncMock(return_value=_addresses("8.8.8.8", ip))
    with pytest.raises(LinkPreviewError, match="blocked_address"):
        await _async_friend_addresses(hass, URL(origin))


@pytest.mark.parametrize("ip", [
    "10.1.2.3", "172.20.1.2", "192.168.0.1", "100.65.2.3", "fd00::2",
])
async def test_exact_grants_and_revocation(ip: str) -> None:
    hass = MagicMock()
    origin = "https://peer.example.org:8123"
    grants = [origin]
    hass.config_entries.async_entries.return_value = [
        MagicMock(options={"friend_origins": grants})
    ]
    hass.async_add_executor_job = AsyncMock(return_value=_addresses(ip))
    assert await _async_friend_addresses(hass, URL(origin)) == [ip]
    for wrong in ("https://peer.example.org", "https://sub.peer.example.org:8123"):
        with pytest.raises(LinkPreviewError):
            await _async_friend_addresses(hass, URL(wrong))
    grants.clear()
    with pytest.raises(LinkPreviewError):
        await _async_friend_addresses(hass, URL(origin))


async def test_invitation_warnings() -> None:
    hass = MagicMock()
    hass.async_add_executor_job = AsyncMock(side_effect=[
        _addresses("192.168.2.2"), _addresses("8.8.8.8"), OSError(), TimeoutError(), []
    ])
    for addr in ("", "http://home.example"):
        assert await invite_warning(hass, addr) == "missing"
    for addr in ("https://one.ts.net", "https://one.tailnet", "https://100.64.1.2"):
        assert await invite_warning(hass, addr) == "private"
    hass.async_add_executor_job.assert_not_called()
    for reason in ("private", "", "dns", "dns", "dns"):
        assert await invite_warning(hass, "https://peer.example.org") == reason


@pytest.mark.parametrize(("failure", "key"), [
    (OSError(), "friend_dns"), (TimeoutError(), "unreachable"),
    (_addresses("192.168.0.4"), "friend_private"),
])
async def test_redeem_failure(failure: object, key: str) -> None:
    mgr = _DummyManager()
    mgr.hass.async_add_executor_job = AsyncMock(side_effect=[failure])
    code = encode_invite("https://peer.example.org", "x" * 32, "Peer")
    with (
        patch("custom_components.chatassistant.friend_manager.async_get_clientsession"),
        pytest.raises(HomeAssistantError) as err,
    ):
        await mgr.async_accept_friend_invite(code, None, True, "Local")
    assert err.value.translation_key == key


async def test_private_households() -> None:
    """Two independent stores exchange CAF2 and authenticated pings over pinned IPs."""
    a, b = _DummyManager(), _DummyManager()
    a._remote_url = "https://one.home:8123"
    b._remote_url = "https://two.home:8123"
    targets = {"10.0.0.1": a, "10.0.0.2": b}
    grants = {a: [b._remote_url], b: [a._remote_url]}
    for home, ip in ((a, "10.0.0.2"), (b, "10.0.0.1")):
        home.hass.config_entries.async_entries.return_value = [
            MagicMock(options={"friend_origins": grants[home]})
        ]
        home.hass.async_add_executor_job = AsyncMock(return_value=_addresses(ip))
        home.hass.async_create_task.side_effect = lambda coro: coro.close()
        home.remote_provider = "friend"
        home.remote_url = ""
        home.cf_client_id = ""
        home.asymmetric_reverse = False
        home.version = "1.2.3"
        home._external_presence_for = MagicMock(return_value="online")
        home._async_post_remote = RemoteLink(home)._async_post_remote
        home._update_friend_url_issue = MagicMock()
        del home.sync_friend_stations

    @asynccontextmanager
    async def post(url, **kwargs):
        peer = targets[url.host]
        assert url.port == 8123 and not kwargs["allow_redirects"]
        assert kwargs["server_hostname"] == URL(peer._remote_url).host
        body = kwargs["json"]
        if body["action"] == "friend_request":
            reply = peer.handle_friend_request(body)
        else:
            contact = peer.friends.by_secret(body["secret"])
            assert contact
            reply = await RemoteLink(peer)._async_handle_partner_signal(body, contact)
        yield MagicMock(status=200, json=AsyncMock(return_value=reply))

    session = MagicMock(post=post)
    with (
        patch("custom_components.chatassistant.friend_manager.async_dispatcher_send"),
        patch("custom_components.chatassistant.friend_manager.async_get_clientsession",
              return_value=session),
        patch("custom_components.chatassistant.session.remote_link.async_get_clientsession",
              return_value=session),
    ):
        invite = a.create_friend_invite(None, True, "One")
        friend = await b.async_accept_friend_invite(
            invite["code"], None, True, "Two", pin=invite["pin"]
        )
        sa = next(iter(a._stations.values()))
        sb = b._stations[friend.station_id]
        assert not sa.online and not sb.online
        await b._async_ping_friends()
        assert sa.online and sb.online
        assert sa.version == sb.version == "1.2.3"
        grants[a].clear()
        await b._async_ping_friends()
        assert not sa.online and sa.friend_error == "friend_private"
        assert not sb.online and sb.friend_error == "friend_return"
        grants[a].append(b._remote_url)
        a.hass.async_add_executor_job.side_effect = OSError()
        await b._async_ping_friends()
        assert sa.friend_error == "friend_dns"
        a.hass.async_add_executor_job.side_effect = TimeoutError()
        await b._async_ping_friends()
        assert sa.friend_error == "unreachable"
        a.hass.async_add_executor_job.side_effect = None
        await b._async_ping_friends()
        assert sa.online and sb.online and not sa.friend_error and not sb.friend_error
        await b.async_remove_friend(friend)
        assert not a.friends.friends and not b.friends.friends


@pytest.mark.parametrize(("status", "reason"), [(401, "invite_refused"), (302, "unreachable")])
async def test_invite_http_errors(status: int, reason: str) -> None:
    mgr = _DummyManager()
    mgr.hass.async_add_executor_job = AsyncMock(return_value=_addresses("8.8.8.8"))
    code = encode_invite("https://peer.example.org", "x" * 32, "Peer")
    with (
        patch("custom_components.chatassistant.friend_manager.async_get_clientsession")
        as client,
        pytest.raises(HomeAssistantError) as err,
    ):
        client.return_value.post.return_value.__aenter__.return_value.status = status
        await mgr.async_accept_friend_invite(code, None, True, "Local")
    assert err.value.translation_key == reason
    assert client.return_value.post.call_args.kwargs["allow_redirects"] is False


async def test_grant_does_not_apply_to_other_signals() -> None:
    mgr = _DummyManager()
    origin = "https://peer.example.org"
    mgr.hass.config_entries.async_entries.return_value = [
        MagicMock(options={"friend_origins": [origin]})
    ]
    mgr.hass.async_add_executor_job = AsyncMock(return_value=_addresses("10.0.0.1"))
    mgr.remote_url = ""
    mgr.cf_client_id = ""
    mgr.remote_provider = "custom"
    mgr.asymmetric_reverse = False
    with patch(
        "custom_components.chatassistant.session.remote_link.async_get_clientsession"
    ) as client:
        result = await RemoteLink(mgr)._async_post_remote(
            origin, "other", "ping", {}, 8, False
        )
        assert result is None
        client.return_value.post.assert_not_called()


async def test_revoke_between_pinned_attempts() -> None:
    """One resolution, then no retry to a second private IP after revocation."""
    from aiohttp import ClientConnectorError

    mgr = _DummyManager()
    origin = "https://peer.example.org"
    grants = [origin]
    mgr.hass.config_entries.async_entries.return_value = [
        MagicMock(options={"friend_origins": grants})
    ]
    mgr.hass.async_add_executor_job = AsyncMock(
        side_effect=[_addresses("10.0.0.1", "10.0.0.2"), _addresses("127.0.0.1")]
    )

    def revoke(url, **kwargs):
        assert url.host == "10.0.0.1"
        assert kwargs["server_hostname"] == "peer.example.org"
        grants.clear()
        raise ClientConnectorError(MagicMock(), OSError(111, "offline"))

    code = encode_invite(origin, "x" * 32, "Peer")
    with (
        patch("custom_components.chatassistant.friend_manager.async_get_clientsession")
        as client,
        pytest.raises(HomeAssistantError) as err,
    ):
        client.return_value.post.side_effect = revoke
        await mgr.async_accept_friend_invite(code, None, True, "Local")
    assert err.value.translation_key == "friend_private"
    client.return_value.post.assert_called_once()
    mgr.hass.async_add_executor_job.assert_awaited_once()
