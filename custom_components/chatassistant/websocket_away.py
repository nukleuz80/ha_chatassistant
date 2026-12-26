"""WebSocket commands for the automatic reply while nobody is home."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, Unauthorized

from .access import async_register_command
from .away_reply import CHAT, AwayReply
from .error_text import async_error_text
from .runtime_data import get_runtime_data


def _away(
    hass: HomeAssistant, connection: ActiveConnection, msg_id: int
) -> AwayReply | None:
    runtime = get_runtime_data(hass)
    if runtime is None or runtime.away_reply is None:
        connection.send_error(msg_id, "not_loaded", "ChatAssistant is not loaded")
        return None
    return runtime.away_reply


def _target(connection: ActiveConnection, target: str) -> str:
    """Own chat of the user, or a messenger (house account, administrators)."""
    user = connection.user
    if user is None:
        raise Unauthorized
    if target == CHAT:
        return f"{CHAT}:{user.id}"
    if not user.is_admin:
        raise Unauthorized
    return target


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/away_reply/get"})
@ws_decorators.async_response
async def ws_away_get(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """The own chat setting, and for administrators the messenger settings."""
    if (away := _away(hass, connection, msg["id"])) is None:
        return
    result: dict[str, Any] = {"chat": away.describe(_target(connection, CHAT))}
    me = connection.user.id if connection.user is not None else None
    # Contacts of the own chat: the other people of this home
    result["people"] = [
        {"id": user.id, "name": user.name or ""}
        for user in await hass.auth.async_get_users()
        if user.is_active and not user.system_generated and user.id != me
    ]
    if connection.user is not None and connection.user.is_admin:
        modules = sorted(away.hub_modules())
        result["modules"] = modules
        result["messengers"] = {key: away.describe(key) for key in modules}
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/away_reply/set",
        vol.Required("target"): vol.All(str, vol.Length(min=1, max=64)),
        # None removes the setting
        vol.Required("setting"): vol.Any(None, dict),
    }
)
@ws_decorators.async_response
async def ws_away_set(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Store or remove one setting."""
    if (away := _away(hass, connection, msg["id"])) is None:
        return
    target = _target(connection, msg["target"])
    if msg["target"] != CHAT and target not in away.hub_modules():
        connection.send_error(msg["id"], "unknown_target", "Unknown messenger")
        return
    try:
        away.set(target, msg["setting"])
    except vol.Invalid as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    except HomeAssistantError as err:
        connection.send_error(
            msg["id"], "invalid_format", await async_error_text(hass, err)
        )
        return
    connection.send_result(msg["id"], {"setting": away.describe(target)})


def async_setup_away_websocket(hass: HomeAssistant) -> None:
    """Register the commands."""
    for command in (ws_away_get, ws_away_set):
        async_register_command(hass, command)
