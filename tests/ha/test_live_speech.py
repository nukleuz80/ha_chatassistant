"""Real speech through the card's streaming protocol into a real STT engine.

Needs vosk with a German model and a 16 kHz mono s16le recording of speech:
    VOSK_MODEL=/path/vosk-model-small-de-0.15 SPEECH_PCM=/path/speech.pcm pytest tests/ha
Skipped otherwise. The recording is streamed in 100 ms binary messages exactly
like the card does (``[handler_id] + PCM``), Vosk runs as a legacy STT provider.
"""
from __future__ import annotations

from collections.abc import AsyncIterable
import json
import os
from pathlib import Path
from typing import Any

import pytest

from homeassistant.components import stt
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockPlatform,
    mock_platform,
)

MODEL = os.environ.get("VOSK_MODEL", "")
PCM = os.environ.get("SPEECH_PCM", "")
pytestmark = pytest.mark.skipif(
    not (MODEL and PCM and Path(MODEL).is_dir() and Path(PCM).is_file()),
    reason="VOSK_MODEL / SPEECH_PCM not given",
)


class VoskProvider(stt.Provider):
    """Offline German speech recognition."""

    name = "Vosk"

    def __init__(self) -> None:
        import vosk  # noqa: PLC0415

        vosk.SetLogLevel(-1)
        self._model = vosk.Model(MODEL)

    supported_languages = ["de-DE"]
    supported_formats = [stt.AudioFormats.WAV]
    supported_codecs = [stt.AudioCodecs.PCM]
    supported_bit_rates = [stt.AudioBitRates.BITRATE_16]
    supported_sample_rates = [stt.AudioSampleRates.SAMPLERATE_16000]
    supported_channels = [stt.AudioChannels.CHANNEL_MONO]

    async def async_process_audio_stream(
        self, metadata: stt.SpeechMetadata, stream: AsyncIterable[bytes]
    ) -> stt.SpeechResult:
        import vosk  # noqa: PLC0415

        rec = vosk.KaldiRecognizer(self._model, 16000)
        async for chunk in stream:
            rec.AcceptWaveform(chunk)
        text = json.loads(rec.FinalResult()).get("text", "")
        return stt.SpeechResult(text, stt.SpeechResultState.SUCCESS)


async def test_spoken_sentence_becomes_transcript(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    hass.config.language = "de"
    hass.config.country = "DE"
    provider = VoskProvider()

    async def async_get_engine(hass: HomeAssistant, config: Any, discovery_info: Any = None) -> stt.Provider:
        return provider

    platform = MockPlatform()
    platform.async_get_engine = async_get_engine
    mock_platform(hass, "vosk.stt", platform)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "stt", {"stt": {"platform": "vosk"}})
    entry = MockConfigEntry(
        domain="chatassistant",
        data={},
        options={"stt_engine": "vosk", "save_transcripts": True, "ai_summary": False},
        unique_id="chatassistant",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    ws = await hass_ws_client()
    await ws.send_json({"id": 1, "type": "chatassistant/stt/info"})
    info = await ws.receive_json()
    assert info["result"]["available"] and info["result"]["engine"] == "vosk", info

    await ws.send_json({"id": 2, "type": "chatassistant/stt/stream", "language": "de-DE"})
    assert (await ws.receive_json())["success"]
    ready = (await ws.receive_json())["event"]
    assert ready["type"] == "ready", ready
    prefix = bytes([ready["handler_id"]])

    audio = Path(PCM).read_bytes()
    for start in range(0, len(audio), 3200):  # 100 ms, as the card sends it
        await ws.send_bytes(prefix + audio[start : start + 3200])
    await ws.send_bytes(prefix)

    result = (await ws.receive_json())["event"]
    assert result["type"] == "result", result
    text = result["text"].lower()
    print("Erkannt:", result["text"], result["seconds"], "s")
    assert "milchreis" in text and "zimt" in text, text
    assert result["seconds"] > 3

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
