from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass, field
import logging
import re
import secrets
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from ..const import CONF_MSG_FACEBOOK_ENABLED, DOMAIN
from .base import (
    STATUS_CONNECTED,
    STATUS_ERROR,
    STATUS_STARTING,
    STATUS_UNAUTHORIZED,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    OutgoingMedia,
    messenger_action_error,
)
from .matrix import (
    LIVE_TIMELINE_LIMIT,
    MatrixApiError,
    MatrixClient,
    MatrixModule,
    _Room,
)

if TYPE_CHECKING:
    from . import MessengerHub

_LOGGER = logging.getLogger(__name__)
_SESSION_LOCK = f"{DOMAIN}.facebook_session_lock"
_LOGOUT = f"{DOMAIN}.facebook_logout"
FIELDS = ("facebook_c_user", "facebook_xs", "facebook_datr")
BOT = "@facebookbot:meta.local"
USER = "@chat:meta.local"
APP_URL = "https://github.com/nukleuz80/ha_chatassistant/tree/main/addon/meta"


def _store(hass: HomeAssistant) -> Store[dict[str, str]]:
    return Store(hass, 1, f"{DOMAIN}.facebook_session", private=True)


async def async_load_session(hass: HomeAssistant) -> dict[str, str]:
    """The local Matrix device is independent of the user's Matrix account."""
    return await _store(hass).async_load() or {}


async def _pair(hass: HomeAssistant) -> MatrixClient | None:
    """Send a one-use challenge through Supervisor, never through an app option."""
    if "hassio" not in hass.config.components:
        return None
    from homeassistant.components.hassio import SupervisorError, get_supervisor_client

    try:
        addons = get_supervisor_client(hass).addons
        matches = [
            app.slug
            for app in await addons.list()
            if app.url == APP_URL
            and re.fullmatch(r"[a-z0-9]+_meta", app.slug)
            and app.state == "started"
        ]
        if len(matches) != 1:
            _LOGGER.warning(
                "Messenger app discovery found %d running apps", len(matches)
            )
            return None
        slug = matches[0]
        nonce = secrets.token_hex(32)
        await addons.write_addon_stdin(slug, (nonce + "\n").encode())
    except SupervisorError as err:
        _LOGGER.warning("Messenger app discovery failed (%s)", type(err).__name__)
        return None
    client = MatrixClient(hass, f"http://{slug.replace('_', '-')}:8099", nonce)
    client.local_bridge = True
    # Supervisor can acknowledge stdin before the app consumes the line.
    for attempt in range(3):
        try:
            result = await client.request("GET", "/access")
            break
        except MatrixApiError as err:
            if err.status != 401 or attempt == 2:
                raise
            await asyncio.sleep(0.1)
    if (
        not isinstance(result, dict)
        or result.get("user_id") != USER
        or not isinstance(token := result.get("access_token"), str)
        or not token
    ):
        _LOGGER.warning("Invalid Messenger pairing response")
        return None
    client.token = token
    return client


async def async_configure(
    hass: HomeAssistant,
    form: dict[str, object],
    *,
    reauth: ConfigEntry | None = None,
) -> str | None:
    """Submit only the three fields required by the Facebook cookie flow."""
    cookies = {key[9:]: str(form.pop(key, "")).strip() for key in FIELDS}
    forget = bool(form.get("facebook_forget"))
    lock: asyncio.Lock = hass.data.setdefault(_SESSION_LOCK, asyncio.Lock())
    if forget:
        # Invalidate pending repairs even if Facebook is later enabled again.
        hass.data[_LOGOUT] = object()
    generation = hass.data.get(_LOGOUT)

    def cancelled_login() -> str | None:
        if generation is not hass.data.get(_LOGOUT) or (
            reauth is not None and not reauth.options.get(CONF_MSG_FACEBOOK_ENABLED)
        ):
            return "facebook_disabled" if reauth is not None else "facebook_login"
        return None

    try:
        client = await _pair(hass)
        if not client:
            return "facebook_missing"
        if forget:
            async with lock:
                await client.request("POST", "/logout/all", json_body={})
                await _store(hass).async_remove()
                hass.data[_LOGOUT] = object()
            return None
        async with lock:
            old = await async_load_session(hass)
            if error := cancelled_login():
                return error
        if (
            not any(cookies.values())
            and old
            and old.get("access_token") == client.token
        ):
            return None
        if not all(cookies.values()):
            return "facebook_fields"
        if old and old.get("account") != cookies["c_user"]:
            return "facebook_account"
        step = await client.request("POST", "/login/start/facebook", json_body={})
        if error := cancelled_login():
            return error
        process = step.get("login_id")
        if (
            step.get("type") != "cookies"
            or step.get("step_id") != "fi.mau.meta.cookies"
            or not isinstance(process, str)
            or not re.fullmatch(r"[\w-]+", process)
        ):
            _LOGGER.warning("Unexpected Messenger login step")
            return "facebook_protocol"
        result = await client.request(
            "POST",
            f"/login/step/{process}/fi.mau.meta.cookies/cookies",
            json_body=cookies,
            timeout=90,
        )
        if result.get("type") != "complete":
            _LOGGER.warning("Messenger login did not complete")
            return (
                "facebook_checkpoint"
                if result.get("type") == "cookies"
                else "facebook_protocol"
            )
        complete = result.get("complete")
        if not isinstance(complete, dict) or not (
            account := complete.get("user_login_id")
        ):
            _LOGGER.warning("Missing Messenger login identity")
            return "facebook_protocol"
        if account != cookies["c_user"]:
            _LOGGER.warning("Messenger login identity mismatch")
            return "facebook_account"
        async with lock:
            if error := cancelled_login():
                return error
            await _store(hass).async_save(
                {
                    "homeserver": client.homeserver,
                    "access_token": client.token,
                    "user_id": USER,
                    "account": account,
                }
            )
    except MatrixApiError as err:
        if err.errcode in (
            "FI.MAU.META_CHECKPOINT_ERROR",
            "FI.MAU.META_CHALLENGE_ERROR",
            "FI.MAU.META_CONSENT_ERROR",
        ):
            return "facebook_checkpoint"
        return "facebook_login"
    except (MessengerError, KeyError, TypeError, AttributeError) as err:
        _LOGGER.warning("Messenger provisioning failed (%s)", type(err).__name__)
        return "facebook_missing"
    return None


def _sync_events(batch: object, section: str) -> list[dict[str, object]]:
    """Skip non-events but never interpret a broken state container as a delta."""
    if isinstance(batch, dict) and isinstance(part := batch.get(section, {}), dict):
        events = part.get("events", [])
        if isinstance(events, list):
            return [event for event in events if isinstance(event, dict)]
    raise TypeError("Invalid bridge event list")


@dataclass(slots=True)
class _PortalBatch:
    """Only validated rooms can reach the synchronous apply step."""

    joined: dict[str, tuple[dict[str, object], str | None]] = field(default_factory=dict)
    new_rooms: dict[str, _Room] = field(default_factory=dict)
    pending: list[Callable[[], None]] = field(default_factory=list)
    deleted: set[tuple[str, str]] = field(default_factory=set)


class FacebookModule(MatrixModule):
    """Expose only the private bridge's message rooms."""

    key = "facebook"
    name = "Facebook"
    capabilities = frozenset({"media_send"})

    # Do not inherit Matrix account operations or group administration.
    async_chat_info = MessengerModule.async_chat_info
    async_list_participants = MessengerModule.async_list_participants
    async_search = MessengerModule.async_search
    async_open_chat = MessengerModule.async_open_chat
    async_send_location = MessengerModule.async_send_location
    async_send_contact = MessengerModule.async_send_contact
    async_send_sticker = MessengerModule.async_send_sticker
    async_send_typing = MessengerModule.async_send_typing
    async_delete_message = MessengerModule.async_delete_message
    async_edit_message = MessengerModule.async_edit_message
    async_get_forward_source = MessengerModule.async_get_forward_source
    async_react = MessengerModule.async_react
    async_group_create = MessengerModule.async_group_create
    async_group_update = MessengerModule.async_group_update
    async_group_members = MessengerModule.async_group_members
    async_group_admin = MessengerModule.async_group_admin
    async_group_leave = MessengerModule.async_group_leave
    async_create_poll = MessengerModule.async_create_poll
    async_vote_poll = MessengerModule.async_vote_poll

    def __init__(
        self, hass: HomeAssistant, hub: MessengerHub, session: dict[str, str]
    ) -> None:
        super().__init__(hass, hub, session)
        self._client.local_bridge = True
        self.account_ids = (session.get("account", ""),)
        self._applying: _PortalBatch | None = None
        self._published: dict[str, deque[str]] = defaultdict(
            lambda: deque(maxlen=LIVE_TIMELINE_LIMIT)
        )
        self._management = ""
        self._skipped: set[str] = set()
        self._throttle_warned = False

    @property
    def can_new_chat(self) -> bool:
        return False

    async def async_logout(self) -> None:
        if await async_configure(self.hass, {"facebook_forget": True}):
            raise messenger_action_error("facebook_missing")
        await self.async_stop()

    async def _before_sync(self) -> bool:
        if not self._client.token or not self.account_ids[0]:
            self._set_status(STATUS_UNAUTHORIZED, "session_expired")
            return False
        info = await self._client.request("GET", "/whoami")
        if not isinstance(info, dict) or not isinstance(info.get("logins"), list):
            self._set_status(STATUS_ERROR, "bridge_offline")
            return False
        self._management = info.get("management_room", "")
        state: dict[str, object] = next(
            (
                login.get("state") or {}
                for login in info.get("logins", [])
                if isinstance(login, dict) and login.get("id") == self.account_ids[0]
            ),
            {},
        )
        if not isinstance(state, dict):
            self._set_status(STATUS_ERROR, "bridge_offline")
            return False
        status = state.get("state_event")
        if state.get("error") in (
            "fb-checkpoint-required",
            "fb-challenge-required",
            "fb-consent-required",
        ):
            self._set_status(STATUS_ERROR, "checkpoint")
        elif not state or status in ("BAD_CREDENTIALS", "LOGGED_OUT"):
            self._set_status(STATUS_UNAUTHORIZED, "session_expired")
        elif status in ("CONNECTED", "BACKFILLING"):
            return True
        elif status in ("CONNECTING", "STARTING"):
            self._set_status(STATUS_STARTING)
        else:
            self._set_status(STATUS_ERROR, "bridge_offline")
        return False

    async def _join_invite_with_retry(self, room_id: str) -> None:
        """Join an invited portal room, waiting on HTTP 429 instead of failing sync."""
        max_attempts = 20
        for _attempt in range(max_attempts):
            if self._stopping:
                raise asyncio.CancelledError
            try:
                await self._client.request(
                    "POST",
                    f"/_matrix/client/v3/join/{self._r(room_id)}",
                    json_body={},
                )
                return
            except MatrixApiError as err:
                # An expired invitation must not block all other chats.
                if err.status in (403, 404):
                    return
                if err.status != 429:
                    raise
                if self._stopping:
                    raise asyncio.CancelledError from err
                raw_ms = err.retry_after_ms
                delay = 2.0 if raw_ms is None else max(0.2, min(raw_ms / 1000.0, 30.0))
                await asyncio.sleep(delay)
        if not self._throttle_warned:
            self._throttle_warned = True
            _LOGGER.warning("Local bridge join failed after retries (HTTP 429)")
        raise MatrixApiError(429, "M_LIMIT_EXCEEDED", "")

    async def _prepare_sync(self, data: dict[str, object]) -> None:
        if self.status != STATUS_CONNECTED and not (
            self.status == STATUS_STARTING and self.error == "loading_chats"
        ):
            self._set_status(STATUS_STARTING, "loading_chats")
        rooms = data.get("rooms", {})
        if not isinstance(rooms, dict):
            raise TypeError("Invalid bridge rooms")
        invites = rooms.pop("invite", {})
        joined = rooms.get("join", {})
        leave = rooms.pop("leave", {})
        # Process leaves and portal revocations before any throttled invite
        # joins so moved or removed chats cannot be read/written while waiting.
        for room_id in leave if isinstance(leave, dict) else ():
            self._rooms.pop(room_id, None)
            self._hub.emit_typing(self.key, room_id, {}, replace=True)
            self._hub.emit_presence(self.key, room_id, None)
        if not isinstance(joined, dict):
            raise TypeError("Invalid bridge room list")
        data["_portals"] = self._prepare_joined_rooms(joined)
        if not isinstance(invites, dict) or not isinstance(leave, dict):
            raise TypeError("Invalid bridge room list")
        data.pop("presence", None)
        data.pop("account_data", None)
        # Stripped invite state often lacks m.bridge. Join only local bridge
        # invitations, then require the full portal state before publishing.
        for room_id, invite in invites.items():
            events = _sync_events(invite, "invite_state")
            if room_id != self._management and any(
                e.get("state_key") == USER
                and isinstance(content := e.get("content"), dict)
                and content.get("membership") == "invite"
                and (
                    e.get("sender") == BOT
                    or str(e.get("sender")).startswith("@facebook_")
                )
                for e in events
            ):
                await self._join_invite_with_retry(str(room_id))
        self._throttle_warned = False

    def _prepare_joined_rooms(self, joined: dict[object, object]) -> _PortalBatch:
        """Validate joined portal rooms and drop revoked or hidden entries."""
        portals = _PortalBatch()
        damaged = False
        for room_id, batch in list(joined.items()):
            if not isinstance(room_id, str) or not isinstance(batch, dict):
                damaged = True
                continue
            # Either section can revoke access even if the other is malformed.
            try:
                state = _sync_events(batch, "state")
            except TypeError:
                damaged = True
                state = []
            try:
                timeline = _sync_events(batch, "timeline")
            except TypeError:
                damaged = True
                timeline = []
            state.extend(e for e in timeline if "state_key" in e)
            if room_id in self._rooms and any(
                event.get("type") == "m.room.encryption" for event in state
            ):
                self._rooms[room_id].encrypted = True
            batch["state"] = {"events": state}
            marker = next(
                (e for e in reversed(state) if e.get("type") == "m.bridge"), None
            )
            # A delta may omit unchanged state. An explicit invalidation must
            # revoke access even when we already know this room.
            bridge = marker.get("content") if marker else None
            reason = ""
            if room_id == self._management:
                reason = "management"
            elif marker is None:
                if self._since is None or room_id not in self._rooms:
                    reason = "missing bridge state"
            elif not isinstance(bridge, dict) or bridge.get("bridgebot") != BOT:
                reason = "unknown bridge"
            elif bridge.get("com.beeper.room_type.v2") == "space":
                reason = "space"
            elif (
                not isinstance(protocol := bridge.get("protocol"), dict)
                or protocol.get("id") != "facebookgo"
            ):
                reason = "unknown protocol"
            elif (
                not isinstance(channel := bridge.get("channel"), dict)
                or channel.get("fi.mau.receiver") != self.account_ids[0]
            ):
                reason = "unmatched account"
            else:
                room = self._rooms.get(room_id)
                if room is None:
                    room = portals.new_rooms[room_id] = _Room()
                    room.encrypted = None
                room.direct = bridge.get("com.beeper.room_type.v2") == "dm"
                room.name = channel.get("displayname") or room.name
                room.avatar = channel.get("avatar_url") or room.avatar
                self._skipped.discard(room_id)
            if reason:
                if (
                    reason not in ("space", "management")
                    and room_id not in self._skipped
                ):
                    self._skipped.add(room_id)
                    _LOGGER.warning("Facebook chat skipped (%s)", reason)
                del joined[room_id]
                self._rooms.pop(room_id, None)
                continue
            visible = []
            receipt = None
            for event in timeline:
                if "state_key" in event:
                    continue
                if event.get("type") == "m.room.redaction":
                    visible.append(event)
                elif (
                    event.get("type") == "m.room.message" and event.get("sender") != BOT
                ):
                    # Unsupported media can be the newest (or only) message.
                    if isinstance(event_id := event.get("event_id"), str) and event_id:
                        receipt = event_id
                    visible.append(event)
            batch["timeline"] = {"events": visible}
            batch.pop("ephemeral", None)
            portals.joined[room_id] = (batch, receipt)
        if damaged:
            raise TypeError("Invalid bridge room data")
        return portals

    def _apply_sync(self, data: dict[str, object], emit: bool) -> None:
        """Publish portals synchronously, after all network waits have finished."""
        portals = data.pop("_portals", None)
        if not isinstance(portals, _PortalBatch):
            raise TypeError("Unvalidated bridge sync")
        self._rooms.update(portals.new_rooms)
        self._applying = portals
        try:
            for room_id, (batch, receipt) in portals.joined.items():
                self._apply_joined(room_id, batch, emit, set(), receipt=receipt)
        except Exception:
            for room_id in portals.new_rooms:
                self._rooms.pop(room_id, None)
            # A discarded edit must not suppress the successful replay.
            if portals.new_rooms:
                for event_id, event in list(self._events.items()):
                    if event.get("room_id") in portals.new_rooms:
                        del self._events[event_id]
                for key in list(self._edits):
                    if key[0] in portals.new_rooms:
                        del self._edits[key]
                for target in list(self._redacted_edits):
                    if target[0] in portals.new_rooms:
                        del self._redacted_edits[target]
                for target in list(self._edit_restorations):
                    if target[0] in portals.new_rooms:
                        del self._edit_restorations[target]
            raise
        finally:
            self._applying = None
        for publish in portals.pending:
            publish()
        self._published.clear()

    def _publish_change(
        self,
        room_id: str,
        publish: Callable[[], None],
        *,
        message_id: str | None = None,
        deleted: str | None = None,
    ) -> None:
        if room_id not in self._rooms:
            return
        batch = self._applying
        if batch and room_id in batch.new_rooms:
            batch.pending.append(publish)
            if deleted:
                batch.deleted.add((room_id, deleted))
            return
        # A limited retry can omit earlier messages. Deliver immediately for
        # established portals and deduplicate only until the cursor advances.
        if message_id:
            published = self._published[room_id]
            if message_id in published:
                return
            publish()
            published.append(message_id)
        else:
            publish()

    def _is_deleted(self, room_id: str, event_id: str) -> bool:
        batch = self._applying
        return (
            batch is not None and (room_id, event_id) in batch.deleted
        ) or super()._is_deleted(room_id, event_id)

    def _sender_name(self, room: _Room | None, user_id: str) -> str:
        return (room.members.get(user_id) if room else None) or self.name

    def _room_name(self, room_id: str, room: _Room) -> str:
        return room.name or self.name

    def _message(
        self, event: dict[str, object], room_id: str, cursor: str | None = None
    ) -> MessengerMessage:
        msg = super()._message(event, room_id, cursor)
        msg.edit_allowed = msg.delete_allowed = msg.reaction_allowed = False
        msg.mentions = msg.mentioned_me = None
        return msg

    def _is_own_sender(self, sender: object) -> bool:
        return super()._is_own_sender(sender) or (
            sender == f"@facebook_{self.account_ids[0]}:meta.local"
        )

    def _usable(self, events: list[object], room_id: str) -> list[dict[str, object]]:
        return [
            e
            for e in super()._usable(events, room_id)
            if e.get("sender") != BOT
            and e.get("type") == "m.room.message"
            and isinstance(content := e.get("content"), dict)
            and content.get("msgtype") in ("m.text", "m.image")
        ]

    def _check_history_access(self, chat_id: str, room: _Room | None) -> None:
        super()._check_history_access(chat_id, room)
        if room is None or self._rooms.get(chat_id) is not room:
            raise messenger_action_error("facebook_portal")

    async def _ensure_joined(self, room_id: str) -> None:
        self._check_history_access(room_id, self._rooms.get(room_id))

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        room = self._rooms.get(chat_id)
        self._check_history_access(chat_id, room)
        media = await super().async_get_media(chat_id, message_id)
        self._check_history_access(chat_id, room)
        return media

    async def async_send_media(
        self,
        chat_id: str,
        media: OutgoingMedia,
        caption: str,
        reply_to: str | None = None,
    ) -> dict[str, object]:
        if media.kind != "photo" or not media.mime.startswith("image/"):
            raise messenger_action_error("facebook_image")
        return await super().async_send_media(chat_id, media, caption, reply_to)
