"""Friends: other Home Assistant instances saved for calling again (v2.14.0).

A friend is either another Home Assistant ("ha", created through a one-time
invite code) or a room partner ("room", v2.15.0): a saved room code for the
public broker, for friends without their own Home Assistant.

A Home Assistant friend is created through a one-time invite code. The inviting side makes
the code; the other side redeems it, and the inviting side answers with a
secret that belongs to this friendship alone. Every friend belongs to one
Home Assistant user (personal) or to the whole household (shared).
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import asdict, dataclass, field
import hashlib
import json
import secrets
import time
from typing import Any
from urllib.parse import urlparse

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import FRIEND_VISIBILITIES, FRIEND_VISIBILITY_FOLLOW
from .flush_store import FlushableStore
from .privacy import ENC_PREFIX, UrlCipher, redact_sensitive_text, url_provider

FRIENDS_STORE_KEY = "chatassistant.friends"
FRIENDS_STORE_VERSION = 1
FRIEND_STATION_PREFIX = "remote_f_"
INVITE_PREFIX = "CAF1."
INVITE_PREFIX_V2 = "CAF2."
INVITE_TTL = 24 * 3600
_CAF2_AAD = b"CAF2"
_CAF2_PBKDF2_ITERS = 100_000


class InvitePinError(ValueError):
    """Raised when a CAF2 invite requires or fails PIN decryption."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code
MAX_FRIENDS = 100
MAX_PENDING_INVITES = 20
NAME_MAX = 60
URL_MAX = 300
ROOM_ID_RE = r"^[a-z0-9_-]{10,64}$"


def clean_name(value: Any, fallback: str = "Freund") -> str:
    """One line of at most NAME_MAX characters."""
    text = " ".join(str(value or "").split())[:NAME_MAX]
    return text or fallback


def clean_friend_name(value: Any, url: str, fallback: str = "Freund") -> str:
    """Keep remote addresses out of names used as public labels."""
    text = " ".join(str(value or "").split())
    if redact_sensitive_text(text, url=url) != text:
        return fallback
    return clean_name(text, fallback)


def clean_url(value: Any) -> str | None:
    """Base URL of a Home Assistant (http or https, no path), else None."""
    if not isinstance(value, str) or len(value) > URL_MAX:
        return None
    try:
        parsed = urlparse(value.strip())
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        return None
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_invite_pin() -> str:
    """Return a 12-digit one-time PIN to protect a CAF2 invite code."""
    return f"{secrets.randbelow(1_000_000_000_000):012d}"


def _derive_invite_key(pin: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        pin.strip().encode("utf-8"),
        salt,
        _CAF2_PBKDF2_ITERS,
        dklen=32,
    )


def encode_invite(url: str, token: str, name: str) -> str:
    """Legacy unencrypted CAF1 invite code (kept for backwards compatibility)."""
    raw = json.dumps({"u": url, "t": token, "n": name}, separators=(",", ":"))
    return INVITE_PREFIX + base64.urlsafe_b64encode(raw.encode("utf-8")).decode().rstrip("=")


def encode_invite_v2(url: str, token: str, name: str, pin: str) -> str:
    """Encrypt the CAF2 payload with a key derived from the supplied PIN."""
    raw = json.dumps({"u": url, "t": token, "n": name}, separators=(",", ":")).encode(
        "utf-8"
    )
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)
    key = _derive_invite_key(pin, salt)
    ciphertext = AESGCM(key).encrypt(nonce, raw, _CAF2_AAD)
    payload = salt + nonce + ciphertext
    return (
        INVITE_PREFIX_V2
        + base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    )


def _validate_invite_dict(data: Any) -> dict[str, str] | None:
    if not isinstance(data, dict):
        return None
    url = clean_url(data.get("u"))
    token = data.get("t")
    if not url or not isinstance(token, str) or not 20 <= len(token) <= 100:
        return None
    return {"url": url, "token": token, "name": clean_friend_name(data.get("n"), url)}


def decode_invite(code: Any, pin: str | None = None) -> dict[str, str] | None:
    """Decode a CAF2 (PIN-encrypted) or legacy CAF1 invite code."""
    if not isinstance(code, str):
        return None
    code = "".join(code.split())
    if len(code) > 1600:
        return None
    if code.startswith(INVITE_PREFIX_V2):
        body = code[len(INVITE_PREFIX_V2) :]
        try:
            payload = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        except (binascii.Error, ValueError):
            return None
        if len(payload) < 16 + 12 + 17:
            return None
        clean_pin = (pin or "").strip()
        if not clean_pin:
            raise InvitePinError("pin_required")
        salt, nonce, ciphertext = payload[:16], payload[16:28], payload[28:]
        key = _derive_invite_key(clean_pin, salt)
        try:
            plaintext = AESGCM(key).decrypt(nonce, ciphertext, _CAF2_AAD)
            data = json.loads(plaintext.decode("utf-8"))
        except (InvalidTag, ValueError, UnicodeDecodeError) as err:
            raise InvitePinError("invalid_pin") from err
        return _validate_invite_dict(data)
    if not code.startswith(INVITE_PREFIX) or len(code) > 1200:
        return None
    body = code[len(INVITE_PREFIX) :]
    try:
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return None
    return _validate_invite_dict(data)


def invite_qr(code: str) -> str | None:
    """The invite code as a QR picture (SVG data URL) for the phone camera (v2.16.0)."""
    try:
        import segno
    except ImportError:
        return None
    return segno.make(code, error="m").svg_data_uri(scale=6, border=2, dark="#000", light="#fff")


@dataclass
class Friend:
    """A saved partner instance."""

    friend_id: str
    name: str
    url: str = field(repr=False)
    secret: str = field(repr=False)
    owner: str | None = None  # Home Assistant user id; None = shared
    created: float = field(default_factory=time.time)
    last_talked: float | None = None
    kind: str = "ha"
    room_id: str | None = None
    visibility: str = FRIEND_VISIBILITY_FOLLOW

    @property
    def station_id(self) -> str:
        """Id of the friend in the station list."""
        return f"{FRIEND_STATION_PREFIX}{self.friend_id}"

    def public(self) -> dict[str, Any]:
        """Description for the card, without the secret or cleartext URL."""
        return {
            "friend_id": self.friend_id,
            "station_id": self.station_id,
            "name": self.name,
            "provider": url_provider(self.url) if self.kind == "ha" else None,
            "shared": self.owner is None,
            "created": self.created,
            "last_talked": self.last_talked,
            "kind": self.kind,
            "room_id": self.room_id,
            "visibility": self.visibility,
        }


class FriendStore:
    """Friends and pending invites, stored in .storage."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; call async_load before use."""
        self._store: Store[dict[str, Any]] = FlushableStore(
            hass, FRIENDS_STORE_VERSION, FRIENDS_STORE_KEY, private=True
        )
        self._cipher = UrlCipher(hass)
        self.friends: dict[str, Friend] = {}
        self._invites: list[dict[str, Any]] = []

    async def async_load(self) -> None:
        """Read the stored friends and encrypt legacy plaintext URLs at rest."""
        await self._cipher.async_load()
        data = await self._store.async_load() or {}
        self.friends = {}
        migrated = False
        for raw in data.get("friends", []):
            try:
                friend = Friend(**raw)
            except TypeError:
                continue
            if friend.kind == "ha" and friend.url:
                if friend.url.startswith(ENC_PREFIX):
                    friend.url = self._cipher.decrypt(friend.url)
                else:
                    migrated = True
            if friend.kind == "ha":
                name = clean_friend_name(friend.name, friend.url)
                if name != friend.name:
                    friend.name = name
                    migrated = True
            self.friends[friend.friend_id] = friend
        self._invites = list(data.get("invites", []))
        self._drop_expired()
        if migrated:
            self._save()

    def _data(self) -> dict[str, Any]:
        serialized: list[dict[str, Any]] = []
        for friend in self.friends.values():
            item = asdict(friend)
            if friend.kind == "ha" and friend.url:
                item["url"] = self._cipher.encrypt(friend.url)
            serialized.append(item)
        return {
            "friends": serialized,
            "invites": self._invites,
        }

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)

    def _drop_expired(self) -> None:
        now = time.time()
        self._invites = [i for i in self._invites if i.get("expires", 0) > now]

    # ----- lookups -----

    def visible(self, user_id: str | None) -> list[Friend]:
        """Shared friends plus the user's own, newest first."""
        return sorted(
            (f for f in self.friends.values() if f.owner is None or f.owner == user_id),
            key=lambda f: f.created,
            reverse=True,
        )

    def by_station(self, station_id: str) -> Friend | None:
        """Friend behind a station id."""
        if not station_id.startswith(FRIEND_STATION_PREFIX):
            return None
        return self.friends.get(station_id[len(FRIEND_STATION_PREFIX):])

    def by_secret(self, provided: str) -> Friend | None:
        """Friend whose secret matches; compares in constant time."""
        found = None
        for friend in self.friends.values():
            if friend.kind == "ha" and secrets.compare_digest(provided.encode("utf-8"), friend.secret.encode("utf-8")):
                found = friend
        return found

    def by_url(self, url: str) -> Friend | None:
        """Friend at a base URL."""
        for friend in self.friends.values():
            if friend.kind == "ha" and friend.url == url:
                return friend
        return None

    # ----- invites -----

    def create_invite(self, owner: str | None) -> str:
        """Store a one-time token and return it."""
        self._drop_expired()
        if len(self._invites) >= MAX_PENDING_INVITES:
            self._invites.pop(0)
        token = secrets.token_urlsafe(32)
        self._invites.append(
            {"hash": _hash(token), "owner": owner, "expires": time.time() + INVITE_TTL}
        )
        self._save()
        return token

    def redeem_invite(self, token: str) -> dict[str, Any] | None:
        """Use up a token; return its invite or None when unknown or expired."""
        self._drop_expired()
        wanted = _hash(token)
        for invite in self._invites:
            if secrets.compare_digest(invite["hash"], wanted):
                self._invites.remove(invite)
                self._save()
                return invite
        return None

    # ----- changes -----

    def add(self, name: Any, url: str, secret: str, owner: str | None) -> Friend:
        """Save a friend; the same URL for the same owner is replaced."""
        for old in list(self.friends.values()):
            if old.kind == "ha" and old.url == url and old.owner == owner:
                del self.friends[old.friend_id]
        if len(self.friends) >= MAX_FRIENDS:
            raise ValueError("too_many_friends")
        friend_id = secrets.token_hex(4)
        while friend_id in self.friends:
            friend_id = secrets.token_hex(4)
        friend = Friend(
            friend_id=friend_id,
            name=clean_friend_name(name, url),
            url=url,
            secret=secret,
            owner=owner,
        )
        self.friends[friend_id] = friend
        self._save()
        return friend

    def add_room(self, name: str, room_id: str, owner: str | None) -> Friend:
        """Save a room partner; the same room for the same owner is replaced."""
        for old in list(self.friends.values()):
            if old.kind == "room" and old.room_id == room_id and old.owner == owner:
                del self.friends[old.friend_id]
        if len(self.friends) >= MAX_FRIENDS:
            raise ValueError("too_many_friends")
        friend_id = secrets.token_hex(4)
        while friend_id in self.friends:
            friend_id = secrets.token_hex(4)
        friend = Friend(
            friend_id=friend_id, name=clean_name(name), url="", secret="",
            owner=owner, kind="room", room_id=room_id,
        )
        self.friends[friend_id] = friend
        self._save()
        return friend

    def update(
        self,
        friend: Friend,
        name: str | None = None,
        shared: bool | None = None,
        visibility: str | None = None,
    ) -> None:
        """Rename a friend, move it to shared contacts, or adjust presence visibility."""
        if name is not None:
            friend.name = (
                clean_friend_name(name, friend.url, friend.name)
                if friend.kind == "ha"
                else clean_name(name, friend.name)
            )
        if shared and friend.owner is not None:
            # Public contact metadata must start at conversion. Per-user histories
            # remain under their existing account and station identifiers.
            friend.created = time.time()
            friend.last_talked = None
            friend.owner = None
        if visibility in FRIEND_VISIBILITIES:
            friend.visibility = visibility
        self._save()

    def remove(self, friend: Friend) -> None:
        """Forget a friend."""
        self.friends.pop(friend.friend_id, None)
        self._save()

    def touch(self, friend: Friend) -> None:
        """Remember when we last talked."""
        friend.last_talked = time.time()
        self._save()
