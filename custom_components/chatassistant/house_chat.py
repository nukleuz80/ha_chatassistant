"""The house as a chat partner: answer chosen people in chosen messenger chats.

Off by default. The sender is checked by the id of the messenger, never by the
displayed name. People who are not chosen get no reply at all. Neither texts
nor contacts reach the log.
"""

from __future__ import annotations

import asyncio
from collections import OrderedDict, defaultdict
from collections.abc import Callable
import logging
import re
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .flush_store import FlushableStore
from .house_agent import InterfaceMissing, agent_supported, async_ask
from .house_devices import Selection, control_block, readable
from .messenger.base import MessengerError
from .texts import home_text

if TYPE_CHECKING:
    from .messenger import MessengerHub

_LOGGER = logging.getLogger(__name__)

STORE_KEY = f"{DOMAIN}.house_chat"
STORE_VERSION = 1
# Starts every automatic message, so two of them never answer each other
MARKER = "🤖"
MODE_WORD = "word"
MODE_ALWAYS = "always"
# History loaded after a restart must not switch anything
MAX_AGE = 120.0
CHAT_WINDOW, CHAT_LIMIT = 300.0, 10
HOUSE_WINDOW, HOUSE_LIMIT = 3600.0, 60
MAX_TEXT = 500
MAX_CHATS_SEEN = 200
MAX_PEOPLE_SEEN = 50
MAX_IDS = 500
_SKIPPED_KINDS = frozenset({"bot", "channel"})
_SKIPPED_FLAGS = ("auto", "deleted", "edited_at", "forwarded", "group_event", "out")

_ID = vol.All(str, vol.Length(min=1, max=256))
_NAME = vol.All(str, vol.Length(max=200))
SETTING = vol.Schema(
    {
        vol.Required("enabled"): bool,
        # No template or markup characters: the word is part of every reply
        vol.Required("word"): vol.All(
            str, vol.Strip, vol.Length(min=2, max=30), vol.Match(r"^[^\W_][\w \-]*$")
        ),
        vol.Optional("agent", default=""): vol.All(str, vol.Length(max=255)),
        vol.Required("chats"): vol.All(
            [
                {
                    vol.Required("module"): _ID,
                    vol.Required("chat_id"): _ID,
                    vol.Optional("name", default=""): _NAME,
                    vol.Required("mode"): vol.In((MODE_WORD, MODE_ALWAYS)),
                    vol.Required("people"): vol.All(
                        [
                            {
                                vol.Required("id"): _ID,
                                vol.Optional("name", default=""): _NAME,
                                vol.Required("control"): bool,
                            }
                        ],
                        vol.Length(max=100),
                    ),
                }
            ],
            vol.Length(max=50),
        ),
        vol.Required("devices"): vol.All(
            [{vol.Required("entity_id"): _ID, vol.Required("control"): bool}],
            vol.Length(max=500),
        ),
    }
)
DEFAULT: dict[str, Any] = {
    "enabled": False,
    "word": "",
    "agent": "",
    "chats": [],
    "devices": [],
}


def person_id(module: str, identifier: str) -> str:
    """One spelling per person: WhatsApp adds devices and a second server name."""
    if module != "whatsapp":
        return identifier
    number, _, server = identifier.partition("@")
    server = "c.us" if server == "s.whatsapp.net" else server
    return f"{number.partition(':')[0]}@{server}"


def addressed(text: str, word: str) -> str | None:
    """The question behind the address, None if the house is not meant.

    The word alone is not enough: "Haus ist schön" is a family message.
    """
    match = re.match(
        rf"\s*(?:@{re.escape(word)}\b[\s,:!]*|{re.escape(word)}\s*[,:!]\s*)(.+)",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    return match[1].strip() or None if match else None


class HouseChat:
    """Listen to incoming messages and answer the ones meant for the house."""

    def __init__(self, hass: HomeAssistant, hub: MessengerHub) -> None:
        """Prepare; async_start loads the setting and starts listening."""
        self.hass = hass
        self._hub = hub
        self._store = FlushableStore(hass, STORE_VERSION, STORE_KEY, private=True)
        self.setting: dict[str, Any] = dict(DEFAULT)
        self._seen: OrderedDict[tuple[str, str], OrderedDict[str, str]] = OrderedDict()
        self._ids: OrderedDict[tuple[str, str, str], None] = OrderedDict()
        self._asked: dict[tuple[str, str] | None, list[float]] = defaultdict(list)
        self._locks: dict[tuple[str, str], asyncio.Lock] = defaultdict(asyncio.Lock)
        self._logged: set[str] = set()
        self._tasks: set[asyncio.Task[None]] = set()
        self.now: Callable[[], float] = time.time

    async def async_start(self) -> None:
        """Load the setting and listen."""
        stored = await self._store.async_load()
        if stored:
            try:
                self.setting = SETTING(stored)
            except vol.Invalid:
                _LOGGER.warning("House in the chat: setting unreadable, it stays off")
        self._hub.on_incoming = self.on_message

    async def async_stop(self) -> None:
        """Stop listening and drop questions still being answered."""
        self._hub.on_incoming = None
        for task in list(self._tasks):
            task.cancel()
        await self._store.async_flush()

    # Setting

    @callback
    def describe(self) -> dict[str, Any]:
        """The setting as set() takes it back, with a word to start with."""
        word = self.setting["word"] or home_text(self.hass, "house_word")
        return {**self.setting, "word": word}

    @callback
    def set(self, setting: dict[str, Any]) -> None:
        """Check and store the setting."""
        clean: dict[str, Any] = SETTING(setting)
        agent = clean["agent"]
        # An agent that is gone for now may stay, the house is silent until then
        if agent not in ("", self.setting["agent"]) and not agent_supported(
            self.hass, agent
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="house_agent_unsupported"
            )
        stored = {d["entity_id"]: d["control"] for d in self.setting["devices"]}
        for device in clean["devices"]:
            entity_id = device["entity_id"]
            if readable(self.hass, entity_id):
                refused = device["control"] and control_block(self.hass, entity_id)
            else:
                # A stored device may be missing for a while, but gains no rights
                refused = entity_id not in stored or (
                    device["control"] and not stored[entity_id]
                )
            if refused:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="house_device_refused",
                    translation_placeholders={"device": entity_id},
                )
        for chat in clean["chats"]:
            for person in chat["people"]:
                person["id"] = person_id(chat["module"], person["id"])
        self.setting = clean
        self._logged.clear()
        self._store.async_delay_save(lambda: self.setting, 1)

    async def async_people(
        self, module_key: str, chat_id: str, name: str, *, direct: bool
    ) -> list[dict[str, Any]]:
        """People of a chat: members, and who wrote since the last start."""
        found: dict[str, str] = {}
        if direct and module_key in ("signal", "telegram", "whatsapp"):
            # The chat of these messengers belongs to exactly one contact
            found[person_id(module_key, chat_id)] = name
        module = self._hub.modules.get(module_key)
        if module is not None:
            try:
                members = (await module.async_chat_info(chat_id)).get("members") or []
            except (MessengerError, HomeAssistantError, OSError, TimeoutError):
                members = []
            for member in members:
                if member.get("id") and not member.get("self"):
                    found.setdefault(
                        person_id(module_key, str(member["id"])),
                        str(member.get("name") or ""),
                    )
        for identifier, label in self._seen.get((module_key, chat_id), {}).items():
            found[identifier] = found.get(identifier) or label
        return [{"id": key, "name": label or key} for key, label in found.items()]

    # Listening

    @callback
    def _remember(self, key: tuple[str, str], author: str, name: str) -> None:
        people = self._seen.setdefault(key, OrderedDict())
        self._seen.move_to_end(key)
        people[author] = name
        people.move_to_end(author)
        if len(people) > MAX_PEOPLE_SEEN:
            people.popitem(last=False)
        if len(self._seen) > MAX_CHATS_SEEN:
            self._seen.popitem(last=False)

    @callback
    def _log_once(self, key: str, message: str, *args: object) -> None:
        if key not in self._logged:
            self._logged.add(key)
            _LOGGER.warning(message, *args)

    def _within_limits(self, key: tuple[str, str]) -> bool:
        now = self.now()
        limits = ((key, CHAT_WINDOW, CHAT_LIMIT), (None, HOUSE_WINDOW, HOUSE_LIMIT))
        for slot, window, limit in limits:
            self._asked[slot] = [t for t in self._asked[slot] if now - t < window]
            if len(self._asked[slot]) >= limit:
                self._log_once("limit", "House in the chat: too many questions, silent for now")
                return False
        for slot, _, _ in limits:
            self._asked[slot].append(now)
        self._logged.discard("limit")
        return True

    @callback
    def _allowed(
        self, key: tuple[str, str], author: str, text: str
    ) -> tuple[str, bool] | None:
        """The question and the right to switch, as set right now."""
        if not self.setting["enabled"]:
            return None
        for chat in self.setting["chats"]:
            if (chat["module"], chat["chat_id"]) != key:
                continue
            for person in chat["people"]:
                if person["id"] != author:
                    continue
                question = addressed(text, self.setting["word"])
                if question is None and chat["mode"] == MODE_ALWAYS:
                    question = text
                return None if question is None else (question, bool(person["control"]))
        return None

    @callback
    def on_message(self, event: dict[str, Any], author: str) -> None:
        """Answer a new message if everything about it is allowed."""
        message = event.get("message") or {}
        chat = event.get("chat") or {}
        module = str(message.get("module") or event.get("module") or "")
        chat_id = str(message.get("chat_id") or chat.get("id") or "")
        if not module or not chat_id or message.get("out"):
            return
        key = (module, chat_id)
        author = person_id(module, author)
        self._remember(key, author, str(message.get("sender") or chat.get("name") or ""))
        text = str(message.get("text") or "").strip()
        if (
            not text
            or len(text) > MAX_TEXT
            or text.startswith(MARKER)
            or message.get("media")
            or chat.get("kind") in _SKIPPED_KINDS
            or any(message.get(flag) for flag in _SKIPPED_FLAGS)
        ):
            return
        if self._allowed(key, author, text) is None:
            return
        sent = dt_util.parse_datetime(str(message.get("ts") or ""))
        if sent is None or sent.tzinfo is None:
            return
        if abs(self.now() - sent.timestamp()) > MAX_AGE:
            return
        # Gateways may deliver a message twice
        seen = (*key, str(message.get("id")))
        if seen in self._ids:
            return
        self._ids[seen] = None
        if len(self._ids) > MAX_IDS:
            self._ids.popitem(last=False)
        if not self._within_limits(key):
            return
        reply_to = str(message["id"]) if chat.get("kind") == "group" else None
        task = self.hass.async_create_background_task(
            self._async_answer(key, author, text, reply_to),
            name="chatassistant_house_chat",
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _async_answer(
        self, key: tuple[str, str], author: str, text: str, reply_to: str | None
    ) -> None:
        def rights() -> tuple[dict[str, bool], bool]:
            allowed = self._allowed(key, author, text)
            if allowed is None:
                return {}, False
            devices = {d["entity_id"]: d["control"] for d in self.setting["devices"]}
            return devices, allowed[1]

        async with self._locks[key]:
            # The setting may have changed while an earlier question was answered
            if (allowed := self._allowed(key, author, text)) is None:
                return
            question = allowed[0]
            setting = self.setting
            selection = Selection(self.hass, *rights(), current=rights)
            try:
                answer = await async_ask(self.hass, setting["agent"], question, selection)
            except InterfaceMissing as err:
                # Never fall back to plain Assist: it knows no selection
                self._log_once(
                    "interface",
                    "House in the chat does not answer: Home Assistant offers no usable %s",
                    err,
                )
                return
            except Exception as err:  # noqa: BLE001 - errors may contain the message
                _LOGGER.warning("House in the chat: no answer: %s", type(err).__name__)
                answer = home_text(self.hass, "house_failed")
            if self._allowed(key, author, text) is None:
                return
            await self._async_send(key, f"{MARKER} {setting['word']}: {answer}", reply_to)

    async def _async_send(
        self, key: tuple[str, str], text: str, reply_to: str | None
    ) -> None:
        module_key, chat_id = key
        try:
            sent = await self._hub.get(module_key).async_send_text(
                chat_id, text, reply_to=reply_to
            )
        except (MessengerError, HomeAssistantError, OSError, TimeoutError, ValueError) as err:
            _LOGGER.warning(
                "House in the chat: reply via %s failed: %s", module_key, type(err).__name__
            )
            return
        if sent:
            self._hub.emit(
                {"type": "sent", "module": module_key, "message": {**sent, "auto": True}}
            )
