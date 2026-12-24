from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.chatassistant import read_aloud as read, services
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError


@pytest.mark.usefixtures("german_texts")
def test_speech_blocks_and_empty_messages() -> None:
    assert read.blocks(["Hello. world", "abcdefghijk"], 8) == [
        "Hello.",
        "world",
        "abcdefgh",
        "ijk",
    ]
    assert read.chat_texts(Mock(), {}, [{"out": True}], {}) == []
    assert len(read.chat_texts(Mock(), {}, [{"text": ""}], {})) == 1
    assert "test.pdf" in read.describe(
        Mock(), {"media": "document", "file": {"name": "test.pdf"}}, None
    )


async def test_no_engine_and_preferred_engine(hass: HomeAssistant) -> None:
    target = "media_player.test"
    await read.async_speak(hass, target, [""])
    with pytest.raises(HomeAssistantError) as err:
        await read.async_speak(hass, target, ["test"])
    assert err.value.translation_key == "read_no_tts"
    hass.states.async_set("tts.test", "ok")
    assert read.tts_engine(hass, "tts.test") == "tts.test"


async def test_unread_partial_failure(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime = Mock()
    monkeypatch.setattr(read, "require_runtime_data", lambda hass: runtime)
    module = Mock(
        async_list_chats=AsyncMock(
            return_value=[
                {"id": "old"},
                {"id": "failed", "unread": 1},
                {"id": "ok", "unread": 2},
            ]
        ),
        async_get_messages=AsyncMock(side_effect=[TimeoutError, [{"text": "hello"}]]),
    )
    runtime.messenger_hub.modules = {
        "excluded": Mock(),
        "offline": Mock(async_list_chats=AsyncMock(side_effect=TimeoutError)),
        "ok": module,
    }
    found = await read.async_collect_unread(hass, ["offline", "ok"], False, 5)
    assert [chat["id"] for _, chat, _ in found] == ["ok"]
    assert found[0][2][-1] == "hello"


@pytest.fixture
def runtime(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> Mock:
    runtime = Mock()
    runtime.messenger_hub.modules = {"test": Mock()}
    monkeypatch.setattr(services, "require_runtime_data", lambda hass: runtime)
    services.async_setup_services(hass)
    return runtime


@pytest.mark.parametrize(
    ("error", "key"),
    [
        (services.TranscriptionError("not_found"), "transcription_message_missing"),
        (services.MessengerError(), "transcription_media_failed"),
        (TimeoutError(), "transcription_failed"),
        (RuntimeError("private"), "transcription_failed"),
    ],
)
async def test_message_errors(
    hass: HomeAssistant, runtime: Mock, error: Exception, key: str
) -> None:
    runtime.transcriber.async_transcribe_message = AsyncMock(side_effect=error)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            "chatassistant",
            "transcribe",
            {"module": "test", "chat_id": "a", "message_id": "b"},
            blocking=True,
            return_response=True,
        )
    assert err.value.translation_key == key
    assert "private" not in str(err.value)


async def test_transcription_sources(
    hass: HomeAssistant, runtime: Mock, tmp_path: Path
) -> None:
    async def transcribe(**data: str) -> dict:
        return await hass.services.async_call(
            "chatassistant", "transcribe", data, blocking=True, return_response=True
        )

    with pytest.raises(HomeAssistantError) as err:
        await transcribe()
    assert err.value.translation_key == "transcription_source_required"
    runtime.transcriber.async_transcribe_message = AsyncMock(return_value="test")
    assert await transcribe(module="test", chat_id="a", message_id="b") == {
        "text": "test"
    }
    hass.config.allowlist_external_dirs.add(str(tmp_path))
    path = tmp_path / "test.wav"
    await hass.async_add_executor_job(path.write_bytes, b"sample")
    runtime.transcriber.async_transcribe_file = AsyncMock(
        return_value=("test", Mock(engine_id="engine", language="de"))
    )
    assert await transcribe(file=str(path)) == {
        "text": "test",
        "engine": "engine",
        "language": "de",
    }
    runtime.transcriber.async_transcribe_file.assert_awaited_once_with(b"sample", None)
    for invalid in (" ", str(tmp_path)):
        with pytest.raises(HomeAssistantError) as err:
            await transcribe(file=invalid)
        assert err.value.translation_key == "invalid_audio_file"


async def test_call_failures(hass: HomeAssistant, runtime: Mock) -> None:
    manager = runtime.session_manager
    caller = Mock(is_remote=False, current_peer_id="busy", conference_id=None)
    manager.get_station.side_effect = lambda key: caller if key == "desk" else None
    manager.send_to_station.side_effect = OSError
    for target, key in [
        ("all", "station_busy"),
        ("other", "unknown_station"),
        ("all", "call_delivery_failed"),
    ]:
        with pytest.raises(HomeAssistantError) as err:
            await hass.services.async_call(
                "chatassistant",
                "call",
                {"caller_id": "desk", "target_id": target},
                blocking=True,
            )
        assert err.value.translation_key == key
        caller.current_peer_id = None
