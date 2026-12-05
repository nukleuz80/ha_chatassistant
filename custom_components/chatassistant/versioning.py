"""Versions of connection partners: clean what they report (v2.49.0)."""
from __future__ import annotations

import re
from typing import Any

from .const import MIN_PROTOCOL_VERSION, PARTNER_FEATURES, PROTOCOL_VERSION

_VERSION_RE = re.compile(r"^\d{1,4}\.\d{1,4}\.\d{1,4}(?:[-.+][0-9A-Za-z.-]{1,20})?$")
_FEATURE_RE = re.compile(r"^[a-z0-9_]{1,32}$")
MAX_FEATURES = 32


def own_version_info(version: str) -> dict[str, Any]:
    """What this installation tells its partners about itself."""
    return {
        "version": version,
        "protocol": PROTOCOL_VERSION,
        "min_protocol": MIN_PROTOCOL_VERSION,
        "features": list(PARTNER_FEATURES),
    }


def clean_version(value: Any) -> str | None:
    """A plain version like 2.49.0 or 2.0.0-beta.3, else None."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if _VERSION_RE.match(value) else None


def clean_protocol(value: Any) -> int | None:
    """A protocol number between 1 and 9999, else None."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 1 <= value <= 9999 else None


def clean_features(value: Any) -> list[str] | None:
    """Known-looking feature names, at most MAX_FEATURES, else None."""
    if not isinstance(value, list):
        return None
    out: list[str] = []
    for item in value[:MAX_FEATURES]:
        if isinstance(item, str) and _FEATURE_RE.match(item) and item not in out:
            out.append(item)
    return out


def peer_version_info(data: Any) -> dict[str, Any]:
    """Clean version fields of a partner's answer; missing ones become None."""
    if not isinstance(data, dict):
        data = {}
    return {
        "version": clean_version(data.get("version")),
        "protocol": clean_protocol(data.get("protocol")),
        "min_protocol": clean_protocol(data.get("min_protocol")),
        "features": clean_features(data.get("features")),
    }


def compat_level(peer: dict[str, Any], own_version: str) -> str:
    """same, info, warn, critical or unknown for a partner's version info."""
    version = peer.get("version")
    if not version:
        return "unknown"
    protocol = peer.get("protocol") or 1
    min_protocol = peer.get("min_protocol") or 1
    if protocol < MIN_PROTOCOL_VERSION or min_protocol > PROTOCOL_VERSION:
        return "critical"
    features = peer.get("features")
    if features is not None and any(f not in features for f in PARTNER_FEATURES):
        return "warn"
    return "same" if version == own_version else "info"
