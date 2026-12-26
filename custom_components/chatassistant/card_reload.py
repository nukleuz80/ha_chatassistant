"""Reload outdated cards from afar.

After an update every open page still runs the old card until somebody
reloads it. Administrators can ask the stations to do that themselves.

Only the card knows whether it is free: it waits for the end of a call, a
baby monitor or an unsent text and says so meanwhile. A page that still runs
the old card after its reload is never asked again for the same version, so
no page can get caught in a loop. A card from before this feature does not
answer at all, that is shown as well.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import TYPE_CHECKING, Any

from awesomeversion import AwesomeVersion, AwesomeVersionException

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.helpers.event import async_call_later

if TYPE_CHECKING:
    from .models import StationInfo
    from .session_manager import SessionManager

SENT = "sent"
WAITING = "waiting"
RELOADING = "reloading"
FAILED = "failed"
NO_ANSWER = "no_answer"
CURRENT = "current"
OFFLINE = "offline"

# What a card may answer
REPORTS = (WAITING, RELOADING, FAILED)
REASONS = ("call", "babyphone", "door", "recording", "text", "dialog", "editor")
# A card that knows the command answers at once.
ANSWER_S = 15
# The page stayed open although it wanted to reload.
RELOAD_S = 90


class CardReload:
    """Which stations run an old card, and how far their reload is."""

    def __init__(self, manager: SessionManager) -> None:
        """Nothing is reloaded until an administrator asks for it."""
        self._manager = manager
        # Kept over a reload: station_id -> state, or (state, reason)
        self._states: dict[str, tuple[str, str | None]] = {}
        self._timers: dict[str, CALLBACK_TYPE] = {}

    def outdated(self, station: StationInfo) -> bool:
        """The open page is older than the running integration."""
        if station.is_remote or not self._manager.version:
            return False
        if not station.version:
            return True
        try:
            return AwesomeVersion(station.version) < AwesomeVersion(
                self._manager.version
            )
        except AwesomeVersionException:
            return False

    def describe(self, station: StationInfo) -> dict[str, Any]:
        """Fields of the station list."""
        state, reason = self._states.get(station.station_id, (None, None))
        return {
            "card_outdated": self.outdated(station),
            "card_reload": state,
            "card_reload_reason": reason,
        }

    def request(self, station_ids: Iterable[str] | None = None) -> dict[str, str]:
        """Ask stations to reload, without ids all outdated ones."""
        stations = self._manager._stations
        if station_ids is None:
            station_ids = [key for key, item in stations.items() if self.outdated(item)]
        result = {key: self._ask(key) for key in station_ids}
        if SENT in result.values():
            self._manager.broadcast_station_list()
        return result

    def _ask(self, station_id: str) -> str:
        station = self._manager.get_station(station_id)
        if station is None or station.is_remote or station.connection is None:
            return OFFLINE
        if not self.outdated(station):
            return CURRENT
        state = self._states.get(station_id, (None, None))[0]
        if state is not None and state != NO_ANSWER:
            return state
        if not self._manager.send_to_station(
            station_id,
            {"event_type": "card_reload", "target": self._manager.version},
        ):
            return OFFLINE
        self._set(station_id, SENT)
        self._after(station_id, ANSWER_S, NO_ANSWER)
        return SENT

    def report(self, station_id: str, state: str, reason: str | None = None) -> None:
        """Take over the answer of a card; without a request it means nothing."""
        if station_id not in self._states:
            return
        self._set(station_id, state, reason if state == WAITING else None)
        if state == RELOADING:
            self._after(station_id, RELOAD_S, FAILED)
        self._manager.broadcast_station_list()

    def registered(self, station: StationInfo) -> None:
        """A page connects: did the reload bring the new card?"""
        station_id = station.station_id
        if station_id not in self._states:
            return
        if not self.outdated(station):
            self._cancel(station_id)
            del self._states[station_id]
        elif self._states[station_id][0] == RELOADING:
            self._set(station_id, FAILED)

    def _set(self, station_id: str, state: str, reason: str | None = None) -> None:
        self._cancel(station_id)
        self._states[station_id] = (state, reason)

    def _after(self, station_id: str, seconds: float, state: str) -> None:
        @callback
        def late(_now: datetime) -> None:
            self._timers.pop(station_id, None)
            self._states[station_id] = (state, None)
            self._manager.broadcast_station_list()

        self._timers[station_id] = async_call_later(self._manager.hass, seconds, late)

    def _cancel(self, station_id: str) -> None:
        if unsub := self._timers.pop(station_id, None):
            unsub()

    @callback
    def async_stop(self) -> None:
        """Entry unload: no timer may outlive it."""
        for station_id in list(self._timers):
            self._cancel(station_id)
