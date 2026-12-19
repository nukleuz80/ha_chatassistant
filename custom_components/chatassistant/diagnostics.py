"""Diagnostics support for ChatAssistant with strict privacy redaction."""
from __future__ import annotations

import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY, CONF_PASSWORD, CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .privacy import redact_sensitive_text, url_provider
from .runtime_data import ChatAssistantConfigEntry

TO_REDACT = {
    CONF_API_KEY,
    CONF_PASSWORD,
    CONF_TOKEN,
    CONF_URL,
    "access_token",
    "ami_secret",
    "assistant",
    "api_hash",
    "api_id",
    "bot_token",
    "cf_access_client_id",
    "cf_access_client_secret",
    "chat_id",
    "device_id",
    "entity_id",
    "external_url",
    "friend_id",
    "friendly_name",
    "homeserver",
    "host",
    "internal_url",
    "last_text",
    "message",
    "nabu_casa",
    "name",
    "number",
    "owner",
    "peer",
    "peer_id",
    "peer_name",
    "phone",
    "push_token",
    "recipient",
    "room_id",
    "secret",
    "sender",
    "sender_name",
    "session",
    "signal_recipient",
    "sip_password",
    "station_id",
    "target",
    "telegram_allowed_ids",
    "telegram_chat_id",
    "text",
    "transcript",
    "url",
    "user_id",
    "username",
    "waha_api_key",
    "waha_url",
    "whatsapp_recipient",
    "wuid",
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


def _error_category(err: Any) -> str | None:
    if not err:
        return None
    text = redact_sensitive_text(str(err)).strip()
    return text[:120] if text else type(err).__name__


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
            if cat := _error_category(err):
                last_errors[f"messenger_{key}"] = cat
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
        if cat := _error_category(phone_err):
            last_errors["phone"] = cat

    external_url = (
        entry.options.get("external_url") or entry.data.get("external_url") or ""
    )

    payload: dict[str, Any] = {
        "version": str(getattr(manager, "version", "") or ""),
        "entry": {
            "title": "**REDACTED**",
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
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
                "connected": bool(phone.connected()) if phone and callable(getattr(phone, "connected", None)) else False,
                "registered": bool(getattr(phone, "registered", False)) if phone else False,
            },
            "messengers": messenger_states,
        },
        "external_url_provider": url_provider(str(external_url)) if external_url else "none",
        "error_counts": error_counts,
        "last_error_categories": last_errors,
    }
    scrubbed: dict[str, Any] = _scrub_strings(payload)
    return scrubbed
