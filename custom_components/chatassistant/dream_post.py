"""Dream jar post: short voice messages for the child's room (stage 1).

A family member records up to a minute, picks a dream and sends it. Nothing
reaches the child's room until a parent (an administrator) has listened and
released the jar. At night a jar opens only when tapped, not with the start
of the sleep music. At most MAX_JARS jars are kept; a jar that is not kept
disappears DROP_AFTER_S after it was opened, and deleting it also deletes
the recording. Off until an administrator switches it on.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import logging
from pathlib import Path
import re
import secrets
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .call_media import normalize_mime
from .const import DOMAIN
from .flush_store import FlushableStore

_LOGGER = logging.getLogger(__name__)

STORE_KEY = f"{DOMAIN}.dream_post"
STORE_VERSION = 1
MAX_JARS = 30
MAX_SECONDS = 60
# A minute of WAV at 16 kHz mono is about 1.9 MB; compressed audio is smaller
MAX_BYTES = 3 * 1024 * 1024
DROP_AFTER_S = 30 * 86400
DEFAULT_NIGHT = (21, 6)
JAR_ID_RE = re.compile(r"^[A-Za-z0-9_-]{22}$")
DREAM_RE = re.compile(r"^[a-z0-9_-]{1,32}$")
OPEN_TRIGGERS = ("tap", "music")
NOTIFICATION_ID = f"{DOMAIN}_dream_post"
_EXT_FOR_MIME = {
    "audio/ogg": "ogg",
    "audio/webm": "weba",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "audio/aac": "aac",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
}


def _now() -> float:
    return dt_util.utcnow().timestamp()


def _fail(key: str) -> ServiceValidationError:
    return ServiceValidationError(translation_domain=DOMAIN, translation_key=key)


@dataclass(slots=True)
class Jar:
    """One recorded message and its state."""

    jar_id: str
    sender: str
    dream: str
    mime: str
    size: int
    seconds: float
    created: float
    released_by: str | None = None
    opened_at: float | None = None
    kept: bool = False

    @property
    def file_name(self) -> str:
        """Name of the recording in the jar folder."""
        return f"{self.jar_id}.{_EXT_FOR_MIME[self.mime]}"

    @classmethod
    def from_dict(cls, raw: object) -> Jar | None:
        """Read a stored jar, None if anything does not fit."""
        if not isinstance(raw, dict):
            return None
        try:
            jar = cls(
                jar_id=str(raw["jar_id"]),
                sender=str(raw["sender"]),
                dream=str(raw["dream"]),
                mime=str(raw["mime"]),
                size=int(raw["size"]),
                seconds=float(raw["seconds"]),
                created=float(raw["created"]),
                released_by=(
                    str(raw["released_by"]) if raw.get("released_by") else None
                ),
                opened_at=(
                    float(raw["opened_at"])
                    if raw.get("opened_at") is not None
                    else None
                ),
                kept=bool(raw.get("kept", False)),
            )
        except (KeyError, TypeError, ValueError):
            return None
        if (
            not JAR_ID_RE.match(jar.jar_id)
            or not DREAM_RE.match(jar.dream)
            or jar.mime not in _EXT_FOR_MIME
        ):
            return None
        return jar


def jar_dir(hass: HomeAssistant) -> Path:
    """Folder of the recordings, apart from the call media that expire daily."""
    return Path(hass.config.path("chatassistant", "dream_post"))


def _write(folder: Path, name: str, data: bytes) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass
    except OSError as err:
        _LOGGER.warning("Could not delete a dream jar recording: %s", err)


def _unlink_all(paths: list[Path]) -> None:
    for path in paths:
        _unlink(path)


def in_window(now: datetime, start: int, end: int) -> bool:
    """Return True if the local hour lies in [start, end), across midnight."""
    if start == end:
        return False
    if start < end:
        return start <= now.hour < end
    return now.hour >= start or now.hour < end


class DreamPost:
    """The jars of this home, their recordings and settings."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; call async_load() before use."""
        self._hass = hass
        self._store: FlushableStore = FlushableStore(
            hass, STORE_VERSION, STORE_KEY, private=True
        )
        self._jars: dict[str, Jar] = {}
        self.enabled = False
        self.night = DEFAULT_NIGHT

    async def async_load(self) -> None:
        """Read the jars and settings."""
        raw = await self._store.async_load()
        data = raw if isinstance(raw, dict) else {}
        jars = data.get("jars")
        for item in jars if isinstance(jars, list) else []:
            if (jar := Jar.from_dict(item)) is not None:
                self._jars[jar.jar_id] = jar
        self.enabled = bool(data.get("enabled", False))
        night = data.get("night")
        if (
            isinstance(night, list)
            and len(night) == 2
            and all(isinstance(h, int) and 0 <= h <= 23 for h in night)
        ):
            self.night = (night[0], night[1])

    def _save(self) -> None:
        self._store.async_delay_save(self._data, 2)

    def _data(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "night": list(self.night),
            "jars": [asdict(jar) for jar in self._jars.values()],
        }

    async def async_flush(self) -> None:
        """Write a pending save now."""
        await self._store.async_flush()

    def configure(
        self, *, enabled: bool | None = None, night: tuple[int, int] | None = None
    ) -> None:
        """Change the settings (administrators only, checked by the caller)."""
        if enabled is not None:
            self.enabled = enabled
        if night is not None:
            self.night = night
        self._save()

    def settings(self) -> dict[str, Any]:
        """Settings for the card."""
        return {
            "enabled": self.enabled,
            "night": list(self.night),
            "max_jars": MAX_JARS,
            "max_seconds": MAX_SECONDS,
            "max_bytes": MAX_BYTES,
        }

    def get(self, jar_id: str) -> Jar | None:
        """Return a jar by id."""
        return self._jars.get(jar_id)

    def may_see(self, jar: Jar, user_id: str, is_admin: bool) -> bool:
        """Parents see every jar, the sender their own, others released ones."""
        return is_admin or jar.sender == user_id or jar.released_by is not None

    def list_for(self, user_id: str, is_admin: bool) -> list[dict[str, Any]]:
        """Jars this user may see, newest first."""
        return [
            self._public(jar, user_id, is_admin)
            for jar in sorted(self._jars.values(), key=lambda j: -j.created)
            if self.may_see(jar, user_id, is_admin)
        ]

    def _public(self, jar: Jar, user_id: str, is_admin: bool) -> dict[str, Any]:
        expires = (
            jar.opened_at + DROP_AFTER_S
            if jar.opened_at is not None and not jar.kept
            else None
        )
        return {
            "id": jar.jar_id,
            "dream": jar.dream,
            "seconds": jar.seconds,
            "mime": jar.mime,
            "created": jar.created,
            "released": jar.released_by is not None,
            "opened_at": jar.opened_at,
            "kept": jar.kept,
            "expires": expires,
            "own": jar.sender == user_id,
            # Who sent it is for the parents and the sender only
            "sender": jar.sender if is_admin or jar.sender == user_id else None,
        }

    async def async_announce(self) -> None:
        """Tell the parents that a jar waits, without naming anybody."""
        texts = await async_get_translations(
            self._hass, self._hass.config.language, "common", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.common.dream_post_"
        persistent_notification.async_create(
            self._hass,
            texts[f"{prefix}waiting"],
            title=texts[f"{prefix}title"],
            notification_id=NOTIFICATION_ID,
        )

    def _settled(self) -> None:
        """Take the notification away once no jar waits any more."""
        if all(jar.released_by for jar in self._jars.values()):
            persistent_notification.async_dismiss(self._hass, NOTIFICATION_ID)

    async def async_add(
        self, user_id: str, data: bytes, mime: str, dream: str, seconds: float
    ) -> dict[str, Any]:
        """Store a new recording as an unreleased jar."""
        if not self.enabled:
            raise _fail("dream_post_off")
        plain = normalize_mime(mime)
        if plain is None or plain not in _EXT_FOR_MIME:
            raise _fail("dream_post_format")
        if not data or len(data) > MAX_BYTES or not 0 < seconds <= MAX_SECONDS:
            raise _fail("dream_post_length")
        if not DREAM_RE.match(dream):
            raise _fail("dream_post_dream")
        if len(self._jars) >= MAX_JARS:
            raise _fail("dream_post_full")
        jar = Jar(
            jar_id=secrets.token_urlsafe(16),
            sender=user_id,
            dream=dream,
            mime=plain,
            size=len(data),
            seconds=round(seconds, 1),
            created=_now(),
        )
        try:
            await self._hass.async_add_executor_job(
                _write, jar_dir(self._hass), jar.file_name, data
            )
        except OSError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="dream_post_store"
            ) from err
        self._jars[jar.jar_id] = jar
        self._save()
        return self._public(jar, user_id, False)

    def _require(self, jar_id: str, user_id: str, is_admin: bool) -> Jar:
        jar = self._jars.get(jar_id)
        if jar is None or not self.may_see(jar, user_id, is_admin):
            raise _fail("dream_post_missing")
        return jar

    def release(self, jar_id: str, user_id: str) -> dict[str, Any]:
        """A parent has listened and lets the jar into the child's room."""
        jar = self._require(jar_id, user_id, True)
        jar.released_by = user_id
        self._save()
        self._settled()
        return self._public(jar, user_id, True)

    def keep(self, jar_id: str, user_id: str, keep: bool) -> dict[str, Any]:
        """A parent keeps the jar beyond the 30 days after opening."""
        jar = self._require(jar_id, user_id, True)
        jar.kept = keep
        self._save()
        return self._public(jar, user_id, True)

    def open(
        self, jar_id: str, user_id: str, is_admin: bool, trigger: str
    ) -> dict[str, Any]:
        """Open a released jar; at night only a tap opens it."""
        jar = self._require(jar_id, user_id, is_admin)
        if jar.released_by is None:
            raise _fail("dream_post_not_released")
        if trigger != "tap" and in_window(dt_util.now(), *self.night):
            raise _fail("dream_post_tap_only")
        if jar.opened_at is None:
            jar.opened_at = _now()
            self._save()
        return self._public(jar, user_id, is_admin)

    async def async_delete(self, jar_id: str, user_id: str, is_admin: bool) -> None:
        """Delete a jar and its recording: parents any, the sender their own."""
        jar = self._require(jar_id, user_id, is_admin)
        if not is_admin and jar.sender != user_id:
            raise _fail("dream_post_missing")
        await self._async_drop([jar])

    async def _async_drop(self, jars: list[Jar]) -> None:
        if not jars:
            return
        folder = jar_dir(self._hass)
        for jar in jars:
            self._jars.pop(jar.jar_id, None)
        self._save()
        self._settled()
        await self._hass.async_add_executor_job(
            _unlink_all, [folder / jar.file_name for jar in jars]
        )

    async def async_prune(self) -> int:
        """Drop jars opened more than 30 days ago and not kept."""
        cutoff = _now() - DROP_AFTER_S
        old = [
            jar
            for jar in self._jars.values()
            if not jar.kept and jar.opened_at is not None and jar.opened_at < cutoff
        ]
        await self._async_drop(old)
        return len(old)

    async def async_remove_user(self, user_id: str) -> None:
        """A removed user takes their jars and recordings along."""
        await self._async_drop(
            [jar for jar in self._jars.values() if jar.sender == user_id]
        )

    def path_for(self, jar: Jar) -> Path:
        """File of a jar's recording."""
        return jar_dir(self._hass) / jar.file_name


def get_dream_post(hass: HomeAssistant) -> DreamPost:
    """Return the loaded dream post of this Home Assistant."""
    post = hass.data.get(DOMAIN, {}).get("dream_post")
    if not isinstance(post, DreamPost):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="not_loaded"
        )
    return post


async def async_setup_dream_post(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Load the jars, prune daily and forget removed users."""
    post = DreamPost(hass)
    await post.async_load()
    await post.async_prune()
    hass.data[DOMAIN]["dream_post"] = post

    async def _unload() -> None:
        await post.async_flush()
        if hass.data.get(DOMAIN, {}).get("dream_post") is post:
            hass.data[DOMAIN].pop("dream_post")

    entry.async_on_unload(_unload)

    async def _prune(_now: datetime) -> None:
        await post.async_prune()

    entry.async_on_unload(
        async_track_time_interval(hass, _prune, timedelta(days=1))
    )

    async def _on_user_removed(event: Event) -> None:
        if user_id := str(event.data.get("user_id") or ""):
            await post.async_remove_user(user_id)

    entry.async_on_unload(hass.bus.async_listen("user_removed", _on_user_removed))

