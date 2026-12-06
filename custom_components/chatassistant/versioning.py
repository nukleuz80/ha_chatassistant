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


_MID_RE = re.compile(r"^[a-z0-9]{6,32}$")
CHAT_EXTRAS_SINCE = (2, 50, 0)
# Edit, delete for everyone and pin (message menu stage 2)
CHAT_EDIT_SINCE = (2, 52, 0)
CHAT_EDIT_KEYS = ("edit", "del", "pin")


def clean_chat_meta(value: Any) -> dict[str, Any] | None:
    """Chat extras of a conference message: id, typed/spoken, reaction, live status (v2.50.0)."""
    if not isinstance(value, dict):
        return None
    out: dict[str, Any] = {}
    mid = value.get("mid")
    if isinstance(mid, str) and _MID_RE.match(mid):
        out["mid"] = mid
    if value.get("via") in ("typed", "voice", "camera"):
        out["via"] = value["via"]
    react = value.get("react")
    if (
        isinstance(react, dict)
        and isinstance(react.get("mid"), str)
        and _MID_RE.match(react["mid"])
        and isinstance(react.get("emoji"), str)
        and len(react["emoji"]) <= 16
        and not any(ch.isascii() for ch in react["emoji"])
    ):
        out["react"] = {"mid": react["mid"], "emoji": react["emoji"]}
    if value.get("act") in ("typing", "speaking", "idle"):
        out["act"] = value["act"]
    # Quoted reply and "forwarded" from the message menu (v2.51.0)
    reply = value.get("reply")
    if isinstance(reply, dict):
        r_mid = reply.get("mid")
        r_name = reply.get("name")
        r_text = reply.get("text")
        clean = {
            "mid": r_mid if isinstance(r_mid, str) and _MID_RE.match(r_mid) else None,
            "name": r_name[:60] if isinstance(r_name, str) else "",
            "text": r_text[:140] if isinstance(r_text, str) else "",
        }
        if clean["name"] or clean["text"]:
            out["reply"] = clean
    if value.get("fwd") is True:
        out["fwd"] = True
    e = value.get("edit")
    if (
        isinstance(e, dict)
        and isinstance(e.get("mid"), str)
        and _MID_RE.match(e["mid"])
        and isinstance(e.get("text"), str)
        and e["text"].strip()
    ):
        out["edit"] = {"mid": e["mid"], "text": e["text"][:4000]}
    d = value.get("del")
    if isinstance(d, dict) and isinstance(d.get("mid"), str) and _MID_RE.match(d["mid"]):
        out["del"] = {"mid": d["mid"]}
    p = value.get("pin")
    if isinstance(p, dict) and isinstance(p.get("mid"), str) and (
        p["mid"] == "" or _MID_RE.match(p["mid"])
    ):
        out["pin"] = {"mid": p["mid"]}
    return out or None


def understands_chat_extras(
    version: str | None, since: tuple[int, int, int] = CHAT_EXTRAS_SINCE
) -> bool:
    """Cards from `since` on show the extra instead of an empty bubble."""
    if not version:
        return False
    try:
        parts = tuple(int(p) for p in version.split("-")[0].split(".")[:3])
    except ValueError:
        return False
    return parts >= since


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
