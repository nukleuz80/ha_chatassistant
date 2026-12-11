"""WebSocket commands for the optional Xplora Watch text chat."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)

_XPLORA = "xplora_watch"
_MAX_MESSAGES = 100
_MAX_TEXT_LENGTH = 4096


@callback
def async_setup_xplora_websocket(hass: HomeAssistant) -> None:
    """Register commands regardless of whether Xplora is installed."""
    websocket_api.async_register_command(hass, ws_threads)
    websocket_api.async_register_command(hass, ws_enable)
    websocket_api.async_register_command(hass, ws_messages)
    websocket_api.async_register_command(hass, ws_send)


@callback
def _message_sensor(
    hass: HomeAssistant, entry: er.RegistryEntry | None
) -> State | None:
    """Resolve an enabled Xplora message sensor by the attributes published by Xplora."""
    if (
        entry is None
        or entry.disabled
        or entry.domain != "sensor"
        or entry.platform != _XPLORA
    ):
        return None
    state = hass.states.get(entry.entity_id)
    if state is None or state.state == STATE_UNAVAILABLE:
        return None
    attributes = state.attributes
    if (
        entry.config_entry_id
        and attributes.get("entry_id") == entry.config_entry_id
        and attributes.get("wuid")
        and attributes.get("account_user_id")
    ):
        return state
    return None


def _text_messages(state: State) -> list[dict[str, Any]]:
    """Return a bounded chronological view of the Xplora text messages."""
    rows = state.attributes.get("list")
    if not isinstance(rows, (list, tuple)):
        return []

    account_id = state.attributes["account_user_id"]
    messages: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("type") != "TEXT":
            continue
        data = row.get("data")
        message_id = row.get("msgId") or row.get("id")
        if (
            not isinstance(message_id, str)
            or not message_id
            or not isinstance(data, dict)
        ):
            continue
        text = data.get("text") or data.get("Text")
        if not isinstance(text, str) or not text:
            continue
        timestamp = row.get("create") or data.get("tm")
        if type(timestamp) is int and timestamp > 0:
            timestamp_ms = timestamp * 1000 if timestamp < 10**12 else timestamp
        else:
            timestamp_ms = None
        sender = row.get("sender")
        sender_id = (
            sender.get("id") or sender.get("userId")
            if isinstance(sender, dict)
            else None
        )
        messages[message_id] = {
            "id": message_id,
            "text": text[:_MAX_TEXT_LENGTH],
            "timestamp_ms": timestamp_ms,
            "outgoing": sender_id == account_id,
        }
    return sorted(messages.values(), key=lambda message: message["timestamp_ms"] or 0)[
        -_MAX_MESSAGES:
    ]


@callback
def _is_message_entry(entry: er.RegistryEntry) -> bool:
    """Identify the Xplora v1.6 message sensor even before it has a state."""
    role, separator, _ = entry.unique_id.rpartition("_watch_message_")
    return bool(
        entry.platform == _XPLORA
        and entry.domain == "sensor"
        and entry.config_entry_id
        and entry.original_name == "Message"
        and role
        and separator
    )


@callback
def _thread_status(hass: HomeAssistant, entry: er.RegistryEntry) -> str:
    if entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION:
        return "disabled"
    return "ready" if _message_sensor(hass, entry) is not None else "unavailable"


@websocket_api.websocket_command({vol.Required("type"): "chatassistant/xplora/threads"})
@websocket_api.require_admin
@callback
def ws_threads(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """List Xplora watches and whether their message sensor is ready."""
    threads = []
    if hass.services.has_service(_XPLORA, "read_message") and hass.services.has_service(
        _XPLORA, "send_message"
    ):
        registry = er.async_get(hass)
        devices = dr.async_get(hass)
        for config_entry in hass.config_entries.async_entries(_XPLORA):
            for entry in er.async_entries_for_config_entry(
                registry, config_entry.entry_id
            ):
                if (
                    not _is_message_entry(entry)
                    and _message_sensor(hass, entry) is None
                ):
                    continue
                device = devices.async_get(entry.device_id) if entry.device_id else None
                label = (device.name_by_user or device.name) if device else None
                state = hass.states.get(entry.entity_id)
                threads.append(
                    {
                        "entity_id": entry.entity_id,
                        "name": label or (state.name if state else entry.entity_id),
                        "status": _thread_status(hass, entry),
                    }
                )
    connection.send_result(msg["id"], {"threads": threads})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/enable",
        vol.Required("entity_id"): cv.entity_id,
    }
)
@websocket_api.require_admin
@callback
def ws_enable(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Enable a default-disabled sensor after the admin explicitly adds the watch."""
    registry = er.async_get(hass)
    entry = registry.async_get(msg["entity_id"])
    if (
        entry is None
        or not _is_message_entry(entry)
        or not hass.services.has_service(_XPLORA, "read_message")
    ):
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return
    if entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION:
        registry.async_update_entity(entry.entity_id, disabled_by=None)
    elif entry.disabled:
        connection.send_error(msg["id"], "xplora_enable_failed", "xplora_enable_failed")
        return

    # Core reloads the config entry after an entity is enabled. Until the sensor
    # publishes a state, the view can retry discovery without calling Xplora.
    connection.send_result(msg["id"], {"enabled": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/messages",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("refresh", default=False): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_messages(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the cached text history or request one targeted refresh."""
    entity_id = msg["entity_id"]
    registry = er.async_get(hass)
    state = _message_sensor(hass, registry.async_get(entity_id))
    if state is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return

    if msg["refresh"]:
        try:
            await hass.services.async_call(
                _XPLORA,
                "read_message",
                {"entity_id": [entity_id]},
                blocking=True,
                context=connection.context(msg),
            )
        except HomeAssistantError:
            connection.send_error(
                msg["id"], "xplora_refresh_failed", "xplora_refresh_failed"
            )
            return
        state = _message_sensor(hass, registry.async_get(entity_id))
        if state is None:
            connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
            return

    connection.send_result(msg["id"], {"messages": _text_messages(state)})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "chatassistant/xplora/send",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("text"): vol.All(
            str, str.strip, vol.Length(min=1, max=_MAX_TEXT_LENGTH)
        ),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_send(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Submit text to the watch. The Xplora action does not confirm delivery."""
    entity_id = msg["entity_id"]
    if _message_sensor(hass, er.async_get(hass).async_get(entity_id)) is None:
        connection.send_error(msg["id"], "not_found", "xplora_thread_unavailable")
        return

    try:
        await hass.services.async_call(
            _XPLORA,
            "send_message",
            {"entity_id": [entity_id], "message": msg["text"]},
            blocking=True,
            context=connection.context(msg),
        )
    except HomeAssistantError:
        connection.send_error(msg["id"], "xplora_send_failed", "xplora_send_failed")
        return
    connection.send_result(msg["id"], {"submitted": True})
