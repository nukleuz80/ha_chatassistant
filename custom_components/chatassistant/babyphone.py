"""Local baby monitors and feedback. Media stays with browsers or the local app."""

from __future__ import annotations

from array import array
import asyncio
from collections import Counter, deque
from collections.abc import Callable, Coroutine
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from hashlib import sha256
from importlib import import_module
import json
import logging
from math import inf, isclose
from pathlib import Path
import re
from time import monotonic, time
from typing import TYPE_CHECKING, Any, NotRequired, TypedDict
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
    CoreState,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util, slugify

from .access import BABYPHONE
from .announce import async_announce
from .babyphone_review import (
    INCIDENT_GAP,
    MAX_INCIDENTS,
    RATED,
    Incident,
    fit_dog,
    valid_frames,
)
from .const import CARD_DASHBOARD_PATH, DOMAIN
from .dashboard_setup import async_card_path
from .family_alerts import critical_push_data
from .message_stats import BabyphoneStats, MonitorUsage
from .night_shift import NightShift
from .nursery import ROOM, Nursery, Room
from .privacy import redact_sensitive_text
from .push import phone_targets
from .runtime_data import get_runtime_data

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection

    from .session_manager import SessionManager

_LOGGER = logging.getLogger(__name__)
# Talking to the nursery pauses the noise detection for exactly this long.
TALK_SECONDS = 60
TALK_QUIET = 2
TALK_REST = 5
# The last minute of the sleep timer on a speaker
FADE_SECONDS = 60
FADE_STEP = 5
# Order of the results: whole playlists and stations suit sleeping best.
MUSIC_TYPES = {
    "playlist": "playlists",
    "radio": "radio",
    "album": "albums",
    "track": "tracks",
}
RECONNECT_GRACE = 120
OUTAGE_DELAY = 30
# After a restart a card may wait a full minute before it registers again.
RESTART_GRACE = 300
RESTART_OUTAGE = 90
# An outage warning whose sending failed is repeated with a growing pause.
WARNING_RETRY = 30
WARNING_RETRY_MAX = 960
# A viewer that lost its live view gets this long to come back by itself.
LISTEN_GRACE = 60
RESTART_LISTEN_GRACE = 120
# How long the same tab may continue a monitor that was given up.
LAPSED_KEEP = 12 * 3600
RESTORE_TIMEOUT = 30
# An unreadable store is read again by itself, with a growing pause.
READ_RETRY = 10
READ_RETRY_MAX = 160
BATTERY_LOW = 20
# Rearm above the limit, and only after the charger stayed connected for a while.
BATTERY_REARM = 25
CHARGER_SETTLE = 300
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
    vol.Optional("listener_warning", default=True): cv.boolean,
}
MUSIC_INTEGER = vol.truth(lambda value: type(value) is int)
MUSIC_VOLUME = vol.All(MUSIC_INTEGER, vol.Range(min=0, max=100))
MUSIC_SOUND = vol.All(str, vol.Length(min=1, max=255), vol.Match(r"^[\w.-][\w .-]*\Z"))
MUSIC_SCENE = vol.All(str, vol.Match(r"^[a-z]{1,32}\Z"))
MUSIC_TEXT = vol.All(str, vol.Length(max=200))
MUSIC_MINUTES = vol.All(MUSIC_INTEGER, vol.In([0, 15, 30, 60]))
# "On" must never be silent: a critical alert ignores the ring switch.
CRITICAL_VOLUME = vol.All(
    vol.truth(lambda value: type(value) in (float, int)),
    vol.Range(min=0.3, max=1.0),
    vol.Coerce(float),
)
MEDIA_ADDRESS = re.compile(r"[/\\]|\b[a-z][a-z0-9+.-]*:\S", re.IGNORECASE)
MUSIC_STATE = {
    vol.Required("playing"): bool,
    vol.Required("sound"): MUSIC_SOUND,
    vol.Required("title"): MUSIC_TEXT,
    vol.Required("volume"): MUSIC_VOLUME,
    vol.Required("volume_min"): MUSIC_VOLUME,
    vol.Required("volume_max"): MUSIC_VOLUME,
    vol.Required("remaining"): vol.All(MUSIC_INTEGER, vol.Range(min=0, max=3600)),
    vol.Required("error"): MUSIC_TEXT,
    vol.Optional("minutes"): MUSIC_MINUTES,
    vol.Optional("skip"): bool,
    vol.Optional("scene"): MUSIC_SCENE,
    vol.Optional("own_scene"): bool,
    vol.Optional("filter"): bool,
    vol.Optional("sources"): vol.All([MUSIC_SOUND], vol.Length(max=32), vol.Unique()),
}
BATTERY = {
    vol.Required("level"): vol.All(MUSIC_INTEGER, vol.Range(min=0, max=100)),
    vol.Required("charging"): vol.Any(bool, None),
}
# WebSocket-only flags never configure external sender routes.
OPTIONS = {
    **START_OPTIONS,
    vol.Optional("command"): vol.In(
        [
            "play",
            "stop",
            "next",
            "previous",
            "volume",
            "source",
            "timer",
            "scene",
            "filter",
        ]
    ),
    vol.Optional("volume"): MUSIC_VOLUME,
    vol.Optional("sound"): MUSIC_SOUND,
    vol.Optional("minutes"): MUSIC_MINUTES,
    vol.Optional("scene"): MUSIC_SCENE,
    vol.Optional("state"): MUSIC_STATE,
    vol.Optional("battery"): vol.Any(BATTERY, None),
    vol.Optional("room"): ROOM,
    vol.Optional("on"): bool,
    vol.Optional("failed"): bool,
    vol.Optional("paused"): bool,
    vol.Optional("probe"): bool,
    vol.Optional("urgent"): bool,
    vol.Optional("own_devices"): bool,
    vol.Optional("ids"): vol.All(
        [vol.Match(r"^[0-9a-f]{32}\Z")], vol.Length(min=1, max=MAX_INCIDENTS)
    ),
    vol.Optional("view"): vol.In(["menu", "late", "settings"]),
    vol.Optional("video"): cv.boolean,
    vol.Optional("phone"): vol.Match(r"^(?:mobile_app_[a-z0-9_]+)?$"),
    vol.Optional("push_actions"): bool,
    vol.Optional("quieter"): bool,
    vol.Optional("critical"): vol.Any(None, bool),
    vol.Optional("critical_volume"): CRITICAL_VOLUME,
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


# Delivery only. Ended sessions never regain a token or a live view.
ALARM_ROUTES = vol.Schema(
    {
        vol.Required("owners"): {str: str},
        vol.Required("users"): [str],
        vol.Required("server_owner"): str,
        vol.Required("options"): {
            **EXTERNAL,
            vol.Optional("camera"): cv.entity_domain("camera"),
            vol.Required("targets"): [str],
        },
    }
)


RECOVERY_SESSION = vol.Schema(
    {
        vol.Required("token"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("targets"): [str],
        vol.Required("options"): vol.Any(
            SERVICE_SCHEMA,
            {
                **START_OPTIONS,
                **EXTERNAL,
                vol.Optional("camera"): cv.entity_domain("camera"),
                vol.Optional("learning"): bool,
            },
        ),
        vol.Required("owners"): {str: str},
        vol.Required("remember_receivers"): bool,
        vol.Required("late"): [str],
        vol.Required("viewers"): {str: str},
        vol.Required("server_owner"): str,
        vol.Required("users"): [str],
        vol.Required("warned"): bool,
        vol.Optional("started", default=True): bool,
        vol.Optional("expires"): vol.Any(int, float),
        vol.Optional("battery_warned", default=list): [vol.In(["unplugged", "low"])],
        vol.Optional("climate_warned", default=list): [vol.In(["hot", "cold", "dry"])],
        vol.Optional("listening", default=list): [str],
        vol.Optional("unheard", default=list): [str],
        vol.Optional("removed", default=list): [str],
        # A push that is still on the phone opens the monitor after a restart too.
        vol.Optional("link"): vol.Match(r"^[0-9a-f]{32}\Z"),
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
    {vol.Required("action"): "stop"},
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
# Buttons on the push to an account's own phone. Each alert gets a new id.
BUTTON_PREFIX = "CA_BABY_"
QUIETER_STEP = 15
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
    talk: bool = False  # its browser can send sound
    voice: bool = False  # the current connection has a way back
    music_times: deque[float] = field(default_factory=lambda: deque(maxlen=12))
    # It wants to listen: only its own goodbye ends this, not a lost connection.
    listening: bool = False
    # Sound can arrive. Older cards never confirm it, for them the grant counts.
    media: bool = True
    missing: asyncio.TimerHandle | None = None

    @property
    def hears(self) -> bool:
        """A reconnect that only reaches Home Assistant is not enough."""
        return self.media and not self.sleeping

    def cancel(self) -> None:
        """It is back, or nothing is there to listen to."""
        if self.missing:
            self.missing.cancel()
            self.missing = None


@dataclass
class Notice:
    """Battery or climate reasons that still have to reach a phone."""

    state: str
    reasons: set[str] = field(default_factory=set)
    values: dict[str, str | int] = field(default_factory=dict)
    sending: bool = False
    timer: asyncio.TimerHandle | None = None
    retry: int = WARNING_RETRY
    # Reasons whose cause ended while a push was on its way.
    rearmed: set[str] = field(default_factory=set)
    # The reasons of the message on its way, taken just before sending.
    sent: set[str] = field(default_factory=set)
    # Nobody to tell yet: the next reading tries again.
    nobody: bool = False

    def cancel(self) -> None:
        """Nothing is left to report. A push in flight learns it from this."""
        self.reasons = set()
        if self.timer:
            self.timer.cancel()
            self.timer = None


class PhoneChoice(TypedDict):
    """The selected registration for an account and sender."""

    sender: str
    device: str
    actions: NotRequired[bool]


class CriticalChoice(TypedDict):
    """A missing entry follows the administrator's setting."""

    on: bool
    volume: NotRequired[float]


@dataclass
class Button:
    """The music button on the newest crying alert, good for one press."""

    choice: str
    key: str = field(default_factory=lambda: uuid4().hex)
    owners: dict[str, PhoneChoice] = field(default_factory=dict, repr=False)
    pending: dict[str, set[asyncio.Event]] = field(default_factory=dict, repr=False)


@dataclass
class Monitor:
    """One capture and its explicitly authorized local viewers."""

    token: str = field(repr=False)
    targets: set[str]
    options: dict[str, Any]
    owners: dict[str, str]
    usage: MonitorUsage
    remember_receivers: bool = False
    late: set[str] = field(default_factory=set)
    # Disconnected by the sender: a link in a push does not bring them back.
    removed: set[str] = field(default_factory=set)
    confirmations: dict[str, tuple[str, str]] = field(default_factory=dict)
    viewers: dict[str, Viewer] = field(default_factory=dict)
    music_state: dict[str, Any] | None = field(default=None, repr=False)
    music_at: float = 0
    quieter: bool = False
    link: str = field(default_factory=lambda: uuid4().hex)
    server: ActiveConnection | None = None
    server_source: str = ""
    server_owner: str = ""
    outage: asyncio.TimerHandle | None = None
    # Only a warning handed to a recipient counts as sent, and only then an all-clear follows.
    warned: bool = False
    warning: bool = False
    down: bool = False
    warning_retry: int = WARNING_RETRY
    # Set once the reconnect deadline has passed, kept until the sender is back.
    expires: float | None = None
    battery: dict[str, Any] | None = None
    # Like the outage, a reason only counts here once it was sent.
    battery_warned: set[str] = field(default_factory=set)
    room: Room | None = field(default=None, repr=False)
    climate_warned: set[str] = field(default_factory=set)
    notices: dict[str, Notice] = field(default_factory=dict)
    # Accounts told on their phone that their device no longer listens.
    unheard: set[str] = field(default_factory=set)
    informing: set[str] = field(default_factory=set)
    # Nobody listens, and a lost viewer could not be told.
    alone: bool = False
    restored: bool = False
    weak_charger: bool = False
    plugged_at: float | None = None
    notifications: asyncio.Lock = field(default_factory=asyncio.Lock)
    stream_key: str = field(default="", repr=False)
    users: set[str] = field(default_factory=set)
    subscription: int = 0
    pending: asyncio.TimerHandle | None = None
    ready: bool = False
    paused: bool = False
    sleeping: bool = False
    resuming: bool = False
    learning: bool = False
    button: Button | None = field(default=None, repr=False)
    # Alarms without a rating, and per sound the one that still goes on.
    incidents: dict[str, Incident] = field(default_factory=dict, repr=False)
    ongoing: dict[str, Incident] = field(default_factory=dict, repr=False)
    ticket: str | None = None
    label: bool = False
    cooldowns: dict[str, float] = field(default_factory=dict)
    hits: dict[str, dict[str, Any]] = field(default_factory=dict)
    talker: str | None = None
    talk_timer: asyncio.TimerHandle | None = None
    talk_rest: float = 0
    timers: dict[str, asyncio.TimerHandle] = field(default_factory=dict)
    unsubscribe: Callable[[], None] | None = None

    def current_music(self) -> dict[str, Any] | None:
        """The sender only reports changes, so count its timer down here."""
        if not self.music_state:
            return None
        left = self.music_state["remaining"] - int(monotonic() - self.music_at)
        return {**self.music_state, "remaining": max(0, left)}

    def battery_issue(self) -> dict[str, Any] | None:
        """Unknown readings and a charging device are no reason for a notice."""
        if not self.battery:
            return None
        level, charging = self.battery["level"], self.battery["charging"]
        low = level < BATTERY_LOW and (not charging or self.weak_charger)
        return {"level": level, "low": low} if low or charging is False else None

    def reported(self, key: str) -> tuple[str, set[str]]:
        """The sent reasons a notice belongs to, and their saved name."""
        if key == "battery":
            return "battery_warned", self.battery_warned
        return "climate_warned", self.climate_warned

    def rearm(self, key: str, reason: str) -> None:
        """The cause ended: the next one is a new warning, even if a late
        delivery of the old one is still on its way."""
        self.reported(key)[1].discard(reason)
        if notice := self.notices.get(key):
            notice.rearmed.add(reason)

    def sender_account(self, source: str) -> str:
        """Bind saved phone choices to both the source and its account."""
        return self.server_owner or self.owners[source]

    def settings(self, profile: str) -> dict[str, Any]:
        """Inherit common routes and timing unless explicitly overridden."""
        return {**self.options, **self.options["profiles"].get(profile, {})}

    def chosen(self) -> set[str]:
        """Devices picked for an alarm, without those that may only look in."""
        return self.targets.intersection(
            key
            for profile in self.options["detect"]
            for key in self.settings(profile)["targets"]
        )

    def can_train(self, station: str, profile: str = "baby") -> bool:
        """An account that only gets alarms for pets cannot label baby audio."""
        if profile not in self.options["detect"] or station not in self.targets:
            return False
        picked = self.targets.intersection(self.settings(profile)["targets"])
        owner = self.owners.get(station)
        return station in picked or any(self.owners.get(k) == owner for k in picked)


def music_assistant_entry(hass: HomeAssistant, entity_id: str) -> str | None:
    """The config entry behind a Music Assistant player, None for others."""
    entry = er.async_get(hass).async_get(entity_id)
    if entry and entry.platform == "music_assistant":
        return entry.config_entry_id
    return None


def _items(result: Any, key: str) -> list[dict[str, Any]]:
    items = result.get(key) if isinstance(result, dict) else None
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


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
    fader: asyncio.TimerHandle | None = None
    trail: list[float] = field(default_factory=list)
    shuffled: bool | None = None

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
            # While fading, a slow player may still report an earlier step.
            and any(
                isclose(level, own, abs_tol=0.0001)
                for own in (self.applied, *self.trail)
            )
        )

    async def call(self, service: str, **data: Any) -> bool:
        """Keep service calls scoped to the sender, even after disconnect."""
        try:
            # Looking up a playlist online takes longer than a volume change.
            async with asyncio.timeout(20 if service == "play_media" else 5):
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

    def set_timer(self, minutes: int) -> bool:
        """Restart the sleep timer without touching playback. Zero turns it off."""
        if not self.active:
            return False
        if self.timer:
            self.timer.cancel()
        self.timer = (
            self.hass.loop.call_later(minutes * 60, self.end) if minutes else None
        )
        # A longer timer also takes back a fade that has already begun.
        self._plan_fade(now=bool(self.trail))
        return True

    @property
    def remaining(self) -> float:
        return self.timer.when() - self.hass.loop.time() if self.timer else inf

    def _plan_fade(self, now: bool = False) -> None:
        if self.fader:
            self.fader.cancel()
            self.fader = None
        if self.timer or now:
            delay = 0 if now else max(FADE_STEP, self.remaining - FADE_SECONDS)
            self.fader = self.hass.loop.call_later(delay, self._start_fade)

    def _start_fade(self) -> None:
        self.hass.async_create_task(self._fade())

    async def _fade(self) -> None:
        """Lower the volume step by step in the last minute of the timer."""
        async with self.lock:
            if not self.active or not self.owns_volume():
                return
            level = self._level(self.volume)
            if level != self.applied:
                if self.applied is not None:
                    self.trail.append(self.applied)
                await self.set_volume(level)
            if self.remaining > FADE_SECONDS:
                self.trail.clear()
            self._plan_fade()

    def _level(self, volume: float, ducked: bool | None = None) -> float:
        """The volume to set now, lowered for crying, talking and the end."""
        lowest = min(0.01, volume)
        if self.duck_timer if ducked is None else ducked:
            volume *= 0.2
        elif self.remaining >= FADE_SECONDS:
            return volume
        # Spotify and other players report whole percentage points.
        fade = min(1.0, max(0.0, self.remaining / FADE_SECONDS))
        return max(lowest, round(volume * fade, 2))

    async def start(self, msg: dict[str, Any]) -> bool:
        """Reserve the speaker before the first await and roll back failed starts."""
        self.monitors.speakers[self.source] = self
        self.unsubscribe = self.hass.bus.async_listen(
            EVENT_HOMEASSISTANT_STOP, self._shutdown
        )
        self.set_timer(msg["minutes"])
        async with self.lock:
            playing = requested = False
            try:
                if not await self.set_volume(self.volume):
                    return False
                if self.monitors.sessions.get(self.source) is not self.session:
                    return False
                extra: dict[str, Any] = {}
                if music_assistant_entry(self.hass, self.entity):
                    if "shuffle" in msg:
                        await self._shuffle(msg["shuffle"])
                    extra["enqueue"] = "replace"
                    if msg.get("similar"):
                        extra["extra"] = {"radio_mode": True}
                requested = True
                playing = await self.call(
                    "play_media",
                    media_content_id=msg["media_content_id"],
                    media_content_type=msg.get("media_content_type", "music"),
                    **extra,
                )
                return playing
            finally:
                if not playing:
                    await self._finish(requested)

    async def _shuffle(self, shuffle: bool) -> None:
        """Shuffle before playing, so that the first track is random too."""
        state = self.hass.states.get(self.entity)
        before = state.attributes.get("shuffle") if state else None
        if (
            isinstance(before, bool)
            and before != shuffle
            and await self.call("shuffle_set", shuffle=shuffle)
        ):
            self.shuffled = before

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
                elif not await self.set_volume(self._level(self.volume, True)):
                    return False
                delay = 10.0
                if talk := self.session.talk_timer:
                    delay = max(delay, talk.when() - self.hass.loop.time() + 1)
                self.duck_timer = self.hass.loop.call_later(delay, self._restore_duck)
                return True
            if not await self.set_volume(self._level(volume)):
                return False
            self.volume = volume
            return True

    async def quieter(self) -> None:
        """Step down from the live speaker level under the playback lock."""
        async with self.lock:
            session = self.session
            music = session.music_state
            station = self.monitors.manager.get_station(self.source)
            if (
                not self.active
                or self.monitors.sessions.get(self.source) is not session
                or not session.ready
                or not music
                or not music["playing"]
                or music["sound"] != "speaker"
                or not self.monitors._owner(session, self.source, connected=True)
                or not station
                or not station.connection
                or not all(
                    station.connection.user.permissions.check_entity(
                        self.entity, policy
                    )
                    for policy in (POLICY_READ, POLICY_CONTROL)
                )
            ):
                return
            state = self.hass.states.get(self.entity)
            level = state.attributes.get("volume_level") if state else None
            if (
                not state
                or state.state in ("off", "unknown", "unavailable")
                or not isinstance(level, (float, int))
                or not 0 <= level <= 1
            ):
                return
            # Our own duck and fade are temporary. A physical volume change
            # instead sets a new ceiling, including when the duck ends.
            base = min(round(self.volume * 100), music["volume"])
            manual = not self.owns_volume()
            if manual:
                base = min(base, round(level * 100))
            volume = max(music["volume_min"], base - QUIETER_STEP)
            target = self._level(volume / 100)
            if volume >= base or target > level or not await self.set_volume(target):
                return
            if manual:
                # Stopping playback must not undo the physical adjustment either.
                self.original = level
            self.volume = volume / 100
            # Mirror the result without sending another volume_set from the card.
            self.monitors.send(
                session,
                self.source,
                "music_command",
                token=session.token,
                command="speaker_volume",
                volume=volume,
            )

    async def relax(self) -> None:
        """Nobody talks any more: do not wait for the timer."""
        async with self.lock:
            timer = self.duck_timer
            if timer:
                timer.cancel()
        await self._unduck(timer)

    def _restore_duck(self) -> None:
        self.hass.async_create_task(self._unduck(self.duck_timer))

    async def _unduck(self, timer: asyncio.TimerHandle | None) -> None:
        async with self.lock:
            if self.active and self.duck_timer is timer:
                self.duck_timer = None
                if self.owns_volume():
                    await self.set_volume(self._level(self.volume))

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
                self.monitors.send(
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
        if self.fader:
            self.fader.cancel()
        if self.duck_timer:
            self.duck_timer.cancel()
        if self.unsubscribe:
            self.unsubscribe()
        try:
            success = not requested or await self.call(self.stop_service)
            if self.owns_volume() and self.original != self.applied:
                success = await self.set_volume(self.original) and success
            if self.shuffled is not None:
                await self.call("shuffle_set", shuffle=self.shuffled)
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
        self.stats = BabyphoneStats(manager.hass)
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
        self._phone_choices: dict[str, dict[str, PhoneChoice]] = {}
        self.urgent = True
        self._critical: dict[str, CriticalChoice] = {}
        # Running monitors show up on every device of their accounts.
        self.own_devices = True
        self._menus: dict[str, dict[str, str]] = {}
        self._loaded = False
        self.sessions: dict[str, Monitor] = {}
        self._restoring: asyncio.Task[None] | None = None
        self._pushes: set[asyncio.Task[None]] = set()
        # The last saved sessions and lamps, for pushes that outlive the entry.
        self._saved: tuple[dict[str, dict[str, object]], dict[str, dict[str, Any]]] = (
            {},
            {},
        )
        self._restored = asyncio.Event()
        self._restored.set()
        # The saved sessions could not be read: nothing may overwrite them.
        self._unread = False
        self._reading = asyncio.Lock()
        self._reread: asyncio.TimerHandle | None = None
        self._read_pause = READ_RETRY
        # Counts unloads: a read that began before one belongs to nobody.
        self._epoch = 0
        # Ended by a failure, its warning still unsent at an unload.
        self._owed: dict[str, Monitor] = {}
        self._choices_lost = False
        # Keep a stopped session only until its last held alarm is resolved.
        self._parting: dict[str, Monitor] = {}
        self.night = NightShift(
            manager.hass, self._escalate, self._release_monitor, self._alarm_camera
        )
        self._at_started: Callable[[], None] | None = None
        # Given up, but the same tab and account may still continue them.
        self._lapsed: dict[str, Monitor] = {}
        # Ended with alarms to rate, until the same device starts again.
        self._reviews: dict[str, Monitor] = {}
        # A lost app socket can re-register under its original administrator.
        self._detached: dict[str, Monitor] = {}
        self._failed: dict[str, str] = {}
        self.recovery = Store[dict[str, Any]](
            manager.hass,
            1,
            f"{DOMAIN}.babyphone_recovery",
            private=True,
            atomic_writes=True,
        )
        self.speakers: dict[str, Speaker] = {}
        self.nursery = Nursery(self)
        self.noise: asyncio.TimerHandle | None = None

        self.noise_source: str | None = None
        self.frigate_mode = "off"
        self.frigate_sensor = ""

    async def _load_choices(self) -> None:
        """Load preferences even before the station directory is available."""
        async with self._receiver_lock:
            if not self._loaded:
                try:
                    data = await self.receivers.async_load() or {}
                except Exception as err:
                    self._choices_lost = True
                    raise HomeAssistantError(
                        translation_domain=DOMAIN,
                        translation_key="babyphone_unavailable",
                    ) from err
                self._accounts = data.get("accounts", {}) | self._accounts
                self._choices = data.get("choices", {})
                self._phone_choices = data.get("phones", {})
                self.urgent = data.get("urgent", True)
                self._critical = data.get("critical", {})
                self.own_devices = data.get("own_devices", True)
                self._loaded = True
                if self._choices_lost:
                    self._choices_lost = False
                    self._catch_up()

    def _catch_up(self) -> None:
        """Warnings given up while nobody knew the selected phones."""
        for source, session in (self._lapsed | self.sessions | self._detached).items():
            if session.down and not (
                session.warned or session.warning or session.outage
            ):
                session.warning_retry = WARNING_RETRY
                self._warn(source, session)

    async def _load_receivers(self) -> None:
        """Attach verified local accounts to the persistent quiet directory."""
        await self._load_choices()
        async with self._receiver_lock:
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

    async def _save_receivers(
        self,
        *,
        phones: dict[str, dict[str, PhoneChoice]] | None = None,
        critical: dict[str, CriticalChoice] | None = None,
    ) -> None:
        # Never replace stored accounts and choices that could not be read.
        verify = phones is not None or critical is not None
        # Store defers writes during shutdown and can read back pending data.
        if not self._loaded or (verify and self.manager.hass.is_stopping):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="babyphone_unavailable"
            )
        data = {
            "accounts": self._accounts,
            "choices": self._choices,
            "phones": self._phone_choices if phones is None else phones,
            "urgent": self.urgent,
            "critical": self._critical if critical is None else critical,
            "own_devices": self.own_devices,
        }
        await self.receivers.async_save(data)
        # Store logs atomic write failures without raising. Only acknowledge
        # phone permissions and urgency after reading back the saved choices.
        if verify and await self.receivers.async_load() != data:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="babyphone_unavailable"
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
        chosen = set(saved.get("targets", [])).union(
            *saved.get("profiles", {}).values()
        )
        labels: set[str] = set()

        def order(key: str) -> tuple[bool, float, str]:
            """Connected stations first, then the most recently seen."""
            station = self.manager.get_station(key)
            online = bool(
                station and station.connection and station.subscription_id is not None
            )
            return not online, -known.get(key, {}).get("seen", 0), key

        for key in sorted(known.keys() | self.manager._local_ids(), key=order):
            station = self.manager.get_station(key)
            if key == source or (station and station.is_remote):
                continue
            snapshot[key] = self._accounts.get(key, "")
            online = not order(key)[0]
            info = known.get(key, {})
            label = station.label if station else info["label"]
            # A cleared browser returns under a new ID. Keep only its latest entry
            # and devices of a known user up front, the card folds away the rest.
            current = label not in labels and bool(
                snapshot[key] or info.get("manual") or label != info.get("name", label)
            )
            if online or current:
                labels.add(label)
            stations.append(
                {
                    "station_id": key,
                    "name": label,
                    "online": online,
                    "current": online or current or key in chosen,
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
            "urgent": self.urgent,
            "own_devices": self.own_devices,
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
            self.send(session, peer, "invite", source=source, token=session.token)
            return
        if not station.connection or station.subscription_id is None:
            return
        if peer in session.confirmations:
            return
        ticket = uuid4().hex
        session.confirmations[peer] = (ticket, station.user_id)
        self.send(
            session,
            source,
            "confirm",
            token=session.token,
            peer=peer,
            name=station.label,
            ticket=ticket,
        )

    def _usages(self) -> list[MonitorUsage]:
        return [
            s.usage for s in (self._lapsed | self.sessions | self._detached).values()
        ]

    @callback
    def _checkpoint_stats(self, _now: datetime | None = None) -> None:
        for session in self.sessions.values():
            self.stats.checkpoint(session.usage)

    @callback
    def _prune_stats(self, _now: datetime) -> None:
        self._checkpoint_stats()
        if self._lapsed:
            self.checkpoint()
        self.stats.prune(self._usages())

    @callback
    def _stop_stats(self, _event: Event) -> None:
        for session in self.sessions.values():
            self.stats.checkpoint(session.usage, pause=True)

    async def statistics(self, station: str, user: str, admin: bool) -> dict[str, Any]:
        """Apply the same current account and camera checks as live viewing."""
        await self._ready()
        self._checkpoint_stats()
        visible = (
            session.usage
            for session in self.sessions.values()
            if session.ready
            and (session.server or station in session.targets)
            and self._owner(session, station, connected=True) == user
        )
        return {
            "retention_days": self.stats.retention_days,
            "days": self.stats.days(None if admin else user, visible),
        }

    async def clear_statistics(self) -> int:
        """Delete all counters, including any interrupted monitor's view."""
        await self._ready()
        return await self.stats.async_clear(self._usages())

    async def diagnostics(self) -> dict[str, Any]:
        """Only anonymous counters and validation status leave the store."""
        async with self.lock:
            data = await self.store.async_load() or {}
            self._checkpoint_stats()

            def counts(key: str, sound: dict[str, Any]) -> dict[str, Any]:
                rows = sound.get("examples", [])
                positives = sum(row["label"] for row in rows)
                return {
                    key: positives,
                    "false_alarm": len(rows) - positives,
                    "last_training": sound.get("last_training"),
                    "result": sound.get("result"),
                }

            return {
                "stats": self.stats.totals(),
                **counts("cry", data),
                "dog": counts("barking", data.get("sounds", {}).get("dog", {})),
            }

    async def learn(
        self,
        *,
        reset: str | None = None,
        examples: list[dict[str, Any]] | None = None,
        dog: list[dict[str, Any]] | None = None,
    ) -> None:
        """Serialize service and station writes, including the executor round trip.

        Without examples it trains again. A reset names one sound or "all".
        """
        async with self.lock:
            data = await self.store.async_load() or {}
            sounds = data.get("sounds", {})
            result, trained = None, False
            if reset:
                for session in self.sessions.values():
                    session.ticket = None
                if reset == "dog":
                    data.pop("sounds", None)
                else:
                    data = {"sounds": sounds} if reset == "baby" and sounds else {}
            else:
                retrain = not examples and not dog
                if dog or (retrain and sounds):
                    store = data.setdefault("sounds", {}).setdefault("dog", {})
                    trained = await self._train(store, dog, fit_dog)
                    result = store.get("result") if trained else None
                if (examples or retrain) and await self._train(data, examples, _fit):
                    trained, result = True, data["result"]
            await self.store.async_save(data)
            if not reset and not trained:
                return
            heads = self._heads(data)
            for source, session in self.sessions.items():
                if session.server:
                    self.send(session, source, "weights", weights=heads["weights"])
                elif session.learning and session.ready:
                    self.send(
                        session,
                        source,
                        "weights",
                        token=session.token,
                        **heads,
                        reset=bool(reset),
                        result=result,
                    )

    @staticmethod
    def _heads(data: dict[str, Any]) -> dict[str, Any]:
        """What was learned about each sound."""
        dog = data.get("sounds", {}).get("dog", {})
        return {"weights": data.get("weights"), "dog": dog.get("weights")}

    async def _train(
        self,
        data: dict[str, Any],
        examples: list[dict[str, Any]] | None,
        fit: Callable[..., tuple[str, dict[str, Any] | None]],
    ) -> bool:
        """Collect ratings of one sound and train when enough are new."""
        rows = data.setdefault("examples", [])
        if examples:
            rows.extend(examples)
            del rows[:-MAX_EXAMPLES]
            data["new"] = data.get("new", 0) + len(examples)
            if data["new"] < AUTO_TRAIN:
                return False
        (
            data["result"],
            data["weights"],
        ) = await self.manager.hass.async_add_executor_job(
            fit, rows, data.get("weights")
        )
        data["last_training"] = time()
        # With too few ratings, the next one tries again.
        if data["result"] != "insufficient":
            data["new"] = 0
        return True

    def feedback(
        self, source: str, session: Monitor, label: bool, alert_id: str | None = None
    ) -> bool:
        """Request one upload from the camera, never from a viewer or phone."""
        session.ticket = uuid4().hex
        session.label = label
        self.send(
            session,
            source,
            "collect",
            token=session.token,
            ticket=session.ticket,
            alert_id=alert_id,
        )
        return True

    def _may_rate(
        self, source: str, session: Monitor, station: str, profile: str
    ) -> bool:
        return bool(
            session.learning
            and self._owner(session, station)
            and (station == source or session.can_train(station, profile))
        )

    def _alarms(
        self, source: str, session: Monitor, station: str
    ) -> list[dict[str, Any]]:
        """Newest first, only the sounds this device may judge."""
        allowed = {p for p in RATED if self._may_rate(source, session, station, p)}
        return [
            incident.payload()
            for incident in reversed(session.incidents.values())
            if incident.profile in allowed
        ]

    def _send_alarms(self, source: str, session: Monitor) -> None:
        """Every device that may rate shows the same list."""
        for key in session.targets | {source}:
            if any(self._may_rate(source, session, key, p) for p in RATED):
                self.send(
                    session,
                    key,
                    "alarms",
                    source=source,
                    token=session.token,
                    alarms=self._alarms(source, session, key),
                )

    def _heard_again(self, source: str, session: Monitor, profile: str) -> None:
        """The sound goes on, also while no new alarm is due."""
        if not (incident := session.ongoing.get(profile)):
            return
        incident.close()
        incident.last = monotonic()

        def over() -> None:
            incident.timer = None
            session.ongoing.pop(profile, None)
            if incident.id in session.incidents:
                self._send_alarms(source, session)

        incident.timer = self.manager.hass.loop.call_later(INCIDENT_GAP, over)

    def _incident(
        self, source: str, session: Monitor, profile: str, seconds: int
    ) -> str | None:
        """The rating an alarm belongs to. None if it already has one."""
        if incident := session.ongoing.get(profile):
            if incident.id not in session.incidents:
                return None
            self._send_alarms(source, session)
            return incident.id
        now = monotonic()
        incident = Incident(profile, time() - seconds, now - seconds, now)
        session.ongoing[profile] = session.incidents[incident.id] = incident
        while len(session.incidents) > MAX_INCIDENTS:
            del session.incidents[next(iter(session.incidents))]
        self._heard_again(source, session, profile)
        self.send(
            session,
            source,
            "snapshot",
            token=session.token,
            alert_id=incident.id,
            profile=profile,
        )
        self._send_alarms(source, session)
        return incident.id

    async def _rate(
        self,
        source: str,
        session: Monitor,
        incidents: list[Incident],
        label: bool | None,
    ) -> bool:
        """Settle alarms on all devices. Without a label they are only discarded."""
        if not incidents:
            return False
        for incident in incidents:
            del session.incidents[incident.id]
        self._send_alarms(source, session)
        if label is None:
            return True
        rows: dict[str, list[dict[str, Any]]] = {p: [] for p in RATED}
        for incident in incidents:
            rows[incident.profile] += incident.rows(source, label)
            if not incident.frames and incident.profile == "baby" and session.ready:
                # An older card only hands them over when asked.
                self.feedback(source, session, label, incident.id)
        if any(rows.values()):
            await self.learn(examples=rows["baby"], dog=rows["dog"])
        return True

    def _reviewed(self, source: str, token: str | None) -> Monitor | None:
        """A running monitor, or the last one of a device that has ended."""
        session = self.sessions.get(source) or self._reviews.get(source)
        return session if session and session.token == token else None

    async def push_action(self, event: Event) -> None:
        """Accept only a current, single-use action from a configured phone."""
        action = str(event.data.get("action", ""))
        if action.startswith(BUTTON_PREFIX):
            choice, _, push_id = action[len(BUTTON_PREFIX) :].partition("_")
            await self._button(choice, push_id, event.context.user_id)
            return
        if not action.startswith(PUSH_PREFIX):
            return
        choice, _, key = action[len(PUSH_PREFIX) :].partition("_")
        for source, session in (self._reviews | self.sessions).items():
            incident = session.incidents.get(key)
            if incident and choice in ("yes", "no"):
                phones = session.settings(incident.profile).get("phones", [])
                if any(
                    p.user_id
                    and p.user_id == event.context.user_id
                    and p.service in phones
                    for p in phone_targets(self.manager.hass)
                ):
                    await self._rate(source, session, [incident], choice == "yes")
                return

    def hold(self) -> None:
        """Entry setup begins: a card may ask before its session is restored."""
        self._restored.clear()

    async def _ready(self) -> None:
        """An early "unknown session" would make the card forget its token."""
        async with asyncio.timeout(RESTORE_TIMEOUT):
            await self._restored.wait()

    async def night_shift(self) -> NightShift:
        """The night shift, once its saved state is read."""
        await self._ready()
        return self.night

    def configure(self, options: dict[str, Any]) -> None:
        """Restore grants during entry setup, before processing station commands."""
        self.frigate_sensor = options.get("sensor", "")
        self.frigate_mode = options.get("mode", "off") if self.frigate_sensor else "off"

        hass = self.manager.hass
        self.stats.retention_days = self.manager.call_log.retention_days
        self._restoring = hass.async_create_task(self._restore())
        runtime = get_runtime_data(hass)
        for entry in hass.config_entries.async_entries(DOMAIN):
            if runtime and getattr(entry, "runtime_data", None) is runtime:
                entry.async_on_unload(self._unload)
                entry.async_on_unload(self.stats.async_flush)
                entry.async_on_unload(self.night.async_flush)
                entry.async_on_unload(
                    async_track_time_interval(
                        hass, self._checkpoint_stats, timedelta(minutes=5)
                    )
                )
                entry.async_on_unload(
                    async_track_time_interval(
                        hass, self._prune_stats, timedelta(hours=6)
                    )
                )
                entry.async_on_unload(
                    hass.bus.async_listen_once(
                        EVENT_HOMEASSISTANT_STOP, self._stop_stats
                    )
                )
                break

    @callback
    def _unload(self) -> None:
        self._epoch += 1
        # Kept in the store: the next instance picks the deadlines up again
        self.night.pause()
        if self._reread:
            self._reread.cancel()
            self._reread = None
        if self._restoring:
            self._restoring.cancel()
            self._restoring = None
        if self._at_started:
            self._at_started()
            self._at_started = None
        for session in (*self._detached.values(), *self._lapsed.values()):
            if session.outage:
                session.outage.cancel()
        self._detached.clear()
        self._lapsed.clear()
        self._reviews.clear()
        self.nursery.unload()

    def checkpoint(self) -> None:
        """Save active grants privately, never streams, SDP or camera credentials."""
        self._prune_lapsed()
        snapshot: dict[str, dict[str, object]] = {
            source: {
                "token": session.token,
                "options": session.options,
                "owners": dict(session.owners),
                "targets": list(session.targets),
                "late": list(session.late),
                "viewers": {k: v.owner for k, v in session.viewers.items()},
                "remember_receivers": session.remember_receivers,
                "server_owner": session.server_owner,
                "users": list(session.users),
                "warned": session.warned,
                "started": session.usage.started,
                "battery_warned": list(session.battery_warned),
                "climate_warned": list(session.climate_warned),
                "listening": [k for k, v in session.viewers.items() if v.listening],
                "unheard": list(session.unheard),
                "link": session.link,
                **({"removed": list(session.removed)} if session.removed else {}),
                **({"expires": session.expires} if session.expires else {}),
            }
            for source, session in (
                self._lapsed | self.sessions | self._detached
            ).items()
            if session.ready or session.sleeping or session.server_source
        }
        self._saved = snapshot, self.nursery.saved()
        self._write()

    def _write(self) -> None:
        if self._unread:
            return
        snapshot, lamps = self._saved
        failures = dict(self._failed)
        self.recovery.async_delay_save(
            lambda: (
                {"sessions": snapshot, "failed": failures, "lamps": lamps}
                if snapshot or failures or lamps
                else {}
            )
        )

    def _unloaded(self) -> bool:
        """From unloading until the saved sessions are back in memory."""
        return (
            get_runtime_data(self.manager.hass) is None or not self._restored.is_set()
        )

    def _save_late(self, source: str, token: str, key: str, value: object) -> None:
        """Note a push that arrived while the entry was unloaded.

        No session is in memory then, so a checkpoint would save an empty state.
        """
        entry = self._saved[0].get(source)
        if entry and entry["token"] == token:
            entry[key] = value
            self._write()

    async def _restore(self) -> None:
        """Rebuild sleeping sessions. Capture still needs an authenticated resume."""
        try:
            await self.stats.async_load()
        except Exception as err:  # noqa: BLE001 - monitor recovery is independent
            _LOGGER.warning(
                "Baby monitor statistics unavailable (%s)", type(err).__name__
            )
        self._read_pause = READ_RETRY
        # Each store on its own: missing choices must not cost the sessions.
        try:
            await self._load_choices()
        except Exception as err:  # noqa: BLE001 - read again later
            _LOGGER.warning(
                "Baby monitor receivers unavailable (%s)", type(err).__name__
            )
        await self.night.async_load()
        try:
            if self._pushes:
                await asyncio.wait(self._pushes, timeout=RESTORE_TIMEOUT / 2)
            await self._read_sessions()
        except Exception as err:  # noqa: BLE001 - keep both command paths usable
            _LOGGER.warning("Baby monitor recovery failed (%s)", type(err).__name__)
        if get_runtime_data(self.manager.hass) is None:
            return  # Unload may already have stopped the deadlines.
        self._restored.set()
        # After the sessions: an overdue alarm finds its monitor again
        self.night.resume()
        if self._unread or not self._loaded:
            self._read_later()

    def _read_later(self) -> None:
        """A failed sender sends no command that could start the next read."""
        hass = self.manager.hass
        if (
            self._reread
            or self._read_pause > READ_RETRY_MAX
            or get_runtime_data(hass) is None
        ):
            return
        self._reread = hass.loop.call_later(self._read_pause, self._read_now)
        self._read_pause *= 2

    def _read_now(self) -> None:
        self._reread = None
        self.manager.hass.async_create_task(self._read_both())

    async def _read_both(self) -> None:
        failed = False
        for read in (self._load_choices, self._read_again):
            try:
                await read()
            except HomeAssistantError:
                failed = True
        if failed:
            self._read_later()

    async def _read_sessions(self) -> None:
        epoch = self._epoch
        try:
            saved = await self.recovery.async_load() or {}
        except Exception:
            self._unread = True
            raise
        # Unloaded meanwhile: the next setup reads them itself.
        if epoch != self._epoch:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="babyphone_unavailable"
            )
        if get_runtime_data(self.manager.hass) is not None:
            self._unread = False
            self._restore_sessions(saved)

    async def _read_again(self) -> None:
        """An unknown session would make the card forget its token: fail instead."""
        async with self._reading:
            if not self._unread:
                return
            try:
                await self._read_sessions()
            except Exception as err:  # noqa: BLE001 - only reported as unavailable
                _LOGGER.warning("Baby monitor recovery failed (%s)", type(err).__name__)
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="babyphone_unavailable",
                ) from None

    def _restore_sessions(self, saved: object) -> None:
        """Skip what is damaged, so the cards keep the sessions that are not."""
        parts: list[dict[str, Any]] = []
        discarded = False
        for key, schema in (
            ("failed", vol.Schema({str: str})),
            ("sessions", vol.Schema({str: object})),
            ("lamps", vol.Schema({str: object})),
        ):
            try:
                part = saved.get(key, {}) if isinstance(saved, dict) else None
                parts.append(schema(part))
            except vol.Invalid as err:
                _LOGGER.warning(
                    "Skipping saved baby monitor %s (%s)", key, type(err).__name__
                )
                parts.append({})
                discarded = True
        self._failed, sessions, lamps = parts
        self._saved = {}, lamps
        for source, entry in sessions.items():
            if source in self.sessions:
                continue
            try:
                data = RECOVERY_SESSION(entry)
                if not data["server_owner"] and not data["owners"].get(source):
                    raise ValueError
                server = data["server_owner"]
                session = Monitor(
                    data["token"],
                    set(data["targets"]),
                    data["options"],
                    data["owners"],
                    MonitorUsage(
                        source,
                        self._source_name(source),
                        data["owners"][source] if data["remember_receivers"] else None,
                        started=data["started"],
                    ),
                    remember_receivers=data["remember_receivers"],
                    late=set(data["late"]),
                    viewers={
                        k: Viewer(v, sleeping=True, listening=k in data["listening"])
                        for k, v in data["viewers"].items()
                    },
                    unheard=set(data["unheard"]),
                    removed=set(data["removed"]),
                    link=data.get("link") or uuid4().hex,
                    restored=True,
                    server_source=source if server else "",
                    server_owner=server,
                    users=set(data["users"]),
                    sleeping=True,
                    warned=data["warned"],
                    battery_warned=set(data["battery_warned"]),
                    climate_warned=set(data["climate_warned"]),
                    expires=data.get("expires"),
                )
            except Exception as err:  # noqa: BLE001 - isolate untrusted stored entries
                _LOGGER.warning(
                    "Skipping baby monitor session (%s)", type(err).__name__
                )
                discarded = True
                continue
            self._saved[0][source] = data
            if server:
                self._detached[source] = session
                continue
            if session.expires:
                self._lapsed[source] = session
            else:
                self.sessions[source] = session
            # On entry reload there is no new station registration.
            self.send(session, source, "restore")
        if discarded:
            self.checkpoint()
        self.nursery.restore(lamps)
        # Neither senders nor push services are reliable while HA still starts.
        restarted = self.manager.hass.state is not CoreState.running

        @callback
        def begin(hass: HomeAssistant) -> None:
            self._begin_deadlines(restarted)

        self._at_started = async_at_started(self.manager.hass, begin)

    def _begin_deadlines(self, restarted: bool) -> None:
        """Start both clocks for every restored sender that is not back yet."""
        self._prune_lapsed()
        delay = RESTART_OUTAGE if restarted else OUTAGE_DELAY
        for source, session in (self._lapsed | self.sessions | self._detached).items():
            if not session.sleeping:
                continue
            self._schedule_warning(source, session, delay)
            if self.sessions.get(source) is session and not (
                session.pending or session.server
            ):
                session.pending = self.manager.hass.loop.call_later(
                    RESTART_GRACE if restarted else RECONNECT_GRACE,
                    self.stop,
                    source,
                    True,
                )
        owed, self._owed = self._owed, {}
        for source, session in owed.items():
            # A restored or new monitor of this sender reports for itself.
            if not self._current(source):
                self._schedule_warning(source, session, delay)

    def _prune_lapsed(self) -> None:
        """A tab that stays away for a night loses its grants for good."""
        now = time()
        for source, session in list(self._lapsed.items()):
            if (session.expires or 0) <= now:
                self._forget_lapsed(source)

    def _forget_lapsed(self, source: str, *, failed: bool = False) -> None:
        """Drop the grants. Only a failure may still report its outage."""
        session = self._lapsed.pop(source, None)
        if session:
            self._retain_alarm(session)
            self._heard(source, session, *session.unheard)
        if not session or failed:
            return
        # A push in flight must not schedule another attempt.
        session.down = False
        if session.outage:
            session.outage.cancel()
            session.outage = None

    def _all_clear(self, source: str, session: Monitor) -> None:
        """Lift a delivered outage warning once the sender was stopped on purpose."""
        if not session.warned:
            return
        session.warned = False
        self.manager.hass.async_create_task(
            self.async_status_push(source, session, "stopped")
        )

    def _revive(self, source: str, session: Monitor) -> None:
        """The verified sender came back after its deadline. Give it a new one."""
        del self._lapsed[source]
        self._reviews.pop(source, None)
        self.sessions[source] = session
        session.pending = self.manager.hass.loop.call_later(
            RECONNECT_GRACE, self.stop, source, True
        )

    def _current(self, source: str) -> Monitor | None:
        return (
            self.sessions.get(source)
            or self._detached.get(source)
            or self._lapsed.get(source)
        )

    def _schedule_warning(
        self, source: str, session: Monitor, delay: float = OUTAGE_DELAY
    ) -> None:
        session.down = True
        if not (session.warned or session.warning or session.outage):
            session.outage = self.manager.hass.loop.call_later(
                delay, self._warn, source, session
            )

    def _detection(self, source: str, session: Monitor, paused: bool) -> None:
        """Media can be live while the browser's audio context is suspended."""
        session.paused = paused
        if paused:
            self._schedule_warning(source, session)
            self.checkpoint()
        else:
            self._online(source, session)

    def _warn(self, source: str, session: Monitor) -> None:
        """Report the outage unless this is a shutdown, which reports it later."""
        session.outage = None
        session.down = True
        # From here on the outage is the current message.
        session.button = None
        hass = self.manager.hass
        current = self._current(source)
        if (
            session.warned
            or session.warning
            or hass.is_stopping
            or (current and current.token != session.token)
        ):
            return
        if get_runtime_data(hass) is None:
            # Ended by a failure: reported once the entry is back.
            self._owed[source] = session
            return
        session.warning = True
        self._push(self._send_warning(source, session))

    def _push(self, warning: Coroutine[None, None, None]) -> None:
        """A reload waits for these, or it could send the same warning again."""
        task = self.manager.hass.async_create_task(warning)
        self._pushes.add(task)
        task.add_done_callback(self._pushes.discard)

    async def _send_warning(self, source: str, session: Monitor) -> None:
        delivered: bool | None = False
        try:
            delivered = await self.async_status_push(source, session, "down")
        finally:
            session.warning = False
            self._warning_done(source, session, delivered)

    def _warning_done(
        self, source: str, session: Monitor, delivered: bool | None
    ) -> None:
        """The sender may have returned, ended or registered anew meanwhile."""
        if self._unloaded():
            if delivered:
                self._save_late(source, session.token, "warned", True)
            elif delivered is False and session.down:
                # The entry is not there to repeat it: it does so once it is back.
                self._owed[source] = session
            return
        current = self._current(source)
        if current and current.token == session.token:
            current.warning = False
            session = current
        if delivered:
            session.warned = True
            if current is None and not session.down:
                # Stopped on purpose while the warning was on its way.
                self._all_clear(source, session)
                return
            account = session.sender_account(source)
            if session.down and (current is None or source in self._lapsed):
                self._failed[source] = account
            if current and current.sender_account(source) == account:
                current.warned = True
                if current.ready and not current.paused:
                    self._online(source, current)
                    return
            self.checkpoint()
        elif delivered is False and session.down and not session.outage:
            session.outage = self._retry(
                session.warning_retry, self._warn, source, session
            )
            session.warning_retry *= 2

    def _retry[*Ts](
        self, pause: int, action: Callable[[*Ts], None], *args: *Ts
    ) -> asyncio.TimerHandle | None:
        """Repeat a warning that failed to send, but neither forever nor in a shutdown."""
        hass = self.manager.hass
        if hass.is_stopping or pause > WARNING_RETRY_MAX:
            return None
        return hass.loop.call_later(pause, action, *args)

    def notice(
        self,
        source: str,
        session: Monitor,
        key: str,
        reasons: list[str],
        **values: str | int,
    ) -> None:
        """Report these reasons once. Without any, an open report is dropped.

        The key is the battery or one climate limit. The first reason names the
        message, which always carries the latest values.
        """
        notice = session.notices.get(key)
        if not reasons:
            if notice:
                notice.cancel()
                if not notice.sending:
                    del session.notices[key]
            return
        if not notice:
            notice = session.notices[key] = Notice(reasons[0])
        new = set(reasons) - notice.reasons
        notice.state, notice.reasons = reasons[0], set(reasons)
        notice.values = values
        if new:
            # Its own series of attempts, even if the last one is on its way.
            notice.retry = WARNING_RETRY
        if (new or notice.nobody) and not notice.sending:
            if notice.timer:
                notice.timer.cancel()
            notice.nobody = False
            self._notify(source, session, key, notice)

    def _notify(self, source: str, session: Monitor, key: str, notice: Notice) -> None:
        notice.timer = None
        # Not saved as sent, so it is reported after the restart.
        if self.manager.hass.is_stopping:
            return
        notice.sending = True
        self._push(self._send_notice(source, session, key, notice))

    async def _send_notice(
        self, source: str, session: Monitor, key: str, notice: Notice
    ) -> None:
        notice.sent = set()
        delivered: bool | None = False
        try:
            delivered = await self.async_status_push(
                source, session, notice.state, notice
            )
        finally:
            notice.sending = False
            self._notice_done(source, session, key, notice, delivered)

    def _notice_done(
        self,
        source: str,
        session: Monitor,
        key: str,
        notice: Notice,
        delivered: bool | None,
    ) -> None:
        """The value may have recovered or the monitor ended meanwhile."""
        unloaded = self._unloaded()
        current = None if unloaded else self._current(source)
        if current and current.token != session.token:
            current = None
        if delivered:
            # A reason that ended meanwhile was not the warning they read.
            sent = notice.sent - notice.rearmed
            notice.reasons -= sent
            name, warned = (current or session).reported(key)
            warned |= sent
            if current:
                self.checkpoint()
            elif unloaded:
                self._save_late(source, session.token, name, list(warned))
        if current is not session or not notice.reasons:
            if session.notices.get(key) is notice:
                del session.notices[key]
        elif delivered is None:
            notice.nobody = True
        elif delivered is False:
            notice.timer = self._retry(
                notice.retry, self._notify, source, session, key, notice
            )
            notice.retry *= 2
        else:
            # Another reason came up while this one was on its way.
            self._notify(source, session, key, notice)

    def _online(self, source: str, session: Monitor) -> None:
        if session.outage:
            session.outage.cancel()
            session.outage = None
        session.down = False
        session.expires = None
        session.warning_retry = WARNING_RETRY
        self._failed.pop(source, None)
        if session.warned:
            session.warned = False
            self.manager.hass.async_create_task(
                self.async_status_push(source, session, "up")
            )
        self.checkpoint()

    def _await_listeners(
        self, source: str, session: Monitor, *keys: str
    ) -> None:
        """Give lost viewers time to come back, all of them once the sender runs."""
        if not session.ready or not session.options["listener_warning"]:
            return
        # After a restart a card may need a full minute to register again.
        delay = RESTART_LISTEN_GRACE if session.restored else LISTEN_GRACE
        for key in keys or session.viewers:
            viewer = session.viewers[key]
            if viewer.listening and not viewer.hears and not viewer.missing:
                viewer.missing = self.manager.hass.loop.call_later(
                    delay, self._unheard, source, session, key
                )
        session.restored = False

    def _listening(self, source: str, session: Monitor, viewer: Viewer) -> None:
        viewer.cancel()
        session.alone = False
        if not viewer.listening or viewer.owner in session.unheard:
            viewer.listening = True
            self._heard(source, session, viewer.owner)
            self.checkpoint()

    @staticmethod
    def _listens(session: Monitor) -> bool:
        return any(viewer.hears for viewer in session.viewers.values())

    def _goodbye(self, source: str, session: Monitor, viewer: Viewer) -> None:
        """Nobody waits for this device, nor for losses settled while it listened."""
        viewer.listening = False
        viewer.cancel()
        self._heard(source, session, viewer.owner)
        others = [v for v in session.viewers.values() if v is not viewer]
        if session.ready and not any(v.hears for v in others):
            for other in others:
                if not other.missing and (
                    other.owner not in session.unheard | session.informing
                ):
                    other.listening = False

    def _is_unheard(self, source: str, session: Monitor, key: str) -> bool:
        """Only a viewer that did not leave, a running sender and no other listener."""
        viewer = session.viewers.get(key)
        return bool(
            viewer
            and viewer.listening
            and session.ready
            and self.sessions.get(source) is session
            and not self._listens(session)
            and self.manager.access.allows(viewer.owner, BABYPHONE)
        )

    def _unheard(
        self, source: str, session: Monitor, key: str, pause: int = WARNING_RETRY
    ) -> None:
        hass = self.manager.hass
        viewer = session.viewers[key]
        viewer.missing = None
        if hass.is_stopping or not self._is_unheard(source, session, key):
            return
        if hass.state is not CoreState.running:
            # The Companion app may not be set up yet.
            viewer.missing = hass.loop.call_later(
                LISTEN_GRACE, self._unheard, source, session, key
            )
            return
        # Two devices of one account share its phone and one message.
        if viewer.owner not in session.unheard | session.informing:
            session.informing.add(viewer.owner)
            self._push(self._inform(source, session, key, viewer, pause))

    async def _inform(
        self, source: str, session: Monitor, key: str, viewer: Viewer, pause: int
    ) -> None:
        delivered: bool | None = False
        try:
            async with session.notifications:
                if not self._is_unheard(source, session, key):
                    delivered = None
                    return
                with suppress(HomeAssistantError):
                    await self._load_choices()
                if viewer.owner not in self._phone_choices.get(source, {}):
                    # Unread choices are no proof that nobody selected a phone.
                    delivered = None if self._loaded else False
                    return
                strings = await async_get_translations(
                    self.manager.hass,
                    self.manager.hass.config.language,
                    "common",
                    [DOMAIN],
                )
                link = await self._link(session)
                # It may be back, stopped or no longer allowed by now.
                if not self._is_unheard(source, session, key):
                    delivered = None
                    return
                state = "unheard_paused" if session.paused else "unheard"
                delivered = await self._deliver(
                    source,
                    session,
                    {k for k, v in session.viewers.items() if v.owner == viewer.owner},
                    {},
                    strings[f"component.{DOMAIN}.common.babyphone_{state}"].format(
                        device=self._label(key) or "ChatAssistant",
                        source=self._source_name(source),
                    ),
                    {
                        "url": link,
                        "clickAction": link,
                        "push": {"interruption-level": "time-sensitive"},
                        "priority": "high",
                        "ttl": 0,
                        "tag": self._listener_tag(session),
                    },
                    accounts={viewer.owner},
                )
        finally:
            session.informing.discard(viewer.owner)
            self._informed(source, session, key, viewer, delivered, pause)

    def _informed(
        self,
        source: str,
        session: Monitor,
        key: str,
        viewer: Viewer,
        delivered: bool | None,
        pause: int,
    ) -> None:
        """The viewer may be back, or the monitor over, before the push was out."""
        if self._unloaded():
            if delivered:
                owners = list(session.unheard | {viewer.owner})
                self._save_late(source, session.token, "unheard", owners)
            return
        # A sender that registered anew continues with the same token.
        current = self._current(source)
        if current and current.token != session.token:
            current = None
        if delivered:
            told = current or session
            told.unheard.add(viewer.owner)
            told.alone = False
            now = told.viewers.get(key)
            if current is None or not (now and not now.hears and now.listening):
                self._heard(source, told, viewer.owner)
            self.checkpoint()
        elif self._is_unheard(source, session, key):
            session.alone = not session.unheard
            if delivered is False and not viewer.missing:
                viewer.missing = self._retry(
                    pause, self._unheard, source, session, key, pause * 2
                )
        if current:
            self._viewer_status(source, current)

    def _heard(self, source: str, session: Monitor, *owners: str) -> None:
        """Remove the message from the phones of these accounts."""
        for owner in session.unheard.intersection(owners):
            session.unheard.discard(owner)
            # Resolved now: a removed device loses its rights right after this.
            phones = [
                key
                for _, key in self._phones(owner).values()
                if self._selected(source, session, owner, key)
            ]
            if phones:
                self.manager.hass.async_create_task(
                    self._withdraw(session, owner, phones)
                )

    async def _withdraw(
        self, session: Monitor, owner: str, phones: list[str]
    ) -> None:
        async with session.notifications:
            if owner in session.unheard:
                return
            try:
                async with asyncio.timeout(10):
                    await self.manager.hass.data["mobile_app"][
                        "notify"
                    ].async_send_message(
                        "clear_notification",
                        target=phones,
                        data={"tag": self._listener_tag(session)},
                    )
            except Exception as err:  # noqa: BLE001 - providers can echo private data
                _LOGGER.warning(
                    "Baby monitor message not removed (%s)", type(err).__name__
                )

    @staticmethod
    def _listener_tag(session: Monitor) -> str:
        # The token itself must not reach the push service.
        tag = sha256(session.token.encode()).hexdigest()[:16]
        return f"chatassistant_babyphone_{tag}"

    def _battery(
        self, source: str, session: Monitor, state: dict[str, Any] | None
    ) -> None:
        """Warn once per drop. Only the sender knows its charge, so never guess."""
        shown, previous = session.battery_issue(), session.battery
        warned = session.battery_warned
        before = set(warned)
        session.battery = state
        if state:
            level, charging = state["level"], state["charging"]
            now = monotonic()
            # A weak charger can still lose the battery overnight.
            session.weak_charger = bool(
                charging
                and level < BATTERY_LOW
                and previous
                and (
                    previous["level"] >= BATTERY_LOW
                    or (session.weak_charger and level <= previous["level"])
                )
            )
            if charging:
                if session.plugged_at is None:
                    session.plugged_at = now
            elif charging is False:
                # A loose plug must not repeat the warning on every contact.
                if (
                    session.plugged_at is not None
                    and now - session.plugged_at >= CHARGER_SETTLE
                ):
                    session.rearm("battery", "unplugged")
                session.plugged_at = None
            if level >= BATTERY_REARM:
                session.rearm("battery", "low")
            reasons: list[str] = []
            if level < BATTERY_LOW and (not charging or session.weak_charger):
                reasons.append("low")
            if charging is False:
                reasons.append("unplugged")
            self.notice(
                source,
                session,
                "battery",
                [reason for reason in reasons if reason not in warned],
                level=level,
            )
        if warned != before:
            self.checkpoint()
        if (issue := session.battery_issue()) != shown:
            for key, viewer in session.viewers.items():
                if not viewer.sleeping:
                    self.send(
                        session,
                        key,
                        "battery",
                        source=source,
                        token=session.token,
                        battery=issue,
                    )

    async def async_status_push(
        self,
        source: str,
        session: Monitor,
        state: str,
        notice: Notice | None = None,
        **values: Any,
    ) -> bool | None:
        """Serialize warning and all-clear, never send a camera link during loss.

        True once a recipient got it, False if all failed, None without any.
        """
        opts = session.settings("baby")
        if not self._loaded:
            with suppress(HomeAssistantError):
                await self._load_choices()
        if not opts.get("phones") and not self._phone_choices.get(source):
            # Unread choices are no proof that nobody selected a phone.
            return None if self._loaded else False
        hass = self.manager.hass
        async with session.notifications:
            strings = await async_get_translations(
                hass, hass.config.language, "common", [DOMAIN]
            )
            if notice:
                # It waited for other messages: report what holds now, if anything.
                if not notice.reasons:
                    return False
                state, values = notice.state, notice.values
                notice.sent, notice.rearmed = set(notice.reasons), set()
            return await self._deliver(
                source,
                session,
                session.targets.intersection(opts["targets"]),
                {"phones": opts.get("phones", [])},
                strings[f"component.{DOMAIN}.common.babyphone_{state}"].format(
                    **values
                ),
                critical_push_data() if self.urgent and state == "down" else {},
            )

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

    def _owner(
        self, session: Monitor, key: str, *, connected: bool = False
    ) -> str | None:
        """Check the current station account and camera grant on every delivery."""
        station = self.manager.get_station(key)
        if not station or station.is_remote or not station.user_id:
            return None
        owner = station.user_id
        if connected or session.server_source:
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

    def send(self, session: Monitor, station: str, action: str, **data: Any) -> None:
        try:
            if session.server and station == session.server_source:
                session.server.send_event(
                    session.subscription, {"action": action, **data}
                )
            elif self._owner(session, station):
                self.manager.send_to_station(
                    station, {"event_type": "babyphone", "action": action, **data}
                )
        except Exception as err:  # noqa: BLE001 - never log an event payload
            _LOGGER.warning("Baby monitor signaling failed (%s)", type(err).__name__)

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

    def _selected(self, source: str, session: Monitor, owner: str, key: str) -> bool:
        choice = self._phone_choices.get(source, {}).get(owner)
        return bool(
            choice
            and choice["sender"] == session.sender_account(source)
            and choice["device"] == sha256(key.encode()).hexdigest()
        )

    def _can_open_link(
        self, source: str, session: Monitor, sender: str, owner: str
    ) -> bool:
        """A saved phone can get a push before its first visit this session."""
        viewer = session.viewers.get(sender)
        if viewer and viewer.owner == owner:
            return True
        return any(
            self._selected(source, session, owner, key)
            for _, key in self._phones(owner).values()
        )

    def _may_join(self, source: str, session: Monitor, sender: str) -> str | None:
        """The account of a device that was not picked, if it may look in.

        The monitor was started for this account, and the sender did not
        disconnect the device.
        """
        station = self.manager.get_station(sender)
        if (
            session.server_source
            or sender == source
            or sender in session.removed
            or not station
            or station.is_remote
            or not (owner := station.user_id)
            or not self._owner(session, source)
            or (sender in session.targets and session.owners.get(sender) != owner)
        ):
            return None
        chosen = session.chosen()
        return owner if any(session.owners.get(k) == owner for k in chosen) else None

    def _join(self, source: str, session: Monitor, sender: str) -> bool:
        """Show a running monitor on the other devices of its accounts.

        Alarms stay with the picked devices.
        """
        if not self._loaded or not self.own_devices or sender in session.targets:
            return False
        if not (owner := self._may_join(source, session, sender)):
            return False
        session.targets.add(sender)
        session.owners[sender] = owner
        self.checkpoint()
        return True

    def _admit(self, source: str, session: Monitor, sender: str) -> bool:
        """Give a phone that opened its push under a new ID the alarms as well.

        The account must have chosen a phone for the alarms of this monitor.
        """
        if (
            sender in session.chosen()
            or not (owner := self._may_join(source, session, sender))
            or not self._can_open_link(source, session, sender, owner)
        ):
            return False
        granted = {k for k in session.chosen() if session.owners.get(k) == owner}
        session.targets.add(sender)
        session.owners[sender] = owner
        # The same alarms as the devices this account already uses here.
        for config in (session.options, *session.options["profiles"].values()):
            if granted.intersection(config.get("targets", [])):
                config["targets"] = [*config["targets"], sender]
        self.checkpoint()
        return True

    def _drop(self, source: str, session: Monitor, peer: str) -> None:
        """Take a device out of a running monitor and close its view."""
        self._end_talk(session, source, peer)
        self.send(session, peer, "stop", source=source, token=session.token)
        if viewer := session.viewers.get(peer):
            self._goodbye(source, session, viewer)
            del session.viewers[peer]
        session.targets.remove(peer)
        del session.owners[peer]

    def _apply_own_devices(self) -> None:
        """The setting also counts for monitors that are already running."""
        for source, session in (self._lapsed | self.sessions | self._detached).items():
            if session.server_source:
                continue
            if self.own_devices:
                if session.ready:
                    for key in self.manager._local_ids():
                        if self._join(source, session, key):
                            self.send(
                                session,
                                key,
                                "online",
                                source=source,
                                token=session.token,
                            )
            elif extra := session.targets - session.chosen():
                for key in extra:
                    self._drop(source, session, key)
                self.checkpoint()
                self._viewer_status(source, session)

    def _label(self, key: str) -> str:
        """Name a device that is offline as well, never by its internal ID."""
        if station := self.manager.get_station(key):
            return station.label
        return str(self.manager.quiet.stations.get(key, {}).get("label", ""))

    def _viewer_status(self, source: str, session: Monitor) -> None:
        self.send(
            session,
            source,
            "viewers",
            token=session.token,
            viewers=[
                {
                    "station": key,
                    "sleeping": viewer.sleeping,
                    "name": self._label(key),
                }
                for key, viewer in session.viewers.items()
            ],
            **(
                {"alone": True}
                if session.alone and any(v.listening for v in session.viewers.values())
                else {}
            ),
        )

    async def server_command(
        self, connection: ActiveConnection, msg: dict[str, Any]
    ) -> Any:
        """Bind one source to its admin socket, independent of browser IDs."""
        await self._ready()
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
                MonitorUsage(source, source),
                server=connection,
                server_source=source,
                server_owner=connection.user.id,
                users=users,
                subscription=sub,
            )
            previous = self._detached.pop(source, None)
            if previous and previous.server_owner == registered.server_owner:
                registered.token = previous.token
                registered.usage = previous.usage
                registered.viewers = {
                    k: v
                    for k, v in previous.viewers.items()
                    if v.owner in users or owners.get(k) == v.owner
                }
                registered.sleeping = True
                registered.unheard = previous.unheard
                if self._alarm_routes(previous) == self._alarm_routes(registered):
                    registered.link = previous.link
                registered.restored = previous.restored
                registered.warned = previous.warned
                registered.warning = previous.warning
                registered.notifications = previous.notifications
            if previous and registered.link != previous.link:
                self._retain_alarm(previous)
            if previous and previous.outage:
                previous.outage.cancel()
                if not registered.warned:
                    registered.outage = self.manager.hass.loop.call_at(
                        previous.outage.when(), self._warn, source, registered
                    )
            self.sessions[source] = registered
            self._schedule_warning(source, registered)
            self.checkpoint()

            @callback
            def disconnected() -> None:
                # HA iterates the subscriptions dictionary during close.
                if self.sessions.get(source) is registered:
                    registered.unsubscribe = None
                    self._detached[source] = registered
                    registered.server = None
                    registered.ready = False
                    registered.sleeping = True
                    registered.stream_key = ""
                    for viewer in registered.viewers.values():
                        viewer.sleeping = True
                        viewer.cancel()
                    self._schedule_warning(source, registered)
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
        if action == "stop":
            self.stop(source)
            return True
        if action == "status":
            if session.ready != data["ready"]:
                session.ready = data["ready"]
                session.sleeping = not session.ready
                if session.ready:
                    self.stats.ready(session.usage)
                    self._online(source, session)
                    self._await_listeners(source, session)
                else:
                    for viewer in session.viewers.values():
                        viewer.cancel()
                    self.stats.checkpoint(session.usage, pause=True)
                    self._schedule_warning(source, session)
                for target in self._targets(session):
                    self.send(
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

    def _source_name(self, source: str) -> str:
        """Use the device name without the account label."""
        station = self.manager.get_station(source)
        return station.name if station else source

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
        if source in self.sessions or source in self._detached:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="station_busy",
                translation_placeholders={"station_id": source},
            )
        self._forget_lapsed(source)
        if old := self._reviews.pop(source, None):
            old.incidents.clear()
            self._send_alarms(source, old)
        # Only an administrator can grant use of the shared household model.
        session = Monitor(
            token or uuid4().hex,
            targets,
            options,
            owners,
            MonitorUsage(
                source, self._source_name(source), owners[source] if token else None
            ),
            remember_receivers=bool(token),
            warned=self._failed.get(source) == owners[source],
            late=late,
            learning=not set(RATED).isdisjoint(options["detect"])
            and (not token or options.get("learning", False)),
        )
        self._track_sensors(source, session)
        self.sessions[source] = session
        # Older cards and unanswered browser permission prompts never send ready.
        session.pending = self.manager.hass.loop.call_later(60, self.stop, source, True)
        if not token:
            self._request_capture(source, session)

    def _track_sensors(self, source: str, session: Monitor) -> None:
        options = session.options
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

    def _request_capture(self, source: str, session: Monitor) -> None:
        """Send only browser settings, never external notification routes."""
        options = session.options
        profiles = options["profiles"]
        self.send(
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

    def _send_music_state(self, session: Monitor, source: str, peer: str) -> None:
        """Only send to a live, still authorized viewer, never the reconnect queue."""
        viewer = session.viewers[peer]
        if (
            session.music_state is not None
            and not viewer.sleeping
            and self._owner(session, peer, connected=True) == viewer.owner
        ):
            self.send(
                session,
                peer,
                "music_state",
                source=source,
                token=session.token,
                state=session.current_music(),
            )

    def _music_signal(
        self, session: Monitor, source: str, sender: str, msg: dict[str, Any]
    ) -> bool:
        """Relay controls in arrival order. Only the sender reports playback."""
        if not session.ready or not self._owner(session, source, connected=True):
            return False
        if msg["action"] == "music_state":
            state = msg.get("state")
            if (
                sender != source
                or not state
                or state["volume_min"] > state["volume_max"]
            ):
                return False
            # A media browser may fall back to the media address as the title.
            for key in ("title", "error"):
                text = state[key]
                state[key] = (
                    ""
                    if MEDIA_ADDRESS.search(text)
                    else redact_sensitive_text(text)[:200]
                )
            if state != session.current_music():
                session.music_state = state
                session.music_at = monotonic()
                for peer in session.viewers:
                    self._send_music_state(session, source, peer)
            return True

        viewer = session.viewers.get(sender)
        command = msg.get("command")
        if (
            not viewer
            or viewer.sleeping
            or self._owner(session, sender, connected=True) != viewer.owner
            or not command
            or ("volume" in msg) != (command == "volume")
            or ("sound" in msg) != (command == "source")
            or ("minutes" in msg) != (command == "timer")
            or ("scene" in msg) != (command == "scene")
            or ("on" in msg) != (command == "filter")
        ):
            return False
        # Allow short slider bursts without queueing stale controls for later.
        times = viewer.music_times
        now = monotonic()
        if len(times) == times.maxlen and now - times[0] < 1:
            return False
        times.append(now)
        data: dict[str, Any] = {"command": command}
        if command == "volume":
            bounds = session.music_state or {}
            data["volume"] = min(
                bounds.get("volume_max", 100),
                max(bounds.get("volume_min", 1), msg["volume"]),
            )
        elif command == "source":
            data["sound"] = msg["sound"]
        elif command == "timer":
            data["minutes"] = msg["minutes"]
        elif command == "scene":
            data["scene"] = msg["scene"]
        elif command == "filter":
            data["on"] = msg["on"]
        self.send(
            session, source, "music_command", peer=sender, token=session.token, **data
        )
        return True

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
            if action == "timer":
                return speaker.set_timer(msg["minutes"])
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

    async def search_music(
        self, connection: ActiveConnection, msg: dict[str, Any]
    ) -> list[dict[str, str]] | None:
        """Search Music Assistant for a speaker this account may control."""
        hass, entity = self.manager.hass, msg["entity_id"]
        entry_id = music_assistant_entry(hass, entity)
        if not entry_id or not all(
            connection.user.permissions.check_entity(entity, policy)
            for policy in (POLICY_READ, POLICY_CONTROL)
        ):
            return None
        query = msg["query"].strip()
        data: dict[str, Any] = {"config_entry_id": entry_id}
        if query:
            service = "search"
            data |= {"name": query, "media_type": list(MUSIC_TYPES), "limit": 8}
        else:
            service = "get_library"
            data |= {"media_type": "playlist", "limit": 50, "order_by": "name"}
        try:
            async with asyncio.timeout(20):
                result = await hass.services.async_call(
                    "music_assistant",
                    service,
                    data,
                    context=connection.context(msg),
                    blocking=True,
                    return_response=True,
                )
        except Exception:  # noqa: BLE001 - providers may expose URLs in errors
            _LOGGER.warning("Babyphone music search failed")
            return None
        found: list[dict[str, str]] = []
        groups = MUSIC_TYPES.values() if query else ("items",)
        for item in (item for key in groups for item in _items(result, key)):
            uri, name = item.get("uri"), item.get("name")
            if isinstance(uri, str) and uri and isinstance(name, str):
                kind = str(item.get("media_type", "playlist"))
                found.append({"uri": uri, "name": name, "type": kind})
                artists = _items(item, "artists")
                if artists and isinstance(artists[0].get("name"), str):
                    found[-1]["artist"] = artists[0]["name"]
        return found

    async def stop_music(self) -> None:
        """Drain in-flight commands and detached timers before entry unload."""
        await asyncio.gather(*(speaker.stop() for speaker in self.speakers.values()))

    def stop(self, source: str, expired: bool = False, *, failed: bool = False) -> None:
        """Revoke grants and close both ends, including pending captures.

        Only the sender may continue a session whose reconnect deadline expired.
        """
        if expired and self.manager.hass.is_stopping:
            return
        if source in self._lapsed:
            ended = self._lapsed[source]
            self._forget_lapsed(source, failed=failed)
            if not failed:
                self._failed.pop(source, None)
                if not expired:
                    self._all_clear(source, ended)
            self.checkpoint()
        if session := self.sessions.pop(source, None) or self._detached.pop(
            source, None
        ):
            session.music_state = None
            session.button = None
            for notice in session.notices.values():
                notice.cancel()
            session.notices.clear()
            for viewer in session.viewers.values():
                viewer.cancel()
            self.nursery.clear(session)
            self._end_talk(session, source)
            speaker = self.speakers.get(source)
            if (
                speaker
                and speaker.session is session
                and not (expired and speaker.timer)
            ):
                speaker.end()
            if session.unsubscribe:
                session.unsubscribe()
                session.unsubscribe = None
            for timer in session.timers.values():
                timer.cancel()
            session.timers.clear()
            session.hits.clear()
            for incident in session.ongoing.values():
                incident.close()
            session.ongoing.clear()
            if session.pending:
                session.pending.cancel()
                session.pending = None
            # SessionManager also calls stop while unloading a config entry.
            unloading = get_runtime_data(self.manager.hass) is None
            detached = self._detached.get(source) is session
            self.stats.checkpoint(session.usage, pause=True)
            if not detached and session.outage:
                session.outage.cancel()
                session.outage = None
            # It worked before and nobody stopped it, so the sender may return.
            lapsed = expired and session.sleeping and not unloading
            if not unloading:
                if session.incidents:
                    self._reviews[source] = session
                    self._send_alarms(source, session)
                if expired or failed:
                    if session.expires is None:
                        self.stats.record(
                            session.usage, dt_util.now().date().isoformat(), failures=1
                        )
                    if lapsed:
                        session.expires = session.expires or time() + LAPSED_KEEP
                        self._lapsed[source] = session
                    if session.warned:
                        self._failed[source] = session.sender_account(source)
                    self._warn(source, session)
                elif not detached:
                    session.down = False
                    self._failed.pop(source, None)
                    self._all_clear(source, session)
                if not (lapsed or detached):
                    self._heard(source, session, *session.unheard)
                self.checkpoint()
            for key in self._targets(session) | {source}:
                if lapsed and key == source:
                    continue
                action = "stop"
                if detached or (unloading and key != source):
                    action = "offline"
                elif (
                    unloading
                    and not session.server
                    and (session.ready or session.sleeping)
                ):
                    action = "suspend"
                self.send(
                    session,
                    key,
                    action,
                    source=source,
                    token=session.token,
                    failed=expired or failed,
                )
            if not unloading and self._current(source) is not session:
                self._retain_alarm(session)
            if not self.sessions and self.noise:
                self.noise.cancel()
                self.noise = None
                self.noise_source = None
            async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)

    def involves(self, station: str) -> bool:
        """True while the station sends or watches."""
        return station in self.sessions or any(
            station in session.viewers for session in self.sessions.values()
        )

    def disconnect(self, station: str, *, sleeping: bool = False) -> None:
        """Keep verified grants, but tear down the interrupted media path."""
        self._menus.pop(station, None)
        current = self.manager.get_station(station)
        if current and not current.is_remote and current.user_id:
            self._accounts[station] = current.user_id
        if lapsed := self._lapsed.get(station):
            lapsed.resuming = False
        session = self.sessions.get(station)
        if session and session.server:
            session = None
        if session and session.ready:
            self._end_talk(session, station, reason="offline")
            self.stats.checkpoint(session.usage, pause=True)
            session.sleeping = True
            session.ready = False
            session.battery = session.plugged_at = None
            # The sender panel is gone. Issue fresh tickets when it resumes.
            session.confirmations.clear()
            self._schedule_warning(station, session)
            session.pending = self.manager.hass.loop.call_later(
                RECONNECT_GRACE, self.stop, station, True
            )
            for connected in session.viewers.values():
                connected.sleeping = True
                connected.cancel()
            session.alone = False
            for key in session.targets:
                self.send(session, key, "offline", source=station, token=session.token)
            async_dispatcher_send(self.manager.hass, SIGNAL_MONITOR)
        elif session and session.sleeping:
            # A second disconnect invalidates ready without extending the deadline.
            session.resuming = False
        elif session:
            self.stop(station, failed=True)
        for source, session in self.sessions.items():
            if pending := session.confirmations.pop(station, None):
                self.send(
                    session,
                    source,
                    "cancel_confirm",
                    peer=station,
                    token=session.token,
                    ticket=pending[0],
                )
            if (viewer := session.viewers.get(station)) and not viewer.sleeping:
                self._end_talk(session, source, station)
                viewer.sleeping = True
                self.send(session, source, "leave", peer=station, token=session.token)
                self._viewer_status(source, session)
                self._await_listeners(source, session, station)

    def _start_talk(
        self,
        session: Monitor,
        source: str,
        sender: str,
        volume: int | None = None,
    ) -> bool | str:
        """Let one connected viewer speak. Only this pauses the detection."""
        viewer = session.viewers.get(sender)
        if not session.ready or not viewer or viewer.sleeping or not viewer.voice:
            return False
        loop = self.manager.hass.loop
        if session.talker or loop.time() < session.talk_rest:
            return "busy"
        session.talker = sender
        session.talk_timer = loop.call_later(
            TALK_SECONDS, self._expire_talk, session, source
        )
        self.send(
            session,
            source,
            "talk",
            peer=sender,
            token=session.token,
            seconds=TALK_SECONDS,
            quiet=TALK_QUIET,
            **({"volume": volume} if volume else {}),
        )
        if speaker := self.speakers.get(source):
            self.manager.hass.async_create_task(speaker.adjust(None))
        return True

    def _expire_talk(self, session: Monitor, source: str) -> None:
        # The detection gets a moment before anyone can pause it again.
        session.talk_rest = self.manager.hass.loop.time() + TALK_REST
        self._end_talk(session, source, reason="expired")

    def _end_talk(
        self,
        session: Monitor,
        source: str,
        sender: str | None = None,
        *,
        reason: str = "",
    ) -> None:
        """Resume the detection. A given viewer can only end its own turn."""
        talker = session.talker
        if not talker or (sender and sender != talker):
            return
        session.talker = None
        if session.talk_timer:
            session.talk_timer.cancel()
            session.talk_timer = None
        self.send(session, source, "talk_end", token=session.token, quiet=TALK_QUIET)
        if reason:
            self.send(
                session,
                talker,
                "talk_end",
                source=source,
                token=session.token,
                reason=reason,
            )
        if speaker := self.speakers.get(source):
            self.manager.hass.async_create_task(speaker.relax())

    async def _watch(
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
            viewer.cancel()
            del session.viewers[sender]
            viewer = None
        token = session.token
        if msg["action"] == "resume":
            if not viewer and not self._can_open_link(source, session, sender, owner):
                return False
            if session.sleeping:
                return "offline"
        if not session.ready:
            return False
        if {"phone", "push_actions", "critical", "critical_volume"} & msg.keys():
            if (
                not viewer
                or ("phone" in msg) == ("critical" in msg)
                or ("critical_volume" in msg and not msg.get("critical"))
                or ("push_actions" in msg and not msg.get("phone"))
            ):
                return False
            await self._load_choices()
            async with self._receiver_lock:
                if (
                    self.sessions.get(source) is not session
                    or not session.ready
                    or self._owner(session, sender) != owner
                    or session.viewers.get(sender) is not viewer
                ):
                    return False
                # Alerts in flight must only see choices that have been saved.
                if "phone" in msg:
                    choices = self._phone_choices.get(source, {}).copy()
                    if phone := msg["phone"]:
                        registration = self._phones(owner).get(phone)
                        if not registration:
                            return False
                        key = registration[1]
                        if "push_actions" in msg and not self._selected(
                            source, session, owner, key
                        ):
                            return False
                        choices[owner] = {
                            "sender": session.sender_account(source),
                            "device": sha256(key.encode()).hexdigest(),
                            "actions": msg.get("push_actions", False),
                        }
                    else:
                        choices.pop(owner, None)
                    updated = {**self._phone_choices, source: choices}
                    await self._save_receivers(phones=updated)
                    self._phone_choices = updated
                else:
                    critical = self._critical.copy()
                    if msg["critical"] is None:
                        critical.pop(owner, None)
                    elif msg["critical"]:
                        critical[owner] = {
                            "on": True,
                            "volume": msg.get("critical_volume", 1.0),
                        }
                    else:
                        critical[owner] = {"on": False}
                    await self._save_receivers(critical=critical)
                    self._critical = critical
            return True
        if not session.server and not self._owner(session, source):
            return False
        if not viewer:
            session.late.discard(sender)
            viewer = session.viewers[sender] = Viewer(owner)
        # Cards resolve the push link first and use resume even on an
        # explicit tap. Consume that intent only on a successful connection.
        self.night.viewed(
            owner,
            source,
            self._bind(session),
            resume_from=sender if msg["action"] == "resume" else None,
        )
        # A new connection always starts silent.
        self._end_talk(session, source, sender)
        heard = viewer.hears
        viewer.sleeping = viewer.voice = False
        viewer.talk = not session.server and msg.get("talk", False)
        # The card says when sound can arrive. Until then its time keeps running.
        viewer.media = not msg.get("probe", False)
        if viewer.media:
            self._listening(source, session, viewer)
        elif heard:
            self._await_listeners(source, session, sender)
        self._viewer_status(source, session)
        self._send_music_state(session, source, sender)
        if session.room:
            self.nursery.publish(source, session, sender)
        if session.learning and session.can_train(sender):
            self.send(session, sender, "learning", token=token)
        self.send(
            session,
            source,
            "watch",
            peer=sender,
            token=token,
            video=msg.get("video", True),
            **({"talk": True} if viewer.talk else {}),
        )
        if "video" not in msg:
            return True
        phones = self._phones(owner)
        saved = self._phone_choices.get(source, {}).get(owner)
        return {
            "push_actions": bool(
                saved
                and saved.get("actions")
                and any(
                    self._selected(source, session, owner, key)
                    for _, key in phones.values()
                )
            ),
            **({"paused": True} if session.paused else {}),
            **({"battery": issue} if (issue := session.battery_issue()) else {}),
            "phones": [
                {
                    "service": service,
                    "name": name,
                    "selected": self._selected(source, session, owner, key),
                }
                for service, (name, key) in phones.items()
            ],
            # Without an own choice (None) the main switch applies.
            "critical": self._critical.get(owner),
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
        if not self._restored.is_set():
            station = self.manager.get_station(sender)
            await self._ready()
            if self.manager.get_station(sender) is not station:
                return False
        if self._unread:
            station = self.manager.get_station(sender)
            await self._read_again()
            # Another connection may have taken over the station meanwhile.
            if self.manager.get_station(sender) is not station:
                return False
        view = msg.get("view")
        if action == "start" or (action == "list" and view):
            station = self.manager.get_station(sender)
            await self._load_receivers()
            if not station or self.manager.get_station(sender) is not station:
                return False
        if action == "list":
            if view == "settings":
                if not admin or not {"urgent", "own_devices"} & msg.keys():
                    return False
                await self._load_choices()
                async with self._receiver_lock:
                    self.urgent = msg.get("urgent", self.urgent)
                    self.own_devices = msg.get("own_devices", self.own_devices)
                    await self._save_receivers()
                if "own_devices" in msg:
                    self._apply_own_devices()
                return True
            if view == "late":
                for key, monitor in self.sessions.items():
                    if (
                        monitor.ready
                        and sender in monitor.late
                        and not monitor.owners.get(sender)
                    ):
                        self._invite(key, monitor, sender)
            link = msg.get("link")
            if link:
                for key, monitor in list(self.sessions.items()):
                    if (
                        monitor.link == link
                        and self._admit(key, monitor, sender)
                        and monitor.remember_receivers
                    ):
                        await self._remember(key, monitor)
            else:
                for key, monitor in self.sessions.items():
                    if monitor.ready:
                        self._join(key, monitor, sender)
            sources = {
                key: s.token
                for key, s in self.sessions.items()
                if (s.server or sender in s.targets)
                and (view != "late" or sender in s.late)
                and (owner := self._owner(s, sender))
                and (
                    (not link and s.ready)
                    or (link == s.link and self._can_open_link(key, s, sender, owner))
                )
            }
            if link:
                for key in sources:
                    monitor = self.sessions[key]
                    if owner := self._owner(monitor, sender):
                        self.night.opening(owner, sender, self._bind(monitor))
            return self._menu(sender, sources) if view == "menu" else sources
        if action == "alarms":
            return {
                key: {"token": monitor.token, "alarms": alarms}
                for key, monitor in (self._reviews | self.sessions).items()
                if (alarms := self._alarms(key, monitor, sender))
            }
        token = msg.get("token")
        if not token:
            return False
        if action in ("review", "feedback"):
            source = msg.get("source", sender)
            if not (reviewed := self._reviewed(source, token)):
                return False
            ids = msg.get("ids") or [msg.get("alert_id")]
            if action == "feedback" and "label" not in msg:
                return False
            return await self._rate(
                source,
                reviewed,
                [
                    incident
                    for key in dict.fromkeys(ids)
                    if (incident := reviewed.incidents.get(key))
                    and self._may_rate(source, reviewed, sender, incident.profile)
                ],
                msg.get("label"),
            )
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
        if not session and action in ("resume", "leave") and source != sender:
            self._prune_lapsed()
            # A waiting viewer keeps warning and joins once the sender is back.
            session = self._detached.get(source) or self._lapsed.get(source)
        lapsed = False
        if not session and source == sender and action in ("resume", "ready", "stop"):
            self._prune_lapsed()
            session = self._lapsed.get(source)
            lapsed = session is not None
        if not session or session.token != token:
            return False
        if sender == source and session.server:
            if session.server is not server:
                return False
        elif not (owner := self._owner(session, sender)):
            return False
        elif sender != source and action in ("watch", "resume"):
            return await self._watch(session, source, sender, owner, msg)
        if lapsed and action != "stop":
            if msg.get("probe") or (action == "ready" and not session.resuming):
                return False
            self._revive(source, session)
        if action == "talk":
            return self._start_talk(session, source, sender, msg.get("volume"))
        if action == "talk_end":
            # The sender ends it if its browser refuses to play sound.
            if sender == source:
                self._end_talk(session, source, reason="blocked")
            else:
                self._end_talk(session, source, sender)
            return True
        if action in ("music_command", "music_state"):
            return self._music_signal(session, source, sender, msg)
        if action == "weights":
            if sender != source or not (session.learning and session.ready):
                return False
            async with self.lock:
                return self._heads(await self.store.async_load() or {})
        if sender == source and action == "examples" and msg.get("alert_id"):
            incident = session.incidents.get(msg["alert_id"])
            if not incident or incident.frames or not valid_frames(msg.get("frames")):
                return False
            incident.frames = [array("f", frame) for frame in msg["frames"]]
            return True
        if (
            session.ready
            and "baby" in session.options["detect"]
            and self._may_rate(source, session, sender, "baby")
        ):
            if action == "missed":
                return self.feedback(source, session, True)
            if (
                sender == source
                and action == "examples"
                and session.ticket
                and msg.get("ticket") == session.ticket
            ):
                session.ticket = None
                frames = msg.get("frames", [])
                if not valid_frames(frames):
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
                self.stop(source, failed=msg.get("failed", False))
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
                self.checkpoint()
                self._invite(source, session, peer)
                if session.remember_receivers:
                    await self._remember(source, session)
                return True
            if action == "leave" and peer in session.viewers:
                self._drop(source, session, peer)
                session.removed.add(peer)
                self.checkpoint()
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
            if action == "battery":
                if not session.ready or "battery" not in msg:
                    return False
                self._battery(source, session, msg["battery"])
                return True
            if action == "room":
                if not session.ready or "room" not in msg:
                    return False
                return self.nursery.configure(source, session, msg["room"])
            if action == "lamp":
                if not session.ready or "on" not in msg:
                    return False
                return await self.nursery.lamp(
                    source, session, sender, msg["on"], msg.get("minutes", 0)
                )
            if action == "resume":
                if msg.get("probe"):
                    return True
                if not session.sleeping or session.resuming:
                    return False
                session.learning = (
                    admin
                    and not set(RATED).isdisjoint(session.options["detect"])
                    and session.options.get("learning", True)
                )
                session.resuming = True
                self._request_capture(sender, session)
                return True
            if action == "ready" and session.ready and "paused" in msg:
                if session.paused != msg["paused"]:
                    self._detection(source, session, msg["paused"])
                    for key, connected in session.viewers.items():
                        if not connected.sleeping:
                            self.send(
                                session,
                                key,
                                "detection",
                                source=source,
                                token=token,
                                paused=session.paused,
                            )
                return True
            if action == "ready" and (session.pending or session.sleeping):
                if session.sleeping and not session.resuming:
                    return False
                session.resuming = False
                if session.pending:
                    session.pending.cancel()
                    session.pending = None
                session.ready = True
                session.quieter = msg.get("quieter", False)
                session.usage.name = self._source_name(source)
                self.stats.ready(session.usage)
                if session.sleeping and not session.unsubscribe:
                    self._track_sensors(source, session)
                self._detection(source, session, msg.get("paused", False))
                for key in self.manager._local_ids():
                    self._join(source, session, key)
                # The start page of every receiver shows what is running.
                for key in session.targets:
                    self.send(session, key, "online", source=source, token=token)
                for key in session.late:
                    self._invite(source, session, key)
                resumed = session.sleeping
                if resumed:
                    session.sleeping = False
                    self._viewer_status(source, session)
                    self._await_listeners(source, session)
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
            if action == "leave" and viewer:
                # Also while the sender is away.
                if viewer.listening and not msg.get("failed", False):
                    self._goodbye(source, session, viewer)
                    self.checkpoint()
                if not session.ready:
                    viewer.sleeping = True
            if not session.ready:
                return False
            if not viewer or viewer.sleeping:
                return False
            # Only the sender reports its detection.
            if action == "ready" and "paused" not in msg:
                viewer.media = True
                self._listening(source, session, viewer)
                self._viewer_status(source, session)
                return True
            if action == "lamp" and "on" in msg:
                return await self.nursery.lamp(
                    source, session, sender, msg["on"], msg.get("minutes", 0)
                )
            if action not in ("answer", "leave"):
                return False
            if action == "leave":
                self._end_talk(session, source, sender)
                viewer.sleeping = True
                self._viewer_status(source, session)
                self._await_listeners(source, session, sender)
        if action in ("offer", "answer") and not msg.get("sdp"):
            return False
        if (
            action != "leave"
            and not (session.server and peer == source)
            and not self._owner(session, peer)
        ):
            return False
        voice = {}
        if action == "offer" and viewer.talk and msg.get("talk"):
            viewer.voice = True
            voice["talk"] = True
        self.send(
            session, peer, action, peer=sender, token=token, sdp=msg.get("sdp"), **voice
        )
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
            self._heard_again(source, session, profile)
        if now < session.cooldowns.get(profile, 0):
            if trigger != "level":
                async_dispatcher_send(hass, SIGNAL_MONITOR)
            return
        session.cooldowns[profile] = now + opts["cooldown"]
        self.stats.record(
            session.usage, dt_util.now().date().isoformat(), alarms={profile: 1}
        )
        if self.noise:
            self.noise.cancel()
        self.noise_source = trigger
        self.noise = hass.loop.call_later(5, self._clear_noise)
        async_dispatcher_send(hass, SIGNAL_MONITOR)
        alert_id = None
        if (
            profile in RATED
            and session.learning
            and session.ready
            and trigger == "yamnet"
        ):
            alert_id = self._incident(source, session, profile, seconds or 1)
        recipients = (
            self._targets(session)
            if session.server
            else session.targets.intersection(opts["targets"])
        )
        cry = profile == "baby" and trigger == "yamnet"
        button = None
        if cry:
            # Retire the previous action before any lookup can yield.
            if session.ready and not session.server and not session.down:
                music = session.music_state
                if not music or not music["playing"]:
                    button = Button("lullaby")
                elif session.quieter:
                    button = Button("quieter")
            session.button = button
        routes = any(opts.get(k) for k in ("phones", "echo", "watch"))
        duty = None
        if profile == "baby" and (routes or self._phone_choices.get(source)):
            duty = self.night.on_duty()
        night_id = None
        if duty is not None:
            # Before the first await: "go" counts from the first moment
            night_id = self.night.hold(
                source,
                self._bind(session),
                trigger,
                self._alarm_users(session, recipients, opts),
                rating=alert_id,
            )
        for key in recipients:
            self.send(
                session,
                key,
                "alert",
                profile=profile,
                alert_id=alert_id,
                source=source,
                token=session.token,
                trigger=trigger,
                live=session.ready,
                held=bool(duty and self._held(key, duty)),
                **({"night_id": night_id} if night_id else {}),
            )
        if not self._loaded:
            # Without the stored choices an own "off" would be ignored.
            with suppress(HomeAssistantError):
                await self._load_choices()
        if not routes and not self._phone_choices.get(source):
            return
        message, data, strings = await self._compose(source, session, profile, trigger)
        if self.sessions.get(source) is not session:
            return
        delivered = await self._deliver(
            source,
            session,
            recipients,
            opts,
            message,
            data,
            self._rating_actions(alert_id, strings),
            cry_strings=strings if cry else None,
            button=button,
            only=duty,
        )
        if night_id is not None and not delivered:
            self.night.now(night_id)

    @staticmethod
    def _rating_actions(
        alert_id: str | None, strings: dict[str, str]
    ) -> list[dict[str, str]]:
        return (
            [
                {
                    "action": f"{PUSH_PREFIX}{choice}_{alert_id}",
                    "title": strings[f"component.{DOMAIN}.common.babyphone_{choice}"],
                }
                for choice in ("yes", "no")
            ]
            if alert_id
            else []
        )

    def _held(self, key: str, duty: str) -> bool:
        """Only a card that clearly belongs to somebody off duty stays silent.

        Clearly: its account is the account of exactly one person. Shared
        devices with an account of their own ring at once: in doubt loud.
        """
        station = self.manager.get_station(key)
        if not station or station.is_remote or not station.user_id:
            return False
        user = station.user_id
        people = self.manager.hass.states.async_all("person")
        return user != duty and (
            sum(state.attributes.get("user_id") == user for state in people) == 1
        )

    @staticmethod
    def _bind(session: Monitor) -> str:
        """Ties a held alarm to this session, across a restart, without its token."""
        # The card can reuse a token. The monitor link is generated here and
        # restored with the session, even when the server app reconnects.
        return sha256(session.link.encode()).hexdigest()[:32]

    @staticmethod
    def _alarm_routes(session: Monitor) -> dict[str, object]:
        """Only the recipients and grants needed to deliver a pending alarm."""
        opts = session.settings("baby")
        targets = sorted(session.targets.intersection(opts["targets"]))
        source = session.usage.source
        owners = {key: session.owners.get(key, "") for key in targets}
        owners[source] = session.sender_account(source)
        options: dict[str, object] = {"targets": targets}
        for key in ("phones", "echo", "watch", "camera"):
            if key in opts:
                options[key] = (
                    sorted(opts[key]) if key in ("phones", "echo") else opts[key]
                )
        return {
            "owners": owners,
            "users": sorted(session.users),
            "server_owner": session.server_owner,
            "options": options,
        }

    def _retain_alarm(self, session: Monitor) -> None:
        """A stop or changed app registration must not redirect a pending alarm."""
        bind = self._bind(session)
        if self.night.bound(bind):
            self._parting[bind] = session
            self.night.detach(bind, self._alarm_routes(session))

    def _alarm_monitor(self, source: str, bind: str) -> Monitor | None:
        session = self._current(source)
        if session and self._bind(session) == bind:
            return session
        if bind in self._parting:
            return self._parting[bind]
        if not (routes := self.night.routes(bind)):
            return None
        try:
            data = ALARM_ROUTES(routes)
        except vol.Invalid:
            return None
        if source not in data["owners"]:
            return None
        server = data["server_owner"]
        session = Monitor(
            "",
            set(data["options"]["targets"]),
            {**data["options"], "profiles": {}},
            data["owners"],
            MonitorUsage(source, source),
            users=set(data["users"]),
            server_owner=server,
            server_source=source if server else "",
            link="",
        )
        self._parting[bind] = session
        return session

    def _alarm_camera(self, source: str, bind: str) -> str | None:
        """None denies access when the original session cannot be verified."""
        session = self._alarm_monitor(source, bind)
        return str(session.options.get("camera", "")) if session else None

    def _release_monitor(self, bind: str) -> None:
        self._parting.pop(bind, None)

    def _phone_owners(self) -> dict[str, str]:
        """Only unambiguous services grant access to an alarm."""
        registrations: dict[str, set[str | None]] = {}
        for target in phone_targets(self.manager.hass):
            registrations.setdefault(target.service, set()).add(target.user_id)
        return {
            service: user
            for service, users in registrations.items()
            if len(users) == 1
            for user in users
            if user
        }

    def _alarm_users(
        self, session: Monitor, recipients: set[str], opts: dict[str, Any]
    ) -> set[str]:
        """The accounts an alarm goes to: only they may confirm it."""
        phones = set(opts.get("phones", []))
        users = session.users | {session.owners.get(key, "") for key in recipients}
        users |= {
            user for service, user in self._phone_owners().items() if service in phones
        }
        users.discard("")
        return users

    def _wake(
        self,
        source: str,
        session: Monitor,
        keys: set[str],
        trigger: str,
        night_id: str,
    ) -> None:
        """The silent alarm on these cards becomes loud."""
        for key in keys:
            self.send(
                session,
                key,
                "alert",
                profile="baby",
                alert_id=None,
                source=source,
                token=session.token,
                trigger=trigger,
                live=session.ready and self.sessions.get(source) is session,
                held=False,
                escalated=True,
                night_id=night_id,
            )

    async def _compose(
        self, source: str, session: Monitor, profile: str, trigger: str
    ) -> tuple[str, dict[str, Any], dict[str, str]]:
        """Push text and data of an alarm, with the link to the live view."""
        hass = self.manager.hass
        opts = session.settings(profile)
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
        data: dict[str, Any] = (
            critical_push_data()
            if self._loaded
            and self.urgent
            and profile == "baby"
            and trigger == "yamnet"
            else {"push": {"interruption-level": "time-sensitive"}}
        )
        if self._current(source) is session and (
            opts.get("phones") or self._phone_choices.get(source)
        ):
            link = await self._link(session)
            data.update(url=link, clickAction=link)
        return message, data, strings

    async def _escalate(
        self, night_id: str, source: str, bind: str, trigger: str
    ) -> bool:
        """Nobody confirmed the alarm in time: it goes to everybody, loud.

        Only the session the alarm came from, never a later one of the same
        sender. False keeps the alarm: it is tried again.
        """
        session = self._alarm_monitor(source, bind)
        if session is None:
            _LOGGER.warning("Night shift alarm without its monitor")
            return False
        opts = session.settings("baby")
        # A sender of the app resolves its receivers by account, also while away
        recipients = (
            self._targets(session)
            if session.server_owner
            else session.targets.intersection(opts["targets"])
        )
        message, data, strings = await self._compose(source, session, "baby", trigger)
        if not self.night.pending(night_id):
            return False
        if self.night.wake_once(night_id):
            self._wake(source, session, recipients, trigger, night_id)
        rating = self.night.rating(night_id)
        if rating and (
            rating not in session.incidents
            or self._reviewed(source, session.token) is not session
        ):
            rating = None
        return await self._deliver(
            source,
            session,
            recipients,
            opts,
            message,
            data,
            self._rating_actions(rating, strings),
            cry_strings=strings if trigger == "yamnet" else None,
            button=session.button,
        )

    def _buttons(
        self, button: Button | None, strings: dict[str, str], link: str
    ) -> list[dict[str, str]]:
        """The link stays valid for the session, the music action for one alert."""
        prefix = f"component.{DOMAIN}.common.babyphone_"
        buttons = [{"action": "URI", "title": strings[prefix + "view"], "uri": link}]
        if button:
            buttons.append(
                {
                    "action": f"{BUTTON_PREFIX}{button.choice}_{button.key}",
                    "title": strings[prefix + button.choice],
                }
            )
        return buttons

    def _cry_data(self, data: dict[str, Any], owner: str) -> dict[str, Any]:
        """An account's own choice replaces the main switch for the cry alert."""
        choice = self._critical.get(owner)
        if choice is None:
            return data
        base = {
            k: v
            for k, v in data.items()
            if k not in ("push", "channel", "priority", "ttl")
        }
        if not choice["on"]:
            return {**base, "push": {"interruption-level": "time-sensitive"}}
        loud = critical_push_data()
        loud["push"]["sound"]["volume"] = choice["volume"]
        return {**base, **loud}

    async def _push_allowed(
        self, session: Monitor, owner: str, recipients: set[str]
    ) -> bool:
        """The account may see this session, from a station it owns here."""
        user = await self.manager.hass.auth.async_get_user(owner)
        if not user or not user.is_active:
            return False
        if (camera := session.options.get("camera")) and not (
            user.permissions.check_entity(camera, POLICY_READ)
        ):
            return False
        return owner in session.users or any(
            session.owners.get(key) == owner
            and key in session.targets
            and (
                not (station := self.manager.get_station(key))
                or (not station.is_remote and station.user_id == owner)
            )
            for key in recipients
        )

    async def _button(self, choice: str, key: str, owner: str | None) -> None:
        """Once per alert, only for an account that got it, while it is current."""
        for source, session in self.sessions.items():
            button = session.button
            if not button or button.key != key:
                continue
            if not owner or choice != button.choice:
                return
            # A shift can end while the first push is still in flight.
            while owner not in button.owners and (pending := button.pending.get(owner)):
                await asyncio.gather(*(event.wait() for event in pending))
            if (
                owner not in button.owners
                or not await self._push_allowed(
                    session, owner, set(session.settings("baby")["targets"])
                )
                or not self.manager.access.allows(owner, BABYPHONE)
                # Switching phones or withdrawing consent retires the action.
                or button.owners[owner]
                is not self._phone_choices.get(source, {}).get(owner)
                or not any(
                    self._selected(source, session, owner, phone)
                    for _, phone in self._phones(owner).values()
                )
                or self.sessions.get(source) is not session
                or session.button is not button
                or not session.ready
            ):
                return
            session.button = None
            if choice == "lullaby":
                self.send(
                    session,
                    source,
                    "music_command",
                    token=session.token,
                    command="play",
                )
            elif (
                session.quieter and (music := session.music_state) and music["playing"]
            ):
                if music["sound"] == "speaker":
                    speaker = self.speakers.get(source)
                    if speaker and speaker.session is session:
                        await speaker.quieter()
                    return
                # A step, no level: the slider there may already be lower.
                self.send(
                    session,
                    source,
                    "music_command",
                    token=session.token,
                    command="quieter",
                    step=QUIETER_STEP,
                )
            return

    async def _link(self, session: Monitor) -> str:
        """Open the live view of this monitor from a push."""
        path = None
        try:
            async with asyncio.timeout(5):
                path = await async_card_path(self.manager.hass)
        except Exception as err:  # noqa: BLE001 - optional deep link
            _LOGGER.warning("Baby monitor link unavailable (%s)", type(err).__name__)
        return f"{path or CARD_DASHBOARD_PATH}?ca_babyphone={session.link}"

    async def _deliver(
        self,
        source: str,
        session: Monitor,
        recipients: set[str],
        opts: dict[str, Any],
        message: str,
        data: dict[str, Any],
        actions: list[dict[str, str]] | None = None,
        *,
        cry_strings: dict[str, str] | None = None,
        button: Button | None = None,
        accounts: set[str] | None = None,
        only: str | None = None,
    ) -> bool:
        """Isolate providers. True if at least one of them took the message.

        With only, just the phones of that user: no watch, no Echo.
        """
        hass = self.manager.hass
        phones = set(opts.get("phones", []))
        if only is not None:
            # A service name shared by phones of several accounts is no
            # phone of the one on duty: in doubt everybody
            registrations = self._phone_owners()
            phones = {phone for phone in phones if registrations.get(phone) == only}

        async def send(domain: str, service: str, **payload: Any) -> bool:
            try:
                async with asyncio.timeout(10):
                    if domain == "echo":
                        return bool(await async_announce(hass, opts["echo"], message))
                    elif domain == "mobile_app":
                        return await viewer_push(service)
                    else:
                        await hass.services.async_call(
                            domain,
                            service,
                            {"message": message, **payload},
                            blocking=True,
                        )
            except Exception as err:  # noqa: BLE001 - providers can echo private data
                _LOGGER.warning("Baby monitor alert failed (%s)", type(err).__name__)
                return False
            return True

        async def viewer_push(owner: str) -> bool:
            # A selected device can receive alerts even with its browser closed.
            if not await self._push_allowed(session, owner, recipients):
                return False
            for service, (_, key) in self._phones(owner).items():
                if service in phones or not self._selected(source, session, owner, key):
                    continue
                choice = self._phone_choices[source][owner]
                own = dict(self._cry_data(data, owner) if cry_strings else data)
                if (
                    cry_strings
                    and choice.get("actions")
                    and self.manager.access.allows(owner, BABYPHONE)
                    and self.sessions.get(source) is session
                    and session.ready
                    and not session.down
                    and session.button is button
                ):
                    own["actions"] = self._buttons(button, cry_strings, data["url"])
                    if camera := session.options.get("camera"):
                        own["image"] = f"/api/camera_proxy/{camera}"
                pending = None
                if button and "actions" in own:
                    pending = asyncio.Event()
                    button.pending.setdefault(owner, set()).add(pending)
                try:
                    await hass.data["mobile_app"]["notify"].async_send_message(
                        message, target=[key], data=own
                    )
                    if button and pending:
                        button.owners[owner] = choice
                finally:
                    if button and pending:
                        button.pending[owner].remove(pending)
                        if not button.pending[owner]:
                            del button.pending[owner]
                        pending.set()
                return True
            return False

        # An own choice also counts for a phone that is set up as a service target.
        chosen = {
            service: self._cry_data(data, owner)
            for owner in (self._critical if cry_strings and phones else ())
            for service in self._phones(owner)
        }
        # Only service targets can submit training feedback.
        extra = {"actions": actions} if actions else {}
        routes = [
            send("notify", phone, data={**chosen.get(phone, data), **extra})
            for phone in phones
        ]
        if only is None and (watch := opts.get("watch")):
            routes.append(send("xplora_watch", "send_message", entity_id=[watch]))
        if only is None and opts.get("echo"):
            routes.append(send("echo", ""))
        owners = accounts or (
            session.users | {session.owners.get(k, "") for k in recipients}
        )
        if only is not None:
            owners = owners & {only}
        routes.extend(
            send("mobile_app", owner)
            for owner in owners.intersection(self._phone_choices.get(source, {}))
        )
        return any(await asyncio.gather(*routes))
