from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import hmac
import logging
import re
import socket
from uuid import uuid4

_LOGGER = logging.getLogger(__name__)
CALL_SECONDS = 30
Action = Callable[[dict[str, str]], Awaitable[dict[str, str]]]


def internal_request(event: dict[str, str]) -> bool:
    """Require Asterisk's authenticated endpoint and its private dialplan."""
    return (
        event.get("Context") == "ca-assist"
        and event.get("Exten") == "*44"
        and bool(event.get("Uniqueid"))
        and re.fullmatch(r"PJSIP/caassist-[0-9a-fA-F]+", event.get("Channel", ""))
        is not None
    )


async def _read(peer: socket.socket, size: int) -> bytes:
    """Read exactly one bounded AudioSocket field, including split TCP reads."""
    loop = asyncio.get_running_loop()
    data = bytearray()
    while len(data) < size:
        chunk = await loop.sock_recv(peer, size - len(data))
        if not chunk:
            raise EOFError
        data.extend(chunk)
    return bytes(data)


async def echo_call(channel: str, action: Action) -> None:
    """Give one local AMI channel a single-use AudioSocket echo session."""
    loop = asyncio.get_running_loop()
    token = uuid4()
    try:
        async with asyncio.timeout(CALL_SECONDS):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                listener.setblocking(False)
                listener.bind(("127.0.0.1", 0))
                listener.listen(1)
                port = listener.getsockname()[1]
                async with asyncio.timeout(3):
                    result = await action(
                        {
                            "Action": "Setvar",
                            "Channel": channel,
                            "Variable": "CA_MEDIA",
                            "Value": f"{token},127.0.0.1:{port}",
                        }
                    )
                    if result.get("Response") != "Success":
                        return
                    peer, _ = await loop.sock_accept(listener)
            with peer:
                peer.setblocking(False)
                async with asyncio.timeout(2):
                    if await _read(peer, 3) != b"\x01\x00\x10":
                        return
                    if not hmac.compare_digest(await _read(peer, 16), token.bytes):
                        return
                while True:
                    header = await _read(peer, 3)
                    size = int.from_bytes(header[1:])
                    # Only signed linear 8 kHz mono, at most 100 ms per frame.
                    if header[0] != 0x10 or not 0 < size <= 1600 or size % 2:
                        return
                    await loop.sock_sendall(peer, header + await _read(peer, size))
    except (TimeoutError, EOFError, ConnectionError):
        return
    except OSError:
        _LOGGER.debug("AudioSocket unavailable")
