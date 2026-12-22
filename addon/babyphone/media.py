from __future__ import annotations

import asyncio
from fractions import Fraction
from ipaddress import ip_address
import logging
from time import monotonic

import aiohttp
from aiortc import (
    MediaStreamTrack,
    RTCConfiguration,
    RTCPeerConnection,
    RTCSessionDescription,
)
from aiortc.mediastreams import MediaStreamError
import av
from classifier import RATE

_LOGGER = logging.getLogger(__name__)
PACKET = RATE // 50  # 20 ms


def local(address: str) -> bool:
    ip = ip_address(address)
    return ip.is_private and not (ip.is_multicast or ip.is_unspecified)


class Audio(MediaStreamTrack):
    """Bound latency even while a viewer is connecting."""

    kind = "audio"

    def __init__(self) -> None:
        super().__init__()
        self.queue: asyncio.Queue[bytes] = asyncio.Queue(10)
        self.pts = 0

    def feed(self, pcm: bytes) -> None:
        if self.queue.full():
            self.queue.get_nowait()
        self.queue.put_nowait(pcm)

    async def recv(self) -> av.AudioFrame:
        frame = av.AudioFrame(format="s16", layout="mono", samples=PACKET)
        frame.planes[0].update(await self.queue.get())
        frame.sample_rate = RATE
        frame.time_base = Fraction(1, RATE)
        frame.pts = self.pts
        self.pts += PACKET
        return frame


class Camera(MediaStreamTrack):
    """Request MJPEG from the authorized HA camera only while video is on."""

    kind = "video"

    def __init__(self, http: aiohttp.ClientSession, entity: str) -> None:
        super().__init__()
        self.http = http
        self.url = "http://supervisor/core/api/camera_proxy_stream/" + entity
        self.response: aiohttp.ClientResponse | None = None
        self.reader: aiohttp.MultipartReader | None = None
        self.decoder = av.CodecContext.create("mjpeg", "r")
        self.start = monotonic()

    async def recv(self) -> av.VideoFrame:
        try:
            # HA's still stream skips identical images in a quiet room.
            async with asyncio.timeout(15 if self.reader is None else None):
                if not self.reader:
                    self.response = await self.http.get(
                        self.url, allow_redirects=False, timeout=aiohttp.ClientTimeout()
                    )
                    self.response.raise_for_status()
                    if not self.response.content_type.startswith("multipart/"):
                        raise ValueError
                    # HA's async_get_still_stream includes the two delimiter
                    # dashes in its boundary parameter. aiohttp adds its own.
                    headers = self.response.headers.copy()
                    headers["Content-Type"] = headers["Content-Type"].replace(
                        "boundary=--frameboundary", "boundary=frameboundary"
                    )
                    self.reader = aiohttp.MultipartReader(
                        headers, self.response.content, client_max_size=8 * 1024 * 1024
                    )
                part = await self.reader.next()
                if not isinstance(part, aiohttp.BodyPartReader):
                    raise TypeError
                data = await part.read()
                frames = await asyncio.to_thread(self.decoder.decode, av.Packet(data))
                frame = frames[0]
                frame.pts = int((monotonic() - self.start) * 90000)
                frame.time_base = Fraction(1, 90000)
                return frame
        except (
            aiohttp.ClientError,
            OSError,
            ValueError,
            TypeError,
            IndexError,
            av.FFmpegError,
        ) as err:
            self.stop()
            _LOGGER.warning("Camera unavailable (%s)", type(err).__name__)
            raise MediaStreamError from None

    def stop(self) -> None:
        if self.response:
            self.response.close()
        super().stop()


class Viewers:
    """One send-only LAN connection per authorized browser. No STUN or TURN."""

    def __init__(self, http: aiohttp.ClientSession, camera: str | None) -> None:
        self.http = http
        self.camera = camera
        self.peers: dict[str, tuple[RTCPeerConnection, Audio]] = {}

    async def drop(self, peer: str) -> None:
        if previous := self.peers.pop(peer, None):
            await previous[0].close()

    async def close(self) -> None:
        for peer in list(self.peers):
            await self.drop(peer)

    async def offer(self, peer: str, video: bool) -> str:
        await self.drop(peer)
        pc = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        audio = Audio()
        self.peers[peer] = pc, audio
        pc.addTransceiver(audio, direction="sendonly")
        if video and self.camera:
            pc.addTransceiver(Camera(self.http, self.camera), direction="sendonly")
        await pc.setLocalDescription(await pc.createOffer())
        return pc.localDescription.sdp

    async def answer(self, peer: str, sdp: str) -> None:
        if pair := self.peers.get(peer):
            # Ignore external relay and server-reflexive candidates.
            lines = []
            for line in sdp.splitlines():
                if line.startswith("a=candidate:"):
                    parts = line.split()
                    if len(parts) < 8 or parts[7] != "host":
                        continue
                    if not parts[4].endswith(".local") and not local(parts[4]):
                        continue
                lines.append(line)
            await pair[0].setRemoteDescription(
                RTCSessionDescription(sdp="\r\n".join(lines) + "\r\n", type="answer")
            )
