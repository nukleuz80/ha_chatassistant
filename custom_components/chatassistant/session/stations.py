"""Station registration, presence, DND, quiet mode, and station messaging."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers.dispatcher import async_dispatcher_send

from ..access import CALLS, CHAT
from ..const import (
    AWAY_BEHAVIOR_REJECT,
    DOMAIN,
    FRIEND_VISIBILITY_ALLOW,
    FRIEND_VISIBILITY_HIDE,
    PRESENCE_AWAY,
    PRESENCE_DND,
    PRESENCE_INVISIBLE,
    PRESENCE_ONLINE,
    REMOTE_STATION_PREFIX,
    SIGNAL_PRESENCE_UPDATED,
    SIGNAL_QUIET_STATIONS,
    SIGNAL_STATION_UPDATED,
    STATUS_DND,
    STATUS_IDLE,
)
from ..friends import Friend
from ..models import StationInfo
from ..quiet import DURATION_ALWAYS
from .deadline import Deadline

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection
    from homeassistant.components.websocket_api.messages import event_message

    from ..session_manager import SessionManager
else:
    from homeassistant.components.websocket_api import event_message

_LOGGER = logging.getLogger(__name__)
REMOTE_PARTNER_ID = f"{REMOTE_STATION_PREFIX}partner"
DISCONNECT_GRACE_SECONDS = 30.0
HELD_EVENT_SECONDS = 60.0
HELD_EVENT_MAX = 200
_RENEGOTIATE_TYPES = ("offer", "answer")
_RENEGOTIATE_MAX_SDP = 32_000


class StationRegistry:
    """Station registration, presence, DND, quiet mode, and station messaging."""

    def __init__(self, mgr: SessionManager) -> None:
        """Bind coordinator to the owning SessionManager."""
        self._mgr = mgr
        self.auto_register = False
        # Directory only. Never expose passive tabs to signaling or ring-all.
        self._passive: dict[ActiveConnection, StationInfo] = {}

        self._snapshot_times: dict[str, float] = {}

    def allow_snapshot(self, user_id: str) -> bool:
        """Allow one snapshot per user every two seconds across all stations."""
        now = time.monotonic()
        last = self._snapshot_times.get(user_id)
        if last is not None and now - last < 2:
            return False
        self._snapshot_times[user_id] = now
        return True

    def owns_local_station(self, connection: ActiveConnection) -> bool:
        """Check active registrations on this socket, excluding passive tabs."""
        user = connection.user
        return user is not None and any(
            not station.is_remote
            and station.connection is connection
            and station.user_id == user.id
            for station in self._mgr._stations.values()
        )

    def set_auto_register(self, enabled: bool) -> None:
        """Remove passive entries immediately when the option is turned off."""
        self.auto_register = enabled
        if not enabled and self._passive:
            self._passive.clear()
            self._mgr.broadcast_station_list()

    def register_passive(
        self,
        station_id: str,
        name: str,
        connection: ActiveConnection,
        message_id: int,
    ) -> None:
        """Keep one directory entry per browser connection until disconnect."""
        station = StationInfo(
            station_id=station_id,
            name=self._mgr.quiet.manual_name(station_id) or name,
            user_name=connection.user.name,
            last_seen=time.time(),
            status="offline",
            online=False,
        )
        self._passive[connection] = station

        @callback
        def on_disconnect() -> None:
            if self._passive.get(connection) is station:
                del self._passive[connection]
                self._mgr.broadcast_station_list()

        connection.subscriptions[message_id] = on_disconnect
        self._mgr.broadcast_station_list()

    def set_station_dnd(self, station_id: str, dnd: bool) -> bool:
        """Update Do-Not-Disturb status for a station."""
        station = self._mgr._stations.get(station_id)
        if station:
            station.dnd = dnd
            if self._mgr.presence.loaded:
                self._mgr.presence.set_station(
                    station_id, PRESENCE_DND if dnd else PRESENCE_ONLINE
                )
            self._mgr._apply_station_presence(station)
            self._mgr.broadcast_station_list()
            async_dispatcher_send(self._mgr.hass, SIGNAL_PRESENCE_UPDATED)
            _LOGGER.debug("Station %s DND set to %s", station_id, dnd)
            return True
        return False

    def _apply_station_presence(self, station: StationInfo) -> None:
        if station.is_remote:
            return
        eff = self._mgr.presence.effective(station.station_id)
        station.presence = eff
        station.dnd = eff == PRESENCE_DND or (
            station.dnd and self._mgr.presence.station(station.station_id) == PRESENCE_DND
        )
        if station.status in (STATUS_IDLE, STATUS_DND):
            station.status = STATUS_DND if station.dnd else STATUS_IDLE

    @callback
    def _on_presence_change(self) -> None:
        for st in self._mgr._stations.values():
            if not st.is_remote:
                self._mgr._apply_station_presence(st)
        self._mgr.broadcast_station_list()
        async_dispatcher_send(self._mgr.hass, SIGNAL_PRESENCE_UPDATED)

    async def async_setup_presence(self) -> None:
        """Load persisted presence settings and sync connected stations."""
        if not self._mgr.presence.loaded:
            await self._mgr.presence.async_load()
        self._mgr._on_presence_change()

    def set_hub_presence(
        self, presence: str, duration: str | int = DURATION_ALWAYS
    ) -> float | None:
        """Set hub-wide availability mode (online, away, dnd, invisible)."""
        until = self._mgr.presence.set_hub(presence, duration)
        self._mgr._on_presence_change()
        return until

    def set_station_presence(
        self,
        station_id: str,
        presence: str,
        duration: str | int = DURATION_ALWAYS,
    ) -> float | None:
        """Set availability mode for a single local station."""
        until = self._mgr.presence.set_station(station_id, presence, duration)
        self._mgr._on_presence_change()
        return until

    def _external_presence_for(self, friend: Friend | None) -> str:
        """Determine what availability status a friend/partner is allowed to see."""
        hub_mode = self._mgr.presence.hub()
        if hub_mode == PRESENCE_INVISIBLE:
            return PRESENCE_INVISIBLE
        if friend is not None:
            if friend.visibility == FRIEND_VISIBILITY_HIDE:
                return PRESENCE_INVISIBLE
            if friend.visibility == FRIEND_VISIBILITY_ALLOW:
                return PRESENCE_ONLINE
        return hub_mode

    def _station_accepts_incoming(
        self, station: StationInfo, area: str = CALLS
    ) -> bool:
        """True if a local station accepts an incoming call right now."""
        if not self._mgr.access.station_allows(station, area):
            return False
        if station.is_remote or station.status != STATUS_IDLE or station.dnd:
            return False
        eff = self._mgr.presence.effective(station.station_id)
        if eff in (PRESENCE_DND, PRESENCE_INVISIBLE):
            return False
        return not (eff == PRESENCE_AWAY and self._mgr.away_behavior == AWAY_BEHAVIOR_REJECT)

    def set_station_quiet(self, station_id: str, duration: str | int) -> float | None:
        """Quiet mode on for a duration or off ("off"); returns its end."""
        until = self._mgr.quiet.set(station_id, duration)
        _LOGGER.debug("Station %s quiet: %s", station_id, duration)
        self._mgr.broadcast_station_list()
        return until

    async def async_setup_quiet(self) -> None:
        """Load quiet mode once and remember the stations already connected."""
        if not self._mgr.quiet.loaded:
            await self._mgr.quiet.async_load()
        for station in list(self._mgr._stations.values()):
            if not station.is_remote:
                station.name = (
                    self._mgr.quiet.manual_name(station.station_id) or station.name
                )
                self._mgr.quiet.seen(
                    station.station_id, station.name, label=station.label
                )

    @callback
    def maintain_quiet_stations(self) -> None:
        """Refresh long-lived connections before pruning offline stations."""
        for station in self._mgr._stations.values():
            if not station.is_remote and station.connection is not None:
                self._remember_station(station.station_id, station.name)
        self._mgr.quiet.prune()

    def _remember_station(
        self,
        station_id: str,
        name: str,
        *,
        manual: bool | None = None,
        login: str | None = None,
    ) -> None:
        station = self._mgr._stations[station_id]
        if self._mgr.quiet.loaded and self._mgr.quiet.seen(
            station_id, name, label=station.label, manual=manual, login=login
        ):
            async_dispatcher_send(self._mgr.hass, SIGNAL_QUIET_STATIONS)

    def rename_station(
        self, station_id: str, name: str, *, manual: bool = True
    ) -> bool:
        """Give a local station a new display name."""
        station = self._mgr._stations.get(station_id)
        if station is None or station.is_remote:
            return False
        station.name = name
        self._mgr.babyphones.station_renamed(station_id, station.user_id, name)
        self._remember_station(station_id, name, manual=manual)
        self._mgr.broadcast_station_list()
        return True

    def adopt_station(self, station_id: str, login: str) -> str | None:
        """Return the id this device already has, or None to keep the new one.

        A name set by hand marks the entry to keep.
        """
        quiet = self._mgr.quiet
        twin = quiet.twin(station_id, login) if quiet.loaded else None
        if twin is None:
            return None
        active = self._mgr._stations.get(twin)
        if self._mgr.babyphones.involves(twin) or (
            active and (active.current_peer_id or active.conference_id)
        ):
            return None
        if quiet.manual_name(station_id) and not quiet.manual_name(twin):
            quiet.merge(twin, station_id)
            return None
        quiet.merge(station_id, twin)
        return twin

    def register_station(
        self,
        station_id: str,
        name: str,
        connection: ActiveConnection,
        dnd: bool = False,
        user_name: str | None = None,
        user_id: str | None = None,
        public_key: dict[str, Any] | None = None,
        *,
        resume: bool = False,
        version: str | None = None,
        protocol: int | None = None,
        login: str | None = None,
    ) -> StationInfo:
        """Register a new station or resume an interrupted active connection."""
        old = self._mgr._stations.get(station_id)
        if (
            old is not None
            and not old.is_remote
            and old.connection is not None
            and old.user_id is not None
            and old.user_id != user_id
            and not (connection.user and connection.user.is_admin)
        ):
            raise Unauthorized

        # A second tab can finish reloading just as the first answers a call.
        # Its normal registration retry can wait for the live socket to finish.
        if (
            old is not None
            and not old.is_remote
            and old.connection is not None
            and old.connection is not connection
            and not resume
            and (old.current_peer_id or old.conference_id)
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="station_busy",
                translation_placeholders={"station_id": station_id},
            )

        name = self._mgr.quiet.manual_name(station_id) or name
        grace_unsub = self._mgr._disconnect_timers.pop(station_id, None)
        was_in_grace = grace_unsub is not None
        if grace_unsub is not None:
            grace_unsub()

        if old is not None and not old.is_remote:
            self._mgr.babyphones.disconnect(station_id)
            can_resume = (
                (was_in_grace or resume)
                and (old.current_peer_id is not None or old.conference_id is not None)
                and (old.user_id is None or old.user_id == user_id)
            )
            if can_resume:
                old.name = name
                old.connection = connection
                old.subscription_id = None
                old.last_seen = time.time()
                old.user_name = (user_name or "").strip()[:64] or None
                old.show_user = self._mgr.show_user_name
                old.user_id = user_id
                old.public_key = public_key
                old.version = version
                old.protocol = protocol
                self._mgr._remember_station(station_id, name, login=login)
                self._mgr.card_reload.registered(old)
                _LOGGER.debug(
                    "Station resumed active call/conference: %s (%s)", name, station_id
                )
                self._mgr.broadcast_station_list()
                return old
            # Reload or crash without a goodbye: end what the old instance
            # left open, or the peers stay "in call" with this station
            if old.conference_id:
                self._mgr.leave_conference(station_id)
            if old.current_peer_id:
                self._mgr.end_call(station_id, reason="peer_disconnected")
        self._mgr._phone_transcript_consents.pop(station_id, None)
        if dnd and self._mgr.presence.loaded:
            self._mgr.presence.set_station(station_id, PRESENCE_DND)
        eff = self._mgr.presence.effective(station_id)
        effective_dnd = dnd or eff == PRESENCE_DND
        self._mgr._held_events.pop(station_id, None)
        station = StationInfo(
            station_id=station_id,
            name=name,
            connection=connection,
            last_seen=time.time(),
            is_remote=False,
            dnd=effective_dnd,
            status=STATUS_DND if effective_dnd else STATUS_IDLE,
            user_name=(user_name or "").strip()[:64] or None,
            show_user=self._mgr.show_user_name,
            user_id=user_id,
            public_key=public_key,
            presence=eff,
            availability=eff,
            version=version,
            protocol=protocol,
        )
        self._mgr._stations[station_id] = station
        self._mgr._remember_station(station_id, name, login=login)
        self._mgr.door_signs.station_back(station_id, resume)
        self._mgr.card_reload.registered(station)
        _LOGGER.debug("Station registered: %s (%s)", name, station_id)
        self._mgr.broadcast_station_list()
        return station

    def unregister_station(
        self,
        station_id: str,
        connection: ActiveConnection | None = None,
        *,
        immediate: bool = False,
    ) -> None:
        """Unregister a station on disconnect, keeping a brief grace window mid-call.

        With a connection given, only that connection's registration is
        removed, so a closing old tab cannot drop a newer registration.
        """
        if station_id in self._mgr._stations and not self._mgr._stations[station_id].is_remote:
            station = self._mgr._stations[station_id]
            if connection is not None and station.connection is not connection:
                return
            self._mgr.babyphones.disconnect(station_id, sleeping=True)
            if not immediate and (
                station.conference_id is not None or station.current_peer_id is not None
            ):
                # Short grace window lets mobile/Wi-Fi switches or HA WS reconnects
                # resume the open call or conference seamlessly (v2.36.0).
                old_timer = self._mgr._disconnect_timers.pop(station_id, None)
                if old_timer is not None:
                    old_timer()
                station.connection = None
                station.subscription_id = None

                @callback
                def _finalize(_now: Any = None) -> None:
                    self._mgr._disconnect_timers.pop(station_id, None)
                    self._mgr.unregister_station(station_id, immediate=True)

                self._mgr._disconnect_timers[station_id] = Deadline(
                    self._mgr.hass, DISCONNECT_GRACE_SECONDS, _finalize
                )
                return

            grace_unsub = self._mgr._disconnect_timers.pop(station_id, None)
            if grace_unsub is not None:
                grace_unsub()
            if station.conference_id:
                self._mgr.leave_conference(station_id)
            if station.current_peer_id:
                self._mgr.end_call(station_id, reason="peer_disconnected")
            self._mgr._phone_transcript_consents.pop(station_id, None)
            # A disconnect is not a deletion. Keep offline quiet mode available.
            self._remember_station(station_id, station.name)
            del self._mgr._stations[station_id]
            self._mgr._held_events.pop(station_id, None)
            self._mgr.door_signs.station_lost(station_id)
            _LOGGER.debug("Station unregistered: %s", station_id)
            self._mgr.broadcast_station_list()

    def set_station_subscription(self, station_id: str, sub_id: int) -> None:
        """Store the event subscription ID for push messages."""
        if station_id in self._mgr._stations:
            self._mgr._stations[station_id].subscription_id = sub_id
            self._mgr.send_to_station(
                station_id,
                {
                    "event_type": "stations_updated",
                    "stations": self._mgr.list_stations(self._mgr._stations[station_id].user_id),
                },
            )
            cutoff = time.time() - HELD_EVENT_SECONDS
            for at, event in self._mgr._held_events.pop(station_id, []):
                if at >= cutoff:
                    self._mgr.send_to_station(station_id, event)

    def get_station(self, station_id: str) -> StationInfo | None:
        """Retrieve station info by ID."""
        return self._mgr._stations.get(station_id)

    def _caller_picture(
        self, caller_id: str, connection: ActiveConnection
    ) -> str | None:
        """Return the caller's picture if the recipient can read the person."""
        caller = self._mgr.get_station(caller_id)
        user = connection.user
        if caller is None or caller.is_remote or not caller.user_id or user is None:
            return None

        for person in self._mgr.hass.states.async_all("person"):
            if person.attributes.get("user_id") != caller.user_id:
                continue
            picture = person.attributes.get("entity_picture")
            if (
                isinstance(picture, str)
                and picture
                and user.permissions.check_entity(person.entity_id, POLICY_READ)
            ):
                return picture
        return None

    def list_stations(self, user_id: str | None = None) -> list[dict[str, Any]]:
        """List the stations a user may see; personal friends only for their owner."""
        access = self._mgr.access
        out: list[dict[str, Any]] = []
        # Without chat and calls only the own devices matter to the card
        contacts = access.allows(user_id, CALLS, CHAT)
        # Waiting reasons describe activity on a device. Keep them out of
        # sensor attributes (no user) and non-admin WebSocket responses.
        show_reload = user_id is not None and any(
            station.user_id == user_id
            and station.connection is not None
            and station.connection.user is not None
            and station.connection.user.is_admin
            for station in self._mgr._stations.values()
        )
        for s in self._mgr._stations.values():
            if not s.visible_to(user_id) or (not contacts and s.user_id != user_id):
                continue
            item = {
                **s.to_dict(),
                "quiet": self._mgr.quiet.is_quiet(s.station_id),
                "quiet_until": self._mgr.quiet.until(s.station_id),
            }
            if not s.is_remote:
                if show_reload:
                    item.update(self._mgr.card_reload.describe(s))
                # Other cards hide the buttons this station cannot take
                item["accepts_calls"] = access.station_allows(s, CALLS)
                item["accepts_chat"] = access.station_allows(s, CHAT)
                eff = self._mgr.presence.effective(s.station_id)
                item["presence"] = eff
                item["availability"] = eff
                item["presence_until"] = (
                    self._mgr.presence.station_until_ts(s.station_id)
                    or self._mgr.presence.hub_until_ts()
                )
            out.append(item)
        # A card always takes precedence, including during reconnect grace.
        if not contacts:
            return out
        seen = set(self._mgr._stations)
        for station in self._passive.values():
            if station.station_id not in seen:
                station.show_user = self._mgr.show_user_name
                out.append(station.to_dict())
                seen.add(station.station_id)
        return out

    def _local_ids(self, exclude: str | None = None) -> set[str]:
        """Connected local stations, e.g. everyone a conference start reaches."""
        return {
            s.station_id
            for s in self._mgr._stations.values()
            if not s.is_remote and s.station_id != exclude
        }

    def send_to_station(self, station_id: str, event_data: dict[str, Any]) -> bool:
        """Deliver a signaling event directly to a local station's WebSocket."""
        station = self._mgr._stations.get(station_id)
        if not station or station.is_remote:
            return False
        if not self._mgr.access.allows_event(station, event_data):
            return False
        if station.subscription_id is None or station.connection is None:
            # Reconnecting mid-call (network switch): keep it for the resume
            if station.current_peer_id is None and station.conference_id is None:
                return False
            held = self._mgr._held_events.setdefault(station_id, [])
            held.append((time.time(), event_data))
            del held[:-HELD_EVENT_MAX]
            return True
        if (
            event_data.get("event_type") == "incoming_call"
            and not event_data.get("is_conference")
        ):
            # Check at delivery time, including replay on a new connection.
            picture = self._mgr._caller_picture(event_data["caller_id"], station.connection)
            if picture is not None:
                event_data = {**event_data, "caller_picture": picture}
        station.connection.send_message(
            event_message(station.subscription_id, event_data)
        )
        return True

    def broadcast_station_list(self) -> None:
        """Broadcast updated station directory and notify HA entity platform."""
        # Every call state change ends here: the call log follows it (v2.22.0)
        self._mgr.call_log.observe(self._mgr._stations, self._mgr._sessions.values())
        self._mgr.push.observe()
        self._mgr.tablets.observe()
        by_user: dict[str | None, list[dict[str, Any]]] = {}
        for station in self._mgr._stations.values():
            if (
                not station.is_remote
                and station.subscription_id is not None
                and station.connection
            ):
                if station.user_id not in by_user:
                    by_user[station.user_id] = self._mgr.list_stations(station.user_id)
                station.connection.send_message(
                    event_message(
                        station.subscription_id,
                        {
                            "event_type": "stations_updated",
                            "stations": by_user[station.user_id],
                        },
                    )
                )

        async_dispatcher_send(self._mgr.hass, SIGNAL_STATION_UPDATED)

