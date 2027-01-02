"""Visitor and manual camera snapshot storage (blocking helpers, run in executor)."""
from __future__ import annotations

from collections.abc import Collection
from io import BytesIO
import logging
import os
from pathlib import Path
import re
import secrets
import time

from homeassistant.core import HomeAssistant

from .const import (
    CAM_MAX_FILES,
    SNAPSHOT_DIR,
    SNAPSHOT_FILENAME_RE,
    SNAPSHOT_MAX_BYTES,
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


def _write_atomic(path: Path, image: bytes) -> None:
    """Write image bytes atomically via a temporary file in the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        tmp.write_bytes(image)
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def save_door_snapshot_with_pruned(
    hass: HomeAssistant,
    ring_id: str,
    image: bytes,
    *,
    keep_names: Collection[str] = (),
) -> tuple[str, list[str]]:
    """Store a doorbell picture atomically and return (url, pruned_filenames)."""
    ext = "png" if image.startswith(b"\x89PNG") else "jpg"
    path = snapshot_path(hass, f"door_{ring_id}.{ext}")
    if path is None:
        raise ValueError("Invalid ring ID")
    _write_atomic(path, image)
    removed = _prune(
        path.parent,
        "door_*",
        DOOR_MAX_FILES,
        0,
        None,
        keep_names=keep_names,
        newest_name=path.name,
    )
    return snapshot_url(path.name), removed


def save_door_snapshot(
    hass: HomeAssistant,
    ring_id: str,
    image: bytes,
    *,
    keep_names: Collection[str] = (),
    pruned_out: list[str] | None = None,
) -> str:
    """Use the random ring ID so no image URL goes on the bus."""
    url, removed = save_door_snapshot_with_pruned(
        hass, ring_id, image, keep_names=keep_names
    )
    if pruned_out is not None:
        pruned_out.extend(removed)
    return url


def save_cam_snapshot(
    hass: HomeAssistant,
    picture_id: str,
    image: bytes,
    *,
    keep_names: Collection[str] = (),
) -> tuple[str, str, list[str]]:
    """Store a manual camera snapshot atomically and prune old unkept cam_* files."""
    if len(image) > SNAPSHOT_MAX_BYTES:
        raise ValueError("Snapshot exceeds maximum size")
    if image.startswith(b"\x89PNG\r\n\x1a\n"):
        ext = "png"
    elif image.startswith(b"\xff\xd8\xff"):
        ext = "jpg"
    else:
        raise ValueError("Unsupported snapshot image format")
    path = snapshot_path(hass, f"cam_{picture_id}.{ext}")
    if path is None:
        raise ValueError("Invalid picture ID")
    _write_atomic(path, image)
    removed = _prune(
        path.parent,
        "cam_*",
        CAM_MAX_FILES,
        0,
        None,
        keep_names=keep_names,
        newest_name=path.name,
    )
    return path.name, snapshot_url(path.name), removed


def read_snapshot_bytes(hass: HomeAssistant, filename: str) -> bytes | None:
    """Read raw snapshot bytes in the executor, or None if missing/invalid."""
    path = snapshot_path(hass, filename)
    if path is None or not path.is_file():
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) > SNAPSHOT_MAX_BYTES:
        return None
    return data


def save_snapshot(hass: HomeAssistant, image: bytes) -> tuple[str, Path]:
    """Store a snapshot under a random name and prune old ones."""
    directory = snapshot_dir(hass)
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"snap_{int(time.time() * 1000)}_{secrets.token_hex(8)}.jpg"
    path = directory / filename
    _write_atomic(path, image)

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


def list_cam_and_door_files(hass: HomeAssistant) -> list[tuple[str, int, float]]:
    """Return (filename, size_bytes, mtime) for stored cam_* and door_* files."""
    directory = snapshot_dir(hass)
    if not directory.is_dir():
        return []
    result: list[tuple[str, int, float]] = []
    for entry in directory.iterdir():
        name = entry.name
        if not name.startswith(("cam_", "door_")):
            continue
        if not re.match(SNAPSHOT_FILENAME_RE, name):
            continue
        try:
            stat = entry.stat()
        except OSError:
            continue
        if entry.is_file():
            result.append((name, stat.st_size, stat.st_mtime))
    return result


def make_preview_bytes(
    hass: HomeAssistant, filename: str, *, max_size: int = 360
) -> bytes | None:
    """Generate an in-memory JPEG thumbnail in the executor without disk writes."""
    raw = read_snapshot_bytes(hass, filename)
    if raw is None:
        return None
    from PIL import Image, ImageOps

    try:
        with Image.open(BytesIO(raw)) as img:
            transposed = ImageOps.exif_transpose(img)
            transposed.thumbnail((max_size, max_size))
            if transposed.mode not in ("RGB", "L"):
                transposed = transposed.convert("RGB")
            out = BytesIO()
            transposed.save(out, format="JPEG", quality=75)
            return out.getvalue()
    except Exception:  # noqa: BLE001 - invalid/unsupported image bytes
        return None


def prune_snapshots_removed(
    hass: HomeAssistant,
    retention_days: int,
    now: float | None = None,
    *,
    keep_names: Collection[str] = (),
) -> list[str]:
    """Apply retention and per-group limits, returning removed filenames."""
    directory = snapshot_dir(hass)
    if not directory.is_dir():
        return []
    removed: list[str] = []
    removed.extend(
        _prune(directory, "snap_*.jpg", SNAPSHOT_MAX_FILES, retention_days, now)
    )
    removed.extend(
        _prune(
            directory,
            "door_*",
            DOOR_MAX_FILES,
            retention_days,
            now,
            keep_names=keep_names,
        )
    )
    removed.extend(
        _prune(
            directory,
            "cam_*",
            CAM_MAX_FILES,
            retention_days,
            now,
            keep_names=keep_names,
        )
    )
    return removed


def prune_snapshots(
    hass: HomeAssistant,
    retention_days: int,
    now: float | None = None,
    *,
    keep_names: Collection[str] = (),
) -> int:
    """Apply one retention period and separate call, doorbell and camera limits."""
    return len(
        prune_snapshots_removed(
            hass, retention_days, now, keep_names=keep_names
        )
    )


def _prune(
    directory: Path,
    pattern: str,
    maximum: int,
    retention_days: int,
    now: float | None,
    *,
    keep_names: Collection[str] = (),
    newest_name: str | None = None,
) -> list[str]:
    protected = set(keep_names)
    files: list[tuple[bool, float, Path]] = []
    for path in directory.glob(pattern):
        if not re.fullmatch(SNAPSHOT_FILENAME_RE, path.name):
            continue
        if path.name in protected:
            continue
        try:
            files.append((path.name == newest_name, path.stat().st_mtime, path))
        except FileNotFoundError:
            # Another door or the history view already removed this picture.
            continue
    cutoff = (now or time.time()) - retention_days * 86400
    removed: list[str] = []
    for index, (is_newest, modified, path) in enumerate(sorted(files, reverse=True)):
        if is_newest:
            continue
        if index < maximum and (retention_days <= 0 or modified >= cutoff):
            continue
        try:
            path.unlink()
            removed.append(path.name)
        except FileNotFoundError:
            continue
        except OSError as err:
            _LOGGER.warning("Could not prune snapshot (%s)", type(err).__name__)
    return removed


def clear_snapshots_removed(hass: HomeAssistant) -> tuple[int, list[str]]:
    """Delete stored snapshots and return (count, removed_filenames)."""
    directory = snapshot_dir(hass)
    if not directory.is_dir():
        return 0, []
    removed_names: list[str] = []
    for path in directory.iterdir():
        if not re.fullmatch(SNAPSHOT_FILENAME_RE, path.name):
            continue
        try:
            path.unlink()
            removed_names.append(path.name)
        except OSError as err:
            _LOGGER.warning("Could not delete snapshot (%s)", type(err).__name__)
    return len(removed_names), removed_names


def clear_snapshots(hass: HomeAssistant) -> int:
    """Delete every stored visitor snapshot."""
    removed, _ = clear_snapshots_removed(hass)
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
            _LOGGER.warning(
                "Could not move legacy snapshot (%s)", type(err).__name__
            )
    if moved:
        _LOGGER.info(
            "Moved %d visitor snapshots out of the public www folder", moved
        )
