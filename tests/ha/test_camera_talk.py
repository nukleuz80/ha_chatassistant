"""Speak through a camera of the Reolink integration."""

from __future__ import annotations

from array import array
import asyncio
import base64
from collections.abc import Iterator
from itertools import pairwise
import math
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser
from test_live_doorbell import _setup
from test_live_transcripts import _card

from custom_components.chatassistant import camera_talk, door_dialog
from custom_components.chatassistant.const import CONF_CAMERAS
from custom_components.chatassistant.door.audio import reolink
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

PICTURE = "camera.demo_yard"
ABILITY = (
    '<?xml version="1.0" encoding="UTF-8" ?><body><TalkAbility version="1.1">'
    "<duplexList><duplex>FDX</duplex></duplexList><audioStreamModeList>"
    "<audioStreamMode>followVideoStream</audioStreamMode></audioStreamModeList>"
    "<audioConfigList><audioConfig><audioType>{}</audioType>"
    "<sampleRate>16000</sampleRate><samplePrecision>16</samplePrecision>"
    "<lengthPerEncoder>1024</lengthPerEncoder><soundTrack>mono</soundTrack>"
    "</audioConfig></audioConfigList></TalkAbility></body>"
)


class FakeWire:
    """The camera connection of the Reolink library, without encryption."""

    def __init__(self) -> None:
        self._mess_id = 41
        self._connection: Any = SimpleNamespace(
            send=self.audio,
            send_without_wait=self.audio_no_wait,
        )
        self.commands: list[int] = []
        self.setup = ""
        self.blocks: list[bytes] = []
        self.numbers: set[int] = set()
        self.rate = 16000
        self.kind = "adpcm"
        self.ability = ABILITY
        self.broken = False

    def _aes_encrypt(self, body: bytes) -> bytes:
        return body

    async def send(
        self, cmd_id: int, channel: int | None = None, *, body: str = ""
    ) -> str:
        self.commands.append(cmd_id)
        if cmd_id == camera_talk.CONFIG:
            self.setup = body
        if cmd_id == camera_talk.ABILITY:
            return self.ability.format(self.kind).replace("16000", str(self.rate))
        return ""

    def _record_audio(self, data: bytes, cmd_id: int | None) -> None:
        if self.broken:
            raise ConnectionError("rtsp://user:secret@192.0.2.1")
        assert cmd_id == camera_talk.AUDIO
        assert data[:8] == b"\xf0\xde\xbc\x0a\xca\x00\x00\x00"
        assert int.from_bytes(data[8:12], "little") == len(data) - 24
        self.numbers.add(int.from_bytes(data[12:16], "little"))
        media = data[24 + int.from_bytes(data[20:24], "little") :]
        while media:
            assert media[:4] == b"01wb"
            length = int.from_bytes(media[4:6], "little") - 4
            assert int.from_bytes(media[10:12], "little") == 256
            self.blocks.append(media[12 : 12 + length])
            media = media[12 + length + -length % 8 :]

    async def audio(
        self, data: bytes, cmd_id: int, full_mess_id: int, channel: int | None = None
    ) -> None:
        self._record_audio(data, cmd_id)
        assert full_mess_id in self.numbers

    async def audio_no_wait(
        self, data: bytes, cmd_id: int | None = None, timeout: float = 5.0
    ) -> None:
        self._record_audio(data, cmd_id)


def _speaker(wire: FakeWire) -> camera_talk.Speaker:
    entry = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    return camera_talk.Speaker(PICTURE, wire, 0, entry)


def decode(blocks: list[bytes]) -> list[int]:
    """Decode IMA ADPCM the way the camera does."""
    out: list[int] = []
    for block in blocks:
        value = int.from_bytes(block[:2], "little", signed=True)
        index = block[2]
        for byte in block[4:]:
            for code in (byte & 15, byte >> 4):
                step = camera_talk.STEPS[index]
                change = step >> 3
                change += step if code & 4 else 0
                change += step >> 1 if code & 2 else 0
                change += step >> 2 if code & 1 else 0
                value += -change if code & 8 else change
                value = max(-32768, min(32767, value))
                index = max(0, min(88, index + camera_talk.INDEX[code & 7]))
                out.append(value)
    return out


async def _camera(
    hass: HomeAssistant, wire: FakeWire, state: ConfigEntryState | None = None
) -> str:
    entry = MockConfigEntry(domain="reolink", state=state or ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        host=SimpleNamespace(api=SimpleNamespace(baichuan=wire))
    )
    return (
        er.async_get(hass)
        .async_get_or_create("camera", "reolink", "demo_0_sub", config_entry=entry)
        .entity_id
    )


@pytest.fixture(autouse=True)
def entity(hass: HomeAssistant) -> Iterator[None]:
    """The Reolink camera entity knows its channel."""
    hass.data["camera"] = SimpleNamespace(
        get_entity=lambda _: SimpleNamespace(_channel=0)
    )
    yield
    # Home Assistant would load the real integration to unload it.
    for entry in hass.config_entries.async_entries("reolink"):
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def _talk_card(
    hass: HomeAssistant, hass_ws_client: Any, wire: FakeWire
) -> tuple[Any, str]:
    speaker = await _camera(hass, wire)
    hass.states.async_set(PICTURE, "idle")
    await _setup(
        hass,
        **{
            CONF_CAMERAS: [
                {"id": "demo", "camera_entity": PICTURE, "talk_entity": speaker},
                {"id": "silent", "camera_entity": PICTURE},
            ]
        },
    )
    return await _card(hass_ws_client, "st_demo_talk", "Demo"), speaker


def test_blocks_keep_the_voice() -> None:
    """A tone survives the camera's format, across block borders and at full level."""
    tone = array(
        "h", (int(20000 * math.sin(i * 2 * math.pi * 440 / 16000)) for i in range(4096))
    )
    index, blocks = 0, []
    for start in range(0, len(tone), 1024):
        block, index = camera_talk.encode_block(tone[start : start + 1024], index)
        assert len(block) == 516
        blocks.append(block)
    heard = decode(blocks)
    pairs = list(zip(tone, heard, strict=True))[200:]
    noise = sum((a - b) ** 2 for a, b in pairs)
    power = sum(a * a for a in tone[200:])
    assert noise < power / 300
    loud = array("h", [32767, -32768] * 512)
    assert len(camera_talk.encode_block(loud, 88)[0]) == 516


async def test_live_microphone(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """The station that opened the talk is heard until it lets go."""
    wire = FakeWire()
    card, _ = await _talk_card(hass, hass_ws_client, wire)
    reply = await card.cmd("chatassistant/cameras", station_id=card.station_id)
    cameras = {item["id"]: item for item in reply["result"]["cameras"]}
    assert cameras["demo"]["can_talk"] is True
    assert "can_talk" not in cameras["silent"]

    base = {"station_id": card.station_id, "camera_id": "demo"}
    pcm = base64.b64encode(array("h", [1000] * 2048).tobytes()).decode()
    early = await card.cmd("chatassistant/camera_talk_audio", **base, pcm=pcm)
    assert early["error"]["code"] == "rejected"
    started = await card.cmd("chatassistant/camera_talk", **base)
    assert started["success"], started
    busy = await card.cmd("chatassistant/camera_talk", **base)
    assert busy["error"]["code"] == "busy"
    other = await _card(hass_ws_client, "st_demo_other", "Other")
    refused = await other.cmd(
        "chatassistant/camera_talk_audio",
        station_id=other.station_id,
        camera_id="demo",
        pcm=pcm,
    )
    assert refused["error"]["code"] == "rejected"
    for _ in range(3):
        sent = await card.cmd("chatassistant/camera_talk_audio", **base, pcm=pcm)
        assert sent["success"]
    for invalid in ("?", "ä", "AAAA"):
        bad = await card.cmd("chatassistant/camera_talk_audio", **base, pcm=invalid)
        assert bad["error"]["code"] == "rejected"
    for _ in range(50):
        if len(wire.blocks) == 6:
            break
        await asyncio.sleep(0.01)
    assert len(wire.blocks) == 6
    assert wire.numbers == {42 << 8 | 1}
    assert "<duplex>FDX</duplex>" in wire.setup
    assert wire.commands == [11, 10, 201]

    await card.cmd("unsubscribe_events", subscription=started["id"])
    for _ in range(50):
        if wire.commands[-1] == camera_talk.STOP:
            break
        await asyncio.sleep(0.01)
    assert wire.commands == [11, 10, 201, 11]
    late = await card.cmd("chatassistant/camera_talk_audio", **base, pcm=pcm)
    assert late["error"]["code"] == "rejected"


async def test_only_with_control_of_the_camera(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_user: MockUser,
    hass_read_only_access_token: str,
) -> None:
    """Seeing the picture is not enough to speak."""
    wire = FakeWire()
    await _talk_card(hass, hass_ws_client, wire)
    hass_read_only_user.mock_policy(
        {"entities": {"entity_ids": {PICTURE: {"read": True}}}}
    )
    guest = await _card(
        hass_ws_client,
        "st_demo_guest",
        "Gast",
        access_token=hass_read_only_access_token,
    )
    reply = await guest.cmd("chatassistant/cameras", station_id=guest.station_id)
    demo = next(c for c in reply["result"]["cameras"] if c["id"] == "demo")
    assert "can_talk" not in demo
    refused = await guest.cmd(
        "chatassistant/camera_talk", station_id=guest.station_id, camera_id="demo"
    )
    assert refused["error"]["code"] == "unauthorized"
    assert wire.commands == []


async def test_spoken_sentence(hass: HomeAssistant) -> None:
    """A sentence is converted, paced and padded to whole blocks."""
    wire = FakeWire()
    phases: list[dict[str, Any]] = []
    speaker = _speaker(wire)
    talk = camera_talk.CameraTalk(hass, speaker, phases.append)

    class Proc:
        async def __aenter__(self) -> Any:
            pcm = array("h", [500] * 2500).tobytes()
            return SimpleNamespace(communicate=AsyncMock(return_value=(pcm, None)))

        async def __aexit__(self, *_: object) -> None:
            return None

    with patch.object(reolink, "ffmpeg", return_value=Proc()):
        await talk.run(b"wav")
    assert len(wire.blocks) == 3
    assert phases == [{"phase": "live"}, {"phase": "ended"}]
    assert wire.commands[-1] == camera_talk.STOP


async def test_radio_gap_is_not_heard(hass: HomeAssistant) -> None:
    """The camera has enough of a sentence in stock while an answer is late."""
    wire = FakeWire()
    loop = hass.loop
    arrived: list[tuple[float, int]] = []
    stopped: list[float] = []

    async def late(*args: Any) -> None:
        await wire.audio(*args)
        arrived.append((loop.time(), len(wire.blocks)))
        if len(arrived) == 10:
            await asyncio.sleep(0.8)

    async def send(cmd_id: int, *args: Any, **kwargs: Any) -> str:
        if cmd_id == camera_talk.STOP:
            stopped.append(loop.time())
        return await FakeWire.send(wire, cmd_id, *args, **kwargs)

    wire._connection.send = late
    proc = AsyncMock()
    proc.__aenter__.return_value.communicate.return_value = (bytes(2 * 16000 * 2), None)
    speaker = _speaker(wire)
    speaker.wire.send = send
    with patch.object(reolink, "ffmpeg", return_value=proc):
        await camera_talk.CameraTalk(hass, speaker, lambda _: None).run(b"wav")
    start = arrived[0][0]
    for (_, blocks), (after, _) in pairwise(arrived):
        assert blocks * 1024 / 16000 > after - start
    # The end is played before the talk is closed
    assert stopped[-1] - start > arrived[-1][1] * 1024 / 16000


@pytest.mark.parametrize("fault", ["format", "rate", "connection", "gone"])
async def test_camera_faults(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, fault: str
) -> None:
    """A fault ends the talk, releases the camera and logs no address."""
    wire = FakeWire()
    if fault == "format":
        wire.kind = "opus"
    elif fault == "rate":
        wire.rate = 8000
    elif fault == "connection":
        wire.broken = True
    else:
        wire._connection = None
    phases: list[dict[str, Any]] = []
    speaker = _speaker(wire)
    talk = camera_talk.CameraTalk(hass, speaker, phases.append)
    assert not talk.feed(b"short")
    assert talk.feed(bytes(camera_talk.PACKET))
    await talk.run(None)
    assert phases[-1] == {"phase": "failed"}
    assert wire.commands[-1] == camera_talk.STOP
    assert "secret" not in caplog.text


async def test_silent_microphone_ends(hass: HomeAssistant) -> None:
    """A card that vanished without a word does not hold the camera."""
    phases: list[dict[str, Any]] = []
    speaker = _speaker(FakeWire())
    with patch.object(reolink, "SILENCE_S", 0.01):
        await camera_talk.CameraTalk(hass, speaker, phases.append).run(None)
    assert phases == [{"phase": "live"}, {"phase": "ended"}]


async def test_speaker_needs_a_loaded_reolink_camera(hass: HomeAssistant) -> None:
    """Other cameras and an unloaded integration offer no speaker."""
    find = camera_talk.find_speaker
    assert find(hass, {"camera_entity": PICTURE}) is None
    down = await _camera(hass, FakeWire(), ConfigEntryState.SETUP_RETRY)
    assert find(hass, {"camera_entity": down}) is None
    entry = hass.config_entries.async_entries("reolink")[0]
    entry.mock_state(hass, ConfigEntryState.LOADED)
    found = find(hass, {"camera_entity": PICTURE, "talk_entity": down})
    assert found
    assert found.channel == 0
    entry.runtime_data = SimpleNamespace()
    assert find(hass, {"camera_entity": down}) is None


async def test_speech_output(hass: HomeAssistant) -> None:
    """The sentence uses the pipeline's voice; a missing voice is an error."""
    engine = SimpleNamespace(
        async_get_tts_audio=AsyncMock(return_value=("wav", b"x")),
        default_options={"audio_output": "mp3"},
    )
    pipeline = SimpleNamespace(tts_engine="tts.demo", tts_language="de", tts_voice="a")
    with (
        patch.object(door_dialog, "get_pipeline", return_value=pipeline) as get,
        patch.object(door_dialog, "get_speaker", return_value=engine),
    ):
        assert await camera_talk.synthesize(hass, "Hallo", "") == b"x"
        get.assert_called_once_with(hass, None)
        for chosen, used in (("quiet", "quiet"), ("preferred", None)):
            await camera_talk.synthesize(hass, "Hallo", chosen)
            get.assert_called_with(hass, used)
        engine.async_get_tts_audio.assert_awaited_with(
            "Hallo", "de", {"audio_output": "mp3", "voice": "a"}
        )
        engine.async_get_tts_audio.return_value = (None, None)
        with pytest.raises(ValueError, match="no speech"):
            await camera_talk.synthesize(hass, "Hallo", "")
        pipeline.tts_engine = None
        with pytest.raises(ValueError, match="no speech output"):
            await camera_talk.synthesize(hass, "Hallo", "")


async def test_text_without_speech_output(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Without a voice the card gets a clear failure and the camera stays silent."""
    wire = FakeWire()
    card, _ = await _talk_card(hass, hass_ws_client, wire)
    base = {"station_id": card.station_id, "camera_id": "demo"}
    with patch.object(camera_talk, "synthesize", side_effect=ValueError):
        started = await card.cmd("chatassistant/camera_talk", **base, text=" Hallo ")
        assert started["success"], started
        await hass.async_block_till_done()
    assert wire.commands == []
    again = await card.cmd("chatassistant/camera_talk", **base)
    assert again["success"], again


async def test_camera_uses_its_own_voice(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """The voice of the camera tab wins over the one of the door assistant."""
    card, _ = await _talk_card(hass, hass_ws_client, FakeWire())
    manager = hass.data["chatassistant"]["session_manager"]
    manager.doorbells.pipeline = "door"
    base = {"station_id": card.station_id, "camera_id": "demo"}
    for voice, used in (("", "door"), ("quiet", "quiet")):
        manager.cameras[0]["talk_pipeline"] = voice
        with patch.object(camera_talk, "synthesize", side_effect=ValueError) as tts:
            started = await card.cmd("chatassistant/camera_talk", **base, text="Hallo")
            assert started["success"], started
            await hass.async_block_till_done()
        tts.assert_called_once_with(hass, "Hallo", used)


async def test_same_speaker_and_reolink_reload(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """A second stream shares the lock. A reload releases it and the old wire."""
    wire = FakeWire()
    card, _ = await _talk_card(hass, hass_ws_client, wire)
    entry = hass.config_entries.async_entries("reolink")[0]
    alias = er.async_get(hass).async_get_or_create(
        "camera", "reolink", "demo_0_main", config_entry=entry
    )
    manager = hass.data["chatassistant"]["session_manager"]
    manager.cameras.append({"id": "other", "camera_entity": alias.entity_id})
    base = {"station_id": card.station_id, "camera_id": "demo"}
    started = await card.cmd("chatassistant/camera_talk", **base)
    assert started["success"]
    busy = await card.cmd(
        "chatassistant/camera_talk", station_id=card.station_id, camera_id="other"
    )
    assert busy["error"]["code"] == "busy"
    assert {"phase": "live"} in card.events
    entry.mock_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS)
    await hass.async_block_till_done()
    await card.drain()
    assert {"phase": "failed"} in card.events
    assert not manager.camera_talks
    assert wire.commands == [11, 10, 201]
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    replacement = FakeWire()
    entry.runtime_data.host.api.baichuan = replacement
    entry.mock_state(hass, ConfigEntryState.LOADED)
    again = await card.cmd("chatassistant/camera_talk", **base)
    assert again["success"]
    await card.cmd("unsubscribe_events", subscription=again["id"])
    assert replacement.commands == [11, 10, 201, 11]


@pytest.mark.parametrize("text", ["", "Hallo"])
async def test_chatassistant_unload_waits_for_talk(
    hass: HomeAssistant, hass_ws_client: Any, text: str
) -> None:
    """Unload stops the microphone or a pending synthesis before returning."""
    wire = FakeWire()
    card, _ = await _talk_card(hass, hass_ws_client, wire)
    entry = hass.config_entries.async_entries("chatassistant")[0]
    manager = entry.runtime_data.session_manager
    base = {"station_id": card.station_id, "camera_id": "demo"}
    if text:
        base["text"] = text
    with patch.object(camera_talk, "synthesize") as tts:

        async def wait_for_voice(*_: object) -> bytes:
            await asyncio.Event().wait()
            return b"wav"

        tts.side_effect = wait_for_voice
        started = await card.cmd("chatassistant/camera_talk", **base)
        assert started["success"]
        await card.drain()
        assert bool(tts.await_count) == bool(text)
        assert manager.camera_talks
        if text:
            pcm = base64.b64encode(bytes(camera_talk.PACKET)).decode()
            reply = await card.cmd(
                "chatassistant/camera_talk_audio",
                station_id=card.station_id,
                camera_id="demo",
                pcm=pcm,
            )
            assert reply["error"]["code"] == "rejected"
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert not manager.camera_talks
        assert wire.commands == ([] if text else [11, 10, 201, 11])
        await card.cmd("unsubscribe_events", subscription=started["id"])
        assert {"phase": "failed"} in card.events


async def test_partial_packets_and_failed_stop(hass: HomeAssistant) -> None:
    """Keep partial blocks and finish even if the camera goes away at stop."""
    wire = FakeWire()
    talk = camera_talk.CameraTalk(hass, _speaker(wire), lambda _: None)
    await talk._open()
    await talk._write(bytes(1024))
    assert not wire.blocks
    await talk._write(bytes(1024))
    assert len(wire.blocks) == 1
    with patch.object(wire, "send", side_effect=ConnectionError):
        await talk._close()


async def test_stalled_write_releases_speaker(hass: HomeAssistant) -> None:
    """A missing response during live audio cannot hold the channel forever."""
    wire = FakeWire()
    phases: list[dict[str, Any]] = []
    talk = camera_talk.CameraTalk(hass, _speaker(wire), phases.append)
    talk.feed(bytes(camera_talk.PACKET))

    async def stall(_: bytes) -> None:
        await asyncio.Event().wait()

    with (
        patch.object(reolink, "MAX_TALK_S", 0.02),
        patch.object(talk, "_write", side_effect=stall) as write,
    ):
        await talk.run(None)
    write.assert_awaited_once()
    assert phases[-1] == {"phase": "failed"}
    assert wire.commands[-1] == camera_talk.STOP


async def test_empty_conversion(hass: HomeAssistant) -> None:
    """An empty FFmpeg result must keep the sentence available for retry."""
    wire = FakeWire()
    phases: list[dict[str, Any]] = []
    talk = camera_talk.CameraTalk(hass, _speaker(wire), phases.append)
    with patch.object(reolink, "ffmpeg") as process:
        process.return_value.__aenter__.return_value.communicate.return_value = (
            b"",
            None,
        )
        await talk.run(b"invalid")
    assert phases[-1] == {"phase": "failed"}
    assert not wire.blocks
    assert wire.commands[-1] == camera_talk.STOP


@pytest.mark.parametrize("prefix", [" " * 65536, "<!DOCTYPE body>"])
async def test_invalid_speaker_reply(hass: HomeAssistant, prefix: str) -> None:
    """Reject document types and oversized replies before configuring audio."""
    wire = FakeWire()
    wire.ability = ABILITY.replace("<body>", prefix + "<body>")
    phases: list[dict[str, Any]] = []
    await camera_talk.CameraTalk(hass, _speaker(wire), phases.append).run(None)
    assert phases == [{"phase": "failed"}]
    assert wire.commands == [11, 10, 11]


async def test_live_microphone_slow_connection_no_drop_and_counters(
    hass: HomeAssistant,
) -> None:
    """Keep live packets without drops on slow ACKs and track counters."""
    wire = FakeWire()
    ack_calls = 0
    no_ack_calls = 0
    orig_send = wire._connection.send
    orig_no_wait = wire._connection.send_without_wait

    async def slow_send(
        data: bytes, cmd_id: int, full_mess_id: int, channel: int | None = None
    ) -> object:
        nonlocal ack_calls
        ack_calls += 1
        await asyncio.sleep(0.15)
        return await orig_send(data, cmd_id, full_mess_id, channel)

    async def fast_no_wait(
        data: bytes, cmd_id: int | None = None, timeout: float = 0.0
    ) -> object:
        nonlocal no_ack_calls
        no_ack_calls += 1
        return await orig_no_wait(data, cmd_id, timeout)

    wire._connection.send = slow_send
    wire._connection.send_without_wait = fast_no_wait
    phases: list[dict[str, Any]] = []
    talk = camera_talk.CameraTalk(hass, _speaker(wire), phases.append)
    with patch.object(reolink, "SILENCE_S", 0.05):
        task = hass.async_create_task(talk.run(None))
        for _ in range(10):
            assert talk.feed(bytes(camera_talk.PACKET))
            await asyncio.sleep(0.02)
        await task
    assert phases == [{"phase": "live"}, {"phase": "ended"}]
    assert talk.sent_packets == 10
    assert talk.dropped_packets == 0
    assert talk.late_packets >= 1
    assert ack_calls == 2
    assert no_ack_calls == 8
    assert len(wire.blocks) == 20

    # Queue overflow increments dropped_packets
    talk2 = camera_talk.CameraTalk(hass, _speaker(wire))
    for _ in range(8):
        assert talk2.feed(bytes(camera_talk.PACKET))
    assert not talk2.feed(bytes(camera_talk.PACKET))
    assert talk2.dropped_packets == 1


def test_live_audio_filter_highpass_treble_limiter_and_silence() -> None:
    """Live audio filter removes rumble/hiss, limits peaks, and never boosts silence."""
    flt = reolink._LiveAudioFilter(16000)
    assert flt.process(b"") == b""
    assert flt.process(bytes(4096)) == bytes(4096)

    quiet = array("h", [40] * 2048)
    quiet_out = array("h", flt.process(quiet.tobytes()))
    assert max(abs(x) for x in quiet_out) <= 40

    loud = array("h", [32767 if i % 2 == 0 else -32768 for i in range(2048)])
    loud_out = array("h", reolink._LiveAudioFilter(16000).process(loud.tobytes()))
    assert max(abs(x) for x in loud_out) <= int(0.7 * 32767) + 1

    def _sine_rms(freq_hz: float) -> float:
        pcm = array(
            "h",
            [
                int(10000 * math.sin(2.0 * math.pi * freq_hz * i / 16000))
                for i in range(2048)
            ],
        )
        out = array("h", reolink._LiveAudioFilter(16000).process(pcm.tobytes()))
        return math.sqrt(sum(x * x for x in out[256:]) / (len(out) - 256))

    assert _sine_rms(500.0) > _sine_rms(40.0) * 2.0
    assert _sine_rms(500.0) > _sine_rms(7000.0) * 1.3


async def test_reolink_speak_uses_live_filter_paces_and_logs(
    hass: HomeAssistant, caplog
) -> None:
    """Spoken sentences use _LiveAudioFilter (no WARM), pace cleanly, and log metrics."""
    from contextlib import asynccontextmanager
    import logging

    from custom_components.chatassistant.door.audio import reolink

    wire = FakeWire()
    speaker = _speaker(wire)
    ffmpeg_args: list[tuple[object, ...]] = []

    # 1.6 seconds of hot 500 Hz tone at 16 kHz (amplitude ~0.95)
    hot_pcm = array(
        "h",
        [
            int(31000 * math.sin(2.0 * math.pi * 500.0 * i / 16000))
            for i in range(25600)
        ],
    ).tobytes()

    @asynccontextmanager
    async def fake_ffmpeg(_hass, *args):
        ffmpeg_args.append(args)
        yield SimpleNamespace(communicate=AsyncMock(return_value=(hot_pcm, b"")))

    sleeps: list[float] = []
    clock = [100.0]

    async def record_sleep(delay: float) -> None:
        sleeps.append(delay)
        clock[0] += delay

    talk = camera_talk.CameraTalk(hass, speaker, raise_errors=True)
    with (
        caplog.at_level(
            logging.DEBUG, logger="custom_components.chatassistant.door.audio.reolink"
        ),
        patch.object(reolink, "ffmpeg", side_effect=fake_ffmpeg),
        patch.object(reolink.asyncio, "sleep", side_effect=record_sleep),
        patch.object(hass.loop, "time", side_effect=lambda: clock[0]),
    ):
        await talk.run(b"fake-tts-audio")

    # Decode only — no WARM filter chain (no atempo/acompressor/makeup=2)
    assert ffmpeg_args and "-af" not in ffmpeg_args[0]
    assert len(sleeps) >= 4
    assert sum(1 for s in sleeps[:-1] if s > 0.0) >= 2
    # Debug telemetry logged without spoken text
    assert "Reolink spoken sentence:" in caplog.text
    assert "clipped=0" in caplog.text
    assert "late=0" in caplog.text
    # First encoded block starts with silent lead-in (zero sample) to prevent click
    assert wire.blocks[0][:2] == b"\x00\x00"
    # Lower gain keeps sentence peak clearly below 0.5
    filtered = array("h", reolink._LiveAudioFilter(16000, gain=0.45).process(hot_pcm))
    assert max(abs(x) for x in filtered) / 32768.0 < 0.5

    # Startup stall recovery: one delayed initial ACK counts only once, not on later packets
    caplog.clear()
    clock[0] = 200.0
    wire2 = FakeWire()
    send_count = 0
    orig_audio = wire2._connection.send

    async def slow_first_audio(*args, **kwargs):
        nonlocal send_count
        send_count += 1
        if send_count == 1:
            clock[0] += 0.5
        return await orig_audio(*args, **kwargs)

    wire2._connection.send = slow_first_audio
    talk2 = camera_talk.CameraTalk(hass, _speaker(wire2), raise_errors=True)
    with (
        caplog.at_level(
            logging.DEBUG, logger="custom_components.chatassistant.door.audio.reolink"
        ),
        patch.object(reolink, "ffmpeg", side_effect=fake_ffmpeg),
        patch.object(reolink.asyncio, "sleep", side_effect=record_sleep),
        patch.object(hass.loop, "time", side_effect=lambda: clock[0]),
    ):
        await talk2.run(b"fake-tts-audio")
    assert "late=1 " in caplog.text


async def test_reolink_speak_off_loop_clock_and_phase_timeout(
    hass: HomeAssistant, caplog
) -> None:
    """Spoken PCM filtering runs off-loop; first ACK does not shift end; phase is logged."""
    from contextlib import asynccontextmanager
    import logging

    from custom_components.chatassistant.door import dialog as _dialog
    from custom_components.chatassistant.door.audio import reolink
    from custom_components.chatassistant.door.audio.base import CameraUnavailableError
    from custom_components.chatassistant.doorbell import DoorbellManager, DoorVisit
    from homeassistant.config_entries import ConfigEntryState

    wire = FakeWire()
    speaker = _speaker(wire)
    hot_pcm = array(
        "h",
        [
            int(20000 * math.sin(2.0 * math.pi * 500.0 * i / 16000))
            for i in range(32000)
        ],
    ).tobytes()

    @asynccontextmanager
    async def fake_ffmpeg(_hass, *args):
        yield SimpleNamespace(communicate=AsyncMock(return_value=(hot_pcm, b"")))

    fake_clock = 100.0
    ended_at = 0.0
    orig_exec = hass.async_add_executor_job
    exec_targets: list[object] = []

    async def spy_exec(target, *args):
        exec_targets.append(target)
        return await orig_exec(target, *args)

    async def fake_sleep(delay: float) -> None:
        nonlocal fake_clock
        fake_clock += delay

    orig_send = wire._connection.send

    async def slow_first_ack(data, cmd_id, full_mess_id, channel=None):
        nonlocal fake_clock
        if cmd_id == reolink.AUDIO and not wire.blocks:
            fake_clock += 0.03
        return await orig_send(data, cmd_id, full_mess_id, channel)

    wire._connection.send = slow_first_ack

    def mark_ended() -> None:
        nonlocal ended_at
        ended_at = fake_clock

    talk = reolink.CameraTalk(
        hass,
        speaker,
        ended=mark_ended,
        raise_errors=True,
    )

    with (
        caplog.at_level(
            logging.DEBUG, logger="custom_components.chatassistant.door.audio.reolink"
        ),
        patch.object(hass, "async_add_executor_job", side_effect=spy_exec),
        patch.object(hass.loop, "time", side_effect=lambda: fake_clock),
        patch.object(reolink, "ffmpeg", side_effect=fake_ffmpeg),
        patch.object(reolink.asyncio, "sleep", side_effect=fake_sleep),
    ):
        await talk.run(b"fake-tts-audio")

    assert reolink._prepare_spoken_pcm in exec_targets
    assert "late=0" in caplog.text
    # First 0.03s ACK wait must NOT shift playback end past started + duration + LEAD_S.
    assert abs((ended_at - 100.0) - (talk.expected_duration_s + reolink.LEAD_S)) < 0.02

    # Phase attribution on timeout + Reolink reload abort.
    entry = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        host=SimpleNamespace(api=SimpleNamespace(baichuan=wire))
    )
    reload_speaker = reolink.Speaker(PICTURE, wire, 0, entry)
    audio_sp = reolink.ReolinkAudioSpeaker(hass, reload_speaker)

    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure(
        {
            "doorbell_profiles": [
                {
                    "id": "p",
                    "trigger": {"entity_id": "binary_sensor.r"},
                    "live": {"camera_entity": PICTURE},
                }
            ]
        }
    )[0]
    visit = DoorVisit(manager, profile, "ev")
    manager.visit = visit
    try:
        dlg = _dialog.Dialog(visit)
        dlg.first = False
        dlg.pipeline = SimpleNamespace(
            tts_engine="tts.test", tts_language="de", tts_voice=None
        )
        dlg.t = {"bot": "Bot"}
        manager.dialog = dlg

        with (
            patch.object(dlg, "synthesize", AsyncMock(return_value=b"wav")),
            patch.object(
                reolink.CameraTalk, "_open", AsyncMock(side_effect=TimeoutError)
            ),
            pytest.raises(TimeoutError),
        ):
            await dlg.say(audio_sp, "Hallo")
        assert dlg.stage == "reply/talkback/open"

        # Reload mid-play raises CameraUnavailableError without waiting for timeout.
        gate = asyncio.Event()

        async def blocked_open(_self):
            await gate.wait()

        with patch.object(reolink.CameraTalk, "_open", blocked_open):
            play_task = asyncio.create_task(audio_sp.play(b"wav", lambda: None))
            await asyncio.sleep(0.01)
            entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
            with pytest.raises(CameraUnavailableError):
                await asyncio.wait_for(play_task, timeout=1.0)
    finally:
        visit.stop()
        visit.auto.cancel()
        visit.deadline.cancel()
        await manager.unload()
    assert visit.auto.cancelled()
    assert visit.deadline.cancelled()


async def test_reolink_radio_pause_reload_between_speaks_and_door_pair_phase(
    hass: HomeAssistant,
) -> None:
    """Radio pauses do not cut off tails, reloads switch wires, and DoorAudioPair reports phase."""
    from contextlib import asynccontextmanager

    from custom_components.chatassistant.door import dialog as _dialog
    from custom_components.chatassistant.door.audio import registry, reolink
    from custom_components.chatassistant.doorbell import DoorbellManager, DoorVisit

    # 1) Long radio pause mid-sentence must not cut off remaining audio tail (1.5s clip, 1.6s stall at 9th packet).
    wire = FakeWire()
    speaker = _speaker(wire)
    hot_pcm = array(
        "h",
        [
            int(18000 * math.sin(2.0 * math.pi * 500.0 * i / 16000))
            for i in range(24000)
        ],
    ).tobytes()

    @asynccontextmanager
    async def fake_ffmpeg(_hass, *args):
        yield SimpleNamespace(communicate=AsyncMock(return_value=(hot_pcm, b"")))

    fake_clock = 100.0
    ended_at = 0.0
    pause_end = 0.0
    orig_send = wire._connection.send

    async def stalled_mid_ack(data, cmd_id, full_mess_id, channel=None):
        nonlocal fake_clock, pause_end
        if cmd_id == reolink.AUDIO and not pause_end and len(wire.blocks) >= 16:
            fake_clock += 1.6
            pause_end = fake_clock
        return await orig_send(data, cmd_id, full_mess_id, channel)

    wire._connection.send = stalled_mid_ack

    async def fake_sleep(delay: float) -> None:
        nonlocal fake_clock
        fake_clock += delay

    def mark_end() -> None:
        nonlocal ended_at
        ended_at = fake_clock

    talk = reolink.CameraTalk(
        hass,
        speaker,
        ended=mark_end,
        raise_errors=True,
    )
    with (
        patch.object(hass.loop, "time", side_effect=lambda: fake_clock),
        patch.object(reolink, "ffmpeg", side_effect=fake_ffmpeg),
        patch.object(reolink.asyncio, "sleep", side_effect=fake_sleep),
    ):
        await talk.run(b"fake-tts-audio")

    assert pause_end > 100.0
    # After the 1.6s mid-sentence radio pause at the 9th packet, drain must still play the remaining 0.512s tail + LEAD_S.
    assert ended_at >= pause_end + 0.5 + reolink.LEAD_S

    # 2) Full Reolink reload between two announcements switches to the new wire, and DoorAudioPair forwards phase.
    wire1 = FakeWire()
    cam_id = await _camera(hass, wire1)
    reolink_entry = hass.config_entries.async_entries("reolink")[0]
    dummy_listener = SimpleNamespace(
        set_playing=MagicMock(),
        listen=AsyncMock(return_value=(b"", 0.0)),
    )

    @asynccontextmanager
    async def fake_stream_listener(*_a, **_kw):
        yield dummy_listener

    async def no_sleep(_delay: float) -> None:
        return None

    manager = DoorbellManager(hass, lambda *_: 0)
    profile = manager.configure(
        {
            "doorbell_profiles": [
                {
                    "id": "p_reload",
                    "trigger": {"entity_id": "binary_sensor.r"},
                    "live": {"camera_entity": cam_id},
                }
            ]
        }
    )[0]
    visit = DoorVisit(manager, profile, "ev2")
    visit.auto.cancel()
    visit.deadline.cancel()
    manager.visit = visit
    try:
        dlg = _dialog.Dialog(visit)
        dlg.first = False
        dlg.pipeline = SimpleNamespace(
            tts_engine="tts.test", tts_language="de", tts_voice=None
        )
        dlg.t = {"bot": "Bot"}
        manager.dialog = dlg

        with (
            patch.object(registry, "open_stream_listener", fake_stream_listener),
            patch.object(reolink, "ffmpeg", side_effect=fake_ffmpeg),
            patch.object(reolink.asyncio, "sleep", side_effect=no_sleep),
            patch.object(dlg, "synthesize", AsyncMock(return_value=b"wav")),
        ):
            async with registry.open_door_audio(
                hass, {"camera_entity": cam_id}
            ) as door_audio:
                await door_audio.play(b"wav1", lambda: None)
                sent_before = len(wire1.blocks)
                assert sent_before > 0

                wire2 = FakeWire()
                reolink_entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
                reolink_entry.runtime_data = SimpleNamespace(
                    host=SimpleNamespace(api=SimpleNamespace(baichuan=wire2))
                )
                reolink_entry.mock_state(hass, ConfigEntryState.LOADED)

                await door_audio.play(b"wav2", lambda: None)
                assert len(wire2.blocks) > 0
                assert len(wire1.blocks) == sent_before

                with (
                    patch.object(
                        reolink.CameraTalk, "_open", AsyncMock(side_effect=TimeoutError)
                    ),
                    pytest.raises(TimeoutError),
                ):
                    await dlg.say(door_audio, "Hallo")
                assert dlg.stage == "reply/talkback/open"
    finally:
        visit.stop()
        await manager.unload()


async def test_reolink_late_first_packet_no_stale_stop_and_bounded_pacing(
    hass: HomeAssistant,
) -> None:
    """Late first packet keeps drain, replaced wire gets no STOP, and post-pause pacing stays bounded."""
    from contextlib import asynccontextmanager

    from custom_components.chatassistant.door.audio import reolink

    # 1) Late first packet (1.6s ACK stall on packet 0) still drains full packet duration + LEAD_S
    wire = FakeWire()
    entry = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        host=SimpleNamespace(api=SimpleNamespace(baichuan=wire))
    )
    speaker = reolink.Speaker(PICTURE, wire, 0, entry)
    one_pkt_pcm = array(
        "h",
        [int(15000 * math.sin(2.0 * math.pi * 500.0 * i / 16000)) for i in range(2048)],
    ).tobytes()

    @asynccontextmanager
    async def one_pkt_ffmpeg(_hass, *args):
        yield SimpleNamespace(communicate=AsyncMock(return_value=(one_pkt_pcm, b"")))

    fake_clock = 100.0
    ended_at = 0.0
    orig_send = wire._connection.send

    async def slow_pkt0(data, cmd_id, full_mess_id, channel=None):
        nonlocal fake_clock
        if cmd_id == reolink.AUDIO and not wire.blocks:
            fake_clock += 1.6
        return await orig_send(data, cmd_id, full_mess_id, channel)

    wire._connection.send = slow_pkt0

    async def fake_sleep(delay: float) -> None:
        nonlocal fake_clock
        fake_clock += delay

    def mark_end() -> None:
        nonlocal ended_at
        ended_at = fake_clock

    talk = reolink.CameraTalk(hass, speaker, ended=mark_end, raise_errors=True)
    with (
        patch.object(hass.loop, "time", side_effect=lambda: fake_clock),
        patch.object(reolink, "ffmpeg", side_effect=one_pkt_ffmpeg),
        patch.object(reolink.asyncio, "sleep", side_effect=fake_sleep),
    ):
        await talk.run(b"wav")
    assert ended_at >= 101.6 + 0.128 + reolink.LEAD_S - 0.005

    # 2) Finished reload before finally: old wire must NOT receive STOP
    old_wire = FakeWire()
    new_wire = FakeWire()
    entry2 = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry2.add_to_hass(hass)
    entry2.runtime_data = SimpleNamespace(
        host=SimpleNamespace(api=SimpleNamespace(baichuan=old_wire))
    )
    old_speaker = reolink.Speaker(PICTURE, old_wire, 0, entry2)
    talk2 = reolink.CameraTalk(hass, old_speaker, raise_errors=False)

    async def reload_during_speak(_audio: bytes) -> None:
        old_wire.commands.clear()
        entry2.mock_state(hass, ConfigEntryState.NOT_LOADED)
        entry2.runtime_data = SimpleNamespace(
            host=SimpleNamespace(api=SimpleNamespace(baichuan=new_wire))
        )
        entry2.mock_state(hass, ConfigEntryState.LOADED)

    with patch.object(talk2, "_speak", side_effect=reload_during_speak):
        await talk2.run(b"wav")
    assert reolink.STOP not in old_wire.commands

    # 3) Longer clip with 2.5s mid-sentence radio pause resumes bounded pacing (sleeps after refill)
    wire3 = FakeWire()
    entry3 = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry3.add_to_hass(hass)
    entry3.runtime_data = SimpleNamespace(
        host=SimpleNamespace(api=SimpleNamespace(baichuan=wire3))
    )
    speaker3 = reolink.Speaker(PICTURE, wire3, 0, entry3)
    long_pcm = array(
        "h",
        [int(15000 * math.sin(2.0 * math.pi * 500.0 * i / 16000)) for i in range(48000)],
    ).tobytes()

    @asynccontextmanager
    async def long_ffmpeg(_hass, *args):
        yield SimpleNamespace(communicate=AsyncMock(return_value=(long_pcm, b"")))

    fake_clock = 100.0
    stalled = False
    post_pause_sleeps: list[float] = []
    orig_send3 = wire3._connection.send

    async def stall_pkt8(data, cmd_id, full_mess_id, channel=None):
        nonlocal fake_clock, stalled
        if cmd_id == reolink.AUDIO and not stalled and len(wire3.blocks) >= 16:
            stalled = True
            fake_clock += 2.5
        return await orig_send3(data, cmd_id, full_mess_id, channel)

    wire3._connection.send = stall_pkt8

    async def record_sleep(delay: float) -> None:
        nonlocal fake_clock
        if stalled:
            post_pause_sleeps.append(delay)
        fake_clock += delay

    talk3 = reolink.CameraTalk(hass, speaker3, raise_errors=True)
    with (
        patch.object(hass.loop, "time", side_effect=lambda: fake_clock),
        patch.object(reolink, "ffmpeg", side_effect=long_ffmpeg),
        patch.object(reolink.asyncio, "sleep", side_effect=record_sleep),
    ):
        await talk3.run(b"wav")
    assert stalled
    # Must pace packets after refilling SENTENCE_LEAD_S (not blast the entire tail with 0 sleep)
    assert len(post_pause_sleeps) >= 3
    assert max(post_pause_sleeps[:-1]) <= 0.2


async def test_reolink_dialog_never_switches_speaker_camera(hass: HomeAssistant) -> None:
    """A running dialog stays bound to its original (entity_id, entry_id, channel)."""
    from custom_components.chatassistant.door.audio import reolink
    from custom_components.chatassistant.door.audio.base import CameraUnavailableError

    entry_a = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry_a.add_to_hass(hass)
    entry_b = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry_b.add_to_hass(hass)
    wire_a1 = FakeWire()
    wire_a2 = FakeWire()
    wire_b = FakeWire()
    speaker_a1 = reolink.Speaker(PICTURE, wire_a1, 0, entry_a)
    speaker_a2 = reolink.Speaker(PICTURE, wire_a2, 0, entry_a)
    speaker_other_channel = reolink.Speaker(PICTURE, wire_a2, 1, entry_a)
    speaker_other_entry = reolink.Speaker(PICTURE, wire_b, 0, entry_b)
    speaker_other_entity = reolink.Speaker("camera.other_yard", wire_a2, 0, entry_a)

    adapter = reolink.ReolinkAudioSpeaker(
        hass, speaker_a1, spec={"camera_entity": PICTURE}
    )

    # Same camera reloaded with a new wire is allowed
    with (
        patch.object(reolink, "find_speaker", return_value=speaker_a2),
        patch.object(reolink.CameraTalk, "run", AsyncMock()) as run_mock,
    ):
        await adapter.play(b"hello", lambda: None)
    run_mock.assert_awaited_once()

    # Different channel, config entry, or entity must be refused
    for replacement in (
        speaker_other_channel,
        speaker_other_entry,
        speaker_other_entity,
    ):
        with (
            patch.object(reolink, "find_speaker", return_value=replacement),
            patch.object(reolink.CameraTalk, "run", AsyncMock()) as run_mock,
            pytest.raises(CameraUnavailableError),
        ):
            await adapter.play(b"hello", lambda: None)
        run_mock.assert_not_awaited()
        with (
            patch.object(reolink, "find_speaker", return_value=replacement),
            pytest.raises(CameraUnavailableError),
        ):
            adapter.ensure_bound()


async def test_stream_listener_never_switches_camera_on_reconnect(
    hass: HomeAssistant,
) -> None:
    """Listener aborts reconnect if entry or channel changed; allows same-camera reload."""
    from contextlib import asynccontextmanager

    from custom_components.chatassistant.door.audio import stream
    from custom_components.chatassistant.door.audio.base import CameraUnavailableError

    entry_a = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry_a.add_to_hass(hass)
    entry_b = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry_b.add_to_hass(hass)
    reg = er.async_get(hass)
    reg.async_get_or_create("camera", "reolink", "cam_uid", config_entry=entry_a)
    cam_ent_id = reg.async_get_entity_id("camera", "reolink", "cam_uid")
    assert cam_ent_id is not None

    cam_state = SimpleNamespace(_channel=0)
    hass.data["camera"] = SimpleNamespace(get_entity=lambda _eid: cam_state)
    chunk = b"\x00" * stream.PCM_CHUNK_BYTES

    def _make_open(change_fn=None, gate: asyncio.Event | None = None):
        opens = 0

        @asynccontextmanager
        async def fake_open(_hass: HomeAssistant, _url: str):
            nonlocal opens
            opens += 1
            reader = asyncio.StreamReader()
            if opens == 1:
                reader.feed_data(chunk)
                reader.feed_eof()
            else:
                if gate is not None:
                    await gate.wait()
                if change_fn is not None:
                    change_fn()
                reader.feed_data(b"\x01" * stream.PCM_CHUNK_BYTES)
            yield SimpleNamespace(returncode=0, kill=lambda: None, wait=AsyncMock()), reader

        return fake_open

    # 1) Entry changed across reconnect -> abort with CameraUnavailableError
    def switch_entry() -> None:
        reg.async_update_entity(cam_ent_id, config_entry_id=entry_b.entry_id)

    gate1 = asyncio.Event()
    with (
        patch.object(stream, "get_stream_url", AsyncMock(return_value="rtsp://a/1")),
        patch.object(stream, "open_stream_ffmpeg", side_effect=_make_open(switch_entry, gate1)),
    ):
        listener = stream.StreamAudioListener(hass, cam_ent_id)
        await listener.start()
        try:
            _, first = await listener.next_chunk()
            assert first == chunk
            gate1.set()
            with pytest.raises(CameraUnavailableError, match="entry changed"):
                await listener.next_chunk()
        finally:
            gate1.set()
            await listener.close()

    # Reset back to entry_a for channel test
    reg.async_update_entity(cam_ent_id, config_entry_id=entry_a.entry_id)
    cam_state._channel = 0

    # 2) Channel changed across reconnect -> abort with CameraUnavailableError
    def switch_channel() -> None:
        cam_state._channel = 1

    gate2 = asyncio.Event()
    with (
        patch.object(stream, "get_stream_url", AsyncMock(return_value="rtsp://a/1")),
        patch.object(stream, "open_stream_ffmpeg", side_effect=_make_open(switch_channel, gate2)),
    ):
        listener = stream.StreamAudioListener(hass, cam_ent_id)
        await listener.start()
        try:
            _, first = await listener.next_chunk()
            assert first == chunk
            gate2.set()
            with pytest.raises(CameraUnavailableError, match="channel changed"):
                await listener.next_chunk()
        finally:
            gate2.set()
            await listener.close()

    # 3) Same entry and channel across reconnect -> allowed
    cam_state._channel = 0
    with (
        patch.object(stream, "get_stream_url", AsyncMock(return_value="rtsp://a/1")),
        patch.object(stream, "open_stream_ffmpeg", side_effect=_make_open(None)),
    ):
        listener = stream.StreamAudioListener(hass, cam_ent_id)
        await listener.start()
        try:
            _, first = await listener.next_chunk()
            _, second = await listener.next_chunk()
            assert first == chunk
            assert second == b"\x01" * stream.PCM_CHUNK_BYTES
        finally:
            await listener.close()
