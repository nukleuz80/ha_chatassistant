from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import voluptuous as vol

from custom_components.chatassistant.const import DOMAIN
from custom_components.chatassistant.doorbell import DoorbellProfile
from custom_components.chatassistant.models import StationInfo
from custom_components.chatassistant.runtime_data import (
    ChatAssistantRuntimeData,
    require_runtime_data,
)
from custom_components.chatassistant.transcription import TranscriptionError
from custom_components.chatassistant.weekly_review import CONF_WEEKLY_REVIEW_ENABLED
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.setup import async_setup_component


async def _setup(hass: HomeAssistant, **options: Any) -> ChatAssistantRuntimeData:
    assert await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(
        domain=DOMAIN, options=options, unique_id=DOMAIN, minor_version=2
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return require_runtime_data(hass)


@pytest.mark.parametrize(
    ("action", "data", "key"),
    [
        ("call", {"caller_id": "missing", "target_id": "all"}, "unknown_station"),
        ("set_dnd", {"station_id": "missing"}, "unknown_station"),
        ("set_quiet", {"station_id": "missing"}, "unknown_quiet_station"),
        ("reload_cards", {"stations": ["missing"]}, "unknown_station"),
        (
            "set_presence",
            {"station_id": "missing", "presence": "away"},
            "unknown_station",
        ),
        ("send_broadcast_message", {"message": " "}, "broadcast_empty"),
        ("generate_summary", {"text": " "}, "summary_empty"),
        ("generate_summary", {"text": "Test text"}, "summary_disabled"),
        ("weekly_review", {}, "weekly_review_disabled"),
        ("transcribe", {"message_id": "1"}, "message_incomplete"),
        (
            "transcribe",
            {"module": "unknown", "chat_id": "test", "message_id": "1"},
            "messenger_module_unavailable",
        ),
        ("read_unread", {"target": "media_player.missing"}, "read_unknown_target"),
        ("test_doorbell", {"profile_id": "missing"}, "doorbell_profile_missing"),
    ],
)
async def test_action_rejects_invalid_input(
    hass: HomeAssistant, action: str, data: dict[str, Any], key: str
) -> None:
    await _setup(hass)

    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN,
            action,
            data,
            blocking=True,
            return_response=action in {"transcribe", "weekly_review"},
        )

    assert error.value.translation_domain == DOMAIN
    assert error.value.translation_key == key


@pytest.mark.parametrize(
    ("action", "data"),
    [
        ("call", {"caller_id": "test", "target_id": "all", "call_mode": "fax"}),
        ("set_dnd", {}),
        ("set_quiet", {"station_id": "test", "minutes": 0}),
        ("reload_cards", {"stations": []}),
        ("set_presence", {"presence": "invalid"}),
        ("send_broadcast_message", {"message": "!" * 2001}),
        ("generate_summary", {}),
        ("weekly_review", {"extra": True}),
        ("transcribe", {"language": "!" * 21}),
        ("read_unread", {"target": "invalid"}),
        ("test_doorbell", {"push": "invalid"}),
    ],
)
async def test_action_schema_errors_are_rejected(
    hass: HomeAssistant, action: str, data: dict[str, Any]
) -> None:
    await _setup(hass)

    # Home Assistant reports schema errors itself, naming the invalid field.
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            action,
            data,
            blocking=True,
            return_response=action in {"transcribe", "weekly_review"},
        )


async def test_call_requires_delivery_to_dialling_station(hass: HomeAssistant) -> None:
    runtime = await _setup(hass)
    manager = runtime.session_manager
    # Registered dashboard without an event subscription.
    manager._stations["caller"] = StationInfo("caller", "Test station")

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(
            DOMAIN, "call", {"caller_id": "caller", "target_id": "all"}, blocking=True
        )

    assert type(error.value) is HomeAssistantError
    assert error.value.translation_key == "call_delivery_failed"


async def test_broadcast_reports_delivery_error(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = await _setup(hass)
    manager = runtime.session_manager
    manager._stations["test"] = StationInfo("test", "Test station")
    monkeypatch.setattr(manager, "send_to_station", Mock(side_effect=RuntimeError))

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(
            DOMAIN, "send_broadcast_message", {"message": "Test message"}, blocking=True
        )

    assert type(error.value) is HomeAssistantError
    assert error.value.translation_key == "broadcast_failed"


async def test_transcribe_reports_engine_failure(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = await _setup(hass)
    monkeypatch.setitem(runtime.messenger_hub.modules, "telegram", Mock())
    monkeypatch.setattr(
        runtime.transcriber,
        "async_transcribe_message",
        AsyncMock(side_effect=TranscriptionError("engine_failed", "private detail")),
    )

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(
            DOMAIN,
            "transcribe",
            {"module": "telegram", "chat_id": "test", "message_id": "1"},
            blocking=True,
            return_response=True,
        )

    assert type(error.value) is HomeAssistantError
    assert error.value.translation_key == "transcription_failed"
    assert error.value.translation_placeholders == {"code": "engine_failed"}
    assert error.value.__suppress_context__


async def test_transcribe_rejects_missing_allowed_file(
    hass: HomeAssistant, tmp_path: Path
) -> None:
    await _setup(hass)
    hass.config.allowlist_external_dirs.add(str(tmp_path))

    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN,
            "transcribe",
            {"file": str(tmp_path / "missing.ogg")},
            blocking=True,
            return_response=True,
        )

    assert error.value.translation_key == "invalid_audio_file"


async def test_summary_requires_a_result(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = await _setup(hass)
    manager = runtime.session_manager
    manager.ai_summary_enabled = True
    manager.conversation_agent = "conversation.test_agent"
    monkeypatch.setattr(
        manager, "async_generate_call_summary", AsyncMock(return_value=None)
    )

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(
            DOMAIN, "generate_summary", {"text": "Test text"}, blocking=True
        )

    assert type(error.value) is HomeAssistantError
    assert error.value.translation_key == "summary_failed"


async def test_read_unread_reports_tts_failure(hass: HomeAssistant) -> None:
    await _setup(hass)
    hass.states.async_set("media_player.test_speaker", "idle")
    hass.states.async_set("tts.home_assistant_cloud", "unknown")

    async def fail(_call: Any) -> None:
        raise RuntimeError("private detail")

    hass.services.async_register("tts", "speak", fail)

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(
            DOMAIN,
            "read_unread",
            {"target": "media_player.test_speaker"},
            blocking=True,
        )

    assert type(error.value) is HomeAssistantError
    assert error.value.translation_key == "read_failed"


async def test_doorbell_retains_results_when_one_push_fails(
    hass: HomeAssistant,
) -> None:
    runtime = await _setup(hass)
    runtime.session_manager.doorbells.profiles = [
        DoorbellProfile.from_dict(
            {
                "id": "test_bell",
                "push": {
                    "targets": [
                        "mobile_app_test_fail",
                        "mobile_app_test_ok",
                        "mobile_app_test_missing",
                    ]
                },
            }
        )
    ]

    async def fail(_call: Any) -> None:
        raise RuntimeError("private detail")

    hass.services.async_register("notify", "mobile_app_test_fail", fail)
    hass.services.async_register("notify", "mobile_app_test_ok", lambda _call: None)

    result = await hass.services.async_call(
        DOMAIN, "test_doorbell", {}, blocking=True, return_response=True
    )

    assert result == {
        "profile": "test_bell",
        "stations": 0,
        "push": [
            {
                "target": "mobile_app_test_fail",
                "result": "failed",
                "error": "RuntimeError",
            },
            {"target": "mobile_app_test_ok", "result": "sent", "error": ""},
            {"target": "mobile_app_test_missing", "result": "missing", "error": ""},
        ],
    }


async def test_doorbell_reports_station_delivery_failure(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = await _setup(hass)
    doorbells = runtime.session_manager.doorbells
    doorbells.profiles = [DoorbellProfile.from_dict({"id": "test_bell"})]
    monkeypatch.setattr(doorbells, "_deliver", Mock(side_effect=RuntimeError))

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(
            DOMAIN, "test_doorbell", {}, blocking=True, return_response=True
        )

    assert type(error.value) is HomeAssistantError
    assert error.value.translation_key == "doorbell_test_failed"


async def test_weekly_review_reports_index_read_failure(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = await _setup(hass, **{CONF_WEEKLY_REVIEW_ENABLED: True})
    review = runtime.weekly_review
    assert review is not None
    monkeypatch.setattr(review._index, "async_list", AsyncMock(side_effect=OSError))

    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(
            DOMAIN, "weekly_review", {}, blocking=True, return_response=True
        )

    assert type(error.value) is HomeAssistantError
    assert error.value.translation_key == "weekly_review_read_failed"
