"""ChatAssistant WebSocket handlers: friends."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from ..const import FRIEND_VISIBILITIES
from ..friends import ROOM_ID_RE, invite_qr
from .common import _get_manager, _require_station

_FRIEND_ERRORS = {
    "no_external_url": "Kein Zugang von außen (Nabu Casa oder externe URL) eingerichtet.",
    "invalid_code": "Das ist kein gültiger Einladungscode.",
    "pin_required": "Dieser Einladungscode ist geschützt – bitte gib den zugehörigen PIN ein.",
    "invalid_pin": "Der PIN passt nicht zu diesem Einladungscode.",
    "own_code": "Das ist eine Einladung von diesem Home Assistant.",
    "unreachable": "Der andere Home Assistant ist gerade nicht erreichbar.",
    "invite_refused": "Die Einladung ist abgelaufen oder wurde schon benutzt.",
    "too_many_friends": "Es sind schon 100 Freunde gespeichert.",
    "not_in_conference": "Du bist gerade in keiner Hauskonferenz.",
    "too_many_guests": "Es sind schon drei Freunde als Gäste dabei.",
    "already_in_conference": "Dieser Freund ist schon in der Konferenz.",
    "expired": "Die Einladung ist abgelaufen oder die Konferenz schon vorbei.",
    "busy": "Dieses Gerät ist gerade in einem Gespräch.",
    "friend_busy": "Bei deinem Freund ist gerade kein Gerät frei.",
}


def _my_friend_name(hass: HomeAssistant, connection: websocket_api.ActiveConnection, shared: bool) -> str:
    """How we show up at the friend: the home, or the user and the home."""
    home = hass.config.location_name or "Home Assistant"
    user = connection.user
    if shared or user is None or not user.name:
        return home
    return f"{user.name} ({home})"


def _may_manage(friend_shared: bool, connection: websocket_api.ActiveConnection) -> bool:
    """Own friends: the owner; shared contacts: administrators."""
    return not friend_shared or connection.user.is_admin


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/friends/list"})
@callback
def ws_friends_list(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Shared friends and the user's own."""
    manager = _get_manager(hass)
    connection.send_result(
        msg["id"],
        {
            "friends": [f.public() for f in manager.friends.visible(connection.user.id)],
            "can_invite": bool(manager.get_my_nabu_url()),
            "is_admin": connection.user.is_admin,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/invite",
        vol.Optional("card_path"): cv.string,
        vol.Optional("shared", default=False): cv.boolean,
    }
)
@websocket_api.async_response
async def ws_friends_invite(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Create a one-time invite code."""
    manager = _get_manager(hass)
    try:
        result = manager.create_friend_invite(
            connection.user.id, msg["shared"], _my_friend_name(hass, connection, msg["shared"])
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], str(err), _FRIEND_ERRORS.get(str(err), str(err)))
        return
    payload = result["code"]
    path = msg.get("card_path", "")
    external = hass.config.external_url
    if (
        external
        and path.startswith("/")
        and not path.startswith("//")
        and len(path) <= 512
        and not any(char in path for char in "?#\\")
    ):
        # Keep the code out of HTTP requests and never include the separate PIN.
        base = urlsplit(external)
        if base.scheme in ("https", "http") and base.hostname and base.username is None:
            origin = f"{base.scheme}://{base.netloc}"
            payload = f"{origin}{path}#ca_invite={payload}"
    result["qr"] = await hass.async_add_executor_job(invite_qr, payload)
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/accept",
        vol.Required("code"): vol.All(str, vol.Length(min=10, max=1600)),
        vol.Optional("shared", default=False): cv.boolean,
        vol.Optional("name"): vol.All(str, vol.Length(max=60)),
        vol.Optional("pin"): vol.Any(None, vol.All(str, vol.Length(max=32))),
    }
)
@websocket_api.async_response
async def ws_friends_accept(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Redeem an invite code from another Home Assistant."""
    manager = _get_manager(hass)
    try:
        friend = await manager.async_accept_friend_invite(
            msg["code"],
            connection.user.id,
            msg["shared"],
            _my_friend_name(hass, connection, msg["shared"]),
            (msg.get("name") or "").strip() or None,
            msg.get("pin"),
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], str(err), _FRIEND_ERRORS.get(str(err), str(err)))
        return
    connection.send_result(msg["id"], {"friend": friend.public()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/add_room",
        vol.Required("room_id"): vol.All(str, vol.Lower, vol.Match(ROOM_ID_RE)),
        vol.Required("name"): vol.All(str, vol.Length(min=1, max=60)),
        vol.Optional("shared", default=False): cv.boolean,
    }
)
@callback
def ws_friends_add_room(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Save a room partner as a friend (v2.15.0)."""
    manager = _get_manager(hass)
    try:
        friend = manager.add_room_friend(
            msg["name"], msg["room_id"], None if msg["shared"] else connection.user.id
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], str(err), _FRIEND_ERRORS.get(str(err), str(err)))
        return
    connection.send_result(msg["id"], {"friend": friend.public()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/update",
        vol.Required("friend_id"): str,
        vol.Optional("name"): vol.All(str, vol.Length(min=1, max=60)),
        vol.Optional("shared"): vol.Equal(True),
        vol.Optional("visibility"): vol.In(FRIEND_VISIBILITIES),
    }
)
@callback
def ws_friends_update(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Rename a friend, move to shared contacts, or adjust presence visibility."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if friend is None:
        connection.send_error(msg["id"], "not_found", "Freund nicht gefunden")
        return
    if not _may_manage(friend.owner is None, connection):
        connection.send_error(msg["id"], "unauthorized", "Gemeinsame Kontakte ändern nur Administratoren")
        return
    manager.update_friend(
        friend, msg.get("name"), msg.get("shared"), msg.get("visibility")
    )
    connection.send_result(msg["id"], {"friend": friend.public()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/remove",
        vol.Required("friend_id"): str,
    }
)
@websocket_api.async_response
async def ws_friends_remove(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remove a friend here and at the other side."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if friend is None:
        connection.send_error(msg["id"], "not_found", "Freund nicht gefunden")
        return
    if not _may_manage(friend.owner is None, connection):
        connection.send_error(msg["id"], "unauthorized", "Gemeinsame Kontakte entfernen nur Administratoren")
        return
    await manager.async_remove_friend(friend)
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference/invite_friend",
        vol.Required("station_id"): cv.string,
        vol.Required("friend_id"): str,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_conference_invite_friend(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Invite a friend from another home into the conference (v2.17.0)."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if friend is None or friend.kind != "ha":
        connection.send_error(msg["id"], "not_found", "Freund nicht gefunden")
        return
    error = await manager.fconf.async_invite(msg["station_id"], friend)
    if error:
        connection.send_error(msg["id"], error, _FRIEND_ERRORS.get(error, error))
        return
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference/join_friend",
        vol.Required("station_id"): cv.string,
        vol.Required("friend_id"): str,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_conference_join_friend(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Accept a friend's invite into its conference (v2.17.0)."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if friend is None or friend.kind != "ha":
        connection.send_error(msg["id"], "not_found", "Freund nicht gefunden")
        return
    result = await manager.fconf.async_join(msg["station_id"], friend)
    if "error" in result:
        error = result["error"]
        connection.send_error(msg["id"], error, _FRIEND_ERRORS.get(error, error))
        return
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference/decline_friend",
        vol.Required("station_id"): cv.string,
        vol.Required("friend_id"): str,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_conference_decline_friend(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Decline a friend's conference invite (v2.18.1)."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if friend is None:
        connection.send_error(msg["id"], "not_found", "Freund nicht gefunden")
        return
    connection.send_result(msg["id"], {"declined": manager.fconf.decline(msg["station_id"], friend)})
