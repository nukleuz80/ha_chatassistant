"""Speech-to-text for ChatAssistant through the STT engines of Home Assistant.

Three users share this module:

* live captions in calls: the card streams 16 kHz PCM per spoken sentence
  (websocket ``chatassistant/stt/stream``),
* voice messages of the messenger modules (decoded with ffmpeg, long ones
  split at pauses),
* the ``chatassistant.transcribe`` action for automations.

Any engine Home Assistant knows works: Home Assistant Cloud, Whisper over
Wyoming, Google, …  Nothing leaves Home Assistant except through the engine
the user picked.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterable, AsyncIterator
import contextlib
from dataclasses import dataclass
import logging
import os
import re
import tempfile
import time
from typing import TYPE_CHECKING, Any, cast

from homeassistant.components import stt
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.storage import Store

from .const import (
    CALL_TRANSCRIPTION_HA,
    CONF_CALL_TRANSCRIPTION,
    CONF_STT_ENGINE,
    CONF_STT_LANGUAGE,
    CONF_VOICE_AUTO_TRANSCRIBE,
    SIGNAL_MESSENGER_EVENT,
    TRANSCRIPT_STORE_KEY,
    TRANSCRIPT_STORE_VERSION,
)
from .flush_store import FlushableStore
from .privacy import redact_sensitive_text
from .runtime_data import get_runtime_data, require_runtime_data

_LOGGER = logging.getLogger(__name__)
_UNKNOWN_SIGN = re.compile(r"<unk>", re.IGNORECASE)

SAMPLE_RATE = 16000
BYTES_PER_SECOND = SAMPLE_RATE * 2
# Live captions: one sentence per stream; a card cuts long speech itself
STREAM_MAX_SECONDS = 30
STREAM_IDLE_TIMEOUT = 6
STREAMS_PER_CONNECTION = 3
# Voice messages
MEDIA_MAX_BYTES = 30 * 1024 * 1024
MEDIA_MAX_SECONDS = 15 * 60
SEGMENT_MAX_SECONDS = 40
SEGMENT_MIN_SECONDS = 8
DECODE_TIMEOUT = 120
ENGINE_TIMEOUT = 90
CACHE_MAX_ENTRIES = 3000
FEED_CHUNK = 6400  # 200 ms of audio per chunk handed to the engine
TRANSCRIBE_KINDS = ("voice", "audio", "video")

_SILENCE_RE = re.compile(r"silence_(start|end): (-?\d+(?:\.\d+)?)")


def clean_text(text: str | None) -> str:
    """Drop the marker some engines write for a sign they do not know."""
    if text and _UNKNOWN_SIGN.search(text):
        text = re.sub(r"\s+([.,;:!?])", r"\1", _UNKNOWN_SIGN.sub(" ", text))
    return " ".join((text or "").split())


class TranscriptionError(Exception):
    """Speech-to-text failed; ``code`` is shown to the user as a short key."""

    def __init__(self, code: str, message: str = "") -> None:
        """Store the error code."""
        super().__init__(message or code)
        self.code = code


@dataclass
class EngineChoice:
    """Engine and language used for one transcription."""

    engine_id: str
    engine: Any
    language: str
    name: str


def pick_language(
    supported: list[str], wanted: list[str | None]
) -> str | None:
    """Return the supported language tag that fits the wanted ones best.

    ``wanted`` is ordered by preference, e.g. [option, "de-DE", "de"].  Exact
    (case-insensitive) matches win, then the same language in its own region
    (de → de-DE), then any region of the language.
    """
    if not supported:
        return next((w for w in wanted if w), None)
    lower = {tag.lower(): tag for tag in supported}
    for tag in wanted:
        if tag and tag.lower() in lower:
            return lower[tag.lower()]
    for tag in wanted:
        if not tag:
            continue
        primary = tag.replace("_", "-").split("-")[0].lower()
        if f"{primary}-{primary}" in lower:
            return lower[f"{primary}-{primary}"]
        for candidate in supported:
            if candidate.replace("_", "-").split("-")[0].lower() == primary:
                return candidate
    return None


def plan_segments(
    duration: float,
    silences: list[tuple[float, float]],
    max_len: float = SEGMENT_MAX_SECONDS,
    min_len: float = SEGMENT_MIN_SECONDS,
) -> list[tuple[float, float]]:
    """Split a recording into pieces of at most ``max_len`` seconds.

    Cuts go into the middle of the latest pause that still keeps the piece
    short enough; without a pause the piece is cut hard at ``max_len``.
    """
    if duration <= max_len:
        return [(0.0, duration)]
    cuts = sorted((start + end) / 2 for start, end in silences if end > start)
    segments: list[tuple[float, float]] = []
    start = 0.0
    while duration - start > max_len:
        options = [c for c in cuts if start + min_len <= c <= start + max_len]
        end = options[-1] if options else start + max_len
        segments.append((start, end))
        start = end
    segments.append((start, duration))
    return segments


def parse_silences(log: str) -> list[tuple[float, float]]:
    """Read the pauses ffmpeg's silencedetect filter printed."""
    silences: list[tuple[float, float]] = []
    open_start: float | None = None
    for kind, value in _SILENCE_RE.findall(log):
        if kind == "start":
            open_start = max(0.0, float(value))
        elif open_start is not None:
            silences.append((open_start, float(value)))
            open_start = None
    return silences


def _ffmpeg_binary(hass: HomeAssistant) -> str:
    try:
        from homeassistant.components.ffmpeg import get_ffmpeg_manager

        return get_ffmpeg_manager(hass).binary
    except Exception:  # noqa: BLE001 - ffmpeg integration not loaded
        return "ffmpeg"


def _write_temp(data: bytes) -> str:
    fd, path = tempfile.mkstemp(prefix="chatassistant_stt_")
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    return path


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


async def async_decode_audio(
    hass: HomeAssistant, path: str
) -> tuple[bytes, list[tuple[float, float]]]:
    """Decode any audio/video file to 16 kHz mono PCM and find its pauses."""
    try:
        proc = await asyncio.create_subprocess_exec(
            _ffmpeg_binary(hass),
            "-hide_banner",
            "-nostats",
            "-loglevel",
            "info",
            "-t",
            str(MEDIA_MAX_SECONDS),
            "-i",
            path,
            "-vn",
            "-af",
            "silencedetect=noise=-35dB:d=0.35",
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            "-f",
            "s16le",
            "pipe:1",
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except OSError as err:
        raise TranscriptionError("no_ffmpeg", str(err)) from err
    try:
        pcm, log = await asyncio.wait_for(proc.communicate(), DECODE_TIMEOUT)
    except TimeoutError as err:
        proc.kill()
        await proc.wait()
        raise TranscriptionError("decode_timeout") from err
    except asyncio.CancelledError:
        # Cancelled (view closed, unload): don't leave ffmpeg running (v2.76.0-beta.7)
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        await proc.wait()
        raise
    text = log.decode(errors="replace")
    if proc.returncode != 0 or not pcm:
        _LOGGER.debug("ffmpeg could not decode the recording: %s", text[-400:])
        raise TranscriptionError("decode_failed", text[-200:])
    return pcm, parse_silences(text)


async def _chunks(data: bytes) -> AsyncIterator[bytes]:
    for offset in range(0, len(data), FEED_CHUNK):
        yield data[offset : offset + FEED_CHUNK]


class Transcriber:
    """Engine selection, transcription and the cache of voice message texts."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize with default options until the config entry is loaded."""
        self.hass = hass
        self.engine_option = ""
        self.language_option = ""
        self.call_mode = CALL_TRANSCRIPTION_HA
        self.voice_auto = True
        self._store: Store[dict[str, Any]] = FlushableStore(
            hass, TRANSCRIPT_STORE_VERSION, TRANSCRIPT_STORE_KEY, private=True
        )
        self._cache: dict[str, dict[str, Any]] | None = None
        self._cache_lock = asyncio.Lock()
        self._pending: dict[str, asyncio.Future[str]] = {}
        self._streams: dict[int, int] = {}
        self._unsub_messages: CALLBACK_TYPE | None = None
        self._tasks: set[asyncio.Task[Any]] = set()

    def _spawn(self, coro: Any, name: str) -> None:
        task = self.hass.async_create_background_task(coro, name)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    # ---- options -----------------------------------------------------------

    def update_options(self, options: dict[str, Any]) -> None:
        """Apply the options of the config entry."""
        self.engine_option = str(options.get(CONF_STT_ENGINE) or "")
        self.language_option = str(options.get(CONF_STT_LANGUAGE) or "").strip()
        self.call_mode = str(
            options.get(CONF_CALL_TRANSCRIPTION) or CALL_TRANSCRIPTION_HA
        )
        self.voice_auto = bool(options.get(CONF_VOICE_AUTO_TRANSCRIBE, True))

    # ---- engine ------------------------------------------------------------

    def _pipeline_defaults(self) -> tuple[str | None, str | None]:
        """Speech-to-text engine and language of the preferred Assist pipeline."""
        try:
            if TYPE_CHECKING:
                from homeassistant.components.assist_pipeline import (
                    pipeline as assist_pipeline,
                )
            else:
                from homeassistant.components import assist_pipeline

            pipeline = assist_pipeline.async_get_pipeline(self.hass)
        except Exception:  # noqa: BLE001 - assist_pipeline not set up
            return None, None
        return pipeline.stt_engine, pipeline.stt_language

    def resolve(self, language: str | None = None) -> EngineChoice:
        """Pick the engine and language, raising TranscriptionError if none fits."""
        if "stt" not in self.hass.config.components:
            raise TranscriptionError("no_engine", "No speech-to-text engine set up")
        pipe_engine, pipe_language = self._pipeline_defaults()
        engine_id = self.engine_option or pipe_engine or stt.async_default_engine(
            self.hass
        )
        engine = (
            stt.async_get_speech_to_text_engine(self.hass, engine_id)
            if engine_id
            else None
        )
        if engine_id is None or engine is None:
            raise TranscriptionError("no_engine", f"Engine {engine_id} not found")
        country = self.hass.config.country
        base = (self.hass.config.language or "en").split("-")[0]
        wanted = [
            language,
            self.language_option,
            pipe_language if not self.engine_option or engine_id == pipe_engine else None,
            f"{base}-{country}" if country else None,
            self.hass.config.language,
        ]
        tag = pick_language(list(engine.supported_languages or []), wanted)
        if tag is None:
            raise TranscriptionError(
                "unsupported_language", f"{engine_id} does not support {wanted}"
            )
        state = self.hass.states.get(engine_id)
        name = (
            state.attributes.get("friendly_name", engine_id) if state else engine_id
        )
        return EngineChoice(engine_id, engine, tag, str(name))

    def info(self) -> dict[str, Any]:
        """Describe what the card can use."""
        try:
            choice = self.resolve()
        except TranscriptionError as err:
            return {
                "available": False,
                "error": err.code,
                "call_mode": self.call_mode,
                "voice_auto": self.voice_auto,
            }
        return {
            "available": True,
            "engine": choice.engine_id,
            "engine_name": choice.name,
            "language": choice.language,
            "call_mode": self.call_mode,
            "voice_auto": self.voice_auto,
            "max_seconds": STREAM_MAX_SECONDS,
        }

    async def async_transcribe_stream(
        self, choice: EngineChoice, stream: AsyncIterable[bytes]
    ) -> str:
        """Run 16 kHz mono PCM through the engine and return the text."""
        metadata = stt.SpeechMetadata(
            language=choice.language,
            format=stt.AudioFormats.WAV,
            codec=stt.AudioCodecs.PCM,
            bit_rate=stt.AudioBitRates.BITRATE_16,
            sample_rate=stt.AudioSampleRates.SAMPLERATE_16000,
            channel=stt.AudioChannels.CHANNEL_MONO,
        )
        engine = choice.engine
        if not engine.check_metadata(metadata):
            raise TranscriptionError(
                "unsupported_format", f"{choice.engine_id} cannot read 16 kHz PCM"
            )
        try:
            if isinstance(engine, stt.SpeechToTextEntity):
                result = await engine.internal_async_process_audio_stream(
                    metadata, stream
                )
            else:
                result = await engine.async_process_audio_stream(metadata, stream)
        except TranscriptionError:
            raise
        except Exception as err:
            _LOGGER.warning(
                "Speech-to-text failed (%s)", redact_sensitive_text(type(err).__name__)
            )
            raise TranscriptionError("engine_failed", str(err)) from err
        if result.result != stt.SpeechResultState.SUCCESS:
            raise TranscriptionError("engine_failed", "Engine returned an error")
        return clean_text(result.text)

    async def async_transcribe_pcm(
        self, pcm: bytes, silences: list[tuple[float, float]], choice: EngineChoice
    ) -> str:
        """Transcribe decoded audio, piece by piece for long recordings."""
        duration = len(pcm) / BYTES_PER_SECOND
        texts: list[str] = []
        for start, end in plan_segments(duration, silences):
            piece = pcm[int(start * SAMPLE_RATE) * 2 : int(end * SAMPLE_RATE) * 2]
            if len(piece) < BYTES_PER_SECOND // 5:
                continue
            text = await asyncio.wait_for(
                self.async_transcribe_stream(choice, _chunks(piece)), ENGINE_TIMEOUT
            )
            if text:
                texts.append(text)
        return " ".join(texts)

    async def async_transcribe_file(
        self, data: bytes, language: str | None = None
    ) -> tuple[str, EngineChoice]:
        """Transcribe an encoded recording (OGG, MP3, M4A, WebM, WAV, video …)."""
        if not data:
            raise TranscriptionError("empty")
        if len(data) > MEDIA_MAX_BYTES:
            raise TranscriptionError("too_large")
        choice = self.resolve(language)
        path = await self.hass.async_add_executor_job(_write_temp, data)
        try:
            pcm, silences = await async_decode_audio(self.hass, path)
        finally:
            await self.hass.async_add_executor_job(_remove, path)
        return await self.async_transcribe_pcm(pcm, silences, choice), choice

    # ---- live streams (one per sentence) ------------------------------------

    def stream_slot(self, connection_key: int) -> bool:
        """Reserve a live stream for a websocket connection (limit per card)."""
        count = self._streams.get(connection_key, 0)
        if count >= STREAMS_PER_CONNECTION:
            return False
        self._streams[connection_key] = count + 1
        return True

    def release_stream(self, connection_key: int) -> None:
        """Free a live stream slot."""
        count = self._streams.get(connection_key, 0) - 1
        if count > 0:
            self._streams[connection_key] = count
        else:
            self._streams.pop(connection_key, None)

    # ---- voice messages ----------------------------------------------------

    async def _async_cache(self) -> dict[str, dict[str, Any]]:
        if self._cache is None:
            hub = require_runtime_data(self.hass).messenger_hub
            await hub.async_load_deletions()
            async with self._cache_lock:
                if self._cache is None:
                    data = await self._store.async_load() or {}
                    self._cache = dict(data.get("items", {}))
                    if self._discard_deleted(self._cache):
                        await self._store.async_save({"items": self._cache})
        return self._cache

    @staticmethod
    def key(module: str, chat_id: str, message_id: str | int) -> str:
        """Cache key of a messenger message."""
        return f"{module}|{chat_id}|{message_id}"

    def cached(self, module: str, chat_id: str, message_id: str | int) -> str | None:
        """Text of an already transcribed message (None if not done yet)."""
        if self._cache is None or require_runtime_data(self.hass).messenger_hub.is_deleted(
            module, chat_id, message_id
        ):
            return None
        entry = self._cache.get(self.key(module, chat_id, message_id))
        return entry["text"] if entry else None

    async def async_attach(self, messages: list[dict[str, Any]]) -> None:
        """Add known transcripts to messages before they go to the card."""
        cache = await self._async_cache()
        hub = require_runtime_data(self.hass).messenger_hub
        for message in messages:
            if message.get("media") not in TRANSCRIBE_KINDS:
                continue
            target = (
                message.get("module", ""), str(message.get("chat_id")),
                cast(str | int, message.get("id")),
            )
            if hub.is_deleted(*target):
                continue
            entry = cache.get(self.key(*target))
            if entry is not None:
                message["transcript"] = entry["text"]

    async def async_transcribe_message(
        self, module: str, chat_id: str, message_id: str | int
    ) -> str:
        """Transcribe a messenger voice message once and remember the text."""
        hub = require_runtime_data(self.hass).messenger_hub
        cache = await self._async_cache()
        if hub.is_deleted(module, chat_id, message_id):
            raise TranscriptionError("not_found")
        key = self.key(module, chat_id, message_id)
        if key in cache:
            return cast(str, cache[key]["text"])
        if key in self._pending:
            text = await asyncio.shield(self._pending[key])
            if hub.is_deleted(module, chat_id, message_id):
                raise TranscriptionError("not_found")
            return text
        future: asyncio.Future[str] = self.hass.loop.create_future()
        self._pending[key] = future
        try:
            text = await self._async_do_transcribe_message(module, chat_id, message_id)
            if hub.is_deleted(module, chat_id, message_id):
                raise TranscriptionError("not_found")
        except asyncio.CancelledError:
            future.cancel()
            raise
        except Exception as err:
            future.set_exception(err)
            # Nobody else may be waiting; do not log "exception never retrieved"
            future.exception()
            raise
        else:
            future.set_result(text)
        finally:
            self._pending.pop(key, None)
        cache[key] = {"text": text, "ts": int(time.time())}
        while len(cache) > CACHE_MAX_ENTRIES:
            cache.pop(next(iter(cache)))
        self._store.async_delay_save(lambda: {"items": cache}, 5)
        hub.emit(
            {
                "type": "transcript",
                "module": module,
                "chat_id": chat_id,
                "message_id": message_id,
                "text": text,
            }
        )
        return text

    async def _async_do_transcribe_message(
        self, module: str, chat_id: str, message_id: str | int
    ) -> str:
        hub = require_runtime_data(self.hass).messenger_hub
        data, _content_type = await hub.async_get_media(
            module, chat_id, str(message_id)
        )
        text, _choice = await self.async_transcribe_file(data)
        return text

    # ---- automatic transcription of incoming voice messages ----------------

    @callback
    def async_start(self) -> None:
        """Listen for new voice messages."""
        if self._unsub_messages is None:
            self._unsub_messages = async_dispatcher_connect(
                self.hass, SIGNAL_MESSENGER_EVENT, self._on_messenger_event
            )
            self._spawn(
                self._async_forget_deleted(), "chatassistant_voice_cache_start"
            )

    @callback
    def async_stop(self) -> None:
        """Stop listening and cancel running background tasks."""
        if self._unsub_messages is not None:
            self._unsub_messages()
            self._unsub_messages = None
        for task in list(self._tasks):
            if not task.done():
                task.cancel()
        self._tasks.clear()

    @callback
    def _on_messenger_event(self, event: dict[str, Any]) -> None:
        if event.get("type") == "deleted":
            self._spawn(
                self._async_forget_deleted(), "chatassistant_voice_delete"
            )
            return
        if not self.voice_auto or event.get("type") != "message":
            return
        message = event.get("message") or {}
        if message.get("out") or message.get("media") != "voice":
            return
        if message.get("id") is None or message.get("chat_id") is None:
            return
        self._spawn(
            self._async_auto(
                str(event.get("module") or message.get("module")),
                str(message["chat_id"]),
                message["id"],
            ),
            "chatassistant_voice_transcription",
        )

    async def _async_forget_deleted(self) -> None:
        if get_runtime_data(self.hass) is None:
            return
        cache = await self._async_cache()
        if self._discard_deleted(cache):
            await self._store.async_save({"items": cache})

    def _discard_deleted(self, cache: dict[str, dict[str, Any]]) -> bool:
        runtime_data = get_runtime_data(self.hass)
        if runtime_data is None or runtime_data.messenger_hub is None:
            return False
        hub = runtime_data.messenger_hub
        keys = [
            key for key in cache
            if len(parts := key.split("|", 2)) == 3 and hub.is_deleted(*parts)
        ]
        for key in keys:
            cache.pop(key, None)
        return bool(keys)

    async def _async_auto(self, module: str, chat_id: str, message_id: str | int) -> None:
        try:
            await self.async_transcribe_message(module, chat_id, message_id)
        except TranscriptionError as err:
            _LOGGER.debug("Voice message not transcribed (%s): %s", err.code, err)
        except Exception as err:  # noqa: BLE001 - media not available etc.
            _LOGGER.debug("Voice message not transcribed: %s", err)
