"""Eufy transport for door dialogs, talkback and live monitoring."""

from __future__ import annotations

from array import array
import asyncio
import base64
from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
import logging
import re
import sys
import time
from typing import Any, Protocol

from aiohttp import ClientWebSocketResponse

from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .privacy import redact_sensitive_text
from .transcription import _ffmpeg_binary

_LOGGER = logging.getLogger(__name__)
RATE = 16000
# Waking the camera for the livestream; talkback keeps its short window.
LIVESTREAM_START_S = 15.0
PIPE = asyncio.subprocess.PIPE


@dataclass(frozen=True)
class Talkback:
    rate: int = RATE
    frames: int = 1
    prebuffer: int = 0
    pace_factor: float = 1.0
    channels: int = 2
    kbps: int = 20
    lead_in_ms: int = 800


# Only the diagnostic service selects alternatives. The client increments
# the P2P timestamp by 64 ms per write, even for 8 kHz or grouped frames.
DEFAULT = Talkback(kbps=16, prebuffer=6, pace_factor=0.8)
VARIANTS = {
    "standard": DEFAULT,
    "rc6": Talkback(),
    "fast": Talkback(pace_factor=0.9),
    "fast_buffer_4": Talkback(pace_factor=0.9, prebuffer=4),
    "mono_8000": Talkback(rate=8000, channels=1),
    "buffer_2": Talkback(prebuffer=2),
    "buffer_4": Talkback(prebuffer=4),
    "rate_8000": Talkback(rate=8000),
    "pair": Talkback(frames=2),
    "unpaced": Talkback(pace_factor=0),
    "mono": Talkback(channels=1),
    "lab": Talkback(kbps=64),
    "legacy": Talkback(kbps=64, prebuffer=2),
}


class DoorAudio(Protocol):
    async def play(self, audio: bytes, started: Callable[[], None]) -> None: ...
    async def listen(self, seconds: int) -> tuple[bytes, float]: ...


@asynccontextmanager
async def ffmpeg(
    hass: HomeAssistant, *args: str
) -> AsyncIterator[asyncio.subprocess.Process]:
    proc = await asyncio.create_subprocess_exec(
        _ffmpeg_binary(hass),
        "-v",
        "error",
        "-protocol_whitelist",
        "pipe",
        *args,
        "pipe:1",
        stdin=PIPE,
        stdout=PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        yield proc
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.communicate()


async def encode(
    hass: HomeAssistant, audio: bytes, variant: Talkback = DEFAULT
) -> list[bytes]:
    async with ffmpeg(
        hass,
        "-i",
        "pipe:0",
        "-t",
        str(31 + variant.lead_in_ms / 1000),
        "-af",
        f"adelay={variant.lead_in_ms}:all=1,"
        "volume=1.5,alimiter=limit=0.95:level=false:latency=true",
        "-ar",
        str(variant.rate),
        "-ac",
        str(variant.channels),
        "-c:a",
        "aac",
        "-profile:a",
        "aac_low",
        "-b:a",
        f"{variant.kbps}k",
        "-f",
        "adts",
    ) as proc:
        data, _ = await proc.communicate(audio)
        if proc.returncode:
            raise ValueError
    frames = []
    pos = 0
    while pos < len(data):
        size = (int.from_bytes(data[pos + 3 : pos + 6]) >> 5) & 8191
        if data[pos] != 255 or size < 7 or pos + size > len(data):
            raise ValueError
        frames.append(data[pos : pos + size])
        pos += size
    # Keep the original duration limit for speech, excluding the added silence.
    max_samples = (30_000 + variant.lead_in_ms) * variant.rate // 1000
    if not 0 < len(frames) <= max_samples // 1024:
        raise ValueError
    return frames


@dataclass
class Turn:
    """Monotonic seconds. Zero means the phase was never reached."""

    ring: float
    stream_ready: float
    tts_ready: float = 0
    encoded: float = 0
    talkback_open: float = 0
    first_frame: float = 0
    last_frame: float = 0
    listening: float = 0
    speech_end: float = 0
    transcript: float = 0
    decision: float = 0


def pcm_frame(chunk: bytes) -> bytes:
    """Convert one 64 ms float frame to signed little-endian PCM for live STT."""
    samples = array("f", chunk)
    if sys.byteorder != "little":
        samples.byteswap()
    pcm = array("h", (max(-32768, min(32767, int(x * 32768))) for x in samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    return pcm.tobytes()


class Vad:
    """Track the last active frame and normalize only after speech ends."""

    def __init__(self, threshold: float = 0.01) -> None:
        self.threshold = threshold
        self.end = self.monotonic_end = self.peak = 0.0
        self.quiet = 0
        self.audio = bytearray()

    def feed(self, chunk: bytes) -> bool:
        self.audio.extend(chunk)
        samples = array("f", chunk)
        if sys.byteorder != "little":
            samples.byteswap()
        if sum(x * x for x in samples) >= len(samples) * self.threshold**2:
            self.peak = max(self.peak, max(map(abs, samples)))
            self.monotonic_end = time.monotonic()
            self.end = time.time()
            self.quiet = 0
        else:
            self.quiet += len(samples)
        # Energy cannot distinguish "yes" from "yes ... but" or a parcel
        # from "parcel ... with customs". Keep the full pause on every path.
        return bool(self.end and self.quiet >= 700 * RATE // 1000)

    def normalized(self) -> bytes:
        if not self.end:
            return b""
        audio = array("f", self.audio)
        if sys.byteorder != "little":
            audio.byteswap()
        gain = 30000 / max(map(abs, audio))
        pcm = array("h", (int(sample * gain) for sample in audio))
        if sys.byteorder != "little":
            pcm.byteswap()
        return pcm.tobytes()


class CommandRejected(ValueError):
    """The device explicitly refused a command."""


class TalkbackStoppedBeforeStart(ConnectionError):
    """Eufy stopped talkback before confirming the start."""


class Eufy:
    def __init__(
        self, hass: HomeAssistant, ws: ClientWebSocketResponse, serial: str
    ) -> None:
        self.hass = hass
        self.ws = ws
        self.serial = serial
        self.seq = 0
        self.audio_codec: str | None = None
        self.talkback_ready_at = 0.0

    async def receive(self) -> dict[str, Any]:
        msg: dict[str, Any] = await self.ws.receive_json()
        event = msg.get("event", {})
        if (
            msg["type"] == "event"
            and event.get("source") == "device"
            and event.get("serialNumber") == self.serial
        ):
            name = event.get("event")
            if name == "livestream started":
                self.audio_codec = event.get("metadata", {}).get(
                    "audioCodec", event.get("audioCodec")
                )
            if name in (
                "livestream started",
                "livestream stopped",
                "talkback started",
                "talkback stopped",
            ):
                _LOGGER.debug("Eufy event %s", name)
            elif name == "command result" and event.get("command") in (
                "start_talkback",
                "quick_response",
            ):
                # Only log known P2P outcomes, never the device's customData.
                code = event.get("returnCode")
                if type(code) is int:
                    _LOGGER.debug(
                        "Eufy P2P %s outcome=%s",
                        event["command"],
                        {0: "success", -106: "someone responding", -114: "busy"}.get(
                            code, "other error"
                        ),
                    )
            return msg
        return msg if msg["type"] != "event" else {}

    async def request(
        self, command: str, wait: str = "", **kwargs: Any
    ) -> dict[str, Any]:
        self.seq += 1
        key = str(self.seq)
        if command.startswith("device."):
            kwargs["serialNumber"] = self.serial
        _LOGGER.debug("Eufy send %s id=%s", command, key)
        await self.ws.send_json(dict(command=command, messageId=key, **kwargs))
        result: dict[str, Any] | None = None
        while result is None or wait:
            msg = await self.receive()
            event = msg.get("event", {}).get("event")
            if msg.get("type") == "result" and msg["messageId"] == key:
                code = msg.get("errorCode")
                if code is not None and (
                    not isinstance(code, str)
                    or not re.fullmatch(r"[a-z_]{1,64}", code)
                    or self.serial in code
                ):
                    code = "unknown"
                _LOGGER.debug(
                    "Eufy result %s id=%s success=%s errorCode=%s",
                    command,
                    key,
                    msg["success"] is True,
                    code,
                )
                if msg["success"] is not True:
                    raise CommandRejected(command, code)
                result = msg["result"]
            elif event == wait:
                wait = ""
            elif event == "talkback stopped" and wait == "talkback started":
                raise TalkbackStoppedBeforeStart(event)
            elif event in ("livestream stopped", "talkback stopped"):
                raise ConnectionError(event)
        return result

    async def connect(self) -> None:
        version = await self.receive()
        schema = min(21, version["maxSchemaVersion"])
        if version["type"] != "version" or schema < max(
            13, version["minSchemaVersion"]
        ):
            raise ValueError
        await self.request("set_api_schema", schemaVersion=schema)
        devices = (await self.request("start_listening"))["state"]["devices"]
        if self.serial not in devices:
            raise ValueError
        commands = (await self.request("device.get_commands"))["commands"]
        if not {
            "start_livestream",
            "stop_livestream",
            "start_talkback",
            "stop_talkback",
        }.issubset(commands):
            raise ValueError

    async def joined(self, deadline: float) -> bool:
        """Whether another client's livestream came up before the deadline."""
        try:
            async with asyncio.timeout_at(deadline):
                while True:
                    state = await self.request("device.is_livestreaming")
                    if state["livestreaming"] is True:
                        return True
                    await asyncio.sleep(0.5)
        except TimeoutError:
            return False

    @asynccontextmanager
    async def stream(
        self, kind: str, shared: bool = False, start_s: float = 3
    ) -> AsyncIterator[None]:
        # Both the result and the device event must confirm ownership.
        # A failed P2P start triggers an automatic stop in eufy-security-client.
        # Retry only before playback, leaving any shared livestream intact.
        # Waking the camera takes longer than talkback, more so while another
        # client's start is still preparing.
        loop = asyncio.get_running_loop()
        for attempt in range(2):
            deadline = loop.time() + start_s
            try:
                async with asyncio.timeout_at(deadline):
                    await self.request(f"device.start_{kind}", f"{kind} started")
                break
            except (CommandRejected, TimeoutError):
                # Another client may be starting the same livestream: join it
                # once it runs, and leave stopping it to that client.
                if kind != "livestream" or shared:
                    raise
                if not await self.joined(max(deadline, loop.time() + 2)):
                    raise
                _LOGGER.debug("Eufy joined a livestream started elsewhere")
                shared = True
                break
            except TalkbackStoppedBeforeStart:
                if attempt:
                    _LOGGER.warning("Eufy talkback stopped before start twice")
                    raise
                _LOGGER.debug("Eufy talkback stopped before start, retrying in 1 s")
                # The stop already arrived. There is no subsequent P2P
                # recovery event, and an immediate retry can hit busy again.
                await asyncio.sleep(1)
        if kind == "livestream":
            # Stream confirmation precedes P2P speaker readiness. No event
            # signals that the first syllable can safely be sent yet.
            self.talkback_ready_at = time.monotonic() + 0.5
        completed = False
        try:
            if kind == "livestream" and shared:
                # The previous visitor's talkback may still be closing. Never
                # stop another client's speaker or take over its livestream.
                async with asyncio.timeout(3):
                    while True:
                        state = await self.request("device.is_talkback_ongoing")
                        if state["talkbackOngoing"] is False:
                            break
                        _LOGGER.debug("Eufy shared livestream talkback still active")
                        # Wake on release. Poll only if this subscriber missed
                        # the event, and re-check ownership before proceeding.
                        await self.wait_for_release()
            yield
            completed = True
        finally:
            if not shared and not self.ws.closed:
                try:
                    async with asyncio.timeout(2):
                        await self.request(f"device.stop_{kind}", f"{kind} stopped")
                except Exception as err:
                    if completed and not isinstance(
                        err, (CommandRejected, TimeoutError)
                    ):
                        raise
                    _LOGGER.debug(
                        "Eufy stop %s failed (%s)",
                        kind,
                        redact_sensitive_text(type(err).__name__),
                    )

    async def wait_for_release(self) -> None:
        poll = asyncio.timeout(0.5)
        try:
            async with poll:
                while True:
                    event = (await self.receive()).get("event", {}).get("event")
                    if event == "talkback stopped":
                        return
                    if event == "livestream stopped":
                        raise ConnectionError
        except TimeoutError:
            if not poll.expired():
                raise

    async def send_frames(
        self, frames: list[bytes], variant: Talkback, turn: Turn | None = None
    ) -> None:
        """Pace from the sample clock, accounting for WS round trips."""
        period = 1024 / variant.rate
        interval = period * (variant.pace_factor or 1.0)
        start = send_end = playback_end = previous = time.monotonic()
        sent = gaps = 0
        late = 0.0
        try:
            for index in range(0, len(frames), variant.frames):
                chunk = frames[index : index + variant.frames]
                due = max(start, send_end - variant.prebuffer * interval)
                if variant.pace_factor:
                    await asyncio.sleep(max(0, due - time.monotonic()))
                now = time.monotonic()
                late = max(late, now - due)
                if index and now - previous > variant.frames * interval + 0.020:
                    gaps += 1
                previous = now
                # Preserve the absolute schedule across small wake-up delays.
                # Rebase after a stall instead of replaying the entire backlog.
                if now - send_end >= interval:
                    send_end = now
                send_end += len(chunk) * interval
                # Faster delivery must not shorten the speaker's drain time.
                if now - playback_end >= period:
                    _LOGGER.debug("Eufy talkback buffer underrun")
                    playback_end = now
                playback_end += len(chunk) * period
                async with asyncio.timeout(2):
                    await self.request(
                        "device.talkback_audio_data", buffer=list(b"".join(chunk))
                    )
                if turn:
                    if not index:
                        turn.first_frame = now
                    turn.last_frame = now
                sent += len(chunk)
        finally:
            _LOGGER.debug(
                "Eufy talkback rate=%d frames_per_message=%d prebuffer=%d "
                "pace_factor=%g channels=%d kbps=%d lead_in_ms=%d frames=%d/%d "
                "target_ms=%.1f actual_ms=%.1f "
                "max_late_ms=%.1f gaps_gt_20ms=%d",
                variant.rate,
                variant.frames,
                variant.prebuffer,
                variant.pace_factor,
                variant.channels,
                variant.kbps,
                variant.lead_in_ms,
                sent,
                len(frames),
                len(frames) * period * 1000,
                (time.monotonic() - start) * 1000,
                late * 1000,
                gaps,
            )
        # ACKs confirm transport, not playback. Preserve the hardware drain
        # margin after the sample clock to avoid chopping off the final word.
        await asyncio.sleep(max(0, playback_end - time.monotonic()) + 0.3)

    async def live(
        self, pcm: asyncio.Queue[bytes], started: Callable[[], None]
    ) -> None:
        """Encode successive microphone packets in one continuous AAC stream."""
        if (delay := self.talkback_ready_at - time.monotonic()) > 0:
            await asyncio.sleep(delay)
        async with (
            self.stream("talkback"),
            ffmpeg(
                self.hass,
                "-f",
                "s16le",
                "-ar",
                str(RATE),
                "-ac",
                "1",
                "-probesize",
                "32",
                "-analyzeduration",
                "0",
                "-i",
                "pipe:0",
                "-ac",
                str(DEFAULT.channels),
                "-c:a",
                "aac",
                "-b:a",
                f"{DEFAULT.kbps}k",
                "-flush_packets",
                "1",
                "-f",
                "adts",
            ) as proc,
        ):
            reader, writer = proc.stdout, proc.stdin
            if reader is None or writer is None:
                raise RuntimeError("Missing FFmpeg talkback pipe")

            async def feed() -> None:
                # The first microphone packet can already contain speech (mono s16le).
                _LOGGER.debug("Eufy live talkback lead_in_ms=%d", DEFAULT.lead_in_ms)
                writer.write(bytes(2 * RATE * DEFAULT.lead_in_ms // 1000))
                await writer.drain()
                while True:
                    writer.write(await asyncio.wait_for(pcm.get(), timeout=12))
                    await writer.drain()

            started()
            async with asyncio.TaskGroup() as group:
                group.create_task(feed())
                while True:
                    header = await reader.readexactly(7)
                    size = (int.from_bytes(header[3:6]) >> 5) & 8191
                    if header[0] != 255 or size <= 7:
                        raise ValueError
                    frame = header + await reader.readexactly(size - 7)
                    async with asyncio.timeout(2):
                        await self.request(
                            "device.talkback_audio_data", buffer=list(frame)
                        )

    async def play(
        self, audio: bytes, started: Callable[[], None], *, variant: Talkback = DEFAULT
    ) -> None:
        await self.play_frames(
            await encode(self.hass, audio, variant), started, variant
        )

    async def play_frames(
        self,
        frames: list[bytes],
        started: Callable[[], None],
        variant: Talkback = DEFAULT,
        turn: Turn | None = None,
    ) -> None:
        if (delay := self.talkback_ready_at - time.monotonic()) > 0:
            await asyncio.sleep(delay)
        async with self.stream("talkback"):
            started()
            await self.send_frames(frames, variant, turn)
        # Stop confirms ownership release, not acoustic silence. Discard
        # buffered microphone frames and echo before listening.
        pause = asyncio.timeout(0.3)
        try:
            async with pause:
                while True:
                    if (await self.receive()).get("event", {}).get(
                        "event"
                    ) == "livestream stopped":
                        raise ConnectionError
        except TimeoutError:
            if not pause.expired():
                raise

    async def feed_audio(self, writer: asyncio.StreamWriter) -> None:
        while True:
            event = (await self.receive()).get("event", {})
            if event.get("event") == "livestream stopped":
                raise ConnectionError
            if event.get("event") != "livestream audio data":
                continue
            codec = event.get("metadata", {}).get("audioCodec", self.audio_codec)
            if codec not in ("AAC", "AAC_LC"):
                raise ValueError
            chunk = event["buffer"]["data"]
            if not isinstance(chunk, list) or len(chunk) > 65536:
                raise ValueError
            writer.write(bytes(chunk))
            await writer.drain()

    @asynccontextmanager
    async def decoded_audio(self, fmt: str) -> AsyncIterator[asyncio.StreamReader]:
        """Decode the continuous ADTS stream to mono PCM without file buffering."""
        async with ffmpeg(
            self.hass,
            "-probesize",
            "32",
            "-analyzeduration",
            "0",
            "-f",
            "aac",
            "-i",
            "pipe:0",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-f",
            fmt,
            "-flush_packets",
            "1",
        ) as proc:
            assert proc.stdin and proc.stdout
            async with asyncio.TaskGroup() as group:
                feeder = group.create_task(self.feed_audio(proc.stdin))
                try:
                    yield proc.stdout
                finally:
                    feeder.cancel()

    async def monitor(self, send: Callable[[bytes], None]) -> None:
        """Subscribe independently of the speaker, including during talkback."""
        # The server tracks subscribers per socket. Disconnecting releases our
        # subscription even if another viewer joined while we were listening.
        async with asyncio.timeout(12):
            await self.request("device.start_livestream", "livestream started")
        async with self.decoded_audio("s16le") as reader:
            while True:
                async with asyncio.timeout(5):
                    packet = await reader.readexactly(RATE * 2 // 16)
                send(packet)

    async def capture(
        self, seconds: int, feed: Callable[[bytes], None] | None = None
    ) -> Vad:
        """Keep the original samples even when the recognizer stops reading."""
        vad = Vad()
        sent = 0
        try:
            async with asyncio.timeout(seconds), self.decoded_audio("f32le") as reader:
                while len(vad.audio) < seconds * RATE * 4:
                    done = vad.feed(await reader.readexactly(4096))
                    if feed and vad.end:
                        # Start only with actual speech, including all pre-roll.
                        while sent < len(vad.audio):
                            feed(bytes(vad.audio[sent : sent + 4096]))
                            sent += 4096
                    if done:
                        break
        except TimeoutError:
            pass  # Return any speech captured before the window closed.
        return vad

    async def listen(self, seconds: int) -> tuple[bytes, float]:
        vad = await self.capture(seconds)
        return await self.hass.async_add_executor_job(vad.normalized), vad.end


@asynccontextmanager
async def connection(
    hass: HomeAssistant, settings: dict[str, Any]
) -> AsyncIterator[Eufy]:
    async with AsyncExitStack() as stack:
        async with asyncio.timeout(3):
            ws = await stack.enter_async_context(
                async_get_clientsession(hass).ws_connect(
                    settings["url"], max_msg_size=16_000_000, heartbeat=15
                )
            )
            audio = Eufy(hass, ws, settings["serial"])
            await audio.connect()
        yield audio


@callback
def subscribe_audio(
    hass: HomeAssistant,
    client: ActiveConnection,
    sub_id: int,
    settings: dict[str, Any],
    listeners: set[asyncio.Task[None]],
) -> None:
    """Stream PCM privately to an authorized station until unsubscribe or unload."""

    def send(packet: bytes) -> None:
        payload = {"pcm": base64.b64encode(packet).decode("ascii")}
        client.send_message(event_message(sub_id, payload))

    async def stream() -> None:
        try:
            async with connection(hass, settings) as audio:
                await audio.monitor(send)
        except Exception as err:  # noqa: BLE001 - contain device and decoder failures
            _LOGGER.debug(
                "Door audio unavailable (%s)", redact_sensitive_text(type(err).__name__)
            )
            client.send_message(event_message(sub_id, {"ended": True}))

    task = hass.async_create_background_task(stream(), "Door audio", eager_start=False)
    listeners.add(task)
    task.add_done_callback(listeners.discard)
    client.subscriptions[sub_id] = task.cancel
    client.send_result(sub_id)


async def watch_rings(
    hass: HomeAssistant, settings: dict[str, Any], ring: Callable[[], None]
) -> None:
    """Optional Eufy push source. No media subscription while idle."""
    delay = 1
    while True:
        try:
            async with connection(hass, settings) as device:
                while True:
                    event = (await device.receive()).get("event", {})
                    if event.get("event") == "rings" and event.get("state") is True:
                        ring()
                        delay = 1
        except Exception as err:  # noqa: BLE001 - reconnect on WS and protocol errors
            task = asyncio.current_task()
            if task and task.cancelling():
                raise asyncio.CancelledError from None
            if delay == 1:
                _LOGGER.warning(
                    "Door listener disconnected (%s)",
                    redact_sensitive_text(type(err).__name__),
                )
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)


@asynccontextmanager
async def open_audio(
    hass: HomeAssistant, settings: dict[str, Any], start_s: float = LIVESTREAM_START_S
) -> AsyncIterator[Eufy]:
    async with connection(hass, settings) as audio:
        async with asyncio.timeout(3):
            shared = (await audio.request("device.is_livestreaming"))["livestreaming"]
            if type(shared) is not bool:
                raise ValueError
        # start_livestream also subscribes this socket to an existing stream.
        _LOGGER.debug("Eufy livestream shared=%s", shared)
        async with audio.stream("livestream", shared, start_s):
            yield audio
