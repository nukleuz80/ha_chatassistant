"""Visitor snapshot storage for ChatAssistant (blocking helpers, run in executor)."""
from __future__ import annotations

import logging
from pathlib import Path
import re
import secrets
import time

from homeassistant.core import HomeAssistant

from .const import (
    SNAPSHOT_DIR,
    SNAPSHOT_FILENAME_RE,
    SNAPSHOT_MAX_FILES,
    SNAPSHOT_URL_PREFIX,
)

_LOGGER = logging.getLogger(__name__)

DOOR_MAX_FILES = 50
_LEGACY_DIR = ("www", "chatassistant", "history")


def snapshot_dir(hass: HomeAssistant) -> Path:
    """Return the private snapshot directory."""
    return Path(hass.config.path(*SNAPSHOT_DIR))


def snapshot_path(hass: HomeAssistant, filename: str) -> Path | None:
    """Return the path of a snapshot, or None for an invalid name."""
    if not re.match(SNAPSHOT_FILENAME_RE, filename):
        return None
    return snapshot_dir(hass) / filename


def door_snapshot_url(hass: HomeAssistant, ring_id: str) -> str | None:
    """Resolve existing pictures in the executor."""
    for ext in ("jpg", "png"):
        path = snapshot_path(hass, f"door_{ring_id}.{ext}")
        if path and path.is_file():
            return snapshot_url(path.name)
    return None


def save_door_snapshot(hass: HomeAssistant, ring_id: str, image: bytes) -> str:
    """Use the random ring ID so no image URL goes on the bus."""
    ext = "png" if image.startswith(b"\x89PNG") else "jpg"
    path = snapshot_path(hass, f"door_{ring_id}.{ext}")
    if path is None:
        raise ValueError("Invalid ring ID")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Keep incomplete images outside the set of servable snapshot names.
    pending = path.with_name(f".{secrets.token_hex(16)}.tmp")
    pending.touch(mode=0o600, exist_ok=False)
    try:
        if pending.write_bytes(image) != len(image):
            raise OSError("Incomplete door snapshot")
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
    _prune(path.parent, "door_*", DOOR_MAX_FILES, 0, None)
    return snapshot_url(path.name)


def save_snapshot(hass: HomeAssistant, image: bytes) -> tuple[str, Path]:
    """Store a snapshot under a random name and prune old ones."""
    directory = snapshot_dir(hass)
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"snap_{int(time.time() * 1000)}_{secrets.token_hex(8)}.jpg"
    path = directory / filename
    path.write_bytes(image)

    _prune(directory, "snap_*.jpg", SNAPSHOT_MAX_FILES, 0, None)
    return filename, path


def delete_snapshot(hass: HomeAssistant, filename: str) -> bool:
    """Delete a snapshot; return True when a file was removed."""
    path = snapshot_path(hass, filename)
    if path is None or not path.is_file():
        return False
    try:
        path.unlink()
    except OSError as err:
        _LOGGER.warning("Could not delete snapshot (%s)", type(err).__name__)
        return False
    return True


def prune_snapshots(
    hass: HomeAssistant, retention_days: int, now: float | None = None
) -> int:
    """Apply one retention period and separate call and doorbell limits."""
    directory = snapshot_dir(hass)
    if not directory.is_dir():
        return 0
    calls = _prune(directory, "snap_*.jpg", SNAPSHOT_MAX_FILES, retention_days, now)
    return calls + _prune(directory, "door_*", DOOR_MAX_FILES, retention_days, now)


def _prune(
    directory: Path, pattern: str, maximum: int, retention_days: int, now: float | None
) -> int:
    files: list[tuple[float, Path]] = []
    for path in directory.glob(pattern):
        if not re.fullmatch(SNAPSHOT_FILENAME_RE, path.name):
            continue
        try:
            files.append((path.stat().st_mtime, path))
        except FileNotFoundError:
            # Another door or the history view already removed this picture.
            continue
    cutoff = (now or time.time()) - retention_days * 86400
    removed = 0
    for index, (modified, path) in enumerate(sorted(files, reverse=True)):
        if index < maximum and (retention_days <= 0 or modified >= cutoff):
            continue
        try:
            path.unlink()
            removed += 1
        except FileNotFoundError:
            continue
        except OSError as err:
            _LOGGER.warning("Could not prune snapshot (%s)", type(err).__name__)
    return removed


def clear_snapshots(hass: HomeAssistant) -> int:
    """Delete every stored visitor snapshot."""
    directory = snapshot_dir(hass)
    if not directory.is_dir():
        return 0
    removed = 0
    for path in directory.iterdir():
        if not re.fullmatch(SNAPSHOT_FILENAME_RE, path.name):
            continue
        try:
            path.unlink()
            removed += 1
        except OSError as err:
            _LOGGER.warning("Could not delete snapshot (%s)", type(err).__name__)
    return removed


def snapshot_url(filename: str) -> str:
    """Return the authenticated URL path of a snapshot."""
    return f"{SNAPSHOT_URL_PREFIX}{filename}"


def migrate_legacy_snapshots(hass: HomeAssistant) -> None:
    """Move snapshots out of the public /config/www folder (pre 2.2.0)."""
    legacy = Path(hass.config.path(*_LEGACY_DIR))
    if not legacy.is_dir():
        return
    target = snapshot_dir(hass)
    moved = 0
    for old in legacy.glob("snap_*.jpg"):
        target.mkdir(parents=True, exist_ok=True)
        new = target / f"snap_{int(old.stat().st_mtime * 1000)}_{secrets.token_hex(8)}.jpg"
        try:
            old.replace(new)
            moved += 1
        except OSError as err:
            _LOGGER.warning("Could not move legacy snapshot %s: %s", old, err)
    if moved:
        _LOGGER.info(
            "Moved %d visitor snapshots out of the public www folder", moved
        )
