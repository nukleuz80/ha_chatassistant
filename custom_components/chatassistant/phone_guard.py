"""Phone doorman: an announced assistant takes landline calls nobody answers.

The app's dialplan rings as usual and hands over only what is still unanswered,
so it can never interrupt a conversation. The caller hears first that this is an
assistant and what happens to the words. Nothing is processed before the tone,
sound is never stored, and only a short summary is kept.
"""

from __future__ import annotations

import array
import asyncio
from collections.abc import AsyncIterator, Mapping
import contextlib
from dataclasses import dataclass
from functools import lru_cache
import json
import logging
import math
import socket
import time
from typing import TYPE_CHECKING, Any
import unicodedata

import audioop

from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.helpers.translation import async_get_translations

from .assist_media import _frames, _send, local_pipeline, open_media
from .const import DEFAULT_PHONE_GUARD_DELAY, DOMAIN
from .texts import home_text
from .transcription import Transcriber, _ffmpeg_binary
from .transcripts import (
    _private_analysis_logs,
    async_analyze_transcript,
    get_transcript_agent,
    transcript_agent_supported,
)

if TYPE_CHECKING:
    from homeassistant.components.assist_pipeline import Pipeline

    from .session_manager import SessionManager
    from .telephony import PhoneCall, PhoneManager

_LOGGER = logging.getLogger(__name__)

LOOPBACK = "127.0.0.1"
# The sentences exist in these languages only
LANGUAGES = ("de", "en")
MAX_PER_DAY = 20
# The unload waits no longer than this for a speech provider
STOP_S = 5
CALL_S = 135  # the dialplan ends the call after 150 s
SILENT_S = 8  # nobody says anything
PAUSE_S = 1.8  # end of what somebody says
SPEAK_S = 45
LOUD = 450
BYTES_PER_S = 16000  # 8 kHz, 16 bit
FRAME = 320
HANGUP = b"\x00\x00\x00"


def get_pipeline(hass: HomeAssistant, pipeline_id: str) -> Pipeline | None:
    """The chosen assistant if it can hear, speak and sum up, else None."""
    if not pipeline_id or "assist_pipeline" not in hass.config.components:
        return None
    from homeassistant.components.assist_pipeline.pipeline import async_get_pipelines

    pipeline = next((p for p in async_get_pipelines(hass) if p.id == pipeline_id), None)
    if (
        pipeline is None
        or not pipeline.stt_engine
        or not pipeline.tts_engine
        or (pipeline.tts_language or "")[:2].lower() not in LANGUAGES
        or not transcript_agent_supported(
            get_transcript_agent(hass, pipeline.conversation_engine)
        )
    ):
        return None
    return pipeline


async def telephone_audio(hass: HomeAssistant, data: bytes) -> bytes:
    """Any audio format to 8 kHz mono."""
    process = await asyncio.create_subprocess_exec(
        _ffmpeg_binary(hass),
        *("-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", "8000"),
        *("-f", "s16le", "pipe:1"),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(15):
            pcm, _ = await process.communicate(data)
    finally:
        if process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await process.wait()
    if process.returncode or not pcm:
        raise ValueError
    return pcm


@lru_cache
def tone() -> bytes:
    """The short sound after which the caller speaks."""
    count = 2000
    return array.array(
        "h",
        (
            int(6000 * min(1, i / 80, (count - i) / 80) * math.sin(math.tau * i / 8))
            for i in range(count)
        ),
    ).tobytes()


@dataclass(slots=True)
class Summary:
    """What the model made of the caller's words."""

    sales: bool = False
    name: str = ""
    reason: str = ""


def _clean(value: object, limit: int) -> str:
    """One line of plain text for a push and the call log."""
    text = "".join(
        " " if unicodedata.category(c)[0] in "CZ" else c for c in str(value or "")
    )
    return " ".join(text.split())[:limit]


def parse_summary(answer: str) -> Summary:
    """Read the model's JSON. Anything else raises ValueError."""
    data = json.loads(answer[answer.find("{") : answer.rfind("}") + 1])
    if not isinstance(data, dict):
        raise ValueError  # noqa: TRY004 - one error for every unusable answer
    # Only a clear "true" ends a call as advertising
    return Summary(
        data.get("kind") == "sales" and data.get("sure") is True,
        _clean(data.get("name"), 60),
        _clean(data.get("reason"), 200),
    )


class Line:
    """The caller's sound. Reads all the time to notice a hangup."""

    def __init__(self, peer: socket.socket) -> None:
        self._peer = peer
        self._heard: asyncio.Queue[bytes] | None = None
        self.gone = asyncio.Event()

    async def pump(self) -> None:
        """Drop everything the caller says while nobody listens."""
        with contextlib.suppress(EOFError, OSError):
            async for frame in _frames(self._peer):
                if self._heard is not None:
                    self._heard.put_nowait(frame)
        self.gone.set()

    async def play(self, pcm: bytes) -> None:
        """Speak in real time."""
        loop = asyncio.get_running_loop()
        due = loop.time()
        for offset in range(0, len(pcm), FRAME):
            if self.gone.is_set():
                return
            try:
                await _send(self._peer, pcm[offset : offset + FRAME])
            except OSError:
                self.gone.set()
                return
            due += FRAME / BYTES_PER_S
            await asyncio.sleep(max(0, due - loop.time()))

    async def hear(self) -> bytes:
        """What the caller says until a pause or the hangup."""
        loop = asyncio.get_running_loop()
        queue = self._heard = asyncio.Queue()
        start = last_loud = loop.time()
        spoken = bytearray()
        loud = 0
        try:
            while not (self.gone.is_set() and queue.empty()):
                now = loop.time()
                if now - start > SPEAK_S or now - last_loud > (
                    PAUSE_S if loud else SILENT_S
                ):
                    break
                try:
                    async with asyncio.timeout(0.2):
                        frame = await queue.get()
                except TimeoutError:
                    continue
                if audioop.rms(frame, 2) >= LOUD:
                    loud += len(frame)
                    last_loud = now
                elif not loud:
                    # Keep half a second before the first word
                    del spoken[: max(0, len(spoken) - BYTES_PER_S // 2)]
                spoken.extend(frame)
        finally:
            self._heard = None
        # A click in the line is no message
        return bytes(spoken) if loud >= BYTES_PER_S // 5 else b""

    async def hang_up(self) -> None:
        """Tell the dialplan that the assistant is done."""
        with contextlib.suppress(OSError):
            await asyncio.get_running_loop().sock_sendall(self._peer, HANGUP)


class PhoneGuard:
    """Off by default. Owns a call from the handover until it is in the log."""

    def __init__(
        self, hass: HomeAssistant, manager: SessionManager, phone: PhoneManager
    ) -> None:
        """Wait for configure()."""
        self._hass = hass
        self._manager = manager
        self._phone = phone
        self._enabled = False
        self._pipeline = ""
        self._delay = DEFAULT_PHONE_GUARD_DELAY
        self._task: asyncio.Task[None] | None = None
        self._ready: dict[str, asyncio.Task[bytes]] = {}
        self._sounds: dict[tuple[str, ...], bytes] = {}
        self._taken: list[float] = []
        # The running conversation, and words not summed up yet
        self._call: PhoneCall | None = None
        self._said = ""

    @callback
    def configure(self, settings: Mapping[str, Any]) -> None:
        """Apply the options."""
        self._enabled = bool(settings.get("enabled"))
        self._pipeline = str(settings.get("pipeline") or "")
        self._delay = int(settings.get("delay") or DEFAULT_PHONE_GUARD_DELAY)
        if self._phone.connected:
            self._hass.async_create_task(self.async_announce())

    @property
    def active(self) -> bool:
        """The sound only travels inside this computer."""
        return self._enabled and self._phone.host == LOOPBACK

    @callback
    def cancel(self) -> None:
        """The phone app is gone or the entry unloads."""
        call, self._call = self._call, None
        if call is not None:
            # The phone module logs the call right after this
            call.summary = (
                _clean(self._said, 200)
                or call.summary
                or home_text(self._hass, "phone_guard_silent")
            )
            self._said = ""
            if not call.sales:
                self._manager.push.phone_guard(call)
        for task in [self._task, *self._ready.values()]:
            if task is not None:
                task.cancel()

    async def async_stop(self) -> None:
        """Wait for the cancelled tasks, but never for a provider that hangs."""
        if tasks := [task for task in [self._task, *self._ready.values()] if task]:
            await asyncio.wait(tasks, timeout=STOP_S)
        self._ready.clear()

    async def async_announce(self) -> None:
        """Tell the dialplan whether it has to ask at all."""
        if self._phone.host != LOOPBACK:
            return
        with contextlib.suppress(ConnectionError, TimeoutError):
            await self._phone.async_action(
                {
                    "Action": "DBPut",
                    "Family": "ca",
                    "Key": "guard",
                    "Val": "1" if self.active else "0",
                }
            )

    # ------------------------------------------------------------ handover
    async def _set(self, call: PhoneCall, name: str, value: str) -> None:
        with contextlib.suppress(ConnectionError, TimeoutError):
            await self._phone.async_action(
                {
                    "Action": "Setvar",
                    "Channel": call.channel,
                    "Variable": name,
                    "Value": value,
                }
            )

    @callback
    def incoming(self, call: PhoneCall, known: bool) -> None:
        """Decide right away whether this call may be taken later."""
        if not self.active:
            return
        self._taken = [t for t in self._taken if t > time.time() - 86400]
        pipeline = get_pipeline(self._hass, self._pipeline)
        wanted = not known and pipeline is not None and len(self._taken) < MAX_PER_DAY
        self._hass.async_create_task(
            self._set(call, "CA_GUARD", str(self._delay) if wanted else "0")
        )
        if wanted and pipeline is not None:
            # Speak without a pause later, and do not take over if this fails
            self._ready[call.key] = self._hass.async_create_background_task(
                self._announcement(pipeline), name="chatassistant_phone_guard_voice"
            )

    @callback
    def take(self, call: PhoneCall, event: Mapping[str, str]) -> None:
        """Nobody answered in time."""
        ready = self._ready.pop(call.key, None)
        if (
            ready is None
            or not self.active
            or call.guarded
            or call.answered is not None
            or call.direction != "in"
            or event.get("Context") != "ca-guard"
            or event.get("Channel") != call.channel
            or (self._task is not None and not self._task.done())
        ):
            if ready is not None:
                self._drop(ready)
            self._hass.async_create_task(self._set(call, "CA_MEDIA", "-"))
            return
        self._task = self._hass.async_create_background_task(
            self._run(call, ready), name="chatassistant_phone_guard"
        )

    @callback
    def forget(self, call: PhoneCall) -> None:
        """The call ended before the handover."""
        if task := self._ready.pop(call.key, None):
            self._drop(task)

    @staticmethod
    def _drop(task: asyncio.Task[bytes]) -> None:
        """Forget an announcement. A failed one must not end up in the log."""
        task.cancel()
        if task.done() and not task.cancelled():
            task.exception()

    async def _run(self, call: PhoneCall, ready: asyncio.Task[bytes]) -> None:
        pipeline = get_pipeline(self._hass, self._pipeline)
        try:
            async with asyncio.timeout(6):
                announcement = await ready
            if pipeline is None or call.key not in self._phone.calls:
                raise ValueError
        except Exception:  # noqa: BLE001 - speech providers; the call rings on
            _LOGGER.warning("Phone doorman: no voice available, the call rings on")
            await self._set(call, "CA_MEDIA", "-")
            return
        call.guarded = True
        self._call, self._said = call, ""
        self._taken.append(time.time())
        self._manager.push.phone_done(call)
        self._phone.fire_assistant(call)
        done = False
        try:
            with _private_analysis_logs():
                try:
                    async with asyncio.timeout(CALL_S):
                        await self._answer(call, pipeline, announcement)
                except (TimeoutError, EOFError, OSError):
                    pass
                except Exception as err:  # noqa: BLE001 - may contain private text
                    call.summary = call.summary or home_text(
                        self._hass, "phone_guard_failed"
                    )
                    _LOGGER.debug("Phone doorman stopped: %s", type(err).__name__)
            if self._call is not call:
                return  # cancel() already reported it, a provider was just slow
            if not call.gone.is_set():
                with contextlib.suppress(ConnectionError, TimeoutError):
                    await self._phone.async_action(
                        {"Action": "Hangup", "Channel": call.channel}
                    )
            call.summary = call.summary or home_text(self._hass, "phone_guard_silent")
            self._call, self._said = None, ""
            done = True
        finally:
            # Without the manager connection the phone module closes the call
            if done or call.gone.is_set():
                self._phone.finish_guarded(call)
        if not call.sales:
            self._manager.push.phone_guard(call)

    # -------------------------------------------------------- conversation
    async def _answer(
        self, call: PhoneCall, pipeline: Pipeline, announcement: bytes
    ) -> None:
        peer = await open_media(call.channel, self._phone.async_action)
        if peer is None:
            return
        with peer:
            line = Line(peer)
            pump = asyncio.create_task(line.pump())
            try:
                await self._talk(call, pipeline, line, announcement)
                await line.hang_up()
            finally:
                pump.cancel()
                await asyncio.gather(pump, return_exceptions=True)

    async def _talk(
        self, call: PhoneCall, pipeline: Pipeline, line: Line, announcement: bytes
    ) -> None:
        texts = await self._texts(pipeline)

        async def say(key: str) -> None:
            if not line.gone.is_set():
                await line.play(await self._voice(pipeline, texts[key]))

        async def listen() -> bytes:
            await line.play(tone())
            return await line.hear()

        await line.play(announcement)
        speech = await listen()
        if not speech and not line.gone.is_set():
            await say("again")
            speech = await listen()
        if not speech:
            await say("bye")
            return
        # Even if everything below fails, somebody left a message.
        unclear = call.summary = home_text(self._hass, "phone_guard_failed")
        said = ""

        async def sum_up(pcm: bytes) -> Summary:
            """Keep the best result so far, and stay polite if a service fails."""
            nonlocal said
            try:
                said = f"{said}\n{await self._understand(pipeline, pcm)}".strip()
                if call.summary == unclear:
                    self._said = said
                result = await self._sum_up(pipeline, texts["prompt"], said)
            except Exception as err:  # noqa: BLE001 - may contain private text
                _LOGGER.warning(
                    "Phone doorman: no summary possible (%s)", type(err).__name__
                )
                return Summary()
            call.sales = result.sales
            text = ": ".join(filter(None, (result.name, result.reason)))
            if text or result.sales:
                label = home_text(self._hass, "phone_guard_sales")
                call.summary = (
                    " · ".join(filter(None, (label, text))) if result.sales else text
                )
                self._said = ""
            return result

        result = await sum_up(speech)
        incomplete = not (call.sales or (result.name and result.reason))
        if incomplete and said and not line.gone.is_set():
            await say("more")
            if speech := await listen():
                await sum_up(speech)
        await say("sales" if call.sales else "bye")

    async def _understand(self, pipeline: Pipeline, pcm: bytes) -> str:
        transcriber = Transcriber(self._hass)
        transcriber.engine_option = pipeline.stt_engine or ""
        choice = transcriber.resolve(pipeline.stt_language)
        wide = audioop.ratecv(pcm, 2, 1, 8000, 16000, None)[0]

        async def chunks() -> AsyncIterator[bytes]:
            for offset in range(0, len(wide), 3200):
                yield wide[offset : offset + 3200]

        async with asyncio.timeout(20):
            return (await transcriber.async_transcribe_stream(choice, chunks()))[:2000]

    async def _sum_up(self, pipeline: Pipeline, prompt: str, said: str) -> Summary:
        """The caller's words are data. The agent has no tools and no memory."""
        if not said.strip():
            return Summary()
        async with asyncio.timeout(20):
            answer = await async_analyze_transcript(
                self._hass,
                pipeline.conversation_engine,
                said,
                Context(),
                require_answer=True,
                extra_system_prompt=prompt,
            )
        return parse_summary(answer)

    # --------------------------------------------------------------- voice
    async def _texts(self, pipeline: Pipeline) -> dict[str, str]:
        language = (pipeline.tts_language or "en")[:2].lower()
        found = await async_get_translations(self._hass, language, "common", [DOMAIN])
        return {
            key: found[f"component.{DOMAIN}.common.phone_guard_say_{key}"]
            for key in ("notice", "online", "start", "again", "more", "bye", "sales")
        } | {"prompt": found[f"component.{DOMAIN}.common.phone_guard_prompt"]}

    async def _announcement(self, pipeline: Pipeline) -> bytes:
        texts = await self._texts(pipeline)
        parts = [texts["notice"]]
        if not local_pipeline(self._hass, pipeline):
            parts.append(texts["online"])
        parts.append(texts["start"])
        with _private_analysis_logs():
            return await self._voice(pipeline, " ".join(parts))

    async def _voice(self, pipeline: Pipeline, message: str) -> bytes:
        """Fixed sentences only, so every one is made once."""
        key = (
            pipeline.tts_engine or "",
            pipeline.tts_language or "",
            pipeline.tts_voice or "",
            message,
        )
        if (pcm := self._sounds.get(key)) is None:
            from homeassistant.components.tts.const import DATA_COMPONENT

            speaker = self._hass.data[DATA_COMPONENT].get_entity(key[0])
            if speaker is None:
                raise ValueError
            options = {"voice": key[2]} if key[2] else {}
            async with asyncio.timeout(20):
                _, data = await speaker.async_get_tts_audio(message, key[1], options)
            if not data:
                raise ValueError
            pcm = self._sounds[key] = await self._telephone(data)
        return pcm

    async def _telephone(self, data: bytes) -> bytes:
        """Any audio format to 8 kHz mono."""
        return await telephone_audio(self._hass, data)
