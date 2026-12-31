"""Announce calls and messages on Echo devices through Alexa Media Player."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, time as dt_time
import logging
from typing import Any

from homeassistant.components.media_player.const import MediaPlayerEntityFeature
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from .const import CONF_ANNOUNCE_QUIET_FROM, CONF_ANNOUNCE_QUIET_TO

_LOGGER = logging.getLogger(__name__)

ALEXA_NOTIFY_DOMAIN = "notify"
ALEXA_GENERIC_SERVICE = "alexa_media"
CONF_XPLORA_ANNOUNCE = "xplora_announce"
_MAX_TEXT = 300


class _SafeDict(dict[str, str]):
    """Leave unknown placeholders as they are instead of failing."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render_text(template: str, values: dict[str, str]) -> str:
    """Fill {anrufer}, {ziel} and {art}; a broken template falls back to plain."""
    try:
        text = template.format_map(_SafeDict(values))
    except (ValueError, IndexError):
        text = template
    return " ".join(text.split())[:_MAX_TEXT]


def _parse_time(value: Any) -> dt_time | None:
    if not value:
        return None
    try:
        parsed = dt_time.fromisoformat(str(value))
        return parsed if parsed.tzinfo is None else None
    except ValueError:
        return None


def in_quiet_time(start: Any, end: Any, now: datetime | None = None) -> bool:
    """True inside the quiet window; the window may run past midnight."""
    begin, finish = _parse_time(start), _parse_time(end)
    if begin is None or finish is None or begin == finish:
        return False
    current = (now or dt_util.now()).time()
    if begin < finish:
        return begin <= current < finish
    return current >= begin or current < finish


async def async_announce(
    hass: HomeAssistant,
    entities: list[str],
    message: str,
    *,
    private_message: bool = False,
    call: Callable[[str, str, dict[str, object]], Awaitable[None]] | None = None,
) -> int:
    """Speak the message on the given Echo media players; returns how many got it."""
    if not entities or not message:
        return 0

    async def send(service: str, targets: list[str] | None = None) -> None:
        payload: dict[str, object] = {"message": message, "data": {"type": "announce"}}
        if targets:
            payload["target"] = targets
        if call is not None:
            await call(ALEXA_NOTIFY_DOMAIN, service, payload)
        else:
            await hass.services.async_call(
                ALEXA_NOTIFY_DOMAIN, service, payload, blocking=private_message
            )

    done = 0
    generic: list[str] = []
    for entity_id in entities:
        if not entity_id.startswith("media_player."):
            continue
        service = f"alexa_media_{entity_id.split('.', 1)[1]}"
        if hass.services.has_service(ALEXA_NOTIFY_DOMAIN, service):
            try:
                await send(service)
                done += 1
            except Exception as err:  # noqa: BLE001 - a dead Echo must not break the call
                _LOGGER.warning("Echo announcement failed (%s)", type(err).__name__)
        else:
            generic.append(entity_id)
    if generic and hass.services.has_service(
        ALEXA_NOTIFY_DOMAIN, ALEXA_GENERIC_SERVICE
    ):
        try:
            await send(ALEXA_GENERIC_SERVICE, generic)
            done += len(generic)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Echo announcement failed (%s)", type(err).__name__)
    elif generic:
        _LOGGER.warning("Alexa Media Player not available")
    return done


VOLUME_ENABLED = "announce_volume_enabled"
VOLUME_DAY = "announce_volume_day"
VOLUME_MIN = "announce_volume_min"
VOLUME_START = "announce_volume_start"
VOLUME_EXCEPTIONS = "announce_volume_exceptions"
VOLUME_ECHOS = "announce_volume_echos"
ANNOUNCEMENT_KINDS = ("audio", "video", "conference", "xplora")
VOLUME_DEFAULTS = {VOLUME_DAY: 6, VOLUME_MIN: 3, VOLUME_START: "18:00:00"}


def _valid_levels(day: Any, minimum: Any) -> bool:
    return type(day) is int and type(minimum) is int and 1 <= minimum <= day <= 10


def volume_exceptions(options: Mapping[str, Any]) -> list[str]:
    """Keep only explicitly selected announcement kinds."""
    kinds = options.get(VOLUME_EXCEPTIONS)
    if not isinstance(kinds, list):
        return []
    return [kind for kind in ANNOUNCEMENT_KINDS if kind in kinds]


def echo_levels(options: Mapping[str, Any]) -> dict[str, dict[str, int]]:
    """Ignore invalid pairs without losing the shared schedule."""
    levels = options.get(VOLUME_ECHOS)
    if not isinstance(levels, Mapping):
        return {}
    return {
        entity: {VOLUME_DAY: pair[VOLUME_DAY], VOLUME_MIN: pair[VOLUME_MIN]}
        for entity, pair in levels.items()
        if isinstance(entity, str)
        and isinstance(pair, Mapping)
        and _valid_levels(pair.get(VOLUME_DAY), pair.get(VOLUME_MIN))
    }


def _seconds(value: dt_time) -> int:
    return value.hour * 3600 + value.minute * 60 + value.second


@dataclass(frozen=True)
class VolumePlan:
    """Daily schedule in local wall time, independent of DST offsets."""

    day: int
    minimum: int
    start: dt_time
    quiet_from: dt_time | None
    quiet_to: dt_time | None
    exceptions: frozenset[str]
    echos: dict[str, dict[str, int]]

    @classmethod
    def from_options(cls, options: Mapping[str, Any]) -> VolumePlan | None:
        """Reject incomplete or corrupt schedules without changing quiet hours."""
        if options.get(VOLUME_ENABLED) is not True:
            return None
        day, minimum = options.get(VOLUME_DAY), options.get(VOLUME_MIN)
        raw_start = options.get(VOLUME_START)
        start = _parse_time(raw_start) if isinstance(raw_start, str) else None
        if (
            day is None
            or minimum is None
            or not _valid_levels(day, minimum)
            or start is None
        ):
            return None
        begin = _parse_time(options.get(CONF_ANNOUNCE_QUIET_FROM))
        end = _parse_time(options.get(CONF_ANNOUNCE_QUIET_TO))
        if in_quiet_time(begin, end, datetime.combine(datetime.min, start)):
            return None
        return cls(
            day,
            minimum,
            start,
            begin,
            end,
            frozenset(volume_exceptions(options)),
            echo_levels(options),
        )

    def level(self, now: datetime, *, entity: str = "", kind: str = "") -> int | None:
        """Return no level during quiet hours."""
        if in_quiet_time(self.quiet_from, self.quiet_to, now):
            return None
        levels = self.echos.get(entity, {})
        day = levels.get(VOLUME_DAY, self.day)
        minimum = levels.get(VOLUME_MIN, self.minimum)
        if kind in self.exceptions:
            return day
        reset = 0
        if self.quiet_from and self.quiet_to and self.quiet_from != self.quiet_to:
            reset = _seconds(self.quiet_to)
        current = (_seconds(now.time()) - reset) % 86400
        start = (_seconds(self.start) - reset) % 86400
        if current < start:
            return day
        return max(minimum, day - 1 - (current - start) // 3600)


def _idle_volume(state: State | None) -> float | None:
    """Only take control of an idle, unmuted single speaker."""
    if state is None or state.state != "idle":
        return None
    attrs = state.attributes
    volume: float | None = attrs.get("volume_level")
    features = attrs.get("supported_features")
    if (
        not isinstance(features, int)
        or not features & MediaPlayerEntityFeature.VOLUME_SET
        or attrs.get("is_volume_muted") is not False
        or attrs.get("dnd_state")
        or attrs.get("do_not_disturb")
        or attrs.get("group_members")
        or attrs.get("is_volume_group")
        or attrs.get("device_class") == "group"
        or volume is None
        or type(volume) not in (int, float)
        or not 0 < volume <= 1
    ):
        return None
    return volume


async def _speak_and_wait(
    hass: HomeAssistant, entity: str, message: str, stopped: asyncio.Event
) -> None:
    async with asyncio.timeout(3):
        sent = await async_announce(hass, [entity], message, private_message=True)
    # Notify confirms submission only. Allow time for chime and speech.
    if sent:
        await _wait_for_speech(message, stopped)


async def _temporary_volume(
    hass: HomeAssistant,
    entity: str,
    play: Callable[[], Awaitable[None]],
    target: float,
    allowed: Callable[[], bool],
) -> None:
    """Observe every transition, including a manual change back to our target."""
    original = _idle_volume(hass.states.get(entity))
    if original is None:
        return
    if original == target:
        await play()
        return

    changed = asyncio.Event()
    reached = interrupted = False

    @callback
    def observe(event: Event[EventStateChangedData]) -> None:
        nonlocal reached, interrupted
        value = _idle_volume(event.data["new_state"])
        if value == target:
            reached = True
        elif reached or value != original:
            interrupted = True
        changed.set()

    async def write(value: float) -> None:
        async with asyncio.timeout(2):
            await hass.services.async_call(
                "media_player",
                "volume_set",
                {"entity_id": entity, "volume_level": value},
                blocking=True,
            )
            while _idle_volume(hass.states.get(entity)) != value:
                if interrupted:
                    return
                changed.clear()
                await changed.wait()

    unsubscribe = async_track_state_change_event(hass, [entity], observe)
    try:
        try:
            await write(target)
            if not interrupted and allowed():
                await play()
        finally:
            if not interrupted and _idle_volume(hass.states.get(entity)) == target:
                await write(original)
    finally:
        unsubscribe()


async def _wait_for_speech(message: str, stopped: asyncio.Event) -> None:
    try:
        async with asyncio.timeout(min(30, 2 + (len(message) + 11) // 12)):
            await stopped.wait()
    except TimeoutError:
        return  # Estimated speech time elapsed.


@dataclass
class _Announcement:
    message: str
    allowed: Callable[[], bool]
    summary: str | None
    kind: str


class ScheduledAnnouncements:
    """One worker per speaker, shared by automatic calls and watch messages."""

    def __init__(self, hass: HomeAssistant, plan: VolumePlan) -> None:
        self.hass = hass
        self.plan = plan
        self._locks: dict[str, asyncio.Lock] = {}
        self._slots = asyncio.Semaphore(4)
        self._workers: dict[str, asyncio.Task[None]] = {}
        self._pending: dict[str, _Announcement] = {}
        self._stopped = asyncio.Event()

    def submit(
        self,
        entities: list[str],
        message: str,
        allowed: Callable[[], bool],
        *,
        kind: str,
        summary: str | None = None,
    ) -> None:
        """Keep one waiting item per speaker, coalescing bursts of watch messages."""
        if self._stopped.is_set() or not message:
            return
        for entity in dict.fromkeys(entities):
            if not entity.startswith("media_player."):
                continue
            job = _Announcement(message, allowed, summary, kind)
            if entity in self._workers:
                waiting = self._pending.get(entity)
                if waiting and summary:
                    if not waiting.summary:
                        continue  # Keep a waiting call.
                    job.message = summary
                self._pending[entity] = job
                continue
            self._workers[entity] = self.hass.async_create_task(
                self._run(entity, job), eager_start=False
            )

    async def _run(self, entity: str, job: _Announcement) -> None:
        try:
            while not self._stopped.is_set():
                try:
                    async with (
                        self._locks.setdefault(entity, asyncio.Lock()),
                        self._slots,
                    ):
                        await self._deliver(entity, job)
                except Exception as err:  # noqa: BLE001 - isolate device failures
                    _LOGGER.warning(
                        "Scheduled announcement failed (%s)", type(err).__name__
                    )
                if entity not in self._pending:
                    break
                job = self._pending.pop(entity)
        finally:
            self._workers.pop(entity, None)
            self._pending.pop(entity, None)

    async def _deliver(self, entity: str, job: _Announcement) -> None:
        service = f"alexa_media_{entity.split('.', 1)[1]}"
        if not any(
            self.hass.services.has_service(ALEXA_NOTIFY_DOMAIN, name)
            for name in (service, ALEXA_GENERIC_SERVICE)
        ):
            return
        await self._play(
            entity,
            job.kind,
            job.allowed,
            lambda: _speak_and_wait(self.hass, entity, job.message, self._stopped),
        )

    async def async_play_arrival(
        self, entity: str, play: Callable[[], Awaitable[None]]
    ) -> None:
        """Serialize arrival playback with automatic calls on the same player."""
        async with self._locks.setdefault(entity, asyncio.Lock()), self._slots:
            await self._play(entity, "xplora", lambda: True, play)

    async def _play(
        self,
        entity: str,
        kind: str,
        allowed: Callable[[], bool],
        play: Callable[[], Awaitable[None]],
    ) -> None:
        def current_level() -> int | None:
            return self.plan.level(dt_util.now(), entity=entity, kind=kind)

        level = current_level()
        if self._stopped.is_set() or level is None or not allowed():
            return
        await _temporary_volume(
            self.hass,
            entity,
            play,
            level / 10,
            lambda: (
                not self._stopped.is_set() and allowed() and current_level() == level
            ),
        )

    async def async_stop(self) -> None:
        """Wake sleeping workers and let in-flight writes and restoration finish."""
        self._stopped.set()
        if self._workers:
            _, pending = await asyncio.wait(list(self._workers.values()), timeout=6)
            for task in pending:
                task.cancel()
