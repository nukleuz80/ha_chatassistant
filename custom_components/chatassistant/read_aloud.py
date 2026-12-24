"""Read messenger chats aloud on Echo devices and speakers (v2.58.0).

The card reads on the device itself through HA text-to-speech (v2.57.0).
This module adds other outputs: Echo devices (Alexa Media Player
announcement) and any media player (tts.speak), plus the service
chatassistant.read_unread for automations. Nothing is stored.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .announce import ALEXA_NOTIFY_DOMAIN, async_announce, in_quiet_time
from .const import (
    CONF_ANNOUNCE_QUIET_FROM,
    CONF_ANNOUNCE_QUIET_TO,
    CONF_READ_ENGINE,
    CONF_READ_LONG,
    CONF_READ_SENDER,
    CONF_READ_SKIP_MUTED,
    CONF_READ_TARGETS,
    DEFAULT_READ_LONG,
    DOMAIN,
)
from .runtime_data import require_runtime_data
from .texts import home_text

_LOGGER = logging.getLogger(__name__)

CLOUD_ENGINE = "tts.home_assistant_cloud"
BLOCK_CHARS = 1200
CHARS_PER_SECOND = 14
MAX_TEXTS = 200
MAX_TEXT_CHARS = 4000
_LANGUAGES = {
    "de": "de-DE",
    "en": "en-US",
    "fr": "fr-FR",
    "it": "it-IT",
    "es": "es-ES",
    "nl": "nl-NL",
}
_MEDIA = {"photo", "video", "voice", "audio", "document", "sticker"}
_URL = re.compile(r"https?://\S+")
_MARKUP = re.compile(r"[*_~`]+")


def read_options(hass: HomeAssistant) -> dict[str, Any]:
    """Settings of the loaded entry, with defaults."""
    entry = next(iter(hass.config_entries.async_entries(DOMAIN)), None)
    options: Mapping[str, Any] = (
        {**entry.data, **entry.options} if entry is not None else {}
    )
    return {
        "engine": str(options.get(CONF_READ_ENGINE) or ""),
        "targets": [str(t) for t in options.get(CONF_READ_TARGETS) or []],
        "long": int(options.get(CONF_READ_LONG) or DEFAULT_READ_LONG),
        "sender": bool(options.get(CONF_READ_SENDER, True)),
        "skip_muted": bool(options.get(CONF_READ_SKIP_MUTED, True)),
        "quiet_from": options.get(CONF_ANNOUNCE_QUIET_FROM) or "",
        "quiet_to": options.get(CONF_ANNOUNCE_QUIET_TO) or "",
    }


def tts_engine(hass: HomeAssistant, configured: str = "") -> str:
    """The chosen engine if it exists, else Home Assistant Cloud, else any."""
    if configured and hass.states.get(configured) is not None:
        return configured
    if hass.states.get(CLOUD_ENGINE) is not None:
        return CLOUD_ENGINE
    return next(iter(sorted(hass.states.async_entity_ids("tts"))), "")


def tts_language(hass: HomeAssistant) -> str:
    """Region code for TTS engines, e.g. de-DE."""
    lang = str(hass.config.language or "de")
    return lang if "-" in lang else _LANGUAGES.get(lang, "")


def clean(text: Any) -> str:
    """Links as the word Link, no markdown, single spaces."""
    text = _URL.sub("Link", str(text or ""))
    return " ".join(_MARKUP.sub("", text).split())


def describe(
    hass: HomeAssistant, message: Mapping[str, Any], long_limit: int | None
) -> str:
    """Spoken form of one message; None limit reads it completely."""
    media = str(message.get("media") or "")
    if media:
        media = home_text(hass, f"read_{media if media in _MEDIA else 'attachment'}")
    transcript = message.get("transcript")
    body = clean(
        message.get("text") or (transcript if isinstance(transcript, str) else "")
    )
    file = message.get("file") or {}
    if (
        message.get("media") == "document"
        and isinstance(file, Mapping)
        and file.get("name")
    ):
        body = f"{file['name']}. {body}" if body else str(file["name"])
    if long_limit is not None and len(body) > long_limit:
        cut = body.rfind(" ", 0, 200)
        body = home_text(hass, "read_long", text=body[: cut if cut > 80 else 200])
    if media and body:
        return f"{media}: {body}"
    return media or body


def chat_texts(
    hass: HomeAssistant,
    chat: Mapping[str, Any],
    messages: Sequence[Mapping[str, Any]],
    options: Mapping[str, Any],
) -> list[str]:
    """Intro plus one line per incoming message, as the card reads it."""
    incoming = [m for m in messages if not m.get("out")]
    if not incoming:
        return []
    count = len(incoming)
    name = str(chat.get("name") or home_text(hass, "call_unknown"))
    texts = [
        home_text(hass, "read_new_one", name=name)
        if count == 1
        else home_text(hass, "read_new_many", name=name, count=count)
    ]
    group = chat.get("kind") == "group" and options.get("sender", True)
    for message in incoming:
        body = describe(hass, message, int(options.get("long") or DEFAULT_READ_LONG))
        if not body:
            continue
        sender = str(message.get("sender") or "")
        texts.append(f"{sender}: {body}" if group and sender else body)
    return texts


def blocks(texts: list[str], size: int = BLOCK_CHARS) -> list[str]:
    """Join short texts, split long ones, so a speaker gets few calls."""
    out: list[str] = []
    current = ""
    for text in texts:
        for part in _split(text, size):
            if current and len(current) + len(part) + 1 > size:
                out.append(current)
                current = part
            else:
                current = f"{current} {part}".strip()
    if current:
        out.append(current)
    return out


def _split(text: str, size: int) -> list[str]:
    parts: list[str] = []
    rest = text.strip()
    while len(rest) > size:
        cut = max(
            rest.rfind(". ", 0, size),
            rest.rfind("! ", 0, size),
            rest.rfind("? ", 0, size),
        )
        if cut < size // 3:
            cut = rest.rfind(" ", 0, size)
        if cut < size // 3:
            cut = size - 1
        parts.append(rest[: cut + 1].strip())
        rest = rest[cut + 1 :].strip()
    if rest:
        parts.append(rest)
    return parts


def is_echo(hass: HomeAssistant, entity_id: str) -> bool:
    """Echo devices speak through Alexa Media Player, not tts.speak."""
    object_id = entity_id.split(".", 1)[-1]
    return hass.services.has_service(ALEXA_NOTIFY_DOMAIN, f"alexa_media_{object_id}")


def check_quiet(options: Mapping[str, Any]) -> None:
    """Refuse speaker output inside the quiet time of announcements."""
    if in_quiet_time(options.get("quiet_from"), options.get("quiet_to")):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="read_quiet_time"
        )


def check_target(hass: HomeAssistant, entity_id: str) -> None:
    """Only media players that exist."""
    if not entity_id.startswith("media_player.") or hass.states.get(entity_id) is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="read_unknown_target",
            translation_placeholders={"target": entity_id},
        )


async def async_speak(
    hass: HomeAssistant, target: str, texts: list[str], engine: str = ""
) -> None:
    """Speak the texts in order on one Echo or media player."""
    texts = [t[:MAX_TEXT_CHARS] for t in texts if t][:MAX_TEXTS]
    if not texts:
        return
    parts = blocks(texts)
    if is_echo(hass, target):
        for index, part in enumerate(parts):
            await async_announce(hass, [target], part)
            if index < len(parts) - 1:
                # Announcements do not queue; wait until this one is spoken
                await asyncio.sleep(2 + len(part) / CHARS_PER_SECOND)
        return
    engine = tts_engine(hass, engine)
    if not engine:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="read_no_tts"
        )
    # tts.speak replaces what plays, so a media player gets one message
    data: dict[str, Any] = {
        "media_player_entity_id": target,
        "message": " ".join(parts),
    }
    language = tts_language(hass)
    if language:
        data["language"] = language
    await hass.services.async_call(
        "tts", "speak", data, target={"entity_id": engine}, blocking=True
    )


async def async_mark_read(hass: HomeAssistant, module: Any, chat_id: str) -> None:
    """Mark read like the card does: receipt or local read marker."""
    runtime_data = require_runtime_data(hass)
    manager = runtime_data.session_manager
    hub = runtime_data.messenger_hub
    if manager.messenger_send_read_receipts:
        await asyncio.wait_for(module.async_mark_read(chat_id), 30)
    else:
        await hub.read_markers.async_load()
        try:
            count = await asyncio.wait_for(module.async_unread_count(chat_id), 15)
        except Exception as err:  # noqa: BLE001 - marking read must not fail
            _LOGGER.debug(
                "Unread count of %s failed (%s)", module.key, type(err).__name__
            )
            count = None
    hub.emit(
        {"type": "read", "module": module.key, "chat_id": chat_id, "outbox": False}
    )
    if not manager.messenger_send_read_receipts:
        # After the event, which drops the marker of chats read elsewhere
        hub.read_markers.mark(module.key, chat_id, count)


async def async_collect_unread(
    hass: HomeAssistant,
    modules: list[str] | None,
    include_muted: bool,
    max_chats: int,
) -> list[tuple[Any, dict[str, Any], list[str]]]:
    """Unread chats with their spoken texts, newest first."""
    runtime_data = require_runtime_data(hass)
    hub = runtime_data.messenger_hub
    manager = runtime_data.session_manager
    options = read_options(hass)
    found: list[tuple[Any, dict[str, Any], list[str]]] = []
    for key, module in hub.modules.items():
        if modules and key not in modules:
            continue
        try:
            chats = await asyncio.wait_for(module.async_list_chats(80), 30)
        except Exception as err:  # noqa: BLE001 - one module must not hide the others
            _LOGGER.warning("Read aloud: chat list of %s failed: %s", key, err)
            continue
        if not manager.messenger_send_read_receipts:
            await hub.read_markers.async_load()
            hub.read_markers.apply(chats)
        for chat in chats:
            unread = int(chat.get("unread") or 0)
            if unread <= 0 or str(chat.get("id", "")).startswith("import_"):
                continue
            if chat.get("muted") and not include_muted:
                continue
            try:
                messages = await asyncio.wait_for(
                    module.async_get_messages(str(chat["id"]), min(unread, 30), None),
                    30,
                )
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("Read aloud: messages of %s failed: %s", key, err)
                continue
            incoming = [m for m in messages if not m.get("out")][-unread:]
            texts = chat_texts(hass, chat, incoming, options)
            if texts:
                found.append((module, chat, texts))
    found.sort(key=lambda item: str(item[1].get("last_ts") or ""), reverse=True)
    return found[:max_chats]


async def async_read_unread(
    hass: HomeAssistant,
    target: str,
    modules: list[str] | None = None,
    include_muted: bool = False,
    mark_read: bool = True,
    max_chats: int = 10,
    ignore_quiet: bool = False,
) -> int:
    """Service body: read unread chats on a speaker; returns the chat count."""
    options = read_options(hass)
    check_target(hass, target)
    if not ignore_quiet:
        check_quiet(options)
    found = await async_collect_unread(hass, modules, include_muted, max_chats)
    if not found:
        await async_speak(
            hass, target, [home_text(hass, "read_none")], options["engine"]
        )
        return 0
    texts: list[str] = []
    if len(found) > 1:
        texts.append(home_text(hass, "read_chats", count=len(found)))
    for _module, _chat, chat_lines in found:
        texts.extend(chat_lines)
    await async_speak(hass, target, texts, options["engine"])
    if mark_read:
        for module, chat, _lines in found:
            try:
                await async_mark_read(hass, module, str(chat["id"]))
            except Exception as err:  # noqa: BLE001 - reading worked, marking is extra
                _LOGGER.warning(
                    "Read aloud: marking %s read failed: %s", chat.get("id"), err
                )
    return len(found)
