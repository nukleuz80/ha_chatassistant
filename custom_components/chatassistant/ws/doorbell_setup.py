"""ChatAssistant WebSocket handlers: set up a doorbell in the card."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
import uuid

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.lock import LockEntityFeature  # type: ignore[attr-defined]
from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers import config_validation as cv, entity_registry as er

from ..const import CONF_DOORBELL_PROFILES, DOMAIN
from ..doorbell import (
    LOCK_OPEN,
    LOCK_UNLOCK,
    TRIGGER_CARD,
    TRIGGER_EVENT,
    TRIGGER_KINDS,
    DoorbellProfile,
    discovery_candidates,
    event_types,
    migrate_legacy_doorbell,
    ring_event_type,
)
from .common import _get_manager

PROFILE_FIELDS: dict[Any, Any] = {
    vol.Required("name"): vol.All(cv.string, vol.Strip, vol.Length(min=1, max=120)),
    vol.Required("camera_entity"): cv.entity_domain("camera"),
    # Empty: only the button in the card rings
    vol.Required("trigger_entity"): vol.Any(
        "", cv.entity_domain([kind for kind in TRIGGER_KINDS if kind != TRIGGER_CARD])
    ),
    # Only for event entities. Empty: every kind of event rings
    vol.Optional("event_type"): vol.All(cv.string, vol.Length(max=255)),
    vol.Required("card_button"): bool,
    # Empty: nothing opens the door
    vol.Required("opener"): vol.Any("", cv.entity_domain(["lock", "script"])),
    vol.Optional("lock_action", default=LOCK_UNLOCK): vol.In((LOCK_UNLOCK, LOCK_OPEN)),
    # Empty: every device
    vol.Required("stations"): [cv.string],
}


def _lock_opens(state: State) -> bool:
    return bool(
        int(state.attributes.get("supported_features") or 0) & LockEntityFeature.OPEN
    )


def _usable_lock(state: State) -> bool:
    """A lock that asks for a code cannot be opened from the card."""
    return not state.attributes.get("code_format")


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/doorbell_setup/options"}
)
@ws_decorators.require_admin
@callback
def ws_doorbell_setup_options(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """List everything to choose from, with suggestions per camera."""
    found = {item["camera_entity"]: item for item in discovery_candidates(hass)}
    registry = er.async_get(hass)
    cameras = []
    for state in hass.states.async_all("camera"):
        item = found.get(state.entity_id, {})
        certain = item.get("trigger_certain", False)
        cameras.append(
            {
                "entity_id": state.entity_id,
                "name": state.name,
                "trigger": item["trigger_entity"] if certain else "",
            }
        )
    cameras.sort(key=lambda item: (not item["trigger"], item["name"].casefold()))

    def choice(state: State) -> dict[str, Any]:
        item: dict[str, Any] = {"entity_id": state.entity_id, "name": state.name}
        if state.domain == TRIGGER_EVENT:
            kinds = event_types(state)
            item |= {"event_types": kinds, "event_type": ring_event_type(kinds)}
        return item

    def choices(*domains: str) -> list[dict[str, Any]]:
        return sorted(
            (
                choice(state)
                for state in hass.states.async_all(domains)
                if not (entry := registry.async_get(state.entity_id))
                or entry.entity_category is None
            ),
            key=lambda item: item["name"].casefold(),
        )

    connection.send_result(
        msg["id"],
        {
            "cameras": cameras,
            "triggers": choices("input_button", "event", "button", "binary_sensor"),
            "scripts": choices("script"),
            "locks": [
                {
                    "entity_id": state.entity_id,
                    "name": state.name,
                    "can_open": _lock_opens(state),
                }
                for state in hass.states.async_all("lock")
                if _usable_lock(state)
            ],
            "stations": [
                {"station_id": station.station_id, "name": station.label}
                for station in _get_manager(hass)._stations.values()
                if not station.is_remote
            ],
        },
    )


def _profile(hass: HomeAssistant, msg: dict[str, Any]) -> DoorbellProfile | None:
    """Build an ordinary profile; None if the choice cannot work."""
    trigger, opener = msg["trigger_entity"], msg["opener"]
    if not trigger and not msg["card_button"]:
        return None
    lock = opener if opener.startswith("lock.") else ""
    if lock:
        state = hass.states.get(lock)
        if (
            state is None
            or not _usable_lock(state)
            or (msg["lock_action"] == LOCK_OPEN and not _lock_opens(state))
        ):
            return None
    found = next(
        (
            item
            for item in discovery_candidates(hass)
            if item["camera_entity"] == msg["camera_entity"]
        ),
        {},
    )
    kind = trigger.partition(".")[0] or TRIGGER_CARD
    event_type = msg.get("event_type") if kind == TRIGGER_EVENT else ""
    if event_type is None and trigger == found.get("trigger_entity"):
        event_type = found["trigger_event_type"]
    return DoorbellProfile.from_dict(
        {
            "id": f"doorbell_{uuid.uuid4().hex[:10]}",
            "name": msg["name"],
            "adapter": found.get("adapter"),
            "trigger": {
                "entity_id": trigger,
                "kind": kind,
                "event_type": event_type or "",
                "card_button": msg["card_button"],
            },
            "poster": {"image_entity": found.get("image_entity")},
            "live": {"camera_entity": msg["camera_entity"]},
            "actions": {
                "unlock_script": "" if lock else opener,
                "unlock_lock": lock,
                "lock_action": msg["lock_action"],
            },
            "presentation": {"target_stations": msg["stations"]},
        }
    )


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/doorbell_setup/test", **PROFILE_FIELDS}
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_doorbell_setup_test(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Ring once with the choice made so far, without saving it."""
    if (profile := _profile(hass, msg)) is None:
        connection.send_error(msg["id"], "invalid_profile", "Doorbell incomplete")
        return
    result = await _get_manager(hass).doorbells.async_test_profile(profile)
    connection.send_result(msg["id"], {"stations": result["stations"]})


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/doorbell_setup/save", **PROFILE_FIELDS}
)
@ws_decorators.require_admin
@callback
def ws_doorbell_setup_save(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Add the doorbell. Saving reloads the integration."""
    if (profile := _profile(hass, msg)) is None:
        connection.send_error(msg["id"], "invalid_profile", "Doorbell incomplete")
        return
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    current = {**entry.data, **entry.options}
    profiles = [
        *(current.get(CONF_DOORBELL_PROFILES) or migrate_legacy_doorbell(current)),
        profile.as_dict(),
    ]
    profiles.sort(key=lambda item: str(item.get("name", "")).casefold())
    connection.send_result(msg["id"], {"profile_id": profile.id})
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_DOORBELL_PROFILES: profiles}
    )


COMMANDS = (
    ws_doorbell_setup_options,
    ws_doorbell_setup_test,
    ws_doorbell_setup_save,
)
