"""Service actions for ChatAssistant."""
from __future__ import annotations

from pathlib import Path

import voluptuous as vol

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service

from .const import DOMAIN, MODE_AUDIO, MODE_VIDEO, PRESENCE_MODES
from .quiet import DURATION_ALWAYS, DURATIONS
from .read_aloud import async_read_unread
from .session_manager import SessionManager
from .transcription import MEDIA_MAX_BYTES, Transcriber, TranscriptionError
from .weekly_review import SERVICE_WEEKLY_REVIEW

SERVICE_CALL = "call"
SERVICE_SET_DND = "set_dnd"
SERVICE_SET_QUIET = "set_quiet"
SERVICE_SET_PRESENCE = "set_presence"
SERVICE_BROADCAST = "send_broadcast_message"
SERVICE_SUMMARY = "generate_summary"
SERVICE_TRANSCRIBE = "transcribe"
SERVICE_READ_UNREAD = "read_unread"
SERVICE_TEST_DOORBELL = "test_doorbell"

CALL_SCHEMA = vol.Schema(
    {
        vol.Required("caller_id"): cv.string,
        vol.Required("target_id"): cv.string,
        vol.Optional("call_mode", default=MODE_VIDEO): vol.In([MODE_VIDEO, MODE_AUDIO]),
    }
)
SET_DND_SCHEMA = vol.Schema(
    {
        vol.Required("station_id"): cv.string,
        vol.Optional("dnd", default=True): cv.boolean,
    }
)
SET_QUIET_SCHEMA = vol.Schema(
    {
        vol.Required("station_id"): cv.string,
        vol.Optional("duration", default=DURATION_ALWAYS): vol.In(DURATIONS),
        vol.Optional("minutes"): vol.All(vol.Coerce(int), vol.Range(min=1, max=10080)),
    }
)
SET_PRESENCE_SCHEMA = vol.Schema(
    {
        vol.Required("presence"): vol.In(PRESENCE_MODES),
        vol.Optional("station_id"): cv.string,
        vol.Optional("duration", default=DURATION_ALWAYS): vol.In(DURATIONS),
        vol.Optional("minutes"): vol.All(vol.Coerce(int), vol.Range(min=1, max=10080)),
    }
)
BROADCAST_SCHEMA = vol.Schema(
    {
        vol.Required("message"): vol.All(cv.string, vol.Length(min=1, max=2000)),
        vol.Optional("sender", default="System"): vol.All(cv.string, vol.Length(max=64)),
        vol.Optional("platform", default="system"): vol.In(
            ["whatsapp", "signal", "telegram", "system"]
        ),
    }
)
SUMMARY_SCHEMA = vol.Schema(
    {
        vol.Required("text"): vol.All(cv.string, vol.Length(min=1)),
        vol.Optional("caller", default="Besucher"): cv.string,
    }
)
TEST_DOORBELL_SCHEMA = vol.Schema(
    {
        vol.Optional("profile_id"): cv.string,
        vol.Optional("push", default=True): cv.boolean,
    }
)
READ_UNREAD_SCHEMA = vol.Schema(
    {
        vol.Required("target"): cv.entity_id,
        vol.Optional("modules"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("include_muted", default=False): cv.boolean,
        vol.Optional("mark_read", default=True): cv.boolean,
        vol.Optional("max_chats", default=10): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=30)
        ),
        vol.Optional("ignore_quiet", default=False): cv.boolean,
    }
)

TRANSCRIBE_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Optional("file"): cv.string,
            vol.Optional("module"): cv.string,
            vol.Optional("chat_id"): cv.string,
            vol.Optional("message_id"): cv.string,
            vol.Optional("language"): vol.All(cv.string, vol.Length(max=20)),
        }
    ),
    cv.has_at_least_one_key("file", "message_id"),
)


def _manager(hass: HomeAssistant) -> SessionManager:
    # Services live in async_setup; without a loaded entry they must refuse
    if not hass.config_entries.async_loaded_entries(DOMAIN):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )
    return hass.data[DOMAIN]["session_manager"]


def _local_station(manager: SessionManager, station_id: str) -> None:
    station = manager.get_station(station_id)
    if station is None or station.is_remote:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="unknown_station",
            translation_placeholders={"station_id": station_id},
        )


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the service actions (once, in async_setup)."""

    async def handle_call(call: ServiceCall) -> None:
        """Ask a dashboard station to dial (WebRTC offers come from browsers)."""
        manager = _manager(hass)
        caller_id = call.data["caller_id"]
        target_id = call.data["target_id"]
        _local_station(manager, caller_id)
        caller = manager.get_station(caller_id)
        if caller is not None and (caller.current_peer_id or caller.conference_id):
            # The dashboard would silently ignore the dial request
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="station_busy",
                translation_placeholders={"station_id": caller_id},
            )
        if target_id == caller_id:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="self_call"
            )
        if target_id != "all" and manager.get_station(target_id) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_station",
                translation_placeholders={"station_id": target_id},
            )
        manager.send_to_station(
            caller_id,
            {
                "event_type": "dial_request",
                "target_id": target_id,
                "call_mode": call.data["call_mode"],
            },
        )

    async def handle_set_dnd(call: ServiceCall) -> None:
        manager = _manager(hass)
        _local_station(manager, call.data["station_id"])
        manager.set_station_dnd(call.data["station_id"], call.data["dnd"])

    async def handle_set_quiet(call: ServiceCall) -> None:
        manager = _manager(hass)
        station_id = call.data["station_id"]
        station = manager.get_station(station_id)
        # Known from an earlier visit is enough: quiet mode is stored
        if (station is not None and station.is_remote) or (
            station is None and station_id not in manager.quiet.stations
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_quiet_station",
                translation_placeholders={"station_id": station_id},
            )
        manager.set_station_quiet(station_id, call.data.get("minutes") or call.data["duration"])

    async def handle_set_presence(call: ServiceCall) -> None:
        manager = _manager(hass)
        duration = call.data.get("minutes") or call.data["duration"]
        station_id = call.data.get("station_id")
        if station_id:
            _local_station(manager, station_id)
            manager.set_station_presence(station_id, call.data["presence"], duration)
        else:
            manager.set_hub_presence(call.data["presence"], duration)

    async def handle_broadcast(call: ServiceCall) -> None:
        _manager(hass).broadcast_chat_message(
            text=call.data["message"],
            sender_name=call.data["sender"],
            platform=call.data["platform"],
        )

    async def handle_summary(call: ServiceCall) -> None:
        await _manager(hass).async_generate_call_summary(
            call.data["text"], call.data["caller"]
        )

    async def handle_transcribe(call: ServiceCall) -> ServiceResponse:
        """Turn a recording (file or messenger voice message) into text."""
        _manager(hass)  # refuses while no entry is loaded
        transcriber: Transcriber = hass.data[DOMAIN]["transcriber"]
        try:
            if "file" in call.data:
                path = Path(call.data["file"])
                if not hass.config.is_allowed_path(str(path)):
                    raise ServiceValidationError(
                        translation_domain=DOMAIN,
                        translation_key="path_not_allowed",
                        translation_placeholders={"path": str(path)},
                    )
                data = await hass.async_add_executor_job(_read_file, path)
                text, choice = await transcriber.async_transcribe_file(
                    data, call.data.get("language")
                )
                return {
                    "text": text,
                    "engine": choice.engine_id,
                    "language": choice.language,
                }
            if not call.data.get("module") or not call.data.get("chat_id"):
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="message_incomplete"
                )
            text = await transcriber.async_transcribe_message(
                call.data["module"], call.data["chat_id"], call.data["message_id"]
            )
        except TranscriptionError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="transcription_failed",
                translation_placeholders={"code": err.code},
            ) from err
        except OSError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="transcription_failed",
                translation_placeholders={"code": "file_not_readable"},
            ) from err
        return {"text": text}

    async def handle_read_unread(call: ServiceCall) -> ServiceResponse:
        """Read unread messenger chats on an Echo or speaker (v2.58.0)."""
        _manager(hass)
        count = await async_read_unread(
            hass,
            call.data["target"],
            modules=call.data.get("modules") or None,
            include_muted=call.data["include_muted"],
            mark_read=call.data["mark_read"],
            max_chats=call.data["max_chats"],
            ignore_quiet=call.data["ignore_quiet"],
        )
        return {"chats": count}

    hass.services.async_register(DOMAIN, SERVICE_CALL, handle_call, CALL_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_SET_DND, handle_set_dnd, SET_DND_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_SET_QUIET, handle_set_quiet, SET_QUIET_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SET_PRESENCE, handle_set_presence, SET_PRESENCE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_BROADCAST, handle_broadcast, BROADCAST_SCHEMA
    )
    hass.services.async_register(DOMAIN, SERVICE_SUMMARY, handle_summary, SUMMARY_SCHEMA)
    hass.services.async_register(
        DOMAIN,
        SERVICE_TRANSCRIBE,
        handle_transcribe,
        TRANSCRIBE_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    # Admin only: it speaks message contents out loud in the house
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_READ_UNREAD,
        handle_read_unread,
        READ_UNREAD_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )

    async def handle_test_doorbell(call: ServiceCall) -> ServiceResponse:
        """Ring once without the button: shows the dock and sends the push."""
        manager = _manager(hass)
        return await manager.doorbells.async_test_ring(
            call.data.get("profile_id"), push=call.data["push"]
        )

    # Admin only: it pushes to phones and rings every open page
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_TEST_DOORBELL,
        handle_test_doorbell,
        TEST_DOORBELL_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )

    async def handle_weekly_review(call: ServiceCall) -> ServiceResponse:
        """Generate the weekly transcript review on demand."""
        if not hass.config_entries.async_loaded_entries(DOMAIN):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="not_loaded"
            )
        review = hass.data.get(DOMAIN, {}).get("weekly_review")
        if review is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="not_loaded"
            )
        return await review.async_run_service(call)

    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_WEEKLY_REVIEW,
        handle_weekly_review,
        supports_response=SupportsResponse.ONLY,
    )


def _read_file(path: Path) -> bytes:
    if path.stat().st_size > MEDIA_MAX_BYTES:
        raise OSError("File too large")
    return path.read_bytes()
