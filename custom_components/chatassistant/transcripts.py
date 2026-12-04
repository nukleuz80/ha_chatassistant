"""Call transcript files for ChatAssistant (blocking helpers, run in executor)."""
from __future__ import annotations

from datetime import datetime
import logging
from pathlib import Path
import re
import secrets
import time
from typing import Any

from homeassistant.core import HomeAssistant

from .const import TRANSCRIPT_DIR, TRANSCRIPT_FILENAME_RE, TRANSCRIPT_MAX_FILES

_LOGGER = logging.getLogger(__name__)


def transcript_dir(hass: HomeAssistant) -> Path:
    """Return the private transcript directory (not served publicly)."""
    return Path(hass.config.path(*TRANSCRIPT_DIR))


def transcript_path(hass: HomeAssistant, filename: str) -> Path | None:
    """Return the path of a transcript, or None for an invalid name."""
    if not re.match(TRANSCRIPT_FILENAME_RE, filename):
        return None
    return transcript_dir(hass) / filename


def format_transcript(title: str, entries: list[dict[str, Any]]) -> str:
    """Turn transcript entries into readable text with a time per line."""
    started = entries[0].get("time") if entries else None
    head_time = (
        datetime.fromtimestamp(float(started)).strftime("%d.%m.%Y %H:%M")
        if isinstance(started, (int, float))
        else ""
    )
    lines = [f"{title} – {head_time}".rstrip(" –"), ""]
    for entry in entries:
        stamp = entry.get("time")
        clock = (
            datetime.fromtimestamp(float(stamp)).strftime("%H:%M:%S")
            if isinstance(stamp, (int, float))
            else "--:--:--"
        )
        lines.append(f"[{clock}] {entry.get('sender', '?')}: {entry.get('text', '')}")
    return "\n".join(lines) + "\n"


def save_transcript(hass: HomeAssistant, text: str) -> str:
    """Store a transcript under a random name, prune old ones, return the name."""
    directory = transcript_dir(hass)
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"call_{int(time.time() * 1000)}_{secrets.token_hex(8)}.txt"
    (directory / filename).write_text(text, encoding="utf-8")

    files = sorted(directory.glob("call_*.txt"), key=lambda p: p.stat().st_mtime)
    for old in files[:-TRANSCRIPT_MAX_FILES]:
        try:
            old.unlink()
        except OSError as err:
            _LOGGER.warning("Could not prune transcript %s: %s", old, err)
    return filename


def read_transcript(hass: HomeAssistant, filename: str) -> str | None:
    """Return the text of a transcript, or None when it does not exist."""
    path = transcript_path(hass, filename)
    if path is None or not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


def delete_transcript(hass: HomeAssistant, filename: str) -> bool:
    """Delete a transcript; return True when a file was removed."""
    path = transcript_path(hass, filename)
    if path is None or not path.is_file():
        return False
    try:
        path.unlink()
    except OSError as err:
        _LOGGER.warning("Could not delete transcript %s: %s", path, err)
        return False
    return True


def prune_transcripts(
    hass: HomeAssistant, retention_days: int, now: float | None = None
) -> list[str]:
    """Delete transcript files older than retention_days and return removed names."""
    directory = transcript_dir(hass)
    if not directory.is_dir():
        return []
    files = sorted(directory.glob("call_*.txt"), key=lambda p: p.stat().st_mtime)
    removed: list[str] = []
    cutoff = (now or time.time()) - max(0, int(retention_days)) * 86400
    kept: list[Path] = []
    for path in files:
        if retention_days > 0:
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink()
                    removed.append(path.name)
                    continue
            except OSError as err:
                _LOGGER.warning("Could not prune transcript %s: %s", path.name, err)
        kept.append(path)
    for old in kept[:-TRANSCRIPT_MAX_FILES]:
        try:
            old.unlink()
            removed.append(old.name)
        except OSError as err:
            _LOGGER.warning("Could not prune transcript %s: %s", old.name, err)
    return removed


def clear_transcripts(hass: HomeAssistant) -> int:
    """Delete every saved call transcript file."""
    directory = transcript_dir(hass)
    if not directory.is_dir():
        return 0
    removed = 0
    for path in directory.glob("call_*.txt"):
        try:
            path.unlink()
            removed += 1
        except OSError as err:
            _LOGGER.warning("Could not delete transcript %s: %s", path.name, err)
    return removed
