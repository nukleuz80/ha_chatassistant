"""Session manager for ChatAssistant calling logic."""
from __future__ import annotations

import logging
import time
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import (
    DOMAIN,
    MODE_AUDIO,
    MODE_VIDEO,
    SIGNAL_STATION_UPDATED,
    STATUS_CONNECTED,
    STATUS_ENDED,
    STATUS_IDLE,
    STATUS_RINGING,
)
from .models import CallSession, StationInfo

_LOGGER = logging.getLogger(__name__)


class SessionManager:
    """Coordinates stations, call lifecycles, and signaling dispatch."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._stations: dict[str, StationInfo] = {}
        self._sessions: dict[str, CallSession] = {}

    def register_station(
        self,
        station_id: str,
        name: str,
        connection: websocket_api.ActiveConnection,
    ) -> StationInfo:
        """Register a new station or reconnect an existing one."""
        station = StationInfo(
            station_id=station_id,
            name=name,
            connection=connection,
            last_seen=time.time(),
        )
        self._stations[station_id] = station
        _LOGGER.debug("Station registered: %s (%s)", name, station_id)
        self.broadcast_station_list()
        return station

    def unregister_station(self, station_id: str) -> None:
        """Unregister a station on disconnect."""
        if station_id in self._stations:
            station = self._stations[station_id]
            if station.current_peer_id:
                self.end_call(station_id, reason="peer_disconnected")
            del self._stations[station_id]
            _LOGGER.debug("Station unregistered: %s", station_id)
            self.broadcast_station_list()

    def set_station_subscription(self, station_id: str, sub_id: int) -> None:
        """Store the event subscription ID for push messages."""
        if station_id in self._stations:
            self._stations[station_id].subscription_id = sub_id
            self.send_to_station(
                station_id,
                {"event_type": "stations_updated", "stations": self.list_stations()},
            )

    def get_station(self, station_id: str) -> StationInfo | None:
        """Retrieve station info by ID."""
        return self._stations.get(station_id)

    def list_stations(self) -> list[dict[str, Any]]:
        """List all registered stations."""
        return [s.to_dict() for s in self._stations.values()]

    def send_to_station(self, station_id: str, event_data: dict[str, Any]) -> bool:
        """Deliver a signaling event directly to a station's WebSocket."""
        station = self._stations.get(station_id)
        if not station or station.subscription_id is None:
            return False
        station.connection.send_message(
            websocket_api.event_message(station.subscription_id, event_data)
        )
        return True

    def broadcast_station_list(self) -> None:
        """Broadcast updated station directory and notify HA entity platform."""
        stations = self.list_stations()
        for station in self._stations.values():
            if station.subscription_id is not None:
                station.connection.send_message(
                    websocket_api.event_message(
                        station.subscription_id,
                        {"event_type": "stations_updated", "stations": stations},
                    )
                )

        # Update HA entities
        async_dispatcher_send(self.hass, SIGNAL_STATION_UPDATED)

    def initiate_call_offer(
        self,
        caller_id: str,
        callee_id: str,
        call_mode: str,
        sdp: dict[str, Any],
    ) -> tuple[bool, str]:
        """Handle a call offer from caller to callee."""
        caller = self.get_station(caller_id)
        callee = self.get_station(callee_id)

        if not callee:
            return False, f"Zielstation '{callee_id}' ist nicht online."
        if callee.status != STATUS_IDLE:
            return False, f"Zielstation '{callee_id}' ist momentan besetzt."

        session_id = f"call_{caller_id}_{callee_id}_{int(time.time())}"
        session = CallSession(
            session_id=session_id,
            caller_id=caller_id,
            callee_id=callee_id,
            call_mode=call_mode,
            state=STATUS_RINGING,
            created_at=time.time(),
        )
        self._sessions[session_id] = session

        if caller:
            caller.status = STATUS_RINGING
            caller.current_peer_id = callee_id
        callee.status = STATUS_RINGING
        callee.current_peer_id = caller_id

        # Fire HA Bus Event for Automations
        self.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "incoming_call",
                "caller_id": caller_id,
                "caller_name": caller.name if caller else caller_id,
                "callee_id": callee_id,
                "callee_name": callee.name if callee else callee_id,
                "call_mode": call_mode,
            },
        )

        # Notify callee with the SDP offer
        self.send_to_station(
            callee_id,
            {
                "event_type": "incoming_call",
                "session_id": session_id,
                "caller_id": caller_id,
                "caller_name": caller.name if caller else caller_id,
                "call_mode": call_mode,
                "sdp": sdp,
            },
        )

        self.broadcast_station_list()
        return True, session_id

    def accept_call(
        self,
        callee_id: str,
        caller_id: str,
        accepted_mode: str,
        sdp: dict[str, Any],
    ) -> bool:
        """Handle call acceptance by callee."""
        callee = self.get_station(callee_id)
        caller = self.get_station(caller_id)

        if not caller:
            return False

        if callee:
            callee.status = STATUS_CONNECTED
            callee.current_peer_id = caller_id
        caller.status = STATUS_CONNECTED
        caller.current_peer_id = callee_id

        # Fire HA Bus Event
        self.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "call_connected",
                "caller_id": caller_id,
                "callee_id": callee_id,
                "call_mode": accepted_mode,
            },
        )

        self.send_to_station(
            caller_id,
            {
                "event_type": "call_answered",
                "callee_id": callee_id,
                "accepted_mode": accepted_mode,
                "sdp": sdp,
            },
        )

        self.broadcast_station_list()
        return True

    def reject_call(
        self, callee_id: str, caller_id: str, reason: str = "declined"
    ) -> None:
        """Handle call rejection by callee."""
        callee = self.get_station(callee_id)
        caller = self.get_station(caller_id)

        if callee:
            callee.status = STATUS_IDLE
            callee.current_peer_id = None
        if caller:
            caller.status = STATUS_IDLE
            caller.current_peer_id = None
            self.send_to_station(
                caller_id,
                {
                    "event_type": "call_rejected",
                    "callee_id": callee_id,
                    "reason": reason,
                },
            )

        self.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "call_rejected",
                "caller_id": caller_id,
                "callee_id": callee_id,
                "reason": reason,
            },
        )

        self.broadcast_station_list()

    def end_call(self, client_id: str, reason: str = "hangup") -> None:
        """Terminate call for station and its peer."""
        station = self.get_station(client_id)
        if not station or not station.current_peer_id:
            if station:
                station.status = STATUS_IDLE
            self.broadcast_station_list()
            return

        peer_id = station.current_peer_id
        peer = self.get_station(peer_id)

        station.status = STATUS_IDLE
        station.current_peer_id = None

        if peer:
            peer.status = STATUS_IDLE
            peer.current_peer_id = None
            self.send_to_station(
                peer_id,
                {
                    "event_type": "call_ended",
                    "sender_id": client_id,
                    "reason": reason,
                },
            )

        self.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "call_ended",
                "station_id": client_id,
                "peer_id": peer_id,
                "reason": reason,
            },
        )

        self.broadcast_station_list()
