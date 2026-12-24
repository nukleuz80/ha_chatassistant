"""Own ringtones, uploaded once and chosen on every device (v2.34.0).

The files live in /config/chatassistant/ringtones/<id>.<ext>, their names
and owners in a Store. Every signed-in user may upload and play them; only
the uploader or an admin deletes one. Which tone rings is chosen per device
in the card (built-in tones are synthesised there and need no file).
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass
import logging
from pathlib import Path
import re
import secrets
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .runtime_data import get_runtime_data
from .texts import home_text

_LOGGER = logging.getLogger(__name__)

STORE_KEY = "chatassistant.ringtones"
STORE_VERSION = 1
RINGTONE_MAX_BYTES = 3 * 1024 * 1024
RINGTONE_MAX_COUNT = 40
RINGTONE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16}$")
MAX_NAME = 40

EXT_FOR_MIME = {
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/ogg": "ogg",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "audio/m4a": "m4a",
    "audio/aac": "aac",
    "audio/webm": "weba",
    "audio/flac": "flac",
    "audio/x-flac": "flac",
}
MIME_FOR_EXT = {
    "mp3": "audio/mpeg",
    "ogg": "audio/ogg",
    "wav": "audio/wav",
    "m4a": "audio/mp4",
    "aac": "audio/aac",
    "weba": "audio/webm",
    "flac": "audio/flac",
}
_EXT_FROM_NAME = re.compile(r"\.(mp3|ogg|oga|wav|m4a|aac|weba|webm|flac)$", re.IGNORECASE)


def mime_for_upload(mime: str, filename: str) -> str | None:
    """Content type we keep, from the header or (iOS sends none) the file name."""
    plain = (mime or "").split(";")[0].strip().lower()
    if plain in EXT_FOR_MIME:
        return MIME_FOR_EXT[EXT_FOR_MIME[plain]]
    if match := _EXT_FROM_NAME.search(filename or ""):
        ext = match.group(1).lower()
        ext = {"oga": "ogg", "webm": "weba"}.get(ext, ext)
        return MIME_FOR_EXT[ext]
    return None


def clean_name(value: str, fallback: str = "Klingelton") -> str:
    """Display name: no extension, no control characters, short."""
    text = _EXT_FROM_NAME.sub("", str(value or ""))
    text = re.sub(r"[\x00-\x1f\x7f]", "", text).strip()
    return (text or fallback)[:MAX_NAME]


@dataclass(slots=True)
class Ringtone:
    """One uploaded tone."""

    tone_id: str
    name: str
    mime: str
    size: int
    owner: str
    created: float

    @property
    def filename(self) -> str:
        """File in the ringtone folder."""
        return f"{self.tone_id}.{EXT_FOR_MIME[self.mime]}"


class RingtoneStore:
    """Uploaded ringtones of this Home Assistant."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Empty until async_load()."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, STORE_KEY)
        self.tones: dict[str, Ringtone] = {}
        self.loaded = False
        self._lock = asyncio.Lock()

    async def async_ensure_loaded(self) -> RingtoneStore:
        """Load once, on first use."""
        async with self._lock:
            if not self.loaded:
                await self.async_load()
        return self

    @property
    def folder(self) -> Path:
        """Where the files are."""
        return Path(self._hass.config.path("chatassistant", "ringtones"))

    async def async_load(self) -> None:
        """Read the list; entries whose file is gone are dropped."""
        data = await self._store.async_load() or {}
        tones: dict[str, Ringtone] = {}
        for row in data.get("tones") or []:
            try:
                tone = Ringtone(
                    str(row["tone_id"]), clean_name(row["name"]), str(row["mime"]),
                    int(row["size"]), str(row["owner"]), float(row["created"]),
                )
            except (KeyError, TypeError, ValueError):
                continue
            if RINGTONE_ID_RE.match(tone.tone_id) and tone.mime in EXT_FOR_MIME:
                tones[tone.tone_id] = tone
        exists = await self._hass.async_add_executor_job(
            lambda: {t.tone_id for t in tones.values() if (self.folder / t.filename).is_file()}
        )
        self.tones = {k: v for k, v in tones.items() if k in exists}
        self.loaded = True

    async def _async_save(self) -> None:
        await self._store.async_save({"tones": [asdict(t) for t in self.tones.values()]})

    def as_list(self, user_id: str | None, is_admin: bool) -> list[dict[str, Any]]:
        """For the card, oldest first."""
        return [
            {
                "id": t.tone_id,
                "name": t.name,
                "size": t.size,
                "mine": t.owner == user_id,
                "can_delete": is_admin or t.owner == user_id,
            }
            for t in sorted(self.tones.values(), key=lambda t: t.created)
        ]

    async def async_add(self, data: bytes, mime: str, name: str, owner: str) -> Ringtone:
        """Store a new tone; ValueError when full or invalid."""
        if len(self.tones) >= RINGTONE_MAX_COUNT:
            raise ValueError("full")
        if not data or len(data) > RINGTONE_MAX_BYTES or mime not in EXT_FOR_MIME:
            raise ValueError("invalid")
        tone = Ringtone(
            secrets.token_urlsafe(12), clean_name(name, home_text(self._hass, "ringtone_name")), mime, len(data), owner, time.time()
        )

        def write() -> None:
            self.folder.mkdir(parents=True, exist_ok=True)
            (self.folder / tone.filename).write_bytes(data)

        await self._hass.async_add_executor_job(write)
        self.tones[tone.tone_id] = tone
        await self._async_save()
        return tone

    async def async_delete(self, tone_id: str) -> bool:
        """Remove a tone and its file."""
        tone = self.tones.pop(tone_id, None)
        if tone is None:
            return False

        def unlink() -> None:
            try:
                (self.folder / tone.filename).unlink()
            except FileNotFoundError:
                pass

        await self._hass.async_add_executor_job(unlink)
        await self._async_save()
        return True

    async def async_rename(self, tone_id: str, name: str) -> bool:
        """New display name."""
        tone = self.tones.get(tone_id)
        if tone is None:
            return False
        tone.name = clean_name(name, tone.name)
        await self._async_save()
        return True

    def path(self, tone_id: str) -> tuple[Path, Ringtone] | None:
        """File of a tone, for the view."""
        if not RINGTONE_ID_RE.match(tone_id or ""):
            return None
        tone = self.tones.get(tone_id)
        if tone is None:
            return None
        return self.folder / tone.filename, tone


async def async_get_ringtones(hass: HomeAssistant) -> RingtoneStore:
    """The shared, loaded ringtone store."""
    runtime_data = get_runtime_data(hass)
    if runtime_data is not None:
        if runtime_data.ringtones is None:
            runtime_data.ringtones = RingtoneStore(hass)
        return await runtime_data.ringtones.async_ensure_loaded()
    data = hass.data[DOMAIN]
    if "ringtones" not in data:
        data["ringtones"] = RingtoneStore(hass)
    store: RingtoneStore = data["ringtones"]
    return await store.async_ensure_loaded()
