from __future__ import annotations

from time import time
from unittest.mock import AsyncMock, Mock

from custom_components.chatassistant import friend_conference as fc, friends


def test_reject_invalid_invites() -> None:
    for url in (None, "https://[", "https://example.invalid/?query"):
        assert friends.clean_url(url) is None
    assert friends._validate_invite_dict([]) is None
    assert (
        friends._validate_invite_dict({"u": "https://example.invalid", "t": "short"})
        is None
    )
    for code in (
        None,
        "x" * 1601,
        friends.INVITE_PREFIX_V2 + "A",
        friends.INVITE_PREFIX_V2 + "AAAA",
    ):
        assert friends.decode_invite(code) is None


async def test_invite_limits_and_expiry() -> None:
    manager = Mock(_stations={})
    manager._async_post_remote = AsyncMock(return_value=None)
    conf = fc.FriendConference(manager)
    friend = Mock(kind="ha", friend_id="abc")
    station = manager.get_station.return_value
    station.status = fc.STATUS_CONFERENCE
    station.conference_id = fc.GUEST_CONF_PREFIX + "remote"
    assert await conf.async_invite("desk", friend) == "not_in_conference"
    station.conference_id = "local"
    assert await conf.async_invite("desk", Mock(kind="room")) == "not_found"
    conf.guests["local"] = {
        str(i): fc.Guest(str(i), "test", "guest") for i in range(fc.MAX_GUESTS)
    }
    assert await conf.async_invite("desk", friend) == "too_many_guests"
    conf.guests.clear()
    manager._async_post_remote.assert_not_called()
    assert await conf.async_invite("desk", friend) == "unreachable"
    assert conf._guest_invited(friend, {}) == {"status": "busy"}
    assert not conf.decline("desk", friend)
    conf.invited["abc"] = time() + 60
    assert await conf.async_join("desk", friend) == {"error": "busy"}
    station.status = fc.STATUS_IDLE
    conf.invited["abc"] = time() + 60
    manager._async_post_remote.return_value = {"status": "expired"}
    assert await conf.async_join("desk", friend) == {"error": "expired"}
    conf.pending["abc"] = ("local", time() + 60, "desk")
    conf.host_participant_left("local", "desk", True)
    assert not conf.pending


def test_relay_validates_guest_and_signal() -> None:
    manager = Mock()
    manager.friends.friends = {}
    conf = fc.FriendConference(manager)
    friend = Mock(kind="ha", station_id="remote", friend_id="12345678")
    assert conf._split("bad") is None
    assert conf._guest_by_alias("local", "bad") is None
    assert conf._guest_by_alias("local", "g-12345678-remote") is None
    for data in ({}, {"from": "remote", "text": " "}):
        assert conf._media_in("conf_chat", friend, data) == {"status": "invalid"}
    base = {"from": "a", "to": "desk", "kind": "ice"}
    assert conf._relay_in(friend, {}) == {"status": "invalid"}
    assert conf._relay_in(friend, base) == {"status": "invalid"}
    assert conf._relay_in(friend, {**base, "to": "g-12345678-b", "candidate": {}}) == {
        "status": "unknown_peer"
    }
    station = manager.get_station.return_value
    station.status = fc.STATUS_CONFERENCE
    station.conference_id = "local"
    station.is_remote = False
    vid = f"remote{fc.SEP}a"
    conf.guests["local"] = {vid: fc.Guest(friend.friend_id, "a", "guest")}
    assert conf._relay_in(
        friend, {**base, "kind": "renego", "sdp": {"type": "bad"}}
    ) == {"status": "invalid"}
    manager.send_to_station.assert_not_called()
    assert conf._relay_in(friend, {**base, "candidate": {}}) == {"status": "ok"}
    manager.send_to_station.assert_called_once_with(
        "desk", {"event_type": "ice_candidate", "sender_id": vid, "candidate": {}}
    )
