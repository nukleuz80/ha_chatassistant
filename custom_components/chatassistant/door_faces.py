"""Thin re-exports; implementation lives in door.faces."""

from __future__ import annotations

from .door.faces import (
    DOMAINS,
    FACE_SECONDS,
    MAX_NAMES,
    face_sources,
    parse_names,
    recognized,
)

__all__ = [
    "DOMAINS",
    "FACE_SECONDS",
    "MAX_NAMES",
    "face_sources",
    "parse_names",
    "recognized",
]
