"""Call offer/accept/reject/end lifecycle, ring timers, ICE/renegotiation, and mute forwarding."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later

from ..access import CALLS
from ..const import (
    AWAY_BEHAVIOR_REJECT,
    CALL_RING_TIMEOUT,
    DOMAIN,
    ICE_PRIVACY_ALL,
    ICE_PRIVACY_LOCAL_ONLY,
    PRESENCE_AWAY,
    PRESENCE_INVISIBLE,
    REMOTE_STATION_PREFIX,
    STATUS_CONFERENCE,
    STATUS_CONNECTED,
    STATUS_IDLE,
    STATUS_RINGING,
)
from ..friend_conference import is_virtual
from ..models import CallSession
from ..texts import home_text

if TYPE_CHECKING:
    from ..session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)
REMOTE_PARTNER_ID = f"{REMOTE_STATION_PREFIX}partner"
DISCONNECT_GRACE_SECONDS = 30.0
HELD_EVENT_SECONDS = 60.0
HELD_EVENT_MAX = 200
_RENEGOTIATE_TYPES = ("offer", "answer")
_RENEGOTIATE_MAX_SDP = 32_000


class CallCoordinator:
    """Call offer/accept/reject/end lifecycle, ring timers, ICE/renegotiation, and mute forwarding."""

    def __init__(self, mgr: SessionManager) -> None:
        """Bind coordinator to the owning SessionManager."""
        self._mgr = mgr

    def initiate_call_offer(
        self,
        caller_id: str,
        callee_id: str,
        call_mode: str,
        sdp: dict[str, Any],
    ) -> tuple[bool, str]:
        """Handle a call offer from caller to callee (local, remote, or broadcast 'all')."""
        caller = self._mgr.get_station(caller_id)
        if is_virtual(callee_id):
            ok = self._mgr.fconf.send_signal(caller_id, callee_id, "offer", {"sdp": sdp})
            return (
                (True, f"conf_{caller_id}_{callee_id}")
                if ok
                else (False, home_text(self._mgr.hass, "call_error_guest"))
            )

        if callee_id == "all":
            idle_stations = [
                s
                for s in self._mgr._stations.values()
                if s.station_id != caller_id and self._mgr._station_accepts_incoming(s)
            ]
            if not idle_stations:
                return False, home_text(self._mgr.hass, "call_error_nobody")

            session_id = f"call_{caller_id}_all_{int(time.time())}"
            session = CallSession(
                session_id=session_id,
                caller_id=caller_id,
                callee_id="all",
                call_mode=call_mode,
                state=STATUS_RINGING,
                created_at=time.time(),
            )
            self._mgr._sessions[session_id] = session

            if caller:
                caller.status = STATUS_RINGING
                caller.current_peer_id = "all"

            for s in idle_stations:
                s.status = STATUS_RINGING
                s.current_peer_id = caller_id
                self._mgr.send_to_station(
                    s.station_id,
                    {
                        "event_type": "incoming_call",
                        "session_id": session_id,
                        "caller_id": caller_id,
                        "caller_name": (
                            f"{caller.label if caller else caller_id} "
                            f"({home_text(self._mgr.hass, 'call_broadcast')})"
                        ),
                        "call_mode": call_mode,
                        "sdp": sdp,
                        "is_broadcast": True,
                    },
                )

            self._mgr.hass.bus.async_fire(
                f"{DOMAIN}_call_event",
                {
                    "action": "broadcast_incoming_call",
                    "caller_id": caller_id,
                    "caller_name": caller.label if caller else caller_id,
                    "call_mode": call_mode,
                },
            )
            if self._mgr.push.enabled:
                self._mgr.push.incoming_call(
                    caller_id,
                    caller.label if caller else caller_id,
                    home_text(self._mgr.hass, "call_broadcast"),
                    call_mode,
                )
            elif self._mgr.notify_service:
                self._mgr.hass.async_create_task(
                    self._mgr.async_send_push_notification(
                        caller.label if caller else caller_id,
                        "all",
                        session_id,
                        call_mode,
                    )
                )
            self._mgr.announce_call(
                caller.label if caller else caller_id,
                home_text(self._mgr.hass, "call_everyone"),
                call_mode,
                session_id,
                stations={s.station_id for s in idle_stations},
            )
            self._mgr.broadcast_station_list()
            self._mgr._start_ring_timer(caller_id, session_id)
            return True, session_id

        if callee_id == caller_id:
            # A station would ring itself and stay "busy" until the timeout
            return False, home_text(self._mgr.hass, "call_error_self")

        callee = self._mgr.get_station(callee_id)

        if not callee or not callee.visible_to(caller.user_id if caller else None):
            return False, home_text(
                self._mgr.hass, "call_error_unreachable", station=f"'{callee_id}'"
            )

        # Check for multi-party conference mesh calling
        is_conference = (
            caller
            and caller.status == STATUS_CONFERENCE
            and callee.status == STATUS_CONFERENCE
            and caller.conference_id
            and caller.conference_id == callee.conference_id
        )

        if not self._mgr.access.station_allows(callee, CALLS):
            return False, home_text(
                self._mgr.hass, "call_error_not_allowed", station=f"'{callee.label}'"
            )

        if not is_conference and not callee.is_remote:
            eff_callee = self._mgr.presence.effective(callee.station_id)
            if eff_callee == PRESENCE_INVISIBLE:
                return False, home_text(
                    self._mgr.hass, "call_error_unreachable", station=f"'{callee_id}'"
                )
            if (
                eff_callee == PRESENCE_AWAY
                and self._mgr.away_behavior == AWAY_BEHAVIOR_REJECT
            ):
                return False, home_text(
                    self._mgr.hass, "call_error_away", station=f"'{callee_id}'"
                )
        if not is_conference and callee.status != STATUS_IDLE:
            return False, home_text(
                self._mgr.hass, "call_error_busy", station=f"'{callee_id}'"
            )

        if is_conference and caller is not None:
            self._mgr.send_to_station(
                callee.station_id,
                {
                    "event_type": "incoming_call",
                    "session_id": f"conf_{caller_id}_{callee_id}",
                    "caller_id": caller_id,
                    "caller_name": caller.label if caller else caller_id,
                    "call_mode": call_mode,
                    "sdp": sdp,
                    "is_conference": True,
                    "conference_id": caller.conference_id,
                },
            )
            return True, f"conf_{caller_id}_{callee_id}"

        session_id = f"call_{caller_id}_{callee_id}_{int(time.time())}"
        session = CallSession(
            session_id=session_id,
            caller_id=caller_id,
            callee_id=callee_id,
            call_mode=call_mode,
            state=STATUS_RINGING,
            created_at=time.time(),
            is_remote=callee.is_remote,
            remote_url=callee.remote_url if callee.is_remote else None,
        )
        self._mgr._sessions[session_id] = session

        if caller:
            caller.status = STATUS_RINGING
            caller.current_peer_id = callee_id
        callee.status = STATUS_RINGING
        callee.current_peer_id = caller_id

        # Fire HA Bus Event for Automations
        self._mgr.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "incoming_call",
                "caller_id": caller_id,
                "caller_name": caller.label if caller else caller_id,
                "callee_id": callee_id,
                "callee_name": callee.label,
                "call_mode": call_mode,
                "is_remote": callee.is_remote,
            },
        )
        if self._mgr.push.enabled:
            if not callee.is_remote:
                self._mgr.push.incoming_call(
                    caller_id,
                    caller.label if caller else caller_id,
                    callee.label,
                    call_mode,
                    {callee_id},
                )
        elif self._mgr.notify_service:
            self._mgr.hass.async_create_task(
                self._mgr.async_send_push_notification(
                    caller.label if caller else caller_id,
                    callee_id,
                    session_id,
                    call_mode,
                )
            )
        if not callee.is_remote:
            self._mgr.announce_call(
                caller.label if caller else caller_id,
                callee.label,
                call_mode,
                session_id,
                stations={callee_id},
            )

        if callee.is_remote:
            # Deliver call offer to remote partner via HTTPS
            self._mgr.hass.async_create_task(
                self._mgr.async_send_to_remote(
                    "call_offer",
                    {
                        "session_id": session_id,
                        "caller_id": caller_id,
                        "caller_name": caller.label if caller else caller_id,
                        "call_mode": call_mode,
                        "sdp": sdp,
                    },
                    target_url=callee.remote_url,
                )
            )
        else:
            # Local delivery
            self._mgr.send_to_station(
                callee_id,
                {
                    "event_type": "incoming_call",
                    "session_id": session_id,
                    "caller_id": caller_id,
                    "caller_name": caller.label if caller else caller_id,
                    "call_mode": call_mode,
                    "sdp": sdp,
                },
            )

        self._mgr.broadcast_station_list()
        self._mgr._start_ring_timer(caller_id, session_id)
        return True, session_id

    def accept_call(
        self,
        callee_id: str,
        caller_id: str,
        accepted_mode: str,
        sdp: dict[str, Any],
    ) -> bool:
        """Handle call acceptance by callee (local or remote caller)."""
        if is_virtual(caller_id):
            return self._mgr.fconf.send_signal(callee_id, caller_id, "answer", {"sdp": sdp})
        callee = self._mgr.get_station(callee_id)
        caller = self._mgr.get_station(caller_id)

        if not caller and caller_id != REMOTE_PARTNER_ID:
            return False

        # Multi-party conference mesh answer
        is_conference = (
            caller
            and callee
            and caller.status == STATUS_CONFERENCE
            and callee.status == STATUS_CONFERENCE
            and caller.conference_id
            and caller.conference_id == callee.conference_id
        )

        if is_conference and caller is not None:
            self._mgr.send_to_station(
                caller_id,
                {
                    "event_type": "call_answered",
                    "callee_id": callee_id,
                    "accepted_mode": accepted_mode,
                    "sdp": sdp,
                    "is_conference": True,
                    "conference_id": caller.conference_id,
                },
            )
            return True

        if (
            caller
            and not caller.is_remote
            and (
                caller.current_peer_id not in (callee_id, "all")
                or (
                    caller.current_peer_id == "all"
                    and (callee is None or callee.current_peer_id != caller_id)
                )
            )
        ):
            # The caller hung up or another station took a ring-all call
            if callee and callee.current_peer_id == caller_id:
                callee.status = STATUS_IDLE
                callee.current_peer_id = None
                self._mgr.broadcast_station_list()
            return False

        self._mgr._cancel_ring_timer(caller_id)
        if caller and (caller.current_peer_id == "all" or caller.is_remote):
            if not caller.is_remote:
                caller.current_peer_id = callee_id
            for s in self._mgr._stations.values():
                if (
                    not s.is_remote
                    and s.station_id != callee_id
                    and s.current_peer_id == caller_id
                    and s.status == STATUS_RINGING
                ):
                    s.status = STATUS_IDLE
                    s.current_peer_id = None
                    self._mgr.send_to_station(
                        s.station_id,
                        {
                            "event_type": "call_claimed_by_peer",
                            "caller_id": caller_id,
                            "claimed_by": callee_id,
                            "claimed_by_name": callee.label if callee else callee_id,
                        },
                    )

        if callee:
            callee.status = STATUS_CONNECTED
            callee.current_peer_id = caller_id
        if caller:
            caller.status = STATUS_CONNECTED
            caller.current_peer_id = callee_id

        self._mgr.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "call_connected",
                "caller_id": caller_id,
                "callee_id": callee_id,
                "call_mode": accepted_mode,
            },
        )

        if caller and caller.is_remote:
            self._mgr.hass.async_create_task(
                self._mgr.async_send_to_remote(
                    "call_answer",
                    {
                        "callee_id": callee_id,
                        "callee_name": callee.label if callee else callee_id,
                        "accepted_mode": accepted_mode,
                        "sdp": sdp,
                    },
                    target_url=caller.remote_url,
                )
            )
        else:
            self._mgr.send_to_station(
                caller_id,
                {
                    "event_type": "call_answered",
                    "callee_id": callee_id,
                    "accepted_mode": accepted_mode,
                    "sdp": sdp,
                },
            )

        self._mgr.broadcast_station_list()
        return True

    def reject_call(
        self, callee_id: str, caller_id: str, reason: str = "declined"
    ) -> None:
        """Handle call rejection by callee."""
        if is_virtual(caller_id):
            return
        callee = self._mgr.get_station(callee_id)
        caller = self._mgr.get_station(caller_id)
        self._mgr.call_log.note_declined(callee_id, reason)
        if caller and caller.current_peer_id == callee_id:
            self._mgr._cancel_ring_timer(caller_id)

        if caller and caller.current_peer_id == "all":
            if callee:
                callee.status = STATUS_IDLE
                callee.current_peer_id = None
            other_ringing = any(
                s.current_peer_id == caller_id and s.status == STATUS_RINGING
                for s in self._mgr._stations.values()
            )
            if not other_ringing:
                caller.status = STATUS_IDLE
                caller.current_peer_id = None
                self._mgr.send_to_station(
                    caller_id,
                    {
                        "event_type": "call_rejected",
                        "callee_id": "all",
                        "reason": "all_declined",
                    },
                )
            self._mgr.broadcast_station_list()
            return

        if (
            caller
            and caller.is_remote
            and any(
                s.station_id != callee_id
                and not s.is_remote
                and s.current_peer_id == caller_id
                and s.status == STATUS_RINGING
                for s in self._mgr._stations.values()
            )
        ):
            # Partner call still rings elsewhere: only this station declines
            if callee and callee.current_peer_id == caller_id:
                callee.status = STATUS_IDLE
                callee.current_peer_id = None
            self._mgr.broadcast_station_list()
            return
        if callee and callee.current_peer_id == caller_id:
            callee.status = STATUS_IDLE
            callee.current_peer_id = None
        if caller and not caller.is_remote and caller.current_peer_id != callee_id:
            # Stale reject (caller already talks to someone else): ignore
            self._mgr.broadcast_station_list()
            return
        if caller:
            caller.status = STATUS_IDLE
            caller.current_peer_id = None

        if caller and caller.is_remote:
            self._mgr.hass.async_create_task(
                self._mgr.async_send_to_remote(
                    "call_reject",
                    {
                        "callee_id": callee_id,
                        "reason": reason,
                    },
                    target_url=caller.remote_url,
                )
            )
        elif caller:
            self._mgr.send_to_station(
                caller_id,
                {
                    "event_type": "call_rejected",
                    "callee_id": callee_id,
                    "reason": reason,
                },
            )

        self._mgr.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "call_rejected",
                "caller_id": caller_id,
                "callee_id": callee_id,
                "reason": reason,
            },
        )

        # Trigger AI summary if transcript was recorded (e.g. voicemail message)
        callee = self._mgr.get_station(callee_id)
        self._mgr._finish_transcript(
            self._mgr._get_pair_key(caller_id, callee_id),
            {caller_id, callee_id},
            caller.label if caller else caller_id,
            home_text(
                self._mgr.hass,
                "transcript_call",
                first=caller.label if caller else caller_id,
                second=callee.label if callee else callee_id,
            ),
        )

        self._mgr.broadcast_station_list()

    def _start_ring_timer(self, caller_id: str, session_id: str) -> None:
        """End an unanswered call after CALL_RING_TIMEOUT seconds."""
        self._mgr._cancel_ring_timer(caller_id)

        @callback
        def _ring_timeout(_now: Any) -> None:
            self._mgr._ring_timers.pop(caller_id, None)
            caller = self._mgr.get_station(caller_id)
            if session_id not in self._mgr._sessions or (
                caller and caller.status != STATUS_RINGING
            ):
                return
            _LOGGER.debug("Call %s not answered, ending it", session_id)
            if caller and not caller.is_remote:
                self._mgr.send_to_station(
                    caller_id,
                    {
                        "event_type": "call_ended",
                        "sender_id": caller_id,
                        "reason": "no_answer",
                    },
                )
            self._mgr.end_call(caller_id, reason="no_answer")

        self._mgr._ring_timers[caller_id] = async_call_later(
            self._mgr.hass, CALL_RING_TIMEOUT, _ring_timeout
        )

    def _start_remote_ring_timer(self, rid: str = REMOTE_PARTNER_ID) -> None:
        """Stop ringing for a partner call whose hangup never arrived."""
        self._mgr._cancel_ring_timer(rid)

        @callback
        def _remote_ring_timeout(_now: Any) -> None:
            self._mgr._ring_timers.pop(rid, None)
            ringing = [
                s
                for s in self._mgr._stations.values()
                if not s.is_remote
                and s.status == STATUS_RINGING
                and s.current_peer_id == rid
            ]
            if not ringing:
                return
            _LOGGER.debug("Partner call not answered, ending it")
            for station in ringing:
                station.status = STATUS_IDLE
                station.current_peer_id = None
                self._mgr.send_to_station(
                    station.station_id,
                    {
                        "event_type": "call_ended",
                        "sender_id": rid,
                        "reason": "no_answer",
                    },
                )
            remote = self._mgr.get_station(rid)
            if remote:
                remote.status = STATUS_IDLE
            self._mgr.hass.async_create_task(
                self._mgr.async_send_to_remote(
                    "call_reject",
                    {"callee_id": rid, "reason": "no_answer"},
                    target_url=remote.remote_url if remote else None,
                )
            )
            self._mgr.broadcast_station_list()

        # A little longer than the partner's own timeout, which normally wins
        self._mgr._ring_timers[rid] = async_call_later(
            self._mgr.hass, CALL_RING_TIMEOUT + 15, _remote_ring_timeout
        )

    def _cancel_ring_timer(self, station_id: str) -> None:
        """Cancel a pending ring timeout."""
        if unsub := self._mgr._ring_timers.pop(station_id, None):
            unsub()

    def _drop_sessions(self, station_id: str) -> None:
        """Forget call sessions a station took part in."""
        for session_id, session in list(self._mgr._sessions.items()):
            if station_id in (session.caller_id, session.callee_id):
                del self._mgr._sessions[session_id]

    def end_call(self, client_id: str, reason: str = "hangup") -> None:
        """Terminate call for station and its peer (local or remote)."""
        self._mgr._cancel_ring_timer(client_id)
        self._mgr._drop_sessions(client_id)
        station = self._mgr.get_station(client_id)
        if not station or not station.current_peer_id:
            if station:
                station.status = STATUS_IDLE
            self._mgr.broadcast_station_list()
            return

        peer_id = station.current_peer_id
        if peer_id == "all":
            # Unanswered ring-all call: release every station still ringing
            key = self._mgr._get_pair_key(client_id, "all")
            self._mgr._session_transcripts.pop(key, None)
            self._mgr._transcript_consents.pop(key, None)
            station.status = STATUS_IDLE
            station.current_peer_id = None
            for other in self._mgr._stations.values():
                if other.current_peer_id == client_id and not other.is_remote:
                    other.status = STATUS_IDLE
                    other.current_peer_id = None
                    self._mgr.send_to_station(
                        other.station_id,
                        {
                            "event_type": "call_ended",
                            "sender_id": client_id,
                            "reason": reason,
                        },
                    )
            self._mgr.broadcast_station_list()
            return
        peer = self._mgr.get_station(peer_id)

        station.status = STATUS_IDLE
        station.current_peer_id = None

        if peer and not peer.is_remote and peer.current_peer_id != client_id:
            # The peer already moved on (e.g. took another call): leave it
            peer = None
        if peer:
            self._mgr._cancel_ring_timer(peer_id)
            peer.status = STATUS_IDLE
            peer.current_peer_id = None

            if peer.is_remote:
                self._mgr.hass.async_create_task(
                    self._mgr.async_send_to_remote(
                        "call_end",
                        {
                            "sender_id": client_id,
                            "reason": reason,
                        },
                        target_url=peer.remote_url,
                    )
                )
            else:
                self._mgr.send_to_station(
                    peer_id,
                    {
                        "event_type": "call_ended",
                        "sender_id": client_id,
                        "reason": reason,
                    },
                )

        self._mgr.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "call_ended",
                "station_id": client_id,
                "peer_id": peer_id,
                "reason": reason,
            },
        )

        # Trigger AI summary if conversation transcript was accumulated
        me = self._mgr.get_station(client_id)
        self._mgr._finish_transcript(
            self._mgr._get_pair_key(client_id, peer_id),
            {client_id, peer_id},
            peer.label if peer else peer_id,
            home_text(
                self._mgr.hass,
                "transcript_call",
                first=me.label if me else client_id,
                second=peer.label if peer else peer_id,
            ),
        )

        self._mgr.broadcast_station_list()

    def _in_call(self, sender_id: str) -> bool:
        """Only lines spoken or typed during a call or conference are kept."""
        station = self._mgr.get_station(sender_id)
        return bool(station and (station.conference_id or station.current_peer_id))

    def forward_ice_candidate(
        self, sender_id: str, target_id: str, candidate: dict[str, Any]
    ) -> None:
        """Forward an ICE candidate to peer (local or remote)."""
        if is_virtual(target_id):
            self._mgr.fconf.send_signal(
                sender_id, target_id, "ice", {"candidate": candidate}
            )
            return
        if target_id == "all":
            sender = self._mgr.get_station(sender_id)
            if sender and sender.current_peer_id not in (None, "all"):
                target_id = sender.current_peer_id
            else:
                # Ring-all offer still ringing: every ringing station buffers it
                for other in self._mgr._stations.values():
                    if other.current_peer_id == sender_id and not other.is_remote:
                        self._mgr.send_to_station(
                            other.station_id,
                            {
                                "event_type": "ice_candidate",
                                "sender_id": sender_id,
                                "candidate": candidate,
                            },
                        )
                return
        target = self._mgr.get_station(target_id)
        if target and target.is_remote:
            self._mgr.hass.async_create_task(
                self._mgr.async_send_to_remote(
                    "ice_candidate",
                    {
                        "sender_id": sender_id,
                        "candidate": candidate,
                    },
                    target_url=target.remote_url,
                )
            )
        else:
            self._mgr.send_to_station(
                target_id,
                {
                    "event_type": "ice_candidate",
                    "sender_id": sender_id,
                    "candidate": candidate,
                },
            )

    def forward_renegotiate(
        self, sender_id: str, target_id: str, sdp: dict[str, Any]
    ) -> bool:
        """Pass an ICE-restart offer or answer to the partner of a running call.

        Phones that switch between Wi-Fi and mobile data get a new address;
        the media connection is then negotiated again instead of ending the
        call (v2.59.0). Only partners of the same call or conference.
        """
        if (
            sdp.get("type") not in _RENEGOTIATE_TYPES
            or not isinstance(sdp.get("sdp"), str)
            or len(sdp["sdp"]) > _RENEGOTIATE_MAX_SDP
        ):
            return False
        clean = {"type": sdp["type"], "sdp": sdp["sdp"]}
        sender = self._mgr.get_station(sender_id)
        if sender is None or sender.is_remote:
            return False
        if is_virtual(target_id):
            if sender.conference_id is None:
                return False
            return self._mgr.fconf.send_signal(sender_id, target_id, "renego", {"sdp": clean})
        target = self._mgr.get_station(target_id)
        if target is None:
            return False
        same_conf = (
            sender.conference_id is not None
            and sender.conference_id == target.conference_id
        )
        in_call = sender.current_peer_id == target_id or (
            target.current_peer_id == sender_id
        )
        if not (same_conf or in_call):
            return False
        if target.is_remote:
            self._mgr.hass.async_create_task(
                self._mgr.async_send_to_remote(
                    "renegotiate",
                    {"sender_id": sender_id, "sdp": clean},
                    target_url=target.remote_url,
                )
            )
            return True
        return self._mgr.send_to_station(
            target_id,
            {"event_type": "renegotiate", "sender_id": sender_id, "sdp": clean},
        )

    def forward_mute_state(self, sender_id: str, target_id: str, muted: bool) -> None:
        """Tell the other side(s) of a call that this microphone is muted (v2.27.0)."""
        station = self._mgr.get_station(sender_id)
        if station is None:
            return
        event = {"event_type": "peer_muted", "sender_id": sender_id, "muted": muted}
        if station.conference_id:
            self._mgr.fconf.relay_out(sender_id, "conf_mute", {"muted": muted})
            for peer_id in self._mgr._conferences.get(station.conference_id, set()):
                if peer_id != sender_id:
                    self._mgr.send_to_station(peer_id, {**event, "is_conference": True})
            return
        if target_id == "all":
            target_id = station.current_peer_id or target_id
        target = self._mgr.get_station(target_id)
        # Only to the other side of the call, like chat and subtitles
        if target is None or (
            station.current_peer_id != target_id and target.current_peer_id != sender_id
        ):
            return
        if target.is_remote:
            self._mgr.hass.async_create_task(
                self._mgr.async_send_to_remote(
                    "mute_state",
                    {"sender_id": sender_id, "muted": muted},
                    target_url=target.remote_url,
                )
            )
        else:
            self._mgr.send_to_station(target_id, event)

    def get_ice_servers(
        self, user_id: str | None = None, *, local_only: bool = False
    ) -> list[dict[str, Any]]:
        """Return configured ICE servers respecting ice_privacy_mode (v2.35.3)."""
        if local_only:
            return []
        servers: list[dict[str, Any]] = []
        if self._mgr.turn_server:
            from ..session_manager import turn_rest_credentials

            turn_entry: dict[str, Any] = {"urls": self._mgr.turn_server}
            if self._mgr.turn_secret:
                turn_entry.update(turn_rest_credentials(self._mgr.turn_secret, user_id))
            elif self._mgr.turn_username:
                turn_entry["username"] = self._mgr.turn_username
            if self._mgr.turn_password and not self._mgr.turn_secret:
                turn_entry["credential"] = self._mgr.turn_password
            servers.append(turn_entry)

        from ..session_manager import ha_ice_servers

        ha_servers = ha_ice_servers(self._mgr.hass)
        if self._mgr.ice_privacy_mode == ICE_PRIVACY_LOCAL_ONLY:
            # Keep only user-configured / private TURN relays, suppress public STUN
            for entry in ha_servers:
                urls = entry.get("urls", "")
                if isinstance(urls, list):
                    urls_text = " ".join(str(u) for u in urls).lower()
                else:
                    urls_text = str(urls).lower()
                if (
                    "turn:" in urls_text
                    or "turns:" in urls_text
                    or entry.get("credential")
                ):
                    servers.append(entry)
            return servers

        if self._mgr.ice_privacy_mode == ICE_PRIVACY_ALL:
            servers.extend(ha_servers)
            servers.extend(
                [
                    {"urls": "stun:stun.l.google.com:19302"},
                    {"urls": "stun:stun.cloudflare.com:3478"},
                ]
            )
            return servers

        # Default (ICE_PRIVACY_NO_GOOGLE): omit Google STUN, keep HA relays & Cloudflare STUN
        for entry in ha_servers:
            urls = entry.get("urls", "")
            urls_text = (
                " ".join(str(u) for u in urls) if isinstance(urls, list) else str(urls)
            )
            if "stun.l.google.com" in urls_text.lower():
                continue
            servers.append(entry)
        servers.append({"urls": "stun:stun.cloudflare.com:3478"})
        return servers

