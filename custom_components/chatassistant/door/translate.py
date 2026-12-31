"""Interpret between a visitor at a Eufy doorbell and one resident.

Only one side is processed at a time: the door never listens while it speaks,
otherwise it would translate itself. Sound and text stay in memory and are gone
with the visit. Nothing said here can open a door or start an automation; the
visitor's words are only ever shown.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncIterator
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .. import door_audio
from ..doorbell import ADAPTER_EUFY, DoorbellManager, DoorbellProfile, DoorVisit
from ..privacy import redact_sensitive_text
from ..runtime_data import get_runtime_data
from ..speech import voice_options
from ..transcription import EngineChoice, Transcriber, TranscriptionError, pick_language
from ..translation import NAMES, TranslationError, Translator, normalize_language
from . import dialog as door_dialog
from .phrases import AGAIN, CHOICES, NOTICE, PHRASES

if TYPE_CHECKING:
    from homeassistant.components.assist_pipeline.pipeline import Pipeline
    from homeassistant.components.tts.entity import TextToSpeechEntity

_LOGGER = logging.getLogger(__name__)

LISTEN_S = 20
# Three quiet windows in a row: stop holding the camera's microphone open.
QUIET_LIMIT = 3
VISIT_S = 300
MAX_TEXT = 300
MAX_LINES = 40
MAX_WAITING = 3
# 15 seconds of 16 kHz mono PCM
MAX_PCM = 15 * door_audio.RATE * 2


def _translator(hass: HomeAssistant) -> Translator | None:
    runtime = get_runtime_data(hass)
    translator = runtime.translator if runtime else None
    return translator if translator and translator.enabled else None


def _home(hass: HomeAssistant) -> str:
    """Language the resident reads."""
    if translator := _translator(hass):
        return translator.language
    return normalize_language(hass.config.language) or "en"


def _recognizer(
    hass: HomeAssistant, pipeline: Pipeline, language: str
) -> tuple[Transcriber, EngineChoice] | None:
    """Speech recognition for exactly this language, never a similar one."""
    transcriber = Transcriber(hass)
    transcriber.engine_option = pipeline.stt_engine or ""
    try:
        choice = transcriber.resolve(language)
    except TranscriptionError:
        return None
    tag = pick_language(list(choice.engine.supported_languages or []), [language])
    if tag is None:
        return None
    choice.language = tag
    return transcriber, choice


def _voice(
    hass: HomeAssistant, pipeline: Pipeline
) -> tuple[TextToSpeechEntity, list[str]]:
    if not pipeline.tts_engine:
        raise ValueError
    speaker = door_dialog.get_speaker(hass, pipeline.tts_engine)
    return speaker, list(speaker.supported_languages or [])


def languages(hass: HomeAssistant, profile: DoorbellProfile) -> list[dict[str, Any]]:
    """Languages this door can speak, and whether it also understands them."""
    settings = profile.assistant
    if profile.adapter != ADAPTER_EUFY or not all(
        settings.get(key) for key in ("translate", "url", "serial", "pipeline")
    ):
        return []
    try:
        pipeline = door_dialog.get_pipeline(hass, settings["pipeline"])
        _, spoken = _voice(hass, pipeline)
    except Exception as err:  # noqa: BLE001 - a removed pipeline only hides the button
        _LOGGER.debug(
            "Door translation unavailable (%s)",
            redact_sensitive_text(type(err).__name__),
        )
        return []
    translator = _translator(hass)
    home = _home(hass)
    codes = [*PHRASES, *(NAMES if translator else ())]
    return [
        {
            "code": code,
            "hear": translator is not None
            and _recognizer(hass, pipeline, code) is not None,
        }
        for code in dict.fromkeys(codes)
        if code != home and pick_language(spoken, [code])
    ]


def offer(hass: HomeAssistant, profile: DoorbellProfile) -> dict[str, Any] | None:
    """Everything the card needs to show the button, or nothing."""
    if not (choices := languages(hass, profile)):
        return None
    pipeline = door_dialog.get_pipeline(hass, profile.assistant["pipeline"])
    home = _home(hass)
    own = PHRASES.get(home, PHRASES["en"])
    free = _translator(hass) is not None
    return {
        "languages": choices,
        "home": home,
        "phrases": [{"key": key, "text": own[key]} for key in CHOICES],
        "text": free,
        "voice": free and _recognizer(hass, pipeline, home) is not None,
    }


class Interpreter(DoorVisit):
    """One resident, one visitor, one direction at a time."""

    pipeline: Pipeline

    def __init__(
        self,
        manager: DoorbellManager,
        profile: DoorbellProfile,
        event_id: str,
        language: str,
    ) -> None:
        super().__init__(manager, profile, event_id)
        self.auto.cancel()
        self.deadline.cancel()
        self.deadline = self.hass.loop.call_later(VISIT_S, self.stop)
        self.phase = "connecting"
        # Only the commands of door_translate reach this visit.
        self.targets = ["-"]
        self.language = language
        self.home = _home(self.hass)
        self.talk: list[dict[str, str]] = []
        self.waiting: deque[tuple[str, str | bytes]] = deque()
        self.wake = asyncio.Event()
        self.quiet = 0
        self.asked_again = False

    # ---- state for the card --------------------------------------------------

    @property
    def hears(self) -> bool:
        return (
            _translator(self.hass) is not None
            and _recognizer(self.hass, self.pipeline, self.language) is not None
        )

    def publish(self, audio: bytes | None = None) -> None:
        data = {
            "event_id": self.event_id,
            "phase": self.phase,
            "language": self.language,
            "lines": [dict(line) for line in self.talk],
        }
        for send in list(self.watchers.values()):
            send(data)

    def stop(self, phase: str = "ended") -> None:
        super().stop(phase)
        self.talk.clear()
        self.waiting.clear()

    def enter(self, phase: str) -> None:
        self.ensure_active()
        self.phase = phase
        self.publish()

    def ensure_active(self) -> None:
        """Ignore late provider results even if a provider swallowed cancellation."""
        task = asyncio.current_task()
        if self.manager.visit is not self or (task and task.cancelling()):
            raise asyncio.CancelledError

    def add(self, who: str, text: str, other: str, state: str) -> dict[str, str]:
        line = {"who": who, "text": text, "other": other, "state": state}
        self.talk.append(line)
        del self.talk[:-MAX_LINES]
        return line

    # ---- commands of the resident --------------------------------------------

    @callback
    def order(self, kind: str, value: str | bytes = "") -> bool:
        """Queue something to say. It interrupts listening, never speaking."""
        if len(self.waiting) >= MAX_WAITING:
            return False
        if kind == "phrase" and value not in CHOICES:
            return False
        if kind == "language":
            if value not in {
                item["code"] for item in languages(self.hass, self.profile)
            }:
                return False
            self.waiting.clear()
        self.waiting.append((kind, value))
        self.quiet = 0
        self.wake.set()
        return True

    # ---- conversation --------------------------------------------------------

    async def converse(self, previous: asyncio.Task[None] | None) -> None:
        settings = self.profile.assistant
        try:
            if previous:
                # The autonomous dialog owns the device until its cleanup finishes.
                await asyncio.shield(asyncio.gather(previous, return_exceptions=True))
            self.ensure_active()
            self.pipeline = door_dialog.get_pipeline(self.hass, settings["pipeline"])
            async with door_audio.open_audio(self.hass, settings) as audio:
                await self.greet(audio)
                while True:
                    self.wake.clear()
                    if self.waiting:
                        await self.deliver(audio, *self.waiting.popleft())
                    elif self.quiet < QUIET_LIMIT and self.hears:
                        await self.listen(audio)
                    else:
                        self.enter("paused")
                        await self.wake.wait()
        except Exception as err:  # noqa: BLE001 - contain provider and device errors
            _LOGGER.warning(
                "Door translation stopped (%s)",
                redact_sensitive_text(type(err).__name__),
            )
            self.stop("failed")
        finally:
            self.stop()

    async def greet(self, audio: door_audio.DoorAudio) -> None:
        """The notice comes first: without it the door does not listen."""
        if self.hears:
            await self.say(audio, await self.speech(await self.phrase(NOTICE)))

    async def phrase(self, key: str) -> str:
        if own := PHRASES.get(self.language):
            return own[key]
        return await self.translate(PHRASES["en"][key], self.language, keep=True)

    async def translate(self, text: str, target: str, *, keep: bool = False) -> str:
        translator = _translator(self.hass)
        if translator is None:
            raise TranslationError("not_configured")
        async with asyncio.timeout(15):
            result = await translator.async_translate(text, target, keep=keep)
        self.ensure_active()
        return result["text"]

    async def speech(self, text: str) -> bytes:
        speaker, spoken = _voice(self.hass, self.pipeline)
        tag = pick_language(spoken, [self.language])
        if tag is None:
            raise ValueError
        async with asyncio.timeout(10):
            _, data = await speaker.async_get_tts_audio(
                text, tag, voice_options(speaker)
            )
        self.ensure_active()
        if not data:
            raise ValueError
        return data

    async def say(self, audio: door_audio.DoorAudio, speech: bytes) -> None:
        self.enter("speaking")
        await audio.play(speech, lambda: None)
        self.ensure_active()

    async def recognize(self, pcm: bytes, language: str) -> str:
        found = _recognizer(self.hass, self.pipeline, language)
        if found is None:
            raise ValueError
        transcriber, choice = found

        async def chunks() -> AsyncIterator[bytes]:
            for offset in range(0, len(pcm), 1024):
                yield pcm[offset : offset + 1024]

        async with asyncio.timeout(10):
            text = await transcriber.async_transcribe_stream(choice, chunks())
        self.ensure_active()
        return text.strip()[:MAX_TEXT]

    async def listen(self, audio: door_audio.DoorAudio) -> None:
        self.enter("listening")
        hearing = asyncio.ensure_future(audio.listen(LISTEN_S))
        waking = asyncio.ensure_future(self.wake.wait())
        try:
            await asyncio.wait((hearing, waking), return_when=asyncio.FIRST_COMPLETED)
            if not hearing.done():
                return
            pcm, _ = hearing.result()
        finally:
            # The decoder must be closed before the door may speak.
            for task in (hearing, waking):
                task.cancel()
            await asyncio.gather(hearing, waking, return_exceptions=True)
        if not pcm:
            self.quiet += 1
            return
        self.enter("translating")
        try:
            original = await self.recognize(pcm, self.language)
        except (TranscriptionError, TimeoutError, ValueError):
            original = ""
        if not original:
            self.quiet += 1
            if not self.asked_again and not self.waiting:
                self.asked_again = True
                await self.say(audio, await self.speech(await self.phrase(AGAIN)))
            return
        self.quiet = 0
        self.asked_again = False
        try:
            text, state = await self.translate(original, self.home), "done"
        except (TranslationError, TimeoutError):
            text, state = "", "untranslated"
        self.add("guest", text, original, state)
        self.publish()

    async def deliver(
        self, audio: door_audio.DoorAudio, kind: str, value: str | bytes
    ) -> None:
        if kind == "listen":
            return
        if kind == "language":
            self.language = str(value)
            await self.greet(audio)
            return
        line = self.add("home", "", "", "translating")
        try:
            if isinstance(value, bytes):
                self.enter("translating")
                line["text"] = await self.recognize(value, self.home)
                if not line["text"]:
                    line["state"] = "unheard"
                    self.publish()
                    return
            elif kind == "phrase":
                line["text"] = PHRASES.get(self.home, PHRASES["en"])[value]
            else:
                line["text"] = value
            self.enter("translating")
            line["other"] = (
                await self.phrase(str(value))
                if kind == "phrase"
                else await self.translate(line["text"], self.language)
            )
            speech = await self.speech(line["other"])
        except (HomeAssistantError, TranscriptionError, TimeoutError, ValueError):
            # The visitor heard nothing; the resident can simply try again.
            line["state"] = "failed"
            self.publish()
            return
        line["state"] = "speaking"
        await self.say(audio, speech)
        line["state"] = "spoken"
        self.publish()
