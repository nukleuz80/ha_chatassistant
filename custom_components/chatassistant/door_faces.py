"""Names from an existing face recognition, used for a greeting only.

ChatAssistant recognizes nobody itself. It reads the name that Frigate, Double
Take, CompreFace or a camera integration already reports in an entity.
"""

from __future__ import annotations

from collections.abc import Iterator
import re
from typing import Any

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er

from .door_flow import FlowError, _sentence

DOMAINS = ("sensor", "event", "image", "image_processing")
FACE_SECONDS = 20
MAX_NAMES = 30
_SOURCE = re.compile(
    r"recogni[sz]ed[ _-]?face|face[ _-]?(?:name|recogni)|person[ _-]?name|"
    r"double[ _-]?take|compreface|gesicht",
    re.IGNORECASE,
)
# Only these attributes name a person. Others contain camera names and the like.
_NAMES = {
    "face",
    "face_name",
    "faces",
    "matches",
    "name",
    "names",
    "person",
    "person_name",
    "persons",
    "recognized_face",
    "sub_label",
}


def face_sources(hass: HomeAssistant, selected: list[str]) -> list[str]:
    """Entities that look like a face recognition, plus an existing choice."""
    registry = er.async_get(hass)
    found = set()
    for entity_id in hass.states.async_entity_ids(DOMAINS):
        entry = registry.async_get(entity_id)
        label = f"{entity_id} {entry.unique_id} {entry.original_name}" if entry else ""
        if (
            entity_id in selected
            or entity_id.startswith("image_processing.")
            or _SOURCE.search(label or entity_id)
        ):
            found.add(entity_id)
    return sorted(found)


def parse_names(text: str) -> dict[str, str]:
    """One line per person: recognized name = form of address."""
    names: dict[str, str] = {}
    for line in filter(None, map(str.strip, text.splitlines())):
        name, _, address = (part.strip() for part in line.partition("="))
        address = address or name
        try:
            _sentence(name, 60)
            _sentence(address, 60)
        except FlowError:
            raise ValueError from None
        names[name] = address
    if len(names) > MAX_NAMES:
        raise ValueError
    return names


def _texts(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        # Double Take also lists people below its confidence limit.
        if value.get("match") is not False:
            yield from _texts(value.get("name"))
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _texts(item)


def _reported(state: State) -> Iterator[str]:
    yield state.state
    for key, value in state.attributes.items():
        if key in _NAMES:
            yield from _texts(value)


def recognized(hass: HomeAssistant, settings: dict[str, Any], rang: float) -> list[str]:
    """Forms of address seen around the ring. Anything unclear means nobody."""
    names = {
        str(name).casefold(): str(address)
        for name, address in (settings.get("face_names") or {}).items()
    }
    window = settings.get("face_seconds", FACE_SECONDS)
    found: list[str] = []
    for entity_id in settings.get("faces") or []:
        state = hass.states.get(entity_id)
        if (
            state is None
            or state.state == "unavailable"
            or abs(state.last_updated.timestamp() - rang) > window
        ):
            continue
        for text in _reported(state):
            address = names.get(text.strip().casefold())
            if address and address not in found:
                found.append(address)
    # More than two names are a crowd or a confused camera.
    return found if len(found) <= 2 else []
