"""Wake wall tablets through Browser Mod when a call or the doorbell rings.

Browser Mod stays optional: without it, with an unknown or disconnected
browser or a failing service nothing happens and nothing is reported.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import time
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.event import async_call_later

from .const import PRESENCE_DND, PRESENCE_INVISIBLE, STATUS_IDLE, STATUS_RINGING
from .dashboard_setup import async_card_path

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from .doorbell import DoorbellProfile
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)

BROWSER_MOD = "browser_mod"
CONF_TABLET_WAKE = "tablet_wake"
# Time to read "call ended" before the previous page returns
BACK_DELAY_S = 5
# A tablet still returns if the integration is back within this time
RELOAD_S = 60


def browser_mod_loaded(hass: HomeAssistant) -> bool:
    """Only offer and use the feature with Browser Mod installed and running."""
    return BROWSER_MOD in hass.config.components


def browser_options(hass: HomeAssistant) -> dict[str, str]:
    """Registered browsers: id → name shown in Home Assistant."""
    return {
        identifier[1]: device.name_by_user or device.name or identifier[1]
        for entry in hass.config_entries.async_entries(BROWSER_MOD)
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
        for identifier in device.identifiers
        if identifier[0] == BROWSER_MOD
    }


@dataclass(slots=True)
class _Visit:
    """A tablet we moved to the card, and the page it came from."""

    browser: str
    path: str
    back: str
    until: float


class TabletWake:
    """Switch the screen on, open the card and return to the previous page."""

    def __init__(self, manager: SessionManager) -> None:
        self._manager = manager
        self._hass = manager.hass
        self._browsers: dict[str, str] = {}
        self._return = True
        self._ringing: set[str] = set()
        self._visits: dict[str, _Visit] = {}
        self._timers: dict[str, CALLBACK_TYPE] = {}
        self._stopped = 0.0

    @callback
    def configure(self, options: Mapping[str, Any]) -> None:
        """Apply the station → browser assignment."""
        settings = options.get(CONF_TABLET_WAKE) or {}
        self._browsers = dict(settings.get("stations") or {})
        self._return = bool(settings.get("back", True))
        if self._stopped and self._stopped < time.time() - RELOAD_S:
            self._visits.clear()
        self._stopped = 0.0
        for station_id in self._visits:
            self._plan_back(station_id)

    @callback
    def async_stop(self) -> None:
        """Pause when the entry unloads. A reload goes on with the visits."""
        self._stopped = time.time()
        for cancel in self._timers.values():
            cancel()
        self._timers.clear()
        self._ringing.clear()

    # ------------------------------------------------------------ triggers
    @callback
    def observe(self) -> None:
        """Follow every call state: a station starts ringing or is done."""
        if not self._browsers and not self._visits:
            return
        callers = {
            session.caller_id
            for session in self._manager._sessions.values()
            if session.state == STATUS_RINGING
        }
        ringing = {
            station_id
            for station_id in self._browsers
            if station_id not in callers
            and self._status(station_id) == STATUS_RINGING
        }
        started, self._ringing = ringing - self._ringing, ringing
        for station_id in started:
            self._wake(station_id)
        for station_id in self._visits:
            self._plan_back(station_id)

    @callback
    def doorbell(
        self,
        profile: DoorbellProfile,
        seconds: float | None = None,
        rung_by: str = "",
    ) -> None:
        """The doorbell rings, or its assistant has a question for the house."""
        for station_id in self._browsers:
            if station_id == rung_by:
                continue
            if not profile.target_stations or station_id in profile.target_stations:
                self._wake(
                    station_id,
                    urlencode({"ca_tab": f"cam:{profile.id}"}),
                    seconds or profile.timeout_s,
                )

    @callback
    def door_sign(self, stations: Collection[str], seconds: float) -> None:
        """A visitor rings by QR code. The opened card asks for the ring again."""
        for station_id in self._browsers:
            if not stations or station_id in stations:
                self._wake(station_id, seconds=seconds)

    # ---------------------------------------------------------------- wake
    def _status(self, station_id: str) -> str:
        station = self._manager.get_station(station_id)
        return station.status if station else STATUS_IDLE

    def _on_babyphone(self, station_id: str) -> bool:
        return any(
            station_id == source or station_id in session.viewers
            for source, session in self._manager.babyphones.sessions.items()
        )

    @callback
    def _wake(self, station_id: str, query: str = "", seconds: float = 0) -> None:
        if (
            not browser_mod_loaded(self._hass)
            or self._manager.quiet.is_quiet(station_id)
            or self._manager.presence.effective(station_id)
            in (PRESENCE_DND, PRESENCE_INVISIBLE)
        ):
            return
        self._hass.async_create_task(
            self._async_wake(station_id, self._browsers[station_id], query, seconds),
            name=f"chatassistant_tablet_wake_{station_id}",
        )

    def _entity(self, domain: str, browser: str, name: str) -> str | None:
        """Entity of a connected browser."""
        entity_id = er.async_get(self._hass).async_get_entity_id(
            domain, BROWSER_MOD, f"{browser}-{name}"
        )
        state = self._hass.states.get(entity_id) if entity_id else None
        return entity_id if state and state.state != STATE_UNAVAILABLE else None

    def _page(self, browser: str) -> str | None:
        """Path the browser shows, None while it is not connected."""
        entity_id = self._entity("sensor", browser, "Browser_path")
        state = self._hass.states.get(entity_id) if entity_id else None
        return state.state if state else None

    async def _async_call(self, domain: str, service: str, data: dict[str, Any]) -> bool:
        try:
            await self._hass.services.async_call(domain, service, data, blocking=True)
        except Exception as err:  # noqa: BLE001 - optional third-party integration
            _LOGGER.debug("Browser Mod: %s.%s failed: %s", domain, service, type(err).__name__)
            return False
        return True

    async def _async_wake(
        self, station_id: str, browser: str, query: str, seconds: float
    ) -> None:
        if light := self._entity("light", browser, "Screen"):
            await self._async_call("light", "turn_on", {"entity_id": light})
        page = self._page(browser)
        if page is None:
            _LOGGER.debug("Browser Mod: browser of %s is not connected", station_id)
            return
        until = time.time() + seconds
        if visit := self._visits.get(station_id):
            visit.until = max(visit.until, until)
            self._plan_back(station_id, renew=True)
            return
        # Leaving the page would end a call or a baby monitor.
        if self._status(station_id) not in (
            STATUS_IDLE,
            STATUS_RINGING,
        ) or self._on_babyphone(station_id):
            return
        path = await async_card_path(self._hass)
        if path is None or page.rstrip("/") == path:
            return
        self._visits[station_id] = _Visit(browser, path, page, until)
        target = f"{path}?{query}" if query else path
        if not await self._async_call(
            BROWSER_MOD, "navigate", {"browser_id": browser, "path": target}
        ):
            self._visits.pop(station_id, None)
            return
        self._plan_back(station_id)

    # ---------------------------------------------------------------- back
    @callback
    def _plan_back(self, station_id: str, *, renew: bool = False) -> None:
        """Return once nothing rings, nobody talks and the doorbell time is over."""
        idle = self._status(station_id) == STATUS_IDLE
        if station_id in self._timers:
            if idle and not renew:
                return  # already counting down
            self._timers.pop(station_id)()
        if not idle:
            return  # the next status change comes here again
        delay = max(BACK_DELAY_S, self._visits[station_id].until - time.time())

        @callback
        def _due(_now: Any) -> None:
            self._timers.pop(station_id, None)
            self._hass.async_create_task(
                self._async_back(station_id), name=f"chatassistant_tablet_back_{station_id}"
            )

        self._timers[station_id] = async_call_later(self._hass, delay, _due)

    async def _async_back(self, station_id: str) -> None:
        visit = self._visits.pop(station_id, None)
        if (
            visit
            and self._return
            and browser_mod_loaded(self._hass)
            and not self._on_babyphone(station_id)
            # Somebody already went elsewhere: leave the tablet alone.
            and (self._page(visit.browser) or "").rstrip("/") == visit.path
        ):
            await self._async_call(
                BROWSER_MOD, "navigate", {"browser_id": visit.browser, "path": visit.back}
            )
