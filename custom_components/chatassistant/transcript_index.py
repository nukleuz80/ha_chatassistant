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
from .flush_store import FlushableStore
from .transcripts import transcript_dir

_LOGGER = logging.getLogger(__name__)

INDEX_STORE_KEY = "chatassistant.call_transcripts"
INDEX_STORE_VERSION = 1
PREVIEW_LINES = 3
_LINE_RE = re.compile(r"^\[(\d\d:\d\d:\d\d|--:--:--)\] ([^:]+): (.*)$")
_HEAD_TIME_RE = re.compile(r" – (\d\d\.\d\d\.\d{4} \d\d:\d\d)$")


def transcript_link_id(filename: str) -> str:
    """Use the random part of the filename as the notification link target."""
    return filename.removesuffix(".txt").rsplit("_", 1)[-1]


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
        self._store: Store[dict[str, Any]] = FlushableStore(
            hass, INDEX_STORE_VERSION, INDEX_STORE_KEY, private=True
        )
        self._items: list[dict[str, Any]] | None = None
        self._lock = asyncio.Lock()
        self.suggestion_review_lock = asyncio.Lock()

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
                total = int(item.get(key) or 0) + amount
                item[key] = total
                self._store.async_delay_save(self._data, 1)
                return total
        return 0

    async def async_start_suggestions(self, filename: str) -> bool:
        """Claim this transcript for a single background analysis."""
        for item in await self._async_items():
            if (
                item.get("filename") == filename and "brainstorm_suggestions" not in item
            ):
                item["brainstorm_suggestions"] = []
                self._store.async_delay_save(self._data, 1)
                return True
        return False

    async def async_set_suggestions(
        self,
        filename: str,
        suggestions: list[dict[str, Any]],
        added: int = 0,
        note: str = "",
    ) -> int | None:
        """Update proposals and the accepted count if the transcript still exists."""
        for item in await self._async_items():
            if item.get("filename") == filename:
                item["brainstorm_suggestions"] = suggestions
                if note:
                    item["suggestion_note"] = note
                elif not suggestions:
                    item.pop("suggestion_note", None)
                total = int(item.get("brainstorm") or 0) + added
                if added:
                    item["brainstorm"] = total
                self._store.async_delay_save(self._data, 1)
                return total
        return None

    async def async_can_read(self, filename: str, user_id: str, admin: bool) -> bool:
        """Check account membership, including when its device is offline."""
        return admin or any(
            item.get("filename") == filename
            and self._visible(item, None, False, user_id)
            for item in await self._async_items()
        )

    async def async_suggestions(self, filename: str) -> list[dict[str, Any]]:
        """Return the proposals after the caller has checked access."""
        for item in await self._async_items():
            if item.get("filename") == filename:
                suggestions: list[dict[str, Any]] = item.get(
                    "brainstorm_suggestions", []
                )
                return suggestions
        return []

    async def async_suggestion_note(self, filename: str) -> str:
        """Return what the background analysis had to leave out."""
        for item in await self._async_items():
            if item.get("filename") == filename:
                return str(item.get("suggestion_note") or "")
        return ""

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
        self, station_id: str | None, everything: bool, user_id: str | None = None
    ) -> list[dict[str, Any]]:
        """Transcripts a station took part in; administrators see all of them."""
        items = await self._async_items()
        return [
            {
                **{
                    key: value
                    for key, value in item.items()
                    if key not in {"station_ids", "user_ids", "brainstorm_suggestions"}
                },
                "suggestion_count": len(item.get("brainstorm_suggestions", [])),
                "link_id": transcript_link_id(item["filename"]),
            }
            for item in items
            if self._visible(item, station_id, everything, user_id)
        ]

    @staticmethod
    def _visible(
        item: dict[str, Any],
        station_id: str | None,
        everything: bool,
        user_id: str | None,
    ) -> bool:
        if everything:
            return True
        if user_id is not None:
            # Older entries without account IDs cannot prove the device owner.
            return user_id in item.get("user_ids", [])
        return station_id in item.get("station_ids", [])
