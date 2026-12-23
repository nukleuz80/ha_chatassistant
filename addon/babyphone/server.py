from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from itertools import count
import json
import logging
import os
from pathlib import Path
import re
import signal
import socket
from time import monotonic
from typing import Any
from urllib.parse import urlsplit

import aiohttp
from classifier import HOP, RATE, THRESHOLDS, WINDOW, Classifier, Detector, Head
from media import PACKET, Viewers, local

_LOGGER = logging.getLogger(__name__)
WS = "ws://supervisor/core/websocket"
STREAM = "http://supervisor/core/api/chatassistant/babyphone/stream"


def registration(config: dict[str, Any]) -> dict[str, Any]:
    """Only these options may cross the socket. Never forward the URL."""
    targets = [
        {key: item[key] for key in ("name", "station_id", "user_id") if item.get(key)}
        for item in config.get("targets", [])
    ]
    return {
        "action": "register",
        **({"targets": targets} if targets else {}),
        "duration": config.get("duration", 2),
        "sensitivity": config.get("sensitivity", "medium"),
        **{k: config[k] for k in ("phones", "watch", "camera") if config.get(k)},
    }


async def local_url(url: str) -> str:
    """Resolve once per attempt and pass only the checked address to ffmpeg."""
    parts = urlsplit(url)
    if parts.scheme != "rtsp" or not parts.hostname or parts.fragment:
        raise ValueError
    addresses = await asyncio.get_running_loop().getaddrinfo(
        parts.hostname, parts.port or 554, type=socket.SOCK_STREAM
    )
    address = str(addresses[0][4][0])
    if not local(address):
        raise ValueError
    if ":" in address:
        address = f"[{address}]"
    credentials, sep, _ = parts.netloc.rpartition("@")
    port = f":{parts.port}" if parts.port else ""
    return parts._replace(netloc=credentials + sep + address + port).geturl()


async def packets(url: str) -> AsyncGenerator[bytes]:
    """Decode directly to a bounded pipe. Do not inherit the Supervisor token."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "quiet",
        "-rtsp_transport",
        "tcp",
        "-allowed_media_types",
        "audio",
        "-timeout",
        "10000000",
        "-i",
        await local_url(url),
        "-map",
        "0:a:0",
        "-ac",
        "1",
        "-ar",
        str(RATE),
        "-f",
        "s16le",
        "pipe:1",
        env={"PATH": os.defpath},
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        assert proc.stdout
        while True:
            async with asyncio.timeout(15):
                pcm = await proc.stdout.readexactly(2 * PACKET)
            yield pcm
    finally:
        # On EOF ffmpeg normally exits on its own. Let the child watcher
        # collect that exit before forcing a stalled or cancelled stream down.
        try:
            async with asyncio.timeout(0.5):
                await proc.wait()
        except TimeoutError:
            proc.kill()
            await proc.communicate()


async def windows(
    stream: AsyncIterator[bytes], viewers: Viewers
) -> AsyncIterator[bytes]:
    buffer = bytearray()
    async for packet in stream:
        for _, audio in viewers.peers.values():
            audio.feed(packet)
        buffer.extend(packet)
        while len(buffer) >= WINDOW * 2:
            yield bytes(buffer[: WINDOW * 2])
            del buffer[: HOP * 2]


class Station:
    def __init__(
        self, http: aiohttp.ClientSession, config: dict[str, Any], model: Classifier
    ) -> None:
        self.http = http
        self.config = config
        self.model = model
        self.options = registration(config)
        self.viewers = Viewers(http, config.get("camera"))
        self.personal: Head | None = None
        self.stream_key: str | None = None
        self.ids = count(1)
        self.ws: aiohttp.ClientWebSocketResponse

    async def send(self, **data: Any) -> int:
        message_id = next(self.ids)
        await self.ws.send_json(
            {
                "id": message_id,
                "type": "chatassistant/babyphone_server",
                "name": self.config["name"],
                "data": data,
            }
        )
        return message_id

    async def stop(self) -> None:
        """Best effort after the receive loop has stopped. Older HA rejects stop."""
        try:
            async with asyncio.timeout(2):
                message_id = await self.send(action="stop")
                async for message in self.ws:
                    reply = message.json()
                    if reply.get("type") == "result" and reply.get("id") == message_id:
                        return
        except (aiohttp.ClientError, OSError, ValueError, RuntimeError) as err:
            _LOGGER.warning("Station shutdown failed (%s)", type(err).__name__)

    async def connect(self, token: str, shutdown: asyncio.Event | None = None) -> None:
        async with self.http.ws_connect(WS, heartbeat=15) as ws:
            self.ws = ws
            async with asyncio.timeout(20):
                reply = await ws.receive_json()
                if reply["type"] == "auth_required":
                    await ws.send_json({"type": "auth", "access_token": token})
                    reply = await ws.receive_json()
                if reply["type"] != "auth_ok":
                    raise ConnectionError
                await self.send(**self.options)
                reply = await ws.receive_json()
                if not reply.get("success") or not reply["result"]:
                    raise ConnectionError
                result = reply["result"]
                self.personal = Head.load(result["weights"])
                self.stream_key = result.get("stream_key")
                for index in result.get("skipped_targets", []):
                    _LOGGER.warning(
                        "Stream %d, target %d skipped: unknown or ambiguous "
                        "HA username or display name",
                        self.config.get("index", 1),
                        index,
                    )
            try:
                async with asyncio.TaskGroup() as tasks:
                    tasks.create_task(self.listen())
                    tasks.create_task(self.receive())
            except asyncio.CancelledError:
                if shutdown and shutdown.is_set():
                    await self.stop()
                raise
            finally:
                await self.viewers.close()

    async def receive(self) -> None:
        async for message in self.ws:
            reply = message.json()
            if reply["type"] == "result":
                if not reply["success"]:
                    raise ConnectionError
                # A stale offer (viewer already gone) must not interrupt
                # the stream. Session teardown has its own stop event.
                if reply["result"] is False:
                    _LOGGER.warning("Station command rejected")
                continue
            event = reply["event"]
            action = event["action"]
            if action == "weights":
                self.personal = Head.load(event["weights"])
            elif action == "stop":
                raise ConnectionError
            elif action in ("watch", "answer", "leave"):
                peer = event["peer"]
                try:
                    if action == "watch":
                        sdp = await self.viewers.offer(peer, event["video"])
                        await self.send(action="offer", peer=peer, sdp=sdp)
                    elif action == "answer":
                        await self.viewers.answer(peer, event["sdp"])
                    else:
                        await self.viewers.drop(peer)
                except Exception as err:  # noqa: BLE001 - isolate viewer failures
                    _LOGGER.warning("Viewer unavailable (%s)", type(err).__name__)
                    await self.viewers.drop(peer)
        raise ConnectionError

    async def audio(self) -> AsyncGenerator[bytes]:
        """Resolve again after interruptions. Never mix sources in one window."""
        fallback = self.config.get("url")
        if self.stream_key:
            started = False
            try:
                async with (
                    asyncio.timeout(12),
                    self.http.post(
                        STREAM, data=self.stream_key, allow_redirects=False
                    ) as response,
                ):
                    if response.status != 200:
                        raise ConnectionError
                    url = await response.text()
                async with aclosing(packets(url)) as stream:
                    async for packet in stream:
                        started = True
                        yield packet
                if started:
                    return
            except (aiohttp.ClientError, OSError, EOFError, ValueError, RuntimeError):
                if started or not fallback:
                    raise
                _LOGGER.warning("Camera audio unavailable, trying configured fallback")
        if not fallback:
            raise ConnectionError
        async with aclosing(packets(fallback)) as stream:
            async for packet in stream:
                yield packet

    async def listen(self) -> None:
        delay = 1
        while True:
            detector = Detector(self.options["sensitivity"], self.options["duration"])
            ready = False
            last = refresh = 0.0
            head = self.personal
            try:
                async with aclosing(self.audio()) as stream:
                    async for window in windows(stream, self.viewers):
                        if head is not self.personal:
                            head = self.personal
                            detector.frames.clear()
                        score = await asyncio.to_thread(self.model.score, window, head)
                        now = monotonic()
                        if not ready:
                            await self.send(action="status", ready=True)
                            ready = True
                            delay = 1
                        if now - last > 1.1:
                            detector.frames.clear()
                        last = now
                        hit = detector.detect(score)
                        if hit and now >= refresh:
                            # Refresh HA's five-second presence timer like the card.
                            refresh = now + 2
                            await self.send(
                                action="noise", score=hit[0], seconds=hit[1]
                            )
            except (
                aiohttp.ClientError,
                OSError,
                EOFError,
                ValueError,
                RuntimeError,
            ) as err:
                _LOGGER.warning("Stream interrupted (%s)", type(err).__name__)
            if ready:
                await self.send(action="status", ready=False)
                await self.viewers.close()
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)


async def run(
    http: aiohttp.ClientSession,
    config: dict[str, Any],
    token: str,
    shutdown: asyncio.Event | None = None,
) -> None:
    model = await asyncio.to_thread(Classifier)
    delay = 1
    while True:
        started = monotonic()
        try:
            await Station(http, config, model).connect(token, shutdown)
        except Exception as err:  # noqa: BLE001 - retry one station independently
            _LOGGER.warning("Reconnecting to HA (%s)", type(err).__name__)
        if monotonic() - started > 60:
            delay = 1
        await asyncio.sleep(delay)
        delay = min(delay * 2, 60)


async def main(streams: list[dict[str, Any]], token: str) -> None:
    names: set[str] = set()
    shutdown = asyncio.Event()
    loop = asyncio.get_running_loop()
    stations = []
    async with (
        aiohttp.ClientSession(headers={"Authorization": f"Bearer {token}"}) as http,
        asyncio.TaskGroup() as tasks,
    ):
        for index, config in enumerate(streams, 1):
            name = config["name"]
            options = registration(config)
            if (
                not re.fullmatch(r"\w[\w .-]{0,47}", name)
                or name in names
                or not (config.get("camera") or config.get("url"))
                or options["sensitivity"] not in THRESHOLDS
                or not 2 <= options["duration"] <= 30
            ):
                raise ValueError
            names.add(name)
            stations.append(
                tasks.create_task(
                    run(http, {**config, "index": index}, token, shutdown)
                )
            )
        loop.add_signal_handler(signal.SIGTERM, shutdown.set)
        try:
            await shutdown.wait()
            for station in stations:
                station.cancel()
        finally:
            loop.remove_signal_handler(signal.SIGTERM)


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    # Third-party exception text can include network addresses or SDP.
    for name in ("aioice", "aiortc", "av"):
        logger = logging.getLogger(name)
        logger.addHandler(logging.NullHandler())
        logger.propagate = False
    try:
        streams = json.loads(Path("/data/options.json").read_bytes())["streams"]
        if not streams:
            raise ValueError
        asyncio.run(main(streams, os.environ["SUPERVISOR_TOKEN"]))
    except (OSError, KeyError, ValueError, ExceptionGroup) as err:
        _LOGGER.error("Check app configuration (%s)", type(err).__name__)
        raise SystemExit(1) from None
