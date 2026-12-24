"""Videos and voice messages sent in the chat of a call (v2.12.0).

Pictures still travel inline in the chat message. Videos and voice messages
are too big for a websocket message, so the card uploads them here first and
the chat message only carries the id. Files expire after a day.
"""
from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path
import re
import secrets
from threading import Lock
import time

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

CALL_MEDIA_MAX_BYTES = 20 * 1024 * 1024
# Partners on a paired Home Assistant get the file inline (base64 in JSON,
# Home Assistant accepts 16 MB per request)
CALL_MEDIA_REMOTE_MAX_BYTES = 8 * 1024 * 1024
CALL_MEDIA_TOTAL_BYTES = 200 * 1024 * 1024
_SAVE_LOCK = Lock()
CALL_MEDIA_TTL = 24 * 3600
CALL_MEDIA_KINDS = ("video", "voice", "audio")
MEDIA_ID_RE = re.compile(r"^[A-Za-z0-9_-]{22}$")

# Only types browsers play; the extension also decides the served type
_EXT_FOR_MIME = {
    "video/mp4": "mp4",
    "video/webm": "webm",
    "video/quicktime": "mov",
    "audio/ogg": "ogg",
    "audio/webm": "weba",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "audio/aac": "aac",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
}
_MIME_FOR_EXT = {
    "mp4": "video/mp4",
    "webm": "video/webm",
    "mov": "video/quicktime",
    "ogg": "audio/ogg",
    "weba": "audio/webm",
    "m4a": "audio/mp4",
    "aac": "audio/aac",
    "mp3": "audio/mpeg",
    "wav": "audio/wav",
}


@dataclass(slots=True)
class CallMedia:
    """A stored file."""

    media_id: str
    kind: str
    mime: str
    size: int


def normalize_mime(mime: str) -> str | None:
    """Return the plain content type if it is one we keep, else None."""
    plain = (mime or "").split(";")[0].strip().lower()
    return plain if plain in _EXT_FOR_MIME else None


def media_dir(hass: HomeAssistant) -> Path:
    """Folder of the call media files."""
    return Path(hass.config.path("chatassistant", "call_media"))


def _cleanup(folder: Path, incoming: int) -> None:
    """Expire files and make space for the next upload, oldest first."""
    if incoming > CALL_MEDIA_TOTAL_BYTES:
        raise ValueError("bad size")
    cutoff = time.time() - CALL_MEDIA_TTL
    total = incoming
    files = []
    for path in folder.iterdir():
        if path.is_symlink() or not path.is_file():
            continue
        stat = path.stat()
        total += stat.st_size
        files.append((stat.st_mtime, path, stat.st_size))
    for modified, path, size in sorted(files):
        if modified >= cutoff and total <= CALL_MEDIA_TOTAL_BYTES:
            break
        try:
            path.unlink()
        except OSError as err:
            _LOGGER.debug("Call media cleanup failed: %s", type(err).__name__)
        else:
            total -= size
    if total > CALL_MEDIA_TOTAL_BYTES:
        raise OSError("Call media storage limit reached")


def prune_media(hass: HomeAssistant) -> None:
    """Delete expired files even when nothing new is stored (blocking)."""
    folder = media_dir(hass)
    if folder.is_dir():
        with _SAVE_LOCK:
            _cleanup(folder, 0)


def save_media(hass: HomeAssistant, data: bytes, mime: str, kind: str) -> CallMedia:
    """Store a file and return its description (blocking)."""
    plain = normalize_mime(mime)
    if plain is None or kind not in CALL_MEDIA_KINDS:
        raise ValueError("unsupported media")
    if not data or len(data) > CALL_MEDIA_MAX_BYTES:
        raise ValueError("bad size")
    folder = media_dir(hass)
    folder.mkdir(parents=True, exist_ok=True)
    media_id = secrets.token_urlsafe(16)
    with _SAVE_LOCK:
        _cleanup(folder, len(data))
        (folder / f"{media_id}.{kind}.{_EXT_FOR_MIME[plain]}").write_bytes(data)
    return CallMedia(media_id, kind, plain, len(data))


def find_media(hass: HomeAssistant, media_id: str) -> tuple[Path, CallMedia] | None:
    """Locate a stored file by id (blocking); None if unknown or expired."""
    if not MEDIA_ID_RE.match(media_id or ""):
        return None
    for path in media_dir(hass).glob(f"{media_id}.*.*"):
        _id, kind, ext = path.name.split(".", 2)
        if kind not in CALL_MEDIA_KINDS or ext not in _MIME_FOR_EXT:
            continue
        try:
            stat = path.stat()
        except OSError:
            return None
        if stat.st_mtime < time.time() - CALL_MEDIA_TTL:
            return None
        return path, CallMedia(media_id, kind, _MIME_FOR_EXT[ext], stat.st_size)
    return None
