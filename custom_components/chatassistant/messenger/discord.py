"""Discord through a bot of your own (v2.19.0).

Works without extra libraries: the Gateway websocket delivers new messages,
the REST API reads history, sends text and files and opens direct messages.
The bot sees the text channels of the servers it was invited to and direct
messages to it. Discord has no read state for bots, so unread counts are kept
here; search scans the recent messages because bots cannot use Discord search.
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import UTC, datetime
import json
import logging
import random
import re
import time
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, urlparse

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from ..const import (
    DISCORD_SESSION_STORE_KEY,
    DISCORD_SESSION_STORE_VERSION,
    MESSENGER_MEDIA_MAX_BYTES,
)
from ..error_text import async_error_text
from ..texts import home_text
from . import check_action_allowed
from .base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_STARTING,
    STATUS_STOPPED,
    STATUS_UNAUTHORIZED,
    ContactCard,
    MessageDeleteNotAllowed,
    MessageEditNotAllowed,
    MessageForwardNotAllowed,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    MessengerPresence,
    MessengerSendUnconfirmedError,
    OutgoingMedia,
    PollVoteNotAllowedError,
    ReactionState,
    animation_kind,
    location_dict,
    map_url_coords,
    mention_entry,
    messenger_action_error,
    poll_dict,
    reaction_emoji,
    single_message_media,
    text_matches,
)

if TYPE_CHECKING:
    from . import MessengerHub

_LOGGER = logging.getLogger(__name__)

KEY = "discord"
API = "https://discord.com/api/v10"
# Guilds, messages, reactions, typing and message content
INTENTS = 1 | 512 | 1024 | 2048 | 4096 | 8192 | 16384 | 32768
PRESENCE_INTENT = 1 << 8
DISCORD_EPOCH = 1420070400000
MAX_TEXT = 2000
UPLOAD_MAX = 10 * 1024 * 1024
SEARCH_SCAN = 1000
MESSAGE_CACHE = 2000
CDN_HOSTS = ("cdn.discordapp.com", "media.discordapp.net")
SNOWFLAKE_RE = re.compile(r"^\d{15,22}$")
TEXT_CHANNEL_TYPES = (0, 5)  # text, announcement
DM_TYPES = (1, 3)  # direct message, group DM
FLAG_VOICE_MESSAGE = 1 << 13
# Close codes after which reconnecting cannot help
FATAL_CLOSE = {4004: "token_invalid", 4010: "shard", 4011: "shard", 4012: "version", 4013: "intents", 4014: "intents_disallowed"}
_MEDIA_LABELS = {"photo": "📷", "voice": "🎤", "video": "🎬", "audio": "🎵", "document": "📎", "sticker": "🙂"}


class DiscordApiError(MessengerError):
    """An error answer of the Discord API."""

    def __init__(self, status: int, code: int, message: str) -> None:
        """Keep the HTTP status and the Discord error code."""
        super().__init__(message)
        self.status = status
        self.code = code


def snowflake_time(snowflake: Any) -> int:
    """Milliseconds since 1970 encoded in a Discord id."""
    try:
        return (int(snowflake) >> 22) + DISCORD_EPOCH
    except (TypeError, ValueError):
        return 0


def _iso_ms(ms: int) -> str | None:
    if not ms:
        return None
    return datetime.fromtimestamp(ms / 1000, UTC).isoformat()


def split_text(text: str, size: int = MAX_TEXT) -> list[str]:
    """Split a long text at line breaks or spaces into Discord-sized parts."""
    parts: list[str] = []
    rest = text
    while len(rest) > size:
        cut = rest.rfind("\n", 0, size)
        if cut < size // 2:
            cut = rest.rfind(" ", 0, size)
        if cut < size // 2:
            cut = size
        parts.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    if rest or not parts:
        parts.append(rest)
    return parts


def _media_kind(message: dict[str, Any]) -> str | None:
    attachments = message.get("attachments") or []
    if attachments and isinstance(attachments[0], dict):
        mime = str(attachments[0].get("content_type") or "")
        if mime.startswith("image/"):
            return "photo"
        if mime.startswith("video/"):
            return "video"
        if mime.startswith("audio/"):
            return "voice" if int(message.get("flags") or 0) & FLAG_VOICE_MESSAGE else "audio"
        return "document"
    if message.get("sticker_items"):
        return "sticker"
    return None


def _is_forwarded(message: dict[str, Any]) -> bool:
    reference = message.get("message_reference")
    return isinstance(reference, dict) and reference.get("type") == 1


def _message_content(message: dict[str, Any]) -> dict[str, Any]:
    """Use a forward's snapshot for its body and attachment."""
    snapshots = message.get("message_snapshots")
    if _is_forwarded(message) and isinstance(snapshots, list) and snapshots:
        snapshot = snapshots[0]
        body = snapshot.get("message") if isinstance(snapshot, dict) else None
        if isinstance(body, dict):
            return body
    return message


def _display_name(message: dict[str, Any]) -> str:
    member = message.get("member")
    if not isinstance(member, dict):
        member = {}
    author = message.get("author")
    if not isinstance(author, dict):
        author = {}
    return str(member.get("nick") or author.get("global_name") or author.get("username") or "?")


def _text_of(message: dict[str, Any]) -> str:
    text = str(message.get("content") or "")
    if text:
        return text
    for embed in message.get("embeds") or []:
        if isinstance(embed, dict) and (embed.get("title") or embed.get("description")):
            return " – ".join(str(embed[k]) for k in ("title", "description") if embed.get(k))
    stickers = message.get("sticker_items") or []
    if stickers and isinstance(stickers[0], dict):
        return str(stickers[0].get("name") or "")
    return ""


def _store(hass: HomeAssistant) -> Store[dict[str, Any]]:
    return Store(hass, DISCORD_SESSION_STORE_VERSION, DISCORD_SESSION_STORE_KEY, private=True)


async def async_load_session(hass: HomeAssistant) -> dict[str, Any] | None:
    """Return the stored bot login or None."""
    data = await _store(hass).async_load()
    if isinstance(data, dict) and data.get("token"):
        return data
    return None


async def async_save_session(hass: HomeAssistant, session: dict[str, Any]) -> None:
    """Store the bot token outside the config entry."""
    await _store(hass).async_save(session)


async def async_remove_session(hass: HomeAssistant) -> None:
    """Forget the bot token (bots cannot log out; reset it in the portal)."""
    await _store(hass).async_remove()


class DiscordClient:
    """Small REST client with bot authentication and rate-limit retry."""

    def __init__(self, hass: HomeAssistant, token: str) -> None:
        """Initialize the client."""
        self.hass = hass
        self.token = token

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        data: aiohttp.FormData | None = None,
        timeout: float = 30,
    ) -> Any:
        """Call the API and return JSON (None for 204)."""
        headers = {"Authorization": f"Bot {self.token}"}
        session = async_get_clientsession(self.hass)
        sending = method == "POST" and path.endswith("/messages")
        for attempt in range(2):
            check_action_allowed()
            try:
                async with session.request(
                    method,
                    f"{API}{path}",
                    headers=headers,
                    params=params,
                    json=json_body,
                    data=data,
                    timeout=aiohttp.ClientTimeout(total=timeout),
                ) as resp:
                    if resp.status == 429 and attempt == 0:
                        try:
                            wait = float((await resp.json(content_type=None)).get("retry_after", 1))
                        except (ValueError, AttributeError):
                            wait = 1.0
                        await asyncio.sleep(min(max(wait, 0.1), 10))
                        continue
                    if sending and resp.status in (502, 504):
                        raise MessengerSendUnconfirmedError()
                    if resp.status >= 400:
                        try:
                            err = await resp.json(content_type=None)
                        except ValueError:
                            err = {}
                        err = err if isinstance(err, dict) else {}
                        raise DiscordApiError(
                            resp.status,
                            int(err.get("code") or 0),
                            str(err.get("message") or f"HTTP {resp.status}"),
                        )
                    if resp.status == 204:
                        return None
                    return await resp.json(content_type=None)
            except (
                aiohttp.ClientConnectorError,
                aiohttp.ConnectionTimeoutError,
            ) as err:
                raise MessengerError("Discord not reachable") from err
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                if sending:
                    raise MessengerSendUnconfirmedError() from err
                raise MessengerError("Discord not reachable") from err
        raise DiscordApiError(429, 0, "Rate limited")


async def async_check_token(hass: HomeAssistant, token: str) -> dict[str, Any]:
    """Check a bot token; return the session to store."""
    me = await DiscordClient(hass, token).request("GET", "/users/@me", timeout=15)
    if not isinstance(me, dict) or not me.get("bot"):
        raise DiscordApiError(401, 0, "Not a bot token")
    return {"token": token, "bot_id": str(me.get("id") or ""), "bot_name": str(me.get("username") or "")}


@dataclass
class _Channel:
    """A text channel or a direct message the bot can see."""

    name: str
    kind: str  # channel, group or user
    guild: str = ""
    last_id: int = 0
    unread: int = 0
    last: dict[str, Any] | None = None
    recipients: list[str] = field(default_factory=list)
    peer_id: str = ""


class DiscordModule(MessengerModule):
    """A Discord bot shown like a chat app."""

    key = KEY
    name = "Discord"
    # Discord sends the card's recordings as audio attachments.
    capabilities = frozenset(
        {"any_reaction", "contact_send",
         "delete_for_all", "edit", "forward", "media_send", "mentions",
         "presence", "reactions", "typing", "voice_send"}
    )

    def __init__(self, hass: HomeAssistant, hub: MessengerHub, session: dict[str, Any]) -> None:
        """Initialize the module."""
        super().__init__()
        self.hass = hass
        self._hub = hub
        self._client = DiscordClient(hass, str(session["token"]))
        self.bot_id = str(session.get("bot_id") or "")
        self.account_ids = (self.bot_id,)
        self._channels: dict[str, _Channel] = {}
        self._dm_channels: dict[str, str] = {}
        self._dm_store: Store[list[dict[str, Any]]] | None = None
        self._guilds: dict[str, str] = {}
        self._messages: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._task: asyncio.Task[None] | None = None
        self._stopping = False
        self._seq: int | None = None
        self._session_id: str | None = None
        self._resume_url: str | None = None
        self._acked = True
        self._presence_intent = True
        self._presences: OrderedDict[str, dict[str, MessengerPresence]] = OrderedDict()

    @property
    def can_new_chat(self) -> bool:
        """Direct messages can be opened with a user id."""
        return True

    # ------------------------------------------------------------- gateway

    async def async_start(self) -> None:
        """Start the gateway loop; it connects and keeps reconnecting."""
        self.status = STATUS_STARTING
        self._stopping = False
        self._task = self.hass.async_create_background_task(self._run(), name="chatassistant_discord_gateway")

    async def async_stop(self) -> None:
        """Close the gateway connection."""
        self._stopping = True
        self.status = STATUS_STOPPED
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        if self._dm_store is not None:
            await self._dm_store.async_save(self._dm_snapshot())
            self._dm_store = None

    def _dm_snapshot(self) -> list[dict[str, Any]]:
        """Keep just enough metadata for the list, never message bodies."""
        return [
            {
                "id": cid,
                "type": 1,
                "name": channel.name,
                "recipients": [{"id": channel.peer_id, "username": channel.name}],
                "last_message_id": str(channel.last_id),
            }
            for cid, channel in self._channels.items()
            if channel.kind == "user" and SNOWFLAKE_RE.fullmatch(cid)
        ]

    async def _restore_dms(self, bot_id: str) -> None:
        """Bot READY does not include DMs. Scope saved channels to its user ID."""
        if self._dm_store is not None or not SNOWFLAKE_RE.fullmatch(bot_id):
            return
        store = Store[list[dict[str, Any]]](
            self.hass, 1, f"chatassistant.discord_dms.{bot_id}", private=True
        )
        for channel in await store.async_load() or []:
            if (
                isinstance(channel, dict)
                and channel.get("type") == 1
                and SNOWFLAKE_RE.fullmatch(str(channel.get("id")))
            ):
                self._add_channel(channel)
        self._dm_store = store

    def _save_dms(self) -> None:
        if self._dm_store is not None:
            self._dm_store.async_delay_save(self._dm_snapshot, 5)

    def _set_status(self, status: str, error: str | None = None) -> None:
        if status == self.status and error == self.error:
            return
        self.status = status
        self.error = error
        self._hub.emit({"type": "status", **self.as_dict()})

    async def _run(self) -> None:
        backoff = 2
        while not self._stopping:
            try:
                url = self._resume_url
                if not url:
                    info = await self._client.request("GET", "/gateway/bot", timeout=15)
                    url = str((info or {}).get("url") or "wss://gateway.discord.gg")
                session = async_get_clientsession(self.hass)
                async with session.ws_connect(
                    f"{url}/?v=10&encoding=json", max_msg_size=32 * 1024 * 1024, timeout=aiohttp.ClientWSTimeout(ws_close=10)
                ) as ws:
                    fatal = await self._session(ws)
                if fatal:
                    if fatal == "intents_disallowed":
                        fatal = await async_error_text(
                            self.hass, messenger_action_error("discord_message_content")
                        )
                    if fatal == "token_invalid":
                        self._set_status(STATUS_UNAUTHORIZED, fatal)
                    else:
                        self._set_status(STATUS_ERROR, fatal)
                    return
                backoff = 2
            except asyncio.CancelledError:
                raise
            except DiscordApiError as err:
                if err.status == 401:
                    self._set_status(STATUS_UNAUTHORIZED, "token_invalid")
                    return
                self._set_status(STATUS_ERROR, str(err))
            except (MessengerError, aiohttp.ClientError, TimeoutError, ValueError) as err:
                _LOGGER.debug("Discord gateway failed: %s", err)
                if self.status == STATUS_CONNECTED:
                    self._set_status(STATUS_STARTING)
            if self._stopping:
                break
            await asyncio.sleep(backoff + random.random())
            backoff = min(backoff * 2, 60)

    async def _session(self, ws: Any) -> str | None:
        """One gateway connection; returns a fatal error code or None to reconnect."""
        heartbeat: asyncio.Task[None] | None = None
        try:
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    if msg.type in (aiohttp.WSMsgType.ERROR, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSE):
                        break
                    continue
                try:
                    payload = json.loads(msg.data)
                except ValueError:
                    continue
                op = payload.get("op")
                if payload.get("s") is not None:
                    self._seq = payload["s"]
                if op == 10:
                    interval = float((payload.get("d") or {}).get("heartbeat_interval", 41250)) / 1000
                    self._acked = True
                    heartbeat = self.hass.async_create_background_task(
                        self._heartbeat(ws, interval), name="chatassistant_discord_heartbeat"
                    )
                    await ws.send_json(self._hello_answer())
                elif op == 11:
                    self._acked = True
                elif op == 1:
                    await ws.send_json({"op": 1, "d": self._seq})
                elif op == 7:
                    break  # Discord asks for a reconnect; resume
                elif op == 9:
                    if not payload.get("d"):
                        self._session_id = None
                        self._resume_url = None
                        self._seq = None
                    await asyncio.sleep(1 + random.random() * 4)
                    break
                elif op == 0:
                    kind = str(payload.get("t") or "")
                    data = payload.get("d") or {}
                    if kind == "READY":
                        await self._restore_dms(str((data.get("user") or {}).get("id")))
                    self._dispatch(kind, data)
        finally:
            if heartbeat is not None:
                heartbeat.cancel()
        code = getattr(ws, "close_code", None)
        if code == 4014 and self._presence_intent:
            # Bots without the privileged presence intent still receive typing.
            self._presence_intent = False
            self._session_id = self._resume_url = self._seq = None
            return None
        if code in FATAL_CLOSE:
            return FATAL_CLOSE[code]
        if code in (4007, 4009):  # bad sequence or session timed out
            self._session_id = None
            self._resume_url = None
        return None

    def _hello_answer(self) -> dict[str, Any]:
        if self._session_id and self._seq is not None:
            return {"op": 6, "d": {"token": self._client.token, "session_id": self._session_id, "seq": self._seq}}
        return {
            "op": 2,
            "d": {
                "token": self._client.token,
                "intents": INTENTS | (PRESENCE_INTENT if self._presence_intent else 0),
                "properties": {"os": "linux", "browser": "ChatAssistant", "device": "ChatAssistant"},
            },
        }

    async def _heartbeat(self, ws: Any, interval: float) -> None:
        await asyncio.sleep(interval * random.random())
        while not ws.closed:
            if not self._acked:
                # No answer to the last beat: the connection is dead, resume
                await ws.close(code=4000)
                return
            self._acked = False
            await ws.send_json({"op": 1, "d": self._seq})
            await asyncio.sleep(interval)

    # ------------------------------------------------------------ dispatch

    def _dispatch(self, kind: str, data: dict[str, Any]) -> None:
        if kind == "READY":
            for user_id in self._presences:
                self._emit_presence(user_id, None)
            self._presences.clear()
            self._session_id = data.get("session_id")
            resume = data.get("resume_gateway_url")
            self._resume_url = str(resume).rstrip("/") if resume else None
            user = data.get("user") or {}
            self.bot_id = str(user.get("id") or self.bot_id)
            self.account_ids = (self.bot_id,)
            self._set_status(STATUS_CONNECTED)
        elif kind == "RESUMED":
            self._set_status(STATUS_CONNECTED)
        elif kind == "GUILD_CREATE":
            gid = str(data.get("id") or "")
            self._guilds[gid] = str(data.get("name") or "Server")
            for channel in data.get("channels") or []:
                self._add_channel({**channel, "guild_id": gid})
            for presence in data.get("presences") or []:
                self._on_presence(presence, gid)
            self._chats_changed()
        elif kind == "GUILD_DELETE":
            gid = str(data.get("id") or "")
            self._guilds.pop(gid, None)
            for cid in [c for c, ch in self._channels.items() if ch.guild == gid]:
                self._channels.pop(cid, None)
            for user, sources in list(self._presences.items()):
                if sources.pop(gid, None) is not None:
                    if not sources:
                        del self._presences[user]
                    self._emit_presence(user, next(reversed(sources.values()), None))
            self._chats_changed()
        elif kind in ("CHANNEL_CREATE", "CHANNEL_UPDATE"):
            self._add_channel(data)
        elif kind == "CHANNEL_DELETE":
            channel = self._channels.pop(str(data.get("id") or ""), None)
            if channel and channel.kind == "user":
                self._dm_channels.pop(channel.peer_id, None)
                self._save_dms()
        elif kind == "MESSAGE_CREATE":
            self._on_message(data)
        elif kind == "MESSAGE_UPDATE":
            self._on_edit(data)
        elif kind in ("MESSAGE_DELETE", "MESSAGE_DELETE_BULK"):
            chat_id = str(data.get("channel_id") or "")
            ids = (
                [data.get("id")] if kind == "MESSAGE_DELETE" else data.get("ids") or []
            )
            if SNOWFLAKE_RE.fullmatch(chat_id):
                for message_id in ids:
                    if SNOWFLAKE_RE.fullmatch(str(message_id)):
                        self._on_delete(chat_id, str(message_id))
        elif kind == "TYPING_START":
            chat_id = str(data.get("channel_id") or "")
            actor = str(data.get("user_id") or "")
            stamp = data.get("timestamp")
            if (
                chat_id in self._channels and actor and actor != self.bot_id
                and (not isinstance(stamp, int) or stamp > time.time() - 10)
            ):
                self._hub.emit_typing(KEY, chat_id, {actor: True}, timeout=10)
        elif kind == "PRESENCE_UPDATE":
            self._on_presence(data, str(data.get("guild_id") or ""))
        elif kind in (
            "MESSAGE_REACTION_ADD", "MESSAGE_REACTION_REMOVE",
            "MESSAGE_REACTION_REMOVE_ALL", "MESSAGE_REACTION_REMOVE_EMOJI",
        ):
            chat_id = str(data.get("channel_id") or "")
            message_id = str(data.get("message_id") or "")
            if chat_id in self._channels and SNOWFLAKE_RE.fullmatch(message_id):
                self._hub.emit_reactions(KEY, chat_id, message_id)

    def _on_presence(self, data: dict[str, Any], guild: str) -> None:
        user = str((data.get("user") or {}).get("id") or "")
        status = data.get("status")
        if (
            not user or user == self.bot_id
            or status not in ("online", "idle", "dnd", "offline")
        ):
            return
        presence = MessengerPresence(status != "offline")
        sources = self._presences.setdefault(user, {})
        sources.pop(guild, None)
        sources[guild] = presence
        self._presences.move_to_end(user)
        if len(self._presences) > MESSAGE_CACHE:
            self._presences.popitem(last=False)
        self._emit_presence(user, presence)

    def _emit_presence(self, user: str, presence: MessengerPresence | None) -> None:
        if chat_id := self._dm_channels.get(user):
            self._hub.emit_presence(KEY, chat_id, presence)

    def _chats_changed(self) -> None:
        """A server came or went: the card reloads its chat list."""
        if self.status == STATUS_CONNECTED:
            self._hub.emit({"type": "status", **self.as_dict()})

    def _add_channel(self, channel: dict[str, Any]) -> _Channel | None:
        cid = str(channel.get("id") or "")
        ctype = channel.get("type")
        if not cid:
            return None
        existing = self._channels.get(cid)
        if ctype in TEXT_CHANNEL_TYPES:
            gid = str(channel.get("guild_id") or (existing.guild if existing else ""))
            name = f"#{channel.get('name') or 'kanal'}"
            entry = existing or _Channel(name=name, kind="channel", guild=gid)
            entry.name, entry.guild = name, gid
        elif ctype in DM_TYPES:
            recipients = [
                r for r in channel.get("recipients") or [] if isinstance(r, dict)
            ]
            people = [
                str(r.get("global_name") or r.get("username") or "?")
                for r in recipients
            ]
            name = str(channel.get("name") or ", ".join(people) or "Direktnachricht")
            entry = existing or _Channel(name=name, kind="user" if ctype == 1 else "group")
            entry.name = name
            entry.recipients = people
            if ctype == 1 and len(recipients) == 1:
                peer = str(recipients[0].get("id") or "")
                if peer and peer != self.bot_id:
                    self._dm_channels.pop(entry.peer_id, None)
                    entry.peer_id = peer
                    self._dm_channels[peer] = cid
        else:
            return None
        last = channel.get("last_message_id")
        if last and SNOWFLAKE_RE.match(str(last)):
            entry.last_id = max(entry.last_id, int(last))
        self._channels[cid] = entry
        if entry.kind == "user":
            self._save_dms()
        return entry

    def _on_message(self, data: dict[str, Any]) -> None:
        cid = str(data.get("channel_id") or "")
        if self._hub.is_deleted(KEY, cid, str(data.get("id") or "")):
            return
        channel = self._channels.get(cid)
        if channel is None:
            if data.get("guild_id"):
                return  # thread or a channel we do not show
            author = data.get("author") or {}
            channel = _Channel(
                name=_display_name(data), kind="user",
                recipients=[str(author.get("username") or "")],
            )
            peer = str(author.get("id") or "")
            if peer and peer != self.bot_id:
                channel.peer_id = peer
                self._dm_channels[peer] = cid
            self._channels[cid] = channel
        self._remember(data)
        message = self._message(data, cid)
        channel.last_id = max(channel.last_id, message.sort)
        channel.last = data
        if channel.kind == "user":
            self._save_dms()
        if not message.out:
            channel.unread += 1
        self._hub.emit(
            {
                "type": "message",
                "module": KEY,
                "chat": self._chat_dict(cid, channel),
                "message": {
                    **message.to_dict(),
                    "sender_bot": bool((data.get("author") or {}).get("bot")),
                },
            }
        )

    def _on_edit(self, data: dict[str, Any]) -> None:
        cid = str(data.get("channel_id") or "")
        mid = str(data.get("id") or "")
        stamp = data.get("edited_timestamp")
        if (
            cid not in self._channels or not mid or not stamp or "content" not in data
            or self._hub.is_deleted(KEY, cid, mid)
        ):
            return
        previous = self._messages.get(mid, {})
        if (
            previous.get("edited_timestamp") == stamp
            and previous.get("content") == data["content"]
        ):
            return
        edited = self._remember({**previous, **data})
        if edited.get("edited_timestamp") != stamp:
            return
        channel = self._channels[cid]
        if str(channel.last_id) == mid:
            channel.last = edited
        self._hub.emit_edit(KEY, cid, mid, self._message(edited, cid).text, stamp)

    def _on_delete(
        self, chat_id: str, message_id: str, original: dict[str, Any] | None = None
    ) -> None:
        cached = self._messages.pop(message_id, None)
        original = original or cached
        channel = self._channels.get(chat_id)
        if channel and str((channel.last or {}).get("id")) == message_id:
            original = original or channel.last
            channel.last = None
        snapshot = self._message(original, chat_id).to_dict() if original else None
        self._hub.emit_deleted(KEY, chat_id, message_id, snapshot)

    def _remember(self, message: dict[str, Any]) -> dict[str, Any]:
        mid = str(message.get("id") or "")
        cid = str(message.get("channel_id") or "")
        if not mid or self._hub.is_deleted(KEY, cid, mid):
            return message
        old = self._messages.get(mid, {})
        edited = old.get("edited_timestamp")
        if edited and edited > (message.get("edited_timestamp") or ""):
            message = {**message, "content": old["content"], "edited_timestamp": edited}
        self._messages[mid] = message
        self._messages.move_to_end(mid)
        while len(self._messages) > MESSAGE_CACHE:
            self._messages.popitem(last=False)
        return message

    # ------------------------------------------------------------- dicts

    def _preview(self, message: dict[str, Any] | None) -> str:
        if not message:
            return ""
        message = _message_content(message)
        kind = _media_kind(message)
        text = _text_of(message)
        if kind:
            return f"{_MEDIA_LABELS.get(kind, '📎')} {text}".strip()
        return text

    def _chat_dict(self, cid: str, channel: _Channel) -> dict[str, Any]:
        guild = self._guilds.get(channel.guild, "")
        last = channel.last
        sources = self._presences.get(channel.peer_id)
        presence = next(reversed(sources.values())).to_dict() if sources else None
        return {
            "module": KEY,
            "id": cid,
            "name": f"{channel.name} · {guild}" if guild else channel.name,
            "unread": channel.unread,
            "last_text": self._preview(last),
            "last_out": bool(last and str((last.get("author") or {}).get("id")) == self.bot_id),
            "last_ts": _iso_ms(snowflake_time(channel.last_id)) if channel.last_id else None,
            "last_message_id": str(channel.last_id) if channel.last_id else None,
            # Existing cards treat "channel" as read-only. Server text channels
            # remain writable groups, with a separate automatic-reply exclusion.
            "kind": "group" if channel.kind == "channel" else channel.kind,
            **({"server_channel": True} if channel.kind == "channel" else {}),
            "pinned": False,
            "muted": False,
            **({"presence": presence} if presence is not None else {}),
        }

    def _message(self, message: dict[str, Any], cid: str) -> MessengerMessage:
        mid = str(message.get("id") or "0")
        author = message.get("author") or {}
        out = str(author.get("id") or "") == self.bot_id
        content = _message_content(message)
        kind = _media_kind(content)
        first_attachment = next(iter(content.get("attachments") or ()), None)
        att = first_attachment if isinstance(first_attachment, dict) else {}
        mime = str(att.get("content_type") or "")
        file_info = None
        if kind not in (None, "photo", "sticker"):
            file_info = {
                "name": str(att.get("filename") or ""),
                "size": int(att.get("size") or 0),
                "mime": mime,
            }
        reply = None
        ref = message.get("referenced_message")
        if isinstance(ref, dict):
            reply = {"id": str(ref.get("id") or ""), "text": self._preview(ref), "sender": _display_name(ref)}
        sort = int(mid) if mid.isdigit() else 0
        if kind == "sticker":
            text = f"🙂 {_text_of(content)}".strip()
        elif kind:
            text = str(content.get("content") or "")
        else:
            text = _text_of(content)
        coords = map_url_coords(text)
        raw_mentions = message.get("mentions") or []
        mentions = [
            mention_entry(
                u.get("id"),
                u.get("global_name") or u.get("username") or "",
                me=(str(u.get("id") or "") == self.bot_id),
            )
            for u in raw_mentions
            if isinstance(u, dict) and u.get("id")
        ] or None
        mentioned_me = bool(message.get("mention_everyone")) or (
            any(m.get("me") for m in mentions) if mentions else False
        )
        poll: dict[str, Any] | None = None
        raw_poll = message.get("poll")
        if isinstance(raw_poll, dict):
            q_text = str((raw_poll.get("question") or {}).get("text") or "")
            counts_by_id: dict[str, int] = {}
            results = raw_poll.get("results") or {}
            for cnt in results.get("answer_counts") or []:
                if isinstance(cnt, dict) and cnt.get("id") is not None:
                    counts_by_id[str(cnt["id"])] = int(cnt.get("count") or 0)
            ans_list = []
            for ans in raw_poll.get("answers") or []:
                if not isinstance(ans, dict):
                    continue
                aid = str(ans.get("answer_id") or "")
                media = ans.get("poll_media") or {}
                ans_list.append(
                    {
                        "id": aid,
                        "text": str(media.get("text") or ""),
                        "votes": counts_by_id.get(aid, 0),
                        "voted": False,
                    }
                )
            poll = poll_dict(
                poll_id=mid,
                question=q_text,
                options=ans_list,
                multiple_answers=bool(raw_poll.get("allow_multiselect")),
                closed=bool(results.get("is_finalized")),
            )
            if not text:
                text = q_text
        return MessengerMessage(
            module=KEY,
            chat_id=cid,
            id=mid,
            text=text,
            ts=_iso_ms(snowflake_time(mid)),
            out=out,
            sender="" if out else _display_name(message),
            media=single_message_media(kind if kind != "sticker" else None, file_info),
            location=location_dict(*coords) if coords else None,
            mentions=mentions,
            mentioned_me=mentioned_me or None,
            forwarded=_is_forwarded(message) or None,
            edited_at=message.get("edited_timestamp"),
            delete_allowed=bool(
                self.bot_id and out and message.get("type", 0) in (0, 19, 20, 23)
            ),
            deleted=self._hub.is_deleted(KEY, cid, mid) or None,
            edit_allowed=bool(
                self.bot_id and out and message.get("content")
                and message.get("type", 0) in (0, 19)
                and not (int(message.get("flags") or 0) & FLAG_VOICE_MESSAGE)
            ),
            sort=sort,
            cursor=mid,
            anchor=str(sort + 1),
            reply=reply,
            reaction_state=self._reaction_state(message),
            poll=poll,
            kind=animation_kind(
                "sticker" if content.get("sticker_items") else kind,
                mime,
                animated=any(
                    isinstance(embed, dict) and embed.get("type") == "gifv"
                    for embed in content.get("embeds") or []
                ),
            ),
        )

    @staticmethod
    def _reaction_key(reaction: dict[str, Any]) -> str:
        emoji = reaction.get("emoji") or {}
        name = str(emoji.get("name") or "")
        return f"{name}:{emoji['id']}" if emoji.get("id") else reaction_emoji(name)

    def _reaction_state(self, message: dict[str, Any]) -> ReactionState | None:
        if "reactions" not in message:
            return None
        state = ReactionState()
        for reaction in message["reactions"] or []:
            key = self._reaction_key(reaction)
            if key and (count := int(reaction.get("count") or 0)) > 0:
                state.counts[key] = count
                if reaction.get("me"):
                    state.mine.append(key)
        return state

    # --------------------------------------------------------- interface

    def _require_connected(self) -> None:
        if self.status != STATUS_CONNECTED:
            raise MessengerError("Discord is not connected")

    def _require_channel(self, chat_id: str) -> _Channel:
        channel = self._channels.get(chat_id)
        if channel is None or not SNOWFLAKE_RE.match(chat_id):
            raise MessengerError("Unknown Discord channel")
        return channel

    def _reaction_path(self, chat_id: str, message_id: str) -> str:
        self._require_connected()
        self._require_channel(chat_id)
        if not SNOWFLAKE_RE.fullmatch(message_id):
            raise MessengerError
        return f"/channels/{chat_id}/messages/{message_id}"

    async def async_send_typing(self, chat_id: str) -> None:
        """Trigger Discord's short-lived typing indicator."""
        self._require_connected()
        if chat_id not in self._channels or not SNOWFLAKE_RE.fullmatch(chat_id):
            raise MessengerError
        await self._client.request("POST", f"/channels/{chat_id}/typing")

    async def async_react(
        self, chat_id: str, message_id: str, emoji: str, *, remove: bool
    ) -> None:
        """Set or remove the bot's own reaction."""
        path = self._reaction_path(chat_id, message_id)
        await self._client.request(
            "DELETE" if remove else "PUT",
            f"{path}/reactions/{quote(emoji, safe='')}/@me",
        )
        self._hub.emit_reactions(KEY, chat_id, message_id)

    async def async_reaction_details(
        self, chat_id: str, message_id: str, emoji: str | None
    ) -> ReactionState:
        """Read current totals, resolving users only for the requested emoji."""
        path = self._reaction_path(chat_id, message_id)
        message = await self._client.request("GET", path)
        state = self._reaction_state(message) or ReactionState()
        if emoji is None or emoji not in state.counts:
            return state
        reaction = next(
            item for item in message["reactions"] if self._reaction_key(item) == emoji
        )
        native = emoji if ":" in emoji else reaction["emoji"]["name"]
        reaction_path = f"{path}/reactions/{quote(native, safe='')}"
        counts = reaction.get("count_details") or {}
        for reaction_type in (0, 1):
            kind = "burst" if reaction_type else "normal"
            remaining = counts.get(kind, 0 if reaction_type else state.counts[emoji])
            params: dict[str, Any] = {"limit": 100, "type": reaction_type}
            while remaining > 0:
                users = await self._client.request(
                    "GET", reaction_path, params=params
                ) or []
                for user in users:
                    if str(user.get("id")) == self.bot_id and reaction_type == 0:
                        continue
                    name = user.get("global_name") or user.get("username")
                    if name:
                        state.names.setdefault(emoji, []).append(str(name))
                remaining -= len(users)
                if len(users) < 100:
                    break
                cursor = str(users[-1].get("id") or "")
                if not SNOWFLAKE_RE.fullmatch(cursor) or cursor == params.get("after"):
                    break
                params = {**params, "after": cursor}
        return state

    async def async_list_chats(self, limit: int) -> list[dict[str, Any]]:
        """Channels and direct messages, most recent activity first."""
        self._require_connected()
        ordered = sorted(self._channels.items(), key=lambda item: item[1].last_id, reverse=True)
        return [self._chat_dict(cid, ch) for cid, ch in ordered[:limit]]

    async def async_get_messages(self, chat_id: str, limit: int, before: int | str | None) -> list[dict[str, Any]]:
        """History of a channel, oldest first."""
        self._require_connected()
        channel = self._require_channel(chat_id)
        params: dict[str, Any] = {"limit": max(1, min(int(limit), 100))}
        if before is not None and SNOWFLAKE_RE.match(str(before)):
            params["before"] = str(before)
        try:
            data = await self._client.request("GET", f"/channels/{chat_id}/messages", params=params)
        except DiscordApiError as err:
            if err.status == 403:
                raise MessengerError(home_text(self.hass, "discord_no_read")) from err
            raise
        messages = [self._remember(m) for m in (data or []) if isinstance(m, dict)]
        if (
            messages and before is None and channel.last is None
            and not self._hub.is_deleted(KEY, chat_id, messages[0]["id"])
        ):
            channel.last = messages[0]
        return [self._message(m, chat_id).to_dict() for m in reversed(messages)]

    async def _post(self, chat_id: str, body: dict[str, Any], form: aiohttp.FormData | None = None) -> dict[str, Any]:
        try:
            if form is not None:
                result = await self._client.request("POST", f"/channels/{chat_id}/messages", data=form, timeout=120)
            else:
                result = await self._client.request("POST", f"/channels/{chat_id}/messages", json_body=body)
        except DiscordApiError as err:
            if err.status == 403 or err.code in (50001, 50013, 50007):
                raise MessengerError(home_text(self.hass, "discord_no_write")) from err
            raise
        if not isinstance(result, dict) or not SNOWFLAKE_RE.fullmatch(
            str(result.get("id") or "")
        ):
            raise MessengerSendUnconfirmedError()
        # Decode before caching. A malformed receipt must not break later
        # deliveries or poison the channel preview.
        try:
            sent = self._message(result, chat_id).to_dict()
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as err:
            raise MessengerSendUnconfirmedError() from err
        self._remember(result)
        channel = self._channels.get(chat_id)
        if channel is not None:
            channel.last = result
            channel.last_id = max(channel.last_id, int(result.get("id") or 0))
        return sent

    @staticmethod
    def _base_body(reply_to: str | None) -> dict[str, Any]:
        # Never ping @everyone or roles from Home Assistant by accident
        body: dict[str, Any] = {"allowed_mentions": {"parse": ["users"], "replied_user": True}}
        if reply_to and SNOWFLAKE_RE.match(str(reply_to)):
            body["message_reference"] = {"message_id": str(reply_to), "fail_if_not_exists": False}
        return body

    async def async_send_text(
        self,
        chat_id: str,
        text: str,
        reply_to: str | None = None,
        mentions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Send a text; longer texts are split into several messages."""
        self._require_connected()
        self._require_channel(chat_id)
        mention_ids = (
            [str(m["id"]) for m in mentions if isinstance(m, dict) and m.get("id")]
            if mentions
            else []
        )
        result: dict[str, Any] = {}
        for index, part in enumerate(split_text(text)):
            body = self._base_body(reply_to if index == 0 else None)
            if mention_ids:
                body["allowed_mentions"] = {
                    "parse": [],
                    "users": list(dict.fromkeys(mention_ids)),
                    "replied_user": True,
                }
            body["content"] = part
            try:
                result = await self._post(chat_id, body)
            except MessengerError as err:
                if not index or isinstance(err, MessengerSendUnconfirmedError):
                    raise
                # Earlier parts arrived: sending all again would repeat them
                raise MessengerSendUnconfirmedError(str(err)) from err
        return result

    async def async_list_participants(self, chat_id: str) -> list[dict[str, Any]]:
        """Return known recipients or cached authors of a Discord channel."""
        channel = self._channels.get(chat_id)
        if channel is None:
            return []
        if channel.peer_id:
            name = channel.recipients[0] if channel.recipients else channel.name
            return [{"id": channel.peer_id, "name": name}]
        seen: dict[str, str] = {}
        for msg in self._messages.values():
            if str(msg.get("channel_id") or "") != chat_id:
                continue
            author = msg.get("author") or {}
            uid = str(author.get("id") or "")
            if uid and uid != self.bot_id and uid not in seen:
                seen[uid] = _display_name(msg)
        return [{"id": uid, "name": name} for uid, name in seen.items()]

    async def async_edit_message(
        self, chat_id: str, message_id: str, text: str
    ) -> None:
        """Replace an outgoing message's content without sending new mentions."""
        self._require_connected()
        self._require_channel(chat_id)
        if not SNOWFLAKE_RE.fullmatch(message_id) or len(text) > MAX_TEXT:
            raise MessageEditNotAllowed
        path = f"/channels/{chat_id}/messages/{message_id}"
        original = await self._client.request("GET", path)
        if (
            not isinstance(original, dict) or str(original.get("id")) != message_id
            or str(original.get("channel_id")) != chat_id
            or not self._message(original, chat_id).edit_allowed
        ):
            raise MessageEditNotAllowed
        edited = await self._client.request(
            "PATCH",
            path,
            json_body={"content": text, "allowed_mentions": {"parse": []}},
        )
        self._on_edit(edited)

    async def async_delete_message(self, chat_id: str, message_id: str) -> None:
        """Delete a message sent by the bot through Discord's single-message API."""
        self._require_connected()
        self._require_channel(chat_id)
        if not SNOWFLAKE_RE.fullmatch(message_id):
            raise MessageDeleteNotAllowed
        path = f"/channels/{chat_id}/messages/{message_id}"
        original = await self._client.request("GET", path)
        if (
            not isinstance(original, dict) or str(original.get("id")) != message_id
            or str(original.get("channel_id")) != chat_id
        ):
            raise MessageDeleteNotAllowed
        message = self._message(original, chat_id)
        if message.deleted or not message.delete_allowed:
            raise MessageDeleteNotAllowed
        await self._client.request("DELETE", path)
        self._on_delete(chat_id, message_id, original)

    def _check_forward_id(self, chat_id: str, message_id: str) -> None:
        self._require_connected()
        self._require_channel(chat_id)
        if not SNOWFLAKE_RE.fullmatch(message_id) or self._hub.is_deleted(
            KEY, chat_id, message_id
        ):
            raise MessageForwardNotAllowed

    async def async_forward_message(
        self, chat_id: str, message_id: str, target_chat_id: str
    ) -> dict[str, Any]:
        """Create a Discord forward reference without generating mentions."""
        self._check_forward_id(chat_id, message_id)
        self._require_channel(target_chat_id)
        return await self._post(target_chat_id, {
            "message_reference": {
                "type": 1, "message_id": message_id, "channel_id": chat_id,
            },
            "allowed_mentions": {"parse": []},
        })

    async def async_get_forward_source(
        self, chat_id: str, message_id: str
    ) -> MessengerMessage:
        """Load the original or its forward snapshot from its source channel."""
        self._check_forward_id(chat_id, message_id)
        original = await self._client.request(
            "GET", f"/channels/{chat_id}/messages/{message_id}"
        )
        if (
            not isinstance(original, dict) or str(original.get("id")) != message_id
            or str(original.get("channel_id")) != chat_id
        ):
            raise MessageForwardNotAllowed
        content = _message_content(original)
        attachments = content.get("attachments") or []
        if len(attachments) > 1 or content.get("sticker_items") or content.get("poll"):
            raise MessageForwardNotAllowed
        message = self._message(self._remember(original), chat_id)
        if attachments and message.media and message.media[0].file is None:
            attachment = attachments[0]
            message.media[0].file = {
                "name": attachment.get("filename"),
                "size": attachment.get("size"),
            }
        return message

    async def async_missing_messages(self, chat_id: str, ids: list[str]) -> set[str]:
        """Check for deleted messages after a missed gateway update."""
        self._require_connected()
        self._require_channel(chat_id)
        missing: set[str] = set()

        async def check(message_id: str) -> None:
            try:
                await self._client.request(
                    "GET", f"/channels/{chat_id}/messages/{message_id}", timeout=5,
                )
            except DiscordApiError as err:
                if err.status == 404 and err.code == 10008:  # Unknown Message
                    missing.add(message_id)
                    self._on_delete(chat_id, message_id)

        native_ids = [mid for mid in ids if SNOWFLAKE_RE.fullmatch(mid)]
        for offset in range(0, len(native_ids), 5):
            await asyncio.gather(*(check(mid) for mid in native_ids[offset:offset + 5]))
        return missing

    async def async_send_contact(
        self, chat_id: str, contact: ContactCard, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Send the contact as a Discord file attachment."""
        return await self._async_send_contact_file(chat_id, contact, reply_to)

    async def async_send_media(
        self, chat_id: str, media: OutgoingMedia, caption: str, reply_to: str | None = None
    ) -> dict[str, Any]:
        """Upload a photo, video, voice message or file."""
        if media.view_once:
            raise messenger_action_error("messenger_view_once_unsupported")
        self._require_connected()
        self._require_channel(chat_id)
        if len(media.data) > UPLOAD_MAX:
            raise MessengerError(home_text(self.hass, "discord_too_large"))
        body = self._base_body(reply_to)
        body["content"] = caption[:MAX_TEXT]
        filename = media.filename or home_text(
            self.hass,
            "discord_voice_file" if media.kind == "voice" else "discord_file",
        )
        body["attachments"] = [{"id": 0, "filename": filename}]
        form = aiohttp.FormData()
        form.add_field("payload_json", json.dumps(body), content_type="application/json")
        form.add_field("files[0]", media.data, filename=filename, content_type=media.mime or "application/octet-stream")
        return await self._post(chat_id, body, form)

    async def async_search(self, chat_id: str, query: str, limit: int) -> list[dict[str, Any]]:
        """Scan the last messages of the channel (bots cannot use Discord search)."""
        self._require_connected()
        self._require_channel(chat_id)
        found: list[MessengerMessage] = []
        before: str | None = None
        scanned = 0
        while scanned < SEARCH_SCAN and len(found) < limit:
            params: dict[str, Any] = {"limit": 100}
            if before:
                params["before"] = before
            chunk = await self._client.request("GET", f"/channels/{chat_id}/messages", params=params, timeout=60)
            chunk = [m for m in (chunk or []) if isinstance(m, dict)]
            if not chunk:
                break
            scanned += len(chunk)
            for item in chunk:
                message = self._remember(item)
                normalized = self._message(message, chat_id)
                if not normalized.deleted and text_matches(_text_of(message), query):
                    found.append(normalized)
            before = str(chunk[-1].get("id") or "")
            if len(chunk) < 100:
                break
        found.sort(key=lambda m: m.sort, reverse=True)
        return [message.to_dict() for message in found[:limit]]

    async def async_mark_read(self, chat_id: str) -> None:
        """Discord keeps no read state for bots: reset the counter here."""
        channel = self._channels.get(chat_id)
        if channel is not None and channel.unread:
            channel.unread = 0
            self._hub.emit({"type": "read", "module": KEY, "chat_id": chat_id})

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        """Download the first attachment of a message from the Discord CDN."""
        self._require_connected()
        self._require_channel(chat_id)
        if not SNOWFLAKE_RE.match(str(message_id)) or self._hub.is_deleted(
            KEY, chat_id, message_id
        ):
            raise MessengerError("No attachment")
        message = self._messages.get(str(message_id))
        if message is None:
            message = await self._client.request("GET", f"/channels/{chat_id}/messages/{message_id}")
            self._remember(message)
        attachments = _message_content(message or {}).get("attachments") or []
        if str((message or {}).get("channel_id")) != chat_id:
            raise MessengerError("No attachment")
        if not attachments:
            raise MessengerError("No attachment")
        url = str(attachments[0].get("url") or "")
        parsed = urlparse(url)
        # Only Discord's own CDN: never fetch an address someone put in a message
        if parsed.scheme != "https" or parsed.hostname not in CDN_HOSTS:
            raise MessengerError("No attachment")
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=60)) as resp:
                if resp.status >= 400:
                    raise MessengerError(f"Download failed: HTTP {resp.status}")
                if (resp.content_length or 0) > MESSENGER_MEDIA_MAX_BYTES:
                    raise MessengerError("File too large")
                body = bytearray()
                # read(n) would stop after the data that has arrived so far
                async for chunk in resp.content.iter_chunked(64 * 1024):
                    body += chunk
                    if len(body) > MESSENGER_MEDIA_MAX_BYTES:
                        raise MessengerError("File too large")
                mime = str(attachments[0].get("content_type") or resp.content_type or "application/octet-stream")
                return bytes(body), mime.split(";")[0].strip()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise MessengerError(f"Download failed: {err or type(err).__name__}") from err

    async def async_open_chat(self, address: str) -> dict[str, Any]:
        """Open a direct message with a Discord user id."""
        self._require_connected()
        user_id = address.strip()
        if not SNOWFLAKE_RE.match(user_id):
            raise MessengerError(home_text(self.hass, "discord_user_id"))
        channel = await self._client.request("POST", "/users/@me/channels", json_body={"recipient_id": user_id})
        entry = self._add_channel(channel or {})
        if entry is None:
            raise MessengerError(home_text(self.hass, "discord_dm_failed"))
        cid = str(channel["id"])
        return self._chat_dict(cid, entry)

    async def async_chat_info(self, chat_id: str) -> dict[str, Any]:
        """Return channel/DM metadata and known participants from Discord."""
        self._require_connected()
        channel = self._require_channel(chat_id)
        info: dict[str, Any] = {
            "name": channel.name or chat_id,
            "kind": "direct" if channel.peer_id else "channel",
            "muted": False,
            "pinned": False,
        }
        if topic := getattr(channel, "topic", None):
            info["description"] = str(topic)
        members = await self.async_list_participants(chat_id)
        if members:
            info["members"] = members
        return info

    async def async_logout(self) -> None:
        """Forget the bot token here."""
        await async_remove_session(self.hass)

    async def async_create_poll(
        self,
        chat_id: str,
        question: str,
        options: list[str],
        *,
        multiple_answers: bool = False,
    ) -> dict[str, Any]:
        """Create a Discord poll via Bot API (display only; bots cannot vote)."""
        self._require_connected()
        self._require_channel(chat_id)
        raw = await self._client.request(
            "POST",
            f"/channels/{chat_id}/messages",
            json_body={
                "poll": {
                    "question": {"text": question},
                    "answers": [{"poll_media": {"text": opt}} for opt in options],
                    "allow_multiselect": multiple_answers,
                }
            },
        )
        return self._message(raw or {}, chat_id).to_dict()

    async def async_vote_poll(
        self, chat_id: str, message_id: str, option_ids: list[str]
    ) -> dict[str, Any]:
        """Discord bots cannot vote in polls."""
        raise PollVoteNotAllowedError("Discord bots cannot vote in polls")
