"""Local baby monitors and feedback. Only browsers handle audio and video."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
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
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations

from .announce import async_announce
from .const import DOMAIN
from .push import phone_targets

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
    pending: asyncio.TimerHandle | None = None
    ready: bool = False
    sleeping: bool = False
    learning: bool = False
    alert_id: str | None = None
    ticket: str | None = None
    label: bool = False
    next_alert: float = 0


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
                    and p.service in session.options.get("phones", [])
                    for p in phone_targets(self.manager.hass)
                ):
                    self.feedback(source, session, choice == "yes", key)
                return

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
        # Only an administrator can grant use of the shared household model.
        session = Monitor(
            token or uuid4().hex,
            targets,
            options,
            learning=not token or options.get("learning", False),
        )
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

    async def command(self, msg: dict[str, Any], *, admin: bool = False) -> Any:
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
            self.start(
                sender,
                {str(k): msg[str(k)] for k in OPTIONS} | {"learning": admin},
                token,
            )
            return True
        source = msg.get("source", sender)
        session = self.sessions.get(source)
        if not session or session.sleeping or session.token != token:
            return False
        if (
            session.ready
            and session.learning
            and (sender == source or sender in session.targets)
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
            if action == "watch" and session.learning:
                self._send(sender, "learning", token=token)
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
        session.alert_id = None
        if session.learning and session.ready and trigger == "yamnet":
            session.alert_id = uuid4().hex
            self._send(
                source, "snapshot", token=session.token, alert_id=session.alert_id
            )
        for key in session.targets:
            self._send(
                key,
                "alert",
                alert_id=session.alert_id,
                source=source,
                token=session.token,
                trigger=trigger,
                live=session.ready,
            )
        if not any(opts.get(k) for k in ("phones", "echo", "watch")):
            return
        alert_id = session.alert_id
        strings = await async_get_translations(
            hass, hass.config.language, "common", [DOMAIN]
        )
        message = strings[f"component.{DOMAIN}.common.babyphone_{trigger}"]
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
            ("notify", phone, payload) for phone in set(opts["phones"])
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
