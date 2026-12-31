"""Call log kept in Home Assistant (v2.22.0).

Every call, conference and ring-all call is written down once: who took part,
when it rang, when it was answered and how long it lasted. The log follows the
station states (ringing → connected/conference → idle) that the session
manager announces with every station list broadcast, so it does not depend on
the many signalling paths (local, partner, friend, polling) a call can take.

The data stays in .storage/chatassistant.call_log; it can be switched off and
is pruned after the configured number of days.
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
import logging
from math import isfinite
import time
from typing import TYPE_CHECKING, Any
import uuid

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store

from .access import CAMERAS, PHONE
from .const import (
    CALL_LOG_MAX_RECORDS,
    CALL_LOG_STORE_KEY,
    SIGNAL_CALL_LOG_UPDATED,
    STATUS_CONFERENCE,
    STATUS_CONNECTED,
    STATUS_RINGING,
)
from .flush_store import FlushableStore
from .texts import home_text

if TYPE_CHECKING:
    from .models import CallSession, StationInfo
    from .telephony import PhoneCall

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1
ACTIVE_STATES = (STATUS_RINGING, STATUS_CONNECTED, STATUS_CONFERENCE)
IMPORT_STATUS = {
    "connected": "answered",
    "missed": "missed",
    "rejected": "declined",
    "no_answer": "missed",
}


@dataclass
class _Leg:
    """One local station taking part in an open record."""

    record_id: str
    peer: str


# The household shares these calls, but only with users of the matching area
_KIND_AREAS: dict[Any, str] = {"phone": PHONE, "door_sign": CAMERAS}


def _participant(station: StationInfo | None, station_id: str, now: float) -> dict[str, Any]:
    return {
        "id": station_id,
        "name": station.label if station else station_id,
        "user_id": station.user_id if station else None,
        "friend_id": station.friend_id if station else None,
        "remote": bool(station.is_remote) if station else False,
        "joined": now,
        "left": None,
        "answered": False,
    }


def _owns_participant(
    participant: Mapping[str, object], user_id: str | None, station_id: str | None
) -> bool:
    """A reused station ID must never override a known account mismatch."""
    if participant.get("remote"):
        return False
    owner = participant.get("user_id")
    if user_id and owner:
        return owner == user_id
    return bool(station_id and participant.get("id") == station_id)


def _valid_record(record: Any) -> bool:
    """Check fields used for retention, statistics and participant visibility."""
    if not isinstance(record, dict) or not isinstance(record.get("participants"), list):
        return False
    for value in (
        record.get("started"),
        record.get("ended", 0),
        record.get("talk_s", 0),
    ):
        if type(value) is not int and not (
            isinstance(value, float) and isfinite(value)
        ):
            return False
    return all(
        isinstance(part, dict) and isinstance(part.get("id"), str)
        for part in record["participants"]
    )


class CallLog:
    """Stored call records, newest first, plus the calls still running."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; async_load() reads it."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = FlushableStore(
            hass, STORE_VERSION, CALL_LOG_STORE_KEY, private=True
        )
        self.enabled = True
        self.retention_days = 365
        self.visibility = "own"
        self._records: list[dict[str, Any]] = []
        self._open: dict[str, dict[str, Any]] = {}
        self._legs: dict[str, _Leg] = {}
        self._loaded = False
        # Told about every finished call, e.g. for the missed-call push (v2.25.0)
        self.on_finished: Callable[[dict[str, Any]], None] | None = None
        # Station names for landline records (v2.32.0)
        self.stations_lookup: Callable[[str], StationInfo | None] | None = None

    # ------------------------------------------------------------------ setup
    async def async_load(self) -> None:
        """Read the stored records once."""
        if self._loaded:
            return
        data = await self._store.async_load()
        records = data.get("records", []) if isinstance(data, dict) else None
        if not isinstance(records, list):
            if data is not None:
                _LOGGER.warning("Ignoring invalid call log storage format")
            records = []
        loaded = [record for record in records if _valid_record(record)]
        if len(loaded) != len(records):
            _LOGGER.warning("Ignoring invalid call log records")
        # Records finished before the load completed come first (newest)
        self._records = self._records + loaded
        self._loaded = True
        if self.prune():
            self._save()

    def configure(self, enabled: bool, retention_days: int, visibility: str) -> None:
        """Apply the options; switching off forgets running calls."""
        self.enabled = enabled
        self.retention_days = max(0, int(retention_days))
        self.visibility = visibility if visibility in ("own", "all") else "own"
        if not enabled:
            self._open.clear()
            self._legs.clear()
        elif self._loaded and self.prune():
            self._save()

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"records": self._records}, 2)
        async_dispatcher_send(self._hass, SIGNAL_CALL_LOG_UPDATED)

    def prune(self, now: float | None = None) -> bool:
        """Drop records older than the retention; True when something went."""
        before = len(self._records)
        if self.retention_days:
            limit = (now or time.time()) - self.retention_days * 86400
            self._records = [r for r in self._records if r.get("started", 0) >= limit]
        del self._records[CALL_LOG_MAX_RECORDS:]
        return len(self._records) != before

    @callback
    def prune_now(self, _now: Any = None) -> None:
        """Periodic clean-up of records past the retention."""
        if self._loaded and self.prune():
            self._save()

    async def async_clear(self) -> int:
        """Delete every stored record."""
        count = len(self._records)
        self._records = []
        self._save()
        return count

    def delete_own(
        self, record_id: str, user_id: str | None, station_id: str | None
    ) -> bool:
        """Delete one call record belonging to this user or station (GDPR Art. 17)."""
        for idx, record in enumerate(self._records):
            if record.get("id") != record_id:
                continue
            owns = any(
                _owns_participant(p, user_id, station_id)
                for p in record.get("participants") or []
            )
            if not owns:
                return False
            del self._records[idx]
            self._save()
            return True
        return False

    # -------------------------------------------------------------- tracking
    @callback
    def observe(
        self,
        stations: dict[str, StationInfo],
        sessions: Iterable[CallSession],
        now: float | None = None,
    ) -> None:
        """Compare the station states with the open records and update them."""
        if not self.enabled:
            return
        now = now or time.time()
        sessions = list(sessions)
        ids = [sid for sid, st in stations.items() if not st.is_remote]
        ids += [sid for sid in self._legs if sid not in stations]
        for sid in ids:
            station = stations.get(sid)
            peer = self._peer_of(station)
            leg = self._legs.get(sid)
            if peer is None:
                if leg:
                    self._close_leg(sid, now)
                continue
            if leg and leg.peer != peer:
                if leg.peer == "all" and not peer.startswith("conf:"):
                    # Ring-all call picked up: the caller now talks to one station
                    leg.peer = peer
                else:
                    self._close_leg(sid, now)
                    leg = None
            if leg is None:
                leg = self._open_leg(sid, station, peer, stations, sessions, now)
            record = self._open.get(leg.record_id)
            if record is None:
                continue
            if station and station.status in (STATUS_CONNECTED, STATUS_CONFERENCE):
                self._mark_answered(record, sid, now)
                if not peer.startswith("conf:") and peer in stations and stations[peer].is_remote:
                    self._mark_answered(record, peer, now)

    @staticmethod
    def _peer_of(station: StationInfo | None) -> str | None:
        if station is None or station.status not in ACTIVE_STATES:
            return None
        if station.status == STATUS_CONFERENCE:
            return f"conf:{station.conference_id}" if station.conference_id else None
        return station.current_peer_id or None

    def _open_leg(
        self,
        sid: str,
        station: StationInfo | None,
        peer: str,
        stations: dict[str, StationInfo],
        sessions: list[CallSession],
        now: float,
        follow: bool = True,
    ) -> _Leg:
        record: dict[str, Any] | None = None
        if peer.startswith("conf:"):
            record = next(
                (r for r in self._open.values() if r.get("conference_key") == peer), None
            )
        else:
            other = self._legs.get(peer)
            peer_station = stations.get(peer)
            if (
                other is None
                and follow
                and peer_station is not None
                and not peer_station.is_remote
                and self._peer_of(peer_station) in (sid, "all")
            ):
                # The other side is not tracked yet (loop order): open it first
                other = self._open_leg(
                    peer, peer_station, self._peer_of(peer_station) or "",
                    stations, sessions, now, follow=False,
                )
            if other and other.record_id in self._open and other.peer in (sid, "all"):
                record = self._open[other.record_id]
        if record is None:
            record = self._new_record(sid, peer, stations, sessions, now)
        leg = _Leg(record["id"], peer)
        self._legs[sid] = leg
        part = self._part(record, sid)
        if part is None:
            record["participants"].append(_participant(station, sid, now))
        else:
            part["left"] = None
        return leg

    def _new_record(
        self,
        sid: str,
        peer: str,
        stations: dict[str, StationInfo],
        sessions: list[CallSession],
        now: float,
    ) -> dict[str, Any]:
        record: dict[str, Any] = {
            "id": uuid.uuid4().hex[:12],
            "kind": "call",
            "started": now,
            "answered": None,
            "ended": None,
            "mode": None,
            "caller": None,
            "status": None,
            "reason": None,
            "participants": [],
            "source": "live",
        }
        if peer.startswith("conf:"):
            record["kind"] = "conference"
            record["conference_key"] = peer
            record["mode"] = "video"
        else:
            # Declined calls may leave their session behind: match the pair exactly
            matching = [
                s
                for s in sessions
                if {s.caller_id, s.callee_id} == {sid, peer}
                or (s.callee_id == "all" and s.caller_id in (sid, peer))
            ]
            session = max(matching, key=lambda s: s.created_at or 0, default=None)
            if session:
                record["caller"] = session.caller_id
                record["mode"] = session.call_mode
                if session.callee_id == "all":
                    record["kind"] = "broadcast"
                record["started"] = min(now, session.created_at or now)
            elif peer in stations and stations[peer].is_remote:
                # A partner or friend calls in: no local session exists
                record["caller"] = peer
            if peer != "all" and peer in stations and stations[peer].is_remote:
                record["participants"].append(_participant(stations[peer], peer, now))
        self._open[record["id"]] = record
        return record

    @staticmethod
    def _part(record: dict[str, Any], sid: str) -> dict[str, Any] | None:
        return next((p for p in record["participants"] if p["id"] == sid), None)

    def _mark_answered(self, record: dict[str, Any], sid: str, now: float) -> None:
        part = self._part(record, sid)
        if part is not None and not part["answered"]:
            part["answered"] = True
            part["joined"] = now if record["kind"] != "conference" else part["joined"]
        if record["answered"] is None and (
            record["kind"] == "conference"
            or sum(1 for p in record["participants"] if p["answered"]) >= 2
        ):
            record["answered"] = now

    def note_declined(self, station_id: str, reason: str = "declined") -> None:
        """A station declined the call it rings for (or the partner did)."""
        leg = self._legs.get(station_id)
        if leg and (record := self._open.get(leg.record_id)):
            record["reason"] = reason

    def _close_leg(self, sid: str, now: float) -> None:
        leg = self._legs.pop(sid, None)
        if leg is None:
            return
        record = self._open.get(leg.record_id)
        if record is None:
            return
        if part := self._part(record, sid):
            part["left"] = now
        if any(other.record_id == record["id"] for other in self._legs.values()):
            return
        self._finish(record, now)

    def _finish(self, record: dict[str, Any], now: float) -> None:
        self._open.pop(record["id"], None)
        record.pop("conference_key", None)
        record["ended"] = now
        for part in record["participants"]:
            if part["left"] is None:
                part["left"] = now
        if record["answered"] is not None:
            record["status"] = "answered"
        elif record["reason"] in ("declined", "busy", "all_declined") or str(
            record["reason"] or ""
        ).startswith("Schnellantwort"):
            record["status"] = "declined"
        else:
            record["status"] = "missed"
        record["ring_s"] = round((record["answered"] or now) - record["started"], 1)
        record["talk_s"] = (
            round(now - record["answered"], 1) if record["answered"] is not None else 0
        )
        if record["kind"] == "conference" and len(record["participants"]) < 2:
            # Alone in the conference room: nothing to remember
            return
        self._records.insert(0, record)
        self.prune(now)
        self._save()
        if self.on_finished is not None:
            self.on_finished(record)

    # -------------------------------------------------------------- reading
    def records(
        self,
        station_id: str | None,
        user_id: str | None,
        is_admin: bool,
        since: float | None = None,
        limit: int = 1000,
        areas: Collection[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Records this user may see, newest first.

        areas restricts a user to the card areas they may use, None means all.
        """
        everything = is_admin or self.visibility == "all"
        out: list[dict[str, Any]] = []
        for record in self._records:
            if since and record.get("started", 0) < since:
                break
            area = _KIND_AREAS.get(record.get("kind"))
            if areas is not None and area is not None and area not in areas:
                continue
            # Landline and door belong to the household: everyone sees them
            if everything or record.get("kind") in ("phone", "door_sign") or any(
                _owns_participant(p, user_id, station_id)
                for p in record["participants"]
            ):
                out.append(record)
                if len(out) >= limit:
                    break
        return out

    # ------------------------------------------------------------ landline
    def add_phone(self, call: PhoneCall, now: float, status: str) -> None:
        """A landline call ended (v2.32.0); status answered/missed/declined/no_answer."""
        if not self.enabled:
            return
        peer = {
            "id": f"tel:{call.number or 'unbekannt'}",
            "name": call.label,
            "number": call.number,
            "user_id": None,
            "friend_id": None,
            "remote": True,
            "joined": call.started,
            "left": now,
            "answered": call.answered is not None,
        }
        participants = [peer]
        if call.station_id:
            participants.append(
                {
                    "id": call.station_id,
                    "name": self._station_name(call.station_id),
                    "user_id": self._station_user(call.station_id),
                    "friend_id": None,
                    "remote": False,
                    "joined": call.answered or call.started,
                    "left": now,
                    "answered": call.answered is not None,
                }
            )
        answered = call.answered
        record = {
            "id": uuid.uuid4().hex[:12],
            "phone_call_id": call.key,
            "kind": "phone",
            "direction": call.direction,
            "started": call.started,
            "answered": answered,
            "ended": now,
            "mode": "audio",
            "caller": peer["id"] if call.direction == "in" else call.station_id,
            "status": "missed" if status == "no_answer" and call.direction == "in" else status,
            "reason": "declined" if status == "declined" else None,
            "participants": participants,
            "source": "phone",
            "ring_s": round((answered or now) - call.started, 1),
            "talk_s": round(now - answered, 1) if answered is not None else 0,
            "transcript_file": call.transcript_filename or None,
            "transcript_lines": call.transcript_lines,
            **({"summary": call.summary} if call.summary else {}),
        }
        self._records.insert(0, record)
        self.prune(now)
        self._save()

    def add_door_sign(
        self,
        name: str,
        started: float,
        answered: float | None,
        station_id: str | None,
        declined: bool,
        mode: str,
    ) -> None:
        """A visitor rang through a QR door sign. No address is kept."""
        if not self.enabled:
            return
        now = time.time()
        participants = [
            {
                "id": "ext:door_sign", "name": name, "user_id": None, "friend_id": None,
                "remote": True, "joined": started, "left": now, "answered": answered is not None,
            }
        ]
        if station_id:
            participants.append(
                {
                    "id": station_id, "name": self._station_name(station_id),
                    "user_id": self._station_user(station_id), "friend_id": None,
                    "remote": False, "joined": answered or started, "left": now,
                    "answered": answered is not None,
                }
            )
        status = "answered" if answered else "declined" if declined else "missed"
        self._records.insert(
            0,
            {
                "id": uuid.uuid4().hex[:12], "kind": "door_sign", "started": started,
                "answered": answered, "ended": now, "mode": mode, "caller": "ext:door_sign",
                "status": status, "reason": "declined" if status == "declined" else None,
                "participants": participants, "source": "door_sign",
                "ring_s": round((answered or now) - started, 1),
                "talk_s": round(now - answered, 1) if answered else 0,
            },
        )
        self.prune(now)
        self._save()

    def add_phone_transcript(
        self, call_id: str, filename: str, lines: int
    ) -> bool:
        """Link a text transcript to a finished or still-active phone call."""
        for record in self._records:
            if record.get("kind") != "phone" or record.get("phone_call_id") != call_id:
                continue
            record["transcript_file"] = filename
            record["transcript_lines"] = max(0, int(lines))
            self._save()
            return True
        return False

    def remove_phone_transcripts(self, filenames: Iterable[str]) -> int:
        """Drop references to transcript files that were deleted."""
        gone = set(filenames)
        changed = 0
        for record in self._records:
            if record.get("transcript_file") not in gone:
                continue
            record["transcript_file"] = None
            record["transcript_lines"] = 0
            changed += 1
        if changed:
            self._save()
        return changed

    def clear_phone_transcripts(self) -> int:
        """Drop all phone transcript references after a global clear."""
        return self.remove_phone_transcripts(
            record["transcript_file"]
            for record in self._records
            if record.get("transcript_file")
        )

    def _station_name(self, station_id: str) -> str:
        station = self.stations_lookup(station_id) if self.stations_lookup else None
        return station.label if station else station_id

    def _station_user(self, station_id: str) -> str | None:
        station = self.stations_lookup(station_id) if self.stations_lookup else None
        return station.user_id if station else None

    # ------------------------------------------------------------- browser
    def add_external(
        self,
        station: StationInfo,
        items: list[dict[str, Any]],
        source: str,
    ) -> int:
        """Take over calls the browser knows (old history, room calls)."""
        known = {
            (round(r.get("started", 0)), p["id"])
            for r in self._records
            for p in r["participants"]
        }
        added = 0
        for item in items:
            started = float(item["timestamp"]) / 1000
            key = (round(started), station.station_id)
            if key in known or any(abs(k[0] - started) < 3 and k[1] == station.station_id for k in known):
                continue
            status = IMPORT_STATUS.get(item.get("status", ""), "answered")
            duration = max(0.0, float(item.get("duration") or 0))
            me = _participant(station, station.station_id, started)
            me["answered"] = status == "answered"
            me["left"] = started + duration
            peer_name = str(item.get("peerName") or home_text(self._hass, "call_unknown"))[:120]
            peer = {
                "id": f"ext:{peer_name}",
                "name": peer_name,
                "user_id": None,
                "friend_id": None,
                "remote": True,
                "joined": started,
                "left": started + duration,
                "answered": status == "answered",
            }
            outgoing = item.get("status") == "no_answer"
            self._records.append(
                {
                    "id": uuid.uuid4().hex[:12],
                    "kind": "conference" if peer_name.startswith(
                        ("Hauskonferenz", "House conference")
                    ) else "call",
                    "started": started,
                    "answered": started if status == "answered" else None,
                    "ended": started + duration,
                    "mode": item.get("mode") if item.get("mode") in ("video", "audio") else None,
                    "caller": station.station_id if outgoing else peer["id"],
                    "status": status,
                    "reason": "declined" if status == "declined" else None,
                    "participants": [me, peer],
                    "source": source,
                    "ring_s": 0,
                    "talk_s": round(duration, 1) if status == "answered" else 0,
                }
            )
            known.add(key)
            added += 1
        if added:
            self._records.sort(key=lambda r: r.get("started", 0), reverse=True)
            self.prune()
            self._save()
        return added
