"""WebSocket API facade for ChatAssistant (delegates to custom_components.chatassistant.ws)."""

from __future__ import annotations

import asyncio
import base64
import logging
import re
from typing import TYPE_CHECKING, Any
import uuid

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import (
    async_response,
    require_admin,
    websocket_command,
)
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, entity_registry as er

from .access import async_register_command
from .babyphone import OPTIONS as BABYPHONE_OPTIONS, SERVER_MESSAGE, BabyphoneStreamView
from .const import CONF_DOORBELL_PROFILES, DOMAIN
from .door_flow import (
    FlowError,
    default_flow,
    flow_language,
    simulate,
    valid_assistant,
    valid_url,
    validate,
    vocabulary,
)
from .doorbell import (
    VISIT_TYPES,
    DoorbellManager,
    DoorVisit,
    door_bots,
    door_telegram,
    migrate_legacy_doorbell,
)
from .transcripts import (
    _private_analysis_logs,
    get_transcript_agent,
    read_transcript,
    transcript_agent_supported,
)
from .ws.calls import (
    _camera_profiles,
    live_door_station,
    ws_call_answer,
    ws_call_end,
    ws_call_offer,
    ws_call_reject,
    ws_camera_history,
    ws_camera_picture,
    ws_camera_picture_keep,
    ws_camera_picture_send,
    ws_camera_picture_settings,
    ws_camera_picture_targets,
    ws_camera_pictures,
    ws_camera_pictures_delete,
    ws_camera_prepare,
    ws_camera_ring,
    ws_camera_talk,
    ws_camera_talk_audio,
    ws_camera_unlock,
    ws_cameras,
    ws_chat_keys,
    ws_chat_message,
    ws_conference_join,
    ws_conference_leave,
    ws_conference_mute_all,
    ws_delete_snapshot,
    ws_direct_chat_clear,
    ws_direct_chat_consent,
    ws_direct_chat_history,
    ws_direct_chat_meta,
    ws_direct_chat_save,
    ws_door_translate,
    ws_get_conferences,
    ws_ice_candidate,
    ws_ice_servers,
    ws_mute_state,
    ws_my_addresses,
    ws_ping_remote,
    ws_register_station,
    ws_rename_station,
    ws_renegotiate,
    ws_save_snapshot,
    ws_screen_share,
    ws_subscribe_events,
)
from .ws.common import _get_manager, _get_stt_bridge, _require_station
from .ws.door_sign import COMMANDS as DOOR_SIGN_COMMANDS
from .ws.doorbell_setup import COMMANDS as DOORBELL_SETUP_COMMANDS
from .ws.dream_post import COMMANDS as DREAM_POST_COMMANDS
from .ws.error_report import ws_error_report
from .ws.friends import (
    ws_conference_decline_friend,
    ws_conference_invite_friend,
    ws_conference_join_friend,
    ws_friends_accept,
    ws_friends_add_room,
    ws_friends_control,
    ws_friends_display,
    ws_friends_invite,
    ws_friends_list,
    ws_friends_remove,
    ws_friends_update,
)
from .ws.phone import (
    ws_phone_answered,
    ws_phone_config,
    ws_phone_contacts,
    ws_phone_contacts_refresh,
    ws_phone_dialing,
    ws_phone_hold,
    ws_phone_transcript_consent,
    ws_phone_transcript_prepare,
    ws_phone_transcript_save,
    ws_phone_transfer,
)
from .ws.settings import (
    _message_stats,
    ws_automations_list,
    ws_automations_mark,
    ws_automations_prepare,
    ws_brainstorm_add,
    ws_brainstorm_extract,
    ws_brainstorm_suggestions,
    ws_call_log_add,
    ws_call_log_clear,
    ws_call_log_delete_own,
    ws_call_log_list,
    ws_message_act,
    ws_message_targets,
    ws_mutes_list,
    ws_mutes_set,
    ws_ringtones_delete,
    ws_ringtones_list,
    ws_ringtones_rename,
    ws_set_dnd,
    ws_set_presence,
    ws_set_quiet,
)
from .ws.tablet_wake import COMMANDS as TABLET_WAKE_COMMANDS
from .ws.transcripts import (
    ws_privacy_diagnostics,
    ws_privacy_export_my_data,
    ws_privacy_overview,
    ws_snapshots_clear,
    ws_transcript_consent,
    ws_transcript_current,
    ws_transcript_delete,
    ws_transcript_get,
    ws_transcript_list,
    ws_transcript_process,
    ws_transcript_save_external,
    ws_transcript_save_test,
    ws_transcript_search,
    ws_transcription,
    ws_transcripts_clear,
)

__all__ = [
    "_get_manager",
    "_get_stt_bridge",
    "_message_stats",
    "_require_station",
    "async_setup_websocket",
    "read_transcript",
]


@websocket_command(
    {
        vol.Required("type"): "chatassistant/babyphone",
        vol.Required("station_id"): str,
        vol.Required("action"): vol.In(
            [
                "start", "resume", "stop", "ready", "list", "noise", "watch", "offer",
                "answer", "leave", "weights", "feedback", "missed", "examples", "alarms", "review",
                "music_command", "music_state", "battery", "talk", "talk_end",
                "room", "lamp",
            ]
        ),
        vol.Optional("source"): str,
        vol.Optional("peer"): str,
        vol.Optional("token"): vol.All(str, vol.Length(max=64)),
        vol.Optional("sdp"): vol.All(str, vol.Length(max=65536)),
        vol.Optional("profile"): str,
        vol.Optional("trigger"): vol.In(["level", "yamnet"]),
        vol.Optional("score"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1)),
        vol.Optional("seconds"): vol.All(int, vol.Range(min=1)),
        vol.Optional("alert_id"): str,
        vol.Optional("ticket"): str,
        vol.Optional("label"): bool,
        vol.Optional("frames"): list,
        vol.Optional("talk"): bool,
        **BABYPHONE_OPTIONS,
    }
)
@async_response
@_require_station("station_id")
async def ws_babyphone(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Forward local monitor commands only for the owning connection."""
    result = await _get_manager(hass).babyphones.command(
        msg, admin=connection.user.is_admin
    )
    connection.send_result(msg["id"], result)


@websocket_command(
    {
        vol.Required("type"): "chatassistant/babyphone_music",
        vol.Required("station_id"): str,
        vol.Required("token"): vol.All(str, vol.Length(min=1, max=64)),
        vol.Required("entity_id"): cv.entity_domain("media_player"),
        vol.Required("action"): vol.In(["start", "stop", "volume", "duck", "timer"]),
        vol.Optional("minutes", default=0): vol.All(int, vol.Range(min=0, max=60)),
        vol.Optional("volume"): vol.All(vol.Any(float, int), vol.Range(min=0, max=1)),
        vol.Optional("media_content_id"): vol.All(str, vol.Length(min=1, max=4096)),
        vol.Optional("media_content_type"): vol.All(str, vol.Length(min=1, max=128)),
        vol.Optional("shuffle"): bool,
        vol.Optional("similar"): bool,
    }
)
@async_response
@_require_station("station_id")
async def ws_babyphone_music(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Control sleep music for the authenticated sender only."""
    result = await _get_manager(hass).babyphones.music(connection, msg)
    connection.send_result(msg["id"], result)


@websocket_command(
    {
        vol.Required("type"): "chatassistant/babyphone_search",
        vol.Required("station_id"): str,
        vol.Required("entity_id"): cv.entity_domain("media_player"),
        vol.Required("query"): vol.All(str, vol.Length(max=200)),
    }
)
@async_response
@_require_station("station_id")
async def ws_babyphone_search(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Find sleep music in Music Assistant."""
    result = await _get_manager(hass).babyphones.search_music(connection, msg)
    connection.send_result(msg["id"], result)


@websocket_command(
    {
        vol.Required("type"): "chatassistant/babyphone_server",
        vol.Required("name"): vol.All(str, vol.Match(r"^\w[\w .-]{0,47}\Z")),
        vol.Required("data"): SERVER_MESSAGE,
    }
)
@require_admin
@async_response
async def ws_babyphone_server(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """HA grants the Supervisor proxy an admin system account."""
    result = await _get_manager(hass).babyphones.server_command(connection, msg)
    connection.send_result(msg["id"], result)


@websocket_command(
    {
        vol.Required("type"): "chatassistant/babyphone_stats/list",
        vol.Required("station_id"): cv.string,
    }
)
@async_response
@_require_station("station_id")
async def ws_babyphone_stats_list(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return local daily counts visible to this station and account."""
    result = await _get_manager(hass).babyphones.statistics(
        msg["station_id"], connection.user.id, connection.user.is_admin
    )
    connection.send_result(msg["id"], result)


@websocket_command({vol.Required("type"): "chatassistant/babyphone_stats/clear"})
@require_admin
@async_response
async def ws_babyphone_stats_clear(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Clear the complete monitor history, including current session counters."""
    removed = await _get_manager(hass).babyphones.clear_statistics()
    connection.send_result(msg["id"], {"removed": removed})


def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register all ChatAssistant WebSocket commands."""
    hass.http.register_view(BabyphoneStreamView(hass))
    commands = [
        ws_door_flow,
        ws_door_settings,
        ws_door_visit,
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
        ws_camera_ring,
        ws_camera_talk,
        ws_camera_talk_audio,
        ws_camera_history,
        ws_door_translate,
        ws_babyphone,
        ws_babyphone_music,
        ws_babyphone_search,
        ws_babyphone_server,
        ws_babyphone_stats_list,
        ws_babyphone_stats_clear,
        *DOOR_SIGN_COMMANDS,
        *DREAM_POST_COMMANDS,
        *TABLET_WAKE_COMMANDS,
        *DOORBELL_SETUP_COMMANDS,
        ws_call_offer,
        ws_renegotiate,
        ws_screen_share,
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
        ws_camera_picture,
        ws_camera_picture_keep,
        ws_camera_picture_settings,
        ws_camera_picture_targets,
        ws_camera_picture_send,
        ws_camera_pictures,
        ws_camera_pictures_delete,
        ws_delete_snapshot,
        ws_transcript_get,
        ws_transcript_current,
        ws_transcript_list,
        ws_transcript_search,
        ws_call_log_list,
        ws_call_log_add,
        ws_call_log_clear,
        ws_call_log_delete_own,
        ws_snapshots_clear,
        ws_transcripts_clear,
        ws_privacy_overview,
        ws_privacy_export_my_data,
        ws_privacy_diagnostics,
        ws_error_report,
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
        ws_friends_control,
        ws_friends_display,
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
        async_register_command(hass, cmd)


_LOGGER = logging.getLogger(__name__)

# The first of these that is missing goes into the single key that cards from
# before the full list understand.
_FIRST_MISSING = {
    "storage": "storage",
    "disabled": "disabled",
    "no_pipeline": "pipeline",
    "pipeline": "pipeline",
    "own_pipeline": "pipeline",
    "voice": "voice",
    "speech": "speech",
    "agent": "agent",
    "local": "local",
    "connection": "connection",
    "serial": "connection",
}


async def _door_status(
    hass: HomeAssistant, doors: DoorbellManager
) -> list[dict[str, str | list[str]]]:
    """Only expose the mode and missing prerequisites, never private settings."""
    enabled: bool | None = False
    if any(p.assistant.get("mode") != "autonomous" for p in doors.profiles):
        try:
            enabled = bool((await doors.settings.async_load() or {}).get("enabled"))
        except (HomeAssistantError, OSError):
            # Only the classic AI needs this file, so only its rows say so
            _LOGGER.warning("Settings of the classic door AI cannot be read")
            enabled = None
    # Nothing waits from here on: what is shown belongs together
    pipelines = {}
    if "assist_pipeline" in hass.config.components:
        from homeassistant.components.assist_pipeline import async_get_pipelines

        pipelines = {p.id: p for p in async_get_pipelines(hass)}
    suitable = any(p.tts_engine and p.stt_engine for p in pipelines.values())
    registry = er.async_get(hass)
    result: list[dict[str, str | list[str]]] = []
    for profile in doors.profiles:
        if not profile.enabled:
            continue
        config = profile.assistant
        mode = config.get("mode", "assisted" if doors.pipeline else "off")
        local = mode == "assisted"
        # Also while it is off: whoever switches it on should not find more missing
        key = doors.options.get("door_pipeline") if local else config.get("pipeline")
        pipeline = pipelines.get(str(key or ""))
        missing: list[str] = []
        if mode == "autonomous":
            if not valid_url(config):
                missing.append("connection")
            if not config.get("serial"):
                missing.append("serial")
        off = local and (not enabled or not doors.pipeline)
        if off:
            missing.append("storage" if enabled is None else "disabled")
        if mode != "off" and not pipeline:
            # Without a suitable one the options have nothing to choose from
            if not suitable:
                missing.append("no_pipeline")
            elif not off:
                missing.append("pipeline" if local else "own_pipeline")
        elif mode != "off" and pipeline:
            if not pipeline.tts_engine or not pipeline.tts_language:
                missing.append("voice")
            if not pipeline.stt_engine or not pipeline.stt_language:
                missing.append("speech")
            if local:
                agent = pipeline.conversation_engine
                if (
                    not agent
                    or getattr(registry.async_get(agent), "platform", None) != "ollama"
                    or not transcript_agent_supported(get_transcript_agent(hass, agent))
                ):
                    missing.append("agent")
                if any(
                    engine
                    and getattr(registry.async_get(engine), "platform", None)
                    != "wyoming"
                    for engine in (pipeline.stt_engine, pipeline.tts_engine)
                ):
                    missing.append("local")
        first = next((old for key, old in _FIRST_MISSING.items() if key in missing), "")
        result.append(
            {
                # Stable, unlike the name, so the card never matches by name
                "id": profile.id,
                "name": profile.name,
                "mode": mode,
                "missing": first,
                "missing_all": missing,
            }
        )
    return result


@websocket_command(
    {
        vol.Required("type"): "chatassistant/door_flow",
        vol.Required("action"): vol.In(
            ("status", "list", "configure", "get", "set", "reset", "simulate")
        ),
        vol.Optional("profile_id"): str,
        vol.Optional("mode"): vol.In(("off", "assisted", "autonomous")),
        vol.Optional("source"): vol.In(("standard", "custom")),
        vol.Optional("revision"): vol.All(int, vol.Range(min=0)),
        vol.Optional("flow"): dict,
        vol.Optional("current"): str,
        vol.Optional("answer"): vol.All(str, vol.Length(max=500)),
        vol.Optional("repeated"): bool,
        vol.Optional("count"): vol.All(int, vol.Range(min=0, max=3)),
        vol.Optional("english"): bool,
        vol.Optional("presence"): bool,
    }
)
@require_admin
@async_response
async def ws_door_flow(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Keep drafts and simulated replies off the service event bus."""
    doors = _get_manager(hass).doorbells
    action = msg["action"]
    if action == "status":
        connection.send_result(msg["id"], await _door_status(hass, doors))
        return
    if action == "list":
        fallback = "assisted" if doors.pipeline else "off"
        connection.send_result(
            msg["id"],
            [
                {
                    "id": p.id,
                    "name": p.name,
                    "enabled": p.enabled,
                    "mode": p.assistant.get("mode", fallback),
                    "source": p.assistant.get("flow", "standard"),
                }
                for p in doors.profiles
            ],
        )
        return
    profile = next((p for p in doors.profiles if p.id == msg.get("profile_id")), None)
    if not profile:
        connection.send_result(msg["id"], {"error": "profile"})
        return
    if action == "configure":
        entry = hass.config_entries.async_entries(DOMAIN)[0]
        profiles = migrate_legacy_doorbell({**entry.data, **entry.options})
        raw = next((p for p in profiles if p.get("id") == profile.id), None)
        if raw is None or "mode" not in msg or "source" not in msg:
            connection.send_result(msg["id"], {"error": "profile"})
            return
        settings = {
            **(raw.get("assistant") or {}),
            "mode": msg["mode"],
            "flow": msg["source"],
        }
        if msg["mode"] == "autonomous":
            pipelines = []
            if "assist_pipeline" in hass.config.components:
                from homeassistant.components.assist_pipeline import async_get_pipelines

                pipelines = [
                    p.id
                    for p in async_get_pipelines(hass)
                    if p.tts_engine and p.stt_engine
                ]
            check_settings = {
                **settings,
                **(
                    {"camera_entity": (raw.get("live") or {}).get("camera_entity", "")}
                    if (raw.get("live") or {}).get("camera_entity")
                    else {}
                ),
            }
            if not valid_assistant(check_settings, pipelines, hass=hass):
                connection.send_result(msg["id"], {"error": "setup"})
                return
        if msg["mode"] == "assisted" and not doors.pipeline:
            connection.send_result(msg["id"], {"error": "pilot"})
            return
        profiles[profiles.index(raw)] = {**raw, "assistant": settings}
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_DOORBELL_PROFILES: profiles}
        )
        connection.send_result(msg["id"], {"saved": True})
        return
    try:
        if action == "simulate":
            validate(msg.get("flow", {}))
            result = simulate(
                msg["flow"],
                msg.get("current", ""),
                msg.get("answer", ""),
                msg.get("repeated", False),
                count=msg.get("count", 0),
                english=msg.get("english", False),
                presence=msg.get("presence", True),
                translations=await vocabulary(hass, "en"),
            )
            if result["reason"] == "limit" and not result["text"]:
                language = flow_language(hass, profile.assistant)
                fallback = "help" if msg.get("presence", True) else "message"
                result["text"] = (await vocabulary(hass, language))[fallback]
        elif action != "get" and "revision" not in msg:
            result = {"error": "revision"}
        else:
            result = await doors.flows.access(
                profile.id,
                await default_flow(hass, profile.assistant),
                action,
                msg.get("flow"),
                msg.get("revision"),
            )
    except FlowError as error:
        result = {"error": error.reason, "index": error.index}
    except ValueError:
        result = {"error": "revision" if action in ("set", "reset") else "step"}
    connection.send_result(msg["id"], result)


_SHORT = vol.All(str, vol.Length(max=500))
_TIME = vol.All(str, vol.Match(r"^(?:(?:[01]\d|2[0-3]):[0-5]\d)?$"))
_SENSOR = vol.All(str, vol.Match(r"^(?:(?:binary_)?sensor\.[a-z0-9_]+)?$"))
_ROUTE = {
    vol.Required("route"): vol.In(("", "chat", "push", "echo", "ring")),
    vol.Optional("target"): _SHORT,
}
_VISIT = {
    **_ROUTE,
    vol.Required("enabled"): bool,
    vol.Required("knowledge"): vol.All(str, vol.Length(max=2400)),
    vol.Required("quick"): vol.All(str, vol.Length(max=2400)),
}
_VISITS = {
    vol.Required("unknown"): _ROUTE,
    vol.Optional("appointment"): {
        **_VISIT,
        vol.Optional("keywords"): _SHORT,
        vol.Optional("calendar"): vol.All(
            str, vol.Match(r"^(?:calendar\.[a-z0-9_]+)?$")
        ),
    },
    vol.Optional("parcel"): {
        **_VISIT,
        vol.Optional("keywords"): _SHORT,
        vol.Optional("dropoff"): vol.All(str, vol.Length(max=200)),
        vol.Optional("label_sensor"): _SENSOR,
        vol.Optional("labels"): _SHORT,
        vol.Optional("shipment"): _SENSOR,
    },
    vol.Optional("shopping"): {
        **_VISIT,
        vol.Optional("keywords"): _SHORT,
        vol.Optional("start"): _TIME,
        vol.Optional("end"): _TIME,
    },
    vol.Optional("private"): {
        **_VISIT,
        vol.Optional("faces"): bool,
        vol.Optional("face_sensor"): _SENSOR,
        vol.Optional("trained"): _SHORT,
    },
}


DOOR_SETTINGS = {
    vol.Required("enabled"): bool,
    vol.Optional("visits"): _VISITS,
    vol.Optional("auto_station"): vol.All(str, vol.Length(max=128)),
    vol.Optional("snapshot"): bool,
    vol.Optional("bot"): vol.All(str, vol.Length(max=64)),
    vol.Optional("senders"): vol.All(
        [vol.All(str, vol.Match(r"^[1-9][0-9]{0,18}$"))], vol.Length(max=32)
    ),
    vol.Optional("chat_id", default=""): vol.All(
        str, vol.Match(r"^(?:-?[1-9][0-9]{0,18})?$")
    ),
    vol.Required("knowledge"): vol.All(str, vol.Length(max=2400)),
    vol.Required("quick"): vol.All(str, vol.Length(max=2400)),
}


async def validate_door_settings(
    hass: HomeAssistant,
    settings: dict[str, Any],
    *,
    previous: dict[str, Any] | None = None,
) -> str | None:
    """Check destinations and bind Telegram to the verified account."""
    for profile in settings.get("visits", {}).values():
        route, target = profile["route"], profile.get("target", "")
        if (
            (route == "push" and not re.fullmatch(r"mobile_app_[a-z0-9_]+", target))
            or (
                route == "echo"
                and not re.fullmatch(r"media_player\.[a-z0-9_]+", target)
            )
            or (route == "chat" and not settings.get("chat_id"))
        ):
            return "invalid_target"
    chat_id = settings.get("chat_id", "")
    if chat_id.startswith("-") and not settings.get("senders"):
        return "invalid_chat"
    # Keep the verified account even when the provider is currently offline.
    if (
        previous
        and "account" in previous
        and previous.get("chat_id") == chat_id
        and previous.get("bot", "") == settings.get("bot", "")
    ):
        settings["account"] = previous["account"]
        return None
    if bot := settings.get("bot"):
        if f"{bot}/{chat_id}" not in door_bots(hass):
            return "invalid_chat"
        settings["account"] = 0  # the config entry identifies the bot
    elif chat_id:
        module = door_telegram(hass)
        account = getattr(module, "_user_id", None)
        try:
            with _private_analysis_logs():
                async with asyncio.timeout(15):
                    chats = await module.async_list_chats(100) if account else []
        except Exception:  # noqa: BLE001 - no provider details
            return "chat_unavailable"
        if (
            module is not door_telegram(hass)
            or getattr(module, "_user_id", None) != account
            or str(account) == chat_id
            or not any(
                c["id"] == chat_id
                and c["kind"] == ("group" if chat_id.startswith("-") else "user")
                for c in chats
            )
        ):
            return "invalid_chat"
        settings["account"] = account
    return None


@websocket_command(
    {
        vol.Required("type"): "chatassistant/door_settings",
        vol.Optional("settings"): DOOR_SETTINGS,
    }
)
@require_admin
@async_response
async def ws_door_settings(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Keep publishable notes outside config-entry diagnostics."""
    doors = _get_manager(hass).doorbells
    if "settings" in msg:
        settings = msg["settings"]
        if error := await validate_door_settings(hass, settings):
            connection.send_error(msg["id"], error, "Invalid door settings")
            return
        await doors.settings.async_save(settings)
        if doors.visit:
            doors.visit.stop()
    else:
        settings = await doors.settings.async_load() or {}
    public = {k: v for k, v in settings.items() if k != "account"}
    connection.send_result(
        msg["id"],
        {
            **public,
            "available": bool(doors.pipeline),
            "bots": door_bots(hass),
        },
    )


@websocket_command(
    {
        vol.Required("type"): "chatassistant/door_visit",
        vol.Required("station_id"): str,
        vol.Required("event_id"): str,
        vol.Required("action"): vol.In(
            (
                "watch",
                "live",
                "start",
                "played",
                "audio",
                "quick",
                "accept",
                "stop",
                "select",
                "talk",
                "switch",
                "relay",
            )
        ),
        vol.Optional("profile_id"): str,
        vol.Optional("index"): vol.All(int, vol.Range(min=0, max=11)),
        vol.Optional("kind"): vol.In(VISIT_TYPES),
        vol.Optional("pcm"): vol.All(str, vol.Length(max=320000)),
    }
)
@require_admin
@async_response
@_require_station("station_id")
async def ws_door_visit(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Only registered local admin stations targeted by this ring may participate."""
    manager = _get_manager(hass)
    doors = manager.doorbells
    action = msg["action"]
    key = (connection, msg["station_id"])
    visit = doors.visit
    if action == "live":
        target = await live_door_station(manager, connection, key[1])
        profile = next(
            (
                p
                for p in _camera_profiles(manager, connection, key[1])
                if p.id == msg.get("profile_id")
                and (not p.target_stations or target in p.target_stations)
            ),
            None,
        )
        if not target or not profile or doors.visit:
            connection.send_error(msg["id"], "invalid_visit", "Invalid visit")
            return
        visit = doors.visit = DoorVisit(doors, profile, uuid.uuid4().hex)
        visit.live_station = target
        visit.phase = "connecting"
        visit.peer = key
        visit.targets = [target, key[1]]
        manager.send_to_station(
            target, {"event_type": "door_speaker", "event_id": visit.event_id}
        )
    valid = False
    if (
        visit
        and (action == "live" or visit.event_id == msg["event_id"])
        and (not visit.targets or msg["station_id"] in visit.targets)
    ):
        if action in ("live", "watch") and key not in visit.watchers:
            if visit.live_station:
                # The initiator was authorized above. Only the assigned speaker
                # may join, and it can never transmit microphone audio.
                if action == "watch":
                    if key[1] != visit.live_station or visit.owner is not None:
                        connection.send_error(msg["id"], "invalid_visit", "Invalid visit")
                        return
                    visit.owner = key
                    visit.speaker = visit.peer
                    visit.phase = "intercom"
            else:
                settings = await doors.settings.async_load() or {}
                if (
                    (not settings.get("enabled") and visit.phase != "autonomous")
                    or doors.visit is not visit
                    or key in visit.watchers
                ):
                    connection.send_error(msg["id"], "invalid_visit", "Invalid visit")
                    return
                visit.auto_station = settings.get("auto_station", "")

            def cancel() -> None:
                visit.watchers.pop(key, None)
                if key in (visit.owner, visit.peer):
                    visit.stop()

            connection.subscriptions[msg["id"]] = cancel
            visit.watchers[key] = lambda data: connection.send_message(
                event_message(msg["id"], data)
            )
            connection.send_result(msg["id"])
            visit.publish()
            return
        if key in visit.watchers:
            if action == "stop" or (action == "accept" and visit.peer is None):
                visit.stop("accepted" if action == "accept" else "ended")
                valid = True
            elif visit.peer is not None:
                if action == "relay":
                    valid = visit.relay(key, msg.get("pcm", ""))
                elif action == "switch" and key == visit.peer and not visit.live_station:
                    visit.speaker = (
                        visit.peer if visit.speaker == visit.owner else visit.owner
                    )
                    visit.publish()
                    valid = True
            elif action == "talk" and visit.owner is not None and key != visit.owner:
                visit.takeover(key)
                valid = True
            elif action == "start":
                settings = await doors.settings.async_load() or {}
                if doors.visit is visit and key in visit.watchers:
                    valid = visit.start(key, settings)
            elif (
                action == "select"
                and visit.introduced
                and visit.phase in ("play", "listen")
            ):
                if msg.get("kind") in visit.profiles:
                    visit.select(msg["kind"], manual=True)
                    valid = True
            elif action == "quick" and visit.phase != "ready":
                index = msg.get("index", -1)
                if 0 <= index < len(visit.quick):
                    visit.respond(visit.quick[index])
                    valid = True
            elif key == visit.owner:
                if action == "played" and visit.phase == "play":
                    visit.played()
                    valid = True
                elif action == "audio" and visit.phase == "listen":
                    try:
                        pcm = base64.b64decode(msg.get("pcm", ""), validate=True)
                    except ValueError:
                        pcm = b""
                    if pcm and len(pcm) % 2 == 0:
                        visit.run(pcm)
                        valid = True
    if valid:
        connection.send_result(msg["id"])
    else:
        connection.send_error(msg["id"], "invalid_visit", "Invalid visit")
