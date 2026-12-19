"""One autonomous conversation. Visitor audio never reaches an intent agent."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
import logging
import time
from typing import TYPE_CHECKING, Any
import uuid

from homeassistant.util import dt as dt_util

from .announce import async_announce, in_quiet_time
from .const import CONF_ANNOUNCE_QUIET_FROM, CONF_ANNOUNCE_QUIET_TO, DOMAIN
from .door_audio import DoorAudio, open_audio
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
from .privacy import redact_sensitive_text
from .transcription import Transcriber, pick_language

if TYPE_CHECKING:
    from homeassistant.components.assist_pipeline.pipeline import Pipeline
    from homeassistant.components.tts.entity import TextToSpeechEntity
    from homeassistant.core import HomeAssistant

    from .doorbell import DoorVisit

_LOGGER = logging.getLogger(__name__)


def get_pipeline(hass: HomeAssistant, pipeline_id: str) -> Pipeline:
    from homeassistant.components.assist_pipeline.pipeline import async_get_pipeline

    return async_get_pipeline(hass, pipeline_id)


def get_speaker(hass: HomeAssistant, entity: str) -> TextToSpeechEntity:
    from homeassistant.components.tts.const import DATA_COMPONENT

    speaker = hass.data[DATA_COMPONENT].get_entity(entity)
    if speaker is None:
        raise ValueError
    return speaker


class Dialog:
    pipeline: Pipeline

    def __init__(self, visit: DoorVisit) -> None:
        self.visit = visit
        self.hass = visit.hass
        self.settings = visit.profile.assistant
        self.session = uuid.uuid4().hex
        self.decision: asyncio.Future[bool] | None = None
        self.entries: list[dict[str, Any]] = []
        self.t: dict[str, str] = {}
        self.repetitions = Repetitions()
        self.english: dict[str, str] | None = None
        self.first = True
        self.carrier = ""
        self.pending: dict[str, asyncio.Task[None]] = {}
        self.started = time.time()
        self.step_number = 0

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
                "number": self.step_number,
                "timestamp": stamp or time.time(),
            },
        )

    def decide(self, session: str, answer: bool) -> None:
        if session != self.session or self.decision is None or self.decision.done():
            raise ValueError
        self.decision.set_result(answer)

    def notify(self, key: str) -> None:
        for target in dict.fromkeys(self.settings.get("targets", [])):
            self.pending[target] = self.hass.async_create_background_task(
                self.send(target, self.t[key], self.pending.get(target)),
                "door notification",
            )

    async def send(
        self, target: str, message: str, previous: asyncio.Task[None] | None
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
                    await self.hass.services.async_call(
                        "notify",
                        target.split(".", 1)[1],
                        {"message": message},
                        blocking=True,
                    )
                    return
                if not any(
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

    async def say(self, audio: DoorAudio, message: str) -> None:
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
        await audio.play(data, self.mark)
        self.ensure_active()
        self.record("bot", message)

    def record(self, role: str, text: str) -> None:
        if self.consent:
            self.entries.append(
                {"time": time.time(), "sender": self.t[role], "text": text}
            )

    async def hear(self, audio: DoorAudio, seconds: int) -> str:
        pcm, stamp = await audio.listen(seconds)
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
            answer = await self.hear(audio, step["seconds"])
            was_english = self.repetitions.english
            reason = self.repetitions.check(answer)
            if not reason:
                return answer
            if self.repetitions.english and not was_english:
                self.english = await vocabulary(self.hass, "en")
                self.event("language_en")
            if reason == "limit":
                self.event("repeat_limit")
                self.notify("needed")
                await self.say(audio, (self.english or self.t)["help"])
                return None
            self.event("repeat")

    async def converse(self, audio: DoorAudio, flow: Flow) -> bool:
        steps = {s["id"]: s for s in flow["steps"]}
        key = flow["start"]
        self.repetitions = Repetitions(
            english=self.pipeline.language.split("-")[0] == "en",
            enabled=flow.get("auto_repeat", True),
        )
        self.consent = False
        if self.settings.get("transcript") and self.visit.manager.save:
            reply = await self.ask(
                audio, {"id": "consent", "text": self.t["consent"], "seconds": 10}
            )
            if reply is None:
                return False
            self.consent = words(reply) in YES
            if reply:
                self.notify("answered")
                if words(reply) in ("stop", "stopp", "abbrechen", "cancel"):
                    return False
        while True:
            step = steps[key]
            if step.get("requires_delivery") and not self.allowed():
                key = step["blocked"]
                continue
            self.step_number += 1
            self.event(step["expect"])
            if step["expect"] == "end":
                await self.say(audio, prompt(step, self.english))
                return bool(step.get("decision"))
            self.repetitions.count = 0
            for attempt in range(2):
                answer = await self.ask(audio, step, bool(attempt))
                if answer is None:
                    return False
                dest, result = transition(step, answer, bool(attempt))
                if answer:
                    found = carriers(words(answer))
                    if found:
                        self.carrier = found[0] if len(found) == 1 else ""
                    if (
                        dest
                        and steps[dest].get("requires_delivery")
                        and not self.allowed()
                    ):
                        dest = steps[dest]["blocked"]
                    if dest == "help" or (not dest and step["timeout"] == "help"):
                        self.notify("needed")
                    elif dest == "liability":
                        self.notify("placement")
                    elif self.carrier or dest == "service":
                        self.notify("parcel")
                    else:
                        self.notify("recipient" if key == "whom" else "answered")
                    if result["reason"] == "stop":
                        return False
                if result["reason"] != "retry":
                    key = dest or result["target"]
                    break

    async def ask_inside(self) -> None:
        self.decision = self.hass.loop.create_future()
        self.notify("open")
        self.hass.bus.async_fire(
            f"{DOMAIN}_door_decision", {"session": self.session, "state": "requested"}
        )
        try:
            async with asyncio.timeout(15):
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

    async def run(self) -> None:
        self.event("K", self.started)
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
                async with open_audio(self.hass, self.settings) as audio:
                    self.ensure_active()
                    ask = await self.converse(audio, flow)
                await self.drain()
                self.ensure_active()
                if self.entries and self.visit.manager.save:
                    await self.visit.manager.save(
                        self.entries, set(), "", self.t["title"], set(), notify=False
                    )
                self.ensure_active()
                if ask:
                    await self.ask_inside()
                    await self.drain()
        except Exception as err:  # noqa: BLE001 - contain provider errors
            _LOGGER.warning(
                "Door dialog stopped (%s)", redact_sensitive_text(type(err).__name__)
            )
            self.event("failed")
        finally:
            for task in self.pending.values():
                task.cancel()
            await asyncio.gather(*self.pending.values(), return_exceptions=True)
            self.entries.clear()
            self.event("ended")
            self.visit.stop()
