"""Quiet mode per station (v2.31.0).

A quiet station still receives calls, but nothing makes a sound: the card does
not ring, the Echo announcement is skipped and the push arrives without sound.
Quiet mode can last 1 hour, 8 hours, until 7 o'clock or until switched off;
it is stored, so it survives a restart and works while the station is offline.
The store also remembers recent local stations, so each one gets its switch.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import time
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SIGNAL_QUIET_STATIONS
from .flush_store import FlushableStore

QUIET_STORE_KEY = f"{DOMAIN}.quiet"
QUIET_STORE_VERSION = 1

DURATION_1H = "1h"
DURATION_8H = "8h"
DURATION_MORNING = "morning"
DURATION_ALWAYS = "always"
DURATION_OFF = "off"
DURATIONS = [DURATION_1H, DURATION_8H, DURATION_MORNING, DURATION_ALWAYS, DURATION_OFF]
MORNING_HOUR = 7
# A station not seen for this long loses its switch
FORGET_AFTER = 30 * 24 * 3600
# Browsers nobody named go sooner. They return with the same id when used again.
FORGET_UNNAMED = 7 * 24 * 3600
MAX_NAME = 64


def quiet_until(duration: str | int, now: datetime | None = None) -> float | None:
    """Timestamp when quiet mode ends; None means until switched off.

    duration is one of DURATIONS (not "off") or a number of minutes.
    """
    now = now or dt_util.now()
    if isinstance(duration, int) or str(duration).isdigit():
        minutes = int(duration)
        if minutes <= 0:
            raise ValueError("duration must be positive")
        return (now + timedelta(minutes=minutes)).timestamp()
    if duration == DURATION_1H:
        return (now + timedelta(hours=1)).timestamp()
    if duration == DURATION_8H:
        return (now + timedelta(hours=8)).timestamp()
    if duration == DURATION_MORNING:
        local = dt_util.as_local(now)
        end = local.replace(hour=MORNING_HOUR, minute=0, second=0, microsecond=0)
        if end <= local:
            end += timedelta(days=1)
        return end.timestamp()
    if duration == DURATION_ALWAYS:
        return None
    raise ValueError(f"unknown duration {duration!r}")


class QuietStore:
    """Which stations are quiet and until when, plus the known stations."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; call async_load before use."""
        self._hass = hass
        self._store = FlushableStore(
            hass, QUIET_STORE_VERSION, QUIET_STORE_KEY
        )
        # station_id -> end timestamp, or None for "until switched off"
        self.quiet: dict[str, float | None] = {}
        # Keep the display label separate from the editable device name.
        self.stations: dict[str, dict[str, Any]] = {}
        self.loaded = False
        self._resume = False
        self.on_change: Callable[[], None] | None = None
        self._timer: CALLBACK_TYPE | None = None

    async def async_load(self) -> None:
        """Read the stored state and arm the expiry timer."""
        if self._resume:
            # The manager survives reload with potentially unsaved changes.
            self._resume = False
            self.loaded = True
            self._expire()
            return
        data = await self._store.async_load() or {}
        self.quiet = {}
        for station_id, until in (data.get("quiet") or {}).items():
            if until is None or isinstance(until, (int, float)):
                self.quiet[str(station_id)] = until
        self.stations = {
            str(k): {
                "name": str(v.get("name") or k)[:MAX_NAME],
                "label": str(v.get("label") or v.get("name") or k)[: 2 * MAX_NAME + 3],
                "seen": float(v.get("seen") or 0),
                "manual": v.get("manual") is True,
                "login": str(v.get("login") or ""),
            }
            for k, v in (data.get("stations") or {}).items()
            if isinstance(v, dict)
        }
        self.prune()
        self.loaded = True
        self._expire()

    @callback
    def prune(self) -> None:
        """Remove expired stations and orphaned quiet settings in one batch."""
        now = time.time()
        stale = {
            sid
            for sid, info in self.stations.items()
            if now - info["seen"]
            > (
                FORGET_AFTER
                if info.get("manual") or sid in self.quiet
                else FORGET_UNNAMED
            )
        }
        self.forget(stale | (self.quiet.keys() - self.stations.keys()))

    @callback
    def forget(self, station_ids: set[str]) -> None:
        """Delete stations permanently, including their switches and quiet times."""
        if not station_ids:
            return
        for station_id in station_ids:
            self.stations.pop(station_id, None)
            self.quiet.pop(station_id, None)
        self._save()
        if self.loaded:
            self._expire()
            async_dispatcher_send(self._hass, SIGNAL_QUIET_STATIONS)

    def _data(self) -> dict[str, Any]:
        return {"quiet": self.quiet, "stations": self.stations}

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)

    @callback
    def async_stop(self) -> None:
        """Cancel the expiry timer (entry unload)."""
        if self._timer is not None:
            self._timer()
            self._timer = None
            self._resume = self.loaded
            self.loaded = False

    # ----- stations -----

    def manual_name(self, station_id: str) -> str | None:
        """Return only explicit overrides, never a legacy last-seen name."""
        known = self.stations.get(station_id)
        return known["name"] if known and known.get("manual") else None

    async def async_flush(self) -> None:
        """Commit a rename before acknowledging it to the card."""
        await self._store.async_flush()

    @callback
    def seen(
        self,
        station_id: str,
        name: str,
        *,
        label: str | None = None,
        manual: bool | None = None,
        login: str | None = None,
    ) -> bool:
        """Remember a local station; True when it is new or renamed."""
        name = (name or station_id).strip()[:MAX_NAME] or station_id
        known = self.stations.get(station_id)
        was_manual = self.manual_name(station_id) is not None
        if manual is None:
            manual = was_manual
        now = time.time()
        label = label or name
        old_login = known.get("login", "") if known else ""
        login = login or old_login
        changed = (
            known is None or known["name"] != name or known.get("label") != label
        )
        if (
            known is None
            or changed
            or manual != was_manual
            or login != old_login
            or now - known["seen"] >= 3600
        ):
            self.stations[station_id] = {
                "name": name,
                "label": label,
                "seen": now,
                "manual": manual,
                "login": login,
            }
            self._save()
        return changed

    def twin(self, station_id: str, login: str) -> str | None:
        """Find the same device under another id, by its Home Assistant login.

        The id lives in the browser storage, which is separate for every address
        and can be cleared. The login of the Companion app outlives both.
        """
        return next(
            (
                sid
                for sid, info in self.stations.items()
                if sid != station_id and login and info.get("login") == login
            ),
            None,
        )

    @callback
    def merge(self, old: str, new: str) -> None:
        """Drop a duplicate of a device, but keep its quiet time."""
        if old in self.quiet and new not in self.quiet:
            self.quiet[new] = self.quiet[old]
        self.forget({old})

    # ----- quiet mode -----

    def is_quiet(self, station_id: str, now: float | None = None) -> bool:
        """True while the station is quiet."""
        if station_id not in self.quiet:
            return False
        until = self.quiet[station_id]
        return until is None or until > (now or time.time())

    def until(self, station_id: str) -> float | None:
        """End of quiet mode, None when off or until switched off."""
        return self.quiet.get(station_id) if self.is_quiet(station_id) else None

    def all_quiet(self, station_ids: set[str] | list[str]) -> bool:
        """True when there are stations and every one of them is quiet."""
        ids = list(station_ids)
        return bool(ids) and all(self.is_quiet(sid) for sid in ids)

    @callback
    def set(self, station_id: str, duration: str | int) -> float | None:
        """Switch quiet mode on for a duration, or off with DURATION_OFF."""
        if duration == DURATION_OFF:
            self.quiet.pop(station_id, None)
            until = None
        else:
            until = quiet_until(duration)
            self.quiet[station_id] = until
        self._save()
        self._expire()
        return until

    @callback
    def _expire(self, _now: datetime | None = None) -> None:
        """Drop ended quiet times and wait for the next one to end."""
        self._timer = None if _now is not None else self._timer
        now = time.time()
        ended = [k for k, v in self.quiet.items() if v is not None and v <= now]
        for station_id in ended:
            self.quiet.pop(station_id)
        if ended:
            self._save()
            if self.on_change is not None:
                self.on_change()
        if self._timer is not None:
            self._timer()
            self._timer = None
        upcoming = [v for v in self.quiet.values() if v is not None]
        if upcoming:
            self._timer = async_track_point_in_utc_time(
                self._hass,
                self._expire,
                dt_util.utc_from_timestamp(min(upcoming) + 0.5),
            )
