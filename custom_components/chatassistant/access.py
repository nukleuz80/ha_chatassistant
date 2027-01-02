"""Areas each Home Assistant user may use in ChatAssistant.

A user without an entry has no restriction, administrators never have one.
Everything a restricted user is not explicitly allowed to do is refused.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
import functools
from typing import TYPE_CHECKING, Any, cast

from homeassistant.auth import EVENT_USER_REMOVED, EVENT_USER_UPDATED
from homeassistant.components import websocket_api
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN

if TYPE_CHECKING:
    from aiohttp import web

    from homeassistant.components.websocket_api.connection import ActiveConnection

    from .models import StationInfo
    from .session_manager import SessionManager

CHAT = "chat"
CALLS = "calls"
PHONE = "phone"
XPLORA = "xplora"
BABYPHONE = "babyphone"
CAMERAS = "cameras"
HISTORY = "history"
MESSENGER = "messenger"
AREAS = (CHAT, CALLS, PHONE, XPLORA, BABYPHONE, CAMERAS, HISTORY, MESSENGER)

# Own device settings and data, open to everyone
_ALWAYS = frozenset(AREAS) | {"always"}
# These commands require an administrator anyway
_ADMIN: frozenset[str] = frozenset()
_WRITING = frozenset({CHAT, CALLS, PHONE, XPLORA, MESSENGER})


def _commands() -> dict[str, frozenset[str]]:
    groups: list[tuple[frozenset[str], str]] = [
        (
            _ALWAYS,
            ("register rename subscribe_events set_dnd set_quiet set_presence"
            " mutes/list mutes/set ringtones/list ringtones/delete ringtones/rename"
            " privacy/overview privacy/export_my_data"),
        ),
        (
            _ADMIN,
            ("automations/list automations/prepare automations/mark"
            " babyphone_server babyphone_stats/clear"
            " bridge/list bridge/save bridge/delete bridge/send"
            " call_log/clear delete_snapshot door_flow door_settings door_translate"
            " door_visit"
            " door_sign/list door_sign/save door_sign/change"
            " doorbell_setup/options doorbell_setup/test doorbell_setup/save"
            " error_report my_addresses phone/contacts_refresh"
            " privacy/diagnostics read/info read/speak snapshots/clear"
            " tablet_wake/get tablet_wake/save transcript/delete transcripts/clear"
            " translate/message translate/chat_language translate/chat_auto"
            " messenger/transcribe xplora/arrivals xplora/enable"),
        ),
        (
            frozenset({CHAT}),
            ("chat_keys direct_chat_history direct_chat_save direct_chat_meta"
            " direct_chat_consent direct_chat_clear"),
        ),
        (
            frozenset({CALLS}),
            ("screen_share call_offer call_answer call_reject call_end"
            " ice_candidate renegotiate mute_state"
            " conference_join conference_leave get_conferences conference/mute_all"
            " conference/invite_friend conference/join_friend"
            " conference/decline_friend friends/invite friends/accept"
            " friends/add_room friends/update friends/remove"
            " transcript/current transcript/save_external transcript/save_test"
            " transcript_consent transcription"),
        ),
        # chat_message is narrowed further by the state of the sending station
        (
            frozenset({CHAT, CALLS}),
            "chat_message friends/list friends/display friends/control ping_remote",
        ),
        # Own chat for everyone with the chat; messengers need an administrator
        (frozenset({CHAT}), "away_reply/get away_reply/set"),
        (
            frozenset({PHONE}),
            ("phone/config phone/contacts phone/dialing phone/answered phone/hold"
            " phone/transfer phone/transcript/prepare phone/transcript/consent"
            " phone/transcript/save"),
        ),
        (
            frozenset({BABYPHONE}),
            "babyphone babyphone_music babyphone_search babyphone_stats/list",
        ),
        # Releasing, keeping and the settings are checked for administrators
        (frozenset({BABYPHONE}), "dream_post"),
        (
            frozenset({CAMERAS}),
            ("cameras camera_prepare camera_unlock camera_ring camera_history"
            " camera_talk camera_talk_audio"
            " door_sign/call door_sign/messages"),
        ),
        (frozenset({CAMERAS, CALLS}), "save_snapshot"),
        (
            frozenset({CALLS, PHONE, BABYPHONE, CAMERAS}),
            "ice_servers",
        ),
        (
            frozenset({HISTORY}),
            ("call_log/list call_log/delete_own transcript/get transcript/list"
            " transcript/search"),
        ),
        # Written by the card after a call, also without the call log tab
        (frozenset({CALLS, PHONE, HISTORY}), "call_log/add"),
        # With a file name these read a stored protocol, see allows_command
        (
            frozenset({CALLS, PHONE, HISTORY}),
            ("transcript/process brainstorm/extract brainstorm/suggestions"
            " brainstorm/add"),
        ),
        (_WRITING, "stt/info stt/stream"),
        (
            _WRITING | {HISTORY},
            "translate/info translate/text message/targets message/act",
        ),
        (
            frozenset({CHAT, CALLS, XPLORA, MESSENGER}),
            ("messenger/link_preview messenger/star messenger/unstar"
            " messenger/starred/list"),
        ),
        (
            frozenset({MESSENGER}),
            ("messenger/modules messenger/chats messenger/messages messenger/send"
            " messenger/mark_read messenger/subscribe messenger/subscribe_unread"),
        ),
        (
            _ADMIN,
            ("messenger/participants messenger/send_location messenger/send_contact"
            " messenger/send_once_text"
            " messenger/send_sticker messenger/react messenger/edit"
            " messenger/delete_for_all messenger/forward messenger/delete_many"
            " messenger/forward_many messenger/copy_many messenger/reaction_details"
            " messenger/poll_reactions messenger/search messenger/search_all"
            " messenger/media messenger/chat_info messenger/group_update"
            " messenger/group_members messenger/group_admin"
            " messenger/group_member_tag messenger/group_create"
            " messenger/chat_timer_set messenger/chat_timer_get"
            " messenger/calls messenger/call_reject messenger/status_list"
            " messenger/status_send messenger/status_delete"
            " messenger/group_leave messenger/poll_create messenger/poll_vote"
            " messenger/qr messenger/restart_pairing messenger/contacts"
            " messenger/new_chat messenger/typing"
            " messenger/schedule messenger/scheduled messenger/schedule_update"
            " messenger/archive/stats messenger/archive/chats"
            " messenger/archive/search messenger/archive/import_whatsapp"
            " messenger/archive/clear messenger/archived_chats/set"),
        ),
        (
            frozenset({XPLORA}),
            ("xplora/watch_open xplora/threads xplora/subscribe_threads"
            " xplora/mark_read xplora/overview xplora/movement xplora/school_times"
            " xplora/reminders xplora/call_target xplora/messages xplora/send"
            " xplora/phrases xplora/get_media xplora/send_media xplora/action"
            " xplora/delete_message"),
        ),
    ]
    return {
        f"{DOMAIN}/{name}": areas for areas, names in groups for name in names.split()
    }


COMMANDS = _commands()

EVENTS: dict[str, frozenset[str]] = {
    # Closing something must always reach the card
    **dict.fromkeys(
        (
            "access_updated",
            "call_ended",
            "call_rejected",
            "conference_ended",
            "conference_invite_closed",
            "global_reachability",
            "mutes_updated",
            "screen_share_updated",
            "stations_updated",
        ),
        _ALWAYS,
    ),
    **dict.fromkeys(
        (
            "call_answered",
            "call_claimed_by_peer",
            "call_transcript",
            "conference_force_mute",
            "conference_invite",
            "conference_invite_answered",
            "conference_peer_joined",
            "conference_peer_left",
            "conference_state_updated",
            "dial_request",
            "friend_added",
            "ice_candidate",
            "incoming_call",
            "peer_muted",
            "renegotiate",
            "transcript_consent",
            "transcription",
        ),
        frozenset({CALLS}),
    ),
    "friends_changed": frozenset({CALLS, CHAT}),
    "chat_message": frozenset({CALLS, CHAT}),
    "chat_e2ee_consent": frozenset({CHAT}),
    "away_reply_updated": frozenset({CHAT}),
    "chat_auto_reply": frozenset({CHAT}),
    "ai_summary_ready": frozenset({CALLS, PHONE, HISTORY}),
    "transcript_suggestions": frozenset({CALLS, PHONE, HISTORY}),
    "phone_transfer": frozenset({PHONE}),
    "babyphone": frozenset({BABYPHONE}),
    **dict.fromkeys(
        (
            "cameras_updated",
            "door_sign",
            "door_speaker",
            "doorbell_incoming",
            "visit_ring",
        ),
        frozenset({CAMERAS}),
    ),
}

# These actions only end something on the card
_CLOSING = frozenset({"ended", "offline", "stop", "stopped"})


class UserAccess:
    """Answer what a user may do, also while cards stay connected."""

    def __init__(self, manager: SessionManager) -> None:
        """Start without restrictions until the entry is set up."""
        self._manager = manager
        self._stored: dict[str, frozenset[str]] = {}
        self._areas: dict[str, frozenset[str]] = {}
        self._revisions: dict[str, int] = {}
        self._tunnels: dict[str, set[web.WebSocketResponse]] = {}

    def revision(self, user_id: str) -> int:
        """Identify the user's current grants, even after a revoke and regrant."""
        return self._revisions.get(user_id, 0)

    def areas(self, user_id: str | None) -> list[str] | None:
        """Return the allowed areas for the card, None without a restriction."""
        allowed = self._areas.get(user_id) if user_id else None
        return None if allowed is None else [area for area in AREAS if area in allowed]

    def allows(self, user_id: str | None, *areas: str) -> bool:
        """Return True if the user may use at least one of the areas."""
        allowed = self._areas.get(user_id) if user_id else None
        return allowed is None or not allowed.isdisjoint(areas)

    @staticmethod
    def _chat_area(station: StationInfo, message: Mapping[str, Any]) -> str:
        """A message inside a call belongs to the call, all others to the chat."""
        if message.get("direct") or message.get("platform"):
            return CHAT
        return CALLS if station.current_peer_id or station.conference_id else CHAT

    def allows_command(self, user_id: str | None, msg: Mapping[str, Any]) -> bool:
        """Check a WebSocket command. Unknown commands are refused."""
        allowed = self._areas.get(user_id) if user_id else None
        if allowed is None:
            return True
        command = msg["type"]
        areas = COMMANDS.get(command, _ADMIN)
        if areas is _ALWAYS:
            return True
        if command == f"{DOMAIN}/chat_message":
            station = self._manager.get_station(msg["sender_id"])
            return station is not None and self._chat_area(station, msg) in allowed
        if msg.get("filename") and HISTORY in areas:
            # A stored protocol, not the call that has just ended
            return HISTORY in allowed
        return not allowed.isdisjoint(areas)

    def allows_event(self, station: StationInfo, event: Mapping[str, Any]) -> bool:
        """Check an event at the moment of delivery."""
        allowed = self._areas.get(station.user_id) if station.user_id else None
        if allowed is None or station.is_remote:
            return True
        kind = event.get("event_type", "")
        areas = EVENTS.get(kind, _ADMIN)
        if areas is _ALWAYS:
            return True
        if kind == "chat_message":
            return self._chat_area(station, event) in allowed
        if kind in ("babyphone", "door_sign") and event.get("action") in _CLOSING:
            return True
        return not allowed.isdisjoint(areas)

    def station_allows(self, station: StationInfo, area: str) -> bool:
        """Return True if the user of a local station may use the area."""
        return station.is_remote or self.allows(station.user_id, area)

    def require(self, user_id: str | None, *areas: str) -> None:
        """Refuse a service action called by a restricted user."""
        if not self.allows(user_id, *areas):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="area_not_allowed"
            )

    def require_own_station(
        self, user_id: str | None, station: StationInfo | None
    ) -> None:
        """Refuse a restricted user everything but the own devices.

        Without a station the action concerns the whole home.
        """
        if self.areas(user_id) is not None and (
            station is None or station.is_remote or station.user_id != user_id
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="own_station_only"
            )

    # ------------------------------------------------------------- changes
    async def async_update(self, stored: Any) -> None:
        """Take over the saved areas and apply them to open cards at once."""
        self._stored = {
            user_id: frozenset(areas if isinstance(areas, list) else ()) & set(AREAS)
            for user_id, areas in (stored.items() if isinstance(stored, Mapping) else ())
        }
        await self._async_apply()

    async def _async_apply(self) -> None:
        users = await self._manager.hass.auth.async_get_users()
        admins = {user.id for user in users if user.is_admin}
        areas = {
            user_id: allowed
            for user_id, allowed in self._stored.items()
            if user_id not in admins
        }
        old, self._areas = self._areas, areas
        changed = {
            user_id
            for user_id in old.keys() | areas.keys()
            if old.get(user_id) != areas.get(user_id)
        }
        if changed:
            for user_id in changed:
                self._revisions[user_id] = self.revision(user_id) + 1
            self._apply_to_open_cards(changed)

    @callback
    def async_listen(self) -> CALLBACK_TYPE:
        """Follow users who gain or lose administrator rights."""

        async def user_changed(event: Event) -> None:
            if event.data.get("user_id") in self._stored:
                await self._async_apply()

        bus = self._manager.hass.bus
        unsubscribe = [
            bus.async_listen(event, user_changed)
            for event in (EVENT_USER_UPDATED, EVENT_USER_REMOVED)
        ]

        @callback
        def stop() -> None:
            for remove in unsubscribe:
                remove()

        return stop

    def _apply_to_open_cards(self, user_ids: Iterable[str]) -> None:
        """End what is no longer allowed and tell the cards."""
        users = set(user_ids)
        manager = self._manager
        for user_id in users:
            if not self.allows(user_id, PHONE):
                for tunnel in self._tunnels.get(user_id, set()).copy():
                    manager.hass.async_create_task(tunnel.close())
        for station in list(manager._stations.values()):
            if station.is_remote or station.user_id not in users:
                continue
            station_id = station.station_id
            if not self.allows(station.user_id, CALLS):
                if station.conference_id:
                    manager.leave_conference(station_id)
                if (peer_id := station.current_peer_id) is not None:
                    manager.end_call(station_id, reason="not_allowed")
                    manager.send_to_station(
                        station_id,
                        {
                            "event_type": "call_ended",
                            "sender_id": peer_id,
                            "reason": "not_allowed",
                        },
                    )
            if not self.allows(station.user_id, CAMERAS):
                manager.door_signs.release(station_id)
            if not self.allows(station.user_id, BABYPHONE):
                manager.babyphones.stop(station_id)
                manager.babyphones.disconnect(station_id)
            self.send_state(station_id)
        manager.broadcast_station_list()

    def send_state(self, station_id: str) -> None:
        """Tell one card what its user may use."""
        station = self._manager.get_station(station_id)
        if station is None or station.subscription_id is None:
            return
        self._manager.send_to_station(
            station_id,
            {"event_type": "access_updated", **self.card_state(station.user_id)},
        )

    def card_state(self, user_id: str | None) -> dict[str, Any]:
        """Return the areas and the shared settings that depend on them."""
        manager = self._manager
        media = self.allows(user_id, CALLS, PHONE, BABYPHONE, CAMERAS)
        return {
            "areas": self.areas(user_id),
            "ice_servers": manager.get_ice_servers(user_id) if media else [],
            "phone_enabled": manager.phone.enabled and self.allows(user_id, PHONE),
            "room_id": manager.room_id if self.allows(user_id, CALLS) else "",
            "room_name": manager.room_name,
        }

    @callback
    def async_track_tunnel(
        self, user_id: str, tunnel: web.WebSocketResponse
    ) -> CALLBACK_TYPE:
        """Remember an open phone connection, to close it when it is forbidden."""
        self._tunnels.setdefault(user_id, set()).add(tunnel)

        @callback
        def forget() -> None:
            tunnels = self._tunnels.get(user_id, set())
            tunnels.discard(tunnel)
            if not tunnels:
                self._tunnels.pop(user_id, None)

        return forget


def get_access(hass: HomeAssistant) -> UserAccess:
    """Return the shared access rules; they exist before any command does."""
    manager: SessionManager | None = hass.data.get(DOMAIN, {}).get("session_manager")
    # Without a manager nothing is set up yet, and no command does anything
    return manager.access if manager is not None else UserAccess(cast(Any, None))


def async_register_command(hass: HomeAssistant, handler: Callable[..., None]) -> None:
    """Register a WebSocket command that first checks the areas of the user."""

    @functools.wraps(handler)
    @callback
    def checked(
        hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
    ) -> None:
        user = connection.user
        if get_access(hass).allows_command(user.id if user else None, msg):
            handler(hass, connection, msg)
            return
        connection.send_error(
            msg["id"], "area_not_allowed", "Not allowed for this user"
        )

    websocket_api.async_register_command(hass, checked)
