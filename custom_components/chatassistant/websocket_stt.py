"""WebSocket commands for speech-to-text (live captions and voice messages)."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .messenger.base import MessengerError
from .runtime_data import get_runtime_data, require_runtime_data
from .transcription import (
    BYTES_PER_SECOND,
    STREAM_IDLE_TIMEOUT,
    STREAM_MAX_SECONDS,
    Transcriber,
    TranscriptionError,
)

_LOGGER = logging.getLogger(__name__)

_LANGUAGE = vol.All(str, vol.Length(max=20), vol.Match(r"^[A-Za-z0-9_-]*$"))


def _transcriber(hass: HomeAssistant) -> Transcriber:
    return require_runtime_data(hass).transcriber


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/stt/info"})
@callback
def ws_stt_info(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Tell the card whether Home Assistant can transcribe and how."""
    runtime_data = get_runtime_data(hass)
    if runtime_data is None or runtime_data.transcriber is None:
        connection.send_error(msg["id"], "not_loaded", "ChatAssistant is not loaded")
        return
    connection.send_result(msg["id"], runtime_data.transcriber.info())


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/stt/stream",
        vol.Optional("language"): _LANGUAGE,
    }
)
@websocket_api.async_response
async def ws_stt_stream(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Transcribe one spoken sentence streamed as binary messages.

    Protocol (like Assist): the first event carries ``handler_id``; the card
    sends binary messages ``[handler_id] + 16 kHz mono s16le PCM`` and a
    message with only ``[handler_id]`` when the sentence is over.  The last
    event is ``{"type": "result", "text": …}`` or ``{"type": "error"}``.
    """
    transcriber = _transcriber(hass)
    try:
        choice = transcriber.resolve(msg.get("language"))
    except TranscriptionError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    slot_key = id(connection)
    if not transcriber.stream_slot(slot_key):
        connection.send_error(msg["id"], "too_many_streams", "Too many open streams")
        return

    queue: asyncio.Queue[bytes | None] = asyncio.Queue()
    received = 0
    max_bytes = STREAM_MAX_SECONDS * BYTES_PER_SECOND
    task = asyncio.current_task()
    unregistered = False

    def handle_binary(
        _hass: HomeAssistant, _connection: websocket_api.ActiveConnection, data: bytes
    ) -> None:
        nonlocal received
        if not data:
            queue.put_nowait(None)
            return
        if received >= max_bytes:
            return
        # Cut the frame that crosses the limit, so no more than max_seconds
        # reach the STT engine (v2.76.0-beta.7)
        chunk = bytes(data[: max_bytes - received])
        received += len(chunk)
        queue.put_nowait(chunk)
        if received >= max_bytes:
            queue.put_nowait(None)

    handler_id, unregister_handler = connection.async_register_binary_handler(
        handle_binary
    )

    @callback
    def unregister() -> None:
        nonlocal unregistered
        if not unregistered:
            unregistered = True
            unregister_handler()

    @callback
    def cancel() -> None:
        """The card unsubscribed (or the connection closed)."""
        unregister()
        if task is not None and not task.done():
            task.cancel()

    connection.subscriptions[msg["id"]] = cancel
    connection.send_result(msg["id"])
    connection.send_message(
        websocket_api.event_message(
            msg["id"],
            {
                "type": "ready",
                "handler_id": handler_id,
                "engine": choice.engine_id,
                "language": choice.language,
            },
        )
    )

    async def audio() -> AsyncIterator[bytes]:
        while True:
            try:
                chunk = await asyncio.wait_for(queue.get(), STREAM_IDLE_TIMEOUT)
            except TimeoutError:
                return
            if chunk is None:
                return
            yield chunk

    try:
        text = await asyncio.wait_for(
            transcriber.async_transcribe_stream(choice, audio()),
            STREAM_MAX_SECONDS + 30,
        )
    except TranscriptionError as err:
        event: dict[str, Any] = {"type": "error", "code": err.code}
    except TimeoutError:
        event = {"type": "error", "code": "timeout"}
    else:
        event = {
            "type": "result",
            "text": text,
            "seconds": round(received / BYTES_PER_SECOND, 2),
        }
    finally:
        unregister()
        transcriber.release_stream(slot_key)
    connection.send_message(websocket_api.event_message(msg["id"], event))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/messenger/transcribe",
        vol.Required("module"): str,
        vol.Required("chat_id"): vol.All(str, vol.Length(max=255)),
        vol.Required("message_id"): vol.Any(int, vol.All(str, vol.Length(max=255))),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_messenger_transcribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Transcribe a voice message of a messenger chat (cached)."""
    try:
        text = await _transcriber(hass).async_transcribe_message(
            msg["module"], msg["chat_id"], msg["message_id"]
        )
    except TranscriptionError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    except TimeoutError:
        connection.send_error(msg["id"], "timeout", "Speech-to-text took too long")
        return
    except MessengerError as err:
        connection.send_error(msg["id"], "messenger_error", str(err))
        return
    except Exception as err:  # noqa: BLE001 - media download failures
        _LOGGER.warning("Transcribing %s failed: %s", msg["module"], err)
        connection.send_error(msg["id"], "media_error", type(err).__name__)
        return
    connection.send_result(msg["id"], {"text": text})


@callback
def async_setup_stt_websocket(hass: HomeAssistant) -> None:
    """Register the speech-to-text commands."""
    for command in (ws_stt_info, ws_stt_stream, ws_messenger_transcribe):
        websocket_api.async_register_command(hass, command)
