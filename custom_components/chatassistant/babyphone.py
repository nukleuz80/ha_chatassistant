"""Ephemeral local baby monitors. Only browsers handle audio and video."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
from time import monotonic
from typing import TYPE_CHECKING, Any
from uuid import uuid4

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.core import Event, EventStateChangedData
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.translation import async_get_translations

from .announce import async_announce
from .const import DOMAIN

if TYPE_CHECKING:
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)
SIGNAL_MONITOR = f"{DOMAIN}_babyphone"
CRY_THRESHOLDS = {"low": 0.30, "medium": 0.20, "high": 0.15}
OPTIONS: dict[str | vol.Marker, Any] = {
    vol.Optional("targets", default=list): [cv.string],
    vol.Optional("sensitivity", default=60): vol.All(
        vol.Coerce(int), vol.Range(min=1, max=100)
    ),
    vol.Optional("cry_sensitivity", default="medium"): vol.In(CRY_THRESHOLDS),
    vol.Optional("cry_prefilter", default="auto"): vol.Any(
        "auto", vol.All(vol.Coerce(int), vol.Range(min=1, max=100))
    ),
    vol.Optional("duration", default=2): vol.All(
        vol.Coerce(int), vol.Range(min=1, max=30)
    ),
    vol.Optional("cooldown", default=60): vol.All(
        vol.Coerce(int), vol.Range(min=5, max=3600)
    ),
    vol.Optional("dark", default=False): cv.boolean,
}
SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required("station_id"): cv.string,
        vol.Required("active"): cv.boolean,
        **OPTIONS,
        vol.Optional("phones", default=list): [vol.Match(r"^mobile_app_[a-z0-9_]+$")],
        vol.Optional("echo", default=list): [cv.entity_domain("media_player")],
        vol.Optional("watch"): cv.entity_domain("sensor"),
    }
)


@dataclass
class Monitor:
    """One capture and its explicitly authorized local viewers."""

    token: str
    targets: set[str]
    options: dict[str, Any]
    pending: asyncio.TimerHandle | None = None
    ready: bool = False
    sleeping: bool = False
    next_alert: float = 0


class Babyphones:
    """Keep session grants only until a station disconnects."""

    def __init__(self, manager: SessionManager) -> None:
        self.manager = manager
        self.sessions: dict[str, Monitor] = {}
        self.noise: asyncio.TimerHandle | None = None

        self.noise_source: str | None = None
        self.frigate_mode = "off"
        self.frigate_sensor = ""

    def configure(self, options: dict[str, Any]) -> None:
        """Read the optional Frigate settings on entry setup."""
        self.frigate_sensor = options.get("sensor", "")
        self.frigate_mode = options.get("mode", "off") if self.frigate_sensor else "off"

    async def frigate_changed(self, event: Event[EventStateChangedData]) -> None:
        """Only rising edges count, never attribute updates or restored states."""
        old, new = event.data["old_state"], event.data["new_state"]
        if not old or old.state != "off" or not new or new.state != "on":
            return
        await asyncio.gather(
            *(
                self.alert(source, session, "frigate")
                for source, session in self.sessions.items()
                if session.ready or session.sleeping
            )
        )

    def _send(self, station: str, action: str, **data: Any) -> None:
        self.manager.send_to_station(
            station, {"event_type": "babyphone", "action": action, **data}
        )

    def start(
        self, source: str, options: dict[str, Any], token: str | None = None
    ) -> None:
        """Reserve a session. Only an admin service can set external routes."""
        targets = set(options["targets"])
        for key in targets | {source}:
            station = self.manager.get_station(key)
            if (
                not station
                or station.is_remote
                or not station.connection
                or station.subscription_id is None
            ):
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="unknown_station",
                    translation_placeholders={"station_id": key},
                )
        if source in targets:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="self_call"
            )
        if source in self.sessions:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="station_busy",
                translation_placeholders={"station_id": source},
            )
        session = Monitor(token or uuid4().hex, targets, options)
        self.sessions[source] = session
        # Older cards and unanswered browser permission prompts never send ready.
        session.pending = self.manager.hass.loop.call_later(60, self.stop, source)
        if not token:
            self._send(
                source,
                "start",
                token=session.token,
                **{
                    k: options[k]
                    for k in (
                        "sensitivity",
                        "cry_sensitivity",
                        "cry_prefilter",
                        "duration",
                        "dark",
                        "cooldown",
                    )
                },
            )

    def stop(self, source: str) -> None:
        """Revoke grants and close both ends, including pending captures."""
        if session := self.sessions.pop(source, None):
            if session.pending:
                session.pending.cancel()
            for key in session.targets | {source}:
                self._send(key, "stop", source=source, token=session.token)
            if not self.sessions and self.noise:
                self.noise.cancel()
                self.noise = None
                self.noise_source = None
            async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)

    def disconnect(self, station: str, *, sleeping: bool = False) -> None:
        """Never pass a viewing grant on to a replacement connection."""
        session = self.sessions.get(station)
        if (
            sleeping
            and self.frigate_mode == "trigger"
            and session
            and (session.ready or session.sleeping)
        ):
            # Keep alert routes only. No stream access until a fresh start.
            session.sleeping = True
            session.ready = False
            for key in session.targets:
                self._send(key, "stop", source=station, token=session.token)
            async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)
        else:
            self.stop(station)
        for source, session in self.sessions.items():
            if station in session.targets:
                session.targets.remove(station)
                self._send(source, "leave", peer=station, token=session.token)

    async def command(self, msg: dict[str, Any]) -> Any:
        """Handle a command from a verified local station."""
        sender, action = msg["station_id"], msg["action"]
        if action == "list":
            return {
                key: s.token
                for key, s in self.sessions.items()
                if s.ready and sender in s.targets
            }
        token = msg.get("token")
        if not token:
            return False
        if action == "start":
            if any(s.token == token for s in self.sessions.values()):
                return False
            self.start(sender, {str(k): msg[str(k)] for k in OPTIONS}, token)
            return True
        source = msg.get("source", sender)
        session = self.sessions.get(source)
        if not session or session.sleeping or session.token != token:
            return False
        if sender == source:
            if action == "stop":
                self.stop(source)
                return True
            if action == "ready" and session.pending:
                session.pending.cancel()
                session.pending = None
                session.ready = True
                async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)
                return True
            if session.ready and action == "noise":
                trigger = msg.get("trigger", "level")
                if trigger == "yamnet":
                    # The card reports non-overlapping hits in the last N+1
                    # seconds and their minimum score. Audio stays local.
                    required = max(2, session.options["duration"])
                    threshold = CRY_THRESHOLDS[session.options["cry_sensitivity"]]
                    if not (
                        required <= msg.get("seconds", 0) <= required + 1
                        and threshold <= msg.get("score", 0) <= 1
                    ):
                        return False
                if (
                    self.frigate_mode == "confirm"
                    and not self.manager.hass.states.is_state(self.frigate_sensor, "on")
                ):
                    return "unconfirmed"
                await self.alert(source, session, trigger)
                return True
            peer = msg.get("peer", "")
            if not session.ready or peer not in session.targets or action != "offer":
                return False
        elif (
            session.ready
            and sender in session.targets
            and action in ("watch", "answer", "leave")
        ):
            peer = source
        else:
            return False
        if action in ("offer", "answer") and not msg.get("sdp"):
            return False
        self._send(peer, action, peer=sender, token=token, sdp=msg.get("sdp"))
        return True

    def _clear_noise(self) -> None:
        self.noise = None
        self.noise_source = None
        async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)

    async def alert(self, source: str, session: Monitor, trigger: str) -> None:
        """Apply cooldown before any await, independently per source."""
        now = monotonic()
        if self.sessions.get(source) is not session or now < session.next_alert:
            return
        opts = session.options
        session.next_alert = now + opts["cooldown"]
        hass = self.manager.hass
        if self.noise:
            self.noise.cancel()
        self.noise_source = trigger
        self.noise = hass.loop.call_later(5, self._clear_noise)
        async_dispatcher_send(hass, SIGNAL_MONITOR)
        for key in session.targets:
            self._send(
                key,
                "alert",
                source=source,
                token=session.token,
                trigger=trigger,
                live=session.ready,
            )
        if not any(opts.get(k) for k in ("phones", "echo", "watch")):
            return
        strings = await async_get_translations(
            hass, hass.config.language, "common", [DOMAIN]
        )
        message = strings[f"component.{DOMAIN}.common.babyphone_{trigger}"]
        routes: list[tuple[str, str, dict[str, Any]]] = [
            ("notify", phone, {"message": message}) for phone in set(opts["phones"])
        ]
        if watch := opts.get("watch"):
            routes.append(
                (
                    "xplora_watch",
                    "send_message",
                    {"entity_id": [watch], "message": message},
                )
            )
        if opts["echo"]:
            await async_announce(hass, opts["echo"], message)
        for domain, service, data in routes:
            try:
                async with asyncio.timeout(10):
                    await hass.services.async_call(domain, service, data, blocking=True)
            except Exception as err:  # noqa: BLE001 - independent third-party providers
                _LOGGER.warning("Baby monitor alert failed (%s)", type(err).__name__)
