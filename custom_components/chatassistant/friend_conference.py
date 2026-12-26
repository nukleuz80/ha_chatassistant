"""Friends as guests in the house conference (v2.17.0; chat and subtitles v2.18.0).

The house conference is a mesh: every device talks to every other device. A
friend from another Home Assistant joins as a guest. Both Home Assistants
relay the WebRTC signals between the friend's device and each local device,
so the media still flows directly between the devices.

In the station list of a device, a peer behind a friend has the virtual id
``remote_f_<friend id>~<station id over there>``. The host side keeps the
guests of each conference; the guest side remembers which local device is a
guest at which friend. Every signal is checked against both.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import logging
import re
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later

from .const import STATUS_CONFERENCE, STATUS_IDLE
from .friends import Friend, clean_friend_name
from .texts import home_text

if TYPE_CHECKING:
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)

GUEST_CONF_PREFIX = "friend:"
INVITE_TIMEOUT = 90
MAX_GUESTS = 3
SEP = "~"
_STATION_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
# A guest as seen by the other guests of the same host: g-<friend id>-<station>
_ALIAS_RE = re.compile(r"^g-([0-9a-f]{8})-([A-Za-z0-9_.:-]{1,64})$")
# renego: ICE restart after a network switch (v2.59.0)
_KINDS = ("offer", "answer", "ice", "renego")
# An SDP is a few kilobytes, a candidate a few hundred bytes
_MAX_SDP = 32_000
_MAX_CANDIDATE = 2_000


def _fits(value: Any, limit: int) -> bool:
    return isinstance(value, dict) and len(json.dumps(value)) <= limit


def is_virtual(peer_id: Any) -> bool:
    """Whether a peer id points to a device behind a friend."""
    return isinstance(peer_id, str) and SEP in peer_id


@dataclass
class Guest:
    """A friend's device taking part in a local conference."""

    friend_id: str
    station: str
    name: str


class FriendConference:
    """Invites, joins and signal relay between two Home Assistants."""

    def __init__(self, manager: SessionManager) -> None:
        """Keep the manager; all state starts empty."""
        self.m = manager
        # host side: conference id -> virtual id -> guest
        self.guests: dict[str, dict[str, Guest]] = {}
        # host side: friend id -> (conference id, expires, inviting station)
        self.pending: dict[str, tuple[str, float, str]] = {}
        self._expiry_unsub: dict[str, Any] = {}
        # guest side: friend id -> expires (invite received)
        self.invited: dict[str, float] = {}
        # guest side: local station -> (friend id, host name)
        self.guest_of: dict[str, tuple[str, str]] = {}

    # ----- helpers -----

    def _split(self, virtual: str) -> tuple[Friend, str] | None:
        station_part, _, remote_station = virtual.partition(SEP)
        friend = self.m.friends.by_station(station_part)
        if not friend or friend.kind != "ha" or not _STATION_RE.match(remote_station):
            return None
        return friend, remote_station

    def _allowed(self, local_id: str, friend: Friend, remote_station: str) -> bool:
        """A local station may talk to this device behind the friend."""
        station = self.m.get_station(local_id)
        if not station or station.is_remote or station.status != STATUS_CONFERENCE:
            return False
        conf = station.conference_id or ""
        if conf.startswith(GUEST_CONF_PREFIX):
            return self.guest_of.get(local_id, ("",))[0] == friend.friend_id
        guest = self.guests.get(conf, {}).get(f"{friend.station_id}{SEP}{remote_station}")
        return guest is not None

    def _post(self, friend: Friend, action: str, payload: dict[str, Any]) -> None:
        self.m.hass.async_create_task(
            self.m._async_post_remote(
                friend.url, friend.secret, action, payload, 10, queueable=False
            )
        )

    def _alias(self, guest: Guest) -> str:
        return f"g-{guest.friend_id}-{guest.station}"

    def _guest_by_alias(self, conf: str, alias: str) -> tuple[str, Guest] | None:
        match = _ALIAS_RE.match(alias)
        if not match:
            return None
        friend = self.m.friends.friends.get(match.group(1))
        if not friend:
            return None
        vid = f"{friend.station_id}{SEP}{match.group(2)}"
        guest = self.guests.get(conf, {}).get(vid)
        return (vid, guest) if guest else None

    def _conf_of_guest(self, vid: str) -> str | None:
        for conf, guests in self.guests.items():
            if vid in guests:
                return conf
        return None

    def guest_peers(self, conference_id: str) -> list[dict[str, Any]]:
        """Guests a newly joining local device has to call too."""
        return [
            {"peer_id": vid, "peer_name": g.name}
            for vid, g in self.guests.get(conference_id, {}).items()
        ]

    def guest_count(self, conference_id: str) -> int:
        """Number of guests in a local conference."""
        return len(self.guests.get(conference_id, {}))

    # ----- host side -----

    async def async_invite(self, station_id: str, friend: Friend) -> str | None:
        """Invite a friend into the conference of a local station; error code or None."""
        station = self.m.get_station(station_id)
        conf = station.conference_id if station else None
        if not station or station.status != STATUS_CONFERENCE or not conf:
            return "not_in_conference"
        if conf.startswith(GUEST_CONF_PREFIX):
            return "not_in_conference"
        if friend.kind != "ha":
            return "not_found"
        if self.guest_count(conf) >= MAX_GUESTS:
            return "too_many_guests"
        if any(g.friend_id == friend.friend_id for g in self.guests.get(conf, {}).values()):
            return "already_in_conference"
        # A new meeting can reuse both the room name and the inviting station.
        members = self.m._conferences.get(conf)
        res = await self.m._async_post_remote(
            friend.url,
            friend.secret,
            "conf_invite",
            {"inviter_name": station.label, "conference": self.m._conference_title(conf)},
            15,
            queueable=False,
        )
        if res and res.get("status") == "busy":
            return "friend_busy"
        if not res or res.get("status") != "ok":
            return "unreachable"
        if not members or self.m._conferences.get(conf) is not members:
            return "not_in_conference"
        self._clear_pending(friend.friend_id)
        self.pending[friend.friend_id] = (conf, time.time() + INVITE_TIMEOUT, station_id)
        # Without an answer the inviting device hears about it (v2.18.1)
        @callback
        def _expired(_now: Any) -> None:
            self._invite_answered(friend, "no_answer")

        # @callback: runs in the event loop, not in a worker thread
        self._expiry_unsub[friend.friend_id] = async_call_later(self.m.hass, INVITE_TIMEOUT, _expired)
        return None

    def _clear_pending(self, friend_id: str) -> tuple[str, float, str] | None:
        unsub = self._expiry_unsub.pop(friend_id, None)
        if unsub:
            unsub()
        return self.pending.pop(friend_id, None)

    @callback
    def _invite_answered(self, friend: Friend, outcome: str) -> None:
        """Tell the inviting device that the friend declined or did not answer."""
        if outcome == "no_answer":
            self._expiry_unsub.pop(friend.friend_id, None)
        entry = self._clear_pending(friend.friend_id)
        if not entry:
            return
        self.m.send_to_station(
            entry[2],
            {"event_type": "conference_invite_answered", "friend_name": friend.name, "outcome": outcome},
        )

    def _host_join(self, friend: Friend, data: dict[str, Any]) -> dict[str, Any]:
        conf, expires, _ = self._clear_pending(friend.friend_id) or ("", 0.0, "")
        remote_station = data.get("from")
        if expires < time.time() or not conf or not self.m._conferences.get(conf):
            return {"status": "expired"}
        if not isinstance(remote_station, str) or not _STATION_RE.match(remote_station):
            return {"status": "invalid"}
        if self.guest_count(conf) >= MAX_GUESTS:
            return {"status": "full"}
        name = clean_friend_name(data.get("from_name"), friend.url, friend.name)
        if not name.endswith(f"({friend.name})") and name != friend.name:
            name = f"{name} ({friend.name})"
        vid = f"{friend.station_id}{SEP}{remote_station}"
        peers = [
            {"peer_id": sid, "peer_name": s.label}
            for sid in self.m._conferences[conf]
            if (s := self.m.get_station(sid)) and s.status == STATUS_CONFERENCE
        ]
        # The guest calls everyone, including the other guests behind the host
        others = self.guest_peers(conf)
        self.guests.setdefault(conf, {})[vid] = Guest(friend.friend_id, remote_station, name)
        for sid in self.m._conferences[conf]:
            self.m.send_to_station(
                sid,
                {
                    "event_type": "conference_peer_joined",
                    "peer_id": vid,
                    "peer_name": name,
                    "conference_id": conf,
                    "guest": True,
                },
            )
        self.m.friends.touch(friend)
        _LOGGER.info("Friend %s joined conference '%s' as a guest", friend.name, conf)
        return {
            "status": "ok",
            "peers": peers,
            "guests": [
                {"peer_id": self._alias(self.guests[conf][o["peer_id"]]), "peer_name": o["peer_name"]}
                for o in others
            ],
            "conference": self.m._conference_title(conf),
        }

    def _drop_guest(self, conf: str, vid: str) -> None:
        gone = self.guests.get(conf, {}).pop(vid, None)
        if gone is None:
            return
        for other in self.guests.get(conf, {}).values():
            friend = self.m.friends.friends.get(other.friend_id)
            if friend:
                self._post(friend, "conf_peer_left", {"peer": self._alias(gone), "to": other.station})
        if not self.guests.get(conf):
            self.guests.pop(conf, None)
        for sid in self.m._conferences.get(conf, set()):
            self.m.send_to_station(
                sid, {"event_type": "conference_peer_left", "peer_id": vid, "conference_id": conf}
            )

    def host_participant_left(self, conference_id: str, station_id: str, ended: bool) -> None:
        """A local device left: tell the guests; when the conference ends, send them home."""
        if ended:
            for fid, entry in list(self.pending.items()):
                if entry[0] == conference_id:
                    self._clear_pending(fid)
        guests = self.guests.get(conference_id, {})
        friends_told: set[str] = set()
        for guest in list(guests.values()):
            friend = self.m.friends.friends.get(guest.friend_id)
            if not friend:
                continue
            if ended:
                if guest.friend_id not in friends_told:
                    self._post(friend, "conf_end", {})
                    friends_told.add(guest.friend_id)
            else:
                self._post(friend, "conf_peer_left", {"peer": station_id, "to": guest.station})
        if ended:
            self.guests.pop(conference_id, None)

    # ----- guest side -----

    def _guest_invited(self, friend: Friend, data: dict[str, Any]) -> dict[str, Any]:
        ext_presence = self.m._external_presence_for(friend)
        if ext_presence == "invisible":
            return {"status": "offline"}
        targets = [
            s
            for s in self.m._stations.values()
            if self.m._station_accepts_incoming(s)
            and (friend.owner is None or s.user_id == friend.owner)
        ]
        if not targets:
            return {"status": "busy"}
        self.invited[friend.friend_id] = time.time() + INVITE_TIMEOUT
        inviter = clean_friend_name(data.get("inviter_name"), friend.url, friend.name)
        for s in targets:
            self.m.send_to_station(
                s.station_id,
                {
                    "event_type": "conference_invite",
                    "friend_id": friend.friend_id,
                    "friend_name": friend.name,
                    "inviter_name": inviter,
                    "conference": clean_friend_name(
                        data.get("conference"),
                        friend.url,
                        home_text(self.m.hass, "conference_house"),
                    ),
                },
            )
        return {"status": "ok"}

    def decline(self, station_id: str, friend: Friend) -> bool:
        """A local device declines: the invite closes here and the friend hears it (v2.18.1)."""
        if self.invited.pop(friend.friend_id, 0.0) < time.time():
            return False
        for s in self.m._stations.values():
            if not s.is_remote and s.station_id != station_id:
                self.m.send_to_station(
                    s.station_id,
                    {"event_type": "conference_invite_closed", "friend_id": friend.friend_id},
                )
        self._post(friend, "conf_decline", {})
        return True

    async def async_join(self, station_id: str, friend: Friend) -> dict[str, Any]:
        """A local device accepts the invite of a friend; returns peers or error."""
        station = self.m.get_station(station_id)
        if self.invited.pop(friend.friend_id, 0.0) < time.time():
            return {"error": "expired"}
        if not station or station.status != STATUS_IDLE:
            return {"error": "busy"}
        res = await self.m._async_post_remote(
            friend.url,
            friend.secret,
            "conf_join",
            {"from": station_id, "from_name": station.label},
            15,
            queueable=False,
        )
        if not res or res.get("status") != "ok":
            return {"error": "expired" if res and res.get("status") == "expired" else "unreachable"}
        station.status = STATUS_CONFERENCE
        station.conference_id = f"{GUEST_CONF_PREFIX}{friend.friend_id}"
        self.guest_of[station_id] = (friend.friend_id, friend.name)
        peers = []
        for raw in [*res.get("peers", []), *res.get("guests", [])]:
            pid = raw.get("peer_id") if isinstance(raw, dict) else None
            # other guests of the host come as g-<friend>-<station>; the host relays them
            if not isinstance(pid, str) or SEP in pid or not _STATION_RE.match(pid):
                continue
            peers.append(
                {
                    "peer_id": f"{friend.station_id}{SEP}{pid}",
                    "peer_name": clean_friend_name(
                        raw.get("peer_name"), friend.url, friend.name
                    ),
                }
            )
        # the invite is taken: close it on the other devices
        for s in self.m._stations.values():
            if not s.is_remote and s.station_id != station_id:
                self.m.send_to_station(
                    s.station_id,
                    {"event_type": "conference_invite_closed", "friend_id": friend.friend_id},
                )
        self.m.broadcast_station_list()
        return {
            "peers": peers,
            "conference": clean_friend_name(
                res.get("conference"),
                friend.url,
                home_text(self.m.hass, "conference_house"),
            ),
            "host": friend.name,
        }

    def guest_left(self, station_id: str, conference_id: str) -> None:
        """A local guest device left the conference at a friend."""
        friend_id, host = self.guest_of.pop(station_id, ("", ""))
        friend = self.m.friends.friends.get(friend_id or conference_id[len(GUEST_CONF_PREFIX):])
        if friend:
            self._post(friend, "conf_leave", {"from": station_id})
        self._finish_guest_transcript(station_id, conference_id, host or (friend.name if friend else ""))

    def _finish_guest_transcript(self, station_id: str, conference_id: str, host: str) -> None:
        """The guest gets its own protocol of the conference at the friend (v2.18.0)."""
        host = host or home_text(self.m.hass, "call_friend")
        self.m._finish_transcript(
            f"conf:{conference_id}",
            {station_id},
            host,
            home_text(self.m.hass, "conference_at", name=host),
        )

    # ----- chat and subtitles (v2.18.0) -----

    def relay_out(self, station_id: str, action: str, payload: dict[str, Any]) -> None:
        """A local device wrote or said something: pass it to the other homes."""
        station = self.m.get_station(station_id)
        conf = station.conference_id if station else None
        if not station or not conf:
            return
        base = {"from": station_id, "from_name": station.label, **payload}
        if conf.startswith(GUEST_CONF_PREFIX):
            friend_id, _ = self.guest_of.get(station_id, ("", ""))
            friend = self.m.friends.friends.get(friend_id)
            if friend:
                self._post(friend, action, base)
            return
        for guest in self.guests.get(conf, {}).values():
            friend = self.m.friends.friends.get(guest.friend_id)
            if friend:
                self._post(friend, action, {**base, "to": guest.station})

    def _event_for(self, action: str, sender: str, name: str, data: dict[str, Any]) -> dict[str, Any]:
        if action == "conf_chat":
            return {
                "event_type": "chat_message",
                "sender_id": sender,
                "sender_name": name,
                "text": data.get("text") or "",
                "image": data.get("image"),
                "media": None,
                "timestamp": data.get("timestamp") if isinstance(data.get("timestamp"), (int, float)) else time.time() * 1000,
                "is_conference": True,
            }
        return {
            "event_type": "transcription",
            "sender_id": sender,
            "sender_name": name,
            "text": data.get("text") or "",
            "is_final": True,
            "is_conference": True,
        }

    def _record(self, conf: str | None, action: str, name: str, text: str) -> None:
        if conf and action == "conf_tx" and text.strip():
            self.m._session_transcripts.setdefault(f"conf:{conf}", []).append(
                {"sender": name, "text": text.strip(), "time": time.time()}
            )

    def _media_in(self, action: str, friend: Friend, data: dict[str, Any]) -> dict[str, Any]:
        sender, target = data.get("from"), data.get("to")
        text = data.get("text") or ""
        if not isinstance(sender, str) or not _STATION_RE.match(sender) or not isinstance(text, str):
            return {"status": "invalid"}
        if not text.strip() and not data.get("image"):
            return {"status": "invalid"}
        vid = f"{friend.station_id}{SEP}{sender}"
        if isinstance(target, str) and self.guest_of.get(target, ("",))[0] == friend.friend_id:
            # guest side: a line from the conference at the friend
            name = clean_friend_name(data.get("from_name"), friend.url, friend.name)
            station = self.m.get_station(target)
            self.m.send_to_station(target, self._event_for(action, vid, name, data))
            self._record(station.conference_id if station else None, action, name, text)
            return {"status": "ok"}
        conf = self._conf_of_guest(vid)
        if not conf:
            return {"status": "unknown_peer"}
        guest = self.guests[conf][vid]
        event = self._event_for(action, vid, guest.name, data)
        for sid in self.m._conferences.get(conf, set()):
            self.m.send_to_station(sid, event)
        self._record(conf, action, guest.name, text)
        for other in self.guests[conf].values():
            if other.friend_id == friend.friend_id:
                continue
            other_friend = self.m.friends.friends.get(other.friend_id)
            if other_friend:
                payload: dict[str, Any] = {
                    k: data[k] for k in ("text", "image", "timestamp") if k in data
                }
                self._post(
                    other_friend,
                    action,
                    {"from": self._alias(guest), "from_name": guest.name, "to": other.station, **payload},
                )
        return {"status": "ok"}

    def _mute_in(self, friend: Friend, data: dict[str, Any]) -> dict[str, Any]:
        """A device behind a friend muted or unmuted its microphone (v2.27.0)."""
        sender, target, muted = data.get("from"), data.get("to"), data.get("muted")
        if not isinstance(sender, str) or not _STATION_RE.match(sender) or not isinstance(muted, bool):
            return {"status": "invalid"}
        vid = f"{friend.station_id}{SEP}{sender}"
        event = {"event_type": "peer_muted", "sender_id": vid, "muted": muted, "is_conference": True}
        if isinstance(target, str) and self.guest_of.get(target, ("",))[0] == friend.friend_id:
            self.m.send_to_station(target, event)
            return {"status": "ok"}
        conf = self._conf_of_guest(vid)
        if not conf:
            return {"status": "unknown_peer"}
        guest = self.guests[conf][vid]
        for sid in self.m._conferences.get(conf, set()):
            self.m.send_to_station(sid, event)
        for other in self.guests[conf].values():
            if other.friend_id == friend.friend_id:
                continue
            other_friend = self.m.friends.friends.get(other.friend_id)
            if other_friend:
                self._post(
                    other_friend,
                    "conf_mute",
                    {"from": self._alias(guest), "from_name": guest.name, "to": other.station, "muted": muted},
                )
        return {"status": "ok"}

    # ----- relay -----

    def send_signal(self, local_id: str, virtual: str, kind: str, payload: dict[str, Any]) -> bool:
        """A local device sends an offer, answer or ICE candidate to a peer behind a friend."""
        parts = self._split(virtual)
        if not parts or kind not in _KINDS:
            return False
        friend, remote_station = parts
        if not self._allowed(local_id, friend, remote_station):
            return False
        station = self.m.get_station(local_id)
        self._post(
            friend,
            "conf_signal",
            {
                "kind": kind,
                "from": local_id,
                "from_name": station.label if station else local_id,
                "to": remote_station,
                **payload,
            },
        )
        return True

    def _relay_between_guests(
        self, friend: Friend, sender: str, target: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Host: pass a signal from one guest to a guest of another friend."""
        vid = f"{friend.station_id}{SEP}{sender}"
        conf = self._conf_of_guest(vid)
        found = self._guest_by_alias(conf, target) if conf else None
        if not conf or not found:
            return {"status": "unknown_peer"}
        _, other = found
        other_friend = self.m.friends.friends.get(other.friend_id)
        if not other_friend or other_friend.friend_id == friend.friend_id:
            return {"status": "unknown_peer"}
        me = self.guests[conf][vid]
        payload: dict[str, Any] = {
            k: data[k] for k in ("sdp", "candidate") if k in data
        }
        self._post(
            other_friend,
            "conf_signal",
            {"kind": data["kind"], "from": self._alias(me), "from_name": me.name, "to": other.station, **payload},
        )
        return {"status": "ok"}

    def _relay_in(self, friend: Friend, data: dict[str, Any]) -> dict[str, Any]:
        kind = data.get("kind")
        sender = data.get("from")
        target = data.get("to")
        if kind not in _KINDS or not isinstance(sender, str) or not isinstance(target, str):
            return {"status": "invalid"}
        if not (_fits(data.get("candidate"), _MAX_CANDIDATE) if kind == "ice" else _fits(data.get("sdp"), _MAX_SDP)):
            return {"status": "invalid"}
        if _ALIAS_RE.match(target) and _STATION_RE.match(sender):
            return self._relay_between_guests(friend, sender, target, data)
        if not _STATION_RE.match(sender) or not self._allowed(target, friend, sender):
            return {"status": "unknown_peer"}
        vid = f"{friend.station_id}{SEP}{sender}"
        station = self.m.get_station(target)
        conf = station.conference_id if station else None
        guest = self.guests.get(conf or "", {}).get(vid)
        name = (
            guest.name
            if guest
            else clean_friend_name(data.get("from_name"), friend.url, friend.name)
        )
        if kind == "offer":
            sdp = data.get("sdp")
            if not isinstance(sdp, dict):
                return {"status": "invalid"}
            event = {
                "event_type": "incoming_call",
                "session_id": f"conf_{vid}_{target}",
                "caller_id": vid,
                "caller_name": name,
                "call_mode": "video",
                "sdp": sdp,
                "is_conference": True,
                "conference_id": conf,
            }
        elif kind == "renego":
            sdp = data.get("sdp")
            if not isinstance(sdp, dict) or sdp.get("type") not in ("offer", "answer"):
                return {"status": "invalid"}
            event = {
                "event_type": "renegotiate",
                "sender_id": vid,
                "sdp": {"type": sdp["type"], "sdp": str(sdp.get("sdp") or "")},
            }
        elif kind == "answer":
            sdp = data.get("sdp")
            if not isinstance(sdp, dict):
                return {"status": "invalid"}
            event = {
                "event_type": "call_answered",
                "callee_id": vid,
                "accepted_mode": "video",
                "sdp": sdp,
                "is_conference": True,
                "conference_id": conf,
            }
        else:
            candidate = data.get("candidate")
            if not isinstance(candidate, dict):
                return {"status": "invalid"}
            event = {"event_type": "ice_candidate", "sender_id": vid, "candidate": candidate}
        self.m.send_to_station(target, event)
        return {"status": "ok"}

    async def async_handle(self, action: str, data: dict[str, Any], friend: Friend) -> dict[str, Any]:
        """Conference signals from a friend."""
        if action == "conf_invite":
            return self._guest_invited(friend, data)
        if action == "conf_join":
            return self._host_join(friend, data)
        if action == "conf_decline":
            self._invite_answered(friend, "declined")
            return {"status": "ok"}
        if action == "conf_signal":
            return self._relay_in(friend, data)
        if action in ("conf_chat", "conf_tx"):
            return self._media_in(action, friend, data)
        if action == "conf_mute":
            return self._mute_in(friend, data)
        if action == "conf_leave":
            sender = data.get("from")
            if isinstance(sender, str):
                vid = f"{friend.station_id}{SEP}{sender}"
                for conf in list(self.guests):
                    self._drop_guest(conf, vid)
            return {"status": "ok"}
        if action == "conf_peer_left":
            peer, target = data.get("peer"), data.get("to")
            if (
                isinstance(peer, str)
                and isinstance(target, str)
                and _STATION_RE.match(peer)
                and self.guest_of.get(target, ("",))[0] == friend.friend_id
            ):
                self.m.send_to_station(
                    target,
                    {
                        "event_type": "conference_peer_left",
                        "peer_id": f"{friend.station_id}{SEP}{peer}",
                    },
                )
            return {"status": "ok"}
        if action == "conf_end":
            for sid, (fid, _) in list(self.guest_of.items()):
                if fid == friend.friend_id:
                    self.guest_of.pop(sid, None)
                    station = self.m.get_station(sid)
                    if station and station.conference_id == f"{GUEST_CONF_PREFIX}{fid}":
                        station.status = STATUS_IDLE
                        station.conference_id = None
                    self._finish_guest_transcript(sid, f"{GUEST_CONF_PREFIX}{fid}", friend.name)
                    self.m.send_to_station(sid, {"event_type": "conference_ended", "host": friend.name})
            self.m.broadcast_station_list()
            return {"status": "ok"}
        return {"error": "unsupported_action", "action": action}

    def async_unload(self) -> None:
        """Cancel invite timers."""
        for fid in list(self._expiry_unsub):
            self._clear_pending(fid)

    def forget_friend(self, friend: Friend) -> None:
        """A removed friend leaves every conference."""
        self._clear_pending(friend.friend_id)
        self.invited.pop(friend.friend_id, None)
        for conf in list(self.guests):
            for vid, guest in list(self.guests.get(conf, {}).items()):
                if guest.friend_id == friend.friend_id:
                    self._drop_guest(conf, vid)
