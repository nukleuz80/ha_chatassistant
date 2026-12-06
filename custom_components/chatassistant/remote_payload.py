"""Checks for signals that come from a partner Home Assistant.

Used by the remote endpoint and by the poll loop of the asymmetric (CGNAT)
mode, so polled signals get the same limits as pushed ones.
"""
from __future__ import annotations

import re
from typing import Any

from .const import (
    MODE_AUDIO,
    MODE_VIDEO,
    REMOTE_PROVIDER_CLOUDFLARE,
    REMOTE_PROVIDER_CUSTOM,
    REMOTE_PROVIDER_NABU,
    REMOTE_PROVIDER_TAILSCALE,
)

_MAX_TEXT_LENGTH = 2000
_MAX_NAME_LENGTH = 64
_MAX_IMAGE_LENGTH = 3 * 1024 * 1024
_IMAGE_RE = re.compile(r"^data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$")
_NAME_FIELDS = ("caller_name", "sender_name", "peer_name", "callee_name")
_MODE_FIELDS = ("call_mode", "accepted_mode", "mode")
_PROVIDERS = (
    REMOTE_PROVIDER_NABU,
    REMOTE_PROVIDER_CLOUDFLARE,
    REMOTE_PROVIDER_TAILSCALE,
    REMOTE_PROVIDER_CUSTOM,
)
_URL_RE = re.compile(r"^https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~/-]*)?$")


def sanitize_remote_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Drop or trim untrusted fields before they reach the dashboards."""
    clean = dict(data)
    for key in _NAME_FIELDS:
        if key in clean:
            value = clean[key]
            clean[key] = value[:_MAX_NAME_LENGTH] if isinstance(value, str) else ""
    for key in _MODE_FIELDS:
        if key in clean and clean[key] not in (MODE_AUDIO, MODE_VIDEO):
            clean[key] = MODE_AUDIO
    if "text" in clean:
        value = clean["text"]
        clean["text"] = value[:_MAX_TEXT_LENGTH] if isinstance(value, str) else ""
    if clean.get("remote_provider") not in _PROVIDERS:
        clean.pop("remote_provider", None)
    url = clean.get("sender_nabu_url")
    if url is not None and not (
        isinstance(url, str) and len(url) <= 300 and _URL_RE.match(url)
    ):
        clean.pop("sender_nabu_url", None)
    if "image" in clean:
        image = clean["image"]
        if not (
            isinstance(image, str)
            and len(image) <= _MAX_IMAGE_LENGTH
            and _IMAGE_RE.match(image)
        ):
            clean["image"] = None
    return clean
