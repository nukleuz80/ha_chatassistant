"""One autonomous conversation. Visitor audio never reaches an intent agent."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import astuple, dataclass
from io import BytesIO
import logging
import time
from typing import TYPE_CHECKING, Any
import uuid
import wave

from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .. import door_audio
from ..announce import async_announce, in_quiet_time
from ..call_media import save_media
from ..const import CONF_ANNOUNCE_QUIET_FROM, CONF_ANNOUNCE_QUIET_TO, DOMAIN
from ..door_audio import (
    DEFAULT,
    LIVESTREAM_START_S,
    RATE,
    DoorAudio,
    Eufy,
    Talkback,
    Turn,
)
from ..notify_channels import xplora_phone_registrations
from ..privacy import redact_sensitive_text
from ..speech import voice_options
from ..transcription import EngineChoice, Transcriber, pick_language
from .audio.registry import open_door_audio as open_audio
from .faces import recognized
from .flow import (
    YES,
    Flow,
    Repetitions,
    carriers,
    next_prompts,
    prompt,
    standard,
    transition,
    vocabulary,
    words,
)

if TYPE_CHECKING:
    from homeassistant.components.assist_pipeline.pipeline import Pipeline
    from homeassistant.components.tts.entity import TextToSpeechEntity
    from homeassistant.core import HomeAssistant

    from ..doorbell import DoorVisit

_LOGGER = logging.getLogger(__name__)
_TIMINGS = _LOGGER.getChild("timings")


REPLY_PREFIX = "CHATASSISTANT_REPLY_"
# Lock screens show about two lines; the full talk is in the transcript.
SPOKEN_MAX = 160
# What each door event says about the visit; anything else means a visitor
RESULTS = {"parcel": "parcel", "placement": "parcel", "voicemail": "message"}
# Visit phases in which a resident has taken the door over from the dialog
TAKEN_OVER = ("accepted", "intercom")
# How long the house may answer whether to open the door
QUESTION_S = 15
REPLIES = ("coming", "leave", "tomorrow", "takeover")


def get_pipeline(hass: HomeAssistant, pipeline_id: str | None) -> Pipeline:
    from homeassistant.components.assist_pipeline.pipeline import async_get_pipeline

    return async_get_pipeline(hass, pipeline_id)


def get_speaker(hass: HomeAssistant, entity: str) -> TextToSpeechEntity:
    from homeassistant.components.tts.const import DATA_COMPONENT

    speaker = hass.data[DATA_COMPONENT].get_entity(entity)
    if speaker is None:
        raise ValueError
    return speaker


def save_voice(hass: HomeAssistant, pcm: bytes) -> str:
    """Wrap the door transport's mono PCM in a WAV in the private media store."""
    buffer = BytesIO()
    with wave.open(buffer, "wb") as stream:
        stream.setparams((1, 2, RATE, 0, "NONE", ""))
        stream.writeframes(pcm)
    media = save_media(hass, buffer.getvalue(), "audio/wav", "voice")
    return f"/api/chatassistant/call_media/{media.media_id}"


@dataclass(frozen=True)
class PromptKey:
    text: str
    language: str
    voice: str | None
    engine: str
    variant: Talkback = DEFAULT


@dataclass
class Prepared:
    frames: list[bytes]
    tts_ready: float
    encoded: float


PREFETCH_BUDGET = 6
CACHE_SIZE = 16
type PromptCache = OrderedDict[PromptKey, list[bytes]]
_PROMPTS: HassKey[PromptCache] = HassKey(f"{DOMAIN}_door_prompts")


def prompt_cache(hass: HomeAssistant) -> PromptCache:
    """Share only encoded fixed prompts for the lifetime of the single entry."""
    cache = hass.data.get(_PROMPTS)
    if cache is not None:
        return cache
    cache = OrderedDict()
    if entries := hass.config_entries.async_loaded_entries(DOMAIN):
        hass.data[_PROMPTS] = cache

        def clear() -> None:
            hass.data.pop(_PROMPTS).clear()

        entries[0].async_on_unload(clear)
    return cache


class Dialog:
    pipeline: Pipeline

    def __init__(self, visit: DoorVisit) -> None:
        self.visit = visit
        self.hass = visit.hass
        self.settings = visit.profile.assistant
        self.session = uuid.uuid4().hex
        # The service session is public on the bus. Keep push IDs independent.
        self.visit_id = uuid.uuid4().hex
        self.decision: asyncio.Future[bool] | None = None
        self.entries: list[dict[str, Any]] = []
        self.t: dict[str, str] = {}
        self.repetitions = Repetitions()
        self.english: dict[str, str] | None = None
        self.stage = "setup"
        self.first = True
        self.carrier = ""
        self.pending: dict[str, asyncio.Task[None]] = {}
        self.started = time.time()
        self.ring = time.monotonic()
        self.stream_ready = 0.0
        self.turns: list[Turn] = []
        self.flow: Flow = {}
        self.preparing: dict[PromptKey, asyncio.Task[Prepared | None]] = {}
        self.cache = prompt_cache(self.hass)
        self.prefetch_lock = asyncio.Lock()
        self.remaining = PREFETCH_BUDGET
        self.prefetch_failed = False
        self.step_number = 0
        self.last_pcm = b""
        self.consent = False
        # The visitor declined that their words be kept beyond the call.
        self.refused = False
        self.conversation: asyncio.Task[bool] | None = None
        self.reply: str | None = None
        self.placement = False

    @property
    def presence(self) -> bool:
        entities = self.settings.get("presence", [])
        for entity in entities:
            state = self.hass.states.get(entity)
            if state and (
                state.state in ("home", "on")
                or (
                    entity.startswith("zone.")
                    and state.state.isdecimal()
                    and int(state.state) > 0
                )
            ):
                return True
        return not entities

    def ensure_active(self) -> None:
        """Ignore late provider results even if a provider swallowed cancellation."""
        task = asyncio.current_task()
        if self.visit.manager.dialog is not self or (task and task.cancelling()):
            raise asyncio.CancelledError

    def event(self, step: str, stamp: float | None = None) -> None:
        self.hass.bus.async_fire(
            f"{DOMAIN}_door_step",
            {
                "session": self.session,
                "step": step,
                "presence": self.presence,
                "number": self.step_number,
                "timestamp": stamp or time.time(),
            },
        )

    def decide(self, session: str, answer: bool) -> None:
        if session != self.session or self.decision is None or self.decision.done():
            raise ValueError
        self.decision.set_result(answer)

    def reply_text(self, key: str) -> str:
        language = (
            "en"
            if self.english is not None or self.pipeline.language.startswith("en")
            else "de"
        )
        configured = self.settings.get("replies", {}).get(language, [])
        index = REPLIES.index(key)
        if index < len(configured):
            return str(configured[index])
        return (self.english or self.t)[f"reply_{key}"]

    def can_leave(self) -> bool:
        """A valid sensor alone cannot skip the signature or liability steps."""
        return self.placement and self.allowed()

    def actions(self) -> list[dict[str, str]]:
        if not self.conversation or self.conversation.done() or self.reply:
            return []
        return [
            {
                "action": f"{REPLY_PREFIX}{self.visit_id}_{key}",
                "title": self.reply_text(key),
            }
            for key in REPLIES
            if key != "leave" or self.can_leave()
        ]

    def respond(self, session: str, key: str) -> None:
        """Claim this visit synchronously, before a second phone can answer."""
        task = self.conversation
        if (
            session != self.session
            or self.visit.manager.dialog is not self
            or task is None
            or task.done()
            or task.cancelling()
            or self.reply
            or key not in REPLIES
            or (key == "leave" and not self.can_leave())
        ):
            raise ValueError
        self.reply = key
        task.cancel()

    async def interactive(self, audio: DoorAudio, flow: Flow) -> bool:
        """Wait for talkback/listening cleanup before reusing the transport."""
        self.conversation = self.hass.async_create_background_task(
            self.converse(audio, flow), "door conversation audio", eager_start=False
        )
        try:
            return await self.conversation
        except asyncio.CancelledError:
            self.ensure_active()
            if not self.reply:
                raise
        finally:
            self.conversation = None
        if self.reply == "leave" and not self.can_leave():
            return False
        text = self.reply_text(self.reply)
        if self.reply != "takeover":
            await self.say(audio, text, role="phone")
        else:
            self.record("phone", text)
        self.event("phone_reply")
        return False

    def notify(
        self,
        key: str,
        *,
        transcript: str = "",
        path: str = "",
        spoken: str = "",
        quote: str = "",
    ) -> None:
        """Push a door event; quotes and names reach phones only."""
        self.visit.note(RESULTS.get(key, "visitor"))
        if spoken.strip() and not self.refused:
            text = " ".join(spoken.split())
            if len(text) > SPOKEN_MAX:
                text = text[: SPOKEN_MAX - 1].rstrip() + "…"
            quote = f"{self.t['guest']}: {text}"
        for target in dict.fromkeys(self.settings.get("targets", [])):
            if path and not target.startswith("notify.mobile_app_"):
                continue
            # Keep visitor text out of the Companion App command position.
            message = f"{self.t[key]}\n{transcript}" if path else self.t[key]
            self.pending[target] = self.hass.async_create_background_task(
                self.send(target, message, self.pending.get(target), path, quote),
                "door notification",
            )

    async def send_mobile(
        self, service: str, message: str, path: str, quote: str = ""
    ) -> None:
        """Keep transcripts and configurable button titles off the service bus."""
        actions = [] if path else self.actions()
        phones = xplora_phone_registrations(self.hass, [service])
        if not phones:
            if path:
                raise ValueError
            # A category-only legacy notify service has no verified recipient.
            await self.hass.services.async_call(
                "notify", service, {"message": message}, blocking=True
            )
            return
        if quote:
            # Second line only: the first line can be a Companion App command.
            message = f"{message}\n{quote}"
        notifier = self.hass.data["mobile_app"]["notify"]
        data: dict[str, Any] = {}
        if path:
            data = {
                "url": path,
                "clickAction": path,
                "attachment": {"url": path, "content-type": "wav"},
            }
        elif actions:
            phone = next(iter(phones.values()))
            android = str(phone.data.get("os_name")).lower() == "android"
            # Android displays at most three buttons per notification.
            if android and len(actions) > 3:
                await notifier.async_send_message(
                    message, target=list(phones), data={"actions": [actions.pop(1)]}
                )
            data["actions"] = actions
        await notifier.async_send_message(message, target=list(phones), data=data)

    async def send(
        self,
        target: str,
        message: str,
        previous: asyncio.Task[None] | None,
        path: str = "",
        quote: str = "",
    ) -> None:
        if previous:
            await previous
        opts = self.visit.manager.options
        if in_quiet_time(
            opts.get(CONF_ANNOUNCE_QUIET_FROM), opts.get(CONF_ANNOUNCE_QUIET_TO)
        ):
            return
        try:
            async with asyncio.timeout(5):
                if target.startswith("notify.mobile_app_"):
                    await self.send_mobile(
                        target.split(".", 1)[1], message, path, quote
                    )
                    return
                if not self.presence or not any(
                    s.state == "home" for s in self.hass.states.async_all("person")
                ):
                    return
                if target.startswith("echo:"):
                    if not await async_announce(
                        self.hass, [target[5:]], message, private_message=True
                    ):
                        raise ValueError
                elif target.startswith("media_player."):
                    await self.hass.services.async_call(
                        "tts",
                        "speak",
                        {
                            "entity_id": self.pipeline.tts_engine,
                            "media_player_entity_id": target,
                            "message": message,
                            "language": self.pipeline.tts_language,
                            "cache": False,
                        },
                        blocking=True,
                    )
        except Exception as err:  # noqa: BLE001 - isolate notification providers
            _LOGGER.warning(
                "Door notification failed (%s)",
                redact_sensitive_text(type(err).__name__),
            )
            self.event("delivery_failed")

    async def drain(self) -> None:
        await asyncio.gather(*self.pending.values())

    def mark(self) -> None:
        self.turns[-1].talkback_open = time.monotonic()
        self.event("B" if self.first else "F")
        self.first = False

    def prompt_key(self, message: str) -> PromptKey:
        p = self.pipeline
        if not p.tts_language or not p.tts_engine:
            raise ValueError
        language, voice = p.tts_language, p.tts_voice
        if self.english is not None:
            speaker = get_speaker(self.hass, p.tts_engine)
            tag = pick_language(list(speaker.supported_languages or []), ["en"])
            if tag:
                language, voice = tag, None
        return PromptKey(message, language, voice, p.tts_engine)

    async def synthesize(self, key: PromptKey) -> bytes:
        speaker = get_speaker(self.hass, key.engine)
        options = voice_options(speaker, key.voice)
        async with asyncio.timeout(10):
            _, data = await speaker.async_get_tts_audio(key.text, key.language, options)
        self.ensure_active()
        if not data:
            raise ValueError
        return data

    async def render(self, key: PromptKey) -> Prepared:
        data = await self.synthesize(key)
        ready = time.monotonic()
        frames = await door_audio.encode(self.hass, data, key.variant)
        return Prepared(frames, ready, time.monotonic())

    def remember(self, key: PromptKey, prepared: Prepared) -> None:
        self.cache[key] = prepared.frames
        if len(self.cache) > CACHE_SIZE:
            self.cache.popitem(last=False)

    async def prepare(self, key: PromptKey) -> Prepared | None:
        # Serialize speculative requests so the first failure stops the queue.
        async with self.prefetch_lock:
            if self.prefetch_failed:
                return None
            try:
                async with asyncio.timeout(10):
                    prepared = await self.render(key)
                    self.ensure_active()
                    self.remember(key, prepared)
                    return prepared
            except asyncio.CancelledError:
                # Discarded branches were removed before cancellation. A
                # provider cancelling its own task must also stop the queue.
                if key in self.preparing:
                    self.prefetch_failed = True
                raise
            except Exception:  # noqa: BLE001 - retry on demand, never log prompt data
                self.prefetch_failed = True
                _LOGGER.debug("Door prompt preparation failed")
                return None

    def prefetch(self, step: Flow | None) -> None:
        """Reserve a visit slot for each new request, even if later cancelled."""
        if self.prefetch_failed or not self.remaining:
            return
        try:
            if (
                step is None
                and self.settings.get("transcript")
                and self.visit.manager.save
            ):
                messages = [self.t["consent"]]
            else:
                messages = next_prompts(
                    self.flow,
                    step,
                    self.t,
                    self.english,
                    bool(self.settings.get("presence")),
                    self.presence,
                )
            for message in messages:
                key = self.prompt_key(message)
                if key in self.cache or key in self.preparing:
                    continue
                self.remaining -= 1
                self.preparing[key] = self.hass.async_create_background_task(
                    self.prepare(key), "door prompt", eager_start=False
                )
                if not self.remaining:
                    break
        except Exception:  # noqa: BLE001 - speculative lookup must never affect routing
            self.prefetch_failed = True
            _LOGGER.debug("Door prompt lookup failed")

    async def discard_prompts(self, keep: PromptKey | None = None) -> None:
        """Cancel unused work before the selected prompt needs the provider."""
        unused = []
        for key in list(self.preparing):
            if key != keep:
                task = self.preparing.pop(key)
                task.cancel()
                unused.append(task)
        if unused:
            await asyncio.gather(*unused, return_exceptions=True)

    async def fixed_prompt(self, key: PromptKey) -> Prepared:
        """Reuse only fixed dialog text, including on-demand fallback audio."""
        task = self.preparing.pop(key, None)
        try:
            prepared = await task if task else None
        except asyncio.CancelledError:
            # Retry a cancelled provider, never a cancelled conversation.
            self.ensure_active()
            self.prefetch_failed = True
            prepared = None
        if key in self.cache:
            self.cache.move_to_end(key)
            if prepared is None:
                # A previous visit's timestamps do not belong to this turn.
                now = time.monotonic()
                return Prepared(self.cache[key], now, now)
        if prepared is None:
            prepared = await self.render(key)
            self.ensure_active()
            self.remember(key, prepared)
        return prepared

    async def say(
        self, audio: DoorAudio, message: str, *, role: str = "bot", fixed: bool = False
    ) -> None:
        phase = "greeting" if self.first else "reply"
        self.stage = f"{phase}/tts"
        self.visit.show("busy")
        turn = Turn(self.ring, self.stream_ready)
        self.turns.append(turn)
        key = self.prompt_key(message)
        if isinstance(audio, Eufy):
            await self.discard_prompts(key if fixed else None)
            prepared = await self.fixed_prompt(key) if fixed else await self.render(key)
            turn.tts_ready, turn.encoded = prepared.tts_ready, prepared.encoded
        else:
            data = await self.synthesize(key)
            turn.tts_ready = time.monotonic()
        self.ensure_active()
        if role == "phone" and self.reply == "leave" and not self.can_leave():
            raise ValueError
        self.stage = f"{phase}/talkback"
        self.visit.show("play")
        if isinstance(audio, Eufy):
            await audio.play_frames(prepared.frames, self.mark, key.variant, turn)
        else:
            set_on_phase = getattr(audio, "set_on_phase", None)
            if callable(set_on_phase):
                set_on_phase(
                    lambda sub: setattr(self, "stage", f"{phase}/talkback/{sub}")
                )
            try:
                await audio.play(data, self.mark)
            finally:
                if callable(set_on_phase):
                    set_on_phase(None)
        self.stage = "dialog"
        self.ensure_active()
        self.record(role, message)

    def record(self, role: str, text: str) -> None:
        if self.consent:
            self.entries.append(
                {"time": time.time(), "sender": self.t[role], "text": text}
            )

    def recognizer(self) -> tuple[Transcriber, EngineChoice]:
        transcriber = Transcriber(self.hass)
        transcriber.engine_option = self.pipeline.stt_engine or ""
        choice = transcriber.resolve(self.pipeline.stt_language)
        if self.english is not None:
            tag = pick_language(list(choice.engine.supported_languages or []), ["en"])
            if tag:
                choice.language = tag
        return transcriber, choice

    async def stream_answer(
        self, audio: Eufy, seconds: int, recording: bool
    ) -> tuple[str, bytes]:
        """Do not let slow, early or failed recognition truncate the recording."""
        # Bounded by capture's sample limit. Never back-pressure the microphone.
        queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        complete = False

        async def chunks() -> AsyncIterator[bytes]:
            nonlocal complete
            while (chunk := await queue.get()) is not None:
                yield door_audio.pcm_frame(chunk)
            complete = True

        async def recognize() -> str:
            transcriber, choice = self.recognizer()
            return (await transcriber.async_transcribe_stream(choice, chunks())).strip()

        task: asyncio.Task[str] | None = None

        def feed(chunk: bytes) -> None:
            nonlocal task
            if task is None:
                task = self.hass.async_create_background_task(
                    recognize(), "door recognition", eager_start=False
                )
            queue.put_nowait(chunk)

        try:
            vad = await audio.capture(seconds, feed)
            self.ensure_active()
            if task is None:
                return "", b""
            self.stage = "transcription"
            self.turns[-1].speech_end = vad.monotonic_end
            self.event("E", vad.end)
            queue.put_nowait(None)
            # Quiet or clipped input needs whole-recording peak normalization.
            # An engine returning before EOF may have missed a qualification.
            if recording:
                self.last_pcm = await self.hass.async_add_executor_job(vad.normalized)
            if 0.1 <= vad.peak < 1:
                try:
                    async with asyncio.timeout(1):
                        answer = await task
                    if complete and answer:
                        return answer, b""
                except asyncio.CancelledError:
                    self.ensure_active()
                except Exception:  # noqa: BLE001 - retry from the complete recording
                    _LOGGER.debug("Door streaming recognition failed")
        finally:
            if task is not None:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        if recording:
            return "", self.last_pcm
        return "", await self.hass.async_add_executor_job(vad.normalized)

    async def hear(
        self, audio: DoorAudio, seconds: int, *, recording: bool = False
    ) -> str:
        self.stage = "listen"
        self.visit.show("listen")
        if recording:
            self.last_pcm = b""
        if not self.turns:
            self.turns.append(Turn(self.ring, self.stream_ready))
        turn = self.turns[-1]
        turn.listening = time.monotonic()
        answer = ""
        if isinstance(audio, Eufy):
            answer, pcm = await self.stream_answer(audio, seconds, recording)
        else:
            pcm, stamp = await audio.listen(seconds)
            self.ensure_active()
            if recording:
                self.last_pcm = pcm
            if pcm:
                turn.speech_end = time.monotonic()
                self.event("E", stamp)
        self.stage = "transcription"
        self.ensure_active()
        self.visit.show("busy")
        if pcm:

            async def chunks() -> AsyncIterator[bytes]:
                for offset in range(0, len(pcm), 1024):
                    yield pcm[offset : offset + 1024]

            transcriber, choice = self.recognizer()
            async with asyncio.timeout(5):
                answer = await transcriber.async_transcribe_stream(choice, chunks())
            self.ensure_active()
        if not pcm and not answer:
            return ""
        turn.transcript = time.monotonic()
        answer = answer.strip()[:500]
        if not recording:
            self.record("guest", answer)
            if answer:
                self.visit.note("visitor")
            self.visit.heard(answer)
        return answer

    def allowed(self) -> bool:
        if not self.settings.get("delivery"):
            return False
        sensor = self.hass.states.get(self.settings["delivery"])
        return bool(
            self.carrier
            and sensor
            and sensor.state.casefold() == self.carrier
            and dt_util.as_local(sensor.last_updated).date() == dt_util.now().date()
            and (dt_util.utcnow() - sensor.last_updated).total_seconds() <= 1800
        )

    async def ask(
        self, audio: DoorAudio, step: Flow, retry: bool = False
    ) -> str | None:
        """Repeat the active prompt without consuming a routing attempt."""
        while True:
            await self.say(audio, prompt(step, self.english, retry), fixed=True)
            if isinstance(audio, Eufy):
                self.prefetch(step)
            recording = step.get("expect") == "record"
            answer = await self.hear(audio, step["seconds"], recording=recording)
            was_english = self.repetitions.english
            reason = self.repetitions.check(answer)
            self.turns[-1].decision = time.monotonic()
            if not reason:
                return answer
            if self.repetitions.english and not was_english:
                self.english = await vocabulary(self.hass, "en")
                self.event("language_en")
            if reason == "limit":
                self.event("repeat_limit")
                if step.get("expect") == "message" or recording:
                    return None
                if not self.presence:
                    await self.leave_message(audio)
                else:
                    self.notify("needed")
                    await self.say(audio, (self.english or self.t)["help"], fixed=True)
                return None
            self.event("repeat")

    async def leave_message(self, audio: DoorAudio, step: Flow | None = None) -> None:
        """Only an explicit yes authorizes saving this one reply."""
        self.repetitions.count = 0
        offer = step or {
            "id": "message",
            "expect": "message",
            "text": self.t["message"],
        }
        answer = await self.ask(audio, {**offer, "seconds": 10})
        if words(answer or "") in YES:
            self.event("record")
            self.repetitions.count = 0
            text = await self.ask(
                audio,
                {
                    "id": "record",
                    "expect": "record",
                    "text": self.t["record"],
                    "seconds": 20,
                },
            )
            if text and words(text) not in ("stop", "stopp", "abbrechen", "cancel"):
                # Start storage immediately, without holding up the goodbye.
                saved = self.hass.async_create_background_task(
                    self.save_message(text), "door voicemail"
                )
                taken = False
                try:
                    await self.say(
                        audio, (self.english or self.t)["goodbye"], fixed=True
                    )
                except asyncio.CancelledError:
                    # A resident taking over still gets the message the visitor
                    # agreed to leave; an unload or the visit end drops it.
                    taken = self.visit.phase in TAKEN_OVER
                    if not taken:
                        saved.cancel()
                    raise
                finally:
                    # Finish an accepted message even if playback failed.
                    # Never let a storage error mask a phone takeover.
                    await asyncio.gather(saved, return_exceptions=True)
                    if taken:
                        # run() cancels pending notifications when it ends.
                        await asyncio.gather(
                            *self.pending.values(), return_exceptions=True
                        )
                saved.result()
                return
        await self.say(audio, (self.english or self.t)["goodbye"], fixed=True)

    async def save_message(self, text: str) -> None:
        # Storage can finish after the goodbye has already been recorded.
        position = len(self.entries)
        stamp = time.time()
        path = await self.hass.async_add_executor_job(
            save_voice, self.hass, self.last_pcm
        )
        if self.visit.manager.dialog is self or self.visit.phase not in TAKEN_OVER:
            self.ensure_active()
        self.entries.insert(
            position, {"time": stamp, "sender": self.t["voicemail"], "text": text}
        )
        self.notify("voicemail", transcript=text, path=path)
        self.event("message_saved")

    async def welcome(self, audio: DoorAudio, flow: Flow) -> bool | None:
        """Greet somebody the camera knows. None continues the usual dialog.

        A face can be held up as a photo. It therefore never opens the door and
        never clears a parcel drop-off. It only skips the questions.
        """
        names = recognized(self.hass, self.settings, self.started)
        if not names:
            return None
        texts = self.english or self.t
        self.event("known")
        self.notify("known", quote=f"{self.t['face']}: {', '.join(names)}")
        name = f" {texts['and']} ".join(names)
        home = self.presence
        greeting = texts["welcome" if home else "welcome_away"]
        await self.say(audio, greeting.replace("{name}", name))
        if home:
            return any(step.get("decision") for step in flow["steps"])
        await self.leave_message(
            audio, next((s for s in flow["steps"] if s["expect"] == "message"), None)
        )
        return False

    async def converse(self, audio: DoorAudio, flow: Flow) -> bool:
        steps = {s["id"]: s for s in flow["steps"]}
        key = flow["start"]
        self.repetitions = Repetitions(
            english=self.pipeline.language.split("-")[0] == "en",
            enabled=flow.get("auto_repeat", True),
        )
        if (known := await self.welcome(audio, flow)) is not None:
            return known
        if self.settings.get("transcript") and self.visit.manager.save:
            reply = await self.ask(
                audio, {"id": "consent", "text": self.t["consent"], "seconds": 10}
            )
            if reply is None:
                return False
            self.consent = words(reply) in YES
            self.refused = bool(reply) and not self.consent
            self.visit.transcript_consent = self.consent
            if reply:
                self.notify("answered")
                if words(reply) in ("stop", "stopp", "abbrechen", "cancel"):
                    return False
        while True:
            step = steps[key]
            if step.get("requires_delivery") and not self.allowed():
                key = step["blocked"]
                continue
            self.placement = bool(step.get("requires_delivery"))
            self.step_number += 1
            self.event(step["expect"])
            if step["expect"] == "presence":
                key = step["yes" if self.presence else "no"]
                continue
            if step["expect"] == "message":
                if self.settings.get("presence"):
                    await self.leave_message(audio, step)
                else:
                    await self.say(
                        audio, (self.english or self.t)["goodbye"], fixed=True
                    )
                return False
            if step["expect"] == "end":
                await self.say(audio, prompt(step, self.english), fixed=True)
                return bool(step.get("decision"))
            self.repetitions.count = 0
            for attempt in range(2):
                answer = await self.ask(audio, step, bool(attempt))
                if answer is None:
                    return False
                dest, result = transition(step, answer, bool(attempt))
                self.turns[-1].decision = time.monotonic()
                # The camera may need longer than the first question. A clear
                # request such as a parcel still takes precedence.
                if (
                    key == flow["start"]
                    and result["reason"] in ("next", "retry", "timeout")
                    and (known := await self.welcome(audio, flow)) is not None
                ):
                    return known
                if answer:
                    if carriers(words(answer)):
                        # A carrier is a parcel visit, even when help is needed.
                        self.visit.note("parcel")
                        found = carriers(words(answer), certain=True)
                        self.carrier = found[0] if len(found) == 1 else ""
                    if (
                        dest
                        and steps[dest].get("requires_delivery")
                        and not self.allowed()
                    ):
                        dest = steps[dest]["blocked"]
                    target = dest or step["timeout"]
                    if steps[target]["expect"] == "presence":
                        target = steps[target]["yes" if self.presence else "no"]
                    self.placement = bool(steps[target].get("requires_delivery"))
                    if target == "help":
                        event = "needed"
                    elif dest == "liability":
                        event = "placement"
                    elif self.carrier or dest == "service":
                        event = "parcel"
                    else:
                        event = "recipient" if key == "whom" else "answered"
                    self.notify(event, spoken=answer)
                    if result["reason"] == "stop":
                        return False
                if result["reason"] != "retry":
                    key = dest or result["target"]
                    break

    async def ask_inside(self) -> None:
        self.decision = self.hass.loop.create_future()
        self.notify("open")
        if on_question := self.visit.manager.on_question:
            on_question(self.visit.profile, QUESTION_S)
        self.hass.bus.async_fire(
            f"{DOMAIN}_door_decision", {"session": self.session, "state": "requested"}
        )
        try:
            async with asyncio.timeout(QUESTION_S):
                state = "yes" if await self.decision else "no"
        except TimeoutError:
            state = "expired"
        except asyncio.CancelledError:
            self.hass.bus.async_fire(
                f"{DOMAIN}_door_decision",
                {"session": self.session, "state": "cancelled"},
            )
            raise
        self.hass.bus.async_fire(
            f"{DOMAIN}_door_decision", {"session": self.session, "state": state}
        )

    @asynccontextmanager
    async def finish_step(self, step: str) -> AsyncIterator[None]:
        """Keep a slow delivery or save from failing the completed conversation."""
        self.ensure_active()
        self.stage = f"finish/{step}"
        try:
            async with asyncio.timeout(10):
                yield
        except TimeoutError:
            _LOGGER.warning("Door dialog timed out at %s (TimeoutError)", self.stage)
            self.event("delivery_failed" if step != "save" else "save_failed")
            # A timed-out gather cancels its tasks. Do not chain the next
            # notification to a cancelled predecessor.
            if step != "save":
                self.pending.clear()

    async def run(self) -> None:
        self.event("K", self.started)
        phase = "ended"
        try:
            async with asyncio.timeout(self.visit.profile.timeout_s):
                if not self.settings.get("pipeline"):
                    raise ValueError
                self.pipeline = get_pipeline(self.hass, self.settings["pipeline"])
                p = self.pipeline
                if not (
                    p.tts_engine and p.tts_language and p.stt_engine and p.stt_language
                ):
                    raise ValueError
                self.t = await vocabulary(self.hass, p.language)
                flow = standard(self.t)
                custom_flow = False
                if self.settings.get("flow") == "custom":
                    loaded_flow = await self.visit.manager.flows.access(
                        self.visit.profile.id, flow
                    )
                    custom_flow = bool(loaded_flow.get("custom"))
                    flow = loaded_flow["flow"]
                self.ensure_active()
                self.stage = "livestream"
                self.flow = flow
                self.prefetch(None)
                # Leave at least half a minute of the visit for the conversation.
                start_s = min(
                    LIVESTREAM_START_S, max(3, self.visit.profile.timeout_s - 30)
                )
                audio_settings = (
                    self.settings
                    if "camera_entity" in self.settings
                    or not self.visit.profile.camera_entity
                    else {
                        **self.settings,
                        "camera_entity": self.visit.profile.camera_entity,
                    }
                )
                async with open_audio(self.hass, audio_settings, start_s) as audio:
                    self.ensure_active()
                    self.stream_ready = time.monotonic()
                    if not isinstance(audio, Eufy):
                        await self.discard_prompts()
                    try:
                        ask = await self.interactive(audio, flow)
                    finally:
                        await self.discard_prompts()
            # The visitor conversation is over. Give delivery and the indoor
            # decision their own deadlines, even after a long conversation.
            async with self.finish_step("drain"):
                await self.drain()
            if self.entries and self.visit.manager.save:
                async with self.finish_step("save"):
                    await self.visit.manager.save(
                        self.entries, set(), "", self.t["title"], set(), notify=False
                    )
            if ask and (self.visit.profile.opener or custom_flow):
                self.ensure_active()
                self.stage = "finish/decision"
                await self.ask_inside()
                async with self.finish_step("notify"):
                    await self.drain()
        except Exception as err:  # noqa: BLE001 - contain provider errors
            _LOGGER.warning(
                "Door dialog stopped at %s (%s)",
                self.stage,
                redact_sensitive_text(type(err).__name__),
            )
            self.event("failed")
            # The station shows that the assistant could not take the door.
            phase = "failed"
        finally:
            await self.discard_prompts()
            if _TIMINGS.isEnabledFor(logging.DEBUG):
                _TIMINGS.debug("%s", [astuple(t) for t in self.turns])
            for task in self.pending.values():
                task.cancel()
            await asyncio.gather(*self.pending.values(), return_exceptions=True)
            self.entries.clear()
            self.last_pcm = b""
            self.event("ended")
            self.visit.stop(phase)
