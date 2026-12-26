"""Presence and availability management for ChatAssistant (v2.35.2).

Supports hub-wide and per-station presence modes:
- ``online``: reachable normally
- ``away``: marked away (timed or until switched off)
- ``dnd``: do not disturb
- ``invisible``: hide online status completely and refuse incoming calls
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    PRESENCE_AWAY,
    PRESENCE_DND,
    PRESENCE_INVISIBLE,
    PRESENCE_MODES,
    PRESENCE_ONLINE,
)
from .flush_store import FlushableStore
from .quiet import DURATION_ALWAYS, DURATION_OFF, quiet_until

PRESENCE_STORE_KEY = f"{DOMAIN}.presence"
PRESENCE_STORE_VERSION = 1


class PresenceStore:
    """Persists hub and station presence states with optional expiry timers."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; call async_load before use."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = FlushableStore(
            hass, PRESENCE_STORE_VERSION, PRESENCE_STORE_KEY, private=True
        )
        self.hub_presence: str = PRESENCE_ONLINE
        self.hub_until: float | None = None
        self.stations: dict[str, dict[str, Any]] = {}
        self.loaded = False
        self._resume = False
        self.on_change: Callable[[], None] | None = None
        self._timer: CALLBACK_TYPE | None = None

    async def async_load(self) -> None:
        """Load saved presence state and arm the expiry timer."""
        if self._resume:
            # The manager survives reload with potentially unsaved changes.
            self._resume = False
            self.loaded = True
            self._expire()
            return
        data = await self._store.async_load() or {}
        mode = str(data.get("hub_presence") or PRESENCE_ONLINE)
        self.hub_presence = mode if mode in PRESENCE_MODES else PRESENCE_ONLINE
        until = data.get("hub_until")
        self.hub_until = (
            float(until)
            if isinstance(until, (int, float)) and not isinstance(until, bool)
            else None
        )
        self.stations = {}
        for sid, raw in (data.get("stations") or {}).items():
            if not isinstance(raw, dict):
                continue
            smode = str(raw.get("presence") or PRESENCE_ONLINE)
            if smode not in PRESENCE_MODES or smode == PRESENCE_ONLINE:
                continue
            suntil = raw.get("until")
            self.stations[str(sid)] = {
                "presence": smode,
                "until": float(suntil)
                if isinstance(suntil, (int, float)) and not isinstance(suntil, bool)
                else None,
            }
        self.loaded = True
        self._expire()

    def _data(self) -> dict[str, Any]:
        return {
            "hub_presence": self.hub_presence,
            "hub_until": self.hub_until,
            "stations": self.stations,
        }

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)

    @callback
    def async_stop(self) -> None:
        """Cancel pending expiry timer on unload."""
        if self._timer is not None:
            self._timer()
            self._timer = None
            self._resume = self.loaded
            self.loaded = False

    def hub(self, now: float | None = None) -> str:
        """Return active hub presence mode."""
        if self.hub_presence == PRESENCE_ONLINE:
            return PRESENCE_ONLINE
        current = dt_util.utcnow().timestamp() if now is None else now
        if self.hub_until is not None and self.hub_until <= current:
            return PRESENCE_ONLINE
        return self.hub_presence

    def hub_until_ts(self) -> float | None:
        """Return expiry timestamp for hub presence, or None."""
        return self.hub_until if self.hub() != PRESENCE_ONLINE else None

    def station(self, station_id: str, now: float | None = None) -> str:
        """Return station's own presence override (or online)."""
        entry = self.stations.get(station_id)
        if not entry:
            return PRESENCE_ONLINE
        current = dt_util.utcnow().timestamp() if now is None else now
        until = entry.get("until")
        if until is not None and until <= current:
            return PRESENCE_ONLINE
        return str(entry.get("presence") or PRESENCE_ONLINE)

    def station_until_ts(self, station_id: str) -> float | None:
        """Return expiry timestamp for station presence, or None."""
        entry = self.stations.get(station_id)
        if not entry or self.station(station_id) == PRESENCE_ONLINE:
            return None
        return entry.get("until")

    def effective(self, station_id: str, now: float | None = None) -> str:
        """Combine hub and station presence (most restrictive wins)."""
        hub_mode = self.hub(now)
        st_mode = self.station(station_id, now)
        if PRESENCE_INVISIBLE in (hub_mode, st_mode):
            return PRESENCE_INVISIBLE
        if PRESENCE_DND in (hub_mode, st_mode):
            return PRESENCE_DND
        if PRESENCE_AWAY in (hub_mode, st_mode):
            return PRESENCE_AWAY
        return PRESENCE_ONLINE

    @callback
    def set_hub(self, presence: str, duration: str | int = DURATION_ALWAYS) -> float | None:
        """Set hub-wide presence mode with optional duration."""
        if presence not in PRESENCE_MODES:
            raise ValueError(f"unknown presence {presence!r}")
        if presence == PRESENCE_ONLINE or duration == DURATION_OFF:
            self.hub_presence = PRESENCE_ONLINE
            self.hub_until = None
        else:
            self.hub_presence = presence
            self.hub_until = quiet_until(duration)
        self._save()
        self._expire()
        return self.hub_until

    @callback
    def set_station(
        self, station_id: str, presence: str, duration: str | int = DURATION_ALWAYS
    ) -> float | None:
        """Set presence override for a single local station."""
        if presence not in PRESENCE_MODES:
            raise ValueError(f"unknown presence {presence!r}")
        if presence == PRESENCE_ONLINE or duration == DURATION_OFF:
            self.stations.pop(station_id, None)
            until = None
        else:
            until = quiet_until(duration)
            self.stations[station_id] = {"presence": presence, "until": until}
        self._save()
        self._expire()
        return until

    @callback
    def _expire(self, _now: datetime | None = None) -> None:
        self._timer = None if _now is not None else self._timer
        now = (_now or dt_util.utcnow()).timestamp()
        changed = False
        if (
            self.hub_presence != PRESENCE_ONLINE
            and self.hub_until is not None
            and self.hub_until <= now
        ):
            self.hub_presence = PRESENCE_ONLINE
            self.hub_until = None
            changed = True
        for sid in [
            k
            for k, v in self.stations.items()
            if v.get("until") is not None and float(v["until"]) <= now
        ]:
            self.stations.pop(sid, None)
            changed = True
        if changed:
            self._save()
            if self.on_change is not None:
                self.on_change()
        if self._timer is not None:
            self._timer()
            self._timer = None
        upcoming: list[float] = []
        if self.hub_until is not None and self.hub_presence != PRESENCE_ONLINE:
            upcoming.append(self.hub_until)
        upcoming.extend(
            float(v["until"])
            for v in self.stations.values()
            if v.get("until") is not None
        )
        if upcoming:
            self._timer = async_track_point_in_utc_time(
                self._hass,
                self._expire,
                dt_util.utc_from_timestamp(min(upcoming) + 0.5),
            )
