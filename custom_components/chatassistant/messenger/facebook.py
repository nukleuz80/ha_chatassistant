from __future__ import annotations

import asyncio
import logging
import re
import secrets
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from ..const import DOMAIN
from .base import (
    STATUS_ERROR,
    STATUS_STARTING,
    STATUS_UNAUTHORIZED,
    MessengerError,
    MessengerMessage,
    MessengerModule,
    OutgoingMedia,
    messenger_action_error,
)
from .matrix import MatrixApiError, MatrixClient, MatrixModule, _Room

if TYPE_CHECKING:
    from . import MessengerHub

_LOGGER = logging.getLogger(__name__)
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


async def async_configure(hass: HomeAssistant, form: dict[str, object]) -> str | None:
    """Submit only the three fields required by the Facebook cookie flow."""
    cookies = {key[9:]: str(form.pop(key, "")).strip() for key in FIELDS}
    old = await async_load_session(hass)
    try:
        client = await _pair(hass)
        if not client:
            return "facebook_missing"
        if form.get("facebook_forget"):
            await client.request("POST", "/logout/all", json_body={})
            await _store(hass).async_remove()
            return None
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
        self._management = ""
        self._skipped: set[str] = set()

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

    async def _prepare_sync(self, data: dict[str, object]) -> None:
        rooms = data.get("rooms")
        if not isinstance(rooms, dict):
            return
        # Stripped invite state often lacks m.bridge. Join only local bridge
        # invitations, then require the full portal state before publishing.
        for room_id, invite in rooms.pop("invite", {}).items():
            events = invite.get("invite_state", {}).get("events", [])
            if room_id != self._management and any(
                e.get("state_key") == USER
                and e.get("content", {}).get("membership") == "invite"
                and (
                    e.get("sender") == BOT
                    or str(e.get("sender")).startswith("@facebook_")
                )
                for e in events
            ):
                try:
                    await self._client.request(
                        "POST",
                        f"/_matrix/client/v3/join/{self._r(room_id)}",
                        json_body={},
                    )
                except MatrixApiError as err:
                    # An expired invitation must not block all other chats.
                    if err.status not in (403, 404):
                        raise
        joined = rooms.get("join", {})
        for room_id, batch in list(joined.items()):
            state = batch.setdefault("state", {}).setdefault("events", [])
            timeline = batch.setdefault("timeline", {}).get("events", [])
            state.extend(e for e in timeline if "state_key" in e)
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
                if room_id not in self._rooms:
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
                room = self._room(room_id, pending=True)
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
            batch["timeline"]["events"] = [
                e
                for e in timeline
                if "state_key" not in e
                and e.get("sender") != BOT
                and e.get("type") in ("m.room.message", "m.room.redaction")
            ]
            batch.pop("ephemeral", None)
        data.pop("presence", None)
        data.pop("account_data", None)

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

    def _usable(self, events: list[object], room_id: str) -> list[dict[str, object]]:
        # Messages sent on other devices arrive from our own ghost. Normalize
        # before caching so history, previews and live notifications agree.
        own = f"@facebook_{self.account_ids[0]}:meta.local"
        return [
            {**e, "sender": self.user_id} if e.get("sender") == own else e
            for e in super()._usable(events, room_id)
            if e.get("sender") != BOT
            and e.get("type") == "m.room.message"
            and isinstance(content := e.get("content"), dict)
            and content.get("msgtype") in ("m.text", "m.image")
        ]

    async def _ensure_joined(self, room_id: str) -> None:
        if room_id not in self._rooms:
            raise messenger_action_error("facebook_portal")

    async def async_get_media(self, chat_id: str, message_id: str) -> tuple[bytes, str]:
        await self._ensure_joined(chat_id)
        return await super().async_get_media(chat_id, message_id)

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
