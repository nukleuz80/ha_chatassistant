"""WebSocket API for ChatAssistant."""
from __future__ import annotations

import base64
import binascii
from collections.abc import Awaitable, Callable
from datetime import timedelta
import functools
import json
import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.auth.const import GROUP_ID_READ_ONLY
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.recorder import DATA_INSTANCE, session_scope

from . import brainstorm_bridge
from .addresses import async_my_addresses
from .automation_context import automation_context, set_automation_mark, starter_config
from .call_media import CALL_MEDIA_KINDS, MEDIA_ID_RE, find_media
from .const import (
    CAMERA_STREAM_NAME_PATTERN,
    DOMAIN,
    FRIEND_VISIBILITIES,
    MODE_AUDIO,
    MODE_VIDEO,
    PHONE_WS_PATH,
    PRESENCE_MODES,
    REMOTE_STATION_PREFIX,
    SNAPSHOT_MAX_BYTES,
)
from .doorbell import EVENT_DOORBELL, DoorbellProfile
from .error_text import async_error_text
from .friends import ROOM_ID_RE, invite_qr
from .message_actions import (
    AI_ACTIONS,
    MESSAGE_TEXT_MAX,
    async_ask_ai,
    async_save_note,
    async_speak,
    message_targets,
)
from .mute_store import MUTE_DURATIONS, MUTE_KINDS
from .quiet import DURATIONS
from .session_manager import SessionManager
from .snapshots import delete_snapshot, save_snapshot, snapshot_path, snapshot_url
from .stt_bridge import STTBridge
from .telephony import ECHO_TEST, NUMBER_RE, SIP_DOMAIN, SIP_USER, sip_password
from .transcripts import delete_transcript, read_transcript, transcript_path
from .versioning import clean_chat_meta, clean_version, own_version_info

_LOGGER = logging.getLogger(__name__)

_WsHandler = Callable[
    [HomeAssistant, websocket_api.ActiveConnection, dict[str, Any]], Awaitable[None]
]


def _get_manager(hass: HomeAssistant) -> SessionManager:
    """Retrieve the active SessionManager instance."""
    return hass.data[DOMAIN]["session_manager"]


def _get_stt_bridge(hass: HomeAssistant) -> STTBridge:
    """Retrieve the STTBridge instance."""
    return hass.data[DOMAIN]["stt_bridge"]

def _require_station(field: str) -> Callable[[_WsHandler], _WsHandler]:
    """Reject commands for a station that belongs to another connection.

    Station ids come from the client, so a command may only act for a
    station registered on the same websocket connection.
    """

    def decorator(func: _WsHandler) -> _WsHandler:
        @functools.wraps(func)
        async def wrapper(
            hass: HomeAssistant,
            connection: websocket_api.ActiveConnection,
            msg: dict[str, Any],
        ) -> None:
            station = _get_manager(hass).get_station(msg[field])
            if station is None or station.is_remote or station.connection is not connection:
                connection.send_error(
                    msg["id"], "not_owner", "Station is not registered on this connection"
                )
                return
            await func(hass, connection, msg)

        return wrapper

    return decorator


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/automations/list"}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_automations_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List native automations related to ChatAssistant."""
    connection.send_result(msg["id"], automation_context(hass))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/automations/prepare",
        vol.Required("starter"): cv.string,
        vol.Optional("profile_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_automations_prepare(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Prepare a bounded native HA automation config."""
    try:
        automation_id, config = starter_config(
            msg["starter"], msg.get("profile_id") or None
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_starter", str(err))
        return
    connection.send_result(
        msg["id"], {"id": automation_id, "config": config}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/automations/mark",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("marked"): cv.boolean,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_automations_mark(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Set the ChatAssistant label and category on one automation."""
    try:
        result = set_automation_mark(hass, msg["entity_id"], msg["marked"])
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_entity", str(err))
        return
    connection.send_result(msg["id"], result)



@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/set_dnd",
        vol.Required("station_id"): cv.string,
        vol.Required("dnd"): cv.boolean,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_set_dnd(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Set Do-Not-Disturb status for a station."""
    manager: SessionManager = hass.data[DOMAIN]["session_manager"]
    success = manager.set_station_dnd(msg["station_id"], msg["dnd"])
    connection.send_result(msg["id"], {"success": success, "dnd": msg["dnd"]})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/set_presence",
        vol.Required("presence"): vol.In(PRESENCE_MODES),
        vol.Optional("station_id"): cv.string,
        vol.Optional("duration", default="always"): vol.In(DURATIONS),
    }
)
@websocket_api.async_response
async def ws_set_presence(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Set hub or station presence mode (online, away, dnd, invisible)."""
    manager = _get_manager(hass)
    station_id = msg.get("station_id")
    if station_id:
        station = manager.get_station(station_id)
        if station is None or station.is_remote or station.connection is not connection:
            connection.send_error(
                msg["id"], "not_owner", "Station is not registered on this connection"
            )
            return
        until = manager.set_station_presence(
            station_id, msg["presence"], msg["duration"]
        )
        eff = manager.presence.effective(station_id)
        connection.send_result(
            msg["id"], {"presence": eff, "until": until, "scope": "station"}
        )
        return
    if not connection.user or not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "Admin required")
        return
    until = manager.set_hub_presence(msg["presence"], msg["duration"])
    connection.send_result(
        msg["id"],
        {"presence": manager.presence.hub(), "until": until, "scope": "hub"},
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/set_quiet",
        vol.Required("station_id"): cv.string,
        vol.Required("duration"): vol.In(DURATIONS),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_set_quiet(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Quiet mode for a station: rings without a sound (v2.31.0)."""
    manager: SessionManager = hass.data[DOMAIN]["session_manager"]
    until = manager.set_station_quiet(msg["station_id"], msg["duration"])
    connection.send_result(
        msg["id"],
        {"quiet": manager.quiet.is_quiet(msg["station_id"]), "quiet_until": until},
    )


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/phone/config"})
@websocket_api.async_response
async def ws_phone_config(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Landline login for the card (v2.32.0): signed tunnel path and SIP account."""
    manager = _get_manager(hass)
    phone = manager.phone
    result: dict[str, Any] = phone.status()
    result["save_transcripts"] = manager.save_transcripts
    if phone.enabled:
        user_id = connection.user.id if connection.user else None
        result.update(
            ws_path=async_sign_path(
                hass,
                PHONE_WS_PATH,
                timedelta(minutes=5),
                refresh_token_id=connection.refresh_token_id,
            ),
            uri=f"sip:{SIP_USER}@{SIP_DOMAIN}",
            user=SIP_USER,
            password=sip_password(phone.secret),
            echo_test=ECHO_TEST,
            ice_servers=manager.get_ice_servers(user_id),
        )
    connection.send_result(msg["id"], result)


_PHONE_TRANSCRIPT_FIELDS = {
    vol.Required("station_id"): cv.string,
    vol.Required("number"): vol.All(str, vol.Length(max=40)),
    vol.Required("direction"): vol.In(["in", "out"]),
    vol.Required("started"): vol.Any(int, float),
}
_ROOM_CONSENT_ID = vol.All(str, vol.Match(r"^[0-9a-f]{32}$"))
_PHONE_CALL_ID = vol.All(str, vol.Length(min=1, max=128))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/transcript/prepare",
        **_PHONE_TRANSCRIPT_FIELDS,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_phone_transcript_prepare(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Resolve the live call ID before opening its consent dialog."""
    call_id = _get_manager(hass).phone_transcript_call_id(
        msg["station_id"], msg["number"], msg["direction"], float(msg["started"])
    )
    connection.send_result(msg["id"], {"call_id": call_id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/transcript/consent",
        vol.Required("station_id"): cv.string,
        vol.Required("call_id"): _PHONE_CALL_ID,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_phone_transcript_consent(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Record the informed consent confirmed by the station on the live call."""
    confirmed = _get_manager(hass).grant_phone_transcript_analysis(
        msg["station_id"], msg["call_id"],
    )
    connection.send_result(msg["id"], {"confirmed": confirmed})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/transcript/save",
        **_PHONE_TRANSCRIPT_FIELDS,
        vol.Optional("call_id"): _PHONE_CALL_ID,
        vol.Required("lines"): vol.All(
            [
                vol.Schema(
                    {
                        vol.Required("sender"): vol.In(["Ich", "Gegenstelle"]),
                        vol.Required("text"): vol.All(str, vol.Length(max=2000)),
                        vol.Optional("time"): vol.Coerce(float),
                    },
                    extra=vol.REMOVE_EXTRA,
                )
            ],
            vol.Length(min=1, max=3000),
        ),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_phone_transcript_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save an opted-in landline transcript for this station's active call."""
    try:
        filename = await _get_manager(hass).async_save_phone_transcript(
            msg["station_id"],
            msg["number"],
            msg["direction"],
            float(msg["started"]),
            msg["lines"],
            msg.get("call_id"),
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], str(err), "Telefonat nicht zugeordnet")
        return
    connection.send_result(
        msg["id"], {"saved": filename is not None, "filename": filename}
    )


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/phone/contacts"})
@websocket_api.async_response
async def ws_phone_contacts(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """FRITZ!Box phone book for search while dialling (v2.33.0)."""
    phone = _get_manager(hass).phone
    book = phone.phonebook
    contacts = [c.as_dict() for c in book.contacts] if (phone.enabled or book.enabled) else []
    connection.send_result(msg["id"], {**book.status(), "contacts": contacts})


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/phone/contacts_refresh"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_phone_contacts_refresh(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read the FRITZ!Box phone book again now."""
    book = _get_manager(hass).phone.phonebook
    ok = await book.async_refresh()
    connection.send_result(msg["id"], {**book.status(), "ok": ok})


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/ice_servers"})
@callback
def ws_ice_servers(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Fresh STUN/TURN list; relay credentials expire (v2.34.1)."""
    user_id = connection.user.id if connection.user else None
    connection.send_result(msg["id"], {"ice_servers": _get_manager(hass).get_ice_servers(user_id)})


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/ringtones/list"})
@websocket_api.async_response
async def ws_ringtones_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Uploaded ringtones (v2.34.0)."""
    from .ringtones import RINGTONE_MAX_BYTES, RINGTONE_MAX_COUNT, async_get_ringtones

    store = await async_get_ringtones(hass)
    user = connection.user
    connection.send_result(
        msg["id"],
        {
            "tones": store.as_list(user.id if user else None, bool(user and user.is_admin)),
            "max_bytes": RINGTONE_MAX_BYTES,
            "max_count": RINGTONE_MAX_COUNT,
        },
    )


async def _own_ringtone(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> Any:
    from .ringtones import async_get_ringtones

    store = await async_get_ringtones(hass)
    tone = store.tones.get(msg["tone_id"])
    if tone is None:
        connection.send_error(msg["id"], "not_found", "Ringtone not found")
        return None
    user = connection.user
    if not (user and (user.is_admin or user.id == tone.owner)):
        connection.send_error(msg["id"], "unauthorized", "Only the uploader or an admin")
        return None
    return store


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/ringtones/delete", vol.Required("tone_id"): cv.string}
)
@websocket_api.async_response
async def ws_ringtones_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete an own ringtone (uploader or admin)."""
    if (store := await _own_ringtone(hass, connection, msg)) is not None:
        connection.send_result(msg["id"], {"ok": await store.async_delete(msg["tone_id"])})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/ringtones/rename",
        vol.Required("tone_id"): cv.string,
        vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=100)),
    }
)
@websocket_api.async_response
async def ws_ringtones_rename(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Rename an own ringtone (uploader or admin)."""
    if (store := await _own_ringtone(hass, connection, msg)) is not None:
        ok = await store.async_rename(msg["tone_id"], msg["name"])
        connection.send_result(msg["id"], {"ok": ok, "name": store.tones[msg["tone_id"]].name})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/dialing",
        vol.Required("station_id"): cv.string,
        vol.Required("number"): vol.Match(NUMBER_RE),
        vol.Optional("line", default=""): cv.string,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_phone_dialing(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The card is about to dial: so the call log knows who called out."""
    _get_manager(hass).phone.note_dialing(msg["station_id"], msg["number"], msg.get("line", ""))
    connection.send_result(msg["id"], {})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/answered",
        vol.Required("station_id"): cv.string,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_phone_answered(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The card took the incoming landline call."""
    ok = _get_manager(hass).phone.note_answered(msg["station_id"])
    connection.send_result(msg["id"], {"ok": ok})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/hold",
        vol.Required("station_id"): cv.string,
        vol.Required("held"): cv.boolean,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_phone_hold(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Toggle hold state for the active landline call (v2.37.0)."""
    ok = _get_manager(hass).phone.note_hold(msg["station_id"], bool(msg["held"]))
    connection.send_result(msg["id"], {"ok": ok, "held": bool(msg["held"])})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/transfer",
        vol.Required("station_id"): cv.string,
        vol.Required("target_station_id"): cv.string,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_phone_transfer(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Transfer an active landline call to another local station (v2.37.0)."""
    manager = _get_manager(hass)
    sender = manager.get_station(msg["station_id"])
    target_id = msg["target_station_id"]
    if target_id == msg["station_id"]:
        connection.send_error(msg["id"], "invalid_target", "Cannot transfer to the same station")
        return
    target = manager.get_station(target_id)
    if target is None or target.is_remote or target.connection is None:
        connection.send_error(msg["id"], "target_unavailable", "Target station is not available")
        return
    ok, err = await manager.phone.async_transfer(
        msg["station_id"],
        sender.name if sender else msg["station_id"],
        target_id,
        target.name,
    )
    if not ok:
        connection.send_error(msg["id"], err or "transfer_failed", "Could not transfer call")
        return
    connection.send_result(msg["id"], {"ok": True, "target_station_id": target_id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/register",
        vol.Required("station_id"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("name"): vol.All(str, vol.Length(max=200)),
        vol.Optional("dnd", default=False): cv.boolean,
        vol.Optional("resume", default=False): cv.boolean,
        vol.Optional("public_key"): dict,
        vol.Optional("version"): vol.All(str, vol.Length(max=40)),
        vol.Optional("protocol"): vol.All(int, vol.Range(min=1, max=9999)),
    }
)
@websocket_api.async_response
async def ws_register_station(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Register a client station with ChatAssistant."""
    manager = _get_manager(hass)
    station_id = msg["station_id"]
    name = msg["name"].strip()[:64] or station_id
    existing = manager.get_station(station_id)
    if (
        station_id == "all"
        or station_id.startswith(REMOTE_STATION_PREFIX)
        or (existing is not None and existing.is_remote)
    ):
        # Reserved for ring-all and the paired remote Home Assistant
        connection.send_error(msg["id"], "invalid_station", "Reserved station id")
        return

    user = connection.user
    public_key = msg.get("public_key")
    if public_key is not None and (
        public_key.get("kty") != "EC"
        or public_key.get("crv") != "P-256"
        or not isinstance(public_key.get("x"), str)
        or not isinstance(public_key.get("y"), str)
        or len(public_key.get("x", "")) != 43
        or len(public_key.get("y", "")) != 43
        or not public_key["x"].replace("-", "").replace("_", "").isalnum()
        or not public_key["y"].replace("-", "").replace("_", "").isalnum()
    ):
        connection.send_error(
            msg["id"], "invalid_public_key", "Invalid station encryption key"
        )
        return
    manager.register_station(
        station_id,
        name,
        connection,
        dnd=msg["dnd"],
        user_name=user.name if user is not None else None,
        user_id=user.id if user is not None else None,
        public_key={
            "kty": "EC",
            "crv": "P-256",
            "x": public_key["x"],
            "y": public_key["y"],
        }
        if public_key is not None
        else None,
        resume=bool(msg.get("resume", False)),
        version=clean_version(msg.get("version")),
        protocol=msg.get("protocol"),
    )

    @callback
    def on_disconnect() -> None:
        manager.unregister_station(station_id, connection)

    # Callbacks in connection.subscriptions run when the connection closes
    connection.subscriptions[msg["id"]] = on_disconnect
    connection.send_result(
        msg["id"],
        {
            "success": True,
            "station_id": station_id,
            "my_label": manager.get_station(station_id).label,
            "stations": manager.list_stations(user.id if user is not None else None),
            "my_nabu_url": manager.get_my_nabu_url()
            if (user is not None and user.is_admin)
            else "",
            "remote_enabled": manager.remote_enabled,
            "remote_name": manager.remote_name,
            "remote_provider": manager.remote_provider,
            "ice_servers": manager.get_ice_servers(connection.user.id),
            # The card compares itself with the integration (v2.49.0)
            "integration": own_version_info(manager.version),
            "room_id": manager.room_id,
            "room_name": manager.room_name,
            "hub_presence": manager.presence.hub(),
            "hub_presence_until": manager.presence.hub_until_ts(),
            "auto_snapshot_on_call": manager.auto_snapshot_on_call,
            "brainstorm_auto_suggestions": (
                manager.save_transcripts
                and manager.brainstorm_auto_suggestions
                and brainstorm_bridge.privacy_enabled(hass)
            ),
            "ice_privacy_mode": manager.ice_privacy_mode,
            "anonymize_notifications": manager.anonymize_notifications,
            "messenger_send_read_receipts": manager.messenger_send_read_receipts,
            "mutes": manager.user_mutes.list_for(user.id if user is not None else None),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/rename",
        vol.Required("station_id"): cv.string,
        vol.Required("name"): vol.All(str, vol.Length(max=200)),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_rename_station(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Rename a station without registering it again (keeps its events)."""
    name = msg["name"].strip()[:64]
    if not name:
        connection.send_error(msg["id"], "invalid_name", "Name must not be empty")
        return
    success = _get_manager(hass).rename_station(msg["station_id"], name)
    connection.send_result(msg["id"], {"success": success, "name": name})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/subscribe_events",
        vol.Required("station_id"): str,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_subscribe_events(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Subscribe a station to real-time events (calls, chat, signaling)."""
    manager = _get_manager(hass)
    station_id = msg["station_id"]
    sub_id = msg["id"]
    manager.set_station_subscription(station_id, sub_id)

    @callback
    def on_unsubscribe() -> None:
        """The card went away (view left, dashboard closed): station offline."""
        station = manager.get_station(station_id)
        if station is not None and station.subscription_id == sub_id:
            manager.unregister_station(station_id, connection)

    connection.subscriptions[sub_id] = on_unsubscribe
    connection.send_result(sub_id)
    for doorbell in manager.doorbell_payloads(station_id):
        manager.send_to_station(station_id, doorbell)


def _camera_profiles(
    manager: SessionManager, connection: websocket_api.ActiveConnection, station_id: str
) -> list[DoorbellProfile]:
    can_read = connection.user.permissions.check_entity
    return [
        profile
        for profile in manager.doorbells.profiles
        if profile.enabled
        and (not profile.target_stations or station_id in profile.target_stations)
        and can_read(profile.camera_entity, POLICY_READ)
    ]


def _camera_stream_name(stream: str) -> str:
    # Older doorbell profiles can contain URLs. Only local stream names belong
    # in the camera inventory, which is also available to non-admin users.
    return stream if re.fullmatch(CAMERA_STREAM_NAME_PATTERN, stream) else ""


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/cameras", vol.Required("station_id"): str}
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_cameras(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List cameras available to the authenticated station."""
    manager = _get_manager(hass)
    can_access = connection.user.permissions.check_entity
    cameras = [
        {
            "id": profile.id,
            "kind": "doorbell",
            "name": profile.name,
            "camera_entity": profile.camera_entity,
            "image_entity": profile.image_entity
            if profile.image_entity and can_access(profile.image_entity, POLICY_READ)
            else "",
            "stream": _camera_stream_name(profile.stream),
            "has_unlock": bool(profile.unlock_script)
            and can_access(profile.unlock_script, POLICY_CONTROL),
        }
        for profile in _camera_profiles(manager, connection, msg["station_id"])
    ]
    for camera in manager.cameras:
        entity_id = camera["camera_entity"]
        if not can_access(entity_id, POLICY_READ):
            continue
        state = hass.states.get(entity_id)
        cameras.append(
            {
                "id": camera["id"],
                "kind": "camera",
                "name": camera.get("name") or (state.name if state else entity_id),
                "camera_entity": entity_id,
                "image_entity": "",
                "stream": _camera_stream_name(camera.get("stream", "")),
                "has_unlock": False,
            }
        )
    connection.send_result(msg["id"], {"cameras": cameras})


def _camera_profile_command(command: str) -> Callable[[_WsHandler], _WsHandler]:
    return websocket_api.websocket_command(
        {
            vol.Required("type"): command,
            vol.Required("station_id"): str,
            vol.Required("profile_id"): str,
        }
    )


def _get_camera_profile(
    manager: SessionManager,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> DoorbellProfile | None:
    for profile in _camera_profiles(manager, connection, msg["station_id"]):
        if profile.id == msg["profile_id"]:
            return profile
    connection.send_error(msg["id"], "not_found", "Camera profile not available")
    return None


@_camera_profile_command("chatassistant/camera_prepare")
@websocket_api.async_response
@_require_station("station_id")
async def ws_camera_prepare(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Prepare a doorbell live stream without simulating a ring."""
    manager = _get_manager(hass)
    if (profile := _get_camera_profile(manager, connection, msg)) is None:
        return
    prepare_entity = profile.prepare_script or profile.camera_entity
    if not connection.user.permissions.check_entity(prepare_entity, POLICY_CONTROL):
        raise Unauthorized
    prepared = await manager.doorbells.async_prepare_camera(
        profile, context=connection.context(msg)
    )
    connection.send_result(msg["id"], {"prepared": prepared})


@_camera_profile_command("chatassistant/camera_unlock")
@websocket_api.async_response
@_require_station("station_id")
async def ws_camera_unlock(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Call the configured unlock script with the same HA user as the dock."""
    if (profile := _get_camera_profile(_get_manager(hass), connection, msg)) is None:
        return
    if not profile.unlock_script or not connection.user.permissions.check_entity(
        profile.unlock_script, POLICY_CONTROL
    ):
        connection.send_error(msg["id"], "unauthorized", "Unlock unavailable")
        return
    try:
        await hass.services.async_call(
            "script",
            "turn_on",
            {"entity_id": profile.unlock_script},
            blocking=True,
            context=connection.context(msg),
        )
    except HomeAssistantError:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="camera_unlock_failed"
        ) from None
    connection.send_result(msg["id"])


def _camera_history(hass: HomeAssistant, profile_id: str) -> list[dict[str, Any]]:
    """Read the most recent logbook events for the profile from Recorder."""
    # Recorder is optional and its SQL dependencies are loaded on demand.
    from sqlalchemy import JSON, cast, select, type_coerce

    from homeassistant.components.recorder.db_schema import (
        EventData,
        Events,
        EventTypes,
    )

    with session_scope(hass=hass, read_only=True) as session:
        # PostgreSQL requires an explicit cast from the Recorder's text column.
        data = (
            cast(EventData.shared_data, JSON)
            if session.get_bind().dialect.name == "postgresql"
            else type_coerce(EventData.shared_data, JSON)
        )
        query = (
            select(Events.time_fired_ts, EventData.shared_data)
            .join(EventData, Events.data_id == EventData.data_id)
            .join(EventTypes, Events.event_type_id == EventTypes.event_type_id)
            .where(
                EventTypes.event_type == EVENT_DOORBELL,
                data["profile_id"].as_string() == profile_id,
                data["action"].as_string().in_(("ring", "test_ring", "push")),
            )
            .order_by(Events.time_fired_ts.desc(), Events.event_id.desc())
            .limit(10)
        )
        events = []
        for timestamp, raw in session.execute(query):
            event = json.loads(raw)
            row = {"timestamp": timestamp, "action": event["action"]}
            if event["action"] == "push":
                result = event.get("result")
                row["result"] = (
                    result if result in ("sent", "failed", "missing") else None
                )
                row["test"] = bool(event.get("test"))
            else:
                stations = event.get("stations")
                row["stations"] = stations if isinstance(stations, int) else 0
            events.append(row)
        return events


@_camera_profile_command("chatassistant/camera_history")
@websocket_api.async_response
@_require_station("station_id")
async def ws_camera_history(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read ring, test ring and push outcomes without notification details."""
    if (profile := _get_camera_profile(_get_manager(hass), connection, msg)) is None:
        return
    recorder = hass.data.get(DATA_INSTANCE)
    events = []
    if recorder and await recorder.async_db_ready:
        events = await recorder.async_add_executor_job(
            _camera_history, hass, profile.id
        )
    connection.send_result(msg["id"], {"events": events})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_offer",
        vol.Required("caller_id"): str,
        vol.Required("target_id"): str,
        vol.Required("sdp"): dict,
        vol.Optional("call_mode", default=MODE_VIDEO): vol.In([MODE_VIDEO, MODE_AUDIO]),
    }
)
@websocket_api.async_response
@_require_station("caller_id")
async def ws_call_offer(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Dispatch a call offer to a target station (local or remote)."""
    manager = _get_manager(hass)
    success, result = manager.initiate_call_offer(
        caller_id=msg["caller_id"],
        callee_id=msg["target_id"],
        call_mode=msg["call_mode"],
        sdp=msg["sdp"],
    )

    if not success:
        connection.send_error(msg["id"], "call_failed", result)
        return

    connection.send_result(msg["id"], {"status": "ringing", "session_id": result})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_answer",
        vol.Required("callee_id"): str,
        vol.Required("target_id"): str,
        vol.Required("sdp"): dict,
        vol.Optional("accepted_mode", default=MODE_VIDEO): vol.In([MODE_VIDEO, MODE_AUDIO]),
    }
)
@websocket_api.async_response
@_require_station("callee_id")
async def ws_call_answer(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Accept an incoming call with SDP answer."""
    manager = _get_manager(hass)
    success = manager.accept_call(
        callee_id=msg["callee_id"],
        caller_id=msg["target_id"],
        accepted_mode=msg["accepted_mode"],
        sdp=msg["sdp"],
    )

    if not success:
        connection.send_error(
            msg["id"], "caller_disconnected", "Caller is no longer available"
        )
        return

    connection.send_result(msg["id"], {"status": "connected"})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_reject",
        vol.Required("callee_id"): str,
        vol.Required("target_id"): str,
        vol.Optional("reason", default="declined"): str,
    }
)
@websocket_api.async_response
@_require_station("callee_id")
async def ws_call_reject(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Reject an incoming call offer."""
    manager = _get_manager(hass)
    manager.reject_call(
        callee_id=msg["callee_id"],
        caller_id=msg["target_id"],
        reason=msg["reason"],
    )
    connection.send_result(msg["id"], {"status": "rejected"})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/ice_candidate",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("candidate"): dict,
    }
)
@websocket_api.async_response
@_require_station("sender_id")
async def ws_ice_candidate(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Forward an ICE candidate between peers (local or remote)."""
    manager = _get_manager(hass)
    manager.forward_ice_candidate(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        candidate=msg["candidate"],
    )
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/renegotiate",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("sdp"): dict,
    }
)
@websocket_api.async_response
@_require_station("sender_id")
async def ws_renegotiate(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Pass an ICE-restart offer/answer to the call partner (v2.59.0)."""
    manager = _get_manager(hass)
    ok = manager.forward_renegotiate(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        sdp=msg["sdp"],
    )
    connection.send_result(msg["id"], {"success": ok})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_end",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
    }
)
@websocket_api.async_response
@_require_station("sender_id")
async def ws_call_end(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Terminate an active call session."""
    manager = _get_manager(hass)
    manager.end_call(msg["sender_id"], reason="hangup")
    connection.send_result(msg["id"], {"status": "ended"})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/chat_keys",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
    }
)
@websocket_api.async_response
@_require_station("sender_id")
async def ws_chat_keys(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return public recipient keys for an authorized direct chat."""
    keys = await _get_manager(hass).async_direct_chat_keys(
        msg["sender_id"], msg["target_id"]
    )
    if not keys:
        connection.send_error(
            msg["id"],
            "chat_target_unavailable",
            "The chat partner has no available encryption key",
        )
        return
    own_keys = _get_manager(hass).own_chat_keys(msg["sender_id"])
    connection.send_result(msg["id"], {"keys": keys, "own_keys": own_keys})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_history",
        vol.Required("station_id"): str,
        vol.Required("thread_id"): vol.All(str, vol.Length(min=1, max=128)),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_direct_chat_history(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return HA-stored direct chat history and E2EE status for one thread."""
    manager = _get_manager(hass)
    owner_key = manager.owner_key_for_station(msg["station_id"])
    thread = await manager.direct_chats.async_get_thread(owner_key, msg["thread_id"])
    connection.send_result(
        msg["id"],
        {
            "enabled": manager.direct_chat_history,
            "e2ee_enabled": thread["e2ee_enabled"],
            "e2ee_default": manager.direct_chat_e2ee_default,
            "pin": thread["pin"] if manager.direct_chat_history else None,
            "messages": thread["messages"] if manager.direct_chat_history else [],
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_save",
        vol.Required("station_id"): str,
        vol.Required("thread_id"): vol.All(str, vol.Length(min=1, max=128)),
        vol.Required("entry"): dict,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_direct_chat_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Persist one direct-chat message on Home Assistant."""
    manager = _get_manager(hass)
    if not manager.direct_chat_history:
        connection.send_result(msg["id"], {"saved": False})
        return
    owner_key = manager.owner_key_for_station(msg["station_id"])
    entry = dict(msg["entry"])
    if not await manager.direct_chats.async_append(owner_key, msg["thread_id"], entry):
        connection.send_error(
            msg["id"],
            "e2ee_required",
            "Strict E2EE is active for this thread; plaintext cannot be stored",
        )
        return
    connection.send_result(msg["id"], {"saved": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_meta",
        vol.Required("station_id"): str,
        vol.Required("thread_id"): vol.All(str, vol.Length(min=1, max=128)),
        vol.Required("meta"): dict,
        vol.Optional("who", default="me"): vol.All(str, vol.Length(min=1, max=64)),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_direct_chat_meta(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Persist reaction, edit, delete, or pin updates for a direct-chat thread."""
    manager = _get_manager(hass)
    if not manager.direct_chat_history:
        connection.send_result(msg["id"], {"saved": False})
        return
    owner_key = manager.owner_key_for_station(msg["station_id"])
    await manager.direct_chats.async_apply_meta(
        owner_key, msg["thread_id"], msg["meta"], who=msg["who"]
    )
    connection.send_result(msg["id"], {"saved": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_consent",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("action"): vol.In(["request", "accept", "decline", "disable"]),
    }
)
@websocket_api.async_response
@_require_station("sender_id")
async def ws_direct_chat_consent(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send or answer a mutual-consent request for strict chat E2EE."""
    delivered = await _get_manager(hass).async_forward_chat_e2ee_consent(
        msg["sender_id"], msg["target_id"], msg["action"]
    )
    connection.send_result(msg["id"], {"delivered": delivered})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/direct_chat_clear",
        vol.Required("station_id"): str,
        vol.Required("thread_id"): vol.All(str, vol.Length(min=1, max=128)),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_direct_chat_clear(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete one direct-chat thread from Home Assistant."""
    manager = _get_manager(hass)
    owner_key = manager.owner_key_for_station(msg["station_id"])
    await manager.direct_chats.async_clear_thread(owner_key, msg["thread_id"])
    connection.send_result(msg["id"], {"cleared": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/chat_message",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        # The card sends the unused field as null (text only or photo only);
        # same limits as for the remote partner
        vol.Optional("text"): vol.Any(None, vol.All(str, vol.Length(max=4000))),
        vol.Optional("image"): vol.Any(
            None,
            vol.All(
                str,
                vol.Match(r"^data:image/(jpeg|png|webp);base64,"),
                vol.Length(max=SNAPSHOT_MAX_BYTES * 4 // 3 + 64),
            ),
        ),
        # Video or voice message uploaded before (v2.12.0)
        vol.Optional("media"): vol.Any(
            None,
            {
                vol.Required("id"): vol.All(str, vol.Match(MEDIA_ID_RE)),
                vol.Required("kind"): vol.In(CALL_MEDIA_KINDS),
                vol.Optional("name"): vol.All(str, vol.Length(max=100)),
                vol.Optional("duration"): vol.All(vol.Coerce(float), vol.Range(min=0, max=36000)),
            },
        ),
        vol.Required("timestamp"): vol.Coerce(float),
        vol.Optional("direct", default=False): cv.boolean,
        vol.Optional("encrypted"): dict,
        # Reactions, typed/spoken and live status in the conference (v2.50.0)
        vol.Optional("meta"): dict,
    }
)
@websocket_api.async_response
@_require_station("sender_id")
async def ws_chat_message(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Forward chat messages, pictures, videos and voice messages."""
    manager = _get_manager(hass)
    if msg["direct"] and not msg.get("encrypted"):
        connection.send_error(
            msg["id"],
            "encryption_required",
            "Standalone chat messages must be end-to-end encrypted",
        )
        return
    media = msg.get("media")
    if media:
        found = await hass.async_add_executor_job(find_media, hass, media["id"])
        if found is None:
            connection.send_error(msg["id"], "media_not_found", "Upload the file first")
            return
        stored = found[1]
        media = {
            "id": stored.media_id,
            "kind": media["kind"] if media["kind"] == "voice" else stored.kind,
            "mime": stored.mime,
            "size": stored.size,
            "name": media.get("name") or "",
            "duration": media.get("duration"),
        }
    delivered = manager.forward_chat_message(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        text=msg.get("text"),
        image=msg.get("image"),
        timestamp=msg["timestamp"],
        media=media,
        direct=msg["direct"],
        encrypted=msg.get("encrypted"),
        meta=clean_chat_meta(msg.get("meta")),
    )
    if not delivered:
        connection.send_error(
            msg["id"],
            "chat_target_unavailable",
            "Chat target is not connected or not available to this station",
        )
        return
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/save_external",
        vol.Required("station_id"): cv.string,
        vol.Required("partner_name"): vol.All(cv.string, vol.Length(max=200)),
        vol.Optional("consent_id"): _ROOM_CONSENT_ID,
        vol.Required("lines"): vol.All(
            [
                vol.Schema(
                    {
                        vol.Required("sender"): cv.string,
                        vol.Required("text"): cv.string,
                        vol.Optional("time"): vol.Coerce(float),
                    },
                    extra=vol.REMOVE_EXTRA,
                )
            ],
            vol.Length(max=3000),
        ),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_transcript_save_external(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store the transcript of a room-code call (v2.11.56)."""
    saved = await _get_manager(hass).async_save_external_transcript(
        msg["station_id"], msg["partner_name"], msg["lines"], msg.get("consent_id")
    )
    connection.send_result(msg["id"], {"saved": saved})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/save_test",
        vol.Required("station_id"): cv.string,
        vol.Required("lines"): vol.All(
            [
                vol.Schema(
                    {
                        vol.Required("sender"): vol.All(cv.string, vol.Length(max=80)),
                        vol.Required("text"): vol.All(cv.string, vol.Length(max=2000)),
                        vol.Optional("time"): vol.Coerce(float),
                    },
                    extra=vol.REMOVE_EXTRA,
                )
            ],
            vol.Length(min=1, max=500),
        ),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_transcript_save_test(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save a conversation simulated in the settings (v2.60.0)."""
    manager = _get_manager(hass)
    if not manager.save_transcripts:
        connection.send_error(
            msg["id"], "transcripts_disabled", "Saving transcripts is turned off"
        )
        return
    filename = await manager.async_save_test_transcript(
        msg["station_id"], msg["lines"]
    )
    connection.send_result(msg["id"], {"filename": filename})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript_consent",
        vol.Required("station_id"): cv.string,
        vol.Required("action"): vol.In(["request", "accept", "decline", "stop"]),
        vol.Optional("analysis_notice", default=False): bool,
        vol.Optional("room_consent_id"): _ROOM_CONSENT_ID,
        vol.Optional("room_analysis_confirmed", default=False): bool,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_transcript_consent(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ask the call partners before anything is transcribed, or answer."""
    manager = _get_manager(hass)
    if "room_consent_id" in msg:
        manager.room_transcript_consent(
            msg["station_id"], msg["room_consent_id"], msg["action"],
            msg["analysis_notice"] and msg["room_analysis_confirmed"],
        )
        connection.send_result(msg["id"], {})
        return
    delivered = manager.forward_transcript_consent(
        msg["station_id"], msg["action"], msg["analysis_notice"]
    )
    connection.send_result(msg["id"], {"delivered": delivered})


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/my_addresses"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_my_addresses(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Addresses of this Home Assistant, for its own users only (v2.28.0)."""
    manager = _get_manager(hass)
    items = await async_my_addresses(hass, manager.my_nabu_url, manager.my_extra_urls)
    connection.send_result(msg["id"], {"addresses": items})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/mute_state",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("muted"): bool,
    }
)
@websocket_api.async_response
@_require_station("sender_id")
async def ws_mute_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Show the call partner(s) that this microphone is muted (v2.27.0)."""
    _get_manager(hass).forward_mute_state(msg["sender_id"], msg["target_id"], msg["muted"])
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcription",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("text"): vol.All(str, vol.Length(max=1000)),
        vol.Optional("is_final", default=True): bool,
    }
)
@websocket_api.async_response
@_require_station("sender_id")
async def ws_transcription(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Relay transcription subtitles to call peer (local or remote)."""
    manager = _get_manager(hass)
    stt_bridge = _get_stt_bridge(hass)

    await stt_bridge.async_process_transcription(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        text=msg["text"],
        is_final=msg.get("is_final", True),
    )
    manager.forward_transcription(
        sender_id=msg["sender_id"],
        target_id=msg["target_id"],
        text=msg["text"],
        is_final=msg.get("is_final", True),
    )
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/ping_remote",
    }
)
@websocket_api.async_response
async def ws_ping_remote(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ping the configured remote partner instance."""
    manager = _get_manager(hass)
    is_online = await manager.async_ping_remote()
    connection.send_result(
        msg["id"],
        {
            "success": is_online,
            "remote_enabled": manager.remote_enabled,
            "remote_name": manager.remote_name,
            "remote_provider": manager.remote_provider,
            "stations": manager.list_stations(connection.user.id),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/save_snapshot",
        vol.Required("image"): cv.string,
        vol.Optional("timestamp"): vol.Any(int, float),
        vol.Optional("peer_name"): cv.string,
    }
)
@websocket_api.async_response
async def ws_save_snapshot(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store a visitor snapshot in the private snapshot folder."""
    image_str = msg["image"]
    if "," in image_str:
        image_str = image_str.split(",", 1)[1]
    if len(image_str) > SNAPSHOT_MAX_BYTES * 4 // 3 + 4:
        connection.send_error(msg["id"], "invalid_image", "Image too large")
        return
    try:
        image_data = base64.b64decode(image_str, validate=True)
    except (binascii.Error, ValueError):
        connection.send_error(msg["id"], "invalid_image", "Invalid base64 image")
        return
    if not image_data.startswith(b"\xff\xd8\xff"):
        # Stored and served as .jpg: only accept what really is a JPEG
        connection.send_error(msg["id"], "invalid_image", "Not a JPEG image")
        return

    filename, filepath = await hass.async_add_executor_job(
        save_snapshot, hass, image_data
    )
    connection.send_result(
        msg["id"],
        {"success": True, "url": snapshot_url(filename), "filename": filename},
    )

    manager = _get_manager(hass)
    peer_name = (msg.get("peer_name") or "Besucher")[:64]
    path = str(filepath)
    if manager.telegram_enabled and manager.telegram_send_snapshot:
        hass.async_create_task(manager.async_send_telegram_snapshot(path, peer_name))
    if manager.whatsapp_enabled and manager.whatsapp_send_snapshot:
        hass.async_create_task(manager.async_send_whatsapp_snapshot(path, peer_name))
    if manager.signal_enabled and manager.signal_send_snapshot:
        hass.async_create_task(manager.async_send_signal_snapshot(path, peer_name))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/delete_snapshot",
        vol.Required("filename"): cv.string,
    }
)
@websocket_api.async_response
async def ws_delete_snapshot(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a visitor snapshot."""
    filename = msg["filename"]
    if snapshot_path(hass, filename) is None:
        connection.send_error(msg["id"], "invalid_filename", "Invalid file name")
        return
    success = await hass.async_add_executor_job(delete_snapshot, hass, filename)
    connection.send_result(msg["id"], {"success": success})


async def _async_transcript_access(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> bool:
    """Share the account check across saved transcript endpoints."""
    if await _get_manager(hass).transcript_index.async_can_read(
        msg["filename"], connection.user.id, connection.user.is_admin
    ):
        return True
    error = HomeAssistantError(
        translation_domain=DOMAIN, translation_key="transcript_access_denied"
    )
    connection.send_error(
        msg["id"], "unauthorized", await async_error_text(hass, error)
    )
    return False


async def _async_read_saved_transcript(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> str | None:
    filename = msg["filename"]
    if transcript_path(hass, filename) is None:
        connection.send_error(msg["id"], "invalid_filename", "Invalid file name")
        return None
    if not await _async_transcript_access(hass, connection, msg):
        return None
    try:
        text = await hass.async_add_executor_job(read_transcript, hass, filename)
    except (OSError, UnicodeDecodeError):
        _LOGGER.warning("Could not read saved transcript")
        text = None
    if text is None:
        connection.send_error(msg["id"], "not_found", "Transcript not found")
    return text


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/get",
        vol.Required("filename"): cv.string,
    }
)
@websocket_api.async_response
async def ws_transcript_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the text of a saved call transcript."""
    text = await _async_read_saved_transcript(hass, connection, msg)
    if text is not None:
        connection.send_result(msg["id"], {"filename": msg["filename"], "text": text})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_log/list",
        vol.Required("station_id"): cv.string,
        vol.Optional("since"): vol.Coerce(float),
        vol.Optional("limit", default=1000): vol.All(int, vol.Range(min=1, max=10000)),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_call_log_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Calls of this user (all of them for administrators), newest first (v2.22.0)."""
    log = _get_manager(hass).call_log
    records = log.records(
        msg["station_id"],
        connection.user.id,
        connection.user.is_admin,
        msg.get("since"),
        msg["limit"],
    ) if log.enabled else []
    connection.send_result(
        msg["id"],
        {
            "enabled": log.enabled,
            "visibility": log.visibility,
            "retention_days": log.retention_days,
            "everything": connection.user.is_admin or log.visibility == "all",
            "records": records,
            "messages": _message_stats(hass, connection.user.is_admin),
        },
    )


def _message_stats(hass: HomeAssistant, is_admin: bool) -> dict[str, Any]:
    """Messenger counter for the statistics tab (v2.23.0).

    The messenger itself is for administrators only, so are its numbers.
    """
    hub = hass.data.get(DOMAIN, {}).get("messenger_hub")
    if hub is None or not hub.stats.enabled or not is_admin:
        return {"enabled": False, "days": {}}
    return {"enabled": True, "days": hub.stats.days()}


_EXTERNAL_CALL = vol.Schema(
    {
        vol.Required("timestamp"): vol.Coerce(float),
        vol.Optional("peerName"): vol.Any(None, vol.All(str, vol.Length(max=200))),
        vol.Optional("mode"): vol.Any(None, str),
        vol.Optional("status"): vol.Any(None, str),
        vol.Optional("duration"): vol.Any(None, vol.Coerce(float)),
    },
    extra=vol.REMOVE_EXTRA,
)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_log/add",
        vol.Required("station_id"): cv.string,
        vol.Required("items"): vol.All([_EXTERNAL_CALL], vol.Length(max=200)),
        vol.Optional("source", default="browser"): vol.In(["browser", "room"]),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_call_log_add(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Take over calls only the browser knows: old history, room calls."""
    manager = _get_manager(hass)
    station = manager.get_station(msg["station_id"])
    if not manager.call_log.enabled or station is None:
        connection.send_result(msg["id"], {"added": 0, "enabled": manager.call_log.enabled})
        return
    added = manager.call_log.add_external(station, msg["items"], msg["source"])
    connection.send_result(msg["id"], {"added": added, "enabled": True})


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/call_log/clear"}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_call_log_clear(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete the whole call log (administrators only)."""
    removed = await _get_manager(hass).call_log.async_clear()
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_log/delete_own",
        vol.Required("record_id"): cv.string,
        vol.Optional("station_id"): cv.string,
    }
)
@websocket_api.async_response
async def ws_call_log_delete_own(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete one call-log entry belonging to the calling user (GDPR Art. 17)."""
    manager = _get_manager(hass)
    user_id = connection.user.id if connection.user is not None else None
    station_id = msg.get("station_id")
    if station_id:
        st = manager.get_station(station_id)
        if st is None or (st.user_id and st.user_id != user_id):
            station_id = None
    removed = manager.call_log.delete_own(msg["record_id"], user_id, station_id)
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/snapshots/clear"}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_snapshots_clear(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete all stored visitor snapshots (administrators only)."""
    removed = await _get_manager(hass).async_clear_snapshots()
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/transcripts/clear"}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_transcripts_clear(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete all stored call transcripts (administrators only)."""
    removed = await _get_manager(hass).async_clear_transcripts()
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/privacy/overview"}
)
@websocket_api.async_response
async def ws_privacy_overview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return a sanitized overview of external services and retention TTLs."""
    connection.send_result(msg["id"], _get_manager(hass).privacy_overview())


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/privacy/export_my_data"}
)
@websocket_api.async_response
async def ws_privacy_export_my_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export the calling user's own data in machine-readable JSON (GDPR Art. 15)."""
    user_id = connection.user.id if connection.user is not None else None
    payload = await _get_manager(hass).async_export_user_data(user_id)
    connection.send_result(msg["id"], payload)


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/privacy/diagnostics"}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_privacy_diagnostics(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export an anonymized diagnostics bundle (administrators only, v2.35.4)."""
    payload = await _get_manager(hass).async_anonymized_diagnostics()
    connection.send_result(msg["id"], payload)


@websocket_api.websocket_command(
    {vol.Required("type"): "chatassistant/mutes/list"}
)
@callback
def ws_mutes_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return active contact and messenger chat mutes for this user (v2.35.5)."""
    user_id = connection.user.id if connection.user is not None else None
    connection.send_result(
        msg["id"], _get_manager(hass).user_mutes.list_for(user_id)
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/mutes/set",
        vol.Required("kind"): vol.In(MUTE_KINDS),
        vol.Required("target"): vol.All(cv.string, vol.Length(min=1, max=200)),
        vol.Required("duration"): vol.In(MUTE_DURATIONS),
    }
)
@callback
def ws_mutes_set(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Mute or unmute a contact or messenger chat for this user (v2.35.5)."""
    user_id = connection.user.id if connection.user is not None else None
    result = _get_manager(hass).user_mutes.set_mute(
        user_id, msg["kind"], msg["target"], msg["duration"]
    )
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference/mute_all",
        vol.Required("station_id"): cv.string,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_conference_mute_all(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ask all other participants in the active house conference to mute (host only)."""
    ok, err, count = _get_manager(hass).conference_mute_all_others(msg["station_id"])
    if not ok:
        connection.send_error(
            msg["id"],
            err or "mute_all_failed",
            "Nur der Gastgeber der Konferenz kann alle anderen stummschalten.",
        )
        return
    connection.send_result(msg["id"], {"muted_count": count})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/list",
        vol.Required("station_id"): cv.string,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_transcript_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List the saved transcripts of conversations this station took part in."""
    items = await _get_manager(hass).transcript_index.async_list(
        msg["station_id"], connection.user.is_admin, connection.user.id
    )
    connection.send_result(msg["id"], {"transcripts": items})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/current",
        vol.Required("station_id"): cv.string,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_transcript_current(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return what has been written down so far in the station's call."""
    entries = _get_manager(hass).current_transcript(msg["station_id"])
    connection.send_result(
        msg["id"], {"active": entries is not None, "entries": entries or []}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/process",
        vol.Exclusive("filename", "source"): cv.string,
        vol.Exclusive("text", "source"): vol.All(str, vol.Length(max=200000)),
        vol.Required("action"): vol.In(["summary", "tasks", "minutes", "translate", "custom"]),
        vol.Optional("prompt", default=""): vol.All(str, vol.Length(max=2000)),
        vol.Optional("agent_id", default=""): str,
    }
)
@websocket_api.async_response
async def ws_transcript_process(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Let a conversation agent summarise, translate or answer about a transcript."""
    text = msg.get("text")
    if "filename" in msg:
        text = await _async_read_saved_transcript(hass, connection, msg)
        if text is None:
            return
    if not text:
        connection.send_error(msg["id"], "no_text", "No transcript given")
        return
    try:
        answer = await _get_manager(hass).async_process_transcript(
            text, msg["action"], msg["prompt"], msg["agent_id"]
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "ai_failed", await async_error_text(hass, err))
        return
    connection.send_result(msg["id"], {"text": answer})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/brainstorm/extract",
        vol.Exclusive("filename", "source"): cv.string,
        vol.Exclusive("text", "source"): vol.All(str, vol.Length(max=200000)),
        vol.Optional("agent_id", default=""): str,
    }
)
@websocket_api.async_response
async def ws_brainstorm_extract(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Suggest Brainstorm entries from a protocol (v2.61.0)."""
    text = msg.get("text")
    if "filename" in msg:
        text = await _async_read_saved_transcript(hass, connection, msg)
        if text is None:
            return
    if not text:
        connection.send_error(msg["id"], "no_text", "No transcript given")
        return
    try:
        result = await _get_manager(hass).async_brainstorm_extract(
            text, msg["agent_id"]
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "ai_failed", await async_error_text(hass, err))
        return
    connection.send_result(
        msg["id"],
        brainstorm_bridge.review_items(hass, result["items"], connection.user.id),
    )


def _require_brainstorm_write(connection: websocket_api.ActiveConnection) -> None:
    """Enforce write access for suggestion confirmation and discard."""
    user = connection.user
    if not user.is_admin and any(
        group.id == GROUP_ID_READ_ONLY for group in user.groups
    ):
        raise Unauthorized()


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/brainstorm/suggestions",
        vol.Required("station_id"): cv.string,
        vol.Required("filename"): cv.string,
        vol.Optional("discard", default=False): bool,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_brainstorm_suggestions(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Fetch or discard saved proposals for an accessible transcript."""
    if msg["discard"]:
        _require_brainstorm_write(connection)
    if not await _async_transcript_access(hass, connection, msg):
        return
    index = _get_manager(hass).transcript_index
    async with index.suggestion_review_lock:
        items = await index.async_suggestions(msg["filename"])
        if msg["discard"]:
            if items:
                await index.async_set_suggestions(msg["filename"], [])
            connection.send_result(msg["id"], {})
            return
    connection.send_result(
        msg["id"],
        brainstorm_bridge.review_items(hass, items, connection.user.id),
    )


@_require_station("station_id")
async def _async_add_stored_brainstorm(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Add confirmed proposals and retain any entries that failed."""
    if not await _async_transcript_access(hass, connection, msg):
        return
    index = _get_manager(hass).transcript_index
    filename = msg["filename"]
    async with index.suggestion_review_lock:
        stored = {
            item["suggestion_id"]: item
            for item in await index.async_suggestions(filename)
        }
        selected = {item.get("suggestion_id") for item in msg["items"]}
        if len(selected) != len(msg["items"]) or not selected <= stored.keys():
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="brainstorm_suggestions_unavailable",
            )
        proposals = [
            {
                **stored[item["suggestion_id"]],
                **{key: item[key] for key in ("text", "category") if key in item},
            }
            for item in msg["items"]
        ]
        added, duplicates = await brainstorm_bridge.async_add_items(
            hass, proposals, msg["source"], connection.context(msg),
        )
        handled = {proposals[i]["suggestion_id"] for i in added | duplicates}
        remaining = (
            []
            if handled == selected
            else [item for key, item in stored.items() if key not in handled]
        )
        total = await index.async_set_suggestions(filename, remaining, len(added))
    connection.send_result(
        msg["id"],
        {"added": len(added), "total": total or 0, "duplicates": len(duplicates)},
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/brainstorm/add",
        vol.Required("items"): vol.All(
            [
                vol.Schema(
                    {
                        vol.Required("text"): vol.All(str, vol.Length(min=1, max=300)),
                        vol.Optional("category"): vol.Any(None, vol.All(str, vol.Length(max=80))),
                        vol.Optional("priority"): vol.Any(None, str),
                        vol.Optional("due"): vol.Any(None, str),
                        vol.Optional("assignee"): vol.Any(None, str),
                        vol.Optional("quote"): vol.Any(None, vol.All(str, vol.Length(max=200))),
                        vol.Optional("suggestion_id"): vol.All(int, vol.Range(min=0)),
                    },
                    extra=vol.REMOVE_EXTRA,
                )
            ],
            vol.Length(min=1, max=60),
        ),
        vol.Optional("source", default="ChatAssistant"): vol.All(str, vol.Length(max=80)),
        vol.Optional("filename"): cv.string,
        vol.Optional("station_id"): cv.string,
    }
)
@websocket_api.async_response
async def ws_brainstorm_add(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Create the ticked suggestions in Brainstorm (v2.61.0)."""
    _require_brainstorm_write(connection)
    try:
        if "station_id" in msg or any("suggestion_id" in item for item in msg["items"]):
            if "station_id" not in msg or "filename" not in msg:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="brainstorm_suggestions_unavailable",
                )
            await _async_add_stored_brainstorm(hass, connection, msg)
            return
        if "filename" in msg and not await _async_transcript_access(
            hass, connection, msg
        ):
            return
        index = _get_manager(hass).transcript_index
        async with index.suggestion_review_lock:
            added_positions, duplicates = await brainstorm_bridge.async_add_items(
                hass, msg["items"], msg["source"], connection.context(msg)
            )
        added = len(added_positions)
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "brainstorm_failed", await async_error_text(hass, err))
        return
    total = added
    if added and msg.get("filename"):
        total = await _get_manager(hass).transcript_index.async_count_up(
            msg["filename"], "brainstorm", added
        )
    connection.send_result(
        msg["id"], {"added": added, "total": total, "duplicates": len(duplicates)}
    )


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/message/targets"})
@websocket_api.async_response
async def ws_message_targets(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Echos, to-do lists, Brainstorm and AI the message menu can offer (v2.53.0)."""
    manager = _get_manager(hass)
    connection.send_result(
        msg["id"],
        message_targets(hass, manager.announce_echos, manager.conversation_agent),
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/message/act",
        vol.Required("action"): vol.In(["speak", "note", *AI_ACTIONS]),
        vol.Required("text"): vol.All(str, vol.Length(min=1, max=MESSAGE_TEXT_MAX)),
        vol.Optional("target", default=""): str,
        vol.Optional("sender", default=""): vol.All(str, vol.Length(max=80)),
        vol.Optional("category", default=""): vol.All(str, vol.Length(max=80)),
    }
)
@websocket_api.async_response
async def ws_message_act(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read one chat message aloud, keep it as a note or ask the AI (v2.53.0)."""
    manager = _get_manager(hass)
    action, text, target = msg["action"], msg["text"], msg["target"]
    if not text.strip():
        connection.send_error(msg["id"], "no_text", "No text given")
        return
    try:
        if action == "speak":
            await async_speak(hass, target, text, msg["sender"], manager.announce_echos)
            result: dict[str, Any] = {"ok": True}
        elif action == "note":
            category = msg["category"]
            if category == "auto" and target == "brainstorm":
                # Let the AI pick one of the existing categories (v2.61.0)
                try:
                    found = await manager.async_brainstorm_extract(
                        f"{msg['sender'] or 'Nachricht'}: {text}"
                    )
                    items = found["items"]
                    category = items[0]["category"] if items else ""
                except HomeAssistantError as err:
                    _LOGGER.debug("No category suggestion: %s", err)
                    category = ""
            await async_save_note(
                hass, target, text, msg["sender"], connection.context(msg), category
            )
            result = {"ok": True, "category": category if category != "auto" else ""}
        else:
            answer = await async_ask_ai(hass, manager.conversation_agent, action, text)
            result = {"ok": True, "text": answer}
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "action_failed", await async_error_text(hass, err))
        return
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/delete",
        vol.Required("filename"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_transcript_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a saved call transcript."""
    filename = msg["filename"]
    if transcript_path(hass, filename) is None:
        connection.send_error(msg["id"], "invalid_filename", "Invalid file name")
        return
    success = await hass.async_add_executor_job(delete_transcript, hass, filename)
    manager = _get_manager(hass)
    await manager.transcript_index.async_remove(filename)
    manager.call_log.remove_phone_transcripts([filename])
    connection.send_result(msg["id"], {"success": success})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference_join",
        vol.Required("station_id"): cv.string,
        vol.Optional("conference_id", default="hauskonferenz"): vol.All(
            cv.string, vol.Length(min=1, max=64)
        ),
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_conference_join(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Join a multi-party conference mesh."""
    manager = _get_manager(hass)
    station_id = msg["station_id"]
    conference_id = msg.get("conference_id", "hauskonferenz")
    success, peers = manager.join_conference(station_id, conference_id)
    connection.send_result(
        msg["id"],
        {
            "success": success,
            "conference_id": conference_id,
            "peers": peers,
            "is_host": manager.is_conference_host(station_id, conference_id),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/conference_leave",
        vol.Required("station_id"): cv.string,
    }
)
@websocket_api.async_response
@_require_station("station_id")
async def ws_conference_leave(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Leave an active conference."""
    manager = _get_manager(hass)
    manager.leave_conference(msg["station_id"])
    connection.send_result(msg["id"], {"success": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/get_conferences",
    }
)
@websocket_api.async_response
async def ws_get_conferences(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Retrieve active conferences and their participant counts."""
    manager = _get_manager(hass)
    confs = [
        {"conference_id": conf_id, "participants": len(members)}
        for conf_id, members in manager._conferences.items()
    ]
    connection.send_result(msg["id"], {"conferences": confs})


# ---------- Friends (v2.14.0) ----------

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
    # The QR picture is drawn in the executor; it takes a few milliseconds
    result["qr"] = await hass.async_add_executor_job(invite_qr, result["code"])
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


def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register all ChatAssistant WebSocket commands."""
    commands = [
        ws_register_station,
        ws_automations_list,
        ws_automations_prepare,
        ws_automations_mark,
        ws_set_dnd,
        ws_set_quiet,
        ws_set_presence,
        ws_rename_station,
        ws_subscribe_events,
        ws_cameras,
        ws_camera_prepare,
        ws_camera_unlock,
        ws_camera_history,
        ws_call_offer,
        ws_renegotiate,
        ws_call_answer,
        ws_call_reject,
        ws_call_end,
        ws_ice_candidate,
        ws_chat_keys,
        ws_chat_message,
        ws_direct_chat_clear,
        ws_direct_chat_consent,
        ws_direct_chat_history,
        ws_direct_chat_meta,
        ws_direct_chat_save,
        ws_mute_state,
        ws_my_addresses,
        ws_transcription,
        ws_transcript_consent,
        ws_transcript_save_external,
        ws_transcript_save_test,
        ws_ping_remote,
        ws_save_snapshot,
        ws_delete_snapshot,
        ws_transcript_get,
        ws_transcript_current,
        ws_transcript_list,
        ws_call_log_list,
        ws_call_log_add,
        ws_call_log_clear,
        ws_call_log_delete_own,
        ws_snapshots_clear,
        ws_transcripts_clear,
        ws_privacy_overview,
        ws_privacy_export_my_data,
        ws_privacy_diagnostics,
        ws_mutes_list,
        ws_mutes_set,
        ws_conference_mute_all,
        ws_transcript_process,
        ws_brainstorm_extract,
        ws_brainstorm_suggestions,
        ws_brainstorm_add,
        ws_message_targets,
        ws_message_act,
        ws_transcript_delete,
        ws_conference_join,
        ws_conference_leave,
        ws_get_conferences,
        ws_friends_list,
        ws_friends_invite,
        ws_friends_accept,
        ws_friends_add_room,
        ws_conference_invite_friend,
        ws_conference_join_friend,
        ws_conference_decline_friend,
        ws_friends_update,
        ws_friends_remove,
        ws_phone_config,
        ws_phone_transcript_prepare,
        ws_phone_transcript_consent,
        ws_phone_transcript_save,
        ws_phone_contacts,
        ws_phone_contacts_refresh,
        ws_ice_servers,
        ws_ringtones_list,
        ws_ringtones_delete,
        ws_ringtones_rename,
        ws_phone_dialing,
        ws_phone_answered,
        ws_phone_hold,
        ws_phone_transfer,
    ]
    for cmd in commands:
        websocket_api.async_register_command(hass, cmd)
