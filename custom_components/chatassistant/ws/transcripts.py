"""ChatAssistant WebSocket handlers: transcripts."""
from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from ..const import DOMAIN, TRANSCRIPT_MAX_FILES
from ..error_text import async_error_text
from ..transcripts import (
    delete_transcript,
    read_transcript,
    search_transcripts,
    transcript_path,
)
from .common import (
    _LOGGER,
    _ROOM_CONSENT_ID,
    _get_manager,
    _get_stt_bridge,
    _require_station,
)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/save_external",
        vol.Required("station_id"): cv.string,
        vol.Required("partner_name"): vol.All(cv.string, vol.Length(max=200)),
        # Accept the field from cached cards without granting analysis.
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
@ws_decorators.async_response
@_require_station("station_id")
async def ws_transcript_save_external(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store the transcript of a room-code call (v2.11.56)."""
    saved = await _get_manager(hass).async_save_external_transcript(
        msg["station_id"], msg["partner_name"], msg["lines"]
    )
    connection.send_result(msg["id"], {"saved": saved})


@ws_decorators.websocket_command(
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
@ws_decorators.async_response
@_require_station("station_id")
async def ws_transcript_save_test(
    hass: HomeAssistant,
    connection: ActiveConnection,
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


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript_consent",
        vol.Required("station_id"): cv.string,
        vol.Required("action"): vol.In(["request", "accept", "decline", "stop"]),
        vol.Optional("analysis_notice", default=False): bool,
        vol.Optional("room_consent_id"): _ROOM_CONSENT_ID,
        vol.Optional("room_analysis_confirmed", default=False): bool,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_transcript_consent(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ask the call partners before anything is transcribed, or answer."""
    if "room_consent_id" in msg:
        # Cached cards may still report local approval for a room call.
        connection.send_result(msg["id"], {})
        return
    delivered = _get_manager(hass).forward_transcript_consent(
        msg["station_id"], msg["action"], msg["analysis_notice"]
    )
    connection.send_result(msg["id"], {"delivered": delivered})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcription",
        vol.Required("sender_id"): str,
        vol.Required("target_id"): str,
        vol.Required("text"): vol.All(str, vol.Length(max=1000)),
        vol.Optional("is_final", default=True): bool,
    }
)
@ws_decorators.async_response
@_require_station("sender_id")
async def ws_transcription(
    hass: HomeAssistant,
    connection: ActiveConnection,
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


async def _async_transcript_access(
    hass: HomeAssistant,
    connection: ActiveConnection,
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
    connection: ActiveConnection,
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


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/get",
        vol.Required("filename"): cv.string,
    }
)
@ws_decorators.async_response
async def ws_transcript_get(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the text of a saved call transcript."""
    text = await _async_read_saved_transcript(hass, connection, msg)
    if text is not None:
        connection.send_result(msg["id"], {"filename": msg["filename"], "text": text})


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/snapshots/clear"}
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_snapshots_clear(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete all stored visitor snapshots (administrators only)."""
    removed = await _get_manager(hass).async_clear_snapshots()
    connection.send_result(msg["id"], {"removed": removed})


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/transcripts/clear"}
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_transcripts_clear(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete all stored call transcripts (administrators only)."""
    removed = await _get_manager(hass).async_clear_transcripts()
    connection.send_result(msg["id"], {"removed": removed})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/privacy/overview",
        vol.Optional("reachability_only", default=False): bool,
    }
)
@ws_decorators.async_response
async def ws_privacy_overview(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return a sanitized overview of external services and retention TTLs."""
    manager = _get_manager(hass)
    if msg["reachability_only"]:
        connection.send_result(
            msg["id"],
            {
                "global_reachability": manager.global_reachability,
                "auto_register": manager.stations.auto_register,
            },
        )
        return
    connection.send_result(msg["id"], manager.privacy_overview())


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/privacy/export_my_data"}
)
@ws_decorators.async_response
async def ws_privacy_export_my_data(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export the calling user's own data in machine-readable JSON (GDPR Art. 15)."""
    user_id = connection.user.id if connection.user is not None else None
    payload = await _get_manager(hass).async_export_user_data(user_id)
    connection.send_result(msg["id"], payload)


@ws_decorators.websocket_command(
    {vol.Required("type"): "chatassistant/privacy/diagnostics"}
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_privacy_diagnostics(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export an anonymized diagnostics bundle (administrators only, v2.35.4)."""
    payload = await _get_manager(hass).async_anonymized_diagnostics()
    connection.send_result(msg["id"], payload)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/list",
        vol.Required("station_id"): cv.string,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_transcript_list(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List the saved transcripts of conversations this station took part in."""
    items = await _get_manager(hass).transcript_index.async_list(
        msg["station_id"], connection.user.is_admin, connection.user.id
    )
    connection.send_result(msg["id"], {"transcripts": items})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/search",
        vol.Required("query"): vol.All(str, vol.Strip, vol.Length(min=1, max=100)),
    }
)
@ws_decorators.async_response
async def ws_transcript_search(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Find what was said in the transcripts this user may read."""
    user = connection.user
    try:
        visible = await _get_manager(hass).transcript_index.async_list(
            None, user.is_admin, user.id
        )
    except (HomeAssistantError, OSError, UnicodeDecodeError):
        error = HomeAssistantError(
            translation_domain=DOMAIN, translation_key="search_index_failed"
        )
        connection.send_error(
            msg["id"], "search_failed", await async_error_text(hass, error)
        )
        return
    matches = await hass.async_add_executor_job(
        partial(
            search_transcripts,
            hass,
            visible,
            msg["query"],
            TRANSCRIPT_MAX_FILES,
            skip_title=True,
        )
    )
    connection.send_result(msg["id"], {"matches": matches})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/current",
        vol.Required("station_id"): cv.string,
    }
)
@ws_decorators.async_response
@_require_station("station_id")
async def ws_transcript_current(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return what has been written down so far in the station's call."""
    entries = _get_manager(hass).current_transcript(msg["station_id"])
    connection.send_result(
        msg["id"], {"active": entries is not None, "entries": entries or []}
    )


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/process",
        vol.Exclusive("filename", "source"): cv.string,
        vol.Exclusive("text", "source"): vol.All(str, vol.Length(max=200000)),
        vol.Required("action"): vol.In(["summary", "tasks", "minutes", "translate", "custom"]),
        vol.Optional("prompt", default=""): vol.All(str, vol.Length(max=2000)),
        vol.Optional("agent_id", default=""): str,
        vol.Optional("keywords", default=""): vol.All(str, vol.Length(max=1000)),
    }
)
@ws_decorators.async_response
async def ws_transcript_process(
    hass: HomeAssistant,
    connection: ActiveConnection,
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
            text, msg["action"], msg["prompt"], msg["agent_id"], msg["keywords"]
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "ai_failed", await async_error_text(hass, err))
        return
    connection.send_result(msg["id"], {"text": answer})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/transcript/delete",
        vol.Required("filename"): cv.string,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_transcript_delete(
    hass: HomeAssistant,
    connection: ActiveConnection,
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
