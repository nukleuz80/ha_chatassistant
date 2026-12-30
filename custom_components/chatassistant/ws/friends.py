"""ChatAssistant WebSocket handlers: friends."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import config_validation as cv

from ..const import FRIEND_VISIBILITIES
from ..error_text import async_error_text
from ..friend_manager import invite_warning
from ..friends import ROOM_ID_RE, invite_qr
from ..shared_entities import LIMIT, ControlMirror
from ..texts import home_text
from .common import _get_manager, _require_station

_FRIEND_ERRORS = {
    "unreachable",
    "not_in_conference",
    "too_many_guests",
    "already_in_conference",
    "expired",
    "busy",
    "friend_busy",
}


def _friend_error(hass: HomeAssistant, error: str) -> str:
    return home_text(hass, f"friend_error_{error}") if error in _FRIEND_ERRORS else error


def _my_friend_name(
    hass: HomeAssistant, connection: ActiveConnection, shared: bool
) -> str:
    """How we show up at the friend: the home, or the user and the home."""
    home = hass.config.location_name or "Home Assistant"
    user = connection.user
    if shared or user is None or not user.name:
        return home
    return f"{user.name} ({home})"


def _may_manage(friend_shared: bool, connection: ActiveConnection) -> bool:
    """Own friends: the owner; shared contacts: administrators."""
    return not friend_shared or connection.user.is_admin


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/friends/list"})
@callback
def ws_friends_list(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Shared friends and the user's own."""
    manager = _get_manager(hass)
    sharing = manager.remote.sharing
    user = connection.user
    friends = []
    for friend in manager.friends.visible(user.id):
        item = friend.public()
        if sharing and (sensors := sharing.chat_sensors(friend, user)):
            item["sensors"] = sensors
        friends.append(item)
    connection.send_result(
        msg["id"],
        {
            "friends": friends,
            "tiles": bool(sharing and user.id in sharing.tile_users),
            "can_invite": bool(manager.get_my_nabu_url()),
            "is_admin": connection.user.is_admin,
        },
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/display",
        vol.Optional("tiles"): bool,
        vol.Optional("friend_id"): str,
        vol.Optional("order"): vol.All(
            vol.Length(max=LIMIT), [vol.All(str, vol.Length(min=32, max=32))]
        ),
    }
)
@callback
def ws_friends_display(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Save only this viewer's layout or a complete order for one visible friend."""
    manager = _get_manager(hass)
    sharing = manager.remote.sharing
    user = connection.user
    if sharing and "tiles" in msg and "friend_id" not in msg and "order" not in msg:
        sharing.set_tiles(user.id, msg["tiles"])
    elif (
        not sharing
        or "tiles" in msg
        or "order" not in msg
        or not (friend := manager.friend_for_user(msg.get("friend_id", ""), user.id))
        or not sharing.set_order(friend, user, msg["order"])
    ):
        connection.send_error(
            msg["id"], "not_found", home_text(hass, "friend_error_not_found")
        )
        return
    # Devices already showing this account should pick up the change too.
    for sid, station in manager._stations.items():
        if (
            not station.is_remote
            and station.user_id == user.id
            and station.connection is not connection
        ):
            manager.send_to_station(sid, {"event_type": "friends_changed"})
    connection.send_result(msg["id"])


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/invite",
        vol.Optional("card_path"): cv.string,
        vol.Optional("shared", default=False): cv.boolean,
    }
)
@ws_decorators.async_response
async def ws_friends_invite(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Create a one-time invite code."""
    if not _may_manage(msg["shared"], connection):
        raise Unauthorized
    manager = _get_manager(hass)
    try:
        result = manager.create_friend_invite(
            connection.user.id, msg["shared"], _my_friend_name(hass, connection, msg["shared"])
        )
    except HomeAssistantError as err:
        connection.send_error(
            msg["id"],
            err.translation_key or "friend_error",
            await async_error_text(hass, err),
        )
        return
    result["warning"] = await invite_warning(hass, manager.friend_invite_address())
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


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/accept",
        vol.Required("code"): vol.All(str, vol.Length(min=10, max=1600)),
        vol.Optional("shared", default=False): cv.boolean,
        vol.Optional("name"): vol.All(str, vol.Length(max=60)),
        vol.Optional("pin"): vol.Any(None, vol.All(str, vol.Length(max=32))),
    }
)
@ws_decorators.async_response
async def ws_friends_accept(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Redeem an invite code from another Home Assistant."""
    if not _may_manage(msg["shared"], connection):
        raise Unauthorized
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
        connection.send_error(
            msg["id"],
            err.translation_key or "friend_error",
            await async_error_text(hass, err),
        )
        return
    connection.send_result(msg["id"], {"friend": friend.public()})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/add_room",
        vol.Required("room_id"): vol.All(str, vol.Lower, vol.Match(ROOM_ID_RE)),
        vol.Required("name"): vol.All(str, vol.Length(min=1, max=60)),
        vol.Optional("shared", default=False): cv.boolean,
    }
)
@ws_decorators.async_response
async def ws_friends_add_room(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Save a room partner as a friend (v2.15.0)."""
    if not _may_manage(msg["shared"], connection):
        raise Unauthorized
    manager = _get_manager(hass)
    try:
        friend = manager.add_room_friend(
            msg["name"], msg["room_id"], None if msg["shared"] else connection.user.id
        )
    except HomeAssistantError as err:
        connection.send_error(
            msg["id"],
            err.translation_key or "friend_error",
            await async_error_text(hass, err),
        )
        return
    connection.send_result(msg["id"], {"friend": friend.public()})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/update",
        vol.Required("friend_id"): str,
        vol.Optional("name"): vol.All(str, vol.Length(min=1, max=60)),
        vol.Optional("shared"): vol.All(bool, vol.Equal(True)),
        vol.Optional("visibility"): vol.In(FRIEND_VISIBILITIES),
    }
)
@callback
def ws_friends_update(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Rename a friend, move to shared contacts, or adjust presence visibility."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    sharing = msg.get("shared") is True
    # Only an owner's personal entry can be converted, even on a stale card.
    if friend is None or (sharing and friend.owner != connection.user.id):
        connection.send_error(
            msg["id"], "not_found", home_text(hass, "friend_error_not_found")
        )
        return
    if not _may_manage(friend.owner is None or sharing, connection):
        connection.send_error(
            msg["id"],
            "unauthorized",
            home_text(hass, "friend_error_edit"),
        )
        return
    if sharing and friend.kind == "ha":
        # RemoteLink selects the outgoing secret by URL. An older duplicate
        # must never let the household use somebody else's personal pairing.
        target = friend.url.rstrip("/")
        if not target or manager.friends.by_url(target) is not friend:
            connection.send_error(
                msg["id"], "friend_conflict", home_text(hass, "friend_error_share")
            )
            return
    manager.update_friend(friend, msg.get("name"), sharing, msg.get("visibility"))
    connection.send_result(msg["id"], {"friend": friend.public()})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/remove",
        vol.Required("friend_id"): str,
    }
)
@ws_decorators.async_response
async def ws_friends_remove(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remove a friend here and at the other side."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if friend is None:
        connection.send_error(msg["id"], "not_found", home_text(hass, "friend_error_not_found"))
        return
    if not _may_manage(friend.owner is None, connection):
        connection.send_error(msg["id"], "unauthorized", home_text(hass, "friend_error_remove"))
        return
    await manager.async_remove_friend(friend)
    connection.send_result(msg["id"], {"success": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference/invite_friend",
        vol.Required("station_id"): cv.string,
        vol.Required("friend_id"): str,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_conference_invite_friend(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Invite a friend from another home into the conference (v2.17.0)."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if friend is None or friend.kind != "ha":
        connection.send_error(msg["id"], "not_found", home_text(hass, "friend_error_not_found"))
        return
    error = await manager.fconf.async_invite(msg["station_id"], friend)
    if error:
        connection.send_error(msg["id"], error, _friend_error(hass, error))
        return
    connection.send_result(msg["id"], {"success": True})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference/join_friend",
        vol.Required("station_id"): cv.string,
        vol.Required("friend_id"): str,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_conference_join_friend(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Accept a friend's invite into its conference (v2.17.0)."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if friend is None or friend.kind != "ha":
        connection.send_error(msg["id"], "not_found", home_text(hass, "friend_error_not_found"))
        return
    result = await manager.fconf.async_join(msg["station_id"], friend)
    if "error" in result:
        error = result["error"]
        connection.send_error(msg["id"], error, _friend_error(hass, error))
        return
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference/decline_friend",
        vol.Required("station_id"): cv.string,
        vol.Required("friend_id"): str,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_conference_decline_friend(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Decline a friend's conference invite (v2.18.1)."""
    manager = _get_manager(hass)
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if friend is None:
        connection.send_error(msg["id"], "not_found", home_text(hass, "friend_error_not_found"))
        return
    connection.send_result(msg["id"], {"declined": manager.fconf.decline(msg["station_id"], friend)})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/friends/control",
        vol.Required("friend_id"): str,
        vol.Required("key"): vol.All(str, vol.Length(min=32, max=32)),
        vol.Required("operation"): vol.In(["on", "off", "open", "close", "stop"]),
    }
)
@ws_decorators.async_response
async def ws_friends_control(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Manual Chat controls still require HA read and control permissions."""
    manager = _get_manager(hass)
    sharing = manager.remote.sharing
    friend = manager.friend_for_user(msg["friend_id"], connection.user.id)
    if sharing and friend:
        mirror = sharing.mirrors.get(friend.friend_id, {}).get(msg["key"])
        if isinstance(mirror, ControlMirror):
            try:
                await mirror.command(msg["operation"], connection.user)
            except HomeAssistantError as err:
                connection.send_error(
                    msg["id"], "control_failed", await async_error_text(hass, err)
                )
            else:
                connection.send_result(msg["id"])
            return
    connection.send_error(
        msg["id"], "not_found", home_text(hass, "friend_error_not_found")
    )
