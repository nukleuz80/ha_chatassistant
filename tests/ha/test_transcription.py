from __future__ import annotations

import asyncio
from collections.abc import AsyncIterable, AsyncIterator
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from typing import Any, ClassVar
from unittest.mock import AsyncMock, Mock

import pytest
from test_live_reconnect import _setup

from custom_components.chatassistant import transcription
from custom_components.chatassistant.const import (
    CALL_TRANSCRIPTION_BROWSER,
    CALL_TRANSCRIPTION_HA,
    CONF_CALL_TRANSCRIPTION,
    CONF_STT_ENGINE,
    CONF_STT_LANGUAGE,
    CONF_VOICE_AUTO_TRANSCRIBE,
    SIGNAL_MESSENGER_EVENT,
    TRANSCRIPT_STORE_KEY,
    TRANSCRIPT_STORE_VERSION,
)
from custom_components.chatassistant.flush_store import async_flush_all
from custom_components.chatassistant.messenger import MessengerHub
from custom_components.chatassistant.stt_bridge import STTBridge
from custom_components.chatassistant.transcription import (
    BYTES_PER_SECOND,
    FEED_CHUNK,
    STREAM_MAX_SECONDS,
    Transcriber,
    TranscriptionError,
    async_decode_audio,
    pick_language,
    plan_segments,
)
from homeassistant import components
from homeassistant.components import stt
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.setup import async_setup_component

CHAT = "test-chat"
MODULE = "matrix"
ENCODED_AUDIO = b"encoded test audio"
SPEECH_TEXT = "Test speech"
SUCCESS = stt.SpeechResultState.SUCCESS


class FakeSTT(stt.SpeechToTextEntity):
    """Record the PCM and metadata received by a Home Assistant STT entity."""

    _attr_name = "Simulated STT"
    supported_codecs: ClassVar[list[stt.AudioCodecs]] = [stt.AudioCodecs.PCM]
    supported_bit_rates: ClassVar[list[stt.AudioBitRates]] = [
        stt.AudioBitRates.BITRATE_16
    ]
    supported_sample_rates: ClassVar[list[stt.AudioSampleRates]] = [
        stt.AudioSampleRates.SAMPLERATE_16000
    ]
    supported_channels: ClassVar[list[stt.AudioChannels]] = [
        stt.AudioChannels.CHANNEL_MONO
    ]

    def __init__(self) -> None:
        self.languages = ["en-GB", "en-US"]
        self.formats = [stt.AudioFormats.WAV]
        self.process = AsyncMock(return_value=stt.SpeechResult(SPEECH_TEXT, SUCCESS))
        self.audio: list[list[bytes]] = []

    @property
    def supported_languages(self) -> list[str]:
        return self.languages

    @property
    def supported_formats(self) -> list[stt.AudioFormats]:
        return self.formats

    async def async_process_audio_stream(
        self, metadata: stt.SpeechMetadata, stream: AsyncIterable[bytes]
    ) -> stt.SpeechResult:
        self.audio.append([chunk async for chunk in stream])
        return await self.process(metadata)


async def add_fake_stt(hass: HomeAssistant) -> FakeSTT:
    assert await async_setup_component(hass, "stt", {})
    entity = FakeSTT()
    await hass.data[stt.DATA_COMPONENT].async_add_entities([entity])
    return entity


stt_entity = pytest.fixture(add_fake_stt, name="stt_entity")


@pytest.mark.parametrize(
    ("supported", "wanted", "expected"),
    [
        ([], [None, "", "fr-CA"], "fr-CA"),
        ([], [None, ""], None),
        (["fr-FR", "EN-gb"], ["en-US", "en-GB"], "EN-gb"),
        (["de-AT", "de-DE"], [None, "de_CH"], "de-DE"),
        (["fr-FR", "pt_BR"], [None, "pt-PT"], "pt_BR"),
        (["en-GB"], ["es"], None),
    ],
)
def test_language_matching(
    supported: list[str], wanted: list[str | None], expected: str | None
) -> None:
    assert pick_language(supported, wanted) == expected


@pytest.mark.parametrize(
    ("duration", "silences", "segments"),
    [
        (40.0, [], [(0.0, 40.0)]),
        (
            84.0,
            [(38.0, 40.0), (3.0, 5.0), (29.0, 31.0), (79.0, 72.0)],
            [(0.0, 39.0), (39.0, 79.0), (79.0, 84.0)],
        ),
    ],
)
def test_segment_planning(
    duration: float,
    silences: list[tuple[float, float]],
    segments: list[tuple[float, float]],
) -> None:
    assert plan_segments(duration, silences) == segments


async def test_switch_provider_and_language(
    hass: HomeAssistant, stt_entity: FakeSTT, monkeypatch: pytest.MonkeyPatch
) -> None:
    hass.config.language = "en"
    hass.config.country = "GB"
    legacy_engine = Mock(spec=stt.Provider)
    legacy_engine.supported_languages = ["en-GB", "en-US", "de-DE"]
    legacy_engine.check_metadata.return_value = True
    legacy_engine.async_process_audio_stream.return_value = stt.SpeechResult(
        " Legacy   provider ", SUCCESS
    )
    monkeypatch.setitem(hass.data[stt.DATA_PROVIDERS], "test_legacy", legacy_engine)
    pipeline = SimpleNamespace(stt_engine=stt_entity.entity_id, stt_language="en-US")
    get_pipeline = Mock(return_value=pipeline)
    assist_pipeline = ModuleType("homeassistant.components.assist_pipeline")
    assist_pipeline.async_get_pipeline = get_pipeline
    monkeypatch.setitem(sys.modules, assist_pipeline.__name__, assist_pipeline)
    monkeypatch.setattr(components, "assist_pipeline", assist_pipeline, raising=False)

    transcriber = Transcriber(hass)
    assert transcriber.info() == {
        "available": True,
        "engine": stt_entity.entity_id,
        "engine_name": "Simulated STT",
        "language": "en-US",
        "call_mode": CALL_TRANSCRIPTION_HA,
        "voice_auto": True,
        "max_seconds": STREAM_MAX_SECONDS,
    }
    assert transcriber.resolve("EN-gb").language == "en-GB"

    transcriber.update_options(
        {
            CONF_STT_ENGINE: "test_legacy",
            CONF_CALL_TRANSCRIPTION: CALL_TRANSCRIPTION_BROWSER,
            CONF_VOICE_AUTO_TRANSCRIBE: False,
        }
    )
    choice = transcriber.resolve()
    assert choice.engine is legacy_engine
    assert (choice.name, choice.language) == ("test_legacy", "en-GB")
    assert await transcriber.async_transcribe_pcm(b"\0" * FEED_CHUNK, [], choice) == (
        "Legacy provider"
    )
    legacy_engine.async_process_audio_stream.assert_awaited_once()

    transcriber.update_options(
        {CONF_STT_ENGINE: "test_legacy", CONF_STT_LANGUAGE: " de-DE "}
    )
    assert transcriber.resolve().language == "de-DE"
    transcriber.update_options({CONF_STT_ENGINE: stt_entity.entity_id})
    assert transcriber.resolve().language == "en-US"

    get_pipeline.side_effect = ValueError("No Assist pipeline configured")
    transcriber.update_options({})
    assert transcriber.resolve().engine is stt_entity
    assert transcriber.resolve().language == "en-GB"


async def test_unavailable_stt(hass: HomeAssistant) -> None:
    transcriber = Transcriber(hass)
    transcriber.update_options(
        {
            CONF_CALL_TRANSCRIPTION: CALL_TRANSCRIPTION_BROWSER,
            CONF_VOICE_AUTO_TRANSCRIBE: False,
        }
    )
    assert transcriber.info() == {
        "available": False,
        "error": "no_engine",
        "call_mode": CALL_TRANSCRIPTION_BROWSER,
        "voice_auto": False,
    }
    assert await async_setup_component(hass, "stt", {})
    with pytest.raises(TranscriptionError, match="not found") as error:
        transcriber.resolve()
    assert error.value.code == "no_engine"


async def test_provider_with_unsupported_language(
    hass: HomeAssistant, stt_entity: FakeSTT
) -> None:
    hass.config.language = "fr"
    hass.config.country = "FR"
    stt_entity.languages = ["de-DE"]
    assert Transcriber(hass).info()["error"] == "unsupported_language"


async def test_pcm_stream_splits_and_joins_segments(
    hass: HomeAssistant, stt_entity: FakeSTT
) -> None:
    stt_entity.process.side_effect = [
        stt.SpeechResult(" First   segment\n", SUCCESS),
        stt.SpeechResult("Second segment", SUCCESS),
    ]
    first = b"\x01\x00" * (39 * BYTES_PER_SECOND // 2)
    second = b"\x02\x00" * (40 * BYTES_PER_SECOND // 2)
    transcriber = Transcriber(hass)
    choice = transcriber.resolve()

    assert (
        await transcriber.async_transcribe_pcm(
            first + second + b"\0" * 3200, [(38.0, 40.0)], choice
        )
        == "First segment Second segment"
    )
    assert [b"".join(chunks) for chunks in stt_entity.audio] == [first, second]
    assert all(
        0 < len(chunk) <= FEED_CHUNK for audio in stt_entity.audio for chunk in audio
    )
    stt_entity.process.assert_awaited_with(
        stt.SpeechMetadata(
            language=choice.language,
            format=stt.AudioFormats.WAV,
            codec=stt.AudioCodecs.PCM,
            bit_rate=stt.AudioBitRates.BITRATE_16,
            sample_rate=stt.AudioSampleRates.SAMPLERATE_16000,
            channel=stt.AudioChannels.CHANNEL_MONO,
        )
    )
    assert hass.states.get(stt_entity.entity_id).state != "unknown"


@pytest.mark.parametrize(
    ("outcome", "code"),
    [
        ("unsupported", "unsupported_format"),
        (TranscriptionError("test_engine_error"), "test_engine_error"),
        (RuntimeError("Simulated provider error"), "engine_failed"),
        (stt.SpeechResult(None, stt.SpeechResultState.ERROR), "engine_failed"),
        (stt.SpeechResult(None, SUCCESS), None),
    ],
)
async def test_stt_engine_outcomes(
    hass: HomeAssistant,
    stt_entity: FakeSTT,
    outcome: str | Exception | stt.SpeechResult,
    code: str | None,
) -> None:
    transcriber = Transcriber(hass)
    choice = transcriber.resolve()
    if outcome == "unsupported":
        stt_entity.formats = []
    elif isinstance(outcome, Exception):
        stt_entity.process.side_effect = outcome
    else:
        stt_entity.process.return_value = outcome

    if code is None:
        assert (
            await transcriber.async_transcribe_pcm(b"\0" * FEED_CHUNK, [], choice) == ""
        )
    else:
        with pytest.raises(TranscriptionError) as error:
            await transcriber.async_transcribe_pcm(b"\0" * FEED_CHUNK, [], choice)
        assert error.value.code == code
    if outcome == "unsupported":
        stt_entity.process.assert_not_awaited()


async def test_decode_audio_uses_configured_ffmpeg(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    pcm = b"\0" * FEED_CHUNK
    log = (
        b"silence_end: 0.1\nsilence_start: -0.02\nsilence_end: 1.5\n"
        b"silence_start: 32\nsilence_end: 34.2\nsilence_start: 55\n"
    )
    process = SimpleNamespace(
        communicate=AsyncMock(return_value=(pcm, log)), returncode=0
    )
    launch = AsyncMock(return_value=process)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", launch)
    ffmpeg = ModuleType("homeassistant.components.ffmpeg")
    ffmpeg.get_ffmpeg_manager = Mock(return_value=SimpleNamespace(binary="test-ffmpeg"))
    monkeypatch.setitem(sys.modules, ffmpeg.__name__, ffmpeg)

    assert await async_decode_audio(hass, "test.ogg") == (
        pcm,
        [(0.0, 1.5), (32.0, 34.2)],
    )
    args, kwargs = launch.call_args
    assert args[0] == "test-ffmpeg"
    assert args[args.index("-i") + 1] == "test.ogg"
    assert args[-7:] == ("-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1")
    assert kwargs["stdout"] == asyncio.subprocess.PIPE


@pytest.mark.parametrize(
    ("returncode", "pcm"),
    [(1, b"partial audio"), (0, b"")],
)
async def test_decode_audio_rejects_bad_output(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, returncode: int, pcm: bytes
) -> None:
    process = SimpleNamespace(
        communicate=AsyncMock(return_value=(pcm, b"Simulated decode error")),
        returncode=returncode,
    )
    launch = AsyncMock(return_value=process)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", launch)

    with pytest.raises(TranscriptionError, match="Simulated decode error") as error:
        await async_decode_audio(hass, "test.ogg")
    assert error.value.code == "decode_failed"
    assert launch.call_args.args[0] == "ffmpeg"


async def test_decode_audio_missing_binary(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        asyncio, "create_subprocess_exec", AsyncMock(side_effect=FileNotFoundError)
    )
    with pytest.raises(TranscriptionError) as error:
        await async_decode_audio(hass, "test.ogg")
    assert error.value.code == "no_ffmpeg"
    assert isinstance(error.value.__cause__, FileNotFoundError)


async def test_decode_timeout_kills_and_reaps_process(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def pending_decode() -> None:
        await asyncio.Future()

    process = SimpleNamespace(
        communicate=AsyncMock(side_effect=pending_decode), kill=Mock(), wait=AsyncMock()
    )
    monkeypatch.setattr(
        asyncio, "create_subprocess_exec", AsyncMock(return_value=process)
    )
    monkeypatch.setattr(transcription, "DECODE_TIMEOUT", 0)

    with pytest.raises(TranscriptionError) as error:
        await async_decode_audio(hass, "test.ogg")
    assert error.value.code == "decode_timeout"
    process.kill.assert_called_once_with()
    process.wait.assert_awaited_once_with()


async def test_cancelling_decode_terminates_process(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    started = asyncio.Event()

    async def communicate() -> tuple[bytes, bytes]:
        started.set()
        await asyncio.Future()

    process = SimpleNamespace(communicate=communicate, kill=Mock(), wait=AsyncMock())
    monkeypatch.setattr(
        asyncio, "create_subprocess_exec", AsyncMock(return_value=process)
    )

    async with asyncio.timeout(3), asyncio.TaskGroup() as tasks:
        decode = tasks.create_task(async_decode_audio(hass, "test.ogg"))
        await started.wait()
        decode.cancel()
        with pytest.raises(asyncio.CancelledError):
            await decode

    process.kill.assert_called_once_with()
    process.wait.assert_awaited_once_with()


@pytest.mark.parametrize(("data", "code"), [(b"", "empty"), (b"1234", "too_large")])
async def test_file_size_validation(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, data: bytes, code: str
) -> None:
    monkeypatch.setattr(transcription, "MEDIA_MAX_BYTES", 3)
    with pytest.raises(TranscriptionError) as error:
        await Transcriber(hass).async_transcribe_file(data)
    assert error.value.code == code


@pytest.mark.parametrize("decoder_fails", [False, True])
async def test_transcribe_file_removes_temporary_audio(
    hass: HomeAssistant,
    stt_entity: FakeSTT,
    monkeypatch: pytest.MonkeyPatch,
    decoder_fails: bool,
) -> None:
    paths: list[Path] = []
    pcm = b"\x01\x00" * (FEED_CHUNK // 2)

    async def decode(
        _hass: HomeAssistant, path: str
    ) -> tuple[bytes, list[tuple[float, float]]]:
        paths.append(Path(path))
        assert await hass.async_add_executor_job(paths[0].read_bytes) == ENCODED_AUDIO
        if decoder_fails:
            raise TranscriptionError("decode_failed")
        return pcm, []

    monkeypatch.setattr(transcription, "async_decode_audio", decode)
    transcriber = Transcriber(hass)
    if decoder_fails:
        with pytest.raises(TranscriptionError, match="decode_failed"):
            await transcriber.async_transcribe_file(ENCODED_AUDIO)
        assert not stt_entity.audio
    else:
        text, choice = await transcriber.async_transcribe_file(ENCODED_AUDIO, "en-GB")
        assert text == SPEECH_TEXT
        assert choice.language == "en-GB"
        assert stt_entity.audio == [[pcm]]
    assert len(paths) == 1
    assert not await hass.async_add_executor_job(paths[0].exists)


@pytest.fixture
async def voice_messages(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> AsyncIterator[tuple[Transcriber, MessengerHub]]:
    """Load ChatAssistant with simulated local storage and an empty messenger hub."""
    entry = await _setup(hass)
    runtime = entry.runtime_data
    await hass.async_block_till_done(wait_background_tasks=True)
    yield runtime.transcriber, runtime.messenger_hub
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_voice_cache_load_attach_evict_and_delete(
    hass: HomeAssistant,
    voice_messages: tuple[Transcriber, MessengerHub],
    hass_storage: dict[str, Any],
    stt_entity: FakeSTT,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, hub = voice_messages
    hub.emit_deleted(MODULE, CHAT, "deleted")
    await hass.async_block_till_done(wait_background_tasks=True)
    old = {"text": "An earlier transcription", "ts": 1}
    hass_storage[TRANSCRIPT_STORE_KEY] = {
        "version": TRANSCRIPT_STORE_VERSION,
        "minor_version": 1,
        "key": TRANSCRIPT_STORE_KEY,
        "data": {
            "items": {f"{MODULE}|{CHAT}|old": old, f"{MODULE}|{CHAT}|deleted": old}
        },
    }
    # A fresh transcriber must load the stored cache and discard revoked entries.
    transcriber = Transcriber(hass)
    assert transcriber.cached(MODULE, CHAT, "old") is None
    messages = [
        {"module": MODULE, "chat_id": CHAT, "id": "old", "media": "voice"},
        {"module": MODULE, "chat_id": CHAT, "id": "deleted", "media": "audio"},
        {"module": MODULE, "chat_id": CHAT, "id": "other", "media": "video"},
        {"module": MODULE, "chat_id": CHAT, "id": "old", "media": "image"},
    ]
    await transcriber.async_attach(messages)
    assert [message.get("transcript") for message in messages] == [
        old["text"],
        None,
        None,
        None,
    ]
    assert hass_storage[TRANSCRIPT_STORE_KEY]["data"]["items"] == {
        f"{MODULE}|{CHAT}|old": old
    }

    get_media = AsyncMock(return_value=(ENCODED_AUDIO, "audio/ogg"))
    monkeypatch.setattr(hub, "async_get_media", get_media)
    monkeypatch.setattr(transcription, "CACHE_MAX_ENTRIES", 1)
    monkeypatch.setattr(
        transcription,
        "async_decode_audio",
        AsyncMock(return_value=(b"\0" * FEED_CHUNK, [])),
    )
    events: list[dict[str, Any]] = []

    @callback
    def collect(event: dict[str, Any]) -> None:
        events.append(event)

    unsubscribe = async_dispatcher_connect(hass, SIGNAL_MESSENGER_EVENT, collect)
    try:
        assert (
            await transcriber.async_transcribe_message(MODULE, CHAT, 42) == SPEECH_TEXT
        )
        assert (
            await transcriber.async_transcribe_message(MODULE, CHAT, "42")
            == SPEECH_TEXT
        )
        get_media.assert_awaited_once_with(MODULE, CHAT, "42")
        assert transcriber.cached(MODULE, CHAT, "old") is None
        assert transcriber.cached(MODULE, CHAT, 42) == SPEECH_TEXT
        assert events == [
            {
                "type": "transcript",
                "module": MODULE,
                "chat_id": CHAT,
                "message_id": 42,
                "text": SPEECH_TEXT,
            }
        ]
    finally:
        unsubscribe()

    await async_flush_all(hass)
    assert list(hass_storage[TRANSCRIPT_STORE_KEY]["data"]["items"]) == [
        f"{MODULE}|{CHAT}|42"
    ]
    transcriber.async_start()
    try:
        hub.emit_deleted(MODULE, CHAT, 42)
        assert transcriber.cached(MODULE, CHAT, 42) is None
        with pytest.raises(TranscriptionError, match="not_found"):
            await transcriber.async_transcribe_message(MODULE, CHAT, 42)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert hass_storage[TRANSCRIPT_STORE_KEY]["data"]["items"] == {}
    finally:
        transcriber.async_stop()


@pytest.mark.parametrize("cancel", [None, "waiter", "owner"])
async def test_concurrent_transcription_shares_download_and_handles_cancellation(
    voice_messages: tuple[Transcriber, MessengerHub],
    stt_entity: FakeSTT,
    monkeypatch: pytest.MonkeyPatch,
    cancel: str | None,
) -> None:
    transcriber, hub = voice_messages
    started, release = asyncio.Event(), asyncio.Event()

    async def download(*_args: str) -> tuple[bytes, str]:
        started.set()
        await release.wait()
        return ENCODED_AUDIO, "audio/ogg"

    get_media = AsyncMock(side_effect=download)
    monkeypatch.setattr(hub, "async_get_media", get_media)
    monkeypatch.setattr(
        transcription,
        "async_decode_audio",
        AsyncMock(return_value=(b"\0" * FEED_CHUNK, [])),
    )

    async with asyncio.timeout(3), asyncio.TaskGroup() as tasks:
        owner = tasks.create_task(
            transcriber.async_transcribe_message(MODULE, CHAT, 42)
        )
        await started.wait()
        waiter = tasks.create_task(
            transcriber.async_transcribe_message(MODULE, CHAT, "42")
        )
        await asyncio.sleep(0)  # Let the second caller join the pending result.
        assert not waiter.done()
        get_media.assert_awaited_once_with(MODULE, CHAT, "42")
        if cancel == "owner":
            owner.cancel()
            with pytest.raises(asyncio.CancelledError):
                await waiter
            assert transcriber.cached(MODULE, CHAT, 42) is None
        elif cancel == "waiter":
            waiter.cancel()
            with pytest.raises(asyncio.CancelledError):
                await waiter
            assert not owner.done()
        release.set()

    if cancel == "owner":
        assert (
            await transcriber.async_transcribe_message(MODULE, CHAT, 42) == SPEECH_TEXT
        )
        assert get_media.await_count == 2
    else:
        assert owner.result() == SPEECH_TEXT
        if cancel is None:
            assert waiter.result() == SPEECH_TEXT
        get_media.assert_awaited_once()
    stt_entity.process.assert_awaited_once()


async def test_revocation_during_transcription_discards_result(
    hass: HomeAssistant,
    voice_messages: tuple[Transcriber, MessengerHub],
    stt_entity: FakeSTT,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transcriber, hub = voice_messages

    async def revoke(_metadata: stt.SpeechMetadata) -> stt.SpeechResult:
        hub.emit_deleted(MODULE, CHAT, 42)
        return stt.SpeechResult(SPEECH_TEXT, SUCCESS)

    stt_entity.process.side_effect = revoke
    monkeypatch.setattr(
        hub, "async_get_media", AsyncMock(return_value=(ENCODED_AUDIO, "audio/ogg"))
    )
    monkeypatch.setattr(
        transcription,
        "async_decode_audio",
        AsyncMock(return_value=(b"\0" * FEED_CHUNK, [])),
    )

    with pytest.raises(TranscriptionError, match="not_found"):
        await transcriber.async_transcribe_message(MODULE, CHAT, 42)
    assert transcriber.cached(MODULE, CHAT, 42) is None
    await hass.async_block_till_done(wait_background_tasks=True)


def send_voice_event(hass: HomeAssistant, **fields: Any) -> None:
    async_dispatcher_send(
        hass,
        SIGNAL_MESSENGER_EVENT,
        {
            "type": "message",
            "message": {
                "module": MODULE,
                "chat_id": CHAT,
                "id": 42,
                "media": "voice",
                **fields,
            },
        },
    )


async def test_auto_transcription_filters_and_stop_cancels_pending_work(
    hass: HomeAssistant,
    voice_messages: tuple[Transcriber, MessengerHub],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transcriber, hub = voice_messages
    started, cancelled = asyncio.Event(), asyncio.Event()

    async def download(*_args: str) -> tuple[bytes, str]:
        started.set()
        try:
            await asyncio.Future()
        finally:
            cancelled.set()

    get_media = AsyncMock(side_effect=download)
    monkeypatch.setattr(hub, "async_get_media", get_media)
    transcriber.async_start()  # Starting twice must not add another listener.
    transcriber.update_options({CONF_VOICE_AUTO_TRANSCRIBE: False})
    send_voice_event(hass)
    transcriber.update_options({})
    send_voice_event(hass, out=True)
    send_voice_event(hass, media="audio")
    send_voice_event(hass, id=None)
    send_voice_event(hass, chat_id=None)
    await hass.async_block_till_done(wait_background_tasks=True)
    get_media.assert_not_awaited()

    send_voice_event(hass)
    await asyncio.wait_for(started.wait(), 3)
    transcriber.async_stop()
    await asyncio.wait_for(cancelled.wait(), 3)
    assert transcriber.cached(MODULE, CHAT, 42) is None

    send_voice_event(hass, id=43)
    await hass.async_block_till_done(wait_background_tasks=True)
    get_media.assert_awaited_once_with(MODULE, CHAT, "42")


@pytest.mark.parametrize(
    "error", [TranscriptionError("decode_failed"), OSError("Unavailable")]
)
async def test_auto_transcription_handles_download_errors(
    hass: HomeAssistant,
    voice_messages: tuple[Transcriber, MessengerHub],
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
) -> None:
    transcriber, hub = voice_messages
    get_media = AsyncMock(side_effect=error)
    monkeypatch.setattr(hub, "async_get_media", get_media)

    send_voice_event(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert transcriber.cached(MODULE, CHAT, 42) is None

    send_voice_event(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert get_media.await_count == 2


@pytest.mark.parametrize(
    ("configured", "expected"),
    [
        ((), []),
        (("stt",), ["stt"]),
        (("wyoming",), ["wyoming"]),
        (("stt", "wyoming"), ["stt", "wyoming"]),
    ],
)
async def test_stt_bridge_discovers_integrations(
    hass: HomeAssistant, configured: tuple[str, ...], expected: list[str]
) -> None:
    hass.data.update(dict.fromkeys(configured))
    assert await STTBridge(hass).async_get_available_stt_engines() == expected


@pytest.mark.parametrize("is_final", [True, False])
async def test_stt_bridge_formats_transcript(
    hass: HomeAssistant, is_final: bool
) -> None:
    assert await STTBridge(hass).async_process_transcription(
        "test-sender", "test-target", "  Test speech\n", is_final=is_final
    ) == {
        "event_type": "transcription",
        "sender_id": "test-sender",
        "target_id": "test-target",
        "text": SPEECH_TEXT,
        "is_final": is_final,
    }


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (None, ""),
        ("<unk>", ""),
        ("Er sagte <unk>Hallo<unk>, dann nichts.", "Er sagte Hallo, dann nichts."),
        ("Ja.<UNK>", "Ja."),
        # Other text stays as the engine wrote it.
        (" Wie bitte ?  3 < 4 ", "Wie bitte ? 3 < 4"),
    ],
)
def test_unknown_signs_are_dropped(text: str | None, expected: str) -> None:
    assert transcription.clean_text(text) == expected
