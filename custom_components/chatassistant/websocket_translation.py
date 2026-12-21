"""WebSocket commands for live translation of chat messages and call captions."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.websocket_api import decorators as ws_decorators
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback

from .runtime_data import get_runtime_data
from .translation import MAX_TEXT, TranslationError, Translator, looks_like

_LANGUAGE = vol.All(str, vol.Length(max=10), vol.Match(r"^[A-Za-z_-]*$"))
_RATE_WINDOW = 60.0
_RATE_LIMIT = 60
_recent: dict[str, list[float]] = {}


def _translator(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> Translator | None:
    runtime = get_runtime_data(hass)
    if runtime is None or runtime.translator is None:
        connection.send_error(msg["id"], "not_loaded", "ChatAssistant is not loaded")
        return None
    return runtime.translator


def _rate_ok(connection: ActiveConnection) -> bool:
    """At most 60 translations per user and minute."""
    user = connection.user.id if connection.user else ""
    now = time.monotonic()
    stamps = [t for t in _recent.get(user, []) if now - t < _RATE_WINDOW]
    if len(stamps) >= _RATE_LIMIT:
        _recent[user] = stamps
        return False
    stamps.append(now)
    _recent[user] = stamps
    return True


@ws_decorators.websocket_command({vol.Required("type"): "chatassistant/translate/info"})
@callback
def ws_translate_info(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Tell the card whether translation is available and the household language."""
    if (translator := _translator(hass, connection, msg)) is None:
        return
    connection.send_result(msg["id"], translator.info())


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/translate/text",
        vol.Required("text"): vol.All(str, vol.Length(min=1, max=MAX_TEXT)),
        vol.Optional("target"): _LANGUAGE,
        vol.Optional("skip_native", default=False): bool,
    }
)
@ws_decorators.async_response
async def ws_translate_text(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Translate a text, e.g. a call caption or a reply before sending."""
    if (translator := _translator(hass, connection, msg)) is None:
        return
    if msg["skip_native"] and not msg.get("target") and looks_like(
        msg["text"], translator.language
    ):
        # Captions: most lines are already in the household language.
        connection.send_result(
            msg["id"],
            {
                "language": translator.language,
                "text": msg["text"],
                "target": translator.language,
            },
        )
        return
    if not _rate_ok(connection):
        connection.send_error(msg["id"], "rate_limited", "Too many translations")
        return
    try:
        result = await translator.async_translate(msg["text"], msg.get("target"))
    except TranslationError as err:
        connection.send_error(msg["id"], err.code, err.code)
        return
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/translate/message",
        vol.Required("module"): vol.All(str, vol.Length(max=40)),
        vol.Required("chat_id"): vol.All(str, vol.Length(max=255)),
        vol.Required("message_id"): vol.Any(int, vol.All(str, vol.Length(max=255))),
        vol.Required("text"): vol.All(str, vol.Length(min=1, max=MAX_TEXT)),
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_translate_message(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Translate a messenger message and remember it for the chat history."""
    if (translator := _translator(hass, connection, msg)) is None:
        return
    if not _rate_ok(connection):
        connection.send_error(msg["id"], "rate_limited", "Too many translations")
        return
    try:
        result = await translator.async_translate_message(
            msg["module"], msg["chat_id"], msg["message_id"], msg["text"]
        )
    except TranslationError as err:
        connection.send_error(msg["id"], err.code, err.code)
        return
    connection.send_result(msg["id"], result)


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/translate/chat_language",
        vol.Required("module"): vol.All(str, vol.Length(max=40)),
        vol.Required("chat_id"): vol.All(str, vol.Length(max=255)),
        vol.Optional("language"): _LANGUAGE,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_translate_chat_language(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Read the language of a chat, or set it when "language" is given."""
    if (translator := _translator(hass, connection, msg)) is None:
        return
    if "language" in msg:
        await translator.async_set_chat_language(
            msg["module"], msg["chat_id"], msg["language"]
        )
    language = await translator.async_chat_language(msg["module"], msg["chat_id"])
    connection.send_result(msg["id"], {"language": language})


@ws_decorators.websocket_command(
    {
        vol.Required("type"): "chatassistant/translate/chat_auto",
        vol.Required("module"): vol.All(str, vol.Length(min=1, max=40)),
        vol.Required("chat_id"): vol.All(str, vol.Length(min=1, max=255)),
        vol.Optional("auto"): bool,
    }
)
@ws_decorators.require_admin
@ws_decorators.async_response
async def ws_translate_chat_auto(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Read or change automatic translation for one chat."""
    if (translator := _translator(hass, connection, msg)) is None:
        return
    module, chat_id = msg["module"], msg["chat_id"]
    if "auto" in msg:
        await translator.async_set_chat_auto(module, chat_id, msg["auto"])
    auto = await translator.async_chat_auto(module, chat_id)
    connection.send_result(msg["id"], {"auto": auto})


@callback
def async_setup_translation_websocket(hass: HomeAssistant) -> None:
    """Register the translation commands."""
    for command in (
        ws_translate_info,
        ws_translate_text,
        ws_translate_message,
        ws_translate_chat_language,
        ws_translate_chat_auto,
    ):
        websocket_api.async_register_command(hass, command)
