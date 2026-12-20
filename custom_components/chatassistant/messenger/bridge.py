"""Family group: mirror messages between chats of different messengers (#439).

A bridge links existing chats of the connected messenger modules (for example a
WhatsApp group, a Signal chat and a Telegram group). A new message in one chat is
copied to all other chats of the bridge as ``Name: text``. Messages written in the
card's bridge tab go to every chat.
"""
from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable
import logging
import time
from typing import Any
import uuid

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations

from ..const import DOMAIN, SIGNAL_MESSENGER_EVENT
from .base import MessengerError, OutgoingMedia

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = f"{DOMAIN}.bridges"
STORAGE_VERSION = 1
MAX_PER_MINUTE = 20
ECHO_TTL = 120.0
SEEN_LIMIT = 500
MAX_MEMBERS = 8
MAX_NAME = 40
QUOTE_LEN = 60
MEDIA_KINDS = ("photo", "video", "voice", "audio", "document", "sticker")
_EXT = {
    "photo": "jpg",
    "video": "mp4",
    "voice": "ogg",
    "audio": "mp3",
    "document": "bin",
    "sticker": "webp",
}


def _member_key(module: str, chat_id: str) -> tuple[str, str]:
    return (str(module), str(chat_id))


def clean_bridge(data: dict[str, Any], existing: dict[str, Any] | None) -> dict[str, Any]:
    """Validate a bridge from the card; raise ValueError with a translation key."""
    name = str(data.get("name") or "").strip()[:MAX_NAME]
    if not name:
        raise ValueError("bridge_name_missing")
    members: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for raw in data.get("members") or []:
        module = str(raw.get("module") or "").strip()
        chat_id = str(raw.get("chat_id") or "").strip()
        if not module or not chat_id:
            continue
        key = _member_key(module, chat_id)
        if key in seen:
            continue
        seen.add(key)
        members.append(
            {
                "module": module,
                "chat_id": chat_id,
                "title": str(raw.get("title") or "").strip()[:80],
                "enabled": bool(raw.get("enabled", True)),
            }
        )
    if len(members) < 2:
        raise ValueError("bridge_two_chats")
    if len(members) > MAX_MEMBERS:
        raise ValueError("bridge_too_many")
    return {
        "id": (existing or {}).get("id") or uuid.uuid4().hex[:12],
        "name": name,
        "members": members,
        "media": bool(data.get("media", True)),
        "self_name": str(data.get("self_name") or "").strip()[:MAX_NAME],
        "created_by": (existing or {}).get("created_by") or data.get("created_by"),
    }


def mirror_text(sender: str, text: str, reply: dict[str, Any] | None) -> str:
    """Return the text that goes to the other chats."""
    body = text
    if isinstance(reply, dict) and (quoted := str(reply.get("text") or "").strip()):
        short = quoted if len(quoted) <= QUOTE_LEN else quoted[: QUOTE_LEN - 1] + "…"
        body = f"↪ „{short}“\n{body}" if body else f"↪ „{short}“"
    return f"{sender}: {body}" if sender else body


class FamilyBridge:
    """Keep the configured bridges and mirror new messages between their chats."""

    def __init__(self, hass: HomeAssistant, hub: Any) -> None:
        self.hass = hass
        self.hub = hub
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.bridges: dict[str, dict[str, Any]] = {}
        self._unsub: Callable[[], None] | None = None
        self._tasks: set[asyncio.Task[Any]] = set()
        # own sends, to ignore their echo: (module, chat_id) -> [(until, text, id)]
        self._echo: dict[tuple[str, str], deque[tuple[float, str, str]]] = {}
        self._seen: deque[tuple[str, str, str]] = deque(maxlen=SEEN_LIMIT)
        self._rate: dict[str, deque[float]] = {}
        self._labels: dict[str, str] = {}

    # ---- lifecycle --------------------------------------------------------

    async def async_load(self) -> None:
        """Read stored bridges."""
        data = await self._store.async_load() or {}
        self.bridges = {
            b["id"]: b
            for b in data.get("bridges", [])
            if isinstance(b, dict) and b.get("id")
        }

    @callback
    def async_start(self) -> None:
        """Listen for new messenger messages."""
        if self._unsub is None:
            self._unsub = async_dispatcher_connect(
                self.hass, SIGNAL_MESSENGER_EVENT, self._on_event
            )

    @callback
    def async_stop(self) -> None:
        """Stop listening and cancel mirrors in flight."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        for task in list(self._tasks):
            if not task.done():
                task.cancel()
        self._tasks.clear()

    async def _async_save(self) -> None:
        await self._store.async_save({"bridges": list(self.bridges.values())})

    # ---- card API ----------------------------------------------------------

    def as_list(self) -> list[dict[str, Any]]:
        """Bridges for the card."""
        return [dict(b) for b in self.bridges.values()]

    async def async_set(self, data: dict[str, Any], user_id: str | None) -> dict[str, Any]:
        """Create or update a bridge."""
        existing = self.bridges.get(str(data.get("id") or ""))
        bridge = clean_bridge({**data, "created_by": user_id}, existing)
        self.bridges[bridge["id"]] = bridge
        await self._async_save()
        return bridge

    async def async_delete(self, bridge_id: str) -> bool:
        """Remove a bridge."""
        if self.bridges.pop(bridge_id, None) is None:
            return False
        self._rate.pop(bridge_id, None)
        await self._async_save()
        return True

    async def async_send(self, bridge_id: str, text: str) -> int:
        """Send a message written in the card to every chat of the bridge."""
        bridge = self.bridges.get(bridge_id)
        if bridge is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="bridge_not_found"
            )
        text = text.strip()
        if not text:
            return 0
        sent = 0
        for member in bridge["members"]:
            if member.get("enabled", True) and await self._async_send_text(
                member, text
            ):
                sent += 1
        return sent

    # ---- mirroring ---------------------------------------------------------

    def _bridges_for(self, module: str, chat_id: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        key = _member_key(module, chat_id)
        found = []
        for bridge in self.bridges.values():
            for member in bridge["members"]:
                if _member_key(member["module"], member["chat_id"]) == key:
                    if member.get("enabled", True):
                        found.append((bridge, member))
                    break
        return found

    def _is_echo(self, module: str, chat_id: str, msg: dict[str, Any]) -> bool:
        queue = self._echo.get(_member_key(module, chat_id))
        if not queue:
            return False
        now = time.monotonic()
        while queue and queue[0][0] < now:
            queue.popleft()
        msg_id = str(msg.get("id") or "")
        text = str(msg.get("text") or "")
        for index, (_until, sent_text, sent_id) in enumerate(queue):
            if (msg_id and sent_id and msg_id == sent_id) or (text and text == sent_text):
                del queue[index]
                return True
        return False

    def _remember_echo(self, module: str, chat_id: str, text: str, result: Any) -> None:
        msg_id = ""
        if isinstance(result, dict):
            msg_id = str(result.get("id") or "")
        queue = self._echo.setdefault(_member_key(module, chat_id), deque(maxlen=50))
        queue.append((time.monotonic() + ECHO_TTL, text, msg_id))

    def _allowed(self, bridge_id: str) -> bool:
        now = time.monotonic()
        window = self._rate.setdefault(bridge_id, deque())
        while window and window[0] < now - 60:
            window.popleft()
        if len(window) >= MAX_PER_MINUTE:
            return False
        window.append(now)
        return True

    @callback
    def _on_event(self, event: dict[str, Any]) -> None:
        if event.get("type") != "message" or not self.bridges:
            return
        msg = event.get("message")
        if not isinstance(msg, dict):
            return
        module = str(msg.get("module") or event.get("module") or "")
        chat_id = str(msg.get("chat_id") or "")
        msg_id = str(msg.get("id") or "")
        if not module or not chat_id or not msg_id:
            return
        if (
            msg.get("deleted")
            or msg.get("ephemeral")
            or msg.get("view_once")
            or msg.get("group_event")
        ):
            return
        targets = self._bridges_for(module, chat_id)
        if not targets:
            return
        seen = (module, chat_id, msg_id)
        if seen in self._seen:
            return
        self._seen.append(seen)
        if self._is_echo(module, chat_id, msg):
            return
        for bridge, _member in targets:
            if not self._allowed(bridge["id"]):
                _LOGGER.warning(
                    "Family group %s paused: more than %s messages per minute",
                    bridge["name"],
                    MAX_PER_MINUTE,
                )
                continue
            task = self.hass.async_create_background_task(
                self._async_mirror(bridge, module, chat_id, msg),
                name="chatassistant_bridge_mirror",
            )
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def _async_mirror(
        self, bridge: dict[str, Any], module: str, chat_id: str, msg: dict[str, Any]
    ) -> None:
        sender = (
            bridge.get("self_name", "") if msg.get("out") else str(msg.get("sender") or "")
        )
        text = mirror_text(sender, str(msg.get("text") or ""), msg.get("reply"))
        kind = msg.get("media") if msg.get("media") in MEDIA_KINDS else None
        media: OutgoingMedia | None = None
        if kind and bridge.get("media", True):
            try:
                data, mime = await self.hub.async_get_media(module, chat_id, str(msg["id"]))
            except (MessengerError, HomeAssistantError, OSError, TimeoutError) as err:
                _LOGGER.debug("Family group: media of %s not available: %s", module, err)
            else:
                name = ((msg.get("file") or {}).get("name")) or f"{kind}.{_EXT[kind]}"
                media = OutgoingMedia(data=data, filename=name, mime=mime, kind=kind)
        if kind and media is None:
            label = await self._label(kind)
            text = f"{text} {label}".strip() if text else label
        if not text and media is None:
            return
        for member in bridge["members"]:
            if not member.get("enabled", True) or _member_key(
                member["module"], member["chat_id"]
            ) == _member_key(module, chat_id):
                continue
            if media is not None and await self._async_send_media(member, media, text):
                continue
            if media is not None:
                fallback = f"{text} {await self._label(kind or 'document')}".strip()
                await self._async_send_text(member, fallback)
            else:
                await self._async_send_text(member, text)

    async def _async_send_text(self, member: dict[str, Any], text: str) -> bool:
        try:
            target = self.hub.get(member["module"])
            self._remember_echo(member["module"], member["chat_id"], text, None)
            result = await target.async_send_text(member["chat_id"], text)
        except (MessengerError, HomeAssistantError, KeyError, OSError, TimeoutError) as err:
            _LOGGER.warning(
                "Family group: sending to %s failed: %s", member["module"], err
            )
            return False
        self._remember_echo(member["module"], member["chat_id"], text, result)
        return True

    async def _async_send_media(
        self, member: dict[str, Any], media: OutgoingMedia, caption: str
    ) -> bool:
        try:
            target = self.hub.get(member["module"])
            self._remember_echo(member["module"], member["chat_id"], caption, None)
            result = await target.async_send_media(member["chat_id"], media, caption)
        except (MessengerError, HomeAssistantError, KeyError, OSError, TimeoutError) as err:
            _LOGGER.debug(
                "Family group: %s cannot take %s: %s", member["module"], media.kind, err
            )
            return False
        self._remember_echo(member["module"], member["chat_id"], caption, result)
        return True

    async def _label(self, kind: str) -> str:
        if not self._labels:
            strings = await async_get_translations(
                self.hass, self.hass.config.language.split("-")[0], "common", [DOMAIN]
            )
            prefix = f"component.{DOMAIN}.common.bridge_media_"
            self._labels = {
                k.removeprefix(prefix): v for k, v in strings.items() if k.startswith(prefix)
            }
        return self._labels.get(kind, f"[{kind}]")
