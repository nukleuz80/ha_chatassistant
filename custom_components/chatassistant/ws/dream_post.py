"""ChatAssistant WebSocket handlers: the dream jar post."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import Unauthorized

from ..dream_post import JAR_ID_RE, OPEN_TRIGGERS, get_dream_post

_ADMIN_ACTIONS = ("configure", "release", "keep")


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/dream_post",
        vol.Required("action"): vol.In(
            ["list", "configure", "release", "keep", "open", "delete"]
        ),
        vol.Optional("jar_id"): vol.All(str, vol.Match(JAR_ID_RE)),
        vol.Optional("trigger", default="tap"): vol.In(OPEN_TRIGGERS),
        vol.Optional("keep", default=True): bool,
        vol.Optional("enabled"): bool,
        vol.Optional("night"): vol.All(
            [vol.All(int, vol.Range(min=0, max=23))], vol.Length(min=2, max=2)
        ),
    }
)
@ws_decorators.async_response
async def ws_dream_post(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """List, release, open, keep or delete jars, or change the settings."""
    post = get_dream_post(hass)
    user = connection.user
    action = msg["action"]
    if action in _ADMIN_ACTIONS and not user.is_admin:
        raise Unauthorized
    jar_id = msg.get("jar_id", "")
    if action == "configure":
        night = msg.get("night")
        post.configure(
            enabled=msg.get("enabled"),
            night=(night[0], night[1]) if night else None,
        )
    elif action == "release":
        post.release(jar_id, user.id)
    elif action == "keep":
        post.keep(jar_id, user.id, msg["keep"])
    elif action == "open":
        connection.send_result(
            msg["id"], post.open(jar_id, user.id, user.is_admin, msg["trigger"])
        )
        return
    elif action == "delete":
        await post.async_delete(jar_id, user.id, user.is_admin)
    connection.send_result(
        msg["id"],
        {
            "settings": post.settings(),
            "jars": post.list_for(user.id, user.is_admin),
        },
    )


COMMANDS = (ws_dream_post,)
