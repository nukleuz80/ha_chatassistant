"""Messengers by voice through Assist (#478).

Sentences such as "Schick eine Nachricht an Anna auf WhatsApp: bin gleich da",
"Was hat Anna geschrieben?", "Lies meine neuen Nachrichten vor" and
"Antworte: komme gleich" work with every messenger module. They are sentence
triggers of the default conversation agent, so they reach Assist satellites,
the Companion app and every agent that falls back to the default agent.

Off by default (option ``voice_messages``): anyone near a satellite could
otherwise send messages from the household accounts. Sending asks for a
confirmation unless ``voice_confirm`` is switched off. Nothing is stored; the
last chat and a waiting message live in memory for a few minutes per device.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from contextvars import ContextVar
from dataclasses import dataclass, field
import logging
import re
import time
from typing import Any, cast

from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .const import CONF_VOICE_CONFIRM, CONF_VOICE_MESSAGES, DOMAIN
from .messenger import MessengerHub
from .read_aloud import async_mark_read, describe, read_options
from .runtime_data import require_runtime_data

_LOGGER = logging.getLogger(__name__)

PENDING_SECONDS = 120
CONTEXT_SECONDS = 600
LIST_LIMIT = 200
LIST_TIMEOUT = 20
SEND_TIMEOUT = 30
READ_LAST = 3
READ_NEW_CHATS = 5

_LANGUAGE: ContextVar[str] = ContextVar("chatassistant_voice_language", default="")

SENTENCES: dict[str, list[str]] = {
    "send": [
        "(schick|schicke|sende|schreib|schreibe) [eine|ne] Nachricht an {query}",
        "(schick|schicke|sende|schreib|schreibe) [eine|ne] Nachricht (auf|per|über) {query}",
        "Nachricht an {query}",
        "send [a] message to {query}",
        "send [a] message (on|via|over) {query}",
        "(text|message) to {query}",
    ],
    "read_from": [
        "was hat {query} geschrieben",
        "was schreibt {query}",
        "(lies|lese) [mir] [die] [neuen|letzten] Nachrichten von {query} vor",
        "what did {query} (write|say|send)",
        "read [me] [the] [new|latest|last] messages from {query}",
    ],
    "read_new": [
        "(lies|lese) [mir] [meine] [neuen|ungelesenen] Nachrichten vor",
        "(habe|hab) ich neue Nachrichten",
        "gibt es neue Nachrichten",
        "read [me] [my] [new|unread] messages",
        "do i have [any] new messages",
        "are there [any] new messages",
    ],
    "reply": [
        "(antworte|antwort) [mit] {query}",
        "reply [with] {query}",
    ],
    "confirm": [
        "(senden|abschicken|ja senden|ja abschicken|schick ab|schick es ab|schicks ab)",
        "(send it|yes send it|yes send)",
    ],
    "cancel": [
        "(nicht senden|nicht abschicken|Nachricht verwerfen)",
        "(do not send [it]|don't send [it]|discard [the] message)",
    ],
}

_PREPOSITIONS = {"auf", "per", "über", "uber", "bei", "via", "in", "on", "over"}
_TO = {"an", "to"}
_FILLERS = {"dass", "das", "that", "saying", "folgendes", "following"}
_TEXT_LEADS = (("mit", "dem", "text"), ("mit", "der", "nachricht"), ("with", "the", "text"))
_NON_WORD = re.compile(r"[^\w\s]", re.UNICODE)


def norm(text: str) -> str:
    """Lower case, no punctuation, single spaces."""
    text = str(text or "").casefold().replace("ß", "ss")
    return " ".join(_NON_WORD.sub(" ", text).split())


def listable(chat: Mapping[str, object]) -> bool:
    """Whether a chat can be named: it has an ID and a name and is not imported."""
    return (
        chat.get("id") is not None
        and not str(chat.get("id")).startswith("import_")
        and bool(chat.get("name"))
    )


def emit_sent(hub: MessengerHub, module: str, sent: object) -> str:
    """Show the message in open cards and return its ID."""
    if not isinstance(sent, Mapping) or sent.get("id") is None:
        return ""
    hub.emit({"type": "sent", "module": module, "message": dict(sent)})
    return str(sent["id"])


@dataclass
class Target:
    """One chat a spoken name can mean."""

    module: Any
    chat: dict[str, Any]

    @property
    def key(self) -> tuple[str, str]:
        return (str(self.module.key), str(self.chat.get("id", "")))

    @property
    def label(self) -> str:
        return f"{self.chat.get('name') or self.chat.get('id')} ({self.module.name})"


@dataclass
class Parsed:
    """Result of splitting a spoken query into chat and text."""

    targets: list[Target]
    text: str = ""
    unknown: str = ""


def messenger_aliases(module: Any) -> set[str]:
    """Spoken names of a messenger module: key, name and their first words."""
    names = {norm(str(module.key)), norm(str(getattr(module, "name", "") or ""))}
    names |= {n.split()[0] for n in list(names) if n}
    names |= {str(module.key).split("_")[0].casefold()}
    return {n for n in names if n}


def _match_len(name_words: list[str], words: list[str]) -> int:
    """How many leading query words a chat name covers (0 = none).

    The whole name counts most; the first name alone counts as one word.
    """
    if not name_words:
        return 0
    if words[: len(name_words)] == name_words:
        return len(name_words) * 2
    if len(name_words) > 1 and words[:1] == name_words[:1]:
        return 1
    return 0


def _module_filter(words: list[str], at: int, modules: list[Any]) -> tuple[list[Any], int]:
    """Modules named by "auf WhatsApp" at position ``at``, and the new position."""
    if at + 1 < len(words) and words[at] in _PREPOSITIONS:
        hit = [m for m in modules if words[at + 1] in messenger_aliases(m)]
        if hit:
            return hit, at + 2
    return modules, at


def parse(
    query: str, chats: list[Target], with_text: bool
) -> Parsed:
    """Split "Anna auf WhatsApp dass ich gleich komme" into chats and text."""
    raw = str(query or "").replace(":", " : ").split()
    words = [norm(w) for w in raw]
    keep = [i for i, w in enumerate(words) if w]
    raw = [raw[i] for i in keep]
    words = [words[i] for i in keep]
    modules = list({id(t.module): t.module for t in chats}.values())
    start = 0
    # "Nachricht auf WhatsApp an Anna …"
    if len(words) > 2 and words[1] in _TO:
        hit = [m for m in modules if words[0] in messenger_aliases(m)]
        if hit:
            modules, start = hit, 2
    best = 0
    found: list[Target] = []
    for target in chats:
        if target.module not in modules:
            continue
        size = _match_len(norm(target.chat.get("name", "")).split(), words[start:])
        if size and size > best:
            best, found = size, [target]
        elif size and size == best:
            found.append(target)
    if not found:
        return Parsed([], unknown=" ".join(raw[start : start + 2]))
    at = start + (best // 2 if best > 1 else 1)
    chosen, at = _module_filter(words, at, modules)
    found = [t for t in found if t.module in chosen]
    if not with_text:
        return Parsed(found)
    for lead in _TEXT_LEADS:
        if tuple(words[at : at + len(lead)]) == lead:
            at += len(lead)
            break
    while at < len(words) and words[at] in _FILLERS:
        at += 1
    text = " ".join(raw[at:]).strip(" :,-").strip()
    if text[:1] == ":":
        text = text[1:].strip()
    return Parsed(found, text=text[:1].upper() + text[1:])


@dataclass
class _Slot:
    """Per-device memory: the last chat and a message waiting for "senden"."""

    target: Target | None = None
    target_at: float = 0.0
    pending: tuple[Target, str] | None = None
    pending_at: float = 0.0


@dataclass
class VoiceMessenger:
    """Sentence triggers for messengers; one per loaded entry."""

    hass: HomeAssistant
    confirm: bool = True
    _slots: dict[str, _Slot] = field(default_factory=dict)
    _unsubs: list[CALLBACK_TYPE] = field(default_factory=list)

    def async_start(self) -> bool:
        """Register the sentences with the default agent; False if unavailable."""
        try:
            from homeassistant.components.conversation.agent_manager import (
                get_agent_manager,
            )
        except ImportError:
            return False
        if "conversation" not in self.hass.config.components:
            _LOGGER.info("Messengers by voice need the conversation integration")
            return False
        manager = get_agent_manager(self.hass)
        handlers: dict[str, Callable[..., Any]] = {
            "send": self._on_send,
            "read_from": self._on_read_from,
            "read_new": self._on_read_new,
            "reply": self._on_reply,
            "confirm": self._on_confirm,
            "cancel": self._on_cancel,
        }
        register: Any = manager.register_trigger
        for action, handler in handlers.items():
            sentences, trigger = SENTENCES[action], self._wrap(handler)
            try:
                unsub = register(sentences, trigger)
            except TypeError:
                # Before HA 2026.10 the manager took one TriggerDetails object.
                from homeassistant.components.conversation import trigger as conv

                unsub = register(
                    getattr(conv, "TriggerDetails")(  # noqa: B009 - gone in new HA
                        sentences=sentences, callback=trigger
                    )
                )
            self._unsubs.append(unsub)
        return True

    def async_stop(self) -> None:
        """Unregister all sentences and forget everything."""
        while self._unsubs:
            self._unsubs.pop()()
        self._slots.clear()

    # --- plumbing -------------------------------------------------------

    def _wrap(self, handler: Callable[..., Any]) -> Callable[..., Any]:
        async def run(user_input: Any, result: Any) -> str | None:
            query = ""
            entity = result.entities.get("query") if result is not None else None
            if entity is not None:
                query = str(entity.text or entity.value or "").strip()
            _LANGUAGE.set(str(getattr(user_input, "language", "") or ""))
            context = getattr(user_input, "context", None)
            user_id = getattr(context, "user_id", None)
            if user_id is not None:
                # Typed Assist runs as the signed-in user: only admins may read
                # or send, otherwise a child account would bypass its own
                # restricted messenger. Voice satellites carry no user.
                user = await self.hass.auth.async_get_user(user_id)
                if user is None or not user.is_admin:
                    return await self._text("voice_not_allowed")
            slot = self._slot(user_input, user_id)
            try:
                return cast(str | None, await handler(slot, query))
            except Exception:
                _LOGGER.exception("Messenger by voice failed")
                return await self._text("voice_error")

        return run

    def _slot(self, user_input: Any, user_id: str | None = None) -> _Slot:
        device = str(
            getattr(user_input, "device_id", None)
            or getattr(user_input, "satellite_id", None)
            or "default"
        )
        # Pending messages never cross from one user to another.
        key = f"{user_id or ''}:{device}"
        now = time.monotonic()
        slot = self._slots.setdefault(key, _Slot())
        if slot.target is not None and now - slot.target_at > CONTEXT_SECONDS:
            slot.target = None
        if slot.pending is not None and now - slot.pending_at > PENDING_SECONDS:
            slot.pending = None
        return slot

    async def _text(self, key: str, **values: Any) -> str:
        lang = (_LANGUAGE.get() or self.hass.config.language or "en").split("-")[0]
        texts = await async_get_translations(self.hass, lang, "common", [DOMAIN])
        text = texts.get(f"component.{DOMAIN}.common.{key}") or key
        try:
            return text.format(**values)
        except (KeyError, IndexError, ValueError):
            return text

    async def _chats(self) -> list[Target]:
        hub = require_runtime_data(self.hass).messenger_hub
        modules = [
            m for m in hub.modules.values() if getattr(m, "enabled", True)
        ]

        async def load(module: Any) -> list[Target]:
            try:
                chats = await asyncio.wait_for(
                    module.async_list_chats(LIST_LIMIT), LIST_TIMEOUT
                )
            except Exception as err:  # noqa: BLE001 - one module must not hide the rest
                _LOGGER.debug("Voice: chats of %s failed: %s", module.key, err)
                return []
            return [Target(module, chat) for chat in chats if listable(chat)]

        lists = await asyncio.gather(*(load(m) for m in modules))
        return [t for chunk in lists for t in chunk]

    async def _resolve(
        self, query: str, with_text: bool
    ) -> tuple[Parsed, str | None]:
        """Chats for the query, or the sentence to say instead."""
        if not require_runtime_data(self.hass).messenger_hub.modules:
            return Parsed([]), await self._text("voice_no_messenger")
        parsed = parse(query, await self._chats(), with_text)
        keys = {t.key for t in parsed.targets}
        if not keys:
            return parsed, await self._text(
                "voice_unknown_contact", name=parsed.unknown or query
            )
        if len(keys) > 1:
            names = sorted({t.label for t in parsed.targets})[:3]
            return parsed, await self._text(
                "voice_ambiguous", names=", ".join(names)
            )
        return parsed, None

    async def _send(self, target: Target, text: str) -> str:
        hub = require_runtime_data(self.hass).messenger_hub
        sent = await asyncio.wait_for(
            target.module.async_send_text(str(target.chat["id"]), text, None),
            SEND_TIMEOUT,
        )
        emit_sent(hub, target.module.key, sent)
        return await self._text("voice_sent", name=target.label)

    async def _ask_or_send(self, slot: _Slot, target: Target, text: str) -> str:
        slot.target, slot.target_at = target, time.monotonic()
        if not text:
            return await self._text("voice_no_text", name=target.label)
        if self.confirm:
            slot.pending, slot.pending_at = (target, text), time.monotonic()
            return await self._text("voice_confirm", name=target.label, text=text)
        return await self._send(target, text)

    def _spoken(self, target: Target, messages: list[dict[str, Any]], long: int) -> str:
        group = target.chat.get("kind") == "group"
        lines = []
        for message in messages:
            line = describe(self.hass, message, long)
            if group and message.get("sender"):
                line = f"{message['sender']}: {line}"
            lines.append(line)
        return " ".join(lines)

    async def _incoming(self, target: Target, count: int) -> list[dict[str, Any]]:
        messages = await asyncio.wait_for(
            target.module.async_get_messages(str(target.chat["id"]), 30, None),
            LIST_TIMEOUT,
        )
        return [m for m in messages if not m.get("out")][-count:]

    # --- sentences ------------------------------------------------------

    async def _on_send(self, slot: _Slot, query: str) -> str:
        parsed, problem = await self._resolve(query, with_text=True)
        if problem:
            return problem
        return await self._ask_or_send(slot, parsed.targets[0], parsed.text)

    async def _on_reply(self, slot: _Slot, query: str) -> str:
        if slot.target is None:
            return await self._text("voice_no_context")
        text = query.strip(" :,-")
        return await self._ask_or_send(slot, slot.target, text[:1].upper() + text[1:])

    async def _on_confirm(self, slot: _Slot, _query: str) -> str:
        if slot.pending is None:
            return await self._text("voice_nothing_pending")
        target, text = slot.pending
        slot.pending = None
        return await self._send(target, text)

    async def _on_cancel(self, slot: _Slot, _query: str) -> str:
        had = slot.pending is not None
        slot.pending = None
        return await self._text("voice_cancelled" if had else "voice_nothing_pending")

    async def _on_read_from(self, slot: _Slot, query: str) -> str:
        parsed, problem = await self._resolve(query, with_text=False)
        if problem:
            return problem
        target = parsed.targets[0]
        slot.target, slot.target_at = target, time.monotonic()
        unread = int(target.chat.get("unread") or 0)
        incoming = await self._incoming(target, max(unread, READ_LAST))
        if not incoming:
            return await self._text("voice_nothing_from", name=target.label)
        text = self._spoken(target, incoming, read_options(self.hass)["long"])
        if unread:
            await self._mark(target)
        return await self._text("voice_messages_from", name=target.label, text=text)

    async def _on_read_new(self, slot: _Slot, _query: str) -> str:
        if not require_runtime_data(self.hass).messenger_hub.modules:
            return await self._text("voice_no_messenger")
        options = read_options(self.hass)
        hub = require_runtime_data(self.hass).messenger_hub
        chats = await self._chats()
        if not require_runtime_data(self.hass).session_manager.messenger_send_read_receipts:
            await hub.read_markers.async_load()
            hub.read_markers.apply([t.chat for t in chats])
        unread = [
            t
            for t in chats
            if int(t.chat.get("unread") or 0) > 0
            and not (t.chat.get("muted") and options["skip_muted"])
        ]
        if not unread:
            return await self._text("voice_no_new")
        unread.sort(key=lambda t: str(t.chat.get("last_ts") or ""), reverse=True)
        parts: list[str] = []
        for target in unread[:READ_NEW_CHATS]:
            incoming = await self._incoming(target, min(int(target.chat["unread"]), 10))
            if not incoming:
                continue
            lines = self._spoken(target, incoming, options["long"])
            if not parts:
                slot.target, slot.target_at = target, time.monotonic()
            parts.append(
                await self._text("voice_messages_from", name=target.label, text=lines)
            )
            await self._mark(target)
        if not parts:
            return await self._text("voice_no_new")
        return " ".join(parts)

    async def _mark(self, target: Target) -> None:
        try:
            await async_mark_read(self.hass, target.module, str(target.chat["id"]))
        except Exception as err:  # noqa: BLE001 - reading must not fail on the marker
            _LOGGER.debug("Voice: mark read of %s failed: %s", target.key, err)


def async_setup_voice(
    hass: HomeAssistant, options: Mapping[str, Any]
) -> VoiceMessenger | None:
    """Start the sentences when the option is on; the caller stops them on unload."""
    if not options.get(CONF_VOICE_MESSAGES, False):
        return None
    voice = VoiceMessenger(hass, confirm=bool(options.get(CONF_VOICE_CONFIRM, True)))
    return voice if voice.async_start() else None
