from __future__ import annotations

from hashlib import blake2s
import re
import secrets
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components.system_log import DOMAIN as SYSTEM_LOG
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import (
    async_response,
    require_admin,
    websocket_command,
)
from homeassistant.core import HomeAssistant

from ..messenger.base import STATUS_CONNECTED
from ..privacy import redact_sensitive_text
from ..runtime_data import require_runtime_data

_LOGGER_PREFIX = "custom_components.chatassistant"
_MODULES = ("telegram", "whatsapp", "signal", "matrix", "discord")
_CHAT_ID = re.compile(r"""\bchat_id['"]?\s*[:=]\s*['"]?([^\s,'"}]+)""")
_CATEGORY = re.compile(
    r"\b(TimeoutError|ConnectionError|ClientError|ValueError|TypeError|"
    r"KeyError|PermissionError|OSError|HomeAssistantError)\b"
)


def _report_logs(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Project recent HA system log entries onto fixed categories, never prose."""
    handler = hass.data.get(SYSTEM_LOG)
    if handler is None:
        return []
    key = secrets.token_bytes(32)
    logs: list[dict[str, Any]] = []
    for record in handler.records.to_list():
        name = record["name"]
        if name != _LOGGER_PREFIX and not name.startswith(_LOGGER_PREFIX + "."):
            continue
        level = record["level"]
        line = record["source"][1]
        item: dict[str, Any] = {
            "level": level if level in ("WARNING", "ERROR", "CRITICAL") else "other",
            "line": line if type(line) is int and 0 < line < 100000 else None,
            "count": record["count"],
        }
        module = name.removeprefix(_LOGGER_PREFIX + ".")
        if module in ("session_manager", "websocket", "telephony", "messenger"):
            item["module"] = module
        message = record["message"][-1][:2048] if record["message"] else ""
        if match := _CHAT_ID.search(message):
            # A fresh key prevents cross-report tracking and guessing short IDs.
            item["chat_hash"] = blake2s(
                match[1].encode(), key=key, digest_size=8
            ).hexdigest()
        error = (record["exception"] or "")[-1024:]
        if category := _CATEGORY.search(redact_sensitive_text(error or message)):
            item["category"] = category[1]
        logs.append(item)
        if len(logs) == 10:
            break
    return logs


@websocket_command({vol.Required("type"): "chatassistant/error_report"})
@require_admin
@async_response
async def ws_error_report(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return only the public subset of the existing local diagnostics."""
    runtime = require_runtime_data(hass)
    manager = runtime.session_manager
    diag = await manager.async_anonymized_diagnostics()
    config = diag["config_summary"]
    counts = diag["runtime_counts"]
    # The hub creates modules only for enabled services. MessengerModule
    # exposes status, not the enabled/connected attributes used by diagnostics.
    modules = {
        name: {"enabled": True, "connected": module.status == STATUS_CONNECTED}
        for name, module in runtime.messenger_hub.modules.items()
        if name in _MODULES
    }
    modules["phone"] = {
        flag: diag["phone_landline"][flag] is True for flag in ("enabled", "connected")
    }
    connection.send_result(
        msg["id"],
        {
            "version": manager.version,
            "ha_version": diag["environment"]["ha_version"],
            "options": {
                key: config[key] is True
                for key in (
                    "remote_enabled",
                    "room_configured",
                    "turn_configured",
                    "asymmetric_reverse",
                )
            },
            "counts": {
                key: counts[key]
                for key in (
                    "local_stations",
                    "active_sessions",
                    "active_conferences",
                    "friend_count",
                )
            },
            "modules": modules,
            "logs": _report_logs(hass),
        },
    )
