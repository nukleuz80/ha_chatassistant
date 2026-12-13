"""Unit tests for FriendConference (friend_conference.py)."""
from __future__ import annotations

import time
from types import SimpleNamespace
from unittest.mock import MagicMock

from custom_components.chatassistant.const import STATUS_CONFERENCE
from custom_components.chatassistant.friend_conference import (
    MAX_GUESTS,
    FriendConference,
    is_virtual,
)
from custom_components.chatassistant.friends import Friend
import pytest


def _make_conf() -> tuple[FriendConference, MagicMock, Friend]:
    friend = Friend(
        friend_id="abcd1234",
        name="Alice",
        url="https://alice.example.org",
        secret="sec",
        owner=None,
    )
    mgr = MagicMock()
    mgr._conferences = {"conf1": {"st1"}}
    mgr.get_station.return_value = SimpleNamespace(
        station_id="st1",
        label="Kitchen",
        status=STATUS_CONFERENCE,
        conference_id="conf1",
        is_remote=False,
    )
    mgr.friends.by_station.return_value = friend
    mgr._conference_title.return_value = "Family"
    fc = FriendConference(mgr)
    return fc, mgr, friend


def test_guest_join_limits_and_expiry() -> None:
    """Test conference guest limit (MAX_GUESTS), expired invites, and invalid IDs."""
    fc, _, friend = _make_conf()
    assert is_virtual("remote_f_abcd1234~st_remote") is True
    assert is_virtual("st1") is False

    # Expired or missing pending invite
    assert fc._host_join(friend, {"from": "st_r1"}) == {"status": "expired"}

    # Invalid station id
    fc.pending[friend.friend_id] = ("conf1", time.time() + 60, "st1")
    assert fc._host_join(friend, {"from": "bad station id!"}) == {"status": "invalid"}

    # Full conference (MAX_GUESTS reached)
    for i in range(MAX_GUESTS):
        fc.guests.setdefault("conf1", {})[f"remote_f_abcd1234~g{i}"] = MagicMock()
    fc.pending[friend.friend_id] = ("conf1", time.time() + 60, "st1")
    assert fc._host_join(friend, {"from": "st_extra"}) == {"status": "full"}

    # Successful join when space available
    fc.guests["conf1"].clear()
    fc.pending[friend.friend_id] = ("conf1", time.time() + 60, "st1")
    res = fc._host_join(friend, {"from": "st_r1", "from_name": "Living"})
    assert res["status"] == "ok"
    assert fc.guest_count("conf1") == 1


def test_signal_relay_permissions_and_cleanup() -> None:
    """Test signal authorization, size limits, unload, and forget_friend."""
    fc, mgr, friend = _make_conf()

    # Unauthorized local station or unknown virtual peer rejected
    assert fc.send_signal("st1", f"{friend.station_id}~st_r1", "offer", {"sdp": "x"}) is False

    # Authorized host conference -> guest
    fc.pending[friend.friend_id] = ("conf1", time.time() + 60, "st1")
    fc._host_join(friend, {"from": "st_r1", "from_name": "Living"})
    assert fc.send_signal("st1", f"{friend.station_id}~st_r1", "offer", {"sdp": "x"}) is True
    mgr.hass.async_create_task.assert_called()

    # Oversized incoming relay payload rejected
    assert fc._relay_in(
        friend,
        {
            "kind": "offer",
            "from": "st_r1",
            "to": "st1",
            "payload": {"sdp": "x" * 40_000},
        },
    ) == {"status": "invalid"}

    # Unload & forget_friend clean up state
    fc.forget_friend(friend)
    assert fc.guest_count("conf1") == 0
    fc.async_unload()
    assert fc.pending == {}


@pytest.mark.asyncio
async def test_async_handle_unknown_and_mute() -> None:
    """Test unknown action error path and mute relay handling."""
    fc, _, friend = _make_conf()
    assert await fc.async_handle("unknown_action", {}, friend) == {
        "error": "unsupported_action",
        "action": "unknown_action",
    }
    assert await fc.async_handle("conf_mute", {"muted": True}, friend) == {
        "status": "invalid"
    }
