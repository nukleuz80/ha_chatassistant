"""Unit tests for FriendsMixin (friend_manager.py)."""
from __future__ import annotations

import socket
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.chatassistant.friend_manager import FriendsMixin
from custom_components.chatassistant.friends import (
    FriendStore,
    decode_invite,
    encode_invite,
)
from custom_components.chatassistant.session.remote_link import RemoteLink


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
