"""Local baby monitors and feedback. Only browsers handle audio and video."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib import import_module
import json
import logging
from pathlib import Path
from time import monotonic, time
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
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations

from .announce import async_announce
from .const import DOMAIN
from .push import phone_targets

if TYPE_CHECKING:
    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)
RECONNECT_GRACE = 120
SIGNAL_MONITOR = f"{DOMAIN}_babyphone"
CRY_THRESHOLDS = {"low": 0.30, "medium": 0.20, "high": 0.15}
PROFILES = ("baby", "dog", "cat", "mouse", "alarm", "custom")
DURATION = vol.All(vol.Coerce(int), vol.Range(min=1, max=30))
COOLDOWN = vol.All(vol.Coerce(int), vol.Range(min=5, max=3600))
ROUTE_LIMIT = vol.Length(max=20)
TARGETS = vol.All(ROUTE_LIMIT, [cv.string])
LOCAL = {
    vol.Optional("targets"): TARGETS,
    vol.Optional("min_score"): vol.All(vol.Coerce(float), vol.Range(min=0.001, max=1)),
    vol.Optional("duration"): DURATION,
    vol.Optional("cooldown"): COOLDOWN,
    vol.Optional("classes"): vol.All(
        [vol.All(int, vol.Range(min=0, max=520))], vol.Length(min=1, max=521)
    ),
}
EXTERNAL = {
    vol.Optional("phones"): vol.All(
        ROUTE_LIMIT, [vol.Match(r"^mobile_app_[a-z0-9_]+$")]
    ),
    vol.Optional("echo"): vol.All(ROUTE_LIMIT, [cv.entity_domain("media_player")]),
    vol.Optional("watch"): cv.entity_domain("sensor"),
}
PROFILE_KEY = vol.Optional("profiles", default=dict)
OPTIONS: dict[str | vol.Marker, Any] = {
    vol.Optional("targets", default=list): TARGETS,
    vol.Optional("sensitivity", default=60): vol.All(
        vol.Coerce(int), vol.Range(min=1, max=100)
    ),
    vol.Optional("cry_sensitivity", default="medium"): vol.In(CRY_THRESHOLDS),
    vol.Optional("cry_prefilter", default="auto"): vol.Any(
        "auto", vol.All(vol.Coerce(int), vol.Range(min=1, max=100))
    ),
    vol.Optional("duration", default=2): DURATION,
    vol.Optional("cooldown", default=60): COOLDOWN,
    vol.Optional("detect", default=lambda: ["baby"]): vol.All(
        [vol.In(PROFILES)], vol.Length(min=1, max=len(PROFILES)), vol.Unique()
    ),
    vol.Optional("priority", default=list): vol.All([vol.In(PROFILES)], vol.Unique()),
    PROFILE_KEY: {vol.In(PROFILES): LOCAL},
    vol.Optional("dark", default=False): cv.boolean,
}
SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required("station_id"): cv.string,
        vol.Required("active"): cv.boolean,
        **OPTIONS,
        **EXTERNAL,
        PROFILE_KEY: {
            vol.In(PROFILES): {
                **LOCAL,
                **EXTERNAL,
                vol.Optional("frigate"): cv.entity_domain("binary_sensor"),
                vol.Optional("mode"): vol.In(["trigger", "confirm", "off"]),
            }
        },
    }
)


MAX_EXAMPLES = 2000
AUTO_TRAIN = 40
PUSH_PREFIX = "CA_CRY_"
KERNEL_SCALE = 0.02734142355620861
BIAS_SCALE = 0.0006104888743720949


def _fit(
    examples: list[dict[str, Any]], previous: dict[str, Any] | None
) -> tuple[str, dict[str, Any] | None]:
    """Fit anchored logistic regression. Keep entire feedback batches together."""
    groups = list(dict.fromkeys(row["timestamp"] for row in examples))
    if len(groups) < 2:
        return "insufficient", previous
    # Keep optional numerical code and its import off the event loop.
    try:
        np = import_module("numpy")
    except ImportError:
        return "unavailable", previous
    # Reserve the newest report and every fifth earlier report.
    held = set(groups[::-5])
    base = json.loads((Path(__file__).parent / "cards/babyphone/cry.json").read_text())
    features = np.array([row["embedding"] for row in examples])
    labels = np.array([row["label"] for row in examples], dtype=float)
    test = np.array([row["timestamp"] in held for row in examples])
    x, y = features[~test], labels[~test]
    anchor = np.array(base["kernel"]) * KERNEL_SCALE
    intercept = base["bias"] * BIAS_SCALE
    kernel, bias = anchor.copy(), intercept
    # Bound the step using sigmoid's maximum slope and the feature norms.
    penalty = 10 / len(y)
    step = 1 / (penalty + 0.25 * (1 + np.mean(np.sum(x * x, axis=1))))
    for _ in range(32):
        logits = np.einsum("ij,j->i", x, kernel) + bias
        error = 1 / (1 + np.exp(-np.clip(logits, -60, 60))) - y
        grad = np.einsum("ij,i->j", x, error) / len(y)
        kernel -= step * (grad + penalty * (kernel - anchor))
        bias -= step * (error.mean() + penalty * (bias - intercept))
    candidate = {
        "model": base["model"],
        "kernel": np.rint(kernel / KERNEL_SCALE).clip(-127, 127).astype(int).tolist(),
        "bias": int(np.clip(round(bias / BIAS_SCALE), -32767, 32767)),
    }

    def loss(head: dict[str, Any]) -> float:
        logits = (
            features[test] @ (np.array(head["kernel"]) * KERNEL_SCALE)
            + head["bias"] * BIAS_SCALE
        )
        scale = 0.3471774756908417
        logits = np.rint(logits / scale).clip(-228, 27) * scale
        return float(np.mean(np.logaddexp(0, logits) - labels[test] * logits))

    if loss(candidate) > loss(previous or base):
        return "rejected", previous
    return "accepted", candidate


@dataclass
class Monitor:
    """One capture and its explicitly authorized local viewers."""

    token: str
    targets: set[str]
    options: dict[str, Any]
    owners: dict[str, str]
    pending: asyncio.TimerHandle | None = None
    ready: bool = False
    sleeping: bool = False
    resuming: bool = False
    learning: bool = False
    alert_id: str | None = None
    ticket: str | None = None
    label: bool = False
    cooldowns: dict[str, float] = field(default_factory=dict)
    hits: dict[str, dict[str, Any]] = field(default_factory=dict)
    timers: dict[str, asyncio.TimerHandle] = field(default_factory=dict)
    unsubscribe: Callable[[], None] | None = None

    def settings(self, profile: str) -> dict[str, Any]:
        """Inherit common routes and timing unless explicitly overridden."""
        return {**self.options, **self.options["profiles"].get(profile, {})}

    def can_train(self, station: str) -> bool:
        """A viewer granted access only for pets cannot label baby audio."""
        return station in self.targets and station in self.settings("baby")["targets"]


class Babyphones:
    """Keep session grants only until a station disconnects."""

    def __init__(self, manager: SessionManager) -> None:
        self.manager = manager
        self.store = Store[dict[str, Any]](
            manager.hass,
            1,
            f"{DOMAIN}.babyphone",
            private=True,
            atomic_writes=True,
            serialize_in_event_loop=False,
        )
        self.lock = asyncio.Lock()
        self.sessions: dict[str, Monitor] = {}
        self.noise: asyncio.TimerHandle | None = None

        self.noise_source: str | None = None
        self.frigate_mode = "off"
        self.frigate_sensor = ""

    async def diagnostics(self) -> dict[str, Any]:
        """Only anonymous counters and validation status leave the store."""
        async with self.lock:
            data = await self.store.async_load() or {}
            rows = data.get("examples", [])
            positives = sum(row["label"] for row in rows)
            return {
                "cry": positives,
                "false_alarm": len(rows) - positives,
                "last_training": data.get("last_training"),
                "result": data.get("result"),
            }

    async def learn(
        self, *, reset: bool = False, examples: list[dict[str, Any]] | None = None
    ) -> None:
        """Serialize service and station writes, including the executor round trip."""
        async with self.lock:
            if reset:
                for session in self.sessions.values():
                    session.alert_id = session.ticket = None
                data: dict[str, Any] = {}
                await self.store.async_save(data)
            else:
                data = await self.store.async_load() or {}
                rows = data.setdefault("examples", [])
                if examples:
                    rows.extend(examples)
                    del rows[:-MAX_EXAMPLES]
                    data["new"] = data.get("new", 0) + len(examples)
                    if data["new"] < AUTO_TRAIN:
                        await self.store.async_save(data)
                        return
                (
                    data["result"],
                    data["weights"],
                ) = await self.manager.hass.async_add_executor_job(
                    _fit, rows, data.get("weights")
                )
                data["last_training"] = time()
                data["new"] = 0
                await self.store.async_save(data)
            for source, session in self.sessions.items():
                if session.learning and session.ready:
                    self._send(
                        session,
                        source,
                        "weights",
                        token=session.token,
                        weights=data.get("weights"),
                        reset=reset,
                        result=data.get("result"),
                    )

    def feedback(
        self, source: str, session: Monitor, label: bool, alert_id: str | None
    ) -> bool:
        """Request one upload from the camera, never from a viewer or phone."""
        if alert_id is not None and session.alert_id != alert_id:
            return False
        if alert_id:
            session.alert_id = None
        session.ticket = uuid4().hex
        session.label = label
        self._send(
            session,
            source,
            "collect",
            token=session.token,
            ticket=session.ticket,
            alert_id=alert_id,
        )
        return True

    async def push_action(self, event: Event) -> None:
        """Accept only a current, single-use action from a configured phone."""
        action = str(event.data.get("action", ""))
        if not action.startswith(PUSH_PREFIX):
            return
        choice, _, key = action[len(PUSH_PREFIX) :].partition("_")
        for source, session in self.sessions.items():
            if session.ready and session.alert_id == key and choice in ("yes", "no"):
                if any(
                    p.user_id
                    and p.user_id == event.context.user_id
                    and p.service in session.settings("baby").get("phones", [])
                    for p in phone_targets(self.manager.hass)
                ):
                    self.feedback(source, session, choice == "yes", key)
                return

    def configure(self, options: dict[str, Any]) -> None:
        """Read the optional Frigate settings on entry setup."""
        self.frigate_sensor = options.get("sensor", "")
        self.frigate_mode = options.get("mode", "off") if self.frigate_sensor else "off"

    def frigate(self, session: Monitor, profile: str) -> tuple[str, str]:
        """The existing entry setting applies only to baby monitoring."""
        opts = session.settings(profile)
        if sensor := opts.get("frigate"):
            return sensor, opts.get("mode", "trigger")
        if profile == "baby" and self.frigate_sensor:
            return self.frigate_sensor, opts.get("mode", self.frigate_mode)
        return "", "off"

    async def frigate_changed(self, event: Event[EventStateChangedData]) -> None:
        """Handle the entry-wide trigger registered at setup."""
        await asyncio.gather(
            *(
                self._edge(event, source, session)
                for source, session in self.sessions.items()
            )
        )

    async def _edge(
        self, event: Event[EventStateChangedData], source: str, session: Monitor
    ) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        if not (session.ready or session.sleeping) or not old or not new:
            return
        if old.state != "off" or new.state != "on":
            return
        hits = [
            profile
            for profile in session.options["detect"]
            if self.frigate(session, profile) == (new.entity_id, "trigger")
        ]
        priority = session.options["priority"]
        winner = next((name for name in priority if name in hits), None)
        await asyncio.gather(
            *(
                self.alert(source, session, "frigate", profile)
                for profile in hits
                if profile not in priority or profile == winner
            )
        )

    def _owns(self, session: Monitor, key: str) -> bool:
        """A different user may register the same ID after disconnect."""
        station = self.manager.get_station(key)
        return bool(
            station
            and not station.is_remote
            and station.user_id
            and station.user_id == session.owners.get(key)
        )

    def _send(self, session: Monitor, station: str, action: str, **data: Any) -> None:
        if not self._owns(session, station):
            return
        self.manager.send_to_station(
            station, {"event_type": "babyphone", "action": action, **data}
        )

    def start(
        self, source: str, options: dict[str, Any], token: str | None = None
    ) -> None:
        """Reserve a session. Only an admin service can set external routes."""
        profiles = options["profiles"]
        custom = profiles.get("custom", {})
        if "custom" in options["detect"] and not custom.get("classes"):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="sound_classes_required"
            )
        targets = {
            key
            for profile in options["detect"]
            for key in profiles.get(profile, {}).get("targets", options["targets"])
        }
        owners = {}
        for key in targets | {source}:
            station = self.manager.get_station(key)
            if (
                not station
                or not station.user_id
                or station.is_remote
                or not station.connection
                or station.subscription_id is None
            ):
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="unknown_station",
                    translation_placeholders={"station_id": key},
                )
            owners[key] = station.user_id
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
        # Only an administrator can grant use of the shared household model.
        session = Monitor(
            token or uuid4().hex,
            targets,
            options,
            owners,
            learning="baby" in options["detect"]
            and (not token or options.get("learning", False)),
        )
        sensors = {
            sensor
            for profile in options["detect"]
            for sensor, mode in [self.frigate(session, profile)]
            if mode == "trigger" and sensor
        }
        if self.frigate_mode == "trigger":
            sensors.discard(self.frigate_sensor)
        if sensors:

            async def changed(event: Event[EventStateChangedData]) -> None:
                await self._edge(event, source, session)

            session.unsubscribe = async_track_state_change_event(
                self.manager.hass, list(sensors), changed
            )
        self.sessions[source] = session
        # Older cards and unanswered browser permission prompts never send ready.
        session.pending = self.manager.hass.loop.call_later(60, self.stop, source)
        if not token:
            self._request_capture(source, session)

    def _request_capture(self, source: str, session: Monitor) -> None:
        """Send only browser settings, never external notification routes."""
        options = session.options
        profiles = options["profiles"]
        self._send(
            session,
            source,
            "start",
            token=session.token,
            detect=options["detect"],
            priority=options["priority"],
            profiles={
                name: {
                    k: v
                    for k, v in config.items()
                    if k in ("duration", "cooldown", "min_score", "classes")
                }
                for name, config in profiles.items()
            },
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
            if session.unsubscribe:
                session.unsubscribe()
            for timer in session.timers.values():
                timer.cancel()
            if session.pending:
                session.pending.cancel()
            for key in session.targets | {source}:
                self._send(session, key, "stop", source=source, token=session.token)
            if not self.sessions and self.noise:
                self.noise.cancel()
                self.noise = None
                self.noise_source = None
            async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)

    def disconnect(self, station: str, *, sleeping: bool = False) -> None:
        """Keep verified grants, but tear down the interrupted media path."""
        session = self.sessions.get(station)
        if session and session.ready:
            session.sleeping = True
            session.ready = False
            session.pending = self.manager.hass.loop.call_later(
                RECONNECT_GRACE, self.stop, station
            )
            for key in session.targets:
                self._send(session, key, "offline", source=station, token=session.token)
            async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)
        elif session and session.sleeping:
            # A second disconnect invalidates ready without extending the deadline.
            session.resuming = False
        elif session:
            self.stop(station)
        for source, session in self.sessions.items():
            if station in session.targets:
                self._send(session, source, "leave", peer=station, token=session.token)

    async def command(self, msg: dict[str, Any], *, admin: bool = False) -> Any:
        """Handle a command from a verified local station."""
        sender, action = msg["station_id"], msg["action"]
        if action == "list":
            return {
                key: s.token
                for key, s in self.sessions.items()
                if s.ready and sender in s.targets and self._owns(s, sender)
            }
        token = msg.get("token")
        if not token:
            return False
        if action == "start":
            if "source" in msg:
                return False
            if any(s.token == token for s in self.sessions.values()):
                return False
            self.start(
                sender,
                {str(k): msg[str(k)] for k in OPTIONS} | {"learning": admin},
                token,
            )
            return True
        source = msg.get("source", sender)
        session = self.sessions.get(source)
        if not session or session.token != token or not self._owns(session, sender):
            return False
        if (
            session.ready
            and session.learning
            and (sender == source or session.can_train(sender))
        ):
            if action == "missed":
                return self.feedback(source, session, True, None)
            if action == "feedback" and msg.get("alert_id") and "label" in msg:
                return self.feedback(source, session, msg["label"], msg["alert_id"])
            if sender == source and action == "weights":
                async with self.lock:
                    return {
                        "weights": (await self.store.async_load() or {}).get("weights")
                    }
            if (
                sender == source
                and action == "examples"
                and session.ticket
                and msg.get("ticket") == session.ticket
            ):
                session.ticket = None
                frames = msg.get("frames", [])
                if not 1 <= len(frames) <= 20 or not all(
                    isinstance(frame, list)
                    and len(frame) == 1024
                    and all(type(v) in (float, int) and 0 <= v <= 5.7 for v in frame)
                    for frame in frames
                ):
                    return False
                stamp = time()
                await self.learn(
                    examples=[
                        {
                            "room": source,
                            "timestamp": stamp,
                            "label": session.label,
                            "embedding": frame,
                        }
                        for frame in frames
                    ]
                )
                return True
        if sender == source:
            if action == "stop":
                self.stop(source)
                return True
            if action == "resume":
                if not session.sleeping or session.resuming:
                    return False
                session.resuming = True
                self._request_capture(sender, session)
                return True
            if action == "ready" and session.pending:
                if session.sleeping and not session.resuming:
                    return False
                session.resuming = False
                session.pending.cancel()
                session.pending = None
                session.ready = True
                if session.sleeping:
                    session.sleeping = False
                    for key in session.targets:
                        self._send(session, key, "online", source=source, token=token)
                async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)
                return True
            if session.ready and action == "noise":
                trigger = msg.get("trigger", "level")
                profile = msg.get("profile", "baby")
                if profile not in session.options["detect"]:
                    return False
                opts = session.settings(profile)
                if trigger == "yamnet":
                    # The card reports non-overlapping hits in the last N+1
                    # seconds and their minimum score. Audio stays local.
                    required = max(2 if profile == "baby" else 1, opts["duration"])
                    threshold = opts.get(
                        "min_score",
                        CRY_THRESHOLDS[opts["cry_sensitivity"]]
                        if profile == "baby"
                        else 0.2,
                    )
                    if not (
                        required <= msg.get("seconds", 0) <= required + 1
                        and threshold <= msg.get("score", 0) <= 1
                    ):
                        return False
                elif profile != "baby":
                    return False
                sensor, mode = self.frigate(session, profile)
                if mode == "confirm" and not self.manager.hass.states.is_state(
                    sensor, "on"
                ):
                    return "unconfirmed"
                await self.alert(
                    source,
                    session,
                    trigger,
                    profile,
                    msg.get("score"),
                    msg.get("seconds"),
                )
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
            if action == "watch" and session.learning and session.can_train(sender):
                self._send(session, sender, "learning", token=token)
        else:
            return False
        if action in ("offer", "answer") and not msg.get("sdp"):
            return False
        if action != "leave" and not self._owns(session, peer):
            return False
        self._send(session, peer, action, peer=sender, token=token, sdp=msg.get("sdp"))
        return True

    def _clear_noise(self) -> None:
        self.noise = None
        self.noise_source = None
        async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)

    def _expire(self, session: Monitor, profile: str) -> None:
        session.hits.pop(profile)
        session.timers.pop(profile)
        async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)

    async def alert(
        self,
        source: str,
        session: Monitor,
        trigger: str,
        profile: str,
        score: float | None = None,
        seconds: int | None = None,
    ) -> None:
        """Refresh sustained sound independently of notification cooldown."""
        now = monotonic()
        if self.sessions.get(source) is not session:
            return
        opts = session.settings(profile)
        hass = self.manager.hass
        if trigger != "level":
            if timer := session.timers.get(profile):
                timer.cancel()
            session.hits[profile] = {
                "source": trigger,
                "score": score,
                "duration": seconds,
            }
            session.timers[profile] = hass.loop.call_later(
                5, self._expire, session, profile
            )
        if now < session.cooldowns.get(profile, 0):
            if trigger != "level":
                async_dispatcher_send(hass, SIGNAL_MONITOR)
            return
        session.cooldowns[profile] = now + opts["cooldown"]
        if self.noise:
            self.noise.cancel()
        self.noise_source = trigger
        self.noise = hass.loop.call_later(5, self._clear_noise)
        async_dispatcher_send(hass, SIGNAL_MONITOR)
        alert_id = None
        if (
            profile == "baby"
            and session.learning
            and session.ready
            and trigger == "yamnet"
        ):
            session.alert_id = alert_id = uuid4().hex
            self._send(
                session,
                source,
                "snapshot",
                token=session.token,
                alert_id=session.alert_id,
            )
        for key in session.targets.intersection(opts["targets"]):
            self._send(
                session,
                key,
                "alert",
                profile=profile,
                alert_id=alert_id,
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
        if profile == "baby" and trigger != "frigate":
            message = strings[f"component.{DOMAIN}.common.babyphone_{trigger}"]
        else:
            origin = "Frigate" if trigger == "frigate" else "YAMNet"
            message = (
                strings[f"component.{DOMAIN}.common.sound_{profile}"] + f" ({origin})"
            )
        payload: dict[str, Any] = {"message": message}
        if alert_id:
            payload["data"] = {
                "actions": [
                    {
                        "action": f"{PUSH_PREFIX}{choice}_{alert_id}",
                        "title": strings[
                            f"component.{DOMAIN}.common.babyphone_{choice}"
                        ],
                    }
                    for choice in ("yes", "no")
                ]
            }
        routes: list[tuple[str, str, dict[str, Any]]] = [
            ("notify", phone, payload) for phone in set(opts.get("phones", []))
        ]
        if watch := opts.get("watch"):
            routes.append(
                (
                    "xplora_watch",
                    "send_message",
                    {"entity_id": [watch], "message": message},
                )
            )
        if opts.get("echo"):
            await async_announce(hass, opts["echo"], message)
        for domain, service, data in routes:
            try:
                async with asyncio.timeout(10):
                    await hass.services.async_call(domain, service, data, blocking=True)
            except Exception as err:  # noqa: BLE001 - independent third-party providers
                _LOGGER.warning("Baby monitor alert failed (%s)", type(err).__name__)
