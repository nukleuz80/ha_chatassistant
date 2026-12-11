"""Index of saved call transcripts: who took part, when, a short preview.

The transcript files themselves stay in transcripts.py; this index lets every
station list the conversations it took part in, on any device (v2.11.51).
"""
from __future__ import annotations

import asyncio
from datetime import datetime
import logging
from pathlib import Path
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import TRANSCRIPT_FILENAME_RE, TRANSCRIPT_MAX_FILES
from .transcripts import transcript_dir

_LOGGER = logging.getLogger(__name__)

INDEX_STORE_KEY = "chatassistant.call_transcripts"
INDEX_STORE_VERSION = 1
PREVIEW_LINES = 3
_LINE_RE = re.compile(r"^\[(\d\d:\d\d:\d\d|--:--:--)\] ([^:]+): (.*)$")
_HEAD_TIME_RE = re.compile(r" – (\d\d\.\d\d\.\d{4} \d\d:\d\d)$")


def _tidy_title(head: str) -> str:
    """Drop the doubled word older files have ("Hauskonferenz hauskonferenz")."""
    words: list[str] = []
    for word in head.split():
        if not words or word.lower() != words[-1].lower():
            words.append(word)
    return " ".join(words) or "Gespräch"


def _scan_files(directory: Path) -> list[dict[str, Any]]:
    """Describe transcript files that predate the index (blocking)."""
    found: list[dict[str, Any]] = []
    if not directory.is_dir():
        return found
    for path in directory.glob("call_*.txt"):
        if not re.match(TRANSCRIPT_FILENAME_RE, path.name):
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
            mtime = path.stat().st_mtime
        except (OSError, UnicodeDecodeError):
            _LOGGER.debug("Could not read transcript %s while indexing", path.name)
            continue
        head = lines[0] if lines else ""
        started = mtime
        if match := _HEAD_TIME_RE.search(head):
            try:
                started = datetime.strptime(match.group(1), "%d.%m.%Y %H:%M").timestamp()
            except ValueError:
                started = mtime
            head = head[: match.start()]
        spoken = [m for line in lines[1:] if (m := _LINE_RE.match(line))]
        found.append(
            {
                "filename": path.name,
                "title": _tidy_title(head),
                "started": started,
                "ended": mtime,
                "lines": len(spoken),
                "names": sorted({m.group(2) for m in spoken}),
                "station_ids": [],
                "conference": "konferenz" in head.lower(),
                "partial": "bis zum Verlassen" in head,
                "preview": [f"{m.group(2)}: {m.group(3)}" for m in spoken[:PREVIEW_LINES]],
            }
        )
    return found


class TranscriptIndex:
    """Stored list of transcripts, newest first, at most TRANSCRIPT_MAX_FILES."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Prepare the store; the data loads on first use."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, INDEX_STORE_VERSION, INDEX_STORE_KEY, private=True
        )
        self._items: list[dict[str, Any]] | None = None
        self._lock = asyncio.Lock()

    async def _async_items(self) -> list[dict[str, Any]]:
        async with self._lock:
            if self._items is None:
                data = await self._store.async_load()
                if data is None:
                    # First start with the index: pick up the files already there
                    items = await self._hass.async_add_executor_job(
                        _scan_files, transcript_dir(self._hass)
                    )
                    items.sort(key=lambda item: item["started"], reverse=True)
                    self._items = items[:TRANSCRIPT_MAX_FILES]
                    self._store.async_delay_save(self._data, 1)
                else:
                    self._items = list(data.get("items", []))
            return self._items

    def _data(self) -> dict[str, Any]:
        return {"items": self._items or []}

    async def async_add(self, item: dict[str, Any]) -> None:
        """Record a newly saved transcript."""
        items = await self._async_items()
        # The very first load scans the folder and may already hold this file
        items[:] = [old for old in items if old.get("filename") != item.get("filename")]
        items.insert(0, item)
        del items[TRANSCRIPT_MAX_FILES:]
        self._store.async_delay_save(self._data, 1)

    async def async_count_up(self, filename: str, key: str, amount: int) -> int:
        """Add to a counter of an entry, e.g. entries sent to Brainstorm."""
        items = await self._async_items()
        for item in items:
            if item.get("filename") == filename:
                item[key] = int(item.get(key) or 0) + amount
                self._store.async_delay_save(self._data, 1)
                return item[key]
        return 0

    async def async_remove(self, filename: str) -> None:
        """Forget a deleted transcript."""
        items = await self._async_items()
        items[:] = [item for item in items if item.get("filename") != filename]
        self._store.async_delay_save(self._data, 1)

    async def async_remove_many(self, filenames: list[str]) -> None:
        """Forget multiple pruned transcripts at once."""
        if not filenames:
            return
        gone = set(filenames)
        items = await self._async_items()
        before = len(items)
        items[:] = [item for item in items if item.get("filename") not in gone]
        if len(items) != before:
            self._store.async_delay_save(self._data, 1)

    async def async_clear(self) -> None:
        """Remove every entry from the transcript index."""
        items = await self._async_items()
        if items:
            items.clear()
            self._store.async_delay_save(self._data, 1)

    async def async_list(
        self, station_id: str | None, everything: bool
    ) -> list[dict[str, Any]]:
        """Transcripts a station took part in; administrators see all of them."""
        items = await self._async_items()
        return [
            {key: value for key, value in item.items() if key != "station_ids"}
            for item in items
            if everything or (station_id and station_id in item.get("station_ids", []))
        ]
