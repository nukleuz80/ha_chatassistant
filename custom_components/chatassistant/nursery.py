"""Night light and room climate of the nursery, shown and used by the parents.

The device in the nursery picks the entities under its own Home Assistant
permissions and shares them with the parents it lets in, like its picture.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
import logging
from math import ceil, isfinite
from time import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_OFF,
    STATE_ON,
    UnitOfTemperature,
)
from homeassistant.core import (
    Context,
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import SIGNAL_NIGHT_LIGHT

if TYPE_CHECKING:
    from .babyphone import Babyphones, Monitor

_LOGGER = logging.getLogger(__name__)

# A value has to come back this far before the same warning can repeat.
MARGIN = {
    UnitOfTemperature.CELSIUS: 0.5,
    UnitOfTemperature.FAHRENHEIT: 1.0,
}
HUMIDITY_MARGIN = 3.0
# A lamp that is there but stays on gets this many tries, this far apart.
LAMP_RETRY = 30
LAMP_TRIES = 30
# A lamp that is away is switched off as soon as it is back, without asking for
# it in between. Twelve hours cover a night without power or Wi-Fi. They end well
# before the next evening, when somebody switches the lamp on for a new reason,
# and they clean up after a lamp that was deleted.
LAMP_WAIT = 12 * 3600
# Fading needs few commands: at most this many, and never closer together than
# this many seconds. Many lamps share one slow radio network.
FADE_STEPS = 30
FADE_PAUSE = 30
# Lamps round their brightness (0 to 255). More than this was somebody's hand.
FADE_MARGIN = 8

DEGREES = vol.All(vol.Any(float, int), vol.Range(min=-50, max=150))
PERCENT = vol.All(int, vol.Range(min=1, max=100))
ROOM = vol.Schema(
    {
        vol.Optional("light"): cv.entity_domain(["light", "switch"]),
        vol.Optional("brightness", default=10): PERCENT,
        vol.Optional("fade", default=True): bool,
        vol.Optional("temperature"): cv.entity_domain("sensor"),
        vol.Optional("temperature_min"): DEGREES,
        vol.Optional("temperature_max"): DEGREES,
        vol.Optional("humidity"): cv.entity_domain("sensor"),
        vol.Optional("humidity_min"): PERCENT,
    }
)
SAVED_LAMPS = vol.Schema(
    {
        str: {
            vol.Required("until"): float,
            vol.Required("owner"): str,
            vol.Required("minutes"): int,
            vol.Optional("fade", default=False): bool,
        }
    }
)


@dataclass
class Room:
    """What the device in the nursery shares for one monitor."""

    config: dict[str, Any]
    owner: str
    unsubscribe: Callable[[], None] | None = None


@dataclass
class LampTimer:
    """Switches a lamp off, even if the monitor ended in the meantime."""

    until: float
    owner: str
    minutes: int = 0
    fade: bool = False
    # Where the straight line down to the end starts: time and brightness.
    start: tuple[float, float] | None = None
    # Between these values, the lamp still shows what the last step left.
    expected: tuple[float, float] = (0, 0)
    failed: bool = False
    tries: int = 0
    # Shared by all commands, to tell them from somebody else's.
    context: Context = field(init=False)
    handle: asyncio.TimerHandle | None = None
    unsubscribe: Callable[[], None] | None = None

    def __post_init__(self) -> None:
        self.context = Context(user_id=self.owner)

    def cancel(self) -> None:
        if self.handle:
            self.handle.cancel()
        if self.unsubscribe:
            self.unsubscribe()


def _percent(state: State | None) -> int | None:
    """Brightness of a burning lamp, or nothing if it does not report one."""
    if not (level := _level(state)):
        return None
    return max(1, round(level * 100 / 255))


def _level(state: State | None) -> float:
    if state is None or state.state != STATE_ON:
        return 0
    level = state.attributes.get("brightness")
    return float(level) if isinstance(level, (int, float)) else 0


class Nursery:
    """Rooms of the running monitors, and the timers of their lamps."""

    def __init__(self, monitors: Babyphones) -> None:
        self.monitors = monitors
        self.timers: dict[str, LampTimer] = {}
        # One command at a time, so a late step never undoes a tap.
        self.locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        # Counts unloads: a command that began before one belongs to nobody.
        self._epoch = 0

    @property
    def hass(self) -> HomeAssistant:
        return self.monitors.manager.hass

    # ---------- Set up by the device in the nursery ----------

    def configure(self, source: str, session: Monitor, config: dict[str, Any]) -> bool:
        """Take over the choice of the sender, checked against its own account."""
        station = self.monitors.manager.get_station(source)
        if not station or not station.connection:
            return False
        permissions = station.connection.user.permissions
        low, high = config.get("temperature_min"), config.get("temperature_max")
        if (
            (low is not None and high is not None and low >= high)
            or any(
                not permissions.check_entity(config[key], POLICY_READ)
                for key in ("temperature", "humidity")
                if key in config
            )
            or (
                "light" in config
                and not permissions.check_entity(config["light"], POLICY_CONTROL)
            )
        ):
            return False
        # A repeat must not carry the value of a sensor no longer in use.
        previous = session.room.config if session.room else {}
        for reason in [key for key in session.notices if key != "battery"]:
            sensor = "humidity" if reason == "dry" else "temperature"
            if previous.get(sensor) != config.get(sensor):
                self.monitors.notice(source, session, reason, [])
        self.clear(session)
        entities = [
            config[key] for key in ("light", "temperature", "humidity") if key in config
        ]
        if entities:
            room = session.room = Room(config, session.owners[source])

            @callback
            def changed(event: Event[EventStateChangedData]) -> None:
                old, new = event.data["old_state"], event.data["new_state"]
                # Of all attributes, only the shown brightness is of interest.
                if (old.state if old else None, _percent(old)) != (
                    new.state if new else None,
                    _percent(new),
                ):
                    self._update(source, session)

            room.unsubscribe = async_track_state_change_event(
                self.hass, entities, changed
            )
        self._update(source, session)
        return True

    def clear(self, session: Monitor) -> None:
        """Stop watching the entities. A running lamp timer stays."""
        if session.room and session.room.unsubscribe:
            session.room.unsubscribe()
        session.room = None

    # ---------- Climate ----------

    def _reading(self, entity: str | None) -> tuple[float, str] | None:
        """Return a usable number with its unit. Unknown stays unknown."""
        state = self.hass.states.get(entity) if entity else None
        try:
            value = float(state.state) if state else None
        except ValueError:
            return None
        if state is None or value is None or not isfinite(value):
            return None
        return value, str(state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) or "")

    def _temperature(self, config: dict[str, Any]) -> float | None:
        """The limits are in the unit of the home, whatever the sensor uses."""
        if not (reading := self._reading(config.get("temperature"))):
            return None
        value, unit = reading
        home = self.hass.config.units.temperature_unit
        if unit != home and unit in TemperatureConverter.VALID_UNITS:
            value = TemperatureConverter.convert(value, unit, home)
        return round(value, 1)

    def _humidity(self, config: dict[str, Any]) -> int | None:
        reading = self._reading(config.get("humidity"))
        return round(reading[0]) if reading else None

    def _update(self, source: str, session: Monitor) -> None:
        """Warn once per limit, then show everybody the current values."""
        config = session.room.config if session.room else {}
        temperature = self._temperature(config)
        humidity = self._humidity(config)
        unit = self.hass.config.units.temperature_unit
        margin = MARGIN.get(unit, 0.5)
        warned = session.climate_warned
        before = set(warned)
        for reason, value, limit, sign, back in (
            ("hot", temperature, config.get("temperature_max"), 1, margin),
            ("cold", temperature, config.get("temperature_min"), -1, margin),
            ("dry", humidity, config.get("humidity_min"), -1, HUMIDITY_MARGIN),
        ):
            if limit is None:
                session.rearm(reason, reason)
                self.monitors.notice(source, session, reason, [])
                continue
            # A sensor without a value neither raises nor ends a warning.
            if value is None:
                if ("humidity" if reason == "dry" else "temperature") not in config:
                    self.monitors.notice(source, session, reason, [])
                continue
            beyond = sign * (value - limit)
            if beyond <= -back:
                session.rearm(reason, reason)
            self.monitors.notice(
                source,
                session,
                reason,
                [reason] if beyond > 0 and reason not in warned else [],
                value=f"{value} %" if reason == "dry" else self._local(value),
            )
        if warned != before:
            self.monitors.checkpoint()
        self.publish(source, session)

    def _local(self, value: float) -> str:
        text = f"{value:.1f} {self.hass.config.units.temperature_unit}"
        return text.replace(".", ",") if self.hass.config.language[:2] == "de" else text

    # ---------- What the devices see ----------

    def view(self, session: Monitor) -> dict[str, Any] | None:
        """Current values without entity ids. A missing key is not set up."""
        if not (room := session.room):
            return None
        config = room.config
        shown: dict[str, Any] = {}
        known = set()
        if "temperature" in config:
            shown["temperature"] = self._temperature(config)
            shown["unit"] = self.hass.config.units.temperature_unit
            if shown["temperature"] is not None:
                known = {"hot", "cold"}
        if "humidity" in config:
            shown["humidity"] = self._humidity(config)
            if shown["humidity"] is not None:
                known.add("dry")
        # A report still on its way counts, unless its cause ended meanwhile.
        pending = {key for key, notice in session.notices.items() if notice.reasons}
        shown["issues"] = sorted((session.climate_warned | pending) & known)
        if light := config.get("light"):
            state = self.hass.states.get(light)
            timer = self.timers.get(light)
            shown["lamp"] = {
                "on": {STATE_ON: True, STATE_OFF: False}.get(state.state)
                if state
                else None,
                "brightness": _percent(state),
                "remaining": max(0, ceil(timer.until - time())) if timer else 0,
                "minutes": timer.minutes if timer else 0,
            }
        return shown

    def publish(self, source: str, session: Monitor, station: str = "") -> None:
        """Send to one device, or to the nursery and all connected parents."""
        view = self.view(session)
        viewers = [key for key, v in session.viewers.items() if not v.sleeping]
        light = session.room.config.get("light") if session.room else None
        for key in [station] if station else [source, *viewers]:
            shown = view
            # Who may not switch the lamp does not get the button either.
            if view and light and key != source and not self._allowed(key, light):
                shown = {name: value for name, value in view.items() if name != "lamp"}
            self.monitors.send(
                session, key, "room", source=source, token=session.token, room=shown
            )

    def _allowed(self, station: str, light: str) -> bool:
        current = self.monitors.manager.get_station(station)
        return bool(
            current
            and current.connection
            and current.connection.user.permissions.check_entity(light, POLICY_CONTROL)
        )

    # ---------- Lamp ----------

    async def lamp(
        self, source: str, session: Monitor, station: str, on: bool, minutes: int
    ) -> bool:
        """Switch the shared lamp for a device whose user may control it as well."""
        room = session.room
        sender = self.monitors.manager.get_station(station)
        light = room.config.get("light") if room else None
        if (
            not room
            or not light
            or not sender
            or not sender.connection
            or not self._allowed(station, light)
        ):
            return False
        owner = sender.connection.user.id
        epoch = self._epoch
        async with self.locks[light]:
            state = self.hass.states.get(light)
            if not state or state.state not in (STATE_ON, STATE_OFF):
                return False
            dimmable = self._dimmable(light)
            brightness = room.config["brightness"]
            level = _level(state)
            # A new time for a burning lamp must not change its brightness.
            if (state.state == STATE_ON) != on:
                data = {"brightness_pct": brightness} if on and dimmable else {}
                if not await self._switch(light, on, owner, data):
                    return False
                level = brightness * 255 / 100
            if epoch != self._epoch:
                # Unloaded while the lamp answered: no timer, and no checkpoint
                # of a monitor list that is empty until the restore.
                return False
            self._drop(light)
            if on and minutes:
                now = time()
                self._schedule(
                    light,
                    LampTimer(
                        now + 60 * minutes,
                        owner,
                        minutes,
                        fade=room.config["fade"] and dimmable,
                        start=(now, level) if level else None,
                        expected=(level, level),
                    ),
                )
            self.monitors.checkpoint()
        self._refresh(light)
        return True

    def _dimmable(self, light: str) -> bool:
        state = self.hass.states.get(light)
        modes = state.attributes.get("supported_color_modes") if state else None
        return light.startswith("light.") and bool(
            set(modes or ()) - {"onoff", "unknown"}
        )

    async def _switch(
        self,
        light: str,
        on: bool,
        owner: str,
        data: dict[str, Any] | None = None,
        timer: LampTimer | None = None,
    ) -> bool:
        try:
            async with asyncio.timeout(10):
                await self.hass.services.async_call(
                    light.partition(".")[0],
                    "turn_on" if on else "turn_off",
                    {ATTR_ENTITY_ID: light, **(data or {})},
                    context=timer.context if timer else Context(user_id=owner),
                    blocking=True,
                )
        except Exception as err:  # noqa: BLE001 - any light integration may fail
            # A timer keeps trying, but one message is enough.
            if not timer or not timer.failed:
                _LOGGER.warning("Night light did not respond (%s)", type(err).__name__)
            if timer:
                timer.failed = True
            return False
        if timer and timer.failed:
            timer.failed = False
            _LOGGER.info("Night light responds again")
        return True

    def _refresh(self, light: str) -> None:
        """Two monitors may share a lamp and with it the timer."""
        async_dispatcher_send(self.hass, SIGNAL_NIGHT_LIGHT)
        for source, session in self.monitors.sessions.items():
            if session.room and session.room.config.get("light") == light:
                self.publish(source, session)

    def _drop(self, light: str) -> None:
        if timer := self.timers.pop(light, None):
            timer.cancel()

    def _end(self, light: str) -> None:
        self._drop(light)
        self.monitors.checkpoint()
        self._refresh(light)

    def pending(self) -> dict[str, float]:
        """When which lamp goes off. One that is overdue has no time any more."""
        now = time()
        return {
            light: timer.until
            for light, timer in self.timers.items()
            if timer.until > now
        }

    def _schedule(self, light: str, timer: LampTimer) -> None:
        self.timers[light] = timer

        @callback
        def changed(event: Event[EventStateChangedData]) -> None:
            old, new = event.data["old_state"], event.data["new_state"]
            if not new or self.timers.get(light) is not timer:
                return
            if new.state == STATE_OFF:
                # Somebody switched it off. A later start is not our business.
                self._end(light)
            elif new.state == STATE_ON and time() >= timer.until:
                by = new.context
                if by.id != timer.context.id and (by.user_id or by.parent_id):
                    # Somebody wants this light after the end of the timer.
                    self._end(light)
                elif not old or old.state != STATE_ON:
                    # Back again, maybe on by itself after a power cut.
                    timer.tries = 0
                    self._due(light, timer)

        timer.unsubscribe = async_track_state_change_event(self.hass, [light], changed)
        self._plan(light, timer)

    def _plan(self, light: str, timer: LampTimer) -> None:
        delay = max(0, timer.until - time())
        if timer.fade:
            delay = min(delay, max(FADE_PAUSE, 60 * timer.minutes / FADE_STEPS))
        timer.handle = self.hass.loop.call_later(delay, self._due, light, timer)

    def _due(self, light: str, timer: LampTimer) -> None:
        self.hass.async_create_task(self._tick(light, timer))

    async def _tick(self, light: str, timer: LampTimer) -> None:
        """Dim a little, or switch off when the time is up."""
        async with self.locks[light]:
            if self.timers.get(light) is not timer:
                return
            if time() >= timer.until:
                return await self._finish(light, timer)
            if timer.fade:
                await self._dim(light, timer)
            # Switched off in the meantime, the timer has ended by itself.
            if self.timers.get(light) is timer:
                self._plan(light, timer)

    async def _dim(self, light: str, timer: LampTimer) -> None:
        """Follow a straight line from the brightness of the lamp to the end.

        Whoever changes the brightness by hand moves the line: it goes on from
        there and still ends at the same time. A lamp that was away does too.
        """
        now = time()
        level = _level(self.hass.states.get(light))
        if not level:
            timer.start = None
            return
        low, high = timer.expected
        if not timer.start or not low - FADE_MARGIN <= level <= high + FADE_MARGIN:
            timer.start = (now, level)
            timer.expected = (level, level)
            return
        since, begin = timer.start
        target = max(1, round(begin * (timer.until - now) / (timer.until - since)))
        # Only ever darker, also after somebody dimmed the lamp a little more.
        if target < level and await self._switch(
            light, True, timer.owner, {"brightness": target}, timer
        ):
            timer.expected = (target, level)

    async def _finish(self, light: str, timer: LampTimer) -> None:
        """Switch off, and see to it that the lamp really is."""
        if timer.handle:
            timer.handle.cancel()
        left = timer.until + LAMP_WAIT - time()
        state = self.hass.states.get(light)
        if left <= 0 or (state and state.state == STATE_OFF):
            return self._end(light)
        delay = left
        if state and state.state == STATE_ON and timer.tries < LAMP_TRIES:
            timer.tries += 1
            await self._switch(light, False, timer.owner, timer=timer)
            # Off ends the timer through its own listener. Some lamps report it
            # late, and others only seem to be there.
            if self.timers.get(light) is not timer:
                return
            delay = min(left, LAMP_RETRY)
        timer.handle = self.hass.loop.call_later(delay, self._due, light, timer)
        self._refresh(light)

    # ---------- Restart ----------

    def saved(self) -> dict[str, dict[str, Any]]:
        return {
            light: {
                "until": timer.until,
                "owner": timer.owner,
                "minutes": timer.minutes,
                "fade": timer.fade,
            }
            for light, timer in self.timers.items()
        }

    def restore(self, saved: object) -> None:
        if not isinstance(saved, dict):
            _LOGGER.warning("Skipping saved night lights (%s)", type(saved).__name__)
            return
        for light, entry in saved.items():
            # A damaged lamp costs that lamp, never the monitors restored after it.
            try:
                data = SAVED_LAMPS({light: entry})[light]
            except vol.Invalid as err:
                _LOGGER.warning("Skipping saved night light (%s)", type(err).__name__)
                continue
            # No timer is longer than an hour, unless the clock was wrong. An
            # overdue one keeps its time, or every restart would extend the wait.
            until = min(data["until"], time() + 3600)
            self._schedule(
                light, LampTimer(until, data["owner"], data["minutes"], data["fade"])
            )
            self._refresh(light)

    def unload(self) -> None:
        self._epoch += 1
        for timer in self.timers.values():
            timer.cancel()
        self.timers.clear()
