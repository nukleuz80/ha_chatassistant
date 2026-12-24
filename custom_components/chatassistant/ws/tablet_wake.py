"""ChatAssistant WebSocket handlers: which Browser Mod browser a station wakes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv

from ..const import DOMAIN
from ..tablet_wake import CONF_TABLET_WAKE, browser_mod_loaded, browser_options
from .common import _get_manager


def _entry(hass: HomeAssistant) -> ConfigEntry:
    return hass.config_entries.async_entries(DOMAIN)[0]


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/tablet_wake/get",
        vol.Required("station_id"): cv.string,
    }
)
@ws_decorators.require_admin
@callback
def ws_tablet_wake_get(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Browser assigned to a station, and those to choose from."""
    settings = _entry(hass).options.get(CONF_TABLET_WAKE) or {}
    connection.send_result(
        msg["id"],
        {
            "browser": (settings.get("stations") or {}).get(msg["station_id"], ""),
            "back": settings.get("back", True),
            "browsers": browser_options(hass) if browser_mod_loaded(hass) else {},
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/tablet_wake/save",
        vol.Required("station_id"): cv.string,
        # Empty: this station wakes no tablet
        vol.Required("browser"): cv.string,
        vol.Required("back"): bool,
    }
)
@ws_decorators.require_admin
@callback
def ws_tablet_wake_save(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change the assignment of one station. Saving reloads the integration."""
    entry = _entry(hass)
    settings = entry.options.get(CONF_TABLET_WAKE) or {}
    assigned = dict(settings.get("stations") or {})
    station_id, browser = msg["station_id"], msg["browser"]
    if station_id not in assigned and _get_manager(hass).get_station(station_id) is None:
        connection.send_error(msg["id"], "not_found", "Unknown station")
        return
    # A browser removed from Browser Mod may stay, but not be chosen anew.
    if browser and browser not in {assigned.get(station_id), *browser_options(hass)}:
        connection.send_error(msg["id"], "not_found", "Unknown browser")
        return
    if browser:
        assigned[station_id] = browser
    else:
        assigned.pop(station_id, None)
    connection.send_result(msg["id"])
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_TABLET_WAKE: {"stations": assigned, "back": msg["back"]},
        },
    )


COMMANDS = (ws_tablet_wake_get, ws_tablet_wake_save)
