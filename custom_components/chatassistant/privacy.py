"""Privacy helpers: URL masking, log redaction and at-rest URL encryption."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import re
from typing import Any
from urllib.parse import urlsplit

from aiohttp import ClientConnectorError
from cryptography.fernet import Fernet, InvalidToken
import idna

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

PRIVACY_KEY_STORE = "chatassistant.privacy_key"
PRIVACY_KEY_VERSION = 1
_KEY_LOCK: HassKey[asyncio.Lock] = HassKey(f"{PRIVACY_KEY_STORE}_lock")
ENC_PREFIX = "enc:v1:"

_TAILNET = ipaddress.ip_network("100.64.0.0/10")

_URL_TEXT_RE = re.compile(
    r"(?:https?|wss?)://(?:\[[^\s\]\"'\\<>]*\])?[^\s\"'\\<>)\]]*",
    re.IGNORECASE,
)
_CONNECTOR_ERROR_RE = re.compile(r"\ACannot connect to host \S+ ssl:", re.IGNORECASE)
_CONNECTOR_DETAIL_RE = re.compile(
    r"(?<=\bCannot connect to host )[^\r\n\"\\]+", re.IGNORECASE
)
_DNS_HOST_TEXT_RE = re.compile(r"[^\s:/\\@,;!?()[\]{}<>\"'=]+")
_IPV6_HOST_TEXT_RE = re.compile(
    r"(?<![\w:])[a-f0-9:][a-f0-9:.]*(?:%[\w.~-]+)?(?![\w:%])",
    re.IGNORECASE,
)
_SENSITIVE_HOST_RE = re.compile(
    r"\b[A-Za-z0-9.-]+\.(?:ui\.nabu\.casa|ts\.net|trycloudflare\.com|"
    r"cloudflareaccess\.com|duckdns\.org)(?::\d{1,5})?\b",
    re.IGNORECASE,
)
_TAILNET_IP_RE = re.compile(
    r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}(?::\d{1,5})?\b"
)
_MAX_REDACT_LENGTH = 4000
_INVITE_RE = re.compile(r"\bCAF[12]\.[A-Za-z0-9_-]{8,}\b")
_HEADER_SECRET_RE = re.compile(
    r"((?:X-ChatAssistant-Key|CF-Access-Client-Secret|Authorization)\s*[:=]\s*)\S+",
    re.IGNORECASE,
)


def _short_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:6]


def _in_tailnet(host: str) -> bool:
    try:
        return ipaddress.ip_address(host) in _TAILNET
    except ValueError:
        return False


def _normalize_host(host: str) -> str:
    """Use a canonical spelling for comparisons without changing the saved URL."""
    host = host.rstrip(".")
    if ":" in host:
        try:
            return ipaddress.ip_address(host).compressed
        except ValueError:
            return host.lower()
    if not host.isascii():
        try:
            return idna.encode(host, uts46=True).decode("ascii").rstrip(".")
        except idna.IDNAError:
            pass
    return host.lower()


def _url_host(url: str | None) -> str:
    try:
        return _normalize_host(urlsplit(url or "").hostname or "")
    except ValueError:
        return ""


def url_provider(url: str | None) -> str:
    """Return a neutral provider category without exposing hostnames."""
    host = _url_host(url)
    if host.endswith(".ui.nabu.casa"):
        return "nabu_casa"
    if host.endswith(".ts.net") or _in_tailnet(host):
        return "tailscale"
    if host.endswith(".duckdns.org"):
        return "duckdns"
    if "cloudflare" in host:
        return "cloudflare"
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            return "local"
    except ValueError:
        pass
    if host == "localhost" or host.endswith(".local"):
        return "local"
    return "custom"


def mask_url(url: str | None) -> str:
    """Mask a URL into an opaque non-reversible label like '[nabu_casa#a3f8c1]'."""
    raw = (url or "").strip().rstrip("/")
    if not raw:
        return ""
    kind = url_provider(raw)
    return f"[{kind}#{_short_hash(raw.lower())}]"


def mask_host(host: str | None) -> str:
    """Mask a hostname or IP address for safe logging."""
    raw = (host or "").strip()
    if not raw:
        return ""
    lower = raw.lower()
    if lower in ("127.0.0.1", "::1", "localhost"):
        return "[local]"
    kind = url_provider(f"https://{raw}")
    label = "host" if kind == "custom" else kind
    return f"[{label}#{_short_hash(lower)}]"


def redact_sensitive_text(text: Any, *, url: str | None = None) -> str:
    """Strip URLs, remote hosts, invites and keys, including the host of url."""
    if text is None:
        return ""
    if isinstance(text, ClientConnectorError):
        return type(text).__name__
    # Error texts are short. The cap keeps every pattern below linear in practice.
    value = str(text)[:_MAX_REDACT_LENGTH]
    if not value:
        return ""
    # Signaling passes the string form. The nested OS/TLS error can repeat the
    # target or resolved IP even after quotes, so discard the entire detail.
    if _CONNECTOR_ERROR_RE.match(value):
        return "Cannot connect to host [redacted]"
    value = _HEADER_SECRET_RE.sub(r"\1[redacted]", value)
    value = _INVITE_RE.sub("[invite-code]", value)
    value = _URL_TEXT_RE.sub(lambda m: mask_url(m.group(0)), value)
    value = _CONNECTOR_DETAIL_RE.sub("[redacted]", value)
    if host := _url_host(url):
        pattern = _IPV6_HOST_TEXT_RE if ":" in host else _DNS_HOST_TEXT_RE
        value = pattern.sub(
            lambda match: (
                "[redacted]" if _normalize_host(match[0]) == host else match[0]
            ),
            value,
        )
    value = _SENSITIVE_HOST_RE.sub(
        lambda m: mask_host(m.group(0).split(":", 1)[0]), value
    )
    value = _TAILNET_IP_RE.sub(
        lambda m: f"[tailscale#{_short_hash(m.group(0).split(':', 1)[0])}]", value
    )
    return value


class UrlCipher:
    """Encrypts stored partner URLs at rest using a local HA storage key."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the cipher; call async_load() before persisting URLs."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, PRIVACY_KEY_VERSION, PRIVACY_KEY_STORE, private=True
        )
        self._fernet: Fernet | None = None
        self._key = b""

    async def async_load(self) -> None:
        """Load or generate the local encryption key."""
        # Without a key, a second instance has to wait for the first one's
        async with self._hass.data.setdefault(_KEY_LOCK, asyncio.Lock()):
            await self._async_load()

    async def _async_load(self) -> None:
        if self._fernet is not None:
            return
        data = await self._store.async_load()
        raw_key = data.get("key") if isinstance(data, dict) else None
        if isinstance(raw_key, str) and raw_key:
            try:
                self._fernet = Fernet(raw_key.encode("ascii"))
                self._key = raw_key.encode("ascii")
                return
            except (ValueError, TypeError):
                pass
        key = Fernet.generate_key()
        self._fernet = Fernet(key)
        data = {"key": key.decode("ascii")}
        await self._store.async_save(data)
        # The store only logs a failed write. Marks of a key that is gone after a
        # restart would look like other values, so there are none without it.
        if await self._store.async_load() == data:
            self._key = key

    @property
    def ready(self) -> bool:
        """True once the encryption key has been loaded."""
        return self._fernet is not None

    def fingerprint(self, value: str) -> str:
        """Return a short mark to compare values that nobody can turn back."""
        if not value or not self._key:
            return ""
        return hmac.new(self._key, value.encode("utf-8"), hashlib.sha256).hexdigest()[:16]

    def encrypt(self, url: str) -> str:
        """Encrypt a plaintext URL for storage, or keep empty strings empty."""
        if not url or url.startswith(ENC_PREFIX):
            return url
        if self._fernet is None:
            return url
        token = self._fernet.encrypt(url.encode("utf-8")).decode("ascii")
        return f"{ENC_PREFIX}{token}"

    def decrypt(self, stored: str) -> str:
        """Decrypt a stored URL, transparently accepting legacy plaintext URLs."""
        if not stored or not stored.startswith(ENC_PREFIX):
            return stored
        if self._fernet is None:
            return ""
        token = stored[len(ENC_PREFIX) :].encode("ascii")
        try:
            return self._fernet.decrypt(token).decode("utf-8")
        except InvalidToken:
            return ""
