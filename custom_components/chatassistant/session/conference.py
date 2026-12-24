"""Conference room lifecycle, host mute controls, and phone transfer broadcasts."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback

from ..const import MODE_VIDEO, REMOTE_STATION_PREFIX, STATUS_CONFERENCE, STATUS_IDLE
from ..friend_conference import GUEST_CONF_PREFIX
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
SUMMARY_TRANSCRIPT_MAX = 20000


class ConferenceCoordinator:
    """Conference room lifecycle, host mute controls, and phone transfer broadcasts."""

    def __init__(self, mgr: SessionManager) -> None:
        """Bind coordinator to the owning SessionManager."""
        self._mgr = mgr

    def join_conference(
        self, station_id: str, conference_id: str = "hauskonferenz"
    ) -> tuple[bool, list[dict[str, Any]]]:
        """Join a multi-party mesh conference."""
        station = self._mgr.get_station(station_id)
        if not station or station.is_remote:
            return False, []

        if station.conference_id and station.conference_id != conference_id:
            self._mgr.leave_conference(station_id)

        station.status = STATUS_CONFERENCE
        station.conference_id = conference_id

        if conference_id not in self._mgr._conferences:
            self._mgr._conferences[conference_id] = set()
        if not self._mgr._conferences[conference_id]:
            self._mgr._conference_hosts[conference_id] = station_id
            self._mgr.announce_call(
                station.label,
                home_text(self._mgr.hass, "call_everyone"),
                MODE_VIDEO,
                conference=True,
                stations=self._mgr._local_ids(exclude=station_id),
            )

        existing_peers = [
            {"peer_id": peer_id, "peer_name": s.label}
            for peer_id in self._mgr._conferences[conference_id]
            if (s := self._mgr.get_station(peer_id)) and s.status == STATUS_CONFERENCE
        ]
        # Friends from other homes in this conference (v2.17.0)
        guest_peers = self._mgr.fconf.guest_peers(conference_id)

        self._mgr._conferences[conference_id].add(station_id)
        self._mgr._conference_members.setdefault(conference_id, set()).add(station_id)
        users = self._mgr._conference_users.setdefault(conference_id, {}).setdefault(
            station_id, set()
        )
        if station.user_id:
            if users and station.user_id not in users:
                self._mgr._conferences_without_verified_consent.add(conference_id)
            users.add(station.user_id)

        for peer in existing_peers:
            self._mgr.send_to_station(
                peer["peer_id"],
                {
                    "event_type": "conference_peer_joined",
                    "peer_id": station_id,
                    "peer_name": station.label,
                    "conference_id": conference_id,
                },
            )

        self._mgr.broadcast_conference_state(conference_id)
        self._mgr.broadcast_station_list()
        _LOGGER.info(
            "Station %s joined conference '%s' (%d participants)",
            station.label,
            conference_id,
            len(self._mgr._conferences[conference_id]),
        )
        return True, existing_peers + guest_peers

    def leave_conference(self, station_id: str) -> None:
        """Leave a multi-party mesh conference."""
        station = self._mgr.get_station(station_id)
        if not station or not station.conference_id:
            return

        conference_id = station.conference_id
        station.status = STATUS_IDLE
        station.conference_id = None

        if conference_id.startswith(GUEST_CONF_PREFIX):
            # Guest at a friend's conference (v2.17.0)
            self._mgr.fconf.guest_left(station_id, conference_id)
            self._mgr.broadcast_station_list()
            return

        if conference_id in self._mgr._conferences:
            self._mgr._conferences[conference_id].discard(station_id)
            remaining_count = len(self._mgr._conferences[conference_id])

            for peer_id in self._mgr._conferences[conference_id]:
                self._mgr.send_to_station(
                    peer_id,
                    {
                        "event_type": "conference_peer_left",
                        "peer_id": station_id,
                        "conference_id": conference_id,
                    },
                )

            key = f"conf:{conference_id}"
            members = self._mgr._conference_members[conference_id]
            analysis_allowed = (
                conference_id not in self._mgr._conferences_without_verified_consent
                and self._mgr._transcript_analysis_allowed(key, members)
            )
            if remaining_count and self._mgr.save_transcripts:
                # Whoever leaves early gets what was said so far; the others
                # keep going and everyone gets the whole one at the end
                entries = list(
                    self._mgr._session_transcripts.get(f"conf:{conference_id}", [])
                )
                if entries:
                    self._mgr.hass.async_create_task(
                        self._mgr._async_save_transcript(
                            entries,
                            {station_id},
                            home_text(self._mgr.hass, "conference_house"),
                            home_text(
                                self._mgr.hass,
                                "transcript_until_left",
                                title=self._conference_title(conference_id),
                            ),
                            self._mgr._transcript_users({station_id}),
                            analysis_allowed=analysis_allowed,
                            is_conference=True,
                            partial=True,
                        )
                    )

            self._mgr.fconf.host_participant_left(
                conference_id, station_id, remaining_count == 0
            )
            if remaining_count == 0:
                del self._mgr._conferences[conference_id]
                self._mgr._conference_hosts.pop(conference_id, None)
                self._mgr._conference_members.pop(conference_id)
                self._mgr._conferences_without_verified_consent.discard(conference_id)
                accounts = self._mgr._conference_users.pop(conference_id, {})
                self._mgr._finish_transcript(
                    key,
                    members,
                    home_text(self._mgr.hass, "conference_house"),
                    self._mgr._conference_title(conference_id),
                    participant_users={
                        user_id
                        for users in accounts.values()
                        for user_id in users
                    },
                    analysis_allowed=analysis_allowed,
                )
            elif self._mgr._conference_hosts.get(conference_id) == station_id:
                self._mgr._conference_hosts[conference_id] = min(
                    self._mgr._conferences[conference_id]
                )

        self._mgr.broadcast_conference_state(conference_id)
        self._mgr.broadcast_station_list()
        _LOGGER.info("Station %s left conference '%s'", station.label, conference_id)

    def is_conference_host(self, station_id: str, conference_id: str) -> bool:
        """True if this station is the active host of the conference."""
        return self._mgr._conference_hosts.get(conference_id) == station_id

    def conference_mute_all_others(
        self, station_id: str
    ) -> tuple[bool, str | None, int]:
        """Request every other conference participant to mute their microphone (host only)."""
        station = self._mgr.get_station(station_id)
        if station is None or not station.conference_id:
            return False, "not_in_conference", 0
        conf_id = station.conference_id
        if self._mgr._conference_hosts.get(conf_id) != station_id:
            return False, "not_host", 0
        count = 0
        for peer_id in self._mgr._conferences.get(conf_id, set()):
            if peer_id == station_id:
                continue
            self._mgr.send_to_station(
                peer_id,
                {
                    "event_type": "conference_force_mute",
                    "conference_id": conf_id,
                    "by": station.label,
                },
            )
            count += 1
        return True, None, count

    async def async_setup_user_mutes(self) -> None:
        """Load per-user mute preferences once."""
        if not self._mgr.user_mutes.loaded:
            await self._mgr.user_mutes.async_load()

    @callback
    def _on_user_mutes_changed(self, user_key: str) -> None:
        """Push updated mute preferences to connected stations of this user."""
        user_id = None if user_key == "anonymous" else user_key
        mutes = self._mgr.user_mutes.list_for(user_id)
        for station in self._mgr._stations.values():
            if not station.is_remote and (station.user_id or "anonymous") == user_key:
                self._mgr.send_to_station(
                    station.station_id,
                    {"event_type": "mutes_updated", "mutes": mutes},
                )

    def broadcast_conference_state(self, conference_id: str) -> None:
        """Notify all registered local stations about conference activity."""
        participants = len(self._mgr._conferences.get(conference_id, set()))
        payload = {
            "event_type": "conference_state_updated",
            "conference_id": conference_id,
            "participants": participants,
            "active": participants > 0,
            "host_id": self._mgr._conference_hosts.get(conference_id),
        }
        for s in self._mgr._stations.values():
            if not s.is_remote:
                self._mgr.send_to_station(s.station_id, payload)

    def broadcast_phone_transfer(
        self,
        *,
        from_station_id: str,
        from_name: str,
        target_station_id: str,
        target_name: str,
        number: str,
        label: str,
    ) -> None:
        """Notify local stations that a landline call is being transferred (v2.37.0)."""
        payload = {
            "event_type": "phone_transfer",
            "from_station_id": from_station_id,
            "from_name": from_name,
            "target_station_id": target_station_id,
            "target_name": target_name,
            "number": number,
            "label": label,
        }
        for s in self._mgr._stations.values():
            if not s.is_remote:
                self._mgr.send_to_station(s.station_id, payload)

    def _conference_title(self, conference_id: str) -> str:
        """Readable name of a conference for transcript titles."""
        if conference_id.lower() == "hauskonferenz":
            return home_text(self._mgr.hass, "conference_house")
        return home_text(self._mgr.hass, "conference_named", name=conference_id)

