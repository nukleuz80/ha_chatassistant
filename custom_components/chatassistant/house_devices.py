"""Devices the house may talk about in a messenger chat, and nothing else.

Every state read and every service call of house_chat.py goes through a
Selection. It is checked again right before each call, so neither a
misunderstood sentence nor a language model can reach another entity.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.conversation import DOMAIN as ASSIST
from homeassistant.components.homeassistant.exposed_entities import async_should_expose
from homeassistant.components.sensor import async_rounded_state
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Context, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.translation import async_translate_state
from homeassistant.util import dt as dt_util

from .texts import home_text

_LOGGER = logging.getLogger(__name__)

CONTROL_DOMAINS = frozenset(
    {"climate", "cover", "fan", "humidifier", "light", "media_player", "switch"}
)
# A cover without a class could be a garage door, so only these are moved
BLINDS = frozenset({"awning", "blind", "curtain", "shade", "shutter"})
_GUARDED_DOMAINS = frozenset({"alarm_control_panel", "lock", "valve"})
_GUARDED_COVERS = frozenset({"door", "garage", "gate"})
ACTIONS = ("on", "off", "open", "close", "brightness", "position", "temperature")
CALL_TIMEOUT = 15
MAX_DEVICES = 20


@callback
def control_block(
    hass: HomeAssistant, entity_id: str, _seen: frozenset[str] = frozenset()
) -> str | None:
    """Why an entity can only be read, None if it may be switched."""
    state = hass.states.get(entity_id)
    domain = entity_id.partition(".")[0]
    if state is None or domain not in CONTROL_DOMAINS:
        return "kind"
    device_class = state.attributes.get("device_class")
    if domain == "cover" and device_class not in BLINDS:
        return "cover"
    # A door opener is often a plain switch; an outlet was marked as one
    if domain == "switch" and device_class != "outlet":
        return "switch"
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    if entry is not None and entry.device_id:
        for other in er.async_entries_for_device(
            registry, entry.device_id, include_disabled_entities=True
        ):
            if other.domain in _GUARDED_DOMAINS or (
                other.domain == "cover"
                and (other.device_class or other.original_device_class)
                in _GUARDED_COVERS
            ):
                return "device"
    for helper in hass.config_entries.async_entries("switch_as_x"):
        # The same relay, shown once more as a lock or a gate
        source = er.async_resolve_entity_id(
            registry, str(helper.options.get("entity_id") or "")
        )
        if source == entity_id and helper.options.get("target_domain") not in (
            "fan",
            "light",
        ):
            return "device"
    members = state.attributes.get("entity_id")
    if isinstance(members, (list, tuple, set)):
        seen = _seen | {entity_id}
        for member in members:
            if member not in seen and control_block(hass, str(member), seen):
                return "group"
    return None


@callback
def readable(hass: HomeAssistant, entity_id: str) -> bool:
    """Whether the entity exists and is exposed to Assist right now."""
    return hass.states.get(entity_id) is not None and async_should_expose(
        hass, ASSIST, entity_id
    )


def _service(
    state: State, action: str, value: float | None
) -> tuple[str, dict[str, Any]] | None:
    """Service and data for an action, None if the device cannot do it."""
    domain = state.domain
    if domain == "cover":
        if action in ("on", "open"):
            return "open_cover", {}
        if action in ("off", "close"):
            return "close_cover", {}
        if action == "position" and value is not None and 0 <= value <= 100:
            return "set_cover_position", {"position": round(value)}
        return None
    if action in ("on", "off"):
        return f"turn_{action}", {}
    if value is None:
        return None
    if domain == "light" and action == "brightness" and 0 <= value <= 100:
        return "turn_on", {"brightness_pct": round(value)}
    if domain == "climate" and action == "temperature":
        low = state.attributes.get("min_temp")
        high = state.attributes.get("max_temp")
        if (low is None or value >= low) and (high is None or value <= high):
            return "set_temperature", {"temperature": value}
    return None


@dataclass(slots=True)
class Outcome:
    """Names of the devices by what happened to them."""

    done: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Selection:
    """The chosen devices, for one person."""

    hass: HomeAssistant
    devices: Mapping[str, bool]  # entity id -> may be switched
    may_control: bool
    # Rights as they are now: they may be withdrawn while a model is thinking
    current: Callable[[], tuple[Mapping[str, bool], bool]] | None = None

    @callback
    def _rights(self) -> tuple[Mapping[str, bool], bool]:
        return self.current() if self.current else (self.devices, self.may_control)

    @callback
    def states(self) -> list[State]:
        """States of the devices that may be read right now."""
        return [
            state
            for entity_id in self._rights()[0]
            if readable(self.hass, entity_id)
            and (state := self.hass.states.get(entity_id)) is not None
        ]

    @callback
    def controllable(self, entity_id: str) -> bool:
        """The one check before every service call."""
        devices, may_control = self._rights()
        return (
            may_control
            and devices.get(entity_id) is True
            and readable(self.hass, entity_id)
            and control_block(self.hass, entity_id) is None
        )

    async def async_control(
        self, entity_ids: Iterable[str], action: str, value: float | None = None
    ) -> Outcome:
        """Switch the devices that may be switched; others are only reported."""
        outcome = Outcome()
        calls: list[tuple[str, str, dict[str, Any]]] = []
        names: list[str] = []
        devices = self._rights()[0]
        for entity_id in list(dict.fromkeys(entity_ids))[:MAX_DEVICES]:
            state = self.hass.states.get(entity_id)
            if state is None or entity_id not in devices:
                continue
            service = _service(state, action, value)
            if service is None or not self.controllable(entity_id):
                outcome.refused.append(state.name)
                continue
            names.append(state.name)
            calls.append((state.domain, service[0], {"entity_id": entity_id, **service[1]}))
        results = await asyncio.gather(*(self._async_call(*call) for call in calls))
        for name, worked in zip(names, results, strict=True):
            (outcome.done if worked else outcome.failed).append(name)
        return outcome

    async def _async_call(self, domain: str, service: str, data: dict[str, Any]) -> bool:
        try:
            async with asyncio.timeout(CALL_TIMEOUT):
                await self.hass.services.async_call(
                    domain, service, data, blocking=True, context=Context()
                )
        except (HomeAssistantError, OSError, TimeoutError, ValueError, vol.Invalid) as err:
            _LOGGER.warning(
                "House in the chat: %s.%s failed: %s", domain, service, type(err).__name__
            )
            return False
        return True


def _number(hass: HomeAssistant, value: object) -> str:
    text = str(value)
    try:
        float(text)
    except ValueError:
        return text
    return text.replace(".", ",") if hass.config.language.startswith("de") else text


@callback
def area_name(hass: HomeAssistant, entity_id: str) -> str | None:
    """Name of the area of an entity or of its device."""
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    area_id = entry.area_id
    if not area_id and entry.device_id:
        device = dr.async_get(hass).async_get(entry.device_id)
        area_id = device.area_id if device else None
    area = ar.async_get(hass).async_get_area(area_id) if area_id else None
    return area.name if area else None


@callback
def state_text(hass: HomeAssistant, state: State, *, brief: bool = False) -> str:
    """The state as a person would write it, with few chosen attributes only.

    Brief leaves out brightness and position, so a list groups better.
    """
    if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return home_text(hass, "house_unavailable")
    attributes = state.attributes
    device_class = attributes.get("device_class")
    if unit := attributes.get("unit_of_measurement"):
        value = state.state
        if state.domain == "sensor":
            value = async_rounded_state(hass, state.entity_id, state)
        return f"{_number(hass, value)} {unit}"
    if device_class == "timestamp" and (when := dt_util.parse_datetime(state.state)):
        return dt_util.as_local(when).strftime("%d.%m. %H:%M")
    entry = er.async_get(hass).async_get(state.entity_id)
    text = async_translate_state(
        hass,
        state.state,
        state.domain,
        entry.platform if entry else None,
        entry.translation_key if entry else None,
        device_class,
    )
    degree = hass.config.units.temperature_unit
    extra: list[str] = []
    if brief and state.domain in ("cover", "light"):
        return text
    if state.domain == "light" and (level := attributes.get("brightness")):
        extra.append(f"{round(level / 255 * 100)} %")
    if (position := attributes.get("current_position")) not in (None, 0, 100):
        extra.append(f"{position} %")
    if state.domain == "climate":
        if (now := attributes.get("current_temperature")) is not None:
            extra.append(f"{_number(hass, now)} {degree}")
        if (target := attributes.get("temperature")) is not None:
            extra.append(
                home_text(hass, "house_target", value=f"{_number(hass, target)} {degree}")
            )
    elif state.domain == "weather" and (now := attributes.get("temperature")) is not None:
        extra.append(f"{_number(hass, now)} {degree}")
    return ", ".join([text, *extra])
