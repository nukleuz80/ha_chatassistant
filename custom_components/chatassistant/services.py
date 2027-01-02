"""Service actions for ChatAssistant."""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import replace
import logging
from pathlib import Path
import secrets
import stat
import statistics
import time
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.core import (
    Event,
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import slugify

from . import camera_talk, door_audio, door_camera_audio, door_dialog
from .access import CALLS, HISTORY, PHONE
from .announce import async_announce
from .babyphone import SERVICE_SCHEMA as BABYPHONE_SCHEMA
from .babyphone_review import RATED
from .const import DOMAIN, MODE_AUDIO, MODE_VIDEO, PRESENCE_MODES
from .door_dialog import REPLIES
from .door_flow import default_flow
from .messenger.base import MessengerError
from .messenger_action import async_setup_messenger_action
from .models import StationInfo
from .privacy import redact_sensitive_text
from .push import ACTION_EVENT
from .quiet import DURATION_ALWAYS, DURATIONS
from .read_aloud import async_read_unread
from .runtime_data import require_runtime_data
from .session_manager import SessionManager
from .speech import voice_options
from .transcription import MEDIA_MAX_BYTES, Transcriber, TranscriptionError
from .transcripts import BUILTIN_AGENTS, search_transcripts
from .weekly_review import SERVICE_WEEKLY_REVIEW

_LOGGER = logging.getLogger(__name__)

SERVICE_CALL = "call"
SERVICE_SET_DND = "set_dnd"
SERVICE_SET_QUIET = "set_quiet"
SERVICE_SET_PRESENCE = "set_presence"
SERVICE_BROADCAST = "send_broadcast_message"
SERVICE_SUMMARY = "generate_summary"
SERVICE_TRANSCRIBE = "transcribe"
SERVICE_READ_UNREAD = "read_unread"
SERVICE_TEST_DOORBELL = "test_doorbell"
SERVICE_ANNOUNCE = "announce_with_replies"
SERVICE_RELOAD_CARDS = "reload_cards"
EVENT_PROGRESS = "chatassistant_announcement_progress"

ANNOUNCE_SCHEMA = vol.Schema(
    {
        vol.Required("message"): vol.All(str, vol.Length(min=1, max=300)),
        vol.Required("phones"): vol.All(
            cv.ensure_list, [cv.slug], vol.Length(min=1, max=20), vol.Unique()
        ),
        vol.Optional("stations", default=list): vol.All(
            cv.ensure_list, [str], vol.Length(max=50), vol.Unique()
        ),
        vol.Optional("echoes", default=list): vol.All(
            cv.ensure_list,
            [cv.entity_domain("media_player")],
            vol.Length(max=20),
            vol.Unique(),
        ),
        vol.Optional("replies"): vol.All(
            cv.ensure_list,
            [vol.All(str, str.strip, vol.Length(min=1, max=60))],
            vol.Length(min=1, max=3),
            vol.Unique(),
        ),
        vol.Optional("timeout", default=30): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=300)
        ),
    }
)

RELOAD_CARDS_SCHEMA = vol.Schema(
    {
        vol.Optional("stations"): vol.All(
            cv.ensure_list, [str], vol.Length(min=1, max=200), vol.Unique()
        ),
    }
)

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
        vol.Optional("sender", default="System"): vol.All(
            cv.string, vol.Length(max=64)
        ),
        vol.Optional("platform", default="system"): vol.In(
            ["whatsapp", "signal", "telegram", "system"]
        ),
    }
)
SUMMARY_SCHEMA = vol.Schema(
    {
        vol.Required("text"): cv.string,
        vol.Optional("caller", default=""): cv.string,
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

TRANSCRIBE_SCHEMA = vol.Schema(
    {
        vol.Optional("file"): cv.string,
        vol.Optional("module"): cv.string,
        vol.Optional("chat_id"): cv.string,
        vol.Optional("message_id"): cv.string,
        vol.Optional("language"): vol.All(cv.string, vol.Length(max=20)),
    }
)
WEEKLY_REVIEW_SCHEMA = vol.Schema({})
SEARCH_QUERY = vol.All(str, vol.Strip, vol.Length(min=1, max=100))
SEARCH_TRANSCRIPTS_SCHEMA = vol.Schema(
    {
        vol.Required("query"): SEARCH_QUERY,
        vol.Optional("limit", default=10): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=30)
        ),
    }
)


def _manager(hass: HomeAssistant) -> SessionManager:
    # Services live in async_setup; without a loaded entry they must refuse
    return require_runtime_data(hass).session_manager


def _local_station(manager: SessionManager, station_id: str) -> StationInfo:
    station = manager.get_station(station_id)
    if station is None or station.is_remote:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="unknown_station",
            translation_placeholders={"station_id": station_id},
        )
    return station


def _announcement_targets(hass: HomeAssistant, phones: list[str]) -> dict[str, str]:
    """Resolve explicit services to unique mobile registrations and their owners."""
    mobile = hass.data.get("mobile_app", {})
    notifier = mobile.get("notify")
    targets = getattr(notifier, "registered_targets", {})
    entries = mobile.get("config_entries", {})
    names = {
        key: slugify(f"mobile_app_{name}")
        for key, registration in entries.items()
        if (name := registration.data.get("device_name"))
    }
    services = Counter(names.values())
    devices = Counter(item.data.get("device_id") for item in entries.values())
    owners: dict[str, str] = {}
    for service in phones:
        webhook = targets.get(service)
        entry = entries.get(webhook)
        user = entry.data.get("user_id") if entry else None
        device = entry.data.get("device_id") if entry else None
        if (
            not webhook
            or not user
            or not device
            or names.get(webhook) != service
            or services[service] != 1
            or devices[device] != 1
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="announcement_phone"
            )
        owners[webhook] = user
    return owners


async def _announce_with_replies(
    hass: HomeAssistant, manager: SessionManager, call: ServiceCall
) -> ServiceResponse:
    """Collect at most one authenticated button press per selected app."""
    message = call.data["message"].strip()
    if not message:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="broadcast_empty"
        )
    texts = await async_get_translations(hass, hass.config.language, "common", [DOMAIN])
    prefix = f"component.{DOMAIN}.common.announcement_"
    replies = call.data.get("replies") or [
        texts[prefix + key] for key in ("coming", "minutes", "way")
    ]
    stations = call.data["stations"]
    for station in stations:
        _local_station(manager, station)
    owners = _announcement_targets(hass, call.data["phones"])
    notifier = hass.data["mobile_app"]["notify"]
    announcement_id = secrets.token_hex(16)
    counts = [0] * len(replies)
    answered: set[str] = set()
    buttons: dict[str, tuple[str, int]] = {}
    complete = asyncio.Event()

    def progress() -> dict[str, Any]:
        return {
            "announcement_id": announcement_id,
            "answered": len(answered),
            "total": len(owners),
            "counts": counts.copy(),
        }

    @callback
    def receive(event: Event) -> None:
        action = event.data.get("action")
        if not isinstance(action, str) or action not in buttons:
            return
        webhook, index = buttons[action]
        if webhook in answered or event.context.user_id != owners[webhook]:
            return
        answered.add(webhook)
        counts[index] += 1
        hass.bus.async_fire(EVENT_PROGRESS, progress(), context=call.context)
        if len(answered) == len(owners):
            complete.set()

    unsubscribe = hass.bus.async_listen(ACTION_EVENT, receive)
    try:
        async with asyncio.timeout(30):
            for webhook in owners:
                actions = []
                for index, label in enumerate(replies):
                    token = secrets.token_hex(16)
                    buttons[token] = (webhook, index)
                    actions.append({"action": token, "title": label})
                await notifier.async_send_message(
                    message, target=[webhook], data={"actions": actions}
                )
            payload = {
                "event_type": "chat_message",
                "sender_id": "system",
                "sender_name": texts[prefix + "title"],
                "platform": "system",
                "text": message,
                "timestamp": time.time(),
            }
            sent = sum(manager.send_to_station(sid, payload) for sid in stations)
            spoken = await async_announce(
                hass, call.data["echoes"], message, private_message=True
            )
    except Exception:  # noqa: BLE001 - never expose provider payloads
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="announcement_failed"
        ) from None
    else:
        try:
            async with asyncio.timeout(call.data["timeout"]):
                await complete.wait()
        except TimeoutError:
            pass  # The response includes the partial counts.
    finally:
        unsubscribe()
    return {**progress(), "stations_sent": sent, "echoes_sent": spoken}


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the service actions (once, in async_setup)."""
    async_setup_messenger_action(hass)

    async def handle_announcement(call: ServiceCall) -> ServiceResponse:
        runtime = require_runtime_data(hass)
        entry = next(
            item
            for item in hass.config_entries.async_entries(DOMAIN)
            if getattr(item, "runtime_data", None) is runtime
        )
        return await entry.async_create_background_task(
            hass,
            _announce_with_replies(hass, runtime.session_manager, call),
            SERVICE_ANNOUNCE,
        )

    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_ANNOUNCE,
        handle_announcement,
        ANNOUNCE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )

    async def handle_retrain(call: ServiceCall) -> None:
        await _manager(hass).babyphones.learn()

    async def handle_reset(call: ServiceCall) -> None:
        await _manager(hass).babyphones.learn(reset=call.data["sound"])

    async_register_admin_service(hass, DOMAIN, "babyphone_retrain", handle_retrain)
    async_register_admin_service(
        hass,
        DOMAIN,
        "babyphone_reset",
        handle_reset,
        vol.Schema({vol.Optional("sound", default="all"): vol.In(["all", *RATED])}),
    )

    async def handle_babyphone(call: ServiceCall) -> None:
        monitors = _manager(hass).babyphones
        station = call.data["station_id"]
        if call.data["active"]:
            monitors.start(station, dict(call.data))
        else:
            monitors.stop(station)

    async_register_admin_service(
        hass, DOMAIN, "babyphone", handle_babyphone, BABYPHONE_SCHEMA
    )

    async def handle_call(call: ServiceCall) -> None:
        """Ask a dashboard station to dial (WebRTC offers come from browsers)."""
        manager = _manager(hass)
        manager.access.require(call.context.user_id, CALLS)
        caller_id = call.data["caller_id"]
        target_id = call.data["target_id"]
        # Else somebody could make a device in another room call them
        manager.access.require_own_station(
            call.context.user_id, manager.get_station(caller_id)
        )
        caller = _local_station(manager, caller_id)
        if caller.current_peer_id or caller.conference_id:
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
        try:
            delivered = manager.send_to_station(
                caller_id,
                {
                    "event_type": "dial_request",
                    "target_id": target_id,
                    "call_mode": call.data["call_mode"],
                },
            )
        except (HomeAssistantError, OSError, RuntimeError):
            delivered = False
        if not delivered:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="call_delivery_failed"
            )

    async def handle_set_dnd(call: ServiceCall) -> None:
        manager = _manager(hass)
        station = manager.get_station(call.data["station_id"])
        manager.access.require_own_station(call.context.user_id, station)
        _local_station(manager, call.data["station_id"])
        manager.set_station_dnd(call.data["station_id"], call.data["dnd"])

    async def handle_set_quiet(call: ServiceCall) -> None:
        manager = _manager(hass)
        station_id = call.data["station_id"]
        station = manager.get_station(station_id)
        manager.access.require_own_station(call.context.user_id, station)
        # Known from an earlier visit is enough: quiet mode is stored
        if (station is not None and station.is_remote) or (
            station is None and station_id not in manager.quiet.stations
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_quiet_station",
                translation_placeholders={"station_id": station_id},
            )
        manager.set_station_quiet(
            station_id, call.data.get("minutes") or call.data["duration"]
        )

    async def handle_reload_cards(call: ServiceCall) -> ServiceResponse:
        manager = _manager(hass)
        stations: list[str] | None = call.data.get("stations")
        for station_id in stations or ():
            # Offline is no error, a typing mistake is
            if station_id not in manager.quiet.stations:
                _local_station(manager, station_id)
        return {"stations": dict(manager.card_reload.request(stations))}

    async def handle_set_presence(call: ServiceCall) -> None:
        manager = _manager(hass)
        duration = call.data.get("minutes") or call.data["duration"]
        station_id = call.data.get("station_id")
        station = manager.get_station(station_id) if station_id else None
        manager.access.require_own_station(call.context.user_id, station)
        if station_id:
            _local_station(manager, station_id)
            manager.set_station_presence(station_id, call.data["presence"], duration)
        else:
            manager.set_hub_presence(call.data["presence"], duration)

    async def handle_broadcast(call: ServiceCall) -> None:
        if not call.data["message"].strip():
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="broadcast_empty"
            )
        manager = _manager(hass)
        try:
            manager.broadcast_chat_message(
                text=call.data["message"],
                sender_name=call.data["sender"],
                platform=call.data["platform"],
            )
        except (HomeAssistantError, OSError, RuntimeError):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="broadcast_failed"
            ) from None

    async def handle_summary(call: ServiceCall) -> None:
        text = call.data["text"]
        if not text.strip():
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="summary_empty"
            )
        manager = _manager(hass)
        manager.access.require(call.context.user_id, CALLS, PHONE, HISTORY)
        if not manager.ai_summary_enabled:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="summary_disabled"
            )
        if manager.conversation_agent in BUILTIN_AGENTS:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="ai_agent_builtin"
            )
        summary = await manager.async_generate_call_summary(text, call.data["caller"])
        if not summary or not summary.strip():
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="summary_failed"
            )

    async def handle_transcribe(call: ServiceCall) -> ServiceResponse:
        """Turn a recording (file or messenger voice message) into text."""
        runtime = require_runtime_data(hass)
        transcriber: Transcriber = runtime.transcriber
        if "file" not in call.data and "message_id" not in call.data:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="transcription_source_required",
            )
        try:
            if "file" in call.data:
                data = await hass.async_add_executor_job(
                    _read_file, hass, call.data["file"]
                )
                text, choice = await transcriber.async_transcribe_file(
                    data, call.data.get("language")
                )
                return {
                    "text": text,
                    "engine": choice.engine_id,
                    "language": choice.language,
                }
            if not all(
                call.data.get(key, "").strip()
                for key in ("module", "chat_id", "message_id")
            ):
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="message_incomplete"
                )
            text = await transcriber.async_transcribe_message(
                call.data["module"], call.data["chat_id"], call.data["message_id"]
            )
        except TranscriptionError as err:
            if err.code in {"empty", "too_large", "decode_failed", "invalid_file"}:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="invalid_audio_file"
                ) from None
            if err.code == "not_found":
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="transcription_message_missing",
                ) from None
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="transcription_failed",
                translation_placeholders={"code": err.code},
            ) from None
        except MessengerError:
            if call.data.get("module") not in runtime.messenger_hub.modules:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="messenger_module_unavailable",
                ) from None
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="transcription_media_failed"
            ) from None
        except TimeoutError:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="transcription_failed",
                translation_placeholders={"code": "timeout"},
            ) from None
        except HomeAssistantError:
            raise
        except Exception:  # noqa: BLE001 - provider errors may contain private data
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="transcription_failed",
                translation_placeholders={"code": "unexpected_error"},
            ) from None
        return {"text": text}

    async def handle_read_unread(call: ServiceCall) -> ServiceResponse:
        """Read unread messenger chats on an Echo or speaker (v2.58.0)."""
        runtime = require_runtime_data(hass)
        modules = call.data.get("modules") or None
        if modules and any(key not in runtime.messenger_hub.modules for key in modules):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="messenger_module_unavailable",
            )
        try:
            count = await async_read_unread(
                hass,
                call.data["target"],
                modules=modules,
                include_muted=call.data["include_muted"],
                mark_read=call.data["mark_read"],
                max_chats=call.data["max_chats"],
                ignore_quiet=call.data["ignore_quiet"],
            )
        except Exception as err:
            if isinstance(err, HomeAssistantError) and err.translation_domain == DOMAIN:
                if err.translation_key == "read_unknown_target":
                    raise ServiceValidationError(
                        translation_domain=DOMAIN,
                        translation_key=err.translation_key,
                        translation_placeholders=err.translation_placeholders,
                    ) from None
                raise
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="read_failed"
            ) from None
        return {"chats": count}

    hass.services.async_register(DOMAIN, SERVICE_CALL, handle_call, CALL_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_SET_DND, handle_set_dnd, SET_DND_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SET_QUIET, handle_set_quiet, SET_QUIET_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SET_PRESENCE, handle_set_presence, SET_PRESENCE_SCHEMA
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_RELOAD_CARDS,
        handle_reload_cards,
        RELOAD_CARDS_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    async_register_admin_service(
        hass, DOMAIN, SERVICE_BROADCAST, handle_broadcast, BROADCAST_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SUMMARY, handle_summary, SUMMARY_SCHEMA
    )
    async_register_admin_service(
        hass,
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

    async def handle_flow(call: ServiceCall) -> ServiceResponse:
        doors = _manager(hass).doorbells
        profile = next(
            (p for p in doors.profiles if p.id == call.data["profile_id"]), None
        )
        if profile is not None:
            default = await default_flow(hass, profile.assistant)
            try:
                return await doors.flows.access(
                    profile.id,
                    default,
                    call.service.removeprefix("door_flow_"),
                    call.data.get("flow"),
                    call.data.get("revision"),
                )
            except ValueError:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="invalid_door_flow"
                ) from None
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="invalid_door_flow"
        )

    for action in ("get", "set", "reset"):
        fields: dict[Any, Any] = {vol.Required("profile_id"): str}
        if action != "get":
            fields[vol.Optional("revision")] = vol.All(int, vol.Range(min=0))
        if action == "set":
            fields[vol.Required("flow")] = dict
        async_register_admin_service(
            hass,
            DOMAIN,
            f"door_flow_{action}",
            handle_flow,
            vol.Schema(fields),
            supports_response=SupportsResponse.ONLY,
        )

    async def handle_decision(call: ServiceCall) -> ServiceResponse:
        dialog = _manager(hass).doorbells.dialog
        try:
            if dialog is None:
                raise ValueError
            if ("reply" in call.data) == ("answer" in call.data):
                raise ValueError
            if "reply" in call.data:
                dialog.respond(call.data["session"], call.data["reply"])
            else:
                dialog.decide(call.data["session"], call.data["answer"])
        except ValueError:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="invalid_door_decision"
            ) from None
        return {"accepted": True}

    async_register_admin_service(
        hass,
        DOMAIN,
        "door_decision",
        handle_decision,
        vol.Schema(
            {
                vol.Required("session"): str,
                vol.Optional("answer"): bool,
                vol.Optional("reply"): vol.In(REPLIES),
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )

    def talkback_integer(value: Any) -> int:
        if not isinstance(value, int) or isinstance(value, bool):
            raise vol.Invalid("expected integer")
        return value

    async def handle_talkback_test(call: ServiceCall) -> None:
        doors = _manager(hass).doorbells
        profiles = [
            p
            for p in doors.profiles
            if p.enabled
            and p.assistant.get("mode") == "autonomous"
            and call.data.get("profile_id", p.id) == p.id
        ]
        if len(profiles) != 1 or doors.visit or doors.dialog_tasks:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="talkback_unavailable"
            )
        settings = profiles[0].assistant

        base = door_audio.VARIANTS[call.data["variant"]]
        variant = replace(
            base,
            kbps=call.data.get("bitrate_kbps", base.kbps),
            channels=call.data.get("channels", base.channels),
            rate=call.data.get("sample_rate", base.rate),
            lead_in_ms=call.data.get("lead_in_ms", base.lead_in_ms),
            prebuffer=call.data.get("prebuffer_frames", base.prebuffer),
            frames=call.data.get("frames_per_message", base.frames),
            pace_factor=call.data.get("pace_factor", base.pace_factor),
        )

        async def play_test() -> None:
            async with asyncio.timeout(55):
                pipeline = door_dialog.get_pipeline(hass, settings["pipeline"])
                if not pipeline.tts_engine or not pipeline.tts_language:
                    raise ValueError
                speaker = door_dialog.get_speaker(hass, pipeline.tts_engine)
                options = voice_options(speaker, pipeline.tts_voice)
                async with asyncio.timeout(10):
                    _, audio = await speaker.async_get_tts_audio(
                        call.data["text"], pipeline.tts_language, options
                    )
                if not audio:
                    raise ValueError
                async with door_audio.open_audio(hass, settings) as device:
                    await device.play(audio, lambda: None, variant=variant)

        # Reserve the dialog slot and cancel the diagnostic on profile unload.
        task = asyncio.create_task(play_test())
        doors.dialog_tasks.add(task)
        doors.listeners.add(task)
        try:
            await task
        except Exception as err:  # noqa: BLE001 - shield TTS and WS details
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="talkback_failed",
                translation_placeholders={
                    "error": redact_sensitive_text(type(err).__name__)
                },
            ) from None
        finally:
            doors.listeners.discard(task)
            doors.dialog_tasks.discard(task)

    async_register_admin_service(
        hass,
        DOMAIN,
        "door_talkback_test",
        handle_talkback_test,
        vol.Schema(
            {
                vol.Required("text"): vol.All(
                    str, vol.Strip, vol.Length(min=1, max=300)
                ),
                vol.Optional("profile_id"): str,
                vol.Optional("variant", default="standard"): vol.In(
                    door_audio.VARIANTS
                ),
                vol.Optional("bitrate_kbps"): vol.All(
                    talkback_integer, vol.Range(min=8, max=64)
                ),
                vol.Optional("channels"): vol.All(talkback_integer, vol.In((1, 2))),
                vol.Optional("sample_rate"): vol.All(
                    talkback_integer, vol.In((8000, 16000))
                ),
                vol.Optional("lead_in_ms"): vol.All(
                    talkback_integer, vol.Range(min=0, max=2000)
                ),
                vol.Optional("prebuffer_frames"): vol.All(
                    talkback_integer, vol.Range(min=0, max=16)
                ),
                vol.Optional("frames_per_message"): vol.All(
                    talkback_integer, vol.Range(min=1, max=4)
                ),
                vol.Optional("pace_factor"): vol.All(
                    vol.Any(talkback_integer, float), vol.Range(min=0.5, max=1.0)
                ),
            }
        ),
    )

    def _rounded_median(values: list[float]) -> float | None:
        return round(statistics.median(values), 2) if values else None

    async def handle_door_camera_audio_test(call: ServiceCall) -> ServiceResponse:
        manager = _manager(hass)
        doors = manager.doorbells
        camera_entity: str = call.data["camera_entity"]
        camera = next(
            (c for c in manager.cameras if c.get("camera_entity") == camera_entity),
            None,
        )
        speaker = camera and camera_talk.find_speaker(hass, camera)
        if not camera or not speaker:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="camera_audio_unknown"
            )
        key = (speaker.entry.entry_id, speaker.channel)
        if doors.visit or doors.dialog_tasks or key in manager.camera_talks:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="camera_audio_busy"
            )
        voice = camera.get("talk_pipeline") or doors.pipeline
        default_text = (
            "Dies ist ein kurzer Sprachtest."
            if (hass.config.language or "").lower().startswith("de")
            else "This is a short audio test."
        )
        text: str = call.data.get("text") or default_text
        repeat: int = call.data["repeat"]
        results: list[door_camera_audio.CameraAudioMetrics] = []

        async def run_probe() -> None:
            async with asyncio.timeout(30 + repeat * 25):
                audio = await camera_talk.synthesize(hass, text, voice)
                async with door_camera_audio.open_camera_audio(
                    hass,
                    camera["camera_entity"],
                    talk_entity=camera.get("talk_entity"),
                ) as channel:
                    for index in range(repeat):
                        if index > 0:
                            await asyncio.sleep(1.0)
                        results.append(await channel.measure(audio))

        task: asyncio.Task[None] = asyncio.create_task(run_probe())
        manager.camera_talks[key] = (camera_talk.CameraTalk(hass, speaker), task)
        doors.dialog_tasks.add(task)
        doors.listeners.add(task)

        @callback
        def cancel() -> None:
            if not task.cancelling():
                task.cancel()

        unsubscribe = speaker.entry.async_on_state_change(cancel)
        try:
            await task
        except Exception as err:  # noqa: BLE001 - shield TTS and stream details
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="camera_audio_test_failed",
                translation_placeholders={
                    "error": redact_sensitive_text(type(err).__name__)
                },
            ) from None
        finally:
            unsubscribe()
            manager.camera_talks.pop(key, None)
            doors.listeners.discard(task)
            doors.dialog_tasks.discard(task)

        return {
            "stream_start_s": round(results[0].stream_start_s, 2),
            "measurements": [
                {
                    "time_to_first_audio_s": round(m.time_to_first_audio_s, 2),
                    "stream_delay_s": (
                        round(m.stream_delay_s, 2)
                        if m.stream_delay_s is not None
                        else None
                    ),
                    "echo_tail_s": (
                        round(m.echo_tail_s, 2) if m.echo_tail_s is not None else None
                    ),
                    "ambient_rms": round(m.ambient_rms, 6),
                    "speaking_peak_rms": round(m.speaking_peak_rms, 6),
                    "post_speak_peak_rms": round(m.post_speak_peak_rms, 6),
                    "threshold_rms": round(m.threshold_rms, 6),
                    "speaking_chunks": m.speaking_chunks,
                    "expected_duration_s": round(m.expected_duration_s, 2),
                    "packet_wait_median_s": round(m.packet_wait_median_s, 3),
                    "packet_wait_max_s": round(m.packet_wait_max_s, 3),
                    "ring_overflowed": m.ring_overflowed,
                }
                for m in results
            ],
            "median": {
                "time_to_first_audio_s": _rounded_median(
                    [m.time_to_first_audio_s for m in results]
                ),
                "stream_delay_s": _rounded_median(
                    [m.stream_delay_s for m in results if m.stream_delay_s is not None]
                ),
                "echo_tail_s": _rounded_median(
                    [m.echo_tail_s for m in results if m.echo_tail_s is not None]
                ),
            },
        }

    async_register_admin_service(
        hass,
        DOMAIN,
        "door_camera_audio_test",
        handle_door_camera_audio_test,
        vol.Schema(
            {
                vol.Required("camera_entity"): vol.All(str, vol.Strip, cv.entity_id),
                vol.Optional("text"): vol.All(
                    str, vol.Strip, vol.Length(min=1, max=300)
                ),
                vol.Optional("repeat", default=3): vol.All(
                    talkback_integer, vol.Range(min=1, max=5)
                ),
            }
        ),
        supports_response=SupportsResponse.ONLY,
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

    async def handle_search_transcripts(call: ServiceCall) -> ServiceResponse:
        """Search saved conversations using the caller's account permissions."""
        index = _manager(hass).transcript_index
        user_id = call.context.user_id
        user = await hass.auth.async_get_user(user_id) if user_id else None
        if user is None or not user.is_active:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="search_user_required"
            )
        _manager(hass).access.require(user_id, HISTORY)
        try:
            visible = await index.async_list(None, user.is_admin, user.id)
        except (HomeAssistantError, OSError, UnicodeDecodeError):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="search_index_failed"
            ) from None
        matches = await hass.async_add_executor_job(
            search_transcripts, hass, visible, call.data["query"], call.data["limit"]
        )
        return cast(ServiceResponse, {"matches": matches})

    hass.services.async_register(
        DOMAIN,
        "search_transcripts",
        handle_search_transcripts,
        SEARCH_TRANSCRIPTS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )

    async def handle_weekly_review(call: ServiceCall) -> ServiceResponse:
        """Generate the weekly transcript review on demand."""
        review = require_runtime_data(hass).weekly_review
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
        WEEKLY_REVIEW_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )


def _read_file(hass: HomeAssistant, filename: str) -> bytes:
    """Check permissions and read a regular audio file in the executor."""
    if not filename.strip() or "\0" in filename:
        raise TranscriptionError("invalid_file")
    path = Path(filename)
    if not hass.config.is_allowed_path(str(path)):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="path_not_allowed",
            translation_placeholders={"path": redact_sensitive_text(path)},
        )
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            raise TranscriptionError("invalid_file")
        with path.open("rb") as audio_file:
            return audio_file.read(MEDIA_MAX_BYTES + 1)
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
        raise TranscriptionError("invalid_file") from None
    except OSError:
        raise TranscriptionError("file_not_readable") from None
