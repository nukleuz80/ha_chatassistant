"""ChatAssistant WebSocket handlers: settings."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.auth.const import GROUP_ID_READ_ONLY
from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import config_validation as cv

from .. import brainstorm_bridge
from ..automation_context import automation_context, set_automation_mark, starter_config
from ..const import DOMAIN, PRESENCE_MODES
from ..error_text import async_error_text
from ..message_actions import (
    AI_ACTIONS,
    MESSAGE_TEXT_MAX,
    async_ask_ai,
    async_save_note,
    async_speak,
    message_targets,
)
from ..mute_store import MUTE_DURATIONS, MUTE_KINDS
from ..quiet import DURATIONS
from ..runtime_data import get_runtime_data
from ..session_manager import SessionManager
from ..texts import home_text
from .common import _LOGGER, _get_manager, _require_station
from .transcripts import _async_read_saved_transcript, _async_transcript_access


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/automations/list"}
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_automations_list(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List native automations related to ChatAssistant."""
    connection.send_result(msg["id"], automation_context(hass))


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/automations/prepare",
        vol.Required("starter"): cv.string,
        vol.Optional("profile_id"): cv.string,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_automations_prepare(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Prepare a bounded native HA automation config."""
    try:
        automation_id, config = starter_config(
            hass, msg["starter"], msg.get("profile_id") or None
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_starter", str(err))
        return
    connection.send_result(
        msg["id"], {"id": automation_id, "config": config}
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/automations/mark",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("marked"): cv.boolean,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_automations_mark(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Set the ChatAssistant label and category on one automation."""
    try:
        result = set_automation_mark(hass, msg["entity_id"], msg["marked"])
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_entity", str(err))
        return
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/set_dnd",
        vol.Required("station_id"): cv.string,
        vol.Required("dnd"): cv.boolean,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_set_dnd(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Set Do-Not-Disturb status for a station."""
    manager: SessionManager = _get_manager(hass)
    success = manager.set_station_dnd(msg["station_id"], msg["dnd"])
    connection.send_result(msg["id"], {"success": success, "dnd": msg["dnd"]})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/set_presence",
        vol.Required("presence"): vol.In(PRESENCE_MODES),
        vol.Optional("station_id"): cv.string,
        vol.Optional("duration", default="always"): vol.In(DURATIONS),
    }
)
@ws_decorators.async_response
async def ws_set_presence(
    hass: HomeAssistant,
    connection: ActiveConnection,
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


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/set_quiet",
        vol.Required("station_id"): cv.string,
        vol.Required("duration"): vol.In(DURATIONS),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_set_quiet(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Quiet mode for a station: rings without a sound (v2.31.0)."""
    manager: SessionManager = _get_manager(hass)
    until = manager.set_station_quiet(msg["station_id"], msg["duration"])
    connection.send_result(
        msg["id"],
        {"quiet": manager.quiet.is_quiet(msg["station_id"]), "quiet_until": until},
    )


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/ringtones/list"})
@ws_decorators.async_response
async def ws_ringtones_list(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Uploaded ringtones (v2.34.0)."""
    from ..ringtones import RINGTONE_MAX_BYTES, RINGTONE_MAX_COUNT, async_get_ringtones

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
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> Any:
    from ..ringtones import async_get_ringtones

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


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/ringtones/delete", vol.Required("tone_id"): cv.string}
)
@ws_decorators.async_response
async def ws_ringtones_delete(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete an own ringtone (uploader or admin)."""
    if (store := await _own_ringtone(hass, connection, msg)) is not None:
        connection.send_result(msg["id"], {"ok": await store.async_delete(msg["tone_id"])})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/ringtones/rename",
        vol.Required("tone_id"): cv.string,
        vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=100)),
    }
)
@ws_decorators.async_response
async def ws_ringtones_rename(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Rename an own ringtone (uploader or admin)."""
    if (store := await _own_ringtone(hass, connection, msg)) is not None:
        ok = await store.async_rename(msg["tone_id"], msg["name"])
        connection.send_result(msg["id"], {"ok": ok, "name": store.tones[msg["tone_id"]].name})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_log/list",
        vol.Required("station_id"): cv.string,
        vol.Optional("since"): vol.Coerce(float),
        vol.Optional("limit", default=1000): vol.All(int, vol.Range(min=1, max=10000)),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_call_log_list(
    hass: HomeAssistant,
    connection: ActiveConnection,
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
        _get_manager(hass).access.areas(connection.user.id),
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
    runtime_data = get_runtime_data(hass)
    hub = runtime_data.messenger_hub if runtime_data is not None else None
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


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_log/add",
        vol.Required("station_id"): cv.string,
        vol.Required("items"): vol.All([_EXTERNAL_CALL], vol.Length(max=200)),
        vol.Optional("source", default="browser"): vol.In(["browser", "room"]),
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_call_log_add(
    hass: HomeAssistant,
    connection: ActiveConnection,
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


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/call_log/clear"}
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_call_log_clear(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete the whole call log (administrators only)."""
    removed = await _get_manager(hass).call_log.async_clear()
    connection.send_result(msg["id"], {"removed": removed})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/call_log/delete_own",
        vol.Required("record_id"): cv.string,
        vol.Optional("station_id"): cv.string,
    }
)
@ws_decorators.async_response
async def ws_call_log_delete_own(
    hass: HomeAssistant,
    connection: ActiveConnection,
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


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/mutes/list"}
)
@callback
def ws_mutes_list(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return active contact and messenger chat mutes for this user (v2.35.5)."""
    user_id = connection.user.id if connection.user is not None else None
    connection.send_result(
        msg["id"], _get_manager(hass).user_mutes.list_for(user_id)
    )


@ws_decorators.websocket_command(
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
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Mute or unmute a contact or messenger chat for this user (v2.35.5)."""
    user_id = connection.user.id if connection.user is not None else None
    result = _get_manager(hass).user_mutes.set_mute(
        user_id, msg["kind"], msg["target"], msg["duration"]
    )
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/brainstorm/extract",
        vol.Exclusive("filename", "source"): cv.string,
        vol.Exclusive("text", "source"): vol.All(str, vol.Length(max=200000)),
        vol.Optional("agent_id", default=""): str,
    }
)
@ws_decorators.async_response
async def ws_brainstorm_extract(
    hass: HomeAssistant,
    connection: ActiveConnection,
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
        {
            **brainstorm_bridge.review_items(
                hass, result["items"], connection.user.id
            ),
            "incomplete": result["incomplete"],
        },
    )


def _require_brainstorm_write(connection: ActiveConnection) -> None:
    """Enforce write access for suggestion confirmation and discard."""
    user = connection.user
    if not user.is_admin and any(
        group.id == GROUP_ID_READ_ONLY for group in user.groups
    ):
        raise Unauthorized()


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/brainstorm/suggestions",
        vol.Required("station_id"): cv.string,
        vol.Required("filename"): cv.string,
        vol.Optional("discard", default=False): bool,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_brainstorm_suggestions(
    hass: HomeAssistant,
    connection: ActiveConnection,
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
        {
            **brainstorm_bridge.review_items(hass, items, connection.user.id),
            "incomplete": await index.async_suggestion_note(msg["filename"]),
        },
    )


@_require_station("station_id")
async def _async_add_stored_brainstorm(
    hass: HomeAssistant,
    connection: ActiveConnection,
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


@ws_decorators.websocket_command(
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
@ws_decorators.async_response
async def ws_brainstorm_add(
    hass: HomeAssistant,
    connection: ActiveConnection,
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


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/message/targets"}
)
@ws_decorators.async_response
async def ws_message_targets(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Echos, to-do lists, Brainstorm and AI the message menu can offer (v2.53.0)."""
    manager = _get_manager(hass)
    connection.send_result(
        msg["id"],
        message_targets(hass, manager.announce_echos, manager.conversation_agent),
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/message/act",
        vol.Required("action"): vol.In(["speak", "note", *AI_ACTIONS]),
        vol.Required("text"): vol.All(str, vol.Length(min=1, max=MESSAGE_TEXT_MAX)),
        vol.Optional("target", default=""): str,
        vol.Optional("sender", default=""): vol.All(str, vol.Length(max=80)),
        vol.Optional("category", default=""): vol.All(str, vol.Length(max=80)),
    }
)
@ws_decorators.async_response
async def ws_message_act(
    hass: HomeAssistant,
    connection: ActiveConnection,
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
                        f"{msg['sender'] or home_text(hass, 'note_message')}: {text}"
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
