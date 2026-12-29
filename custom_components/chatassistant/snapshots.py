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

_LEGACY_DIR = ("www", "chatassistant", "history")


def snapshot_dir(hass: HomeAssistant) -> Path:
    """Return the private snapshot directory."""
    return Path(hass.config.path(*SNAPSHOT_DIR))


def snapshot_path(hass: HomeAssistant, filename: str) -> Path | None:
    """Return the path of a snapshot, or None for an invalid name."""
    if not re.match(SNAPSHOT_FILENAME_RE, filename):
        return None
    return snapshot_dir(hass) / filename


DOOR_MAX_FILES = 50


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
    path.write_bytes(image)
    _prune(path.parent, "door_*", DOOR_MAX_FILES, 0, None)
    return snapshot_url(path.name)


def save_snapshot(hass: HomeAssistant, image: bytes) -> tuple[str, Path]:
    """Store a snapshot under a random name and prune old ones."""
    directory = snapshot_dir(hass)
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"snap_{int(time.time() * 1000)}_{secrets.token_hex(8)}.jpg"
    path = directory / filename
    path.write_bytes(image)

    files = sorted(directory.glob("snap_*.jpg"), key=lambda p: p.stat().st_mtime)
    for old in files[:-SNAPSHOT_MAX_FILES]:
        try:
            old.unlink()
        except OSError as err:
            _LOGGER.warning("Could not prune snapshot %s: %s", old, err)
    return filename, path


def delete_snapshot(hass: HomeAssistant, filename: str) -> bool:
    """Delete a snapshot; return True when a file was removed."""
    path = snapshot_path(hass, filename)
    if path is None or not path.is_file():
        return False
    try:
        path.unlink()
    except OSError as err:
        _LOGGER.warning("Could not delete snapshot %s: %s", path, err)
        return False
    return True


def prune_snapshots(hass: HomeAssistant, retention_days: int, now: float | None = None) -> int:
    """Delete snapshots older than retention_days (and enforce SNAPSHOT_MAX_FILES)."""
    directory = snapshot_dir(hass)
    if not directory.is_dir():
        return 0
    return _prune(directory, "snap_*.jpg", SNAPSHOT_MAX_FILES, retention_days, now) + _prune(
        directory, "door_*", DOOR_MAX_FILES, retention_days, now
    )


def _prune(
    directory: Path, pattern: str, maximum: int, retention_days: int, now: float | None
) -> int:
    files = sorted(directory.glob(pattern), key=lambda p: p.stat().st_mtime)
    removed = 0
    cutoff = (now or time.time()) - max(0, int(retention_days)) * 86400
    kept: list[Path] = []
    for path in files:
        if retention_days > 0:
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink()
                    removed += 1
                    continue
            except OSError as err:
                _LOGGER.warning("Could not prune snapshot %s: %s", path.name, err)
        kept.append(path)
    for old in kept[:-maximum]:
        try:
            old.unlink()
            removed += 1
        except OSError as err:
            _LOGGER.warning("Could not prune snapshot %s: %s", old.name, err)
    return removed


def clear_snapshots(hass: HomeAssistant) -> int:
    """Delete every stored visitor snapshot."""
    directory = snapshot_dir(hass)
    if not directory.is_dir():
        return 0
    removed = 0
    for path in (*directory.glob("snap_*.jpg"), *directory.glob("door_*")):
        try:
            path.unlink()
            removed += 1
        except OSError as err:
            _LOGGER.warning("Could not delete snapshot %s: %s", path.name, err)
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
