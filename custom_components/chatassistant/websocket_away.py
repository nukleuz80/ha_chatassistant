"""WebSocket commands for the automatic reply while nobody is home."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, Unauthorized

from .access import async_register_command
from .away_reply import CHAT, AwayReply
from .const import DOMAIN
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
@callback
def ws_away_get(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """The own chat setting, and for administrators the messenger settings."""
    if (away := _away(hass, connection, msg["id"])) is None:
        return
    own = _target(connection, CHAT)
    user_id = own.split(":", 1)[1]
    result: dict[str, Any] = {
        "chat": away.describe(own),
        "revisions": {CHAT: away.revision(own)},
        # Contacts of the own chat: people whose stations this user sees anyway
        "people": away.people(user_id),
        "active": [own] if away.active(own) else [],
    }
    if connection.user is not None and connection.user.is_admin:
        modules = sorted(away.hub_modules())
        result["modules"] = modules
        result["revisions"].update({key: away.revision(key) for key in modules})
        result["messengers"] = {key: away.describe(key) for key in modules}
        result["active"] += [key for key in modules if away.active(key)]
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/away_reply/set",
        vol.Required("target"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Optional("revision"): str,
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
        if msg.get("revision") != away.revision(target):
            error = HomeAssistantError(
                translation_domain=DOMAIN, translation_key="away_reply_changed"
            )
            connection.send_error(
                msg["id"], "stale_setting", await async_error_text(hass, error)
            )
            return
        away.set(target, msg["setting"])
        await away.async_flush()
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
