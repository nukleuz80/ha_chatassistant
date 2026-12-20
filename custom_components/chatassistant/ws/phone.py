"""ChatAssistant WebSocket handlers: phone."""
from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import config_validation as cv

from ..const import PHONE_WS_PATH
from ..error_text import async_error_text
from ..telephony import ECHO_TEST, NUMBER_RE, SIP_DOMAIN, SIP_USER, sip_password
from .common import _get_manager, _require_station


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/phone/config"})
@ws_decorators.async_response
async def ws_phone_config(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Landline login for the card (v2.32.0): signed tunnel path and SIP account."""
    manager = _get_manager(hass)
    phone = manager.phone
    if connection.user.is_admin:
        result = phone.status()
    else:
        if not manager.stations.owns_local_station(connection):
            raise Unauthorized
        result = {
            "enabled": phone.enabled,
            "connected": phone.connected,
            "registered": phone.registered,
            "fritz_reachable": phone.fritz_reachable,
            "fritz_error": phone.fritz_error,
            "lines": [
                {key: line[key] for key in ("id", "trunk", "label", "registered", "error")}
                for line in phone.lines_list()
            ],
        }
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


_PHONE_TRANSCRIPT_FIELDS: dict[str | vol.Marker, Any] = {
    vol.Required("station_id"): cv.string,
    vol.Required("number"): vol.All(str, vol.Length(max=40)),
    vol.Required("direction"): vol.In(["in", "out"]),
    vol.Required("started"): vol.Any(int, float),
}


_PHONE_CALL_ID = vol.All(str, vol.Length(min=1, max=128))


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/transcript/prepare",
        **_PHONE_TRANSCRIPT_FIELDS,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_phone_transcript_prepare(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Resolve the live call ID before opening its consent dialog."""
    call_id = _get_manager(hass).phone_transcript_call_id(
        msg["station_id"], msg["number"], msg["direction"], float(msg["started"])
    )
    connection.send_result(msg["id"], {"call_id": call_id})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/transcript/consent",
        vol.Required("station_id"): cv.string,
        vol.Required("call_id"): _PHONE_CALL_ID,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_phone_transcript_consent(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Record the informed consent confirmed by the station on the live call."""
    confirmed = _get_manager(hass).grant_phone_transcript_analysis(
        msg["station_id"], msg["call_id"],
    )
    connection.send_result(msg["id"], {"confirmed": confirmed})


@ws_decorators.websocket_command(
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
@ws_decorators.async_response
@_require_station("station_id")
async def ws_phone_transcript_save(
    hass: HomeAssistant,
    connection: ActiveConnection,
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
        connection.send_error(
            msg["id"],
            err.translation_key or "phone_call_not_found",
            await async_error_text(hass, err),
        )
        return
    connection.send_result(
        msg["id"], {"saved": filename is not None, "filename": filename}
    )


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/phone/contacts"})
@ws_decorators.async_response
async def ws_phone_contacts(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """FRITZ!Box phone book for search while dialling (v2.33.0)."""
    manager = _get_manager(hass)
    phone = manager.phone
    book = phone.phonebook
    if connection.user.is_admin:
        result = book.status()
    elif phone.enabled and manager.stations.owns_local_station(connection):
        result = {}
    else:
        raise Unauthorized
    result["contacts"] = (
        [c.as_dict() for c in book.contacts] if phone.enabled or book.enabled else []
    )
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/phone/contacts_refresh"}
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_phone_contacts_refresh(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read the FRITZ!Box phone book again now."""
    book = _get_manager(hass).phone.phonebook
    ok = await book.async_refresh()
    connection.send_result(msg["id"], {**book.status(), "ok": ok})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/dialing",
        vol.Required("station_id"): cv.string,
        vol.Required("number"): vol.Match(NUMBER_RE),
        vol.Optional("line", default=""): cv.string,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_phone_dialing(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The card is about to dial: so the call log knows who called out."""
    _get_manager(hass).phone.note_dialing(msg["station_id"], msg["number"], msg.get("line", ""))
    connection.send_result(msg["id"], {})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/answered",
        vol.Required("station_id"): cv.string,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_phone_answered(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The card took the incoming landline call."""
    ok = _get_manager(hass).phone.note_answered(msg["station_id"])
    connection.send_result(msg["id"], {"ok": ok})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/hold",
        vol.Required("station_id"): cv.string,
        vol.Required("held"): cv.boolean,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_phone_hold(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Toggle hold state for the active landline call (v2.37.0)."""
    ok = _get_manager(hass).phone.note_hold(msg["station_id"], bool(msg["held"]))
    connection.send_result(msg["id"], {"ok": ok, "held": bool(msg["held"])})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/phone/transfer",
        vol.Required("station_id"): cv.string,
        vol.Required("target_station_id"): cv.string,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_phone_transfer(
    hass: HomeAssistant,
    connection: ActiveConnection,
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
