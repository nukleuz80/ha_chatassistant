"""One autonomous conversation. Visitor audio never reaches an intent agent."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from io import BytesIO
import logging
import time
from typing import TYPE_CHECKING, Any
import uuid
import wave

from homeassistant.util import dt as dt_util

from .announce import async_announce, in_quiet_time
from .call_media import save_media
from .const import CONF_ANNOUNCE_QUIET_FROM, CONF_ANNOUNCE_QUIET_TO, DOMAIN
from .door_audio import LIVESTREAM_START_S, RATE, DoorAudio, open_audio
from .door_faces import recognized
from .door_flow import (
    YES,
    Flow,
    Repetitions,
    carriers,
    prompt,
    standard,
    transition,
    vocabulary,
    words,
)
from .notify_channels import xplora_phone_registrations
from .privacy import redact_sensitive_text
from .transcription import Transcriber, pick_language

if TYPE_CHECKING:
    from homeassistant.components.assist_pipeline.pipeline import Pipeline
    from homeassistant.components.tts.entity import TextToSpeechEntity
    from homeassistant.core import HomeAssistant

    from .doorbell import DoorVisit

_LOGGER = logging.getLogger(__name__)


REPLY_PREFIX = "CHATASSISTANT_REPLY_"
# Lock screens show about two lines; the full talk is in the transcript.
SPOKEN_MAX = 160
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
        self.step_number = 0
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
        self.event("B" if self.first else "F")
        self.first = False

    async def say(self, audio: DoorAudio, message: str, *, role: str = "bot") -> None:
        phase = "greeting" if self.first else "reply"
        self.stage = f"{phase}/tts"
        p = self.pipeline
        if not p.tts_language or not p.tts_engine:
            raise ValueError
        speaker = get_speaker(self.hass, p.tts_engine)
        options = {"voice": p.tts_voice} if p.tts_voice else {}
        language = p.tts_language
        if self.english is not None:
            tag = pick_language(list(speaker.supported_languages or []), ["en"])
            if tag:
                language, options = tag, {}
        async with asyncio.timeout(10):
            _, data = await speaker.async_get_tts_audio(message, language, options)
        if not data:
            raise ValueError
        self.ensure_active()
        if role == "phone" and self.reply == "leave" and not self.can_leave():
            raise ValueError
        self.stage = f"{phase}/talkback"
        await audio.play(data, self.mark)
        self.stage = "dialog"
        self.ensure_active()
        self.record(role, message)

    def record(self, role: str, text: str) -> None:
        if self.consent:
            self.entries.append(
                {"time": time.time(), "sender": self.t[role], "text": text}
            )

    async def hear(
        self, audio: DoorAudio, seconds: int, *, recording: bool = False
    ) -> str:
        self.stage = "listen"
        pcm, stamp = await audio.listen(seconds)
        self.stage = "transcription"
        if recording:
            self.last_pcm = pcm
        self.ensure_active()
        if not pcm:
            return ""
        self.event("E", stamp)

        async def chunks() -> AsyncIterator[bytes]:
            for offset in range(0, len(pcm), 1024):
                yield pcm[offset : offset + 1024]

        transcriber = Transcriber(self.hass)
        transcriber.engine_option = self.pipeline.stt_engine or ""
        choice = transcriber.resolve(self.pipeline.stt_language)
        if self.english is not None:
            tag = pick_language(list(choice.engine.supported_languages or []), ["en"])
            if tag:
                choice.language = tag
        async with asyncio.timeout(5):
            answer = (
                await transcriber.async_transcribe_stream(choice, chunks())
            ).strip()[:500]
        self.ensure_active()
        if not recording:
            self.record("guest", answer)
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
            await self.say(audio, prompt(step, self.english, retry))
            recording = step.get("expect") == "record"
            answer = await self.hear(audio, step["seconds"], recording=recording)
            was_english = self.repetitions.english
            reason = self.repetitions.check(answer)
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
                    await self.say(audio, (self.english or self.t)["help"])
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
                path = await self.hass.async_add_executor_job(
                    save_voice, self.hass, self.last_pcm
                )
                self.ensure_active()
                self.entries.append(
                    {"time": time.time(), "sender": self.t["voicemail"], "text": text}
                )
                self.notify("voicemail", transcript=text, path=path)
                self.event("message_saved")
        await self.say(audio, (self.english or self.t)["goodbye"])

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
                    await self.say(audio, (self.english or self.t)["goodbye"])
                return False
            if step["expect"] == "end":
                await self.say(audio, prompt(step, self.english))
                return bool(step.get("decision"))
            self.repetitions.count = 0
            for attempt in range(2):
                answer = await self.ask(audio, step, bool(attempt))
                if answer is None:
                    return False
                dest, result = transition(step, answer, bool(attempt))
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
                if self.settings.get("flow") == "custom":
                    flow = (
                        await self.visit.manager.flows.access(
                            self.visit.profile.id, flow
                        )
                    )["flow"]
                self.ensure_active()
                self.stage = "livestream"
                # Leave at least half a minute of the visit for the conversation.
                start_s = min(
                    LIVESTREAM_START_S, max(3, self.visit.profile.timeout_s - 30)
                )
                async with open_audio(self.hass, self.settings, start_s) as audio:
                    self.ensure_active()
                    ask = await self.interactive(audio, flow)
            # The visitor conversation is over. Give delivery and the indoor
            # decision their own deadlines, even after a long conversation.
            async with self.finish_step("drain"):
                await self.drain()
            if self.entries and self.visit.manager.save:
                async with self.finish_step("save"):
                    await self.visit.manager.save(
                        self.entries, set(), "", self.t["title"], set(), notify=False
                    )
            if ask:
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
            for task in self.pending.values():
                task.cancel()
            await asyncio.gather(*self.pending.values(), return_exceptions=True)
            self.entries.clear()
            self.event("ended")
            self.visit.stop(phase)
