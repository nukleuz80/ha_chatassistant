"""Profile pictures of WhatsApp chats, loaded by Home Assistant only."""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import Awaitable, Callable
import hashlib
import re
from time import monotonic
from typing import Any

import aiohttp
from yarl import URL

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .base import MessengerError

AVATAR_PREFIX = "avatar-"
AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_CACHE_BYTES = 16 * 1024 * 1024
# Also the limit for the remembered addresses
AVATAR_CACHE_ENTRIES = 500
AVATAR_TIMEOUT = 10
# One picture after the other, so a long chat list is no burst of requests
AVATAR_GAP_SECONDS = 0.2
# A picture that could not be loaded is not tried again for this long
AVATAR_MISS_SECONDS = 60 * 60
# After a network or server error every picture waits, so none blocks the card
AVATAR_PAUSE_SECONDS = 60
_HOST_RE = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)*\.whatsapp\.net")
# A signed address has no other characters; aiohttp would refuse them later
_ADDRESS_RE = re.compile(r"[!-~]+")
_EXPIRED = frozenset({403, 404, 410})


class AvatarUnavailableError(MessengerError):
    """The picture server or the gateway has a problem that has nothing to do with the picture."""


class _ExpiredError(MessengerError):
    """The picture address is no longer valid."""


def allowed_url(value: Any) -> URL | None:
    """Return the address if it is a picture on WhatsApp's own servers."""
    if not isinstance(value, str) or not _ADDRESS_RE.fullmatch(value):
        return None
    try:
        # encoded=True keeps the signed address exactly as WhatsApp issued it
        url = URL(value, encoded=True)
        if (
            url.scheme == "https"
            and _HOST_RE.fullmatch(url.host or "")
            and url.port == 443
            and url.user is None
            and url.password is None
        ):
            return url
    except ValueError:
        # Also a host name that cannot be decoded: it costs only this picture
        pass
    return None


def image_type(data: bytes) -> str:
    """Return the image type found in the data itself, or an empty string."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return ""


def _avatar_id(chat_id: str, url: URL) -> str:
    # The query holds only signature and expiry; the path names the picture
    stamp = f"{chat_id}:{url.raw_path}"
    return AVATAR_PREFIX + hashlib.sha256(stamp.encode()).hexdigest()[:24]


class WhatsAppAvatars:
    """Remember picture addresses and load a picture when a card shows it."""

    def __init__(
        self, hass: HomeAssistant, renew: Callable[[str], Awaitable[Any]]
    ) -> None:
        """Initialize; renew asks the gateway for a fresh address of a chat."""
        self._hass = hass
        self._renew = renew
        self._urls: OrderedDict[str, tuple[str, URL]] = OrderedDict()
        # Changes with every clear, so nothing that started before may continue
        self.generation = 0
        # Chat lists are numbered when requested; an overtaken one changes nothing
        self._lists = 0
        self._cleared = 0
        self._decided: OrderedDict[str, int] = OrderedDict()
        self._cache: OrderedDict[str, tuple[bytes, str]] = OrderedDict()
        self._cache_bytes = 0
        self._missing: dict[str, float] = {}
        self._lock = asyncio.Lock()
        self._paused_until = 0.0
        self._next_at = 0.0

    def clear(self) -> None:
        """Forget everything, also what is still being loaded."""
        self.generation += 1
        self._cleared = self._lists
        self._urls.clear()
        self._decided.clear()
        self._cache.clear()
        self._cache_bytes = 0
        self._missing.clear()
        self._paused_until = 0.0

    def start_list(self) -> int:
        """Return the number of a chat list that is about to be requested."""
        self._lists += 1
        return self._lists

    def remember(self, chat_id: str, url: Any, number: int) -> str:
        """Store the address from a chat list and return the picture id."""
        if number <= self._cleared:
            return ""
        if number < self._decided.get(chat_id, 0):
            current = self._current(chat_id)
            return "" if self._is_missing(current) else current
        self._decided[chat_id] = number
        self._decided.move_to_end(chat_id)
        if len(self._decided) > AVATAR_CACHE_ENTRIES:
            self._decided.popitem(last=False)
        address = allowed_url(url)
        avatar_id = _avatar_id(chat_id, address) if address is not None else ""
        old_id = self._current(chat_id)
        if old_id and old_id != avatar_id:
            self._forget(old_id)
        if address is None:
            self._urls.pop(chat_id, None)
            return ""
        self._urls[chat_id] = (avatar_id, address)
        self._urls.move_to_end(chat_id)
        if len(self._urls) > AVATAR_CACHE_ENTRIES:
            self._forget(self._urls.popitem(last=False)[1][0])
        return "" if self._is_missing(avatar_id) else avatar_id

    async def async_get(self, chat_id: str, avatar_id: str) -> tuple[bytes, str]:
        """Return the current picture of a chat."""
        if (found := self._cached(chat_id, avatar_id)) is not None:
            return found
        generation = self.generation
        async with self._lock:
            # Another card may have loaded it, or the network failed meanwhile
            if (found := self._cached(chat_id, avatar_id)) is not None:
                return found
            await asyncio.sleep(max(0.0, self._next_at - monotonic()))
            self._check(chat_id, avatar_id, generation)
            try:
                picture = await self._load(chat_id, avatar_id, generation)
            except (aiohttp.ClientError, TimeoutError, AvatarUnavailableError) as err:
                self._check(chat_id, avatar_id, generation)
                self._paused_until = monotonic() + AVATAR_PAUSE_SECONDS
                raise MessengerError("Profile picture not reachable") from err
            except MessengerError:
                self._check(chat_id, avatar_id, generation)
                self._missing[avatar_id] = monotonic() + AVATAR_MISS_SECONDS
                raise
            finally:
                self._next_at = monotonic() + AVATAR_GAP_SECONDS
            # The picture may have been changed or removed while it was loading
            self._check(chat_id, avatar_id, generation)
            self._store(avatar_id, picture)
        return picture

    def _current(self, chat_id: str) -> str:
        known = self._urls.get(chat_id)
        return known[0] if known else ""

    def _check(self, chat_id: str, avatar_id: str, generation: int) -> None:
        """Stop when the picture or the whole account is no longer current."""
        if generation != self.generation or self._current(chat_id) != avatar_id:
            raise MessengerError("No avatar")

    def _cached(self, chat_id: str, avatar_id: str) -> tuple[bytes, str] | None:
        if not avatar_id or self._current(chat_id) != avatar_id:
            raise MessengerError("No avatar")
        if (found := self._cache.get(avatar_id)) is not None:
            self._cache.move_to_end(avatar_id)
            return found
        if self._is_missing(avatar_id) or monotonic() < self._paused_until:
            raise MessengerError("No avatar")
        return None

    def _is_missing(self, avatar_id: str) -> bool:
        until = self._missing.get(avatar_id)
        if until is None:
            return False
        if monotonic() < until:
            return True
        del self._missing[avatar_id]
        return False

    async def _load(
        self, chat_id: str, avatar_id: str, generation: int
    ) -> tuple[bytes, str]:
        try:
            return await self._download(self._urls[chat_id][1])
        except _ExpiredError:
            self._check(chat_id, avatar_id, generation)
            address = allowed_url(await self._renew(chat_id))
            self._check(chat_id, avatar_id, generation)
            # A different picture gets its own id with the next chat list
            if address is None or _avatar_id(chat_id, address) != avatar_id:
                raise
            self._urls[chat_id] = (avatar_id, address)
            return await self._download(address)

    async def _download(self, address: URL) -> tuple[bytes, str]:
        async with async_get_clientsession(self._hass).get(
            address,
            allow_redirects=False,
            timeout=aiohttp.ClientTimeout(total=AVATAR_TIMEOUT),
        ) as resp:
            if resp.status in _EXPIRED:
                raise _ExpiredError("Profile picture expired")
            if resp.status == 429 or resp.status >= 500:
                raise AvatarUnavailableError(f"Profile picture error {resp.status}")
            if resp.status != 200:
                raise MessengerError(f"Profile picture error {resp.status}")
            data = bytearray()
            async for chunk in resp.content.iter_chunked(64 * 1024):
                data += chunk
                if len(data) > AVATAR_MAX_BYTES:
                    raise MessengerError("Profile picture too large")
        picture = bytes(data)
        if not (mime := image_type(picture)):
            raise MessengerError("Unsupported avatar image")
        return picture, mime

    def _forget(self, avatar_id: str) -> None:
        self._missing.pop(avatar_id, None)
        if (old := self._cache.pop(avatar_id, None)) is not None:
            self._cache_bytes -= len(old[0])

    def _store(self, avatar_id: str, picture: tuple[bytes, str]) -> None:
        self._cache[avatar_id] = picture
        self._cache_bytes += len(picture[0])
        while (
            len(self._cache) > AVATAR_CACHE_ENTRIES
            or self._cache_bytes > AVATAR_CACHE_BYTES
        ):
            self._forget(next(iter(self._cache)))
