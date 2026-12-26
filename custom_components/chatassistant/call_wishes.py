"""Waiting calls: connect two stations once both are free.

Someone who is busy, asleep or not reachable should not be rung again and
again. The caller leaves a wish instead. When the other station has been free
for a while, it is asked. "Now" lets the card of that station place a normal
call back, so microphone and camera still open only after a tap.

The caller only ever learns "waiting", "connected" or "over", never why. Wishes
survive a reload and a restart and end on their own in the evening.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import time
from typing import TYPE_CHECKING
from uuid import uuid4

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .access import CALLS
from .const import DOMAIN, MODE_AUDIO, MODE_VIDEO, PRESENCE_ONLINE
from .flush_store import FlushableStore

if TYPE_CHECKING:
    from .models import StationInfo
    from .session_manager import SessionManager

WISH_STORE_KEY = f"{DOMAIN}.call_wishes"
WISH_STORE_VERSION = 1
EVENT_WISH = "call_wish"

CHECK_EVERY = timedelta(seconds=10)
FREE_S = 120
ASK_S = 60
AGAIN_S = 600
END_HOUR = 22
LEAST_S = 7200
MAX_PER_STATION = 5
# So long a caller counts as busy after "now", until the call back has arrived
CONNECT_S = 15

ANSWER_NOW = "now"
ANSWER_LATER = "later"
ANSWER_NOT_TODAY = "not_today"
ANSWERS = (ANSWER_NOW, ANSWER_LATER, ANSWER_NOT_TODAY)


class WishError(Exception):
    """A wish cannot be taken; the code tells the card which text to show."""

    def __init__(self, code: str) -> None:
        """Keep the code for the card."""
        super().__init__(code)
        self.code = code


@dataclass(slots=True)
class Wish:
    """One person would like to talk to another one."""

    wish_id: str
    caller_id: str
    caller_user: str | None
    callee_id: str
    callee_user: str | None
    callee_name: str
    mode: str
    until: float
    # Declined for today: kept until midnight, so that nobody is asked again
    declined: bool = False
    not_before: float = 0
    free_since: float | None = None
    asked_at: float | None = None

    @classmethod
    def restore(cls, row: object) -> Wish | None:
        """Read a stored wish; whoever was asked before is asked again."""
        if not isinstance(row, Mapping):
            return None
        names = ("wish_id", "caller_id", "callee_id")
        if not all(isinstance(row.get(name), str) and row[name] for name in names):
            return None
        until, not_before = row.get("until"), row.get("not_before", 0)
        if not isinstance(until, (int, float)) or not isinstance(
            not_before, (int, float)
        ):
            return None
        users = [row.get(name) for name in ("caller_user", "callee_user")]
        caller_user, callee_user = (u if isinstance(u, str) else None for u in users)
        return cls(
            wish_id=row["wish_id"],
            caller_id=row["caller_id"],
            caller_user=caller_user,
            callee_id=row["callee_id"],
            callee_user=callee_user,
            callee_name=str(row.get("callee_name") or ""),
            mode=MODE_VIDEO if row.get("mode") == MODE_VIDEO else MODE_AUDIO,
            until=float(until),
            declined=row.get("declined") is True,
            not_before=float(not_before),
        )


def _evening(now: float) -> float:
    """End of a wish: the evening, but at least two hours from now."""
    local = dt_util.as_local(dt_util.utc_from_timestamp(now))
    evening = local.replace(hour=END_HOUR, minute=0, second=0, microsecond=0)
    return max(evening.timestamp(), now + LEAST_S)


def _midnight(now: float) -> float:
    local = dt_util.as_local(dt_util.utc_from_timestamp(now))
    return dt_util.start_of_local_day(local.date() + timedelta(days=1)).timestamp()


class CallWishes:
    """Keeps the open wishes and asks when both stations are free."""

    def __init__(self, hass: HomeAssistant, manager: SessionManager) -> None:
        """Prepare the store; call async_load before use."""
        self._hass = hass
        self._manager = manager
        self._store = FlushableStore(
            hass, WISH_STORE_VERSION, WISH_STORE_KEY, private=True
        )
        self._wishes: dict[str, Wish] = {}
        self._connecting: dict[str, float] = {}
        self._timer: CALLBACK_TYPE | None = None
        self._loaded = False
        self._active = False

    async def async_load(self) -> None:
        """Read the stored wishes once; the manager outlives a reload."""
        if not self._loaded:
            data = await self._store.async_load()
            rows = data.get("wishes") if isinstance(data, Mapping) else None
            for row in rows if isinstance(rows, list) else ():
                if (wish := Wish.restore(row)) is not None:
                    self._wishes[wish.wish_id] = wish
            self._loaded = True
        self._active = True
        self.check()

    @callback
    def async_stop(self) -> None:
        """Stop asking on entry unload; the wishes stay, open questions close."""
        self._active = False
        if self._timer is not None:
            self._timer()
            self._timer = None
        for wish in self._wishes.values():
            self._withdraw(wish)

    # ---------------------------------------------------------- for the card
    @callback
    def add(self, caller: StationInfo, callee_id: str, mode: str) -> Wish:
        """Take a wish, or say why that is not possible."""
        callee = self._manager.get_station(callee_id)
        if (
            callee is None
            or callee.is_remote
            or callee.station_id == caller.station_id
            or not callee.visible_to(caller.user_id)
            or not self._manager.access.station_allows(callee, CALLS)
        ):
            raise WishError("wish_not_possible")
        now = time.time()
        self._drop_ended(now)
        mine = [w for w in self._wishes.values() if self._is_caller(w, caller)]
        same = next(
            (
                wish
                for wish in mine
                if (wish.callee_id, wish.callee_user)
                == (callee.station_id, callee.user_id)
            ),
            None,
        )
        if same is not None:
            if same.declined:
                raise WishError("wish_not_today")
            if same.mode != mode:
                same.mode = mode
                if same.asked_at is not None:
                    # The question on the screen must say what is being asked
                    self._tell(same.callee_id, self._question(same))
            self._changed(caller.station_id)
            return same
        if sum(not wish.declined for wish in mine) >= MAX_PER_STATION:
            raise WishError("wish_limit")
        wish = Wish(
            wish_id=uuid4().hex,
            caller_id=caller.station_id,
            caller_user=caller.user_id,
            callee_id=callee.station_id,
            callee_user=callee.user_id,
            callee_name=callee.label,
            mode=mode,
            until=_evening(now),
        )
        self._wishes[wish.wish_id] = wish
        self._changed(caller.station_id)
        self.check()
        return wish

    @callback
    def cancel(self, caller: StationInfo, wish_id: str) -> bool:
        """The caller no longer wants to talk."""
        wish = self._wishes.get(wish_id)
        if wish is None or wish.declined or not self._is_caller(wish, caller):
            return False
        self._withdraw(wish)
        del self._wishes[wish_id]
        self._changed(caller.station_id)
        self._arm()
        return True

    @callback
    def answer(self, callee: StationInfo, wish_id: str, answer: str) -> Wish | None:
        """Take the answer; returns the wish when the card may call back now."""
        wish = self._wishes.get(wish_id)
        if wish is None or wish.declined or not self._is_callee(wish, callee):
            raise WishError("wish_over")
        if wish.asked_at is None:
            # Taken off the screen a moment ago, it will come again
            raise WishError("wish_waiting")
        now = time.time()
        wish.asked_at = wish.free_since = None
        if answer == ANSWER_NOT_TODAY:
            wish.declined = True
            wish.until = _midnight(now)
            self._changed(wish.caller_id)
            self._over(wish)
            return None
        if answer == ANSWER_LATER:
            wish.not_before = now + AGAIN_S
            self._save()
            return None
        if not self._caller_free(wish, now):
            # Someone else was faster: keep waiting instead of a busy tone
            self._save()
            raise WishError("wish_waiting")
        self._connecting[wish.caller_id] = now + CONNECT_S
        del self._wishes[wish_id]
        self._changed(wish.caller_id)
        self._arm()
        return wish

    def listing(self, station: StationInfo) -> list[dict[str, str]]:
        """Open wishes of a caller, without any reason for the waiting."""
        return [
            {
                "wish_id": wish.wish_id,
                "target_id": wish.callee_id,
                "target_name": wish.callee_name,
                "call_mode": wish.mode,
            }
            for wish in self._wishes.values()
            if not wish.declined and self._is_caller(wish, station)
        ]

    def question(self, station: StationInfo) -> dict[str, str] | None:
        """The question this station has not answered yet, for a new page."""
        for wish in self._wishes.values():
            if wish.asked_at is not None and self._is_callee(wish, station):
                return self._question(wish)
        return None

    # ------------------------------------------------------------- the waiting
    @callback
    def check(self, _now: datetime | None = None) -> None:
        """Follow every change of a station: who is free, and for how long."""
        if not self._active:
            return
        now = time.time()
        self._drop_ended(now)
        self._connecting = {k: v for k, v in self._connecting.items() if v > now}
        asked = {w.callee_id for w in self._wishes.values() if w.asked_at is not None}
        for wish in list(self._wishes.values()):
            if wish.declined:
                continue
            callee_free = self._free(self._callee(wish))
            caller_free = self._caller_free(wish, now)
            if wish.asked_at is not None:
                if callee_free and not caller_free:
                    # Nobody to call back at the moment: no answer is needed
                    self._withdraw(wish)
                elif not callee_free or now - wish.asked_at >= ASK_S:
                    # No answer is no decision: ask again later
                    self._withdraw(wish)
                    wish.not_before = now + AGAIN_S
                    self._save()
                continue
            if not callee_free or not caller_free:
                wish.free_since = None
                continue
            if wish.free_since is None:
                wish.free_since = now
            if (
                now - wish.free_since >= FREE_S
                and now >= wish.not_before
                and wish.callee_id not in asked
            ):
                asked.add(wish.callee_id)
                wish.asked_at = now
                self._tell(wish.callee_id, self._question(wish))
        self._arm()

    def _caller(self, wish: Wish) -> StationInfo | None:
        station = self._manager.get_station(wish.caller_id)
        return station if station and station.user_id == wish.caller_user else None

    def _caller_free(self, wish: Wish, now: float) -> bool:
        """Free, and nobody else has just said "now" to the same person."""
        return now >= self._connecting.get(wish.caller_id, 0) and self._free(
            self._caller(wish)
        )

    def _callee(self, wish: Wish) -> StationInfo | None:
        station = self._manager.get_station(wish.callee_id)
        return station if station and station.user_id == wish.callee_user else None

    @staticmethod
    def _is_caller(wish: Wish, station: StationInfo) -> bool:
        return (wish.caller_id, wish.caller_user) == (
            station.station_id,
            station.user_id,
        )

    @staticmethod
    def _is_callee(wish: Wish, station: StationInfo) -> bool:
        return (wish.callee_id, wish.callee_user) == (
            station.station_id,
            station.user_id,
        )

    def _free(self, station: StationInfo | None) -> bool:
        """True while a station is open, idle and wants to be disturbed."""
        manager = self._manager
        return bool(
            station
            and station.connection
            and station.subscription_id is not None
            and manager._station_accepts_incoming(station)
            and manager.presence.effective(station.station_id) == PRESENCE_ONLINE
            and not manager.quiet.is_quiet(station.station_id)
        )

    def _question(self, wish: Wish) -> dict[str, str]:
        caller = self._manager.get_station(wish.caller_id)
        return {
            "action": "ask",
            "wish_id": wish.wish_id,
            "caller_id": wish.caller_id,
            "caller_name": caller.label if caller else wish.caller_id,
            "call_mode": wish.mode,
        }

    @callback
    def _withdraw(self, wish: Wish) -> None:
        """Take the question off the screen of the station that was asked."""
        if wish.asked_at is not None:
            self._tell(wish.callee_id, {"action": "close", "wish_id": wish.wish_id})
        wish.asked_at = wish.free_since = None

    @callback
    def _drop_ended(self, now: float) -> None:
        for wish in [w for w in self._wishes.values() if w.until <= now]:
            self._withdraw(wish)
            del self._wishes[wish.wish_id]
            if wish.declined:
                self._save()
            else:
                self._changed(wish.caller_id)
                self._over(wish)

    @callback
    def _over(self, wish: Wish) -> None:
        """Same text for the evening and for a no: the caller learns no reason."""
        if self._caller(wish) is None:
            return  # Somebody else is signed in there now
        self._tell(
            wish.caller_id,
            {
                "action": "over",
                "wish_id": wish.wish_id,
                "target_name": wish.callee_name,
            },
        )

    @callback
    def _tell(self, station_id: str, event: dict[str, str]) -> None:
        self._manager.send_to_station(station_id, {"event_type": EVENT_WISH, **event})

    @callback
    def _changed(self, caller_id: str) -> None:
        """Save, and refresh the list on the device of the caller."""
        self._save()
        if (caller := self._manager.get_station(caller_id)) is not None:
            self._manager.send_to_station(
                caller_id,
                {
                    "event_type": EVENT_WISH,
                    "action": "list",
                    "wishes": self.listing(caller),
                },
            )

    @callback
    def _arm(self) -> None:
        """Look at the clock only while someone waits."""
        if self._active and self._wishes:
            if self._timer is None:
                self._timer = async_track_time_interval(
                    self._hass, self.check, CHECK_EVERY, name="chatassistant call wishes"
                )
        elif self._timer is not None:
            self._timer()
            self._timer = None

    def _data(self) -> dict[str, list[dict[str, object]]]:
        rows = [asdict(wish) for wish in self._wishes.values()]
        for row in rows:
            del row["asked_at"], row["free_since"]
        return {"wishes": rows}

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)
