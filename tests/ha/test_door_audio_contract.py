"""Shared contract tests for all door audio adapters, media_player, and registry."""

from __future__ import annotations

from array import array
import asyncio
from collections.abc import Iterator
from contextlib import asynccontextmanager
from io import BytesIO
import math
import shutil
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
import wave

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from test_camera_talk import FakeWire

from custom_components.chatassistant.door.audio import (
    RATE,
    AudioCapabilities,
    AudioListener,
    AudioSpeaker,
    CameraUnavailableError,
    DoorAudio,
    MediaPlayerUnavailableError,
    eufy,
    media_player,
    reolink,
    stream,
)
from custom_components.chatassistant.door.audio.media_player import (
    SUPPORT_ANNOUNCE,
    MediaPlayerAudioSpeaker,
)
from custom_components.chatassistant.door.audio.registry import (
    capabilities_for,
    open_door_audio,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.network import NoURLAvailableError
from homeassistant.setup import async_setup_component

CAMERA_ENTITY = "camera.demo_door"
MEDIA_ENTITY = "media_player.door_speaker"
STREAM_URL = "rtsp://camuser:supersecret@192.0.2.10:554/sub"


def _wav_bytes(duration_s: float = 0.1) -> bytes:
    buf = BytesIO()
    frames = int(RATE * duration_s)
    samples = array("h", [500] * frames)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(RATE)
        wf.writeframes(samples.tobytes())
    return buf.getvalue()


def _f32_chunk(amplitude: float, samples: int = 1024) -> bytes:
    import struct

    return struct.pack(
        f"<{samples}f",
        *(amplitude * math.sin(i * 2 * math.pi * 440 / RATE) for i in range(samples)),
    )


def _silence_chunk(samples: int = 1024) -> bytes:
    return b"\x00" * (samples * 4)


@pytest.fixture(autouse=True)
def camera_component(hass: HomeAssistant) -> Iterator[None]:
    """Provide camera entity lookup for Reolink tests."""
    hass.config.components.add("camera")
    hass.data["camera"] = SimpleNamespace(
        get_entity=lambda _: SimpleNamespace(_channel=0)
    )
    yield
    for entry in hass.config_entries.async_entries("reolink"):
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def _register_reolink(hass: HomeAssistant) -> str:
    entry = MockConfigEntry(domain="reolink", state=ConfigEntryState.LOADED)
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        host=SimpleNamespace(api=SimpleNamespace(baichuan=FakeWire()))
    )
    return (
        er.async_get(hass)
        .async_get_or_create("camera", "reolink", "demo_door_sub", config_entry=entry)
        .entity_id
    )


@pytest.mark.parametrize(
    "kind", ["eufy", "reolink", "media_player_announce", "media_player_timer"]
)
async def test_speaker_contract(hass: HomeAssistant, kind: str) -> None:
    """Every AudioSpeaker calls started() and returns only after speech finishes."""
    started_calls: list[bool] = []
    audio_bytes = _wav_bytes(0.05)

    if kind == "eufy":
        ws = MagicMock()
        ws.closed = False
        messages: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

        async def send_json(data: dict[str, Any]) -> None:
            cmd = data["command"]
            messages.put_nowait(
                {
                    "type": "result",
                    "messageId": data["messageId"],
                    "success": True,
                    "result": {},
                }
            )
            if cmd == "device.start_talkback":
                messages.put_nowait(
                    {
                        "type": "event",
                        "event": {
                            "source": "device",
                            "serialNumber": "s",
                            "event": "talkback started",
                        },
                    }
                )
            elif cmd == "device.stop_talkback":
                messages.put_nowait(
                    {
                        "type": "event",
                        "event": {
                            "source": "device",
                            "serialNumber": "s",
                            "event": "talkback stopped",
                        },
                    }
                )

        ws.send_json = send_json
        ws.receive_json = messages.get
        speaker: AudioSpeaker = eufy.Eufy(hass, ws, "s")
        with patch.object(
            eufy, "encode", AsyncMock(return_value=[b"\xff\xf1\x50\x80\x00\x1f\xfc"])
        ):
            await speaker.play(audio_bytes, lambda: started_calls.append(True))

    elif kind == "reolink":
        entity_id = await _register_reolink(hass)
        found = reolink.find_speaker(hass, {"camera_entity": entity_id})
        assert found is not None
        speaker = reolink.ReolinkAudioSpeaker(hass, found)

        @asynccontextmanager
        async def fake_ffmpeg(*_a: Any, **_k: Any) -> Any:
            yield SimpleNamespace(
                communicate=AsyncMock(
                    return_value=(array("h", [500] * 2048).tobytes(), None)
                )
            )

        with (
            patch.object(reolink, "ffmpeg", side_effect=fake_ffmpeg),
            patch.object(reolink, "SENTENCE_LEAD_S", 0.01),
            patch.object(reolink, "LEAD_S", 0.01),
        ):
            await speaker.play(audio_bytes, lambda: started_calls.append(True))

    else:
        features = SUPPORT_ANNOUNCE if kind == "media_player_announce" else 0
        hass.states.async_set(MEDIA_ENTITY, "idle", {"supported_features": features})
        calls: list[dict[str, Any]] = []

        async def fake_play_media(call: Any) -> None:
            calls.append(dict(call.data))
            if kind == "media_player_announce":
                hass.states.async_set(
                    MEDIA_ENTITY, "playing", {"supported_features": features}
                )
                hass.loop.call_later(
                    0.02,
                    hass.states.async_set,
                    MEDIA_ENTITY,
                    "idle",
                    {"supported_features": features},
                )

        assert await async_setup_component(hass, "http", {"http": {}})
        hass.services.async_register("media_player", "play_media", fake_play_media)
        hass.config.internal_url = "http://127.0.0.1:8123"
        speaker = MediaPlayerAudioSpeaker(hass, MEDIA_ENTITY, reserve_s=0.02)
        await speaker.play(audio_bytes, lambda: started_calls.append(True))
        assert bool(calls[0].get("announce")) is (kind == "media_player_announce")

    assert started_calls == [True]


@pytest.mark.parametrize("kind", ["eufy", "stream"])
async def test_listener_contract(hass: HomeAssistant, kind: str) -> None:
    """Every AudioListener returns (pcm16, stamp) on speech and (b'', 0.0) on silence."""
    chunks = [_f32_chunk(0.3) for _ in range(3)] + [_silence_chunk() for _ in range(12)]

    if kind == "eufy":
        ws = MagicMock()
        ws.closed = False
        dev = eufy.Eufy(hass, ws, "s")
        reader = asyncio.StreamReader()
        for c in chunks:
            reader.feed_data(c)
        reader.feed_eof()

        @asynccontextmanager
        async def fake_decoded(_fmt: str) -> Any:
            yield reader

        with patch.object(dev, "decoded_audio", side_effect=fake_decoded):
            listener: AudioListener = dev
            pcm, stamp = await listener.listen(2)
            assert pcm and len(pcm) % 2 == 0
            assert stamp > 0.0
    else:
        reader = asyncio.StreamReader()
        for c in chunks:
            reader.feed_data(c)

        @asynccontextmanager
        async def fake_ffmpeg(_hass: HomeAssistant, _url: str) -> Any:
            yield (
                SimpleNamespace(
                    returncode=0, kill=lambda: None, wait=AsyncMock(return_value=0)
                ),
                reader,
            )

        with (
            patch.dict(
                "sys.modules",
                {
                    "homeassistant.components.camera": SimpleNamespace(
                        async_get_stream_source=AsyncMock(return_value=STREAM_URL)
                    )
                },
            ),
            patch.object(stream, "open_stream_ffmpeg", side_effect=fake_ffmpeg),
        ):
            async with stream.open_stream_listener(
                hass, CAMERA_ENTITY, echo_tail_s=0.0, stream_delay_s=0.0
            ) as st:
                listener = st
                assert await listener.listen(0) == (b"", 0.0)
                pcm, stamp = await listener.listen(2)
                assert pcm and len(pcm) % 2 == 0
                assert stamp > 0.0


async def test_media_player_edge_cases(hass: HomeAssistant) -> None:
    """MediaPlayerAudioSpeaker handles missing/unavailable players, mp3 ffmpeg, and errors."""
    speaker = MediaPlayerAudioSpeaker(hass, MEDIA_ENTITY, reserve_s=0.01)
    with pytest.raises(ValueError, match="no speech"):
        await speaker.play(b"", lambda: None)

    with pytest.raises(MediaPlayerUnavailableError):
        await speaker.play(_wav_bytes(), lambda: None)

    hass.states.async_set(MEDIA_ENTITY, "unavailable")
    with pytest.raises(MediaPlayerUnavailableError):
        await speaker.play(_wav_bytes(), lambda: None)

    # Missing hass.http fails cleanly instead of handing out an unserved URL
    hass.states.async_set(MEDIA_ENTITY, "idle", {"supported_features": 0})
    with pytest.raises(MediaPlayerUnavailableError, match="http component"):
        await speaker.play(_wav_bytes(), lambda: None)

    assert await async_setup_component(hass, "http", {"http": {}})
    # Non-WAV audio uses ffmpeg s16le -> wave.open to build a valid WAV header
    hass.config.internal_url = "http://127.0.0.1:8123"
    hass.states.async_set(MEDIA_ENTITY, "idle", {"supported_features": 0})
    hass.services.async_register("media_player", "play_media", AsyncMock())

    @asynccontextmanager
    async def fake_ffmpeg(*_a: Any, **_k: Any) -> Any:
        yield SimpleNamespace(
            communicate=AsyncMock(return_value=(bytes(RATE * 2 // 10), None))
        )

    with patch.object(media_player, "ffmpeg", side_effect=fake_ffmpeg):
        await speaker.play(b"ID3-mp3-data", lambda: None)

    # NoURLAvailableError fails cleanly instead of returning a relative path
    with (
        patch.object(media_player, "get_url", side_effect=NoURLAvailableError),
        pytest.raises(MediaPlayerUnavailableError),
    ):
        await speaker.play(_wav_bytes(), lambda: None)

    # play_media failure raises MediaPlayerUnavailableError
    hass.services.async_register(
        "media_player", "play_media", AsyncMock(side_effect=RuntimeError("boom"))
    )
    with pytest.raises(MediaPlayerUnavailableError):
        await speaker.play(_wav_bytes(), lambda: None)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
async def test_media_player_real_ffmpeg_builds_accurate_wav_header(
    hass: HomeAssistant,
) -> None:
    """Real ffmpeg converts non-WAV audio via s16le into a valid bounded WAV."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=0.25",
        "-f",
        "au",
        "pipe:1",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    au_bytes, _ = await proc.communicate()
    assert proc.returncode == 0 and au_bytes

    wav_bytes, duration_s = await media_player._to_wav_and_duration(hass, au_bytes)
    assert 0.2 <= duration_s <= 0.35
    with wave.open(BytesIO(wav_bytes), "rb") as wav_in:
        assert wav_in.getnframes() > 0
        assert wav_in.getnframes() < RATE
        assert 0.2 <= wav_in.getnframes() / wav_in.getframerate() <= 0.35


async def test_media_player_unauthenticated_clip_fetch_and_cleanup(
    hass: HomeAssistant, hass_client_no_auth: Any
) -> None:
    """Speaker fetches temporary WAV without auth during play, and gets 404 after."""
    assert await async_setup_component(hass, "http", {"http": {}})
    hass.config.internal_url = "http://127.0.0.1:8123"
    hass.states.async_set(MEDIA_ENTITY, "idle", {"supported_features": 0})
    wav_data = _wav_bytes(0.05)
    client = await hass_client_no_auth()
    fetched_url = ""
    fetched_body = b""
    fetched_type = ""

    async def fake_play_media(call: Any) -> None:
        nonlocal fetched_url, fetched_body, fetched_type
        fetched_url = str(call.data["media_content_id"])
        assert fetched_url.startswith(
            "http://127.0.0.1:8123/api/chatassistant/door_tts/"
        )
        path = "/" + fetched_url.split(":8123/", 1)[1]
        resp = await client.get(path)
        assert resp.status == 200
        fetched_type = resp.content_type
        fetched_body = await resp.read()

    hass.services.async_register("media_player", "play_media", fake_play_media)
    speaker = MediaPlayerAudioSpeaker(hass, MEDIA_ENTITY, reserve_s=0.0)
    await speaker.play(wav_data, lambda: None)

    assert fetched_type == "audio/wav"
    assert fetched_body == wav_data
    after = await client.get("/" + fetched_url.split(":8123/", 1)[1])
    assert after.status == 404


async def test_registry_capabilities_and_open_door_audio(hass: HomeAssistant) -> None:
    """Registry selects the right adapters and reports accurate capabilities."""
    assert capabilities_for(
        hass, {"adapter": "eufy", "url": "ws://x", "serial": "s"}
    ) == AudioCapabilities(can_hear=True, can_speak=True, half_duplex=True)

    reolink_entity = await _register_reolink(hass)
    assert capabilities_for(
        hass, {"camera_entity": reolink_entity}
    ) == AudioCapabilities(can_hear=True, can_speak=True, half_duplex=True)

    hass.states.async_set(
        MEDIA_ENTITY, "idle", {"supported_features": SUPPORT_ANNOUNCE}
    )
    assert capabilities_for(
        hass, {"camera_entity": CAMERA_ENTITY, "speaker_entity": MEDIA_ENTITY}
    ) == AudioCapabilities(
        can_hear=True, can_speak=True, half_duplex=True, supports_announce=True
    )

    assert capabilities_for(
        hass, {"camera_entity": CAMERA_ENTITY}
    ) == AudioCapabilities(can_hear=True, can_speak=False, half_duplex=True)
    assert capabilities_for(hass, {}) == AudioCapabilities(
        can_hear=False, can_speak=False
    )

    with pytest.raises(CameraUnavailableError):
        async with open_door_audio(hass, {}):
            pass

    # Combine stream listener + media_player speaker via registry
    reader = asyncio.StreamReader()
    reader.feed_data(_silence_chunk())

    @asynccontextmanager
    async def fake_ffmpeg(_hass: HomeAssistant, _url: str) -> Any:
        yield (
            SimpleNamespace(
                returncode=0, kill=lambda: None, wait=AsyncMock(return_value=0)
            ),
            reader,
        )

    assert await async_setup_component(hass, "http", {"http": {}})
    hass.config.internal_url = "http://127.0.0.1:8123"
    hass.services.async_register("media_player", "play_media", AsyncMock())
    with (
        patch.dict(
            "sys.modules",
            {
                "homeassistant.components.camera": SimpleNamespace(
                    async_get_stream_source=AsyncMock(return_value=STREAM_URL)
                )
            },
        ),
        patch.object(stream, "open_stream_ffmpeg", side_effect=fake_ffmpeg),
    ):
        async with open_door_audio(
            hass,
            {
                "camera_entity": CAMERA_ENTITY,
                "speaker_entity": MEDIA_ENTITY,
                "echo_tail_s": 0.0,
                "stream_delay_s": 0.0,
            },
        ) as pair:
            door_proto: DoorAudio = pair
            await door_proto.play(_wav_bytes(0.02), lambda: None)
            reader.feed_data(_f32_chunk(0.3))
            reader.feed_data(_f32_chunk(0.3))
            for _ in range(12):
                reader.feed_data(_silence_chunk())
            pcm, stamp = await door_proto.listen(2)
            assert pcm and stamp > 0.0
