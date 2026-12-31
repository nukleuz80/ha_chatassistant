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
import sys
from typing import Any, Protocol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from . import door_dialog
from .door_audio import ffmpeg
from .privacy import redact_sensitive_text
from .speech import voice_options
from .tr064 import parse_xml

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
        raise_errors: bool = False,
    ) -> None:
        self.hass = hass
        self.speaker = speaker
        self.send = send
        self.owner = owner
        self._started = started
        self._raise_errors = raise_errors
        self.packets: asyncio.Queue[bytes] = asyncio.Queue(maxsize=8)
        self.samples = 0
        self.rate = 0
        self._index = 0
        self._message = 0
        self._pending = b""

    @callback
    def feed(self, pcm: bytes) -> bool:
        """Queue one microphone packet; a full queue drops it."""
        if len(pcm) != PACKET or self.packets.full():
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

    async def _write(self, pcm: bytes) -> None:
        """Send all whole blocks and keep the rest for the next call."""
        wire, channel = self.speaker.wire, self.speaker.channel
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
        if not media:
            return
        if wire._connection is None:
            raise ConnectionError
        extension = wire._aes_encrypt(EXTENSION.format(channel).encode())
        await wire._connection.send(
            HEADER
            + AUDIO.to_bytes(4, "little")
            + (len(extension) + len(media)).to_bytes(4, "little")
            + self._message.to_bytes(4, "little")
            + b"\x00\x00\x14\x64"
            + len(extension).to_bytes(4, "little")
            + extension
            + media,
            AUDIO,
            self._message,
            channel,
        )

    async def _speak(self, audio: bytes) -> None:
        async with ffmpeg(
            self.hass,
            "-i",
            "pipe:0",
            "-t",
            str(SPOKEN_S),
            "-af",
            WARM,
            "-ar",
            str(self.rate),
            "-ac",
            "1",
            "-f",
            "s16le",
        ) as proc:
            pcm, _ = await proc.communicate(audio)
        if not pcm:
            raise ValueError("no speech")
        size = self.samples * 2
        pcm += bytes(-len(pcm) % size)
        loop = self.hass.loop
        started = loop.time()
        first = True
        for start in range(0, len(pcm), size * 2):
            await self._write(pcm[start : start + size * 2])
            if first:
                first = False
                if self._started is not None:
                    self._started()
            # Stay a little ahead of the speaker, never seconds.
            due = started + (start + size * 2) / 2 / self.rate - SENTENCE_LEAD_S
            await asyncio.sleep(max(0.0, due - loop.time()))
        # Stopping cuts off what the camera has not played yet.
        await asyncio.sleep(SENTENCE_LEAD_S + LEAD_S)

    async def _relay(self) -> None:
        while True:
            try:
                async with asyncio.timeout(SILENCE_S):
                    packet = await self.packets.get()
            except TimeoutError:
                return
            await self._write(packet)

    async def run(self, audio: bytes | None) -> None:
        """Hold the speaker for one sentence, or until the card lets go."""
        phase = "ended"
        failed: Exception | None = None
        try:
            async with asyncio.timeout(10):
                await self._open()
            if audio is None and self.rate != 16000:
                raise ValueError("unsupported microphone rate")
            if self.send is not None:
                self.send({"phase": "live"})
            if audio is None:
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
                "Camera talk failed (%s)",
                redact_sensitive_text(type(err).__name__),
            )
        finally:
            # Never reconnect an old Reolink client during its unload.
            if self.speaker.entry.state is ConfigEntryState.LOADED:
                await self._close()
        if self.send is not None:
            self.send({"phase": phase})
        if failed is not None and self._raise_errors:
            raise failed

    async def _close(self) -> None:
        try:
            async with asyncio.timeout(5):
                await self.speaker.wire.send(STOP, self.speaker.channel)
        except Exception as err:  # noqa: BLE001 - the camera may be gone
            _LOGGER.debug("Camera talk stop failed (%s)", type(err).__name__)


async def synthesize(hass: HomeAssistant, text: str, pipeline_id: str) -> bytes:
    """Speak a sentence with the door pipeline, else Home Assistant's default."""
    pipeline = door_dialog.get_pipeline(
        hass, None if pipeline_id in ("", "preferred") else pipeline_id
    )
    if not pipeline.tts_engine or not pipeline.tts_language:
        raise ValueError("no speech output")
    engine = door_dialog.get_speaker(hass, pipeline.tts_engine)
    options = voice_options(engine, pipeline.tts_voice)
    async with asyncio.timeout(15):
        _, audio = await engine.async_get_tts_audio(
            text, pipeline.tts_language, options
        )
    if not audio:
        raise ValueError("no speech")
    return audio
