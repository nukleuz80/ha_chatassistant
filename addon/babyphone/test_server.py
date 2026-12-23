from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
import json
from pathlib import Path
import signal
from unittest.mock import AsyncMock, patch

import aiohttp
from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription
from classifier import HOP, ROOT, WINDOW, YAMNET, Classifier, Detector, Head
from media import PACKET, Viewers
import numpy as np
import pytest
from server import Station, local_url, main, registration, run, windows


def test_assets_and_scores(tmp_path: Path) -> None:
    card = ROOT.parents[1] / "custom_components/chatassistant/cards/babyphone"
    for filename in ("yamnet.tflite", "cry.json"):
        assert (ROOT / filename).read_bytes() == (card / filename).read_bytes()
    (tmp_path / "yamnet.tflite").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="checksum"):
        Classifier(tmp_path)
    classifier = Classifier()
    assert classifier.base
    personal = Head.load({"model": YAMNET, "kernel": [1] * 1024, "bias": 32767})
    assert personal
    wave = (np.sin(np.arange(WINDOW) * 0.1) * 1000).astype("<i2").tobytes()
    score = classifier.score(wave, None)
    assert 0 <= score < 0.2
    assert classifier.score(wave, personal) == 255 / 256
    assert classifier.score(wave, None) == score
    classifier.base = None
    original = classifier.score(wave, None)
    values = classifier.model.get_tensor(120)[0]
    assert original == max(values[20], values[19], values[21])


def test_head() -> None:
    data = json.loads((ROOT / "cry.json").read_bytes())
    for bad in (
        {"model": "other"},
        {"bias": 32768},
        {"bias": True},
        {"kernel": [1]},
        {"kernel": [0] * 1024},
        {"kernel": [-128] * 1024},
        {"kernel": [True] * 1024},
    ):
        assert Head.load({**data, **bad}) is None
    head = Head.load({**data, "kernel": [1] * 1024, "bias": 0})
    assert head
    pooled = np.full(1024, -128, np.int8)
    assert head.predict(pooled) == 0.5
    pooled += 1
    assert head.predict(pooled) == 171 / 256


def test_duration() -> None:
    detector = Detector("medium", 2)
    assert detector.detect(0.3) is None
    assert detector.detect(0.2) is None
    assert detector.detect(0.19) is None
    assert detector.detect(0.4) == (0.2, 2)
    for _ in range(5):
        assert detector.detect(float("nan")) is None
    assert detector.detect(0.9) is None


async def chunks(pcm: bytes) -> AsyncIterator[bytes]:
    for offset in range(0, len(pcm), 700):
        yield pcm[offset : offset + 700]


def test_windows() -> None:
    async def check() -> None:
        pcm = np.arange(WINDOW + 3 * HOP - 1, dtype="<i2").tobytes()
        async with aiohttp.ClientSession() as http:
            frames = [f async for f in windows(chunks(pcm), Viewers(http, None))]
        assert len(frames) == 3
        for i, frame in enumerate(frames):
            assert frame == pcm[i * HOP * 2 : (i * HOP + WINDOW) * 2]

    asyncio.run(check())


def test_retry_and_privacy() -> None:
    async def check() -> None:
        config = {"name": "Room", "url": "rtsp://127.0.0.1:8554/test"}
        assert await local_url(config["url"]) == config["url"]
        assert registration(config) == {
            "action": "register",
            "sensitivity": "medium",
            "duration": 2,
        }
        for url in ("file:///invalid", "rtsp://1.1.1.1/test"):
            with pytest.raises(ValueError):
                await local_url(url)
        async with aiohttp.ClientSession() as http:
            station = Station(http, config, Classifier())
            pcm = bytes(2 * (WINDOW + HOP * 5))
            with (
                patch("server.monotonic", return_value=2.0),
                patch("server.packets", side_effect=lambda _: chunks(pcm)),
                patch.object(station.model, "score", return_value=0.25),
                patch.object(station, "send", new_callable=AsyncMock) as send,
                patch(
                    "server.asyncio.sleep", side_effect=asyncio.CancelledError
                ) as sleep,
                pytest.raises(asyncio.CancelledError),
            ):
                await station.listen()
            sleep.assert_awaited_once_with(1)
            assert [c.kwargs for c in send.await_args_list] == [
                {"action": "status", "ready": True},
                {"action": "noise", "score": 0.25, "seconds": 2},
                {"action": "status", "ready": False},
            ]

    asyncio.run(check())


def test_local_peer() -> None:
    async def check() -> None:
        async with aiohttp.ClientSession() as http:
            viewer = RTCPeerConnection(RTCConfiguration(iceServers=[]))
            senders = Viewers(http, "camera.test")
            try:
                offer = await senders.offer("peer", False)
                assert "m=audio" in offer and "m=video" not in offer
                await viewer.setRemoteDescription(RTCSessionDescription(offer, "offer"))
                await viewer.setLocalDescription(await viewer.createAnswer())
                await senders.answer("peer", viewer.localDescription.sdp)
                _, audio = senders.peers["peer"]
                for _ in range(20):
                    audio.feed(bytes(PACKET * 2))
                assert audio.queue.qsize() == 10
                track = viewer.getReceivers()[0].track
                async with asyncio.timeout(10):
                    frame = await track.recv()
                assert frame.pts == 0
                assert "m=video" in await senders.offer("other", True)
            finally:
                await viewer.close()
                await senders.close()
            assert not senders.peers

    with patch("aioice.ice.get_host_addresses", return_value=["127.0.0.1"]):
        asyncio.run(check())


def test_supervisor_session(caplog: pytest.LogCaptureFixture) -> None:
    """Exercise auth, registration, weights, status, a real score and reset."""
    from aiohttp import web
    from aiohttp.test_utils import TestServer

    evidence: list[dict[str, object]] = []
    url = "rtsp://camera.example/private"

    async def stream(request: web.Request) -> web.Response:
        assert await request.text() == "session"
        return web.Response(text=url)

    async def supervisor(request: web.Request) -> web.WebSocketResponse:
        socket = web.WebSocketResponse()
        await socket.prepare(request)
        await socket.send_json({"type": "auth_required"})
        assert (await socket.receive_json())["access_token"] == "test"
        await socket.send_json({"type": "auth_ok"})
        register = await socket.receive_json()
        assert register["type"] == "chatassistant/babyphone_server"
        assert register["name"] == "Test" and "url" not in register["data"]
        assert register["data"]["camera"] == "camera.test"
        assert register["data"]["targets"] == [{"name": "unknown_example"}]
        weights = {"model": YAMNET, "kernel": [1] * 1024, "bias": 32767}
        await socket.send_json(
            {
                "type": "result",
                "success": True,
                "result": {
                    "weights": weights,
                    "stream_key": "session",
                    "skipped_targets": [1],
                },
            }
        )
        for _ in range(2):
            evidence.append((await socket.receive_json())["data"])
            await socket.send_json({"type": "result", "success": True, "result": True})
        await socket.send_json(
            {"type": "event", "event": {"action": "weights", "weights": None}}
        )
        await socket.send_json({"type": "event", "event": {"action": "stop"}})
        return socket

    async def check() -> None:
        app = web.Application()
        app.router.add_get("/ws", supervisor)
        app.router.add_post("/stream", stream)
        async with TestServer(app) as api, aiohttp.ClientSession() as http:
            config = {
                "name": "Test",
                "camera": "camera.test",
                "targets": [{"name": "unknown_example", "station_id": ""}],
            }
            station = Station(http, config, Classifier())
            pcm = bytes(2 * (WINDOW + HOP * 2))
            with (
                patch("server.WS", str(api.make_url("/ws"))),
                patch("server.STREAM", str(api.make_url("/stream"))),
                patch("server.packets", side_effect=lambda _: chunks(pcm)) as decode,
                patch("server.monotonic", return_value=2.0),
                pytest.raises(ExceptionGroup) as failure,
            ):
                await asyncio.wait_for(station.connect("test"), 15)
            assert isinstance(failure.value.exceptions[0], ConnectionError)
            decode.assert_called_once_with(url)
            assert "Stream 1, target 1 skipped" in caplog.text
            assert "unknown_example" not in caplog.text and url not in caplog.text
            assert station.personal is None
            assert evidence == [
                {"action": "status", "ready": True},
                {"action": "noise", "score": 255 / 256, "seconds": 2},
            ]

    asyncio.run(check())


@pytest.mark.parametrize("boundary", ["frameboundary", "--frameboundary"])
def test_camera_mjpeg(boundary: str) -> None:
    from fractions import Fraction

    from aiohttp import web
    from aiohttp.test_utils import TestServer
    import av
    from media import Camera

    async def camera(request: web.Request) -> web.Response:
        codec = av.CodecContext.create("mjpeg", "w")
        codec.width = codec.height = 32
        codec.pix_fmt = "yuvj420p"
        codec.time_base = Fraction(1, 25)
        image = av.VideoFrame.from_ndarray(
            np.zeros((32, 32, 3), dtype=np.uint8), format="rgb24"
        )
        jpg = bytes(codec.encode(image.reformat(format=codec.pix_fmt))[0])
        return web.Response(
            headers={"Content-Type": f"multipart/x-mixed-replace; boundary={boundary}"},
            body=b"--frameboundary\r\nContent-Type: image/jpeg\r\n"
            + f"Content-Length: {len(jpg)}\r\n\r\n".encode()
            + jpg
            + b"\r\n--frameboundary--\r\n",
        )

    async def check() -> None:
        app = web.Application()
        app.router.add_get("/feed", camera)
        async with TestServer(app) as api, aiohttp.ClientSession() as http:
            track = Camera(http, "camera.test")
            track.url = str(api.make_url("/feed"))
            try:
                assert (await track.recv()).width == 32
            finally:
                track.stop()
            assert track.response and track.response.closed

    asyncio.run(check())


def test_stream_fallback(caplog: pytest.LogCaptureFixture) -> None:
    """Retry HA first and fall back only before receiving audio."""
    from aiohttp import web
    from aiohttp.test_utils import TestServer

    fallback = "rtsp://fallback.example/private"
    camera = "rtsp://camera.example/private"
    responses = iter([404, 200, 200])
    attempts: list[str] = []

    async def stream(request: web.Request) -> web.Response:
        return web.Response(status=next(responses), text=camera)

    async def decode(url: str) -> AsyncIterator[bytes]:
        attempts.append(url)
        if url == camera:
            if len(attempts) > 3:
                yield b"primary"
            raise OSError(url)
        yield b"fallback"

    async def check() -> None:
        app = web.Application()
        app.router.add_post("/stream", stream)
        async with TestServer(app) as api, aiohttp.ClientSession() as http:
            config = {"name": "Test", "camera": "camera.test", "url": fallback}
            station = Station(http, config, Classifier())
            station.stream_key = "session"
            with (
                patch("server.STREAM", str(api.make_url("/stream"))),
                patch("server.packets", new=decode),
            ):
                for _ in range(2):
                    assert [p async for p in station.audio()] == [b"fallback"]
                stream_audio = station.audio()
                assert await anext(stream_audio) == b"primary"
                with pytest.raises(OSError):
                    await anext(stream_audio)
                assert attempts == [fallback, camera, fallback, camera]
            assert camera not in caplog.text and fallback not in caplog.text

    asyncio.run(check())


@pytest.mark.parametrize("reply", ["accepted", "unsupported", "timeout", "cancel"])
def test_shutdown_signal(reply: str) -> None:
    """Only Supervisor shutdown stops a registered source, even on older HA."""
    from aiohttp import web
    from aiohttp.test_utils import TestServer

    commands = []
    config = {"name": "Test", "camera": "camera.test"}

    async def supervisor(request: web.Request) -> web.WebSocketResponse:
        socket = web.WebSocketResponse()
        await socket.prepare(request)
        await socket.send_json({"type": "auth_ok"})
        commands.append((await socket.receive_json())["data"])
        await socket.send_json(
            {"type": "result", "success": True, "result": {"weights": None}}
        )
        async for message in socket:
            data = message.json()
            commands.append(data["data"])
            if reply != "timeout":
                await socket.send_json(
                    {"type": "result", "id": data["id"], "success": reply == "accepted"}
                )
        return socket

    async def check() -> None:
        listening = asyncio.Event()

        async def listen(station: Station) -> None:
            listening.set()
            await asyncio.Event().wait()

        app = web.Application()
        app.router.add_get("/ws", supervisor)
        loop = asyncio.get_running_loop()
        async with TestServer(app) as api, asyncio.timeout(5):
            with (
                patch("server.WS", str(api.make_url("/ws"))),
                patch("server.Classifier"),
                patch.object(Station, "listen", new=listen),
                patch.object(loop, "add_signal_handler") as handler,
                patch.object(loop, "remove_signal_handler") as remove,
            ):
                task = asyncio.create_task(main([config], "test"))
                await listening.wait()
                sig, shutdown = handler.call_args.args
                assert sig == signal.SIGTERM
                if reply == "cancel":
                    task.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await task
                    assert commands == [registration(config)]
                else:
                    shutdown()
                    await task
                    assert commands == [registration(config), {"action": "stop"}]
                remove.assert_called_once_with(signal.SIGTERM)

    asyncio.run(check())


def test_registration_backoff() -> None:
    """Each socket failure must lead to fresh authentication and registration."""
    from aiohttp import web
    from aiohttp.test_utils import TestServer

    registrations: list[dict[str, object]] = []
    config = {"name": "Test", "camera": "camera.test"}

    async def supervisor(request: web.Request) -> web.WebSocketResponse:
        socket = web.WebSocketResponse()
        await socket.prepare(request)
        await socket.send_json({"type": "auth_required"})
        assert (await socket.receive_json())["access_token"] == "test"
        await socket.send_json({"type": "auth_ok"})
        registrations.append((await socket.receive_json())["data"])
        await socket.send_json(
            {"type": "result", "success": True, "result": {"weights": None}}
        )
        await socket.close()
        return socket

    async def listen(station: Station) -> None:
        await asyncio.Event().wait()

    async def check() -> None:
        app = web.Application()
        app.router.add_get("/ws", supervisor)
        async with TestServer(app) as api, aiohttp.ClientSession() as http:
            with (
                patch("server.WS", str(api.make_url("/ws"))),
                patch.object(Station, "listen", new=listen),
                patch(
                    "server.asyncio.sleep",
                    side_effect=[None, None, asyncio.CancelledError],
                ) as sleep,
                pytest.raises(asyncio.CancelledError),
            ):
                await asyncio.wait_for(run(http, config, "test"), 15)
            assert registrations == [registration(config)] * 3
            assert [c.args for c in sleep.await_args_list] == [(1,), (2,), (4,)]

    asyncio.run(check())
