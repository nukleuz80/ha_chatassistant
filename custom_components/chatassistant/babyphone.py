"""Local baby monitors and feedback. Media stays with browsers or the local app."""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib import import_module
import json
import logging
from math import isclose
from pathlib import Path
from time import monotonic, time
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from aiohttp import web

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components.media_player.const import MediaPlayerEntityFeature
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, HASSIO_USER_NAME
from homeassistant.core import (
    Context,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import slugify

from .announce import async_announce
from .const import CARD_DASHBOARD_PATH, DOMAIN
from .dashboard_setup import async_card_path
from .push import phone_targets
from .runtime_data import get_runtime_data

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection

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
START_OPTIONS: dict[str | vol.Marker, Any] = {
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
# Viewer fields are WebSocket-only. They never configure sender routes.
OPTIONS = {
    **START_OPTIONS,
    vol.Optional("view"): vol.In(["menu", "late"]),
    vol.Optional("video"): cv.boolean,
    vol.Optional("phone"): vol.Match(r"^(?:mobile_app_[a-z0-9_]+)?$"),
    vol.Optional("link"): vol.Match(r"^[0-9a-f]{32}$"),
}
SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required("station_id"): cv.string,
        vol.Required("active"): cv.boolean,
        **START_OPTIONS,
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


# Server sources are not phone stations. Explicit grants work even if the
# receiving browser was offline when the app started.
SERVER_MESSAGE = vol.Any(
    {
        vol.Required("action"): "register",
        vol.Required("sensitivity"): vol.In(CRY_THRESHOLDS),
        vol.Required("duration"): vol.All(int, vol.Range(min=2, max=30)),
        vol.Optional("targets", default=list): vol.All(
            ROUTE_LIMIT,
            [
                vol.Any(
                    {vol.Required("name"): vol.All(str, vol.Strip, vol.Length(1, 128))},
                    {
                        vol.Required("station_id"): vol.All(str, vol.Length(1, 64)),
                        vol.Required("user_id"): vol.Match(r"^[0-9a-f]{32}\Z"),
                    },
                )
            ],
        ),
        vol.Optional("camera"): cv.entity_domain("camera"),
        vol.Optional("phones"): vol.All(
            ROUTE_LIMIT, [vol.Match(r"^mobile_app_[a-z0-9_]+\Z")]
        ),
        vol.Optional("watch"): cv.entity_domain("sensor"),
    },
    {vol.Required("action"): "status", vol.Required("ready"): bool},
    {
        vol.Required("action"): "noise",
        vol.Required("score"): vol.All(float, vol.Range(min=0, max=1)),
        vol.Required("seconds"): vol.All(int, vol.Range(min=2, max=31)),
    },
    {
        vol.Required("action"): "offer",
        vol.Required("peer"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("sdp"): vol.All(str, vol.Length(min=1, max=65536)),
    },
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
class Viewer:
    """A previously connected station, scoped to one monitor and its owners."""

    owner: str
    sleeping: bool = False
    webhook: str | None = None


@dataclass
class Monitor:
    """One capture and its explicitly authorized local viewers."""

    token: str
    targets: set[str]
    options: dict[str, Any]
    owners: dict[str, str]
    remember_receivers: bool = False
    late: set[str] = field(default_factory=set)
    confirmations: dict[str, tuple[str, str]] = field(default_factory=dict)
    viewers: dict[str, Viewer] = field(default_factory=dict)
    link: str = field(default_factory=lambda: uuid4().hex)
    server: ActiveConnection | None = None
    server_source: str = ""
    stream_key: str = ""
    users: set[str] = field(default_factory=set)
    subscription: int = 0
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


@dataclass
class Speaker:
    """One exclusive playback, including any time left after sender loss."""

    monitors: Babyphones
    source: str
    session: Monitor
    entity: str
    original: float
    volume: float
    stop_service: str
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    timer: asyncio.TimerHandle | None = None
    duck_timer: asyncio.TimerHandle | None = None
    unsubscribe: Callable[[], None] | None = None
    applied: float | None = None

    @property
    def hass(self) -> HomeAssistant:
        return self.monitors.manager.hass

    @property
    def active(self) -> bool:
        return self.monitors.speakers.get(self.source) is self

    def owns_volume(self) -> bool:
        """Leave changes made on the device or by another controller alone."""
        state = self.hass.states.get(self.entity)
        level = state.attributes.get("volume_level") if state else None
        return (
            self.applied is not None
            and isinstance(level, (float, int))
            and isclose(level, self.applied, abs_tol=0.0001)
        )

    async def call(self, service: str, **data: Any) -> bool:
        """Keep service calls scoped to the sender, even after disconnect."""
        try:
            async with asyncio.timeout(5):
                await self.hass.services.async_call(
                    "media_player",
                    service,
                    {"entity_id": self.entity, **data},
                    context=Context(user_id=self.session.owners[self.source]),
                    blocking=True,
                )
        except Exception:  # noqa: BLE001 - players may expose URLs in errors
            _LOGGER.warning("Babyphone speaker command failed (%s)", service)
            return False
        return True

    async def set_volume(self, level: float) -> bool:
        # Some players apply a change before reporting a service error.
        previous = self.applied
        self.applied = level
        if not await self.call("volume_set", volume_level=level):
            if not self.owns_volume():
                self.applied = previous
            return False
        return True

    async def start(self, msg: dict[str, Any]) -> bool:
        """Reserve the speaker before the first await and roll back failed starts."""
        self.monitors.speakers[self.source] = self
        self.unsubscribe = self.hass.bus.async_listen(
            EVENT_HOMEASSISTANT_STOP, self._shutdown
        )
        if msg["minutes"]:
            self.timer = self.hass.loop.call_later(msg["minutes"] * 60, self.end)
        async with self.lock:
            playing = requested = False
            try:
                if not await self.set_volume(self.volume):
                    return False
                if self.monitors.sessions.get(self.source) is not self.session:
                    return False
                requested = True
                playing = await self.call(
                    "play_media",
                    media_content_id=msg["media_content_id"],
                    media_content_type=msg.get("media_content_type", "music"),
                )
                return playing
            finally:
                if not playing:
                    await self._finish(requested)

    @staticmethod
    def _ducked(volume: float) -> float:
        # Spotify and other players report whole percentage points.
        return round(volume * 0.2, 2)

    async def adjust(self, volume: float | None) -> bool:
        """The card signals each cry. Restore even if it then disconnects."""
        async with self.lock:
            if (
                not self.active
                or not self.session.ready
                or self.monitors.sessions.get(self.source) is not self.session
            ):
                return False
            if volume is None:
                if not self.owns_volume():
                    return False
                if self.duck_timer:
                    self.duck_timer.cancel()
                elif not await self.set_volume(self._ducked(self.volume)):
                    return False
                self.duck_timer = self.hass.loop.call_later(10, self._restore_duck)
                return True
            if not await self.set_volume(
                self._ducked(volume) if self.duck_timer else volume
            ):
                return False
            self.volume = volume
            return True

    def _restore_duck(self) -> None:
        self.hass.async_create_task(self._unduck(self.duck_timer))

    async def _unduck(self, timer: asyncio.TimerHandle | None) -> None:
        async with self.lock:
            if self.active and self.duck_timer is timer:
                self.duck_timer = None
                if self.owns_volume():
                    await self.set_volume(self.volume)

    def end(self) -> None:
        """Schedule cleanup from a synchronous timer or monitor callback."""
        self.hass.async_create_task(self.stop())

    async def _shutdown(self, event: Event) -> None:
        await self.stop()

    async def stop(self) -> bool:
        async with self.lock:
            if not self.active:
                return False
            success = await self._finish(True)
            if self.monitors.sessions.get(self.source) is self.session:
                self.monitors._send(
                    self.session,
                    self.source,
                    "music_stopped",
                    token=self.session.token,
                    success=success,
                )
            return success

    async def _finish(self, requested: bool) -> bool:
        """Keep the reservation until stop and guarded restoration complete."""
        if self.timer:
            self.timer.cancel()
        if self.duck_timer:
            self.duck_timer.cancel()
        if self.unsubscribe:
            self.unsubscribe()
        try:
            success = not requested or await self.call(self.stop_service)
            if self.owns_volume() and self.original != self.applied:
                success = await self.set_volume(self.original) and success
            return success
        finally:
            del self.monitors.speakers[self.source]


class BabyphoneStreamView(HomeAssistantView):
    """Keep camera credentials out of WebSocket debug logs and request paths."""

    url = "/api/chatassistant/babyphone/stream"
    name = "api:chatassistant:babyphone:stream"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def post(self, request: web.Request) -> web.Response:
        """Only the registered Supervisor session may fetch its camera source."""
        user = request["hass_user"]
        runtime = get_runtime_data(self.hass)
        if not (runtime and user.is_admin and user.system_generated):
            return web.Response(status=403)
        key = await request.read()
        sessions = runtime.session_manager.babyphones.sessions
        for session in sessions.values():
            if (
                session.stream_key
                and session.stream_key.encode() == key
                and session.server
                and session.server.user.id == user.id
            ):
                camera = session.options["camera"]
                if not user.permissions.check_entity(camera, POLICY_READ):
                    return web.Response(status=403)
                if "camera" not in self.hass.config.components:
                    return web.Response(status=503)
                try:
                    from homeassistant.components.camera import async_get_stream_source

                    async with asyncio.timeout(10):
                        url = await async_get_stream_source(self.hass, camera)
                except Exception as err:  # noqa: BLE001 - URLs in camera errors
                    _LOGGER.debug("Camera stream unavailable (%s)", type(err).__name__)
                    return web.Response(status=503)
                if url and sessions.get(session.server_source) is session:
                    return web.Response(text=url, headers={"Cache-Control": "no-store"})
                break
        return web.Response(status=404)


class Babyphones:
    """Keep grants until the sender stops or its reconnect deadline expires."""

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
        # Separate from training data so resetting the model keeps receiver choices.
        self.receivers = Store[dict[str, Any]](
            manager.hass,
            1,
            f"{DOMAIN}.babyphone_receivers",
            private=True,
            atomic_writes=True,
        )
        self._receiver_lock = asyncio.Lock()
        self._accounts: dict[str, str] = {}
        self._choices: dict[str, dict[str, Any]] = {}
        self._menus: dict[str, dict[str, str]] = {}
        self._loaded = False
        self.sessions: dict[str, Monitor] = {}
        self.speakers: dict[str, Speaker] = {}
        self.noise: asyncio.TimerHandle | None = None

        self.noise_source: str | None = None
        self.frigate_mode = "off"
        self.frigate_sensor = ""

    async def _load_receivers(self) -> None:
        """Attach verified local accounts to the persistent quiet directory."""
        async with self._receiver_lock:
            if not self._loaded:
                data = await self.receivers.async_load() or {}
                self._accounts = data.get("accounts", {}) | self._accounts
                self._choices = data.get("choices", {})
                self._loaded = True
            local = self.manager._local_ids()
            known = self.manager.quiet.stations.keys() | local
            accounts = {k: v for k, v in self._accounts.items() if k in known}
            for key in local:
                station = self.manager.get_station(key)
                if station and station.user_id:
                    accounts[key] = station.user_id
            if accounts != self._accounts or self._choices.keys() - known:
                self._accounts = accounts
                self._choices = {k: v for k, v in self._choices.items() if k in known}
                await self._save_receivers()

    async def _save_receivers(self) -> None:
        await self.receivers.async_save(
            {"accounts": self._accounts, "choices": self._choices}
        )

    def _menu(self, source: str, sources: dict[str, str]) -> dict[str, Any]:
        """Only preselect stations still belonging to the original accounts."""
        saved = self._choices.get(source, {})
        if saved.get("owner") != self._accounts.get(source):
            saved = {}
        stations = []
        snapshot: dict[str, str] = {}
        self._menus[source] = snapshot
        known = self.manager.quiet.stations
        for key in sorted(known.keys() | self.manager._local_ids()):
            station = self.manager.get_station(key)
            if key == source or (station and station.is_remote):
                continue
            snapshot[key] = self._accounts.get(key, "")
            stations.append(
                {
                    "station_id": key,
                    "name": station.label if station else known[key]["name"],
                    "online": bool(
                        station
                        and station.connection
                        and station.subscription_id is not None
                    ),
                }
            )

        def selected(keys: list[str]) -> list[str]:
            return [
                k
                for k in keys
                if k in snapshot and snapshot[k] == saved["owners"].get(k)
            ]

        return {
            "sources": sources,
            "stations": stations,
            "targets": selected(saved.get("targets", [])),
            "detect": saved.get("detect", ["baby"]),
            "classes": saved.get("classes", []),
            "profiles": {
                p: selected(ids) for p, ids in saved.get("profiles", {}).items()
            },
        }

    async def _remember(self, source: str, session: Monitor) -> None:
        """Keep local routing preferences separate from tokens and external routes."""
        async with self._receiver_lock:
            if self.sessions.get(source) is not session:
                return
            options = session.options
            profiles = {
                name: config["targets"]
                for name, config in options["profiles"].items()
                if name in options["detect"] and "targets" in config
            }
            targets = options["targets"]
            previous = self._choices.get(source)
            if targets or profiles:
                self._choices[source] = {
                    "owner": session.owners[source],
                    "targets": targets,
                    "profiles": profiles,
                    # Restore active overrides, including custom sound classes.
                    "detect": options["detect"] if profiles else ["baby"],
                    "classes": options["profiles"].get("custom", {}).get("classes", [])
                    if profiles and "custom" in options["detect"]
                    else [],
                    "owners": {
                        k: session.owners.get(k, self._accounts.get(k, ""))
                        for k in set(targets).union(*profiles.values())
                    },
                }
            else:
                self._choices.pop(source, None)
            if self._choices.get(source) != previous:
                await self._save_receivers()

    def _invite(self, source: str, session: Monitor, peer: str) -> None:
        """Older directory entries have no account. Ask before granting access."""
        station = self.manager.get_station(peer)
        if not station or station.is_remote or not station.user_id:
            return
        if session.owners.get(peer):
            self._send(session, peer, "invite", source=source, token=session.token)
            return
        if not station.connection or station.subscription_id is None:
            return
        if peer in session.confirmations:
            return
        ticket = uuid4().hex
        session.confirmations[peer] = (ticket, station.user_id)
        self._send(
            session,
            source,
            "confirm",
            token=session.token,
            peer=peer,
            name=station.label,
            ticket=ticket,
        )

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
                if session.server:
                    self._send(session, source, "weights", weights=data.get("weights"))
                elif session.learning and session.ready:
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

    def _owner(self, session: Monitor, key: str) -> str | None:
        """Check the current station account and camera grant on every delivery."""
        station = self.manager.get_station(key)
        if not station or station.is_remote or not station.user_id:
            return None
        owner = station.user_id
        if session.server:
            if key == session.server_source or not (
                station.connection
                and station.connection.user.id == owner
                and station.subscription_id is not None
            ):
                return None
            if (camera := session.options.get("camera")) and not (
                station.connection.user.permissions.check_entity(camera, POLICY_READ)
            ):
                return None
            if owner in session.users:
                return owner
        return owner if owner == session.owners.get(key) else None

    def _targets(self, session: Monitor) -> set[str]:
        """Include new local stations and sleeping viewers with opted-in push."""
        if not session.users:
            return session.targets
        return (
            session.targets
            | session.viewers.keys()
            | {key for key in self.manager._local_ids() if self._owner(session, key)}
        )

    async def _resolve_users(
        self, targets: list[dict[str, str]]
    ) -> tuple[set[str], list[int]]:
        """Resolve unambiguous HA logins and display names to stable account IDs."""
        names = {
            i: t["name"].casefold() for i, t in enumerate(targets, 1) if "name" in t
        }
        users: set[str] = set()
        skipped: list[int] = []
        if not names:
            return users, skipped
        matches: dict[str, set[str]] = {}
        for user in await self.manager.hass.auth.async_get_users():
            if user.system_generated or not user.is_active:
                continue
            aliases = [user.name] + [
                cred.data.get("username")
                for cred in user.credentials
                if cred.auth_provider_type == "homeassistant"
            ]
            for alias in aliases:
                if isinstance(alias, str):
                    matches.setdefault(alias.strip().casefold(), set()).add(user.id)
        for index, name in names.items():
            ids = matches.get(name)
            if ids and len(ids) == 1:
                users.update(ids)
            else:
                skipped.append(index)
        return users, skipped

    def _send(self, session: Monitor, station: str, action: str, **data: Any) -> None:
        if session.server and station == session.server_source:
            session.server.send_event(session.subscription, {"action": action, **data})
            return
        if not self._owner(session, station):
            return
        self.manager.send_to_station(
            station, {"event_type": "babyphone", "action": action, **data}
        )

    def _phones(self, owner: str) -> dict[str, tuple[str, str]]:
        """Resolve only unambiguous Companion registrations owned by this user."""
        mobile = self.manager.hass.data.get("mobile_app", {})
        targets = getattr(mobile.get("notify"), "registered_targets", {})
        entries = mobile.get("config_entries", {})
        names = {
            key: slugify(f"mobile_app_{name}")
            for key, entry in entries.items()
            if (name := entry.data.get("device_name"))
        }
        services = Counter(names.values())
        devices = Counter(e.data.get("device_id") for e in entries.values())
        return {
            service: (entries[key].data["device_name"], key)
            for key, service in names.items()
            if key
            and targets.get(service) == key
            and entries[key].data.get("user_id") == owner
            and (device := entries[key].data.get("device_id"))
            and devices[device] == services[service] == 1
        }

    def _viewer_status(self, source: str, session: Monitor) -> None:
        self._send(
            session,
            source,
            "viewers",
            token=session.token,
            viewers=[
                {"station": key, "sleeping": viewer.sleeping}
                for key, viewer in session.viewers.items()
            ],
        )

    async def server_command(
        self, connection: ActiveConnection, msg: dict[str, Any]
    ) -> Any:
        """Bind one source to its admin socket, independent of browser IDs."""
        source = "Server · " + msg["name"]
        data = msg["data"]
        action = data["action"]
        session = self.sessions.get(source)
        if action == "register":
            users, skipped = await self._resolve_users(data["targets"])
            explicit = [t for t in data["targets"] if "station_id" in t]
            owners = {t["station_id"]: t["user_id"] for t in explicit}
            if (
                source in self.sessions
                or source in owners
                or self.manager.get_station(source)
                or len(owners) != len(explicit)
            ):
                return False
            options = vol.Schema(START_OPTIONS)(
                {
                    "cry_sensitivity": data["sensitivity"],
                    "duration": data["duration"],
                    "targets": list(owners),
                }
            )
            for key in ("phones", "watch", "camera"):
                if key in data:
                    options[key] = data[key]
            sub = msg["id"]
            registered = Monitor(
                uuid4().hex,
                set(owners),
                options,
                owners,
                server=connection,
                server_source=source,
                users=users,
                subscription=sub,
            )
            self.sessions[source] = registered

            @callback
            def disconnected() -> None:
                # HA iterates the subscriptions dictionary during close.
                if self.sessions.get(source) is registered:
                    registered.unsubscribe = None
                    self.stop(source)

            connection.subscriptions[sub] = disconnected

            def unsubscribe() -> None:
                connection.subscriptions.pop(sub, None)

            registered.unsubscribe = unsubscribe
            async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)
            async with self.lock:
                result = {
                    "weights": (await self.store.async_load() or {}).get("weights")
                }
            if skipped:
                result["skipped_targets"] = skipped
            if (
                "camera" in options
                and connection.user.system_generated
                and connection.user.name == HASSIO_USER_NAME
            ):
                registered.stream_key = uuid4().hex
                result["stream_key"] = registered.stream_key
            return result
        if not session or session.server is not connection:
            return False
        if action == "status":
            if session.ready != data["ready"]:
                session.ready = data["ready"]
                session.sleeping = not session.ready
                for target in self._targets(session):
                    self._send(
                        session,
                        target,
                        "online" if session.ready else "offline",
                        source=source,
                        token=session.token,
                    )
                async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)
            return True
        return await self.command(
            {**data, "station_id": source, "token": session.token, "trigger": "yamnet"},
            server=connection,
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
        late = set()
        snapshot = self._menus.get(source, {}) if token else {}
        for key in targets | {source}:
            station = self.manager.get_station(key)
            online = bool(
                station and station.connection and station.subscription_id is not None
            )
            owner = station.user_id if station else self._accounts.get(key)
            # A registration while the dialog is open must not transfer a grant.
            if (
                (station and (station.is_remote or not owner))
                or (
                    not online
                    and (key == source or key not in self.manager.quiet.stations)
                )
                or (snapshot.get(key) and owner != snapshot[key])
            ):
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="unknown_station",
                    translation_placeholders={"station_id": key},
                )
            owners[key] = snapshot.get(key, owner or "")
            if not online or not owners[key]:
                late.add(key)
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
            remember_receivers=bool(token),
            late=late,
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

    async def music(self, connection: ActiveConnection, msg: dict[str, Any]) -> bool:
        """Only the live sender may start or control its own speaker."""
        source, entity = msg["station_id"], msg["entity_id"]
        session = self.sessions.get(source)
        if (
            not session
            or session.server
            or not session.ready
            or session.token != msg["token"]
            or self._owner(session, source) != connection.user.id
            or not all(
                connection.user.permissions.check_entity(entity, policy)
                for policy in (POLICY_READ, POLICY_CONTROL)
            )
        ):
            return False
        speaker = self.speakers.get(source)
        action = msg["action"]
        if action != "start":
            if (
                not speaker
                or speaker.session is not session
                or speaker.entity != entity
            ):
                return False
            if action == "stop":
                return await speaker.stop()
            if action == "volume" and "volume" not in msg:
                return False
            return await speaker.adjust(msg["volume"] if action == "volume" else None)

        state = self.manager.hass.states.get(entity)
        if (
            speaker
            or any(other.entity == entity for other in self.speakers.values())
            or "volume" not in msg
            or not msg.get("media_content_id")
            or not state
            or state.state in ("off", "unknown", "unavailable")
        ):
            return False
        level = state.attributes.get("volume_level")
        features = state.attributes.get("supported_features", 0)
        if (
            not isinstance(features, int)
            or not isinstance(level, (float, int))
            or not 0 <= level <= 1
        ):
            return False
        if features & MediaPlayerEntityFeature.STOP:
            service = "media_stop"
        elif features & MediaPlayerEntityFeature.PAUSE:
            service = "media_pause"
        else:
            return False
        speaker = Speaker(self, source, session, entity, level, msg["volume"], service)
        return await speaker.start(msg)

    async def stop_music(self) -> None:
        """Drain in-flight commands and detached timers before entry unload."""
        await asyncio.gather(*(speaker.stop() for speaker in self.speakers.values()))

    def stop(self, source: str, expired: bool = False) -> None:
        """Revoke grants and close both ends, including pending captures."""
        if session := self.sessions.pop(source, None):
            speaker = self.speakers.get(source)
            if (
                speaker
                and speaker.session is session
                and not (expired and speaker.timer)
            ):
                speaker.end()
            if session.unsubscribe:
                session.unsubscribe()
            for timer in session.timers.values():
                timer.cancel()
            if session.pending:
                session.pending.cancel()
            for key in self._targets(session) | {source}:
                self._send(session, key, "stop", source=source, token=session.token)
            if not self.sessions and self.noise:
                self.noise.cancel()
                self.noise = None
                self.noise_source = None
            async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)

    def disconnect(self, station: str, *, sleeping: bool = False) -> None:
        """Keep verified grants, but tear down the interrupted media path."""
        self._menus.pop(station, None)
        current = self.manager.get_station(station)
        if current and not current.is_remote and current.user_id:
            self._accounts[station] = current.user_id
        session = self.sessions.get(station)
        if session and session.server:
            session = None
        if session and session.ready:
            session.sleeping = True
            session.ready = False
            # The sender panel is gone. Issue fresh tickets when it resumes.
            session.confirmations.clear()
            session.pending = self.manager.hass.loop.call_later(
                RECONNECT_GRACE, self.stop, station, True
            )
            for connected in session.viewers.values():
                connected.sleeping = True
            for key in session.targets:
                self._send(session, key, "offline", source=station, token=session.token)
            async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)
        elif session and session.sleeping:
            # A second disconnect invalidates ready without extending the deadline.
            session.resuming = False
        elif session:
            self.stop(station)
        for source, session in self.sessions.items():
            if pending := session.confirmations.pop(station, None):
                self._send(
                    session,
                    source,
                    "cancel_confirm",
                    peer=station,
                    token=session.token,
                    ticket=pending[0],
                )
            if (viewer := session.viewers.get(station)) and not viewer.sleeping:
                viewer.sleeping = True
                self._send(session, source, "leave", peer=station, token=session.token)
                self._viewer_status(source, session)

    def _watch(
        self,
        session: Monitor,
        source: str,
        sender: str,
        owner: str,
        msg: dict[str, Any],
    ) -> bool | str | dict[str, Any]:
        """Resume only remembered viewers. A sleeping sender retains its deadline."""
        viewer = session.viewers.get(sender)
        if viewer and viewer.owner != owner:
            del session.viewers[sender]
            viewer = None
        token = session.token
        if msg["action"] == "resume":
            if not viewer:
                return False
            if session.sleeping:
                return "offline"
        if not session.ready:
            return False
        phones = self._phones(owner)
        if "phone" in msg:
            phone = msg["phone"]
            if not viewer or (phone and phone not in phones):
                return False
            viewer.webhook = phones[phone][1] if phone else None
            return True
        if not session.server and not self._owner(session, source):
            return False
        session.late.discard(sender)
        viewer = session.viewers.setdefault(sender, Viewer(owner))
        viewer.sleeping = False
        self._viewer_status(source, session)
        if session.learning and session.can_train(sender):
            self._send(session, sender, "learning", token=token)
        self._send(
            session,
            source,
            "watch",
            peer=sender,
            token=token,
            video=msg.get("video", True),
        )
        if "video" not in msg:
            return True
        return {
            "phones": [
                {"service": service, "name": name, "selected": key == viewer.webhook}
                for service, (name, key) in phones.items()
            ]
        }

    async def command(
        self,
        msg: dict[str, Any],
        *,
        admin: bool = False,
        server: ActiveConnection | None = None,
    ) -> Any:
        """Handle a command from a verified local station."""
        sender, action = msg["station_id"], msg["action"]
        view = msg.get("view")
        if action == "start" or (action == "list" and view):
            station = self.manager.get_station(sender)
            await self._load_receivers()
            if not station or self.manager.get_station(sender) is not station:
                return False
        if action == "list":
            if view == "late":
                for key, monitor in self.sessions.items():
                    if (
                        monitor.ready
                        and sender in monitor.late
                        and not monitor.owners.get(sender)
                    ):
                        self._invite(key, monitor, sender)
            link = msg.get("link")
            sources = {
                key: s.token
                for key, s in self.sessions.items()
                if (s.server or sender in s.targets)
                and (view != "late" or sender in s.late)
                and (owner := self._owner(s, sender))
                and (
                    (not link and s.ready)
                    or (
                        link == s.link
                        and sender in s.viewers
                        and s.viewers[sender].owner == owner
                    )
                )
            }
            return self._menu(sender, sources) if view == "menu" else sources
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
                {str(k): msg[str(k)] for k in START_OPTIONS} | {"learning": admin},
                token,
            )
            started = self.sessions[sender]
            self._menus.pop(sender, None)
            await self._remember(sender, started)
            return self.sessions.get(sender) is started
        source = msg.get("source", sender)
        session = self.sessions.get(source)
        if not session or session.token != token:
            return False
        if sender == source and session.server:
            if session.server is not server:
                return False
        elif not (owner := self._owner(session, sender)):
            return False
        elif sender != source and action in ("watch", "resume"):
            return self._watch(session, source, sender, owner, msg)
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
            peer = msg.get("peer", "")
            if action == "watch" and peer in session.confirmations:
                station = self.manager.get_station(peer)
                if (
                    not station
                    or station.is_remote
                    or session.confirmations[peer]
                    != (msg.get("ticket"), station.user_id)
                ):
                    return False
                _, session.owners[peer] = session.confirmations.pop(peer)
                self._invite(source, session, peer)
                if session.remember_receivers:
                    await self._remember(source, session)
                return True
            if action == "leave" and peer in session.viewers:
                self._send(session, peer, "stop", source=source, token=token)
                del session.viewers[peer]
                session.targets.remove(peer)
                del session.owners[peer]
                self._viewer_status(source, session)
                if session.remember_receivers:
                    for config in [
                        session.options,
                        *session.options["profiles"].values(),
                    ]:
                        if "targets" in config:
                            config["targets"] = [
                                k for k in config["targets"] if k != peer
                            ]
                    await self._remember(source, session)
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
                for key in session.late:
                    self._invite(source, session, key)
                resumed = session.sleeping
                if resumed:
                    session.sleeping = False
                    self._viewer_status(source, session)
                    for key in session.targets:
                        self._send(session, key, "online", source=source, token=token)
                async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)
                if resumed:
                    speaker = self.speakers.get(source)
                    return {
                        "speaker": speaker.entity
                        if speaker and speaker.session is session
                        else None
                    }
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
            viewer = session.viewers.get(peer)
            if not session.ready or not viewer or viewer.sleeping or action != "offer":
                return False
        else:  # Viewer commands are bound to the current account.
            peer = source
            viewer = session.viewers.get(sender)
            if not session.ready:
                return False
            if not viewer or viewer.sleeping or action not in ("answer", "leave"):
                return False
            if action == "leave":
                viewer.sleeping = True
                self._viewer_status(source, session)
        if action in ("offer", "answer") and not msg.get("sdp"):
            return False
        if (
            action != "leave"
            and not (session.server and peer == source)
            and not self._owner(session, peer)
        ):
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
        recipients = (
            self._targets(session)
            if session.server
            else session.targets.intersection(opts["targets"])
        )
        for key in recipients:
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
        viewers = [
            key
            for key in recipients
            if key in session.viewers and session.viewers[key].webhook
        ]
        if not viewers and not any(opts.get(k) for k in ("phones", "echo", "watch")):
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
        # A link selects a session, never a station or a bearer credential.
        phones = set(opts.get("phones", []))
        data: dict[str, Any] = {}
        if phones or viewers:
            path = await async_card_path(hass) or CARD_DASHBOARD_PATH
            link = f"{path}?ca_babyphone={session.link}"
            data = {"url": link, "clickAction": link}
        sent: set[str] = set()
        for key in viewers:
            if self.sessions.get(source) is not session:
                return
            viewer = session.viewers.get(key)
            if not viewer or not viewer.webhook or viewer.webhook in sent:
                continue
            # Recheck ownership after awaits. Never fall back to another phone.
            own = self._phones(viewer.owner)
            if not any(
                service not in phones and webhook == viewer.webhook
                for service, (_, webhook) in own.items()
            ):
                continue
            sent.add(viewer.webhook)
            try:
                async with asyncio.timeout(10):
                    await hass.data["mobile_app"]["notify"].async_send_message(
                        message, target=[viewer.webhook], data=data
                    )
            except Exception as err:  # noqa: BLE001 - independent phone providers
                _LOGGER.warning("Baby monitor push failed (%s)", type(err).__name__)
        if alert_id:
            data = {
                **data,
                "actions": [
                    {
                        "action": f"{PUSH_PREFIX}{choice}_{alert_id}",
                        "title": strings[
                            f"component.{DOMAIN}.common.babyphone_{choice}"
                        ],
                    }
                    for choice in ("yes", "no")
                ],
            }
        routes: list[tuple[str, str, dict[str, Any]]] = [
            ("notify", phone, {"message": message, "data": data}) for phone in phones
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
