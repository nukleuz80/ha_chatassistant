"""Diagnostics support for ChatAssistant with strict privacy redaction."""

from __future__ import annotations

from collections.abc import Mapping
import re
from typing import Any

from homeassistant.core import HomeAssistant

from .const import (
    CONF_ARCHIVE_ENABLED,
    CONF_MSG_DISCORD_ENABLED,
    CONF_MSG_MATRIX_ENABLED,
    CONF_MSG_SIGNAL_ENABLED,
    CONF_MSG_TELEGRAM_ENABLED,
    CONF_MSG_WHATSAPP_ENABLED,
    CONF_PHONE_ENABLED,
    CONF_REMOTE_ENABLED,
    DOMAIN,
)
from .privacy import redact_sensitive_text, url_provider
from .runtime_data import ChatAssistantConfigEntry

_DIAGNOSTIC_FLAGS = (
    "archive_enabled",
    CONF_ARCHIVE_ENABLED,
    CONF_PHONE_ENABLED,
    CONF_REMOTE_ENABLED,
    CONF_MSG_DISCORD_ENABLED,
    CONF_MSG_MATRIX_ENABLED,
    CONF_MSG_SIGNAL_ENABLED,
    CONF_MSG_TELEGRAM_ENABLED,
    CONF_MSG_WHATSAPP_ENABLED,
)


def _diagnostic_flags(settings: Mapping[str, Any]) -> dict[str, bool]:
    """Only export reviewed boolean settings, never arbitrary keys or values."""
    return {
        key: value
        for key in _DIAGNOSTIC_FLAGS
        if isinstance(value := settings.get(key), bool)
    }


_PHONE_RE = re.compile(r"\+\d[\d\s()-]{5,}\d")
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d{1,5})?\b")


def _scrub_strings(value: Any) -> Any:
    """Recursively mask URLs, invites, header secrets, phones, and IPs in strings."""
    if isinstance(value, dict):
        return {k: _scrub_strings(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub_strings(item) for item in value]
    if isinstance(value, str):
        masked = redact_sensitive_text(value)
        masked = _PHONE_RE.sub("[redacted]", masked)
        return _IPV4_RE.sub("[redacted]", masked)
    return value


def _error_category(err: Any) -> str:
    """Keep categories independent of provider messages and exception arguments."""
    if isinstance(err, TimeoutError):
        return "timeout"
    if isinstance(err, ConnectionError):
        return "connection"
    return "error"


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ChatAssistantConfigEntry
) -> dict[str, Any]:
    """Return privacy-safe diagnostics for a ChatAssistant config entry."""
    runtime_data = getattr(entry, "runtime_data", None)
    data = hass.data.get(DOMAIN, {}) if runtime_data is None else None
    manager = (
        runtime_data.session_manager
        if runtime_data is not None
        else data.get("session_manager")  # type: ignore[union-attr]
    )
    hub = (
        runtime_data.messenger_hub
        if runtime_data is not None
        else data.get("messenger_hub")  # type: ignore[union-attr]
    )

    stations = getattr(manager, "_stations", {}) or {}
    friends_store = getattr(manager, "friends", None)
    friends = getattr(friends_store, "friends", {}) or {}
    sessions = getattr(manager, "_sessions", {}) or {}
    phone = getattr(manager, "phone", None)
    modules = getattr(hub, "modules", {}) or {}

    messenger_states: dict[str, dict[str, Any]] = {}
    error_counts: dict[str, int] = {"messenger": 0, "phone": 0}
    last_errors: dict[str, str] = {}

    for key, mod in modules.items():
        err = getattr(mod, "error", None)
        if err:
            error_counts["messenger"] += 1
            last_errors[f"messenger_{key}"] = _error_category(err)
        messenger_states[str(key)] = {
            "enabled": True,
            "status": str(getattr(mod, "status", "unknown")),
            "capabilities": sorted(getattr(mod, "capabilities", ())),
        }

    phone_err = getattr(phone, "error", None) if phone is not None else None
    if callable(phone_err):
        phone_err = phone_err()
    if phone_err:
        error_counts["phone"] = 1
        last_errors["phone"] = _error_category(phone_err)

    external_url = (
        entry.options.get("external_url") or entry.data.get("external_url") or ""
    )

    payload: dict[str, Any] = {
        "version": str(getattr(manager, "version", "") or ""),
        "entry": {
            "title": "**REDACTED**",
            "data": _diagnostic_flags(entry.data),
            "options": _diagnostic_flags(entry.options),
        },
        "counts": {
            "stations": len(stations),
            "friends": len(friends),
            "active_sessions": len(sessions),
            "messengers": len(messenger_states),
        },
        "modules": {
            "telephony": {
                "enabled": bool(getattr(phone, "enabled", False)) if phone else False,
                "connected": bool(phone.connected())
                if phone and callable(getattr(phone, "connected", None))
                else False,
                "registered": bool(getattr(phone, "registered", False))
                if phone
                else False,
            },
            "messengers": messenger_states,
        },
        "external_url_provider": url_provider(str(external_url))
        if external_url
        else "none",
        "error_counts": error_counts,
        "last_error_categories": last_errors,
    }
    if monitors := getattr(manager, "babyphones", None):
        payload["babyphone"] = await monitors.diagnostics()
    scrubbed: dict[str, Any] = _scrub_strings(payload)
    return scrubbed
