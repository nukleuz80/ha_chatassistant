"""Device-free checks for door audio concurrency, safety and timing."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import astuple, dataclass, replace
import math
import struct
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from test_door_dialog import PIPELINE, Identity
from test_live_doorbell import _setup

from custom_components.chatassistant import door_audio, door_dialog, door_flow
from custom_components.chatassistant.door.audio import eufy
from homeassistant.core import HomeAssistant

VOICE = struct.pack("<f", 0.25) * 1024
QUIET = bytes(4096)


def make_dialog(hass: HomeAssistant) -> door_dialog.Dialog:
    visit = MagicMock(hass=hass)
    visit.profile.assistant = {"pipeline": "test"}
    visit.profile.timeout_s = 30
    dialog = visit.manager.dialog = door_dialog.Dialog(visit)
    dialog.t = Identity()
    dialog.flow = door_flow.standard(dialog.t)
    dialog.pipeline = MagicMock(**vars(PIPELINE))
    return dialog


def test_branches() -> None:
    texts = Identity()
    flow = door_flow.standard(texts)

    def options(index: int, home: bool = True) -> list[str]:
        return door_flow.next_prompts(
            flow, flow["steps"][index], texts, None, True, home
        )

    assert options(0) == ["whom", "help", "liability"]
    assert options(0, False) == ["whom", "message", "liability"]
    assert options(3) == ["help", "drop", "liability"]
    assert options(-1) == ["record", "goodbye"]
    assert door_flow.next_prompts(flow, None, texts, None, True, True) == ["who"]
    consent = {"id": "consent", "text": "consent"}
    assert door_flow.next_prompts(flow, consent, texts, None, False, True) == ["who"]
    record = {"id": "record", "expect": "record", "text": "record"}
    assert door_flow.next_prompts(flow, record, texts, None, True, True) == ["goodbye"]
    flow["steps"][0]["rules"] = []
    assert options(0) == ["whom", "retry", "service"]
    flow["start"] = "message"
    assert door_flow.next_prompts(flow, None, texts, None, False, True) == ["goodbye"]


def test_slow_speaker_and_qualifications() -> None:
    """A short yes, a pause of 640 ms, then several more words."""
    vad = door_audio.Vad()
    for chunk in [QUIET, VOICE, *([QUIET] * 10), VOICE, *([QUIET] * 8), VOICE]:
        assert not vad.feed(chunk)
    for _ in range(10):
        assert not vad.feed(QUIET)
    assert vad.feed(QUIET)
    assert vad.normalized().count(struct.pack("<h", 30000)) == 3 * 1024
    assert door_audio.pcm_frame(struct.pack("<ff", -2, 2)) == struct.pack(
        "<hh", -32768, 32767
    )


@pytest.mark.parametrize(
    "kind",
    [
        "live",
        "early",
        "failed",
        "cancelled",
        "empty",
        "quiet",
        "clipped",
        "silent",
        "timeout",
    ],
)
async def test_stream_quality(hass: HomeAssistant, kind: str) -> None:
    dialog = make_dialog(hass)
    device = door_audio.Eufy(hass, MagicMock(), "test")
    peak = {"quiet": 0.03, "clipped": 1.0}.get(kind, 0.25)
    voice = struct.pack("<f", peak) * 1024
    first = asyncio.Event()
    calls = 0

    async def recognize(choice: object, stream: AsyncIterator[bytes]) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            assert await anext(stream) == bytes(2048)
            first.set()
            if kind == "early":
                return "yes"
            if kind == "failed":
                raise ValueError("private")
            if kind == "cancelled":
                raise asyncio.CancelledError
            data = b"".join([block async for block in stream])
            if kind == "timeout":
                await asyncio.Future()
            assert data == door_audio.pcm_frame(voice) * 2 + bytes(11 * 2048)
            return "" if kind == "empty" else "yes but no"
        data = b"".join([block async for block in stream])
        assert len(data) == 14 * 2048
        assert data[2048:2050] == struct.pack("<h", 30000)
        return "normalized"

    packets = iter([QUIET, voice, voice] + [QUIET] * 11)

    async def read(size: int) -> bytes:
        if kind == "silent":
            raise TimeoutError
        if read_mock.await_count == 3:
            await asyncio.wait_for(first.wait(), 1)
        return next(packets)

    read_mock = AsyncMock(side_effect=read)
    with (
        patch.object(device, "decoded_audio") as decoded,
        patch.object(door_dialog, "Transcriber") as transcriber,
    ):
        decoded.return_value.__aenter__.return_value.readexactly = read_mock
        transcriber.return_value.async_transcribe_stream = recognize
        answer = await dialog.hear(device, 3, recording=kind == "quiet")
    if kind == "silent":
        assert not answer and not calls
        return
    if kind == "quiet":
        assert len(dialog.last_pcm) == 14 * 2048
    if kind == "live":
        assert calls == 1 and answer == "yes but no"
    else:
        assert calls == 2 and answer == "normalized"
    turn = dialog.turns[0]
    assert turn.listening <= turn.speech_end <= turn.transcript


@pytest.mark.parametrize("event", ["talkback stopped", "livestream stopped", "timeout"])
async def test_release_event(hass: HomeAssistant, event: str) -> None:
    device = door_audio.Eufy(hass, MagicMock(), "test")
    with patch.object(device, "receive") as receive:
        receive.side_effect = [{}, {"event": {"event": event}}]
        if event == "timeout":
            receive.side_effect = TimeoutError
            with pytest.raises(TimeoutError):
                await device.wait_for_release()
        elif event == "livestream stopped":
            with pytest.raises(ConnectionError):
                await device.wait_for_release()
        else:
            await device.wait_for_release()
            assert receive.await_count == 2


@dataclass(frozen=True)
class Delays:
    """Synthetic seconds, including separate STT startup and finalization."""

    stream: float
    greeting: float
    reply: float
    encode: float = 0.08
    stt: float = 0.35
    final: float = 0.06
    talkback: float = 0.05


class Clock:
    """Advance to the next fake I/O completion after ready callbacks run."""

    def __init__(self) -> None:
        self.now = 1.0
        self.waiters: dict[asyncio.Future[None], float] = {}

    def monotonic(self) -> float:
        return self.now

    async def delay(self, seconds: float) -> None:
        future = asyncio.get_running_loop().create_future()
        self.waiters[future] = self.now + seconds
        try:
            await future
        finally:
            del self.waiters[future]

    async def run(self, dialog: door_dialog.Dialog) -> None:
        task = asyncio.create_task(dialog.run())
        try:
            for _ in range(100):
                # Include task completion and callbacks from gather/TaskGroup.
                for _ in range(8):
                    await asyncio.sleep(0)
                if task.done():
                    await task
                    return
                assert self.waiters
                self.now = min(self.waiters.values())
                for future, due in self.waiters.items():
                    if due == self.now:
                        future.set_result(None)
            pytest.fail("Visit failed to finish")
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


async def simulate(
    hass: HomeAssistant, delays: Delays, serial: bool
) -> tuple[float, float, int]:
    """Run the same dialog, optionally restoring serial TTS and offline STT."""
    clock = Clock()
    device = door_audio.Eufy(hass, MagicMock(), "test")
    frames = iter([VOICE] * 10 + [QUIET] * 11)
    heard: list[bytes] = []
    requests = 0

    @asynccontextmanager
    async def connect(*_: object) -> AsyncIterator[door_audio.Eufy]:
        await clock.delay(delays.stream)
        device.talkback_ready_at = clock.now + 0.5
        yield device

    async def tts(text: str, *_: object) -> tuple[str, bytes]:
        nonlocal requests
        requests += 1
        await clock.delay(delays.greeting if text == "who" else delays.reply)
        return "wav", text.encode()

    async def encode(
        _: object, data: bytes, variant: door_audio.Talkback
    ) -> list[bytes]:
        await clock.delay(delays.encode)
        return [data]

    async def play(
        packets: list[bytes],
        start: Callable[[], None],
        variant: door_audio.Talkback,
        turn: door_audio.Turn,
    ) -> None:
        await clock.delay(
            max(0, device.talkback_ready_at - clock.now) + delays.talkback
        )
        start()
        heard.extend(packets)
        turn.first_frame = clock.now
        await clock.delay(1.0)
        turn.last_frame = clock.now
        await clock.delay(0.6)

    async def read(size: int) -> bytes:
        await clock.delay(1024 / door_audio.RATE)
        return next(frames)

    async def recognize(choice: object, stream: AsyncIterator[bytes]) -> str:
        await clock.delay(delays.stt)
        assert sum([len(block) async for block in stream]) == 21 * 2048
        await clock.delay(delays.final)
        return "Zoll"

    async def offline(
        audio: door_audio.Eufy, seconds: int, recording: bool
    ) -> tuple[str, bytes]:
        vad = await audio.capture(seconds)
        dialog.turns[-1].speech_end = vad.monotonic_end
        return "", vad.normalized()

    with (
        patch.object(
            door_audio,
            "time",
            SimpleNamespace(time=time.time, monotonic=clock.monotonic),
        ),
        patch.object(
            door_dialog,
            "time",
            SimpleNamespace(time=time.time, monotonic=clock.monotonic),
        ),
        patch.object(door_dialog, "open_audio", connect),
        patch.object(device, "play_frames", play),
        patch.object(device, "decoded_audio") as decoded,
        patch.object(door_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(door_dialog, "vocabulary", return_value=Identity()),
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", encode),
        patch.object(door_dialog, "Transcriber") as transcriber,
    ):
        dialog = make_dialog(hass)
        cached_reply = dialog.prompt_key("help") in dialog.cache
        decoded.return_value.__aenter__.return_value.readexactly = read
        speaker.return_value.async_get_tts_audio = tts
        transcriber.return_value.async_transcribe_stream = recognize
        if serial:
            with (
                patch.object(dialog, "prefetch", return_value=None),
                patch.object(dialog, "stream_answer", offline),
            ):
                await clock.run(dialog)
        else:
            await clock.run(dialog)
    assert heard == [b"who", b"help"]
    assert not dialog.preparing and not clock.waiters
    greeting, reply = dialog.turns
    assert all(value > 0 for value in astuple(greeting))
    if serial:
        assert greeting.tts_ready > greeting.stream_ready
        assert reply.tts_ready > greeting.decision
    else:
        assert greeting.tts_ready < greeting.stream_ready + delays.greeting
        if cached_reply:
            assert reply.encoded == greeting.decision
        else:
            assert reply.encoded < greeting.transcript
    # Nominal silence plus one AAC priming frame. No acoustic measurements.
    lead = door_audio.DEFAULT.lead_in_ms / 1000 + 1024 / door_audio.RATE
    return (
        greeting.first_frame - greeting.ring + lead,
        reply.first_frame - greeting.speech_end + lead,
        requests,
    )


@pytest.mark.parametrize("cold", [False, True])
async def test_latency(hass: HomeAssistant, cold: bool) -> None:
    """Print nearest-rank p50/p95/max with pytest -s -k test_latency."""
    base = Delays(1.2, 1.15, 0.45) if cold else Delays(0.3, 0.56, 0.36)
    for serial in (True, False):
        samples = []
        for i in range(20):
            jitter = (i - 9) / 100
            samples.append(
                await simulate(
                    hass,
                    replace(
                        base,
                        stream=base.stream + jitter,
                        greeting=base.greeting + jitter,
                        reply=base.reply + jitter,
                        stt=base.stt + jitter,
                        talkback=base.talkback + jitter / 4,
                    ),
                    serial,
                )
            )
        counts = [sample[2] for sample in samples]
        print("TTS calls per visit", counts)
        assert counts == [2 if serial else 4] * len(samples)
        for index, name in enumerate(("greeting", "follow-up")):
            values = sorted(pair[index] for pair in samples)
            ranks = [values[math.ceil(q * len(values)) - 1] for q in (0.50, 0.95, 1)]
            print(
                "cold" if cold else "warm",
                "before" if serial else "after",
                name,
                *(round(x, 4) for x in ranks),
            )
            if not serial:
                assert ranks[1] < (2 if index == 0 and not cold else 3)
                assert ranks[2] < 5


@pytest.mark.parametrize("cold", [False, True])
async def test_latency_reuse(hass: HomeAssistant, cold: bool) -> None:
    """Repeat one delay profile with a single loaded entry and no jitter."""
    entry = await _setup(hass)
    delays = Delays(1.2, 1.15, 0.45) if cold else Delays(0.3, 0.56, 0.36)
    counts = [(await simulate(hass, delays, False))[2] for _ in range(3)]
    print("cold" if cold else "warm", "consecutive visit calls", counts)
    # The cold visit cancels its third alternative before encoding completes.
    assert counts == [4, int(cold), 0]
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("reason", ["cancel", "timeout", "offline"])
async def test_abort_greeting(hass: HomeAssistant, reason: str) -> None:
    """Even a connection that never opens must reap the speculative encoder."""
    dialog = make_dialog(hass)
    started = asyncio.Event()
    closed = asyncio.Event()
    process = MagicMock(returncode=None)

    async def communicate(data: bytes | None = None) -> tuple[bytes, bytes]:
        if data:
            started.set()
            await asyncio.Future()
        closed.set()
        return b"", b""

    @asynccontextmanager
    async def connect(*_: object) -> AsyncIterator[door_audio.Eufy]:
        await started.wait()
        if reason == "offline":
            raise ConnectionError
        await asyncio.Future()
        yield door_audio.Eufy(hass, MagicMock(), "test")

    process.communicate = communicate
    if reason == "timeout":
        dialog.visit.profile.timeout_s = 1
    with (
        patch.object(door_dialog, "open_audio", connect),
        patch.object(door_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(door_dialog, "vocabulary", return_value=Identity()),
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(asyncio, "create_subprocess_exec", return_value=process),
    ):
        speaker.return_value.async_get_tts_audio = AsyncMock(
            return_value=("wav", b"speech")
        )
        async with asyncio.timeout(2):
            task = asyncio.create_task(dialog.run())
            await started.wait()
            if reason == "cancel":
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                await task
    process.kill.assert_called_once()
    assert closed.is_set() and not dialog.preparing


@pytest.mark.parametrize("error", [ValueError("private"), asyncio.CancelledError()])
async def test_prefetch_fallback_and_keys(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, error: BaseException
) -> None:
    dialog = make_dialog(hass)
    device = door_audio.Eufy(hass, MagicMock(), "test")
    caplog.set_level("DEBUG", logger=door_dialog.__name__)
    dialog.settings["transcript"] = True
    key = dialog.prompt_key("consent")
    assert (
        len(
            {
                key,
                replace(key, text="another"),
                replace(key, language="en"),
                replace(key, engine="another"),
                replace(key, voice="other"),
                replace(key, variant=door_audio.VARIANTS["legacy"]),
            }
        )
        == 6
    )
    with (
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", side_effect=[error, [b"ok"]]),
        patch.object(device, "play_frames") as play,
    ):
        tts = speaker.return_value.async_get_tts_audio = AsyncMock(
            return_value=("wav", b"speech")
        )
        dialog.prefetch(None)
        dialog.prefetch(None)
        assert list(dialog.preparing) == [key]
        await dialog.say(device, "consent", fixed=True)
        assert tts.await_count == 2 and play.await_args_list[0].args[0] == [b"ok"]
        dialog.prefetch(dialog.flow["steps"][0])
        assert not dialog.preparing and "private" not in caplog.text


@pytest.mark.parametrize("cancel", [False, True])
async def test_prefetch_budget(hass: HomeAssistant, cancel: bool) -> None:
    """Reservations survive cancellation, eviction and step changes."""
    dialog = make_dialog(hass)
    with (
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", return_value=[b"frame"]),
        patch.object(door_dialog, "CACHE_SIZE", 2),
    ):
        tts = speaker.return_value.async_get_tts_audio = AsyncMock(
            return_value=("wav", b"speech")
        )
        dialog.prefetch(None)
        await asyncio.gather(*dialog.preparing.values())
        await dialog.discard_prompts()
        dialog.prefetch(None)
        assert not dialog.preparing
        dialog.prefetch(dialog.flow["steps"][0])
        await asyncio.gather(*dialog.preparing.values())
        await dialog.discard_prompts()
        assert [c.args[0] for c in tts.await_args_list] == [
            "who",
            "whom",
            "help",
            "liability",
        ]
        dialog.prefetch({"id": "consent", "text": "consent"})
        if not cancel:
            await asyncio.gather(*dialog.preparing.values())
        await dialog.discard_prompts()
        dialog.prefetch(dialog.flow["steps"][-1])
        await asyncio.gather(*dialog.preparing.values())
        assert [key.text for key in dialog.preparing] == ["record"]
        await dialog.discard_prompts()
        dialog.prefetch(dialog.flow["steps"][0])
        assert not dialog.preparing and tts.await_count == 6 - int(cancel)
        assert dialog.remaining == 0


@pytest.mark.parametrize("failure", ["tts", "cancelled", "lookup"])
async def test_failure_stops_queue(hass: HomeAssistant, failure: str) -> None:
    dialog = make_dialog(hass)
    device = door_audio.Eufy(hass, MagicMock(), "test")
    with (
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", return_value=[b"frame"]),
        patch.object(device, "play_frames") as play,
    ):
        tts = speaker.return_value.async_get_tts_audio = AsyncMock()
        if failure == "lookup":
            with patch.object(door_dialog, "next_prompts", side_effect=ValueError):
                dialog.prefetch(dialog.flow["steps"][0])
            assert not dialog.preparing
        else:
            tts.side_effect = (
                asyncio.CancelledError if failure == "cancelled" else TimeoutError
            )
            dialog.prefetch(dialog.flow["steps"][0])
            await asyncio.gather(*dialog.preparing.values(), return_exceptions=True)
            assert tts.await_count == 1
            await dialog.discard_prompts()
        dialog.prefetch(None)
        assert not dialog.preparing
        tts.side_effect = None
        tts.return_value = ("wav", b"needed")
        await dialog.say(device, "help", fixed=True)
        play.assert_awaited_once()
        other = make_dialog(hass)
        other.prefetch(None)
        await asyncio.gather(*other.preparing.values())
        assert tts.await_args_list[-1].args[0] == "who"
        await other.discard_prompts()


async def test_cancelled_greeting_retries_on_demand(hass: HomeAssistant) -> None:
    dialog = make_dialog(hass)
    device = door_audio.Eufy(hass, MagicMock(), "test")
    dialog.prefetch(None)
    dialog.preparing[dialog.prompt_key("who")].cancel()
    with (
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", return_value=[b"frame"]),
        patch.object(device, "play_frames") as play,
    ):
        tts = speaker.return_value.async_get_tts_audio = AsyncMock(
            return_value=("wav", b"speech")
        )
        await dialog.say(device, "who", fixed=True)
        dialog.prefetch(dialog.flow["steps"][0])
        tts.assert_awaited_once()
        play.assert_awaited_once()
        assert not dialog.preparing


async def test_reuse_and_unload(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    device = door_audio.Eufy(hass, MagicMock(), "test")
    with (
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", return_value=[b"frame"]) as encode,
        patch.object(device, "play_frames") as play,
        patch.object(door_dialog, "CACHE_SIZE", 2),
    ):
        tts = speaker.return_value.async_get_tts_audio = AsyncMock(
            return_value=("wav", b"speech")
        )
        first = make_dialog(hass)
        first.prefetch(None)
        await first.say(device, "who", fixed=True)
        await first.say(device, "help", fixed=True)
        await first.discard_prompts()
        second = make_dialog(hass)
        second.prefetch(None)
        assert not second.preparing and second.remaining == door_dialog.PREFETCH_BUDGET
        await second.say(device, "who", fixed=True)
        assert second.turns[-1].tts_ready >= second.ring
        await second.say(device, "help", fixed=True)
        assert tts.await_count == encode.await_count == 2
        assert play.await_count == 4
        await second.say(device, "who", fixed=True)
        second.pipeline = MagicMock(**{**vars(PIPELINE), "tts_voice": "other"})
        await second.say(device, "who", fixed=True)
        assert tts.await_count == 3
        assert [key.voice for key in second.cache] == [None, "other"]
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert not first.cache and not second.cache
        assert door_dialog._PROMPTS not in hass.data


async def test_only_fixed_prompts_cached(hass: HomeAssistant) -> None:
    dialog = make_dialog(hass)
    dialog.t["welcome"] = "Hi {name}"
    device = door_audio.Eufy(hass, MagicMock(), "test")
    with (
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", return_value=[b"frame"]),
        patch.object(device, "play_frames"),
        patch.object(door_dialog, "recognized", return_value=["private"]),
    ):
        tts = speaker.return_value.async_get_tts_audio = AsyncMock(
            return_value=("wav", b"speech")
        )
        for _ in range(2):
            await dialog.welcome(device, dialog.flow)
            await dialog.say(device, "phone reply", role="phone")
            await dialog.say(device, "visitor text")
        assert tts.await_count == 6 and not dialog.cache


async def test_selected_branch_has_priority(hass: HomeAssistant) -> None:
    dialog = make_dialog(hass)
    device = door_audio.Eufy(hass, MagicMock(), "test")
    working: set[str] = set()
    busy = asyncio.Event()

    async def tts(message: str, *_: object) -> tuple[str, bytes]:
        if message == "liability":
            return "wav", b"chosen"
        working.add(message)
        if len(working) == 1:
            busy.set()
        try:
            await asyncio.Future()
        finally:
            working.remove(message)
        raise AssertionError

    with (
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", return_value=[b"frame"]),
        patch.object(device, "play_frames") as play,
    ):
        async with asyncio.timeout(2):
            speaker.return_value.async_get_tts_audio = tts
            dialog.prefetch(dialog.flow["steps"][0])
            await busy.wait()
            await dialog.say(device, "liability", fixed=True)
            await dialog.say(device, "liability", fixed=True)
            assert play.await_count == 2
            assert not working and not dialog.preparing
            await dialog.discard_prompts()


async def test_voicemail_overlaps_goodbye(hass: HomeAssistant) -> None:
    dialog = make_dialog(hass)
    goodbye = asyncio.Event()
    finished = asyncio.Event()

    async def save(text: str) -> None:
        await goodbye.wait()
        finished.set()

    async def say(audio: object, text: str, *, fixed: bool) -> None:
        assert fixed
        assert text == "goodbye" and not finished.is_set()
        goodbye.set()

    with (
        patch.object(dialog, "ask", side_effect=["ja", "voice"]),
        patch.object(dialog, "save_message", save),
        patch.object(dialog, "say", say),
    ):
        async with asyncio.timeout(1):
            await dialog.leave_message(AsyncMock())
    assert finished.is_set()


@pytest.mark.parametrize("outcome", ["success", "failed", "cancelled"])
async def test_slow_voicemail_save(hass: HomeAssistant, outcome: str) -> None:
    """Keep the original transcript order even when playback finishes first."""
    dialog = make_dialog(hass)
    dialog.consent = True
    storage = hass.loop.create_future()

    async def say(audio: object, text: str, *, fixed: bool) -> None:
        assert fixed
        assert not storage.done()
        if outcome == "cancelled":
            raise asyncio.CancelledError
        storage.set_result("path")
        if outcome == "failed":
            raise ConnectionError
        dialog.record("bot", text)

    with (
        patch.object(dialog, "ask", side_effect=["ja", "voice"]),
        patch.object(dialog, "say", say),
        patch.object(dialog, "notify") as notify,
        patch.object(hass, "async_add_executor_job", return_value=storage),
    ):
        if outcome == "cancelled":
            with pytest.raises(asyncio.CancelledError):
                await dialog.leave_message(AsyncMock())
            assert storage.cancelled() and not dialog.entries
            notify.assert_not_called()
            return
        if outcome == "failed":
            with pytest.raises(ConnectionError):
                await dialog.leave_message(AsyncMock())
        else:
            await dialog.leave_message(AsyncMock())
        notify.assert_called_once_with("voicemail", transcript="voice", path="path")
        expected = ["voice", "goodbye"] if outcome == "success" else ["voice"]
        assert [entry["text"] for entry in dialog.entries] == expected


@pytest.mark.parametrize("takeover", [False, True])
async def test_storage_error_during_goodbye(
    hass: HomeAssistant, takeover: bool
) -> None:
    """A pending storage error must not replace the cancellation from the phone."""
    dialog = make_dialog(hass)
    failed = asyncio.Event()

    async def save(text: str) -> None:
        failed.set()
        raise OSError

    async def say(audio: object, text: str, *, fixed: bool) -> None:
        assert fixed
        await failed.wait()
        if takeover:
            raise asyncio.CancelledError

    with (
        patch.object(dialog, "ask", side_effect=["ja", "voice"]),
        patch.object(dialog, "save_message", save),
        patch.object(dialog, "say", say),
        pytest.raises(asyncio.CancelledError if takeover else OSError),
    ):
        await dialog.leave_message(AsyncMock())


@pytest.mark.parametrize("failure", ["stream", "timeout", "stop"])
async def test_playback_boundaries(hass: HomeAssistant, failure: str) -> None:
    """Frames stay paced and a transport failure cannot start a listener."""
    device = door_audio.Eufy(hass, MagicMock(closed=False), "test")
    turn = door_audio.Turn(time.monotonic(), time.monotonic())

    def start() -> None:
        turn.talkback_open = time.monotonic()

    with (
        patch.object(device, "request") as request,
        patch.object(device, "receive") as receive,
        patch.object(asyncio, "sleep", AsyncMock()),
    ):
        if failure == "stop":
            request.side_effect = [{}, {}, {}, OSError()]
        receive.side_effect = [
            {"event": {"event": "livestream audio data"}},
            TimeoutError()
            if failure == "timeout"
            else {"event": {"event": "livestream stopped"}},
        ]
        with pytest.raises(OSError):
            await device.play_frames([b"first", b"second"], start, turn=turn)
    assert (
        turn.stream_ready <= turn.talkback_open <= turn.first_frame <= turn.last_frame
    )
    assert request.await_args_list[-1].args[0] == "device.stop_talkback"
    assert receive.await_count == (0 if failure == "stop" else 2)


async def test_live_handoff(hass: HomeAssistant) -> None:
    """After take-over, keep the same settle time and reject invalid AAC."""
    device = door_audio.Eufy(hass, MagicMock(), "test")
    device.talkback_ready_at = time.monotonic() + 0.01
    proc = MagicMock()
    proc.stdin.drain = AsyncMock()
    header = bytes.fromhex("fff16080013ffc")
    proc.stdout.readexactly = AsyncMock(side_effect=[header, b"ab", bytes(7)])
    with (
        patch.object(device, "stream"),
        patch.object(eufy, "ffmpeg") as encoder,
        patch.object(device, "request") as request,
    ):
        encoder.return_value.__aenter__.return_value = proc
        with pytest.raises(ExceptionGroup) as error:
            await device.live(asyncio.Queue(), MagicMock())
    assert isinstance(error.value.exceptions[0], ValueError)
    request.assert_awaited_once_with(
        "device.talkback_audio_data", buffer=list(header + b"ab")
    )


async def test_takeover_cancels_stream_and_preparation(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    dialog = make_dialog(hass)
    device = door_audio.Eufy(hass, MagicMock(), "test")
    ready = asyncio.Event()
    running: set[str] = set()

    async def hang(name: str) -> None:
        running.add(name)
        if "recognizer" in running and len(running) >= 2:
            ready.set()
        try:
            await asyncio.Future()
        finally:
            running.remove(name)

    async def speak(text: str, *_: object) -> tuple[str, bytes]:
        if text != "who":
            await hang(text)
        return "wav", b"private"

    async def recognize(choice: object, stream: AsyncIterator[bytes]) -> str:
        await anext(stream)
        await hang("recognizer")
        return "private"

    async def read(size: int) -> bytes:
        if reader.await_count > 1:
            await asyncio.Future()
        return VOICE

    reader = AsyncMock(side_effect=read)
    caplog.set_level("DEBUG", logger=door_dialog.__name__)
    with (
        patch.object(door_dialog, "open_audio") as transport,
        patch.object(device, "play_frames") as play,
        patch.object(device, "decoded_audio") as decoded,
        patch.object(door_dialog, "get_pipeline", return_value=PIPELINE),
        patch.object(door_dialog, "vocabulary", return_value=Identity()),
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", return_value=[b"frame"]),
        patch.object(door_dialog, "Transcriber") as transcriber,
    ):
        async with asyncio.timeout(2):
            transport.return_value.__aenter__.return_value = device
            decoded.return_value.__aenter__.return_value.readexactly = reader
            speaker.return_value.async_get_tts_audio = speak
            transcriber.return_value.async_transcribe_stream = recognize
            task = asyncio.create_task(dialog.run())
            await ready.wait()
            dialog.respond(dialog.session, "takeover")
            await task
    assert not running and not dialog.preparing and not dialog.last_pcm
    play.assert_awaited_once()
    decoded.return_value.__aexit__.assert_awaited_once()
    transport.return_value.__aexit__.assert_awaited_once()
    timings = [r.getMessage() for r in caplog.records if r.name.endswith(".timings")]
    assert timings == [str([astuple(dialog.turns[0])])]
    assert "private" not in caplog.text


async def test_cached_audio_never_authorizes_delivery(hass: HomeAssistant) -> None:
    dialog = make_dialog(hass)
    device = door_audio.Eufy(hass, MagicMock(), "test")
    dialog.placement = True
    dialog.carrier = "dhl"
    dialog.settings["delivery"] = "sensor.expected"
    hass.states.async_set("sensor.expected", "dhl")
    assert dialog.can_leave()
    with (
        patch.object(door_dialog, "next_prompts") as candidates,
        patch.object(door_dialog, "get_speaker") as speaker,
        patch.object(door_audio, "encode", return_value=[b"frame"]),
        patch.object(device, "play_frames") as play,
    ):
        speaker.return_value.async_get_tts_audio = AsyncMock(
            return_value=("wav", b"speech")
        )
        candidates.return_value = ["first", "drop"]
        dialog.prefetch(None)
        await asyncio.gather(*dialog.preparing.values())
        assert dialog.prompt_key("drop") in dialog.cache
        hass.states.async_set("sensor.expected", "unknown")
        dialog.reply = "leave"
        with pytest.raises(ValueError):
            await dialog.say(device, "drop", role="phone")
        play.assert_not_called()
        await dialog.discard_prompts()
