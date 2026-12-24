from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
from dataclasses import dataclass
import hmac
import io
from ipaddress import ip_address
import logging
import re
import socket
import time
from typing import TYPE_CHECKING, cast
from urllib.parse import urlsplit
from uuid import uuid4
import wave

import audioop

from homeassistant.components import stt
from homeassistant.core import Context, HomeAssistant, async_get_hass
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util.yaml import load_yaml_dict

from .const import DOMAIN
from .transcription import clean_text
from .transcripts import (
    _private_analysis_logs,
    async_analyze_transcript,
    get_transcript_agent,
    transcript_agent_supported,
)

if TYPE_CHECKING:
    from homeassistant.components.assist_pipeline import Pipeline
    from homeassistant.components.ollama.conversation import OllamaConversationEntity
    from homeassistant.components.wyoming.stt import WyomingSttProvider
    from homeassistant.components.wyoming.tts import WyomingTtsProvider

_LOGGER = logging.getLogger(__name__)
CALL_SECONDS = 30
Action = Callable[[dict[str, str]], Awaitable[dict[str, str]]]


@dataclass
class PinLimit:
    """One budget for all calls on the authenticated internal endpoint."""

    failures: int = 0
    blocked_until: float = 0

    def check(self, supplied: str, pin: str, now: float) -> bool:
        if now < self.blocked_until:
            return False
        if hmac.compare_digest(supplied, pin):
            self.failures = 0
            return True
        self.failures += 1
        if self.failures >= 3:
            self.blocked_until = now + 300
            self.failures = 0
        return False


def _read_pin(path: str) -> str | None:
    """Only a quoted six-digit secret explicitly enables the sun query."""
    try:
        value = load_yaml_dict(path).get("chatassistant_sun_pin")
    except FileNotFoundError:
        return None
    except HomeAssistantError:
        _LOGGER.debug("Phone shortcut unavailable")
        return None
    return (
        value if isinstance(value, str) and re.fullmatch(r"[0-9]{6}", value) else None
    )


class Keypad:
    """Accept one bounded PIN*1# sequence after the local notice."""

    def __init__(self, channel: str, limit: PinLimit) -> None:
        self.channel = channel
        self.limit = limit
        self.pin: str | None = None
        self.started = False
        self.authorized = asyncio.Event()
        self._digits = ""
        self._deadline = 0.0
        self._seen: set[str] = set()

    def receive(self, event: dict[str, str]) -> None:
        if (
            self.pin is None
            or event.get("Channel") != self.channel
            or event.get("Direction") != "Received"
            or not internal_request(event)
        ):
            return
        if timestamp := event.get("Timestamp"):
            if timestamp in self._seen:
                return
            self._seen.add(timestamp)
        now = time.monotonic()
        if not self.started:
            self.started = True
            self._deadline = now + 10
        digit = event.get("Digit", "")
        if (
            now >= self._deadline
            or now < self.limit.blocked_until
            or not re.fullmatch(r"[0-9*#]", digit)
        ):
            self.pin = None
            self._digits = ""
            return
        self._digits += digit
        if digit != "#" and len(self._digits) < 9:
            return
        pin, self.pin = self.pin, None
        if re.fullmatch(r"[0-9]{6}[*]1#", self._digits) and self.limit.check(
            self._digits[:6], pin, now
        ):
            self.authorized.set()
        self._digits = ""


def internal_request(event: dict[str, str]) -> bool:
    """Require Asterisk's authenticated endpoint and its private dialplan."""
    return (
        event.get("Context") == "ca-assist"
        and event.get("Exten") == "*44"
        and bool(event.get("Uniqueid"))
        and re.fullmatch(r"PJSIP/caassist-[0-9a-fA-F]+", event.get("Channel", ""))
        is not None
    )


async def _read(peer: socket.socket, size: int) -> bytes:
    """Read exactly one bounded AudioSocket field, including split TCP reads."""
    loop = asyncio.get_running_loop()
    data = bytearray()
    while len(data) < size:
        chunk = await loop.sock_recv(peer, size - len(data))
        if not chunk:
            raise EOFError
        data.extend(chunk)
    return bytes(data)


async def open_media(channel: str, action: Action) -> socket.socket | None:
    """Give one local AMI channel a single-use AudioSocket media session."""
    loop = asyncio.get_running_loop()
    token = uuid4()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setblocking(False)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        async with asyncio.timeout(3):
            result = await action(
                {
                    "Action": "Setvar",
                    "Channel": channel,
                    "Variable": "CA_MEDIA",
                    "Value": f"{token},127.0.0.1:{port}",
                }
            )
            if result.get("Response") != "Success":
                return None
            peer, _ = await loop.sock_accept(listener)
    try:
        peer.setblocking(False)
        async with asyncio.timeout(2):
            if await _read(peer, 3) == b"\x01\x00\x10" and hmac.compare_digest(
                await _read(peer, 16), token.bytes
            ):
                return peer
    except BaseException:
        peer.close()
        raise
    peer.close()
    return None


async def echo_call(keypad: Keypad, action: Action) -> None:
    """Answer the internal extension *44."""
    try:
        async with asyncio.timeout(CALL_SECONDS):
            if (peer := await open_media(keypad.channel, action)) is None:
                return
            with peer:
                hass = async_get_hass()
                pipeline = _phone_pipeline(hass)
                if pipeline is None:
                    async for pcm in _frames(peer):
                        await _send(peer, pcm)
                else:
                    with _private_analysis_logs():
                        await _dialog(hass, pipeline, peer, keypad)
    except (TimeoutError, EOFError, ConnectionError):
        return
    except OSError:
        _LOGGER.debug("AudioSocket unavailable")
    except Exception:  # noqa: BLE001 - never log provider payloads or tracebacks
        _LOGGER.debug("Local Assist call ended")


def _phone_pipeline(hass: HomeAssistant) -> Pipeline | None:
    """Keep the original echo unless explicitly assigned a unique pipeline."""
    if "assist_pipeline" not in hass.config.components:
        return None
    from homeassistant.components.assist_pipeline.pipeline import async_get_pipelines

    matches = [p for p in async_get_pipelines(hass) if p.name == "*44"]
    if len(matches) > 1:
        raise ValueError
    return next(iter(matches), None)


def _local(host: str | None) -> bool:
    if host in {"localhost", "core-whisper", "core-piper", "core-speech-to-phrase"}:
        return True
    try:
        address = ip_address(host or "")
    except ValueError:
        return False
    return address.is_loopback or (
        address.is_private and not address.is_unspecified and not address.is_reserved
    )


def _local_agent(hass: HomeAssistant, pipeline: Pipeline) -> OllamaConversationEntity:
    """Require the tool-free HA Ollama implementation, including on later turns."""
    agent = get_transcript_agent(hass, pipeline.conversation_engine)
    if (
        not transcript_agent_supported(agent)
        or agent._async_handle_message.__module__
        != "homeassistant.components.ollama.conversation"
    ):
        raise ValueError
    agent = cast("OllamaConversationEntity", agent)
    settings = {**agent.entry.data, **agent.entry.options}
    model = agent.subentry.data["model"]
    if (
        not _local(urlsplit(settings["url"]).hostname)
        or not model
        or "cloud" in model.lower()
    ):
        raise ValueError
    return agent


def local_pipeline(hass: HomeAssistant, pipeline: Pipeline) -> bool:
    """True only if speech, voice and AI are known to stay in the home network."""
    from homeassistant.components.tts.const import DATA_COMPONENT

    registry = er.async_get(hass)
    try:
        _local_agent(hass, pipeline)
        return all(
            getattr(registry.async_get(entity or ""), "platform", None) == "wyoming"
            and _local(engine.service.host)
            for entity, engine in (
                (
                    pipeline.stt_engine,
                    cast(
                        "WyomingSttProvider",
                        stt.async_get_speech_to_text_entity(
                            hass, pipeline.stt_engine or ""
                        ),
                    ),
                ),
                (
                    pipeline.tts_engine,
                    cast(
                        "WyomingTtsProvider",
                        hass.data[DATA_COMPONENT].get_entity(pipeline.tts_engine or ""),
                    ),
                ),
            )
        )
    except (AttributeError, KeyError, ValueError):
        return False


async def _frames(peer: socket.socket) -> AsyncIterator[bytes]:
    while True:
        header = await _read(peer, 3)
        size = int.from_bytes(header[1:])
        if header[0] != 0x10 or not 0 < size <= 1600 or size % 2:
            return
        yield await _read(peer, size)


async def _send(peer: socket.socket, pcm: bytes) -> None:
    frame = b"\x10" + len(pcm).to_bytes(2) + pcm
    await asyncio.get_running_loop().sock_sendall(peer, frame)


def _telephone_audio(audio: bytes) -> bytes:
    with wave.open(io.BytesIO(audio), "rb") as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError
        rate = wav.getframerate()
        pcm = wav.readframes(rate * 15)
        if not pcm:
            raise ValueError
        return audioop.ratecv(pcm, 2, 1, rate, 8000, None)[0]


async def _speech(pcm: bytes) -> AsyncIterator[bytes]:
    yield audioop.ratecv(pcm, 2, 1, 8000, 16000, None)[0]


async def _dialog(
    hass: HomeAssistant, pipeline: Pipeline, peer: socket.socket, keypad: Keypad
) -> None:
    """Read continuously, even while a provider is busy, to catch hangups."""
    from homeassistant.components.tts.const import DATA_COMPONENT

    if (
        not pipeline.conversation_engine
        or not pipeline.stt_engine
        or not pipeline.tts_engine
    ):
        raise ValueError
    registry = er.async_get(hass)
    for entity, provider in (
        (pipeline.conversation_engine, "ollama"),
        (pipeline.stt_engine, "wyoming"),
        (pipeline.tts_engine, "wyoming"),
    ):
        if getattr(registry.async_get(entity), "platform", None) != provider:
            raise ValueError
    agent = _local_agent(hass, pipeline)
    listener = stt.async_get_speech_to_text_entity(hass, pipeline.stt_engine)
    speaker = hass.data[DATA_COMPONENT].get_entity(pipeline.tts_engine)
    tts_language = pipeline.tts_language
    if not listener or not speaker or not pipeline.stt_language or not tts_language:
        raise ValueError
    if not _local(cast("WyomingSttProvider", listener).service.host) or not _local(
        cast("WyomingTtsProvider", speaker).service.host
    ):
        raise ValueError
    metadata = stt.SpeechMetadata(
        language=pipeline.stt_language,
        format=stt.AudioFormats.WAV,
        codec=stt.AudioCodecs.PCM,
        bit_rate=stt.AudioBitRates.BITRATE_16,
        sample_rate=stt.AudioSampleRates.SAMPLERATE_16000,
        channel=stt.AudioChannels.CHANNEL_MONO,
    )
    if not listener.check_metadata(metadata):
        raise ValueError
    # A local Ollama server can also serve aliases for hosted models.
    model = agent.subentry.data["model"]
    info = await agent.entry.runtime_data.show(model)
    metadata_fields = info.get("modelinfo") or info.get("model_info") or {}
    if (
        info.get("remote_host")
        or info.get("remote_model")
        or not metadata_fields.get("general.architecture")
    ):
        raise ValueError
    texts = await async_get_translations(
        hass, pipeline.language.split("-")[0], "common", [DOMAIN]
    )
    options = {"voice": pipeline.tts_voice} if pipeline.tts_voice else {}

    async def speak(message: str) -> None:
        kind, audio = await speaker.async_get_tts_audio(message, tts_language, options)
        if kind != "wav" or not audio:
            raise ValueError
        pcm = await hass.async_add_executor_job(_telephone_audio, audio)
        for offset in range(0, len(pcm), 320):
            await _send(peer, pcm[offset : offset + 320])
            await asyncio.sleep(0.02)

    async def answer(pcm: bytes) -> str:
        result = await listener.async_process_audio_stream(metadata, _speech(pcm))
        if result.result != stt.SpeechResultState.SUCCESS:
            raise ValueError
        if not (text := clean_text(result.text)):
            return ""
        if (
            _local_agent(hass, pipeline) is not agent
            or agent.subentry.data["model"] != model
        ):
            raise ValueError
        return await async_analyze_transcript(
            hass,
            pipeline.conversation_engine,
            text,
            Context(),
            require_answer=True,
            extra_system_prompt=texts[f"component.{DOMAIN}.common.phone_prompt"],
        )

    pin = await hass.async_add_executor_job(_read_pin, hass.config.path("secrets.yaml"))

    async def announce() -> None:
        await speak(texts[f"component.{DOMAIN}.common.phone_notice"])
        keypad.pin = pin

    async def shortcut() -> None:
        await keypad.authorized.wait()
        sun = hass.states.get("sun.sun")
        status = (
            sun.state
            if sun and sun.state in {"above_horizon", "below_horizon"}
            else "unknown"
        )
        await speak(texts[f"component.{DOMAIN}.common.phone_sun_{status}"])

    async with asyncio.TaskGroup() as group:
        status = group.create_task(shortcut())
        try:
            await _run_turns(peer, announce, speak, answer, keypad)
        finally:
            keypad.pin = None
            status.cancel()


async def _run_turns(
    peer: socket.socket,
    announce: Callable[[], Coroutine[None, None, None]],
    speak: Callable[[str], Coroutine[None, None, None]],
    answer: Callable[[bytes], Awaitable[str]],
    keypad: Keypad,
) -> None:
    """Only reply audio may be interrupted. Never transcribe over the notice."""
    interruptible = False

    async def respond(pcm: bytes) -> None:
        nonlocal interruptible
        if not (reply := await answer(pcm)):
            return
        interruptible = True
        try:
            await speak(reply[:300])
        finally:
            interruptible = False

    # 8 kHz mono, signed 16-bit. Require 100 ms of speech to interrupt,
    # end after 600 ms of silence and bound each question to eight seconds.
    bytes_per_ms = 16
    utterance = bytearray()
    voiced = quiet = 0
    async with asyncio.TaskGroup() as group:
        task = group.create_task(announce())
        try:
            async for frame in _frames(peer):
                if keypad.started or (not task.done() and not interruptible):
                    continue
                if audioop.rms(frame, 2) >= 450:
                    voiced += len(frame)
                    quiet = 0
                elif not utterance:
                    continue
                else:
                    quiet += len(frame)
                utterance.extend(frame)
                if voiced >= 100 * bytes_per_ms and interruptible:
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                if quiet >= 600 * bytes_per_ms or len(utterance) >= 8000 * bytes_per_ms:
                    if voiced >= 100 * bytes_per_ms:
                        keypad.pin = None
                        task = group.create_task(respond(bytes(utterance)))
                    utterance.clear()
                    voiced = quiet = 0
        finally:
            task.cancel()
