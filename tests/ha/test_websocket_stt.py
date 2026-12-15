from __future__ import annotations

import asyncio
from collections.abc import AsyncIterable, AsyncIterator
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.typing import (
    MockHAClientWebSocket,
    WebSocketGenerator,
)
from test_live_reconnect import _setup
from test_transcription import FakeSTT, add_fake_stt

from custom_components.chatassistant import transcription, websocket_stt
from custom_components.chatassistant.messenger.base import MessengerError
from custom_components.chatassistant.transcription import (
    BYTES_PER_SECOND,
    Transcriber,
    TranscriptionError,
)
from homeassistant.components import stt
from homeassistant.core import HomeAssistant

stt_entity = pytest.fixture(add_fake_stt, name="stt_entity")

STREAM = "chatassistant/stt/stream"
VOICE_MESSAGE = {
    "type": "chatassistant/messenger/transcribe",
    "module": "matrix",
    "chat_id": "test-chat",
    "message_id": 42,
}


@pytest.fixture
async def stt_runtime(hass: HomeAssistant) -> AsyncIterator[Transcriber]:
    entry = await _setup(hass)
    yield entry.runtime_data.transcriber
    assert await hass.config_entries.async_unload(entry.entry_id)


async def receive_event(ws: MockHAClientWebSocket, msg_id: int) -> dict[str, Any]:
    event = await ws.receive_json(timeout=3)
    assert (event["id"], event["type"]) == (msg_id, "event"), event
    return event["event"]


async def open_stream(ws: MockHAClientWebSocket, msg_id: int, entity: FakeSTT) -> bytes:
    await ws.send_json({"id": msg_id, "type": STREAM, "language": "en-GB"})
    response = await ws.receive_json(timeout=3)
    assert (response["id"], response["type"], response["success"]) == (
        msg_id,
        "result",
        True,
    ), response
    event = await receive_event(ws, msg_id)
    assert event == {
        "type": "ready",
        "handler_id": event["handler_id"],
        "engine": entity.entity_id,
        "language": "en-GB",
    }
    assert 1 <= event["handler_id"] <= 255
    return bytes([event["handler_id"]])


async def unsubscribe_stream(
    ws: MockHAClientWebSocket, msg_id: int, stream_id: int
) -> None:
    await ws.send_json(
        {"id": msg_id, "type": "unsubscribe_events", "subscription": stream_id}
    )
    result = await ws.receive_json(timeout=3)
    assert (result["id"], result["type"], result["success"]) == (msg_id, "result", True)


async def test_stt_websocket_info_and_stream_without_engine(
    stt_runtime: Transcriber, hass_ws_client: WebSocketGenerator
) -> None:
    ws = await hass_ws_client()
    await ws.send_json({"id": 1, "type": "chatassistant/stt/info"})
    info = await ws.receive_json(timeout=3)
    assert info["success"]
    assert info["result"]["available"] is False
    assert info["result"]["error"] == "no_engine"

    await ws.send_json({"id": 2, "type": STREAM})
    response = await ws.receive_json(timeout=3)
    assert response["id"] == 2
    assert response["success"] is False
    assert response["error"]["code"] == "no_engine"


async def test_stream_binary_frames_and_end_marker(
    stt_entity: FakeSTT, stt_runtime: Transcriber, hass_ws_client: WebSocketGenerator
) -> None:
    ws = await hass_ws_client()
    await ws.send_json({"id": 1, "type": "chatassistant/stt/info"})
    info = await ws.receive_json(timeout=3)
    assert info["success"]
    assert info["result"]["available"] is True
    assert info["result"]["engine"] == stt_entity.entity_id
    assert info["result"]["max_seconds"] == websocket_stt.STREAM_MAX_SECONDS

    header = await open_stream(ws, 2, stt_entity)
    first, second = b"\x01\x00" * 1600, b"\x02\x00" * 1600
    await ws.send_bytes(header + first)
    await ws.send_bytes(header + second)
    await ws.send_bytes(header)
    assert await receive_event(ws, 2) == {
        "type": "result",
        "text": "Test speech",
        "seconds": 0.2,
    }
    assert stt_entity.audio == [[first, second]]
    await unsubscribe_stream(ws, 3, 2)


@pytest.mark.parametrize(
    "crosses_limit",
    [
        False,
        pytest.param(
            True,
            marks=pytest.mark.xfail(
                strict=True,
                raises=AssertionError,
                reason="The frame that crosses the duration limit is not truncated",
            ),
        ),
    ],
)
async def test_stream_stops_at_duration_limit(
    stt_entity: FakeSTT,
    stt_runtime: Transcriber,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
    crosses_limit: bool,
) -> None:
    monkeypatch.setattr(websocket_stt, "STREAM_MAX_SECONDS", 1)
    allow_read = asyncio.Event()
    process_audio = stt_entity.async_process_audio_stream

    async def controlled_read(
        metadata: stt.SpeechMetadata, stream: AsyncIterable[bytes]
    ) -> stt.SpeechResult:
        await allow_read.wait()
        return await process_audio(metadata, stream)

    monkeypatch.setattr(stt_entity, "async_process_audio_stream", controlled_read)
    ws = await hass_ws_client()
    header = await open_stream(ws, 1, stt_entity)
    first = b"\x01\x00" * 8000
    second = b"\x02\x00" * (9600 if crosses_limit else 8000)
    await ws.send_bytes(header + first)
    await ws.send_bytes(header + second)
    await ws.send_bytes(header + b"\x03\x00" * 1600)
    # A pong confirms all frames were processed before the provider reads the queue.
    await ws.send_json({"id": 2, "type": "ping"})
    assert await ws.receive_json(timeout=3) == {"id": 2, "type": "pong"}
    allow_read.set()

    result = await receive_event(ws, 1)
    await unsubscribe_stream(ws, 3, 1)
    assert (result["type"], result["text"]) == ("result", "Test speech")
    assert result["seconds"] == 1.0
    assert stt_entity.audio == [[first, second[: BYTES_PER_SECOND - len(first)]]]


async def test_idle_stream_finishes_without_end_marker(
    stt_entity: FakeSTT,
    stt_runtime: Transcriber,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(websocket_stt, "STREAM_IDLE_TIMEOUT", 0)
    stt_entity.process.return_value = stt.SpeechResult(
        None, stt.SpeechResultState.SUCCESS
    )
    ws = await hass_ws_client()
    await open_stream(ws, 1, stt_entity)
    assert await receive_event(ws, 1) == {"type": "result", "text": "", "seconds": 0.0}
    assert stt_entity.audio == [[]]
    await unsubscribe_stream(ws, 2, 1)


@pytest.mark.parametrize("code", ["engine_failed", "timeout"])
async def test_stream_failure_releases_slot(
    stt_entity: FakeSTT,
    stt_runtime: Transcriber,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
    code: str,
) -> None:
    monkeypatch.setattr(transcription, "STREAMS_PER_CONNECTION", 1)
    if code == "timeout":
        monkeypatch.setattr(
            stt_runtime, "async_transcribe_stream", AsyncMock(side_effect=TimeoutError)
        )
    else:
        stt_entity.process.return_value = stt.SpeechResult(
            None, stt.SpeechResultState.ERROR
        )
    ws = await hass_ws_client()
    for msg_id in (1, 3):
        header = await open_stream(ws, msg_id, stt_entity)
        if code != "timeout":
            await ws.send_bytes(header)
        assert await receive_event(ws, msg_id) == {"type": "error", "code": code}
        await unsubscribe_stream(ws, msg_id + 1, msg_id)


@pytest.mark.parametrize("disconnect", [False, True])
async def test_stream_cancellation_releases_slot(
    stt_entity: FakeSTT,
    stt_runtime: Transcriber,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
    disconnect: bool,
) -> None:
    monkeypatch.setattr(transcription, "STREAMS_PER_CONNECTION", 1)
    started, cancelled = asyncio.Event(), asyncio.Event()

    async def blocked_provider(_metadata: stt.SpeechMetadata) -> stt.SpeechResult:
        started.set()
        try:
            await asyncio.Future()
        finally:
            cancelled.set()

    stt_entity.process.side_effect = blocked_provider
    ws = await hass_ws_client()
    header = await open_stream(ws, 1, stt_entity)
    await ws.send_bytes(header)
    await asyncio.wait_for(started.wait(), 3)

    await ws.send_json({"id": 2, "type": STREAM})
    response = await ws.receive_json(timeout=3)
    assert response["id"] == 2
    assert response["success"] is False
    assert response["error"]["code"] == "too_many_streams"

    if disconnect:
        await ws.close()
    else:
        await unsubscribe_stream(ws, 3, 1)
    await asyncio.wait_for(cancelled.wait(), 3)
    if disconnect:
        assert not stt_runtime._streams
    else:
        await open_stream(ws, 4, stt_entity)
        await unsubscribe_stream(ws, 5, 4)


@pytest.mark.parametrize(
    ("outcome", "code", "message"),
    [
        ("Test speech", None, None),
        (
            TranscriptionError("not_found", "Message removed"),
            "not_found",
            "Message removed",
        ),
        (TimeoutError(), "timeout", "Speech-to-text took too long"),
        (MessengerError("Upload unavailable"), "messenger_error", "Upload unavailable"),
        (OSError("Simulated download detail"), "media_error", "OSError"),
    ],
)
async def test_messenger_transcription_websocket_results(
    stt_runtime: Transcriber,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
    outcome: str | Exception,
    code: str | None,
    message: str | None,
) -> None:
    transcribe = (
        AsyncMock(side_effect=outcome)
        if isinstance(outcome, Exception)
        else AsyncMock(return_value=outcome)
    )
    monkeypatch.setattr(stt_runtime, "async_transcribe_message", transcribe)
    ws = await hass_ws_client()
    await ws.send_json({"id": 1, **VOICE_MESSAGE})
    response = await ws.receive_json(timeout=3)
    assert (response["id"], response["type"]) == (1, "result")
    if code is None:
        assert response["success"] is True
        assert response["result"] == {"text": outcome}
    else:
        assert response["success"] is False
        assert response["error"] == {"code": code, "message": message}
    transcribe.assert_awaited_once_with("matrix", "test-chat", 42)


async def test_read_only_user_cannot_transcribe_messenger_audio(
    stt_runtime: Transcriber,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transcribe = AsyncMock()
    monkeypatch.setattr(stt_runtime, "async_transcribe_message", transcribe)
    ws = await hass_ws_client(access_token=hass_read_only_access_token)
    await ws.send_json({"id": 1, **VOICE_MESSAGE})
    result = await ws.receive_json(timeout=3)
    assert result["id"] == 1
    assert result["success"] is False
    assert result["error"]["code"] == "unauthorized"
    transcribe.assert_not_awaited()
