"""Speak through a camera that Home Assistant's Reolink integration runs.

Many of these cameras have a speaker but no return channel in their RTSP
stream. They take speech on the connection the Reolink integration already
holds, so no further login or password is needed here.
"""

from __future__ import annotations

from array import array
import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from html import escape
import logging
import math
import statistics
import sys
import time
from typing import Any, Protocol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from ...privacy import redact_sensitive_text
from ...tr064 import parse_xml
from .base import CameraUnavailableError, ffmpeg

_LOGGER = logging.getLogger(__name__)

MAX_TEXT = 300
# Bytes of one microphone packet from the card: 2048 samples, 16 bit, 16 kHz
PACKET = 4096
MAX_TALK_S = 300
SILENCE_S = 12
SPOKEN_S = 60
LEAD_S = 0.25
# A sentence is known in advance: more in stock bridges gaps in the radio link.
SENTENCE_LEAD_S = 1.0
ACK_EVERY = 8

ABILITY, STOP, CONFIG, AUDIO = 10, 11, 201, 202
HEADER = b"\xf0\xde\xbc\x0a"
EXTENSION = (
    '<?xml version="1.0" encoding="UTF-8" ?>\n<Extension version="1.1">\n'
    "<binaryData>1</binaryData>\n<channelId>{}</channelId>\n</Extension>\n"
)
SETUP = (
    '<?xml version="1.0" encoding="UTF-8" ?>\n<body>\n<TalkConfig version="1.1">\n'
    "<channelId>{channel}</channelId>\n<duplex>{duplex}</duplex>\n"
    "<audioStreamMode>{mode}</audioStreamMode>\n<audioConfig>\n"
    "<audioType>adpcm</audioType>\n<sampleRate>{rate}</sampleRate>\n"
    "<samplePrecision>16</samplePrecision>\n"
    "<lengthPerEncoder>{samples}</lengthPerEncoder>\n"
    "<soundTrack>mono</soundTrack>\n</audioConfig>\n</TalkConfig>\n</body>\n"
)

# Small camera speakers sound tinny: less treble, a fuller voice, even level.
# Spoken a little slower, so it stays clear outdoors.
WARM = (
    "atempo=0.9,highpass=f=160,"
    "equalizer=f=350:t=q:w=1:g=4,equalizer=f=3000:t=q:w=1:g=-6,"
    "lowpass=f=7000,acompressor=threshold=0.12:ratio=3:attack=5:release=80:makeup=2,"
    "alimiter=limit=0.7:level=false,apad=pad_dur=0.3"
)

INDEX = (-1, -1, -1, -1, 2, 4, 6, 8)
# fmt: off
STEPS = (
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45,
    50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230,
    253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963,
    1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327,
    3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442,
    11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794,
    32767,
)
# fmt: on


class _Wire(Protocol):
    async def send(
        self, data: bytes, cmd_id: int, full_mess_id: int, channel: int | None = None
    ) -> object: ...
    async def send_without_wait(
        self, data: bytes, cmd_id: int | None = None, timeout: float = ...
    ) -> object: ...


class _Baichuan(Protocol):
    _connection: _Wire | None
    _mess_id: int

    def _aes_encrypt(self, body: bytes) -> bytes: ...
    async def send(
        self, cmd_id: int, channel: int | None = None, *, body: str = ""
    ) -> str: ...


@dataclass(frozen=True)
class Speaker:
    """The camera that speaks and the connection it is reached on."""

    entity_id: str
    wire: _Baichuan
    channel: int
    entry: ConfigEntry


@callback
def find_speaker(hass: HomeAssistant, camera: dict[str, str]) -> Speaker | None:
    """Return the speaker of a camera tab: the chosen camera, else its own."""
    registry = er.async_get(hass)
    entity_id = camera.get("talk_entity") or camera["camera_entity"]
    known = registry.async_get(entity_id)
    if known is None or known.platform != "reolink" or not known.config_entry_id:
        return None
    entry = hass.config_entries.async_get_entry(known.config_entry_id)
    if entry is None or entry.state is not ConfigEntryState.LOADED:
        return None
    try:
        # Importing the camera integration would load its image library.
        channel = hass.data["camera"].get_entity(entity_id)._channel
        return Speaker(entity_id, entry.runtime_data.host.api.baichuan, channel, entry)
    except (AttributeError, KeyError) as err:
        _LOGGER.debug("Camera speaker unavailable (%s)", type(err).__name__)
        return None


def encode_block(samples: array[int], index: int) -> tuple[bytes, int]:
    """Pack one block of 16-bit samples as IMA ADPCM with its own header."""
    value = samples[0]
    head = value.to_bytes(2, "little", signed=True) + bytes((index, 0))
    codes: list[int] = []
    for sample in samples:
        step = STEPS[index]
        gap = sample - value
        code = 8 if gap < 0 else 0
        gap = abs(gap)
        change = step >> 3
        for bit in (4, 2, 1):
            if gap >= step:
                code |= bit
                gap -= step
                change += step
            step >>= 1
        value += -change if code & 8 else change
        value = max(-32768, min(32767, value))
        index = max(0, min(88, index + INDEX[code & 7]))
        codes.append(code)
    pairs = zip(codes[::2], codes[1::2], strict=True)
    return head + bytes(low | high << 4 for low, high in pairs), index


def _soft_limit(value: float, threshold: float = 0.6, ceiling: float = 0.7) -> float:
    """Softly compress peaks above threshold without amplifying quiet audio."""
    mag = abs(value)
    if mag <= threshold:
        return value
    headroom = ceiling - threshold
    limited = threshold + headroom * math.tanh((mag - threshold) / headroom)
    return limited if value >= 0.0 else -limited


class _LiveAudioFilter:
    """Lightweight streaming filter for live microphone audio (no look-ahead)."""

    def __init__(self, rate: int = 16000, *, gain: float = 1.0) -> None:
        dt = 1.0 / max(1, rate)
        rc_hp = 1.0 / (2.0 * math.pi * 160.0)
        rc_lp = 1.0 / (2.0 * math.pi * 4500.0)
        self._alpha_hp = rc_hp / (rc_hp + dt)
        self._alpha_lp = dt / (rc_lp + dt)
        self._gain = gain
        self._hp_x = 0.0
        self._hp_y = 0.0
        self._lp_y = 0.0

    def process(self, pcm: bytes) -> bytes:
        """Apply high-pass, treble roll-off, optional gain, and soft peak limiting."""
        if not pcm:
            return pcm
        samples = array("h", pcm)
        if sys.byteorder == "big":
            samples.byteswap()
        alpha_hp = self._alpha_hp
        alpha_lp = self._alpha_lp
        gain = self._gain
        hp_x = self._hp_x
        hp_y = self._hp_y
        lp_y = self._lp_y
        for idx, raw in enumerate(samples):
            x = raw / 32768.0
            hp_y = alpha_hp * (hp_y + x - hp_x)
            hp_x = x
            lp_y += alpha_lp * (hp_y - lp_y)
            out = _soft_limit(lp_y * gain)
            samples[idx] = max(-32768, min(32767, round(out * 32767.0)))
        self._hp_x = hp_x
        self._hp_y = hp_y
        self._lp_y = lp_y
        if sys.byteorder == "big":
            samples.byteswap()
        return samples.tobytes()


def _measure_pcm(pcm: bytes) -> tuple[float, int]:
    """Return normalized peak amplitude (0..1) and clipped sample count."""
    if not pcm:
        return 0.0, 0
    samples = array("h", pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    peak = 0
    clipped = 0
    for sample in samples:
        mag = abs(sample)
        peak = max(peak, mag)
        if mag >= 32767:
            clipped += 1
    return peak / 32768.0, clipped


def _soft_start_pcm(pcm: bytes, rate: int) -> bytes:
    """Apply a 15 ms fade-in and fade-out (starting at zero) to avoid clicks."""
    if not pcm:
        return pcm
    samples = array("h", pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    fade = min(len(samples) // 2, max(1, int(rate * 0.015)))
    for i in range(fade):
        scale = i / fade
        samples[i] = round(samples[i] * scale)
        samples[-1 - i] = round(samples[-1 - i] * scale)
    if sys.byteorder == "big":
        samples.byteswap()
    return samples.tobytes()


def _prepare_spoken_pcm(pcm: bytes, rate: int) -> tuple[bytes, float, float, int]:
    """Filter, soft-start, and measure a decoded sentence PCM buffer off the event loop."""
    raw_peak, _ = _measure_pcm(pcm)
    filtered = _LiveAudioFilter(rate, gain=0.45).process(pcm)
    filtered = _soft_start_pcm(filtered, rate)
    filtered_peak, clipped = _measure_pcm(filtered)
    return filtered, raw_peak, filtered_peak, clipped


class CameraTalk:
    """One voice at one camera, live from a microphone or a spoken sentence."""

    def __init__(
        self,
        hass: HomeAssistant,
        speaker: Speaker,
        send: Callable[[dict[str, Any]], None] | None = None,
        owner: object = None,
        *,
        started: Callable[[], None] | None = None,
        ended: Callable[[], None] | None = None,
        on_phase: Callable[[str], None] | None = None,
        raise_errors: bool = False,
    ) -> None:
        self.hass = hass
        self.speaker = speaker
        self.send = send
        self.owner = owner
        self._started = started
        self._ended = ended
        self._on_phase = on_phase
        self._raise_errors = raise_errors
        self.phase = "open"
        self.packets: asyncio.Queue[bytes] = asyncio.Queue(maxsize=8)
        self.samples = 0
        self.rate = 0
        self._index = 0
        self._message = 0
        self._pending = b""
        self.expected_duration_s = 0.0
        self._packet_waits_s: list[float] = []
        self._live_packet_index = 0
        self._live_filter = _LiveAudioFilter(16000)
        self.sent_packets = 0
        self.dropped_packets = 0
        self.late_packets = 0

    @property
    def packet_wait_median_s(self) -> float:
        """Return median wait time for packet acknowledgements."""
        if not self._packet_waits_s:
            return 0.0
        return statistics.median(self._packet_waits_s)

    @property
    def packet_wait_max_s(self) -> float:
        """Return maximum wait time for packet acknowledgements."""
        if not self._packet_waits_s:
            return 0.0
        return max(self._packet_waits_s)

    @callback
    def feed(self, pcm: bytes) -> bool:
        """Queue one microphone packet; a full queue drops it."""
        if len(pcm) != PACKET:
            return False
        if self.packets.full():
            self.dropped_packets += 1
            return False
        self.packets.put_nowait(pcm)
        return True

    async def _open(self) -> None:
        wire, channel = self.speaker.wire, self.speaker.channel
        # A talk that ended without a stop would keep the camera busy.
        await self._close()
        # Limit the reply and use the same DTD-free parser as for TR-064.
        reply = await wire.send(ABILITY, channel)
        if len(reply) > 65536:
            raise ValueError("oversized speaker response")
        ability = parse_xml(reply)

        def text(name: str) -> str:
            return ability.findtext(f".//{name}") or ""

        samples, rate = int(text("lengthPerEncoder")), int(text("sampleRate"))
        if (
            text("audioType") != "adpcm"
            or not 64 <= samples <= 8192
            or samples % 4
            or not 8000 <= rate <= 48000
        ):
            raise ValueError("unsupported speaker format")
        self.samples, self.rate = samples, rate
        await wire.send(
            CONFIG,
            channel,
            body=SETUP.format(
                channel=channel,
                duplex=escape(text("duplex")),
                mode=escape(text("audioStreamMode")),
                rate=rate,
                samples=samples,
            ),
        )
        # Every audio message of one talk carries the same number.
        wire._mess_id = (wire._mess_id + 1) % (1 << 24)
        self._message = wire._mess_id << 8 | channel + 1

    def _encode_media(self, pcm: bytes) -> bytes:
        """Encode all whole blocks as IMA ADPCM and keep the remainder."""
        pcm = self._pending + pcm
        size = self.samples * 2
        whole = len(pcm) - len(pcm) % size
        self._pending = pcm[whole:]
        media = b""
        for start in range(0, whole, size):
            samples = array("h", pcm[start : start + size])
            if sys.byteorder == "big":
                samples.byteswap()
            block, self._index = encode_block(samples, self._index)
            length = (len(block) + 4).to_bytes(2, "little")
            media += (
                b"01wb"
                + length * 2
                + b"\x00\x01"
                + (self.samples // 4).to_bytes(2, "little")
                + block
                + bytes(-len(block) % 8)
            )
        return media

    async def _send_media(self, media: bytes, *, wait_ack: bool = True) -> None:
        """Send one encoded media chunk, awaiting ACK or using send_without_wait."""
        if not media:
            return
        wire, channel = self.speaker.wire, self.speaker.channel
        if wire._connection is None:
            raise ConnectionError
        extension = wire._aes_encrypt(EXTENSION.format(channel).encode())
        packet = (
            HEADER
            + AUDIO.to_bytes(4, "little")
            + (len(extension) + len(media)).to_bytes(4, "little")
            + self._message.to_bytes(4, "little")
            + b"\x00\x00\x14\x64"
            + len(extension).to_bytes(4, "little")
            + extension
            + media
        )
        if not wait_ack:
            await wire._connection.send_without_wait(packet, AUDIO)
            return
        t0 = self.hass.loop.time()
        await wire._connection.send(packet, AUDIO, self._message, channel)
        self._packet_waits_s.append(max(0.0, self.hass.loop.time() - t0))

    async def _write(self, pcm: bytes) -> None:
        """Send all whole blocks and keep the rest for the next call."""
        wait_ack = self._live_packet_index % ACK_EVERY == 0
        self._live_packet_index += 1
        await self._send_media(self._encode_media(pcm), wait_ack=wait_ack)

    def _set_phase(self, phase: str) -> None:
        self.phase = phase
        if self._on_phase is not None:
            self._on_phase(phase)

    async def _speak(self, audio: bytes) -> None:
        loop = self.hass.loop
        self._set_phase("decode")
        decode_t0 = loop.time()
        async with ffmpeg(
            self.hass,
            "-i",
            "pipe:0",
            "-t",
            str(SPOKEN_S),
            "-ar",
            str(self.rate),
            "-ac",
            "1",
            "-f",
            "s16le",
        ) as proc:
            pcm, _ = await proc.communicate(audio)
        decode_s = max(0.0, loop.time() - decode_t0)
        if not pcm:
            raise ValueError("no speech")
        pcm, raw_peak, filtered_peak, clipped = await self.hass.async_add_executor_job(
            _prepare_spoken_pcm, pcm, self.rate
        )
        size = self.samples * 2
        pcm += bytes(-len(pcm) % size)
        self.expected_duration_s = len(pcm) / 2 / self.rate
        buffered_s = 0.0
        prev_t = loop.time()
        packet_index = 0
        late_packets = 0
        self._set_phase("send")
        for start in range(0, len(pcm), size * 2):
            chunk = pcm[start : start + size * 2]
            media = self._encode_media(chunk)
            if not media:
                continue
            if packet_index == 0:
                prev_t = loop.time()
            wait_ack = packet_index % ACK_EVERY == 0
            await self._send_media(media, wait_ack=wait_ack)
            now = loop.time()
            dt = max(0.0, now - prev_t)
            prev_t = now
            pkt_s = len(chunk) / 2 / self.rate
            if packet_index == 0:
                if dt > pkt_s + 0.02:
                    late_packets += 1
                buffered_s = max(0.0, pkt_s - dt) if dt <= pkt_s else pkt_s
            else:
                underrun = buffered_s - dt
                if underrun < -0.02:
                    late_packets += 1
                buffered_s = max(0.0, underrun) + pkt_s
            if packet_index == 0 and self._started is not None:
                self._started()
            packet_index += 1
            sleep_s = max(0.0, buffered_s - SENTENCE_LEAD_S)
            if sleep_s > 0.0:
                await asyncio.sleep(sleep_s)
                after = loop.time()
                buffered_s = max(0.0, buffered_s - max(0.0, after - prev_t))
                prev_t = after
        # Stopping cuts off what the camera has not played yet.
        self._set_phase("drain")
        await asyncio.sleep(buffered_s + LEAD_S)
        _LOGGER.debug(
            "Reolink spoken sentence: duration=%.2fs decode=%.3fs raw_peak=%.3f "
            "peak=%.3f clipped=%d packets=%d late=%d ack_med=%.3fs ack_max=%.3fs",
            self.expected_duration_s,
            decode_s,
            raw_peak,
            filtered_peak,
            clipped,
            packet_index,
            late_packets,
            self.packet_wait_median_s,
            self.packet_wait_max_s,
        )
        if self._ended is not None:
            self._ended()

    async def _relay(self) -> None:
        packet_interval_s = PACKET / 2 / self.rate if self.rate else 0.128
        loop = self.hass.loop
        while True:
            try:
                async with asyncio.timeout(SILENCE_S):
                    packet = await self.packets.get()
            except TimeoutError:
                return
            filtered = self._live_filter.process(packet)
            t0 = loop.time()
            await self._write(filtered)
            if loop.time() - t0 > packet_interval_s:
                self.late_packets += 1
            self.sent_packets += 1

    async def run(self, audio: bytes | None) -> None:
        """Hold the speaker for one sentence, or until the card lets go."""
        phase = "ended"
        failed: Exception | None = None
        try:
            self._set_phase("open")
            async with asyncio.timeout(15):
                await self._open()
            if audio is None and self.rate != 16000:
                raise ValueError("unsupported microphone rate")
            if self.send is not None:
                self.send({"phase": "live"})
            if audio is None:
                self._set_phase("live")
                # Bound writes as well as waits for the next microphone packet.
                async with asyncio.timeout(MAX_TALK_S):
                    await self._relay()
            else:
                async with asyncio.timeout(SPOKEN_S + 15):
                    await self._speak(audio)
        except Exception as err:  # noqa: BLE001 - errors of the camera library
            phase = "failed"
            failed = err
            _LOGGER.warning(
                "Camera talk failed at %s (%s)",
                self.phase,
                redact_sensitive_text(type(err).__name__),
            )
        finally:
            if audio is None:
                _LOGGER.debug(
                    "Live camera talk packets: sent=%d dropped=%d late=%d",
                    self.sent_packets,
                    self.dropped_packets,
                    self.late_packets,
                )
            # Never send STOP to an unloaded or replaced Reolink client.
            if self._is_current_wire():
                await self._close()
        if self.send is not None:
            self.send({"phase": phase})
        if failed is not None and self._raise_errors:
            raise failed

    def _is_current_wire(self) -> bool:
        """Return True only while the entry is loaded with this exact wire."""
        if self.speaker.entry.state is not ConfigEntryState.LOADED:
            return False
        runtime = getattr(self.speaker.entry, "runtime_data", None)
        live_wire = getattr(
            getattr(getattr(runtime, "host", None), "api", None), "baichuan", None
        )
        return live_wire is None or live_wire is self.speaker.wire

    async def _close(self) -> None:
        try:
            async with asyncio.timeout(5):
                await self.speaker.wire.send(STOP, self.speaker.channel)
        except Exception as err:  # noqa: BLE001 - the camera may be gone
            _LOGGER.debug("Camera talk stop failed (%s)", type(err).__name__)


class ReolinkAudioSpeaker:
    """AudioSpeaker implementation using Reolink Baichuan CameraTalk."""

    def __init__(
        self,
        hass: HomeAssistant,
        speaker: Speaker,
        *,
        spec: dict[str, str] | None = None,
    ) -> None:
        self._hass = hass
        self._speaker = speaker
        self._spec = dict(spec) if spec is not None else None
        self._entity_id = speaker.entity_id
        self._entry_id = speaker.entry.entry_id
        self._channel = speaker.channel
        self.last_ended_at = 0.0
        self.last_expected_duration_s = 0.0
        self.last_packet_wait_median_s = 0.0
        self.last_packet_wait_max_s = 0.0
        self._on_phase: Callable[[str], None] | None = None

    def set_on_phase(self, callback_fn: Callable[[str], None] | None) -> None:
        """Observe fine-grained talkback sub-phases (open/decode/send/drain)."""
        self._on_phase = callback_fn

    def _current_speaker(self) -> Speaker:
        """Return the speaker if it still matches the original camera identity."""
        speaker = self._speaker
        if self._spec is not None:
            current = find_speaker(self._hass, self._spec)
            if (
                current is None
                or current.entity_id != self._entity_id
                or current.entry.entry_id != self._entry_id
                or current.channel != self._channel
            ):
                raise CameraUnavailableError("camera speaker unavailable")
            return current
        if speaker.entry.state is not ConfigEntryState.LOADED:
            raise CameraUnavailableError("camera speaker unavailable")
        runtime = getattr(speaker.entry, "runtime_data", None)
        live_wire = getattr(
            getattr(getattr(runtime, "host", None), "api", None), "baichuan", None
        )
        if live_wire is not None and live_wire is not speaker.wire:
            raise CameraUnavailableError("camera speaker unavailable")
        return speaker

    def ensure_bound(self) -> None:
        """Raise if the speaker disappeared or changed camera identity."""
        self._current_speaker()

    async def play(self, audio: bytes, started: Callable[[], None]) -> None:
        """Speak one TTS clip through CameraTalk and return after playback ends."""
        speaker = self._speaker = self._current_speaker()
        self.last_ended_at = 0.0
        self.last_expected_duration_s = 0.0
        self.last_packet_wait_median_s = 0.0
        self.last_packet_wait_max_s = 0.0

        def on_ended() -> None:
            self.last_ended_at = time.monotonic()

        talk = CameraTalk(
            self._hass,
            speaker,
            started=started,
            ended=on_ended,
            on_phase=self._on_phase,
            raise_errors=True,
        )
        talk_task = asyncio.create_task(talk.run(audio))
        reloaded = False

        @callback
        def _cancel_on_reload() -> None:
            nonlocal reloaded
            if speaker.entry.state is not ConfigEntryState.LOADED:
                reloaded = True
                if not talk_task.done():
                    talk_task.cancel()

        unsub = speaker.entry.async_on_state_change(_cancel_on_reload)
        try:
            await talk_task
        except asyncio.CancelledError as err:
            if not talk_task.done():
                talk_task.cancel()
                await asyncio.gather(talk_task, return_exceptions=True)
            current_task = asyncio.current_task()
            if reloaded and (current_task is None or not current_task.cancelling()):
                raise CameraUnavailableError("camera speaker unavailable") from err
            raise
        finally:
            unsub()
            self.last_expected_duration_s = talk.expected_duration_s
            self.last_packet_wait_median_s = talk.packet_wait_median_s
            self.last_packet_wait_max_s = talk.packet_wait_max_s
