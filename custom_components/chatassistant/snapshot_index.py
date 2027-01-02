"""Persistent index of manual and doorbell snapshots in Home Assistant Store."""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import TypedDict

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import CAM_KEEP_MAX

_STORE_VERSION = 1
_STORE_KEY = "chatassistant_snapshots"


class SnapshotEntry(TypedDict):
    """Metadata stored per picture file."""

    filename: str
    profile_id: str
    kind: str
    timestamp: float
    kept: bool


class _SnapshotStoreData(TypedDict):
    entries: dict[str, SnapshotEntry]


def _safe_timestamp(value: object) -> float:
    """Parse a stored timestamp without failing on corrupted entries."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return 0.0
    return 0.0


def snapshot_store(hass: HomeAssistant) -> Store[_SnapshotStoreData]:
    """Return the HA Store handle for snapshot metadata."""
    return Store(hass, _STORE_VERSION, _STORE_KEY, atomic_writes=True)


class SnapshotIndex:
    """In-memory and Store-backed metadata index for door_* and cam_* pictures."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the snapshot index."""
        self.hass = hass
        self._store = snapshot_store(hass)
        self._entries: dict[str, SnapshotEntry] | None = None
        self._lock = asyncio.Lock()

    async def _load(self) -> dict[str, SnapshotEntry]:
        if self._entries is not None:
            return self._entries
        raw = await self._store.async_load()
        entries: dict[str, SnapshotEntry] = {}
        if isinstance(raw, dict):
            raw_entries = raw.get("entries")
            if isinstance(raw_entries, dict):
                for key, item in raw_entries.items():
                    if isinstance(key, str) and isinstance(item, dict):
                        entries[key] = SnapshotEntry(
                            filename=str(item.get("filename") or key),
                            profile_id=str(item.get("profile_id") or ""),
                            kind="ring" if item.get("kind") == "ring" else "manual",
                            timestamp=_safe_timestamp(item.get("timestamp")),
                            kept=bool(item.get("kept", False)),
                        )
        self._entries = entries
        return entries

    async def _save(self) -> None:
        if self._entries is None:
            return
        await self._store.async_save({"entries": self._entries})

    async def async_add(
        self,
        filename: str,
        profile_id: str,
        kind: str,
        timestamp: float,
        *,
        kept: bool = False,
    ) -> SnapshotEntry:
        """Record or update metadata for one picture file."""
        async with self._lock:
            entries = await self._load()
            existing = entries.get(filename)
            entry = SnapshotEntry(
                filename=filename,
                profile_id=profile_id,
                kind="ring" if kind == "ring" else "manual",
                timestamp=float(timestamp),
                kept=bool(
                    kept or (existing["kept"] if existing is not None else False)
                ),
            )
            entries[filename] = entry
            await self._save()
            return entry

    async def async_get(self, filename: str) -> SnapshotEntry | None:
        """Return metadata for a single picture file, or None if unknown."""
        async with self._lock:
            entries = await self._load()
            entry = entries.get(filename)
            if entry is None:
                return None
            return SnapshotEntry(
                filename=entry["filename"],
                profile_id=entry["profile_id"],
                kind=entry["kind"],
                timestamp=entry["timestamp"],
                kept=entry["kept"],
            )

    async def async_kept(self) -> set[str]:
        """Return filenames currently protected by 'kept'."""
        async with self._lock:
            entries = await self._load()
            return {name for name, item in entries.items() if item["kept"]}

    async def async_set_kept(
        self,
        filename: str,
        kept: bool,
        *,
        exists_check: Callable[[Iterable[str]], Awaitable[set[str]]] | None = None,
    ) -> bool:
        """Protect or unprotect a picture, respecting the CAM_KEEP_MAX limit."""
        async with self._lock:
            entries = await self._load()
            entry = entries.get(filename)
            if entry is None:
                return False
            if kept and not entry["kept"]:
                kept_names = [name for name, item in entries.items() if item["kept"]]
                if len(kept_names) >= CAM_KEEP_MAX and exists_check is not None:
                    live = await exists_check(kept_names)
                    stale = [name for name in kept_names if name not in live]
                    if stale:
                        for name in stale:
                            entries.pop(name, None)
                        await self._save()
                        kept_names = [name for name in kept_names if name in live]
                if len(kept_names) >= CAM_KEEP_MAX:
                    raise ValueError("keep_limit")
            entry["kept"] = kept
            await self._save()
            return True

    async def async_remove_many(self, filenames: Iterable[str]) -> int:
        """Remove index entries for deleted or pruned files."""
        async with self._lock:
            entries = await self._load()
            removed = 0
            for name in filenames:
                if entries.pop(name, None) is not None:
                    removed += 1
            if removed:
                await self._save()
            return removed

    async def async_clear(self) -> None:
        """Clear all snapshot metadata."""
        async with self._lock:
            self._entries = {}
            await self._save()

    async def async_list(self) -> list[SnapshotEntry]:
        """Return all stored metadata entries sorted newest first."""
        async with self._lock:
            entries = await self._load()
            return sorted(
                entries.values(), key=lambda item: item["timestamp"], reverse=True
            )
