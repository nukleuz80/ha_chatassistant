"""Night light and room climate of the nursery, shown and used by the parents.

The device in the nursery picks the entities under its own Home Assistant
permissions and shares them with the parents it lets in, like its picture.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
import logging
from math import isfinite
from time import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.const import (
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
    callback,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.unit_conversion import TemperatureConverter

if TYPE_CHECKING:
    from .babyphone import Babyphones, Monitor

_LOGGER = logging.getLogger(__name__)

# A value has to come back this far before the same warning can repeat.
MARGIN = {
    UnitOfTemperature.CELSIUS: 0.5,
    UnitOfTemperature.FAHRENHEIT: 1.0,
}
HUMIDITY_MARGIN = 3.0
# After a restart, a lamp may take a while to become available again.
LAMP_RETRY = 30
LAMP_GIVE_UP = 900

DEGREES = vol.All(vol.Any(float, int), vol.Range(min=-50, max=150))
PERCENT = vol.All(int, vol.Range(min=1, max=100))
ROOM = vol.Schema(
    {
        vol.Optional("light"): cv.entity_domain(["light", "switch"]),
        vol.Optional("brightness", default=10): PERCENT,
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
        }
    }
)


@dataclass
class Room:
    """What the device in the nursery shares for one monitor."""

    config: dict[str, Any]
    owner: str
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    unsubscribe: Callable[[], None] | None = None


@dataclass
class LampTimer:
    """Switches a lamp off, even if the monitor ended in the meantime."""

    until: float
    owner: str
    minutes: int = 0
    handle: asyncio.TimerHandle | None = None
    unsubscribe: Callable[[], None] | None = None

    def cancel(self) -> None:
        if self.handle:
            self.handle.cancel()
        if self.unsubscribe:
            self.unsubscribe()


class Nursery:
    """Rooms of the running monitors, and the timers of their lamps."""

    def __init__(self, monitors: Babyphones) -> None:
        self.monitors = monitors
        self.timers: dict[str, LampTimer] = {}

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
        self.clear(session)
        entities = [
            config[key] for key in ("light", "temperature", "humidity") if key in config
        ]
        if entities:
            room = session.room = Room(config, session.owners[source])

            @callback
            def changed(event: Event[EventStateChangedData]) -> None:
                old, new = event.data["old_state"], event.data["new_state"]
                # Attributes such as the color of a lamp are of no interest here.
                if (old.state if old else None) != (new.state if new else None):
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
                warned.discard(reason)
                continue
            # A sensor without a value neither raises nor ends a warning.
            if value is None:
                continue
            beyond = sign * (value - limit)
            if beyond > 0 and reason not in warned:
                warned.add(reason)
                self.hass.async_create_task(
                    self.monitors.async_status_push(
                        source,
                        session,
                        reason,
                        value=f"{value} %" if reason == "dry" else self._local(value),
                    )
                )
            elif beyond <= -back:
                warned.discard(reason)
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
        shown["issues"] = sorted(session.climate_warned & known)
        if light := config.get("light"):
            state = self.hass.states.get(light)
            timer = self.timers.get(light)
            shown["lamp"] = {
                "on": {STATE_ON: True, STATE_OFF: False}.get(state.state)
                if state
                else None,
                "remaining": max(1, round(timer.until - time())) if timer else 0,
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
        """Switch the shared lamp for a parent who may control it as well."""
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
        async with room.lock:
            state = self.hass.states.get(light)
            if not state or state.state not in (STATE_ON, STATE_OFF):
                return False
            # A new time for a burning lamp must not change its brightness.
            if (state.state == STATE_ON) != on and not await self._switch(
                light, on, owner, room.config["brightness"]
            ):
                return False
            self._drop(light)
            if on and minutes:
                self._schedule(light, LampTimer(time() + 60 * minutes, owner, minutes))
            self.monitors.checkpoint()
        self._refresh(light)
        return True

    async def _switch(
        self, light: str, on: bool, owner: str, brightness: int = 0
    ) -> bool:
        data: dict[str, Any] = {"entity_id": light}
        state = self.hass.states.get(light)
        modes = state.attributes.get("supported_color_modes") if state else None
        if (
            on
            and light.startswith("light.")
            and set(modes or ()) - {"onoff", "unknown"}
        ):
            data["brightness_pct"] = brightness
        try:
            async with asyncio.timeout(10):
                await self.hass.services.async_call(
                    light.partition(".")[0],
                    "turn_on" if on else "turn_off",
                    data,
                    context=Context(user_id=owner),
                    blocking=True,
                )
        except Exception as err:  # noqa: BLE001 - any light integration may fail
            _LOGGER.warning("Night light did not respond (%s)", type(err).__name__)
            return False
        return True

    def _refresh(self, light: str) -> None:
        """Two monitors may share a lamp and with it the timer."""
        for source, session in self.monitors.sessions.items():
            if session.room and session.room.config.get("light") == light:
                self.publish(source, session)

    def _drop(self, light: str) -> None:
        if timer := self.timers.pop(light, None):
            timer.cancel()

    def _schedule(self, light: str, timer: LampTimer) -> None:
        self.timers[light] = timer

        @callback
        def changed(event: Event[EventStateChangedData]) -> None:
            # Somebody switched it off. A later start by hand is not our business.
            new = event.data["new_state"]
            if new and new.state == STATE_OFF and self.timers.get(light) is timer:
                self._drop(light)
                self.monitors.checkpoint()
                self._refresh(light)

        timer.unsubscribe = async_track_state_change_event(self.hass, [light], changed)
        timer.handle = self.hass.loop.call_later(
            max(0, timer.until - time()), self._due, light, timer
        )

    def _due(self, light: str, timer: LampTimer) -> None:
        self.hass.async_create_task(self._finish(light, timer))

    async def _finish(self, light: str, timer: LampTimer) -> None:
        """Switch off, and try again while the lamp cannot be reached."""
        if self.timers.get(light) is not timer:
            return
        state = self.hass.states.get(light)
        done = state is not None and (
            state.state == STATE_OFF
            or (
                state.state == STATE_ON
                and await self._switch(light, False, timer.owner)
            )
        )
        # Switching off already ends the timer through its own listener.
        if self.timers.get(light) is not timer:
            return
        if not done and time() < timer.until + LAMP_GIVE_UP:
            timer.handle = self.hass.loop.call_later(
                LAMP_RETRY, self._due, light, timer
            )
            return
        self._drop(light)
        self.monitors.checkpoint()
        self._refresh(light)

    # ---------- Restart ----------

    def saved(self) -> dict[str, dict[str, Any]]:
        return {
            light: {
                "until": timer.until,
                "owner": timer.owner,
                "minutes": timer.minutes,
            }
            for light, timer in self.timers.items()
        }

    def restore(self, saved: dict[str, Any]) -> None:
        for light, data in SAVED_LAMPS(saved).items():
            # Overdue after a long outage: the retries count from now on.
            until = min(max(data["until"], time()), time() + 3600)
            self._schedule(light, LampTimer(until, data["owner"], data["minutes"]))

    def unload(self) -> None:
        for timer in self.timers.values():
            timer.cancel()
        self.timers.clear()
