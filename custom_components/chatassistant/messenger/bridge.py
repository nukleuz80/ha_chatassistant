"""Family group: mirror messages between chats of different messengers (#439).

A bridge links existing chats of the connected messenger modules (for example a
WhatsApp group, a Signal chat and a Telegram group). A new message in one chat is
copied to other consenting chats as ``Name: text``. Messages written in the card's
bridge tab go to active chats.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable, Coroutine
from copy import deepcopy
from datetime import datetime
import logging
import time
from typing import Any
import uuid

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from ..away_reply import MARKER
from ..const import DOMAIN, SIGNAL_MESSENGER_EVENT
from .base import (
    MessengerError,
    MessengerModule,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
)

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = f"{DOMAIN}.bridges"
STORAGE_VERSION = 2
DAY = 86400
INVITE_TTL = 7 * DAY
ANSWERS = {"ja", "yes", "ja bitte", "ok", "nein", "no"}
MODULE_NAMES = {
    "whatsapp": "WhatsApp",
    "telegram": "Telegram",
    "signal": "Signal",
    "discord": "Discord",
    "matrix": "Matrix",
}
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


def clean_bridge(
    data: dict[str, Any], existing: dict[str, Any] | None
) -> dict[str, Any]:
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


def _active(member: dict[str, Any]) -> bool:
    return member.get("state") == "active" and member.get("enabled", True)


def _now() -> float:
    return dt_util.utcnow().timestamp()


def _invite(member: dict[str, Any], now: float) -> None:
    member.update(
        state="invited",
        invite_expires_at=now + INVITE_TTL,
        invite_id=None,
        active_since=None,
    )


class BridgeStore(Store[dict[str, Any]]):
    """Require fresh consent for every legacy membership."""

    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict[str, Any]
    ) -> dict[str, Any]:
        if old_major_version == 1:
            for bridge in old_data.get("bridges", []):
                for member in bridge["members"]:
                    _invite(member, _now())
                    member["needs_invite"] = True
        return old_data


class FamilyBridge:
    """Keep the configured bridges and mirror new messages between their chats."""

    def __init__(self, hass: HomeAssistant, hub: Any) -> None:
        self.hass = hass
        self.hub = hub
        self._store: Store[dict[str, Any]] = BridgeStore(
            hass, STORAGE_VERSION, STORAGE_KEY
        )
        self._cancel_expiry: Callable[[], None] | None = None
        self.bridges: dict[str, dict[str, Any]] = {}
        self._unsub: Callable[[], None] | None = None
        self._tasks: set[asyncio.Task[Any]] = set()
        # own sends, to ignore their echo: (module, chat_id) -> [(until, text, id)]
        self._echo: dict[tuple[str, str], deque[tuple[float, str, str]]] = {}
        self._seen: deque[tuple[str, str, str]] = deque(maxlen=SEEN_LIMIT)
        self._rate: dict[str, deque[float]] = {}
        self._labels: dict[str, str] = {}
        self._language = ""
        self._edit_lock = asyncio.Lock()

    # ---- lifecycle --------------------------------------------------------

    async def async_load(self) -> None:
        """Read stored bridges."""
        data = await self._store.async_load() or {}
        self.bridges = {
            b["id"]: b
            for b in data.get("bridges", [])
            if isinstance(b, dict) and b.get("id")
        }

        expired = self._expire()
        for bridge in self.bridges.values():
            pending = [
                m
                for m in bridge["members"]
                if m.pop("needs_invite", False) and m["state"] == "invited"
            ]
            if pending:
                await self._send_invites(bridge, pending)
        if expired:
            await self._async_save()

    def _expire(self) -> bool:
        now = _now()
        changed = False
        for bridge in self.bridges.values():
            for member in bridge["members"]:
                if member["state"] == "invited" and member["invite_expires_at"] <= now:
                    member["state"] = "expired"
                    changed = True
        return changed

    @callback
    def _schedule_expiry(self) -> None:
        if self._cancel_expiry:
            self._cancel_expiry()
            self._cancel_expiry = None
        deadline = min(
            (
                m["invite_expires_at"]
                for b in self.bridges.values()
                for m in b["members"]
                if m["state"] == "invited"
            ),
            default=None,
        )
        if deadline and self._unsub:
            self._cancel_expiry = async_track_point_in_utc_time(
                self.hass, self._on_expiry, dt_util.utc_from_timestamp(deadline)
            )

    async def _on_expiry(self, now: datetime) -> None:
        self._cancel_expiry = None
        self._expire()
        await self._async_save()

    def _run(self, coro: Coroutine[Any, Any, None]) -> None:
        task = self.hass.async_create_background_task(coro, name="chatassistant_bridge")
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    @callback
    def async_start(self) -> None:
        """Listen for new messenger messages."""
        if self._unsub is None:
            self._unsub = async_dispatcher_connect(
                self.hass, SIGNAL_MESSENGER_EVENT, self._on_event
            )

        self._schedule_expiry()

    @callback
    def async_stop(self) -> None:
        """Stop listening and cancel mirrors in flight."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        self._schedule_expiry()
        for task in list(self._tasks):
            if not task.done():
                task.cancel()
        self._tasks.clear()

    async def _async_save(self) -> None:
        self._schedule_expiry()
        await self._store.async_save({"bridges": list(self.bridges.values())})

    # ---- card API ----------------------------------------------------------

    def as_list(self) -> list[dict[str, Any]]:
        """Bridges for the card."""
        if self._expire():
            self._run(self._async_save())
        return [self._public(b) for b in self.bridges.values()]

    @staticmethod
    def _public(bridge: dict[str, Any]) -> dict[str, Any]:
        result = deepcopy(bridge)
        result.pop("removed", None)
        for member in result["members"]:
            member.pop("invite_id", None)
        return result

    async def async_set(
        self, data: dict[str, Any], user_id: str | None
    ) -> dict[str, Any]:
        """Create or update a bridge."""
        # A concurrent edit must not replace members awaiting a delivery receipt.
        async with self._edit_lock:
            return await self._save_bridge(data, user_id)

    async def _save_bridge(
        self, data: dict[str, Any], user_id: str | None
    ) -> dict[str, Any]:
        existing = self.bridges.get(str(data.get("id") or ""))
        bridge = clean_bridge({**data, "created_by": user_id}, existing)
        previous = existing or {}
        old = {(m["module"], m["chat_id"]): m for m in previous.get("members", [])}
        requests = {
            (m["module"].strip(), m["chat_id"].strip())
            for m in data["members"]
            if m.get("reinvite")
        }
        now = _now()
        # Keep the cooldown across removal and re-addition.
        removed = {
            (m["module"], m["chat_id"]): m
            for m in previous.get("removed", [])
            if m["keep_until"] > now
        }
        pending = []
        for member in bridge["members"]:
            key = (member["module"], member["chat_id"])
            prior = old.pop(key, None)
            if prior:
                # Only clean_bridge fields come from the client.
                for field in (
                    "state",
                    "invite_id",
                    "invite_expires_at",
                    "active_since",
                    "reinvite_after",
                ):
                    if field in prior:
                        member[field] = prior[field]
                if member["state"] == "invited" and member["invite_expires_at"] <= now:
                    member["state"] = "expired"
                if key not in requests or member["state"] not in (
                    "declined",
                    "expired",
                    "left",
                ):
                    continue
            if prior or key in removed:
                if (prior or removed.pop(key)).get("reinvite_after", 0) > now:
                    raise ValueError("bridge_cooldown")
                member["reinvite_after"] = now + DAY
            _invite(member, now)
            pending.append(member)
        for key, m in old.items():
            removed[key] = {
                "module": key[0],
                "chat_id": key[1],
                "reinvite_after": m.get("reinvite_after", 0),
                "keep_until": now + DAY,
            }
        bridge["removed"] = list(removed.values())
        self.bridges[bridge["id"]] = bridge
        await self._async_save()
        if pending:
            await self._send_invites(bridge, pending)
        return self._public(bridge)

    async def _send_invites(
        self, bridge: dict[str, Any], pending: list[dict[str, Any]]
    ) -> None:
        labels = await self._translations()
        members = ", ".join(
            f"{m['title'] or labels['member']} "
            f"({MODULE_NAMES.get(m['module'], m['module'])})"
            for m in bridge["members"]
            if m["state"] in ("invited", "active")
        )
        text = labels["invite"].format(
            inviter=bridge.get("self_name") or labels["admin"],
            group=bridge["name"],
            members=members,
        )
        targets = self._hold_targets(pending)
        for member in pending:
            if self.bridges.get(bridge["id"]) is not bridge:
                break
            target = targets.get(member["module"])
            # A module swapped since the start (another account) sends nothing
            if (
                target is None
                or not self._unchanged(member, target)
                or not await self._async_send_text(
                    member, text, invitation=True, target=target
                )
            ):
                member["state"] = "expired"
        await self._async_save()

    async def async_delete(self, bridge_id: str) -> bool:
        """Remove a bridge."""
        if self.bridges.pop(bridge_id, None) is None:
            return False
        self._rate.pop(bridge_id, None)
        await self._async_save()
        return True

    async def async_send(self, bridge_id: str, text: str) -> int:
        """Send a message written in the card to active chats of the bridge."""
        bridge = self.bridges.get(bridge_id)
        if bridge is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="bridge_not_found"
            )
        text = text.strip()
        if not text:
            return 0
        sent = 0
        members = list(bridge["members"])
        targets = self._hold_targets(members)
        for member in members:
            if self.bridges.get(bridge_id) is not bridge:
                break
            target = targets.get(member["module"])
            if (
                target is not None
                and _active(member)
                and self._unchanged(member, target)
                and await self._async_send_text(member, text, target=target)
            ):
                sent += 1
        return sent

    # ---- mirroring ---------------------------------------------------------

    def _bridges_for(
        self, module: str, chat_id: str
    ) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        key = _member_key(module, chat_id)
        found = []
        for bridge in self.bridges.values():
            for member in bridge["members"]:
                if _member_key(member["module"], member["chat_id"]) == key:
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
            if (msg_id and sent_id and msg_id == sent_id) or (
                msg.get("out") and text and text == sent_text
            ):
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
            or msg.get("once_text")
            or (
                self.hub.once_texts is not None
                and self.hub.once_texts.is_once_text(msg)
            )
            or msg.get("auto")
            or str(msg.get("text") or "").lstrip().startswith(MARKER)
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
        if self._expire():
            self._run(self._async_save())
        command = str(msg.get("text") or "").strip().casefold()
        stamp = msg.get("ts")
        if isinstance(stamp, str):
            parsed = dt_util.parse_datetime(stamp)
            if parsed is None:
                return
            sent = parsed.timestamp()
        elif isinstance(stamp, (int, float)):
            sent = stamp / 1000 if stamp >= 1e12 else stamp
        else:
            sent = _now()
        if not msg.get("out") and not msg.get("media"):
            if command in {"stop", "stopp"}:
                for bridge, member in targets:
                    if member["state"] in ("invited", "active"):
                        self._transition(bridge, member, "left")
                return
            pending = [(b, m) for b, m in targets if m["state"] == "invited"]
            # Never grant consent to multiple bridges with one ambiguous reply.
            if pending and command in ANSWERS:
                quoted = str((msg.get("reply") or {}).get("id") or "")
                if quoted:
                    pending = [
                        (b, m) for b, m in pending if m.get("invite_id") == quoted
                    ]
                if len(pending) == 1:
                    bridge, member = pending[0]
                    if member.get("invite_id") is not None and sent >= int(
                        member["invite_expires_at"] - INVITE_TTL
                    ):
                        self._transition(
                            bridge,
                            member,
                            "declined" if command in {"nein", "no"} else "active",
                        )
                return
        for bridge, member in targets:
            if not _active(member) or sent < member["active_since"]:
                continue
            recipients = [
                m for m in bridge["members"] if m is not member and _active(m)
            ]
            if not recipients:
                continue
            if not self._allowed(bridge["id"]):
                _LOGGER.warning(
                    "Family group paused: more than %s messages per minute",
                    MAX_PER_MINUTE,
                )
                continue
            self._run(self._async_mirror(bridge, member, recipients, msg))

    def _transition(
        self, bridge: dict[str, Any], member: dict[str, Any], state: str
    ) -> None:
        was_active = member["state"] == "active"
        member["state"] = state
        member["active_since"] = _now() if state == "active" else None
        others = [m for m in bridge["members"] if m is not member and _active(m)]
        self._run(
            self._announce(
                bridge, member, state, others if was_active or state == "active" else []
            )
        )

    async def _announce(
        self,
        bridge: dict[str, Any],
        member: dict[str, Any],
        state: str,
        others: list[dict[str, Any]],
    ) -> None:
        await self._async_save()
        if state == "declined":
            return
        labels = await self._translations()
        if state == "left":
            await self._async_send_text(
                member, labels["confirmation"].format(group=bridge["name"])
            )
        text = labels["joined" if state == "active" else "left"].format(
            name=member["title"] or MODULE_NAMES.get(member["module"], member["module"])
        )
        targets = self._hold_targets(others)
        for other in others:
            target = targets.get(other["module"])
            if (
                self.bridges.get(bridge["id"]) is bridge
                and _active(other)
                and target is not None
                and self._unchanged(other, target)
            ):
                await self._async_send_text(other, text, target=target)

    async def _async_mirror(
        self,
        bridge: dict[str, Any],
        source: dict[str, Any],
        recipients: list[dict[str, Any]],
        msg: dict[str, Any],
    ) -> None:
        module, chat_id = source["module"], source["chat_id"]
        # Each forwarding keeps to the instances it started with: an account
        # swapped meanwhile gets nothing of it, not even a text instead
        targets = {m["module"]: self.hub.modules.get(m["module"]) for m in recipients}
        sender = (
            bridge.get("self_name", "")
            if msg.get("out")
            else str(msg.get("sender") or "")
        )
        text = mirror_text(sender, str(msg.get("text") or ""), msg.get("reply"))
        kind = msg.get("media") if msg.get("media") in MEDIA_KINDS else None
        media: OutgoingMedia | None = None
        if kind and bridge.get("media", True):
            try:
                data, mime = await self.hub.async_get_media(
                    module, chat_id, str(msg["id"])
                )
            except (MessengerError, HomeAssistantError, OSError, TimeoutError) as err:
                _LOGGER.debug(
                    "Family group: media of %s not available: %s",
                    module,
                    type(err).__name__,
                )
            else:
                name = ((msg.get("file") or {}).get("name")) or f"{kind}.{_EXT[kind]}"
                media = OutgoingMedia(data=data, filename=name, mime=mime, kind=kind)
        if kind and media is None:
            label = await self._label(kind)
            text = f"{text} {label}".strip() if text else label
        if not text and media is None:
            return
        for member in recipients:
            if self.bridges.get(bridge["id"]) is not bridge or not _active(source):
                return
            target = targets.get(member["module"])
            if (
                target is None
                or not _active(member)
                or not self._unchanged(member, target)
            ):
                continue
            if media is not None and await self._async_send_media(
                member, media, text, target
            ):
                continue
            if media is not None:
                fallback = f"{text} {await self._label(kind or 'document')}".strip()
                if (
                    self.bridges.get(bridge["id"]) is bridge
                    and _active(source)
                    and _active(member)
                    and self._unchanged(member, target)
                ):
                    await self._async_send_text(member, fallback, target=target)
            else:
                await self._async_send_text(member, text, target=target)

    def _hold_targets(
        self, members: list[dict[str, Any]]
    ) -> dict[str, MessengerModule]:
        """The modules of *members* now, before the first send can swap one."""
        targets: dict[str, MessengerModule] = {}
        for member in members:
            module = self.hub.modules.get(member["module"])
            if module is not None:
                targets[member["module"]] = module
        return targets

    def _unchanged(self, member: dict[str, Any], target: MessengerModule) -> bool:
        """Whether *target* is still the module of *member* (not swapped)."""
        return self.hub.modules.get(member["module"]) is target

    async def _async_send_text(
        self,
        member: dict[str, Any],
        text: str,
        *,
        invitation: bool = False,
        target: MessengerModule | None = None,
    ) -> bool:
        try:
            if target is None:
                target = self.hub.get(member["module"])
            self._remember_echo(member["module"], member["chat_id"], text, None)
            result = await target.async_send_text(member["chat_id"], text)
        except (
            MessengerError,
            HomeAssistantError,
            KeyError,
            OSError,
            TimeoutError,
        ) as err:
            _LOGGER.warning(
                "Family group: sending to %s failed: %s",
                member["module"],
                type(err).__name__,
            )
            return False
        if invitation:
            member["invite_id"] = str((result or {}).get("id") or "")
        self._remember_echo(member["module"], member["chat_id"], text, result)
        return True

    async def _async_send_media(
        self,
        member: dict[str, Any],
        media: OutgoingMedia,
        caption: str,
        target: MessengerModule,
    ) -> bool:
        try:
            self._remember_echo(member["module"], member["chat_id"], caption, None)
            result = await target.async_send_media(member["chat_id"], media, caption)
        except MessengerSendUnconfirmedError as err:
            # The media may have arrived; a text copy could show it twice
            _LOGGER.warning(
                "Family group: %s did not confirm the %s: %s",
                member["module"],
                media.kind,
                type(err).__name__,
            )
            return True
        except (
            MessengerError,
            HomeAssistantError,
            KeyError,
            OSError,
            TimeoutError,
        ) as err:
            _LOGGER.debug(
                "Family group: %s cannot take %s: %s",
                member["module"],
                media.kind,
                type(err).__name__,
            )
            return False
        self._remember_echo(member["module"], member["chat_id"], caption, result)
        return True

    async def _translations(self) -> dict[str, str]:
        if not self._labels or self._language != self.hass.config.language:
            self._language = self.hass.config.language
            strings = await async_get_translations(
                self.hass, self.hass.config.language.split("-")[0], "common", [DOMAIN]
            )
            prefix = f"component.{DOMAIN}.common.bridge_"
            self._labels = {
                k.removeprefix(prefix): v
                for k, v in strings.items()
                if k.startswith(prefix)
            }
        return self._labels

    async def _label(self, kind: str) -> str:
        return (await self._translations()).get(f"media_{kind}", f"[{kind}]")
