"""Session manager for ChatAssistant calling logic and remote federation."""
from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable
from datetime import timedelta
import hashlib
import hmac
import logging
import secrets
import time
from typing import Any

import aiohttp

from homeassistant.components import websocket_api
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from .announce import async_announce, in_quiet_time, render_text
from .call_media import (
    CALL_MEDIA_KINDS,
    CALL_MEDIA_REMOTE_MAX_BYTES,
    find_media,
    save_media,
)
from .const import (
    CALL_RING_TIMEOUT,
    POLL_PARTNER_WINDOW,
    POLL_QUEUE_MAX,
    POLL_QUEUE_TTL,
    CONF_AI_PROMPT,
    CONF_AI_SUMMARY_ENABLED,
    CONF_SAVE_TRANSCRIPTS,
    CONF_ASYMMETRIC_REVERSE,
    CONF_CF_CLIENT_ID,
    CONF_CF_CLIENT_SECRET,
    CONF_CONVERSATION_AGENT,
    CONF_MY_NABU_URL,
    CONF_ANNOUNCE_CONFERENCE_TEXT,
    CONF_ANNOUNCE_ECHOS,
    CONF_ANNOUNCE_QUIET_FROM,
    CONF_ANNOUNCE_QUIET_TO,
    CONF_ANNOUNCE_TEXT,
    CONF_NOTIFY_SERVICE,
    CONF_SHOW_USER_NAME,
    DEFAULT_ANNOUNCE_CONFERENCE_TEXT,
    DEFAULT_ANNOUNCE_TEXT,
    CONF_REMOTE_ENABLED,
    CONF_REMOTE_NAME,
    CONF_REMOTE_PROVIDER,
    CONF_REMOTE_URL,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_SHARED_SECRET,
    CONF_SIGNAL_ENABLED,
    CONF_SIGNAL_NOTIFY_SERVICE,
    CONF_SIGNAL_RECIPIENT,
    CONF_SIGNAL_SEND_SNAPSHOT,
    CONF_TELEGRAM_CHAT_ID,
    CONF_TELEGRAM_ENABLED,
    CONF_TELEGRAM_SEND_SNAPSHOT,
    CONF_TURN_PASSWORD,
    CONF_TURN_SECRET,
    CONF_TURN_SERVER,
    CONF_TURN_USERNAME,
    CONF_WHATSAPP_ENABLED,
    CONF_WHATSAPP_NOTIFY_SERVICE,
    CONF_WHATSAPP_RECIPIENT,
    CONF_WHATSAPP_SEND_SNAPSHOT,
    DEFAULT_AI_PROMPT,
    LEGACY_AI_PROMPT,
    DEFAULT_REMOTE_NAME,
    DEFAULT_REMOTE_PROVIDER,
    DOMAIN,
    HEADER_AUTH_KEY,
    MODE_VIDEO,
    REMOTE_STATION_PREFIX,
    SNAPSHOT_MAX_BYTES,
    SIGNAL_FRIENDS_UPDATED,
    SIGNAL_STATION_UPDATED,
    SIGNAL_SUMMARY_UPDATED,
    STATUS_CONNECTED,
    STATUS_CONFERENCE,
    STATUS_DND,
    STATUS_IDLE,
    TURN_CREDENTIAL_TTL,
    STATUS_RINGING,
)
from .transcript_index import PREVIEW_LINES, TranscriptIndex
from .transcripts import format_transcript, save_transcript
from .friend_conference import GUEST_CONF_PREFIX, FriendConference, is_virtual
from .friends import (
    FRIEND_STATION_PREFIX,
    INVITE_TTL,
    Friend,
    FriendStore,
    clean_name,
    clean_url,
    decode_invite,
    encode_invite,
)
from .models import CallSession, StationInfo

_LOGGER = logging.getLogger(__name__)

# Characters of a transcript sent to the conversation agent and kept on the sensor
SUMMARY_TRANSCRIPT_MAX = 20000
# What the card's "KI-Assistent" menu asks a conversation agent to do
TRANSCRIPT_ACTIONS: dict[str, str] = {
    "summary": "Fasse das folgende Gespräch kurz und verständlich auf Deutsch zusammen.",
    "tasks": (
        "Liste alle Aufgaben, Termine und Absprachen aus dem folgenden Gespräch "
        "als Stichpunkte auf, jeweils mit wer und bis wann, sofern genannt."
    ),
    "minutes": (
        "Erstelle aus dem folgenden Gespräch ein Protokoll mit den Abschnitten "
        "Teilnehmer, Themen, Beschlüsse und offene Punkte."
    ),
    "translate": "Übersetze das folgende Gespräch vollständig ins Englische.",
}
REMOTE_PARTNER_ID = f"{REMOTE_STATION_PREFIX}partner"
_MEDIA_LOG_LABEL = {"voice": "🎤 Sprachnachricht", "video": "🎬 Video", "audio": "🎵 Audio"}



def turn_rest_credentials(
    secret: str, user_id: str | None, now: float | None = None
) -> dict[str, str]:
    """Time-limited TURN credentials (TURN REST API, coturn use-auth-secret)."""
    expires = int(now if now is not None else time.time()) + TURN_CREDENTIAL_TTL
    username = f"{expires}:{user_id or 'chatassistant'}"
    digest = hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()
    return {"username": username, "credential": base64.b64encode(digest).decode()}

class SessionManager:
    """Coordinates stations, call lifecycles, and signaling dispatch."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize SessionManager."""
        self.hass = hass
        self._stations: dict[str, StationInfo] = {}
        self._sessions: dict[str, CallSession] = {}
        # Friends: saved partner instances, each with its own secret (v2.14.0)
        self.friends = FriendStore(hass)
        self._friends_loaded = False
        self._friend_ping_unsub: CALLBACK_TYPE | None = None
        self._refused_friends: set[str] = set()
        self._conferences: dict[str, set[str]] = {}
        self.fconf = FriendConference(self)

        # Remote Federation Config (Multi-Provider & Relay v2.1.0)
        self.remote_enabled: bool = False
        self.remote_name: str = DEFAULT_REMOTE_NAME
        self.remote_provider: str = DEFAULT_REMOTE_PROVIDER
        self.remote_url: str = ""
        self.shared_secret: str = ""
        self.my_nabu_url: str = ""
        self.room_id: str = ""
        self.room_name: str = "Kumpel (Raum)"
        self.notify_service: str = ""
        self.show_user_name: bool = True
        self.announce_echos: list[str] = []
        self.announce_text: str = DEFAULT_ANNOUNCE_TEXT
        self.announce_conference_text: str = DEFAULT_ANNOUNCE_CONFERENCE_TEXT
        self.announce_quiet_from: str | None = None
        self.announce_quiet_to: str | None = None
        self.cf_client_id: str = ""
        self.cf_client_secret: str = ""
        self.turn_server: str = ""
        self.turn_username: str = ""
        self.turn_password: str = ""
        self.turn_secret: str = ""
        self.asymmetric_reverse: bool = False
        self._asymmetric_poll_queue: dict[str, list[dict[str, Any]]] = {}
        # When the partner (behind CGNAT) last fetched signals from us
        self._partner_polled_at: float = 0.0
        self._poll_partner_online = True
        self._ring_timers: dict[str, CALLBACK_TYPE] = {}
        self._asymmetric_poll_task: asyncio.Task | None = None

        # Telegram Chat Bridge Config
        self.telegram_enabled: bool = False
        self.telegram_chat_id: str = ""
        self.telegram_send_snapshot: bool = True
        self._telegram_unsub: list[Callable[[], None]] = []

        # WhatsApp Chat Bridge Config
        self.whatsapp_enabled: bool = False
        self.whatsapp_notify_service: str = "notify.whatsapp"
        self.whatsapp_recipient: str = ""
        self.whatsapp_send_snapshot: bool = True
        self._whatsapp_unsub: list[Callable[[], None]] = []

        # Signal Chat Bridge Config
        self.signal_enabled: bool = False
        self.signal_notify_service: str = "notify.signal"
        self.signal_recipient: str = ""
        self.signal_send_snapshot: bool = True
        self._signal_unsub: list[Callable[[], None]] = []
        self._generic_msg_unsub: Callable[[], None] | None = None

        # AI Call Summary Config (Assist & LLM)
        self.ai_summary_enabled: bool = True
        self.conversation_agent: str = "conversation.home_assistant"
        self.ai_prompt: str = DEFAULT_AI_PROMPT
        self.last_call_summary: dict[str, Any] = {}
        self._session_transcripts: dict[str, list[dict[str, Any]]] = {}
        self.transcript_index = TranscriptIndex(hass)
        self._warned_builtin_agent = False
        self.save_transcripts: bool = True
        # Everyone who took part in a conference, to hand them its transcript
        self._conference_members: dict[str, set[str]] = {}

    def _get_pair_key(self, a: str, b: str) -> str:
        """Generate consistent dictionary key for two communicating stations."""
        return "_".join(sorted([str(a), str(b)]))

    def update_config(self, options: dict[str, Any]) -> None:
        """Update federation configuration from Options Flow or entry data."""
        self.remote_enabled = options.get(CONF_REMOTE_ENABLED, False)
        self.remote_name = options.get(CONF_REMOTE_NAME, DEFAULT_REMOTE_NAME)
        self.remote_provider = options.get(CONF_REMOTE_PROVIDER, DEFAULT_REMOTE_PROVIDER)
        self.remote_url = (options.get(CONF_REMOTE_URL) or "").strip().rstrip("/")
        self.shared_secret = (options.get(CONF_SHARED_SECRET) or "").strip()
        self.my_nabu_url = (options.get(CONF_MY_NABU_URL) or "").strip().rstrip("/")
        self.room_id = (options.get(CONF_ROOM_ID) or "").strip().lower()
        self.room_name = options.get(CONF_ROOM_NAME, "Kumpel (Raum)")
        self.notify_service = (options.get(CONF_NOTIFY_SERVICE) or "").strip()
        self.show_user_name = bool(options.get(CONF_SHOW_USER_NAME, True))
        for known in self._stations.values():
            known.show_user = self.show_user_name
        echos = options.get(CONF_ANNOUNCE_ECHOS) or []
        self.announce_echos = [echos] if isinstance(echos, str) else list(echos)
        self.announce_text = str(options.get(CONF_ANNOUNCE_TEXT) or DEFAULT_ANNOUNCE_TEXT).strip()
        self.announce_conference_text = str(
            options.get(CONF_ANNOUNCE_CONFERENCE_TEXT) or DEFAULT_ANNOUNCE_CONFERENCE_TEXT
        ).strip()
        self.announce_quiet_from = options.get(CONF_ANNOUNCE_QUIET_FROM) or None
        self.announce_quiet_to = options.get(CONF_ANNOUNCE_QUIET_TO) or None
        self.cf_client_id = (options.get(CONF_CF_CLIENT_ID) or "").strip()
        self.cf_client_secret = (options.get(CONF_CF_CLIENT_SECRET) or "").strip()
        self.turn_server = (options.get(CONF_TURN_SERVER) or "").strip()
        self.turn_username = (options.get(CONF_TURN_USERNAME) or "").strip()
        self.turn_password = (options.get(CONF_TURN_PASSWORD) or "").strip()
        self.turn_secret = (options.get(CONF_TURN_SECRET) or "").strip()
        self.asymmetric_reverse = options.get(CONF_ASYMMETRIC_REVERSE, False)

        self.telegram_enabled = options.get(CONF_TELEGRAM_ENABLED, False)
        self.telegram_chat_id = str(options.get(CONF_TELEGRAM_CHAT_ID) or "").strip()
        self.telegram_send_snapshot = options.get(CONF_TELEGRAM_SEND_SNAPSHOT, True)
        self._setup_telegram_listeners()

        self.whatsapp_enabled = options.get(CONF_WHATSAPP_ENABLED, False)
        self.whatsapp_notify_service = str(options.get(CONF_WHATSAPP_NOTIFY_SERVICE) or "notify.whatsapp").strip()
        self.whatsapp_recipient = str(options.get(CONF_WHATSAPP_RECIPIENT) or "").strip()
        self.whatsapp_send_snapshot = options.get(CONF_WHATSAPP_SEND_SNAPSHOT, True)
        self._setup_whatsapp_listeners()

        self.signal_enabled = options.get(CONF_SIGNAL_ENABLED, False)
        self.signal_notify_service = str(options.get(CONF_SIGNAL_NOTIFY_SERVICE) or "notify.signal").strip()
        self.signal_recipient = str(options.get(CONF_SIGNAL_RECIPIENT) or "").strip()
        self.signal_send_snapshot = options.get(CONF_SIGNAL_SEND_SNAPSHOT, True)
        self._setup_signal_listeners()
        self._setup_generic_listener()

        self.ai_summary_enabled = options.get(CONF_AI_SUMMARY_ENABLED, True)
        self.save_transcripts = options.get(CONF_SAVE_TRANSCRIPTS, True)
        self.conversation_agent = str(options.get(CONF_CONVERSATION_AGENT) or "conversation.home_assistant").strip()
        self.ai_prompt = str(options.get(CONF_AI_PROMPT) or DEFAULT_AI_PROMPT).strip()
        if self.ai_prompt == LEGACY_AI_PROMPT.strip():
            self.ai_prompt = DEFAULT_AI_PROMPT

        self.sync_remote_station()
        if self.remote_enabled and self.remote_url and self.shared_secret:
            self.hass.async_create_task(self.async_ping_remote())

        # Manage asymmetric reverse background polling loop
        if self.asymmetric_reverse and self.remote_enabled and self.remote_url and self.shared_secret:
            if not self._asymmetric_poll_task or self._asymmetric_poll_task.done():
                self._asymmetric_poll_task = self.hass.async_create_background_task(
                    self._async_asymmetric_poll_loop(),
                    name="chatassistant_asymmetric_poll",
                )
        else:
            if self._asymmetric_poll_task and not self._asymmetric_poll_task.done():
                self._asymmetric_poll_task.cancel()
                self._asymmetric_poll_task = None

    def get_my_nabu_url(self) -> str:
        """Retrieve own Nabu Casa or external URL."""
        if self.my_nabu_url:
            return self.my_nabu_url
        try:
            from homeassistant.components import cloud

            if cloud.async_is_logged_in(self.hass):
                url = cloud.async_remote_ui_url(self.hass)
                if url:
                    return url.rstrip("/")
        except Exception as err:  # noqa: BLE001 - cloud is optional
            _LOGGER.debug("Nabu Casa remote URL not available: %s", err)
        return (self.hass.config.external_url or "").rstrip("/")

    def set_station_dnd(self, station_id: str, dnd: bool) -> bool:
        """Update Do-Not-Disturb status for a station."""
        station = self._stations.get(station_id)
        if station:
            station.dnd = dnd
            if dnd and station.status == STATUS_IDLE:
                station.status = STATUS_DND
            elif not dnd and station.status == STATUS_DND:
                station.status = STATUS_IDLE
            self.broadcast_station_list()
            _LOGGER.debug("Station %s DND set to %s", station_id, dnd)
            return True
        return False

    def rename_station(self, station_id: str, name: str) -> bool:
        """Give a local station a new display name."""
        station = self._stations.get(station_id)
        if station is None or station.is_remote:
            return False
        station.name = name
        self.broadcast_station_list()
        _LOGGER.debug("Station %s renamed to %s", station_id, name)
        return True

    def announce_call(
        self,
        caller_name: str,
        target_name: str,
        call_mode: str,
        session_id: str | None = None,
        conference: bool = False,
    ) -> None:
        """Say the call on the chosen Echo devices (v2.13.0)."""
        if not self.announce_echos or in_quiet_time(
            self.announce_quiet_from, self.announce_quiet_to
        ):
            return
        template = self.announce_conference_text if conference else self.announce_text
        message = render_text(
            template,
            {
                "anrufer": caller_name,
                "ziel": target_name,
                "art": "Videoanruf" if call_mode == MODE_VIDEO else "Anruf",
            },
        )

        async def _run() -> None:
            # Answered or declined in the meantime: stay quiet
            session = self._sessions.get(session_id) if session_id else None
            if session_id is not None and (session is None or session.state != STATUS_RINGING):
                return
            await async_announce(self.hass, self.announce_echos, message)

        self.hass.async_create_task(_run())

    async def async_send_push_notification(
        self, caller_name: str, callee_id: str, session_id: str, call_mode: str
    ) -> None:
        """Send actionable mobile push notification when a call arrives."""
        if not self.notify_service:
            return
        parts = self.notify_service.split(".", 1)
        domain = parts[0]
        service = parts[1] if len(parts) > 1 else "notify"
        target_label = "Rundumruf" if callee_id == "all" else (self._stations[callee_id].label if callee_id in self._stations else callee_id)
        try:
            await self.hass.services.async_call(
                domain,
                service,
                {
                    "title": "📞 Eingehender Anruf: ChatAssistant",
                    "message": f"{caller_name} ruft an ({target_label})",
                    "data": {
                        "tag": f"chatassistant_call_{session_id}",
                        "clickAction": "/chatassistant/home",
                        "url": "/chatassistant/home",
                        "actions": [
                            {"action": "open_call", "title": "📹 Anruf öffnen", "uri": "/chatassistant/home"},
                            {"action": "quick_reply_package", "title": "📦 Paket ablegen"},
                            {"action": "reject_call", "title": "🚫 Ablehnen"},
                        ],
                    },
                },
            )
        except Exception as err:
            _LOGGER.warning("Could not send push notification via %s: %s", self.notify_service, err)

    async def async_clear_push_notification(self, session_id: str) -> None:
        """Clear active call notification from mobile device."""
        if not self.notify_service:
            return
        parts = self.notify_service.split(".", 1)
        domain = parts[0]
        service = parts[1] if len(parts) > 1 else "notify"
        try:
            await self.hass.services.async_call(
                domain,
                service,
                {
                    "message": "clear_notification",
                    "data": {
                        "tag": f"chatassistant_call_{session_id}",
                    },
                },
            )
        except Exception as err:  # noqa: BLE001 - any notify service may fail
            _LOGGER.debug("Could not clear the call notification: %s", err)

    def _setup_telegram_listeners(self) -> None:
        """Manage Home Assistant event subscriptions for incoming Telegram events."""
        for unsub in self._telegram_unsub:
            try:
                unsub()
            except ValueError:
                # Listener was already removed
                pass
        self._telegram_unsub.clear()

        if self.telegram_enabled:
            self._telegram_unsub.append(
                self.hass.bus.async_listen("telegram_text", self._async_handle_telegram_text)
            )
            self._telegram_unsub.append(
                self.hass.bus.async_listen("telegram_callback", self._async_handle_telegram_callback)
            )
            _LOGGER.info(
                "ChatAssistant Telegram bridge activated (chat_id: %s)",
                self.telegram_chat_id or "all",
            )

    async def _async_handle_telegram_text(self, event: Event) -> None:
        """Relay incoming text from Telegram to active ChatAssistant stations."""
        if not self.telegram_enabled:
            return
        chat_id = str(event.data.get("chat_id", ""))
        if self.telegram_chat_id and chat_id != self.telegram_chat_id:
            return

        text = event.data.get("text", "")
        from_name = event.data.get("from_first") or "Telegram"
        if not text:
            return

        _LOGGER.debug("Telegram text received from %s", from_name)
        payload = {
            "event_type": "chat_message",
            "sender_id": "telegram",
            "sender_name": f"✈️ {from_name}",
            "text": text,
            "image": None,
            "timestamp": time.time(),
            "is_telegram": True,
            "platform": "telegram",
        }
        for station in self._stations.values():
            if not station.is_remote:
                self.send_to_station(station.station_id, payload)

    async def _async_handle_telegram_callback(self, event: Event) -> None:
        """Handle interactive inline keyboard button press from Telegram."""
        if not self.telegram_enabled:
            return
        chat_id = str(event.data.get("chat_id", ""))
        if self.telegram_chat_id and chat_id != self.telegram_chat_id:
            return

        data = event.data.get("data", "")
        query_id = event.data.get("id")

        if query_id:
            try:
                await self.hass.services.async_call(
                    "telegram_bot",
                    "answer_callback_query",
                    {"callback_query_id": query_id, "message": "Aktion ausgeführt ✓"},
                )
            except Exception as err:
                _LOGGER.debug("Callback query answer error: %s", err)

        if data == "/ca_package":
            reply_msg = "⚡ Schnellantwort via Telegram: Bitte Paket vor der Tür abstellen."
            for station in self._stations.values():
                if not station.is_remote:
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "chat_message",
                            "sender_id": "telegram",
                            "sender_name": "✈️ Telegram (Aktion)",
                            "text": reply_msg,
                            "timestamp": time.time(),
                        },
                    )
        elif data == "/ca_moment":
            reply_msg = "⚡ Schnellantwort via Telegram: Einen Moment bitte, ich komme gleich."
            for station in self._stations.values():
                if not station.is_remote:
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "chat_message",
                            "sender_id": "telegram",
                            "sender_name": "✈️ Telegram (Aktion)",
                            "text": reply_msg,
                            "timestamp": time.time(),
                        },
                    )
        elif data == "/ca_door":
            if not self.telegram_chat_id:
                _LOGGER.warning(
                    "Ignoring Telegram door unlock request: no telegram_chat_id "
                    "configured, so the sender cannot be verified"
                )
                return
            self.hass.bus.async_fire(
                "chatassistant_door_unlock_requested",
                {
                    "source": "telegram",
                    "chat_id": chat_id,
                    "user_id": event.data.get("user_id"),
                },
            )
        elif data == "/ca_end":
            for session in list(self._sessions.values()):
                self.end_call(session.caller_id, reason="telegram")

    async def async_send_telegram_message(self, text: str, sender_name: str = "") -> None:
        """Send an outgoing chat message from ChatAssistant to Telegram."""
        if not self.telegram_enabled:
            return
        try:
            target = (
                [int(self.telegram_chat_id)]
                if self.telegram_chat_id.lstrip("-").isdigit()
                else (self.telegram_chat_id or None)
            )
            msg_text = f"💬 *{sender_name}*: {text}" if sender_name else text
            service_data: dict[str, Any] = {
                "message": msg_text,
                "parse_mode": "markdown",
            }
            if target:
                # 'target' is gone from telegram_bot in HA 2026.12, 'chat_id' works
                # since 2025 (v2.6.1)
                service_data["chat_id"] = target
            await self.hass.services.async_call("telegram_bot", "send_message", service_data)
        except Exception as err:
            _LOGGER.warning("Could not send Telegram message: %s", err)

    async def async_send_telegram_snapshot(
        self, filepath: str, peer_name: str = "Besucher"
    ) -> None:
        """Send visitor photo to Telegram with interactive action buttons."""
        if not self.telegram_enabled or not self.telegram_send_snapshot:
            return
        try:
            target = (
                [int(self.telegram_chat_id)]
                if self.telegram_chat_id.lstrip("-").isdigit()
                else (self.telegram_chat_id or None)
            )
            time_str = time.strftime("%H:%M:%S")
            caption = f"🔔 *Besucher an Station {peer_name}* ({time_str} Uhr)"
            service_data: dict[str, Any] = {
                "file": filepath,
                "caption": caption,
                "parse_mode": "markdown",
                # One string per row, buttons "Text:/data" separated by commas;
                # a list of strings per row is read as (text, data) pairs and
                # failed with "too many values to unpack" (v2.11.49)
                "inline_keyboard": [
                    "📦 Paket ablegen:/ca_package, ⏳ Gleich da:/ca_moment",
                    "🔓 Haustür öffnen:/ca_door, 🚫 Beenden:/ca_end",
                ],
            }
            if target:
                service_data["chat_id"] = target
            # blocking: an error lands in the except below instead of the core log
            await self.hass.services.async_call(
                "telegram_bot", "send_photo", service_data, blocking=True
            )
            _LOGGER.info("Visitor snapshot sent to Telegram (%s)", filepath)
        except Exception as err:
            _LOGGER.warning("Could not send Telegram snapshot: %s", err)

    def _setup_whatsapp_listeners(self) -> None:
        """Manage Home Assistant event subscriptions for incoming WhatsApp events."""
        for unsub in self._whatsapp_unsub:
            try:
                unsub()
            except ValueError:
                # Listener was already removed
                pass
        self._whatsapp_unsub.clear()

        if self.whatsapp_enabled:
            self._whatsapp_unsub.append(
                self.hass.bus.async_listen("whatsapp_text", self._async_handle_whatsapp_text)
            )
            _LOGGER.info(
                "ChatAssistant WhatsApp bridge activated (service: %s, target: %s)",
                self.whatsapp_notify_service,
                self.whatsapp_recipient or "all",
            )

    async def _async_handle_whatsapp_text(self, event: Event) -> None:
        """Relay incoming text from WhatsApp to active ChatAssistant stations."""
        if not self.whatsapp_enabled:
            return
        sender = event.data.get("sender") or event.data.get("from") or event.data.get("phone") or "WhatsApp"
        if self.whatsapp_recipient and str(sender).replace("+", "").replace(" ", "") != self.whatsapp_recipient.replace("+", "").replace(" ", ""):
            _LOGGER.debug("WhatsApp message from non-configured sender ignored: %s", sender)
            return

        text = event.data.get("text") or event.data.get("message") or event.data.get("body", "")
        if not text:
            return

        self.broadcast_chat_message(text=text, sender_name=str(sender), platform="whatsapp")

    def _setup_signal_listeners(self) -> None:
        """Manage Home Assistant event subscriptions for incoming Signal events."""
        for unsub in self._signal_unsub:
            try:
                unsub()
            except ValueError:
                # Listener was already removed
                pass
        self._signal_unsub.clear()

        if self.signal_enabled:
            self._signal_unsub.append(
                self.hass.bus.async_listen("signal_text", self._async_handle_signal_text)
            )
            _LOGGER.info(
                "ChatAssistant Signal bridge activated (service: %s, target: %s)",
                self.signal_notify_service,
                self.signal_recipient or "all",
            )

    async def _async_handle_signal_text(self, event: Event) -> None:
        """Relay incoming text from Signal to active ChatAssistant stations."""
        if not self.signal_enabled:
            return
        sender = event.data.get("sender") or event.data.get("sender_number") or "Signal"
        if self.signal_recipient and str(sender).replace("+", "").replace(" ", "") != self.signal_recipient.replace("+", "").replace(" ", ""):
            _LOGGER.debug("Signal message from non-configured sender ignored: %s", sender)
            return

        text = event.data.get("text") or event.data.get("message", "")
        if not text:
            return

        self.broadcast_chat_message(text=text, sender_name=str(sender), platform="signal")

    def _setup_generic_listener(self) -> None:
        """Listen for generic chatassistant_incoming_message events."""
        if self._generic_msg_unsub:
            try:
                self._generic_msg_unsub()
            except ValueError:
                # Listener was already removed
                pass
            self._generic_msg_unsub = None

        self._generic_msg_unsub = self.hass.bus.async_listen(
            "chatassistant_incoming_message", self._async_handle_generic_incoming
        )

    async def _async_handle_generic_incoming(self, event: Event) -> None:
        """Handle incoming broadcast message event from automation or webhook."""
        text = event.data.get("text") or event.data.get("message")
        if not text:
            return
        # Fired by automations or webhooks: keep it to plain, bounded strings
        text = str(text)[:4000]
        platform = str(event.data.get("platform", "system")).lower()[:32]
        sender = str(event.data.get("sender") or platform.capitalize())[:64]
        self.broadcast_chat_message(text=text, sender_name=sender, platform=platform)

    def broadcast_chat_message(
        self, text: str, sender_name: str = "System", platform: str = "system"
    ) -> None:
        """Broadcast a chat message with platform badge to all active local stations."""
        icon = (
            "🟢 " if platform == "whatsapp"
            else ("🔵 " if platform == "signal"
            else ("✈️ " if platform == "telegram"
            else "⚡ "))
        )
        payload = {
            "event_type": "chat_message",
            "sender_id": platform,
            "sender_name": f"{icon}{sender_name}",
            "text": text,
            "image": None,
            "timestamp": time.time(),
            "platform": platform,
            "is_telegram": platform == "telegram",
            "is_whatsapp": platform == "whatsapp",
            "is_signal": platform == "signal",
        }
        for station in self._stations.values():
            if not station.is_remote:
                self.send_to_station(station.station_id, payload)

    async def async_send_whatsapp_message(self, text: str, sender_name: str = "") -> None:
        """Send an outgoing chat message to WhatsApp."""
        if not self.whatsapp_enabled or not self.whatsapp_notify_service:
            return
        try:
            parts = self.whatsapp_notify_service.strip().split(".", 1)
            domain = parts[0] if len(parts) > 1 else "notify"
            service = parts[1] if len(parts) > 1 else parts[0]
            msg_text = f"💬 *{sender_name}*: {text}" if sender_name else text
            service_data: dict[str, Any] = {"message": msg_text}
            if self.whatsapp_recipient:
                service_data["target"] = self.whatsapp_recipient
            await self.hass.services.async_call(domain, service, service_data)
            _LOGGER.info("Outgoing message dispatched to WhatsApp via %s", self.whatsapp_notify_service)
        except Exception as err:
            _LOGGER.warning("Could not send WhatsApp message: %s", err)

    async def async_send_whatsapp_snapshot(
        self, filepath: str, peer_name: str = "Besucher"
    ) -> None:
        """Send visitor photo to WhatsApp."""
        if not self.whatsapp_enabled or not self.whatsapp_send_snapshot or not self.whatsapp_notify_service:
            return
        try:
            parts = self.whatsapp_notify_service.strip().split(".", 1)
            domain = parts[0] if len(parts) > 1 else "notify"
            service = parts[1] if len(parts) > 1 else parts[0]
            time_str = time.strftime("%H:%M:%S")
            caption = f"🔔 Besucher an Station {peer_name} ({time_str} Uhr)"
            service_data: dict[str, Any] = {
                "message": caption,
                "data": {
                    "image": filepath,
                    "photo": [{"file": filepath}],
                },
            }
            if self.whatsapp_recipient:
                service_data["target"] = self.whatsapp_recipient
            await self.hass.services.async_call(domain, service, service_data)
            _LOGGER.info("Visitor snapshot dispatched to WhatsApp (%s)", filepath)
        except Exception as err:
            _LOGGER.warning("Could not send WhatsApp snapshot: %s", err)

    async def async_send_signal_message(self, text: str, sender_name: str = "") -> None:
        """Send an outgoing chat message to Signal."""
        if not self.signal_enabled or not self.signal_notify_service:
            return
        try:
            parts = self.signal_notify_service.strip().split(".", 1)
            domain = parts[0] if len(parts) > 1 else "notify"
            service = parts[1] if len(parts) > 1 else parts[0]
            msg_text = f"💬 {sender_name}: {text}" if sender_name else text
            service_data: dict[str, Any] = {"message": msg_text}
            if self.signal_recipient:
                service_data["target"] = [self.signal_recipient]
            await self.hass.services.async_call(domain, service, service_data)
            _LOGGER.info("Outgoing message dispatched to Signal via %s", self.signal_notify_service)
        except Exception as err:
            _LOGGER.warning("Could not send Signal message: %s", err)

    async def async_send_signal_snapshot(
        self, filepath: str, peer_name: str = "Besucher"
    ) -> None:
        """Send visitor photo to Signal."""
        if not self.signal_enabled or not self.signal_send_snapshot or not self.signal_notify_service:
            return
        try:
            parts = self.signal_notify_service.strip().split(".", 1)
            domain = parts[0] if len(parts) > 1 else "notify"
            service = parts[1] if len(parts) > 1 else parts[0]
            time_str = time.strftime("%H:%M:%S")
            caption = f"🔔 Besucher an Station {peer_name} ({time_str} Uhr)"
            service_data: dict[str, Any] = {
                "message": caption,
                "data": {
                    "file": filepath,
                },
            }
            if self.signal_recipient:
                service_data["target"] = [self.signal_recipient]
            await self.hass.services.async_call(domain, service, service_data)
            _LOGGER.info("Visitor snapshot dispatched to Signal (%s)", filepath)
        except Exception as err:
            _LOGGER.warning("Could not send Signal snapshot: %s", err)

    async def async_generate_call_summary(
        self,
        transcript: str,
        caller_name: str = "Besucher",
        station_ids: set[str] | None = None,
        is_conference: bool = False,
    ) -> str | None:
        """Generate an AI summary of a conversation using Home Assistant conversation agent."""
        if not self.ai_summary_enabled or not transcript.strip():
            return None
        if len(transcript) > SUMMARY_TRANSCRIPT_MAX:
            # Very long calls: keep the start and the end for the language model
            half = SUMMARY_TRANSCRIPT_MAX // 2
            transcript = f"{transcript[:half]}\n…\n{transcript[-half:]}"

        prompt = (
            self.ai_prompt.replace("{transcript}", transcript)
            if "{transcript}" in self.ai_prompt
            else f"{self.ai_prompt}\n\n{transcript}"
        )
        if self.conversation_agent in ("", "homeassistant", "conversation.home_assistant"):
            # The built-in agent only knows device commands and answers
            # "Kein Bereich mit dem Namen …"; better no summary than that
            if not self._warned_builtin_agent:
                self._warned_builtin_agent = True
                _LOGGER.warning(
                    "AI call summaries need an AI conversation agent; the built-in "
                    "Home Assistant agent is selected. Choose one under ChatAssistant "
                    "→ Configure → AI"
                )
            return None
        service_data: dict[str, Any] = {
            "text": prompt,
            "agent_id": self.conversation_agent,
        }

        try:
            res = await self.hass.services.async_call(
                "conversation",
                "process",
                service_data,
                blocking=True,
                return_response=True,
            )
            summary = ""
            if isinstance(res, dict):
                response_block = res.get("response", {})
                speech_block = response_block.get("speech", {})
                plain_block = speech_block.get("plain", {})
                summary = plain_block.get("speech", "")

            if summary and not summary.startswith("Sorry, I had a problem"):
                _LOGGER.debug("AI call summary generated for %s", caller_name)
                self.last_call_summary = {
                    "summary": summary,
                    "caller": caller_name,
                    "timestamp": time.time(),
                    "transcript": transcript,
                    "agent_used": self.conversation_agent or "default",
                }
                async_dispatcher_send(self.hass, SIGNAL_SUMMARY_UPDATED)

                # Fire bus event for automations. The recorder stores events, so
                # the transcript stays out; it is in the sensor's unrecorded
                # attribute "transcript"
                self.hass.bus.async_fire(
                    f"{DOMAIN}_ai_summary_ready",
                    {
                        "summary": summary,
                        "caller": caller_name,
                        "timestamp": time.time(),
                    },
                )

                # Only the stations that took part get it for their call history;
                # one from the service action reaches every card, not filed under a call
                for station in self._stations.values():
                    if station.is_remote:
                        continue
                    sid = station.station_id
                    if station_ids is not None and sid not in station_ids:
                        continue
                    others = [
                        other.label
                        for pid in (station_ids or ())
                        if pid != sid
                        and (other := self.get_station(pid)) is not None
                    ]
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "ai_summary_ready",
                            "summary": summary,
                            "caller": ", ".join(others) or caller_name,
                            "timestamp": time.time(),
                            "for_call": station_ids is not None,
                            "is_conference": is_conference,
                        },
                    )

                # Forward summary to enabled messenger bridges
                summary_msg = f"✨ *KI-Zusammenfassung ({caller_name})*:\n{summary}"
                if self.telegram_enabled:
                    self.hass.async_create_task(
                        self.async_send_telegram_message(summary_msg)
                    )
                if self.whatsapp_enabled:
                    self.hass.async_create_task(
                        self.async_send_whatsapp_message(summary_msg)
                    )
                if self.signal_enabled:
                    self.hass.async_create_task(
                        self.async_send_signal_message(summary_msg)
                    )

                return summary
        except Exception as err:
            _LOGGER.warning("Could not generate AI call summary: %s", err)
        return None

    def _partner_polling(self) -> bool:
        """True while a partner behind CGNAT fetches its signals from us."""
        return time.time() - self._partner_polled_at < POLL_PARTNER_WINDOW

    def sync_remote_station(self) -> None:
        """Add or remove remote partner in station list based on configuration."""
        if self.remote_enabled and (self.remote_url or self._partner_polling()):
            remote_station = self._stations.get(REMOTE_PARTNER_ID)
            if not remote_station:
                remote_station = StationInfo(
                    station_id=REMOTE_PARTNER_ID,
                    name=self.remote_name,
                    is_remote=True,
                    remote_url=self.remote_url,
                    remote_provider=self.remote_provider,
                    status=STATUS_IDLE,
                    last_seen=time.time(),
                )
                self._stations[REMOTE_PARTNER_ID] = remote_station
            else:
                remote_station.name = self.remote_name
                remote_station.remote_url = self.remote_url
                remote_station.remote_provider = self.remote_provider
                remote_station.is_remote = True
        else:
            self._stations.pop(REMOTE_PARTNER_ID, None)

        self.broadcast_station_list()

    def register_station(
        self,
        station_id: str,
        name: str,
        connection: websocket_api.ActiveConnection,
        dnd: bool = False,
        user_name: str | None = None,
        user_id: str | None = None,
    ) -> StationInfo:
        """Register a new station or reconnect an existing one."""
        old = self._stations.get(station_id)
        if old is not None and not old.is_remote:
            # Reload or crash without a goodbye: end what the old instance
            # left open, or the peers stay "in call" with this station
            if old.conference_id:
                self.leave_conference(station_id)
            if old.current_peer_id:
                self.end_call(station_id, reason="peer_disconnected")
        station = StationInfo(
            station_id=station_id,
            name=name,
            connection=connection,
            last_seen=time.time(),
            is_remote=False,
            dnd=dnd,
            status=STATUS_DND if dnd else STATUS_IDLE,
            user_name=(user_name or "").strip()[:64] or None,
            show_user=self.show_user_name,
            user_id=user_id,
        )
        self._stations[station_id] = station
        _LOGGER.debug("Station registered: %s (%s)", name, station_id)
        self.broadcast_station_list()
        return station

    def unregister_station(
        self,
        station_id: str,
        connection: websocket_api.ActiveConnection | None = None,
    ) -> None:
        """Unregister a station on disconnect.

        With a connection given, only that connection's registration is
        removed, so a closing old tab cannot drop a newer registration.
        """
        if station_id in self._stations and not self._stations[station_id].is_remote:
            station = self._stations[station_id]
            if connection is not None and station.connection is not connection:
                return
            if station.conference_id:
                self.leave_conference(station_id)
            if station.current_peer_id:
                self.end_call(station_id, reason="peer_disconnected")
            del self._stations[station_id]
            _LOGGER.debug("Station unregistered: %s", station_id)
            self.broadcast_station_list()

    def join_conference(
        self, station_id: str, conference_id: str = "hauskonferenz"
    ) -> tuple[bool, list[dict[str, Any]]]:
        """Join a multi-party mesh conference."""
        station = self.get_station(station_id)
        if not station or station.is_remote:
            return False, []

        if station.conference_id and station.conference_id != conference_id:
            self.leave_conference(station_id)

        station.status = STATUS_CONFERENCE
        station.conference_id = conference_id

        if conference_id not in self._conferences:
            self._conferences[conference_id] = set()
        if not self._conferences[conference_id]:
            self.announce_call(station.label, "alle", MODE_VIDEO, conference=True)

        existing_peers = [
            {"peer_id": peer_id, "peer_name": s.label}
            for peer_id in self._conferences[conference_id]
            if (s := self.get_station(peer_id)) and s.status == STATUS_CONFERENCE
        ]
        # Friends from other homes in this conference (v2.17.0)
        guest_peers = self.fconf.guest_peers(conference_id)

        self._conferences[conference_id].add(station_id)
        self._conference_members.setdefault(conference_id, set()).add(station_id)

        for peer in existing_peers:
            self.send_to_station(
                peer["peer_id"],
                {
                    "event_type": "conference_peer_joined",
                    "peer_id": station_id,
                    "peer_name": station.label,
                    "conference_id": conference_id,
                },
            )

        self.broadcast_conference_state(conference_id)
        self.broadcast_station_list()
        _LOGGER.info(
            "Station %s joined conference '%s' (%d participants)",
            station.label,
            conference_id,
            len(self._conferences[conference_id]),
        )
        return True, existing_peers + guest_peers

    def leave_conference(self, station_id: str) -> None:
        """Leave a multi-party mesh conference."""
        station = self.get_station(station_id)
        if not station or not station.conference_id:
            return

        conference_id = station.conference_id
        station.status = STATUS_IDLE
        station.conference_id = None

        if conference_id.startswith(GUEST_CONF_PREFIX):
            # Guest at a friend's conference (v2.17.0)
            self.fconf.guest_left(station_id, conference_id)
            self.broadcast_station_list()
            return

        if conference_id in self._conferences:
            self._conferences[conference_id].discard(station_id)
            remaining_count = len(self._conferences[conference_id])

            for peer_id in self._conferences[conference_id]:
                self.send_to_station(
                    peer_id,
                    {
                        "event_type": "conference_peer_left",
                        "peer_id": station_id,
                        "conference_id": conference_id,
                    },
                )

            if remaining_count and self.save_transcripts:
                # Whoever leaves early gets what was said so far; the others
                # keep going and everyone gets the whole one at the end
                entries = list(self._session_transcripts.get(f"conf:{conference_id}", []))
                if entries:
                    self.hass.async_create_task(
                        self._async_save_transcript(
                            entries,
                            {station_id},
                            "Hauskonferenz",
                            f"{self._conference_title(conference_id)} (bis zum Verlassen)",
                            is_conference=True,
                            partial=True,
                        )
                    )

            self.fconf.host_participant_left(conference_id, station_id, remaining_count == 0)
            if remaining_count == 0:
                del self._conferences[conference_id]
                members = self._conference_members.pop(conference_id, set())
                self._finish_transcript(
                    f"conf:{conference_id}",
                    members | {station_id},
                    "Hauskonferenz",
                    self._conference_title(conference_id),
                )

        self.broadcast_conference_state(conference_id)
        self.broadcast_station_list()
        _LOGGER.info("Station %s left conference '%s'", station.label, conference_id)

    def broadcast_conference_state(self, conference_id: str) -> None:
        """Notify all registered local stations about conference activity."""
        participants = len(self._conferences.get(conference_id, set()))
        payload = {
            "event_type": "conference_state_updated",
            "conference_id": conference_id,
            "participants": participants,
            "active": participants > 0,
        }
        for s in self._stations.values():
            if not s.is_remote:
                self.send_to_station(s.station_id, payload)

    def set_station_subscription(self, station_id: str, sub_id: int) -> None:
        """Store the event subscription ID for push messages."""
        if station_id in self._stations:
            self._stations[station_id].subscription_id = sub_id
            self.send_to_station(
                station_id,
                {
                    "event_type": "stations_updated",
                    "stations": self.list_stations(self._stations[station_id].user_id),
                },
            )

    def get_station(self, station_id: str) -> StationInfo | None:
        """Retrieve station info by ID."""
        return self._stations.get(station_id)

    def list_stations(self, user_id: str | None = None) -> list[dict[str, Any]]:
        """List the stations a user may see; personal friends only for their owner."""
        return [s.to_dict() for s in self._stations.values() if s.visible_to(user_id)]

    def send_to_station(self, station_id: str, event_data: dict[str, Any]) -> bool:
        """Deliver a signaling event directly to a local station's WebSocket."""
        station = self._stations.get(station_id)
        if not station or station.is_remote or station.subscription_id is None:
            return False
        if station.connection is None:
            return False
        station.connection.send_message(
            websocket_api.event_message(station.subscription_id, event_data)
        )
        return True

    def broadcast_station_list(self) -> None:
        """Broadcast updated station directory and notify HA entity platform."""
        by_user: dict[str | None, list[dict[str, Any]]] = {}
        for station in self._stations.values():
            if not station.is_remote and station.subscription_id is not None and station.connection:
                if station.user_id not in by_user:
                    by_user[station.user_id] = self.list_stations(station.user_id)
                station.connection.send_message(
                    websocket_api.event_message(
                        station.subscription_id,
                        {"event_type": "stations_updated", "stations": by_user[station.user_id]},
                    )
                )

        async_dispatcher_send(self.hass, SIGNAL_STATION_UPDATED)

    async def _async_send_chat_remote(
        self,
        sender_id: str,
        text: str | None,
        image: str | None,
        media: dict[str, Any] | None,
        timestamp: float,
        target_url: str | None,
    ) -> None:
        """Send a chat message to the paired Home Assistant; files go inline."""
        payload: dict[str, Any] = {
            "sender_id": sender_id,
            "text": text,
            "image": image,
            "timestamp": timestamp,
        }
        if media:
            found = await self.hass.async_add_executor_job(find_media, self.hass, media["id"])
            if found is None or found[1].size > CALL_MEDIA_REMOTE_MAX_BYTES:
                _LOGGER.warning("Call media too large or gone, not sent to the partner")
                return
            data = await self.hass.async_add_executor_job(found[0].read_bytes)
            payload["media"] = {
                "kind": media["kind"],
                "mime": media["mime"],
                "name": media.get("name") or "",
                "duration": media.get("duration"),
                "data": base64.b64encode(data).decode(),
            }
        await self.async_send_to_remote(
            "chat_message", payload, target_url=target_url, timeout=120 if media else 12
        )

    async def async_send_to_remote(
        self,
        action: str,
        payload: dict[str, Any],
        target_url: str | None = None,
        timeout: float = 12,
    ) -> dict[str, Any] | None:
        """Deliver signaling event via HTTPS to remote endpoint (Nabu Casa, Cloudflare, Tailscale)."""
        queueable = action not in ("ping", "poll_signals")
        url_base = (target_url or self.remote_url).rstrip("/")
        friend = self.friends.by_url(url_base) if url_base else None
        if friend is not None:
            # A friend has its own secret and never polls (v2.14.0)
            return await self._async_post_remote(
                url_base, friend.secret, action, payload, timeout, queueable=False
            )
        if queueable and self._partner_polling():
            # The partner cannot be reached directly but fetches its signals
            # from us every few seconds: hand them over through the queue.
            self._queue_partner_signal(action, payload)
            return {"status": "queued"}
        if not url_base:
            _LOGGER.warning("No remote URL configured to send action '%s'", action)
            return None
        return await self._async_post_remote(
            url_base, self.shared_secret, action, payload, timeout, queueable
        )

    async def _async_post_remote(
        self,
        url_base: str,
        secret: str,
        action: str,
        payload: dict[str, Any],
        timeout: float,
        queueable: bool,
        quiet: bool = False,
    ) -> dict[str, Any] | None:
        """POST one signal to a partner's remote_signal endpoint."""
        log = _LOGGER.debug if quiet else _LOGGER.warning
        endpoint = f"{url_base}/api/chatassistant/remote_signal"
        headers = {
            "Content-Type": "application/json",
            HEADER_AUTH_KEY: secret,
        }
        # Cloudflare Access keys belong to the configured partner only
        if self.cf_client_id and self.cf_client_secret and url_base == self.remote_url:
            headers["CF-Access-Client-Id"] = self.cf_client_id
            headers["CF-Access-Client-Secret"] = self.cf_client_secret

        body = {
            "action": action,
            "secret": secret,
            "sender_nabu_url": self.get_my_nabu_url(),
            "remote_provider": self.remote_provider,
            **payload,
        }

        session = async_get_clientsession(self.hass)
        try:
            async with session.post(
                endpoint, json=body, headers=headers, timeout=timeout
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                if resp.status == 401:
                    log("Remote signal '%s' to %s was refused (401)", action, endpoint)
                    return {"status": "unauthorized"}
                log(
                    "Remote signal '%s' to %s returned HTTP %d",
                    action,
                    endpoint,
                    resp.status,
                )
                # 502/530 from Cloudflare or Nabu Casa: the partner is offline,
                # keep the signal for its next poll like a network error
                if self.asymmetric_reverse and queueable:
                    self._queue_partner_signal(action, payload)
        except Exception as err:  # noqa: BLE001 - network errors of any kind
            if action == "poll_signals":
                # The poll loop retries every few seconds; log only on state change
                if self._poll_partner_online:
                    _LOGGER.warning(
                        "Remote partner %s unreachable for polling: %s", endpoint, err
                    )
                self._poll_partner_online = False
                return None
            log(
                "Failed to send remote signal '%s' to %s: %s",
                action,
                endpoint,
                err,
            )
            if self.asymmetric_reverse and queueable:
                self._queue_partner_signal(action, payload)
        return None

    def _queue_partner_signal(self, action: str, payload: dict[str, Any]) -> None:
        """Buffer a signal for the polling partner (bounded, expiring)."""
        queue = self._asymmetric_poll_queue.setdefault(REMOTE_PARTNER_ID, [])
        session_id = payload.get("session_id")
        if action in ("call_end", "call_reject") and session_id:
            # The call is over: drop everything still pending for it
            queue[:] = [sig for sig in queue if sig.get("session_id") != session_id]
        queue.append({"action": action, **payload, "_queued_at": time.time()})
        del queue[:-POLL_QUEUE_MAX]

    def _pop_partner_signals(self, station_id: str) -> list[dict[str, Any]]:
        """Return queued, not yet expired signals for a polling partner."""
        cutoff = time.time() - POLL_QUEUE_TTL
        return [
            {k: v for k, v in sig.items() if k != "_queued_at"}
            for sig in self._asymmetric_poll_queue.pop(station_id, [])
            if sig.get("_queued_at", 0) >= cutoff
        ]

    async def async_ping_remote(self) -> bool:
        """Check if remote partner instance is reachable."""
        if self._partner_polling():
            # The partner polls us, so it is online even if we cannot reach it
            return True
        res = await self.async_send_to_remote(
            "ping",
            {
                "sender_id": "system",
                "sender_name": self.hass.config.location_name or "Home Assistant",
            },
        )
        remote_station = self._stations.get(REMOTE_PARTNER_ID)
        if res and res.get("status") == "ok":
            if remote_station:
                remote_station.last_seen = time.time()
                remote_station.status = STATUS_IDLE
            self.broadcast_station_list()
            return True

        if remote_station:
            remote_station.last_seen = 0.0
        self.broadcast_station_list()
        return False

    def initiate_call_offer(
        self,
        caller_id: str,
        callee_id: str,
        call_mode: str,
        sdp: dict[str, Any],
    ) -> tuple[bool, str]:
        """Handle a call offer from caller to callee (local, remote, or broadcast 'all')."""
        caller = self.get_station(caller_id)
        if is_virtual(callee_id):
            ok = self.fconf.send_signal(caller_id, callee_id, "offer", {"sdp": sdp})
            return (True, f"conf_{caller_id}_{callee_id}") if ok else (False, "Gast nicht erreichbar.")

        if callee_id == "all":
            idle_stations = [
                s
                for s in self._stations.values()
                if not s.is_remote
                and s.station_id != caller_id
                and s.status == STATUS_IDLE
                and not s.dnd
            ]
            if not idle_stations:
                return False, "Keine anderen Stationen online oder alle besetzt."

            session_id = f"call_{caller_id}_all_{int(time.time())}"
            session = CallSession(
                session_id=session_id,
                caller_id=caller_id,
                callee_id="all",
                call_mode=call_mode,
                state=STATUS_RINGING,
                created_at=time.time(),
            )
            self._sessions[session_id] = session

            if caller:
                caller.status = STATUS_RINGING
                caller.current_peer_id = "all"

            for s in idle_stations:
                s.status = STATUS_RINGING
                s.current_peer_id = caller_id
                self.send_to_station(
                    s.station_id,
                    {
                        "event_type": "incoming_call",
                        "session_id": session_id,
                        "caller_id": caller_id,
                        "caller_name": f"{caller.label if caller else caller_id} (Rundumruf)",
                        "call_mode": call_mode,
                        "sdp": sdp,
                        "is_broadcast": True,
                    },
                )

            self.hass.bus.async_fire(
                f"{DOMAIN}_call_event",
                {
                    "action": "broadcast_incoming_call",
                    "caller_id": caller_id,
                    "caller_name": caller.label if caller else caller_id,
                    "call_mode": call_mode,
                },
            )
            if self.notify_service:
                self.hass.async_create_task(
                    self.async_send_push_notification(
                        caller.label if caller else caller_id, "all", session_id, call_mode
                    )
                )
            self.announce_call(
                caller.label if caller else caller_id, "alle", call_mode, session_id
            )
            self.broadcast_station_list()
            self._start_ring_timer(caller_id, session_id)
            return True, session_id

        if callee_id == caller_id:
            # A station would ring itself and stay "busy" until the timeout
            return False, "Eine Station kann sich nicht selbst anrufen."

        callee = self.get_station(callee_id)

        if not callee or not callee.visible_to(caller.user_id if caller else None):
            return False, f"Zielstation '{callee_id}' ist nicht erreichbar."

        # Check for multi-party conference mesh calling
        is_conference = (
            caller
            and caller.status == STATUS_CONFERENCE
            and callee.status == STATUS_CONFERENCE
            and caller.conference_id
            and caller.conference_id == callee.conference_id
        )

        if not is_conference and callee.status != STATUS_IDLE:
            return False, f"Zielstation '{callee_id}' ist momentan besetzt."

        if is_conference:
            self.send_to_station(
                callee.station_id,
                {
                    "event_type": "incoming_call",
                    "session_id": f"conf_{caller_id}_{callee_id}",
                    "caller_id": caller_id,
                    "caller_name": caller.label if caller else caller_id,
                    "call_mode": call_mode,
                    "sdp": sdp,
                    "is_conference": True,
                    "conference_id": caller.conference_id,
                },
            )
            return True, f"conf_{caller_id}_{callee_id}"

        session_id = f"call_{caller_id}_{callee_id}_{int(time.time())}"
        session = CallSession(
            session_id=session_id,
            caller_id=caller_id,
            callee_id=callee_id,
            call_mode=call_mode,
            state=STATUS_RINGING,
            created_at=time.time(),
            is_remote=callee.is_remote,
            remote_url=callee.remote_url if callee.is_remote else None,
        )
        self._sessions[session_id] = session

        if caller:
            caller.status = STATUS_RINGING
            caller.current_peer_id = callee_id
        callee.status = STATUS_RINGING
        callee.current_peer_id = caller_id

        # Fire HA Bus Event for Automations
        self.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "incoming_call",
                "caller_id": caller_id,
                "caller_name": caller.label if caller else caller_id,
                "callee_id": callee_id,
                "callee_name": callee.label,
                "call_mode": call_mode,
                "is_remote": callee.is_remote,
            },
        )
        if self.notify_service:
            self.hass.async_create_task(
                self.async_send_push_notification(
                    caller.label if caller else caller_id, callee_id, session_id, call_mode
                )
            )
        if not callee.is_remote:
            self.announce_call(
                caller.label if caller else caller_id, callee.label, call_mode, session_id
            )

        if callee.is_remote:
            # Deliver call offer to remote partner via HTTPS
            self.hass.async_create_task(
                self.async_send_to_remote(
                    "call_offer",
                    {
                        "session_id": session_id,
                        "caller_id": caller_id,
                        "caller_name": caller.label if caller else caller_id,
                        "call_mode": call_mode,
                        "sdp": sdp,
                    },
                    target_url=callee.remote_url,
                )
            )
        else:
            # Local delivery
            self.send_to_station(
                callee_id,
                {
                    "event_type": "incoming_call",
                    "session_id": session_id,
                    "caller_id": caller_id,
                    "caller_name": caller.label if caller else caller_id,
                    "call_mode": call_mode,
                    "sdp": sdp,
                },
            )

        self.broadcast_station_list()
        self._start_ring_timer(caller_id, session_id)
        return True, session_id

    def accept_call(
        self,
        callee_id: str,
        caller_id: str,
        accepted_mode: str,
        sdp: dict[str, Any],
    ) -> bool:
        """Handle call acceptance by callee (local or remote caller)."""
        if is_virtual(caller_id):
            return self.fconf.send_signal(callee_id, caller_id, "answer", {"sdp": sdp})
        callee = self.get_station(callee_id)
        caller = self.get_station(caller_id)

        if not caller and caller_id != REMOTE_PARTNER_ID:
            return False

        # Multi-party conference mesh answer
        is_conference = (
            caller
            and callee
            and caller.status == STATUS_CONFERENCE
            and callee.status == STATUS_CONFERENCE
            and caller.conference_id
            and caller.conference_id == callee.conference_id
        )

        if is_conference:
            self.send_to_station(
                caller_id,
                {
                    "event_type": "call_answered",
                    "callee_id": callee_id,
                    "accepted_mode": accepted_mode,
                    "sdp": sdp,
                    "is_conference": True,
                    "conference_id": caller.conference_id,
                },
            )
            return True

        if (
            caller
            and not caller.is_remote
            and (
                caller.current_peer_id not in (callee_id, "all")
                or (
                    caller.current_peer_id == "all"
                    and (callee is None or callee.current_peer_id != caller_id)
                )
            )
        ):
            # The caller hung up or another station took a ring-all call
            if callee and callee.current_peer_id == caller_id:
                callee.status = STATUS_IDLE
                callee.current_peer_id = None
                self.broadcast_station_list()
            return False

        self._cancel_ring_timer(caller_id)
        if caller and (caller.current_peer_id == "all" or caller.is_remote):
            if not caller.is_remote:
                caller.current_peer_id = callee_id
            for s in self._stations.values():
                if (
                    not s.is_remote
                    and s.station_id != callee_id
                    and s.current_peer_id == caller_id
                    and s.status == STATUS_RINGING
                ):
                    s.status = STATUS_IDLE
                    s.current_peer_id = None
                    self.send_to_station(
                        s.station_id,
                        {
                            "event_type": "call_claimed_by_peer",
                            "caller_id": caller_id,
                            "claimed_by": callee_id,
                            "claimed_by_name": callee.label if callee else callee_id,
                        },
                    )

        if callee:
            callee.status = STATUS_CONNECTED
            callee.current_peer_id = caller_id
        if caller:
            caller.status = STATUS_CONNECTED
            caller.current_peer_id = callee_id

        self.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "call_connected",
                "caller_id": caller_id,
                "callee_id": callee_id,
                "call_mode": accepted_mode,
            },
        )

        if caller and caller.is_remote:
            self.hass.async_create_task(
                self.async_send_to_remote(
                    "call_answer",
                    {
                        "callee_id": callee_id,
                        "callee_name": callee.label if callee else callee_id,
                        "accepted_mode": accepted_mode,
                        "sdp": sdp,
                    },
                    target_url=caller.remote_url,
                )
            )
        else:
            self.send_to_station(
                caller_id,
                {
                    "event_type": "call_answered",
                    "callee_id": callee_id,
                    "accepted_mode": accepted_mode,
                    "sdp": sdp,
                },
            )

        self.broadcast_station_list()
        return True

    def reject_call(
        self, callee_id: str, caller_id: str, reason: str = "declined"
    ) -> None:
        """Handle call rejection by callee."""
        if is_virtual(caller_id):
            return
        callee = self.get_station(callee_id)
        caller = self.get_station(caller_id)
        if caller and caller.current_peer_id == callee_id:
            self._cancel_ring_timer(caller_id)

        if caller and caller.current_peer_id == "all":
            if callee:
                callee.status = STATUS_IDLE
                callee.current_peer_id = None
            other_ringing = any(
                s.current_peer_id == caller_id and s.status == STATUS_RINGING
                for s in self._stations.values()
            )
            if not other_ringing:
                caller.status = STATUS_IDLE
                caller.current_peer_id = None
                self.send_to_station(
                    caller_id,
                    {
                        "event_type": "call_rejected",
                        "callee_id": "all",
                        "reason": "all_declined",
                    },
                )
            self.broadcast_station_list()
            return

        if caller and caller.is_remote and any(
            s.station_id != callee_id
            and not s.is_remote
            and s.current_peer_id == caller_id
            and s.status == STATUS_RINGING
            for s in self._stations.values()
        ):
            # Partner call still rings elsewhere: only this station declines
            if callee and callee.current_peer_id == caller_id:
                callee.status = STATUS_IDLE
                callee.current_peer_id = None
            self.broadcast_station_list()
            return
        if callee and callee.current_peer_id == caller_id:
            callee.status = STATUS_IDLE
            callee.current_peer_id = None
        if caller and not caller.is_remote and caller.current_peer_id != callee_id:
            # Stale reject (caller already talks to someone else): ignore
            self.broadcast_station_list()
            return
        if caller:
            caller.status = STATUS_IDLE
            caller.current_peer_id = None

        if caller and caller.is_remote:
            self.hass.async_create_task(
                self.async_send_to_remote(
                    "call_reject",
                    {
                        "callee_id": callee_id,
                        "reason": reason,
                    },
                    target_url=caller.remote_url,
                )
            )
        elif caller:
            self.send_to_station(
                caller_id,
                {
                    "event_type": "call_rejected",
                    "callee_id": callee_id,
                    "reason": reason,
                },
            )

        self.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "call_rejected",
                "caller_id": caller_id,
                "callee_id": callee_id,
                "reason": reason,
            },
        )

        # Trigger AI summary if transcript was recorded (e.g. voicemail message)
        callee = self.get_station(callee_id)
        self._finish_transcript(
            self._get_pair_key(caller_id, callee_id),
            {caller_id, callee_id},
            caller.label if caller else caller_id,
            f"Gespräch {caller.label if caller else caller_id} ↔ "
            f"{callee.label if callee else callee_id}",
        )

        self.broadcast_station_list()

    def _start_ring_timer(self, caller_id: str, session_id: str) -> None:
        """End an unanswered call after CALL_RING_TIMEOUT seconds."""
        self._cancel_ring_timer(caller_id)

        @callback
        def _ring_timeout(_now: Any) -> None:
            self._ring_timers.pop(caller_id, None)
            caller = self.get_station(caller_id)
            if session_id not in self._sessions or (
                caller and caller.status != STATUS_RINGING
            ):
                return
            _LOGGER.debug("Call %s not answered, ending it", session_id)
            if caller and not caller.is_remote:
                self.send_to_station(
                    caller_id,
                    {
                        "event_type": "call_ended",
                        "sender_id": caller_id,
                        "reason": "no_answer",
                    },
                )
            self.end_call(caller_id, reason="no_answer")

        self._ring_timers[caller_id] = async_call_later(
            self.hass, CALL_RING_TIMEOUT, _ring_timeout
        )

    def _start_remote_ring_timer(self, rid: str = REMOTE_PARTNER_ID) -> None:
        """Stop ringing for a partner call whose hangup never arrived."""
        self._cancel_ring_timer(rid)

        @callback
        def _remote_ring_timeout(_now: Any) -> None:
            self._ring_timers.pop(rid, None)
            ringing = [
                s
                for s in self._stations.values()
                if not s.is_remote
                and s.status == STATUS_RINGING
                and s.current_peer_id == rid
            ]
            if not ringing:
                return
            _LOGGER.debug("Partner call not answered, ending it")
            for station in ringing:
                station.status = STATUS_IDLE
                station.current_peer_id = None
                self.send_to_station(
                    station.station_id,
                    {
                        "event_type": "call_ended",
                        "sender_id": rid,
                        "reason": "no_answer",
                    },
                )
            remote = self.get_station(rid)
            if remote:
                remote.status = STATUS_IDLE
            self.hass.async_create_task(
                self.async_send_to_remote(
                    "call_reject",
                    {"callee_id": rid, "reason": "no_answer"},
                    target_url=remote.remote_url if remote else None,
                )
            )
            self.broadcast_station_list()

        # A little longer than the partner's own timeout, which normally wins
        self._ring_timers[rid] = async_call_later(
            self.hass, CALL_RING_TIMEOUT + 15, _remote_ring_timeout
        )

    def _cancel_ring_timer(self, station_id: str) -> None:
        """Cancel a pending ring timeout."""
        if unsub := self._ring_timers.pop(station_id, None):
            unsub()

    def _drop_sessions(self, station_id: str) -> None:
        """Forget call sessions a station took part in."""
        for session_id, session in list(self._sessions.items()):
            if station_id in (session.caller_id, session.callee_id):
                del self._sessions[session_id]

    def end_call(self, client_id: str, reason: str = "hangup") -> None:
        """Terminate call for station and its peer (local or remote)."""
        self._cancel_ring_timer(client_id)
        self._drop_sessions(client_id)
        station = self.get_station(client_id)
        if not station or not station.current_peer_id:
            if station:
                station.status = STATUS_IDLE
            self.broadcast_station_list()
            return

        peer_id = station.current_peer_id
        if peer_id == "all":
            # Unanswered ring-all call: release every station still ringing
            self._session_transcripts.pop(self._get_pair_key(client_id, "all"), None)
            station.status = STATUS_IDLE
            station.current_peer_id = None
            for other in self._stations.values():
                if other.current_peer_id == client_id and not other.is_remote:
                    other.status = STATUS_IDLE
                    other.current_peer_id = None
                    self.send_to_station(
                        other.station_id,
                        {
                            "event_type": "call_ended",
                            "sender_id": client_id,
                            "reason": reason,
                        },
                    )
            self.broadcast_station_list()
            return
        peer = self.get_station(peer_id)

        station.status = STATUS_IDLE
        station.current_peer_id = None

        if peer and not peer.is_remote and peer.current_peer_id != client_id:
            # The peer already moved on (e.g. took another call): leave it
            peer = None
        if peer:
            self._cancel_ring_timer(peer_id)
            peer.status = STATUS_IDLE
            peer.current_peer_id = None

            if peer.is_remote:
                self.hass.async_create_task(
                    self.async_send_to_remote(
                        "call_end",
                        {
                            "sender_id": client_id,
                            "reason": reason,
                        },
                        target_url=peer.remote_url,
                    )
                )
            else:
                self.send_to_station(
                    peer_id,
                    {
                        "event_type": "call_ended",
                        "sender_id": client_id,
                        "reason": reason,
                    },
                )

        self.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "call_ended",
                "station_id": client_id,
                "peer_id": peer_id,
                "reason": reason,
            },
        )

        # Trigger AI summary if conversation transcript was accumulated
        me = self.get_station(client_id)
        self._finish_transcript(
            self._get_pair_key(client_id, peer_id),
            {client_id, peer_id},
            peer.label if peer else peer_id,
            f"Gespräch {me.label if me else client_id} ↔ "
            f"{peer.label if peer else peer_id}",
        )

        self.broadcast_station_list()

    def _in_call(self, sender_id: str) -> bool:
        """Only lines spoken or typed during a call or conference are kept."""
        station = self.get_station(sender_id)
        return bool(station and (station.conference_id or station.current_peer_id))

    @staticmethod
    def _conference_title(conference_id: str) -> str:
        """Readable name of a conference for transcript titles."""
        if conference_id.lower() == "hauskonferenz":
            return "Hauskonferenz"
        return f"Konferenz {conference_id}"

    def current_transcript(self, station_id: str) -> list[dict[str, Any]] | None:
        """Return the lines of the call a station is in so far, or None."""
        station = self.get_station(station_id)
        if station is None or not self._in_call(station_id):
            return None
        key = self._transcript_key(station_id, station.current_peer_id or "all")
        return [dict(entry) for entry in self._session_transcripts.get(key, [])]

    async def async_process_transcript(
        self, transcript: str, action: str, prompt: str = "", agent_id: str = ""
    ) -> str:
        """Let a conversation agent work on a transcript and return its answer."""
        if not transcript.strip():
            raise HomeAssistantError("Das Protokoll ist leer.")
        if len(transcript) > SUMMARY_TRANSCRIPT_MAX:
            half = SUMMARY_TRANSCRIPT_MAX // 2
            transcript = f"{transcript[:half]}\n…\n{transcript[-half:]}"
        if action == "custom":
            task = prompt.strip()
            if not task:
                raise HomeAssistantError("Bitte eine Frage oder Anweisung eingeben.")
        else:
            task = TRANSCRIPT_ACTIONS[action]
        service_data: dict[str, Any] = {
            "text": (
                f"{task}\n\nAntworte nur mit dem Ergebnis, ohne Rückfragen."
                f"\n\nGesprächsprotokoll:\n{transcript}"
            )
        }
        agent = agent_id.strip() or self.conversation_agent
        if agent in ("", "homeassistant", "conversation.home_assistant"):
            raise HomeAssistantError(
                "Der eingebaute Home-Assistant-Assistent kann keine Texte auswerten. "
                "Bitte einen KI-Assistenten (z. B. Google AI, OpenAI, Anthropic) "
                "installieren oder auswählen."
            )
        service_data["agent_id"] = agent
        res = await self.hass.services.async_call(
            "conversation",
            "process",
            service_data,
            blocking=True,
            return_response=True,
        )
        response = res.get("response", {}) if isinstance(res, dict) else {}
        answer = str(response.get("speech", {}).get("plain", {}).get("speech", ""))
        if response.get("response_type") == "error" or not answer.strip():
            raise HomeAssistantError(
                answer.strip() or "Der KI-Assistent hat keine Antwort geliefert."
            )
        return answer.strip()

    def _transcript_key(self, sender_id: str, target_id: str) -> str:
        """Where a line of a call belongs: the pair, or the whole conference."""
        station = self.get_station(sender_id)
        if station and station.conference_id:
            return f"conf:{station.conference_id}"
        if (
            target_id == "all"
            and station
            and station.current_peer_id not in (None, "all")
        ):
            # Ring-all call that someone picked up: file it under that pair
            target_id = station.current_peer_id
        return self._get_pair_key(sender_id, target_id)

    @callback
    def _finish_transcript(
        self,
        key: str,
        station_ids: set[str],
        peer_name: str,
        title: str,
    ) -> None:
        """Hand over what was said in a finished call: file, stations, summary."""
        entries = self._session_transcripts.pop(key, [])
        if not entries:
            return
        if self.ai_summary_enabled:
            full_transcript = "\n".join(
                f"{entry['sender']}: {entry['text']}" for entry in entries
            )
            self.hass.async_create_task(
                self.async_generate_call_summary(
                    full_transcript,
                    peer_name,
                    set(station_ids),
                    is_conference=key.startswith("conf:"),
                )
            )
        if self.save_transcripts:
            self.hass.async_create_task(
                self._async_save_transcript(
                    entries,
                    station_ids,
                    peer_name,
                    title,
                    is_conference=key.startswith("conf:"),
                )
            )

    async def _async_save_transcript(
        self,
        entries: list[dict[str, Any]],
        station_ids: set[str],
        peer_name: str,
        title: str,
        is_conference: bool = False,
        partial: bool = False,
    ) -> None:
        """Write the transcript file and tell the stations where it is."""
        text = format_transcript(title, entries)
        try:
            filename = await self.hass.async_add_executor_job(
                save_transcript, self.hass, text
            )
        except OSError as err:
            _LOGGER.warning("Could not save call transcript: %s", err)
            return
        names = {
            sid: (st.label if (st := self.get_station(sid)) else sid)
            for sid in station_ids
        }
        await self.transcript_index.async_add(
            {
                "filename": filename,
                "title": title,
                "started": entries[0].get("time") or time.time(),
                "ended": time.time(),
                "lines": len(entries),
                "names": sorted({str(e.get("sender", "")) for e in entries} - {""}),
                "station_ids": sorted(station_ids),
                "conference": is_conference,
                "partial": partial,
                "preview": [
                    f"{e.get('sender', '?')}: {e.get('text', '')}"
                    for e in entries[:PREVIEW_LINES]
                ],
            }
        )
        for sid in station_ids:
            station = self.get_station(sid)
            if station is None or station.is_remote:
                continue
            others = [n for other, n in names.items() if other != sid]
            self.send_to_station(
                sid,
                {
                    "event_type": "call_transcript",
                    "filename": filename,
                    "peer_name": ", ".join(sorted(others)) or peer_name,
                    "lines": len(entries),
                    "is_conference": is_conference,
                    "partial": partial,
                },
            )
        self.hass.bus.async_fire(
            f"{DOMAIN}_call_event",
            {
                "action": "transcript_saved",
                "filename": filename,
                "stations": sorted(names.values()),
                "lines": len(entries),
            },
        )

    def forward_ice_candidate(
        self, sender_id: str, target_id: str, candidate: dict[str, Any]
    ) -> None:
        """Forward an ICE candidate to peer (local or remote)."""
        if is_virtual(target_id):
            self.fconf.send_signal(sender_id, target_id, "ice", {"candidate": candidate})
            return
        if target_id == "all":
            sender = self.get_station(sender_id)
            if sender and sender.current_peer_id not in (None, "all"):
                target_id = sender.current_peer_id
            else:
                # Ring-all offer still ringing: every ringing station buffers it
                for other in self._stations.values():
                    if other.current_peer_id == sender_id and not other.is_remote:
                        self.send_to_station(
                            other.station_id,
                            {
                                "event_type": "ice_candidate",
                                "sender_id": sender_id,
                                "candidate": candidate,
                            },
                        )
                return
        target = self.get_station(target_id)
        if target and target.is_remote:
            self.hass.async_create_task(
                self.async_send_to_remote(
                    "ice_candidate",
                    {
                        "sender_id": sender_id,
                        "candidate": candidate,
                    },
                    target_url=target.remote_url,
                )
            )
        else:
            self.send_to_station(
                target_id,
                {
                    "event_type": "ice_candidate",
                    "sender_id": sender_id,
                    "candidate": candidate,
                },
            )

    def forward_chat_message(
        self,
        sender_id: str,
        target_id: str,
        text: str | None,
        image: str | None,
        timestamp: float,
        media: dict[str, Any] | None = None,
    ) -> None:
        """Forward a chat message, photo, video or voice message to the peer(s)."""
        sender_station = self.get_station(sender_id)
        if sender_station and sender_station.conference_id:
            conf_id = sender_station.conference_id
            # Guests from other homes get text and photos; uploaded videos and
            # voice messages stay on this Home Assistant (v2.18.0)
            note = text or ("📎 Video oder Sprachnachricht (nur im Haus abrufbar)" if media else "")
            if note or image:
                self.fconf.relay_out(
                    sender_id, "conf_chat", {"text": note, "image": image, "timestamp": timestamp}
                )
            for peer_id in self._conferences.get(conf_id, set()):
                if peer_id != sender_id:
                    self.send_to_station(
                        peer_id,
                        {
                            "event_type": "chat_message",
                            "sender_id": sender_id,
                            "sender_name": sender_station.label,
                            "text": text,
                            "image": image,
                            "media": media,
                            "timestamp": timestamp,
                            "is_conference": True,
                        },
                    )
        else:
            if target_id == "all" and sender_station is not None:
                # Ring-all: the caller's card may still address everyone
                target_id = sender_station.current_peer_id or target_id
            target = self.get_station(target_id)
            # Only between the two sides of a call: the card files a message
            # under its call partner's name, so a third station must not get
            # one in
            if (
                sender_station is None
                or target is None
                or (
                    sender_station.current_peer_id != target_id
                    and target.current_peer_id != sender_id
                )
            ):
                _LOGGER.debug(
                    "Chat message from %s to %s dropped: not in a call together",
                    sender_id,
                    target_id,
                )
                return
            if target.is_remote:
                self.hass.async_create_task(
                    self._async_send_chat_remote(
                        sender_id, text, image, media, timestamp, target.remote_url
                    )
                )
            else:
                self.send_to_station(
                    target_id,
                    {
                        "event_type": "chat_message",
                        "sender_id": sender_id,
                        "text": text,
                        "image": image,
                        "media": media,
                        "timestamp": timestamp,
                    },
                )

        station = self.get_station(sender_id)
        sender_name = station.label if station else sender_id
        if media and not text:
            # The protocol notes that something was sent (v2.12.0)
            text_for_log = _MEDIA_LOG_LABEL.get(media.get("kind", ""), "📎 Datei")
            if self._in_call(sender_id):
                self._session_transcripts.setdefault(
                    self._transcript_key(sender_id, target_id), []
                ).append({"sender": sender_name, "text": text_for_log, "time": time.time()})
        if text and self._in_call(sender_id):
            pair_key = self._transcript_key(sender_id, target_id)
            if pair_key not in self._session_transcripts:
                self._session_transcripts[pair_key] = []
            self._session_transcripts[pair_key].append(
                {
                    "sender": sender_name,
                    "text": text.strip(),
                    # The card sends milliseconds; transcripts use seconds
                    "time": timestamp / 1000 if timestamp > 1e11 else timestamp,
                }
            )

        if text:
            if self.telegram_enabled:
                self.hass.async_create_task(
                    self.async_send_telegram_message(text, sender_name)
                )
            if self.whatsapp_enabled:
                self.hass.async_create_task(
                    self.async_send_whatsapp_message(text, sender_name)
                )
            if self.signal_enabled:
                self.hass.async_create_task(
                    self.async_send_signal_message(text, sender_name)
                )

    def forward_transcript_consent(self, sender_id: str, action: str) -> int:
        """Pass a transcription consent step to the other side(s) of the call.

        Returns how many local stations received it; peers on a paired
        remote Home Assistant cannot answer yet and are not counted.
        """
        station = self.get_station(sender_id)
        if station is None:
            return 0
        if station.conference_id:
            targets = [
                peer_id
                for peer_id in self._conferences.get(station.conference_id, set())
                if peer_id != sender_id
            ]
        elif station.current_peer_id:
            targets = [station.current_peer_id]
        else:
            return 0
        event = {
            "event_type": "transcript_consent",
            "sender_id": sender_id,
            "sender_name": station.label,
            "action": action,
            "is_conference": bool(station.conference_id),
        }
        delivered = 0
        for peer_id in targets:
            peer = self.get_station(peer_id)
            if peer is None:
                continue
            if peer.is_remote:
                # Partner on the paired Home Assistant (Nabu Casa): it answers
                # through its own card, like a local station (v2.11.56)
                self.hass.async_create_task(
                    self.async_send_to_remote(
                        "transcript_consent",
                        {"consent": action, "sender_name": station.label},
                        target_url=peer.remote_url,
                    )
                )
                delivered += 1
                continue
            if self.send_to_station(peer_id, event):
                delivered += 1
        return delivered

    async def async_save_external_transcript(
        self, station_id: str, partner_name: str, entries: list[dict[str, Any]]
    ) -> bool:
        """Save what a room-code call wrote along (the partner has no station here).

        Room calls run browser to browser, so only the card knows the lines;
        it hands them over when the call ends (v2.11.56).
        """
        if not self.save_transcripts:
            return False
        lines = [
            {
                "sender": str(entry.get("sender") or "?")[:80],
                "text": str(entry.get("text") or "").strip()[:2000],
                "time": float(entry.get("time") or time.time()),
            }
            for entry in entries[:3000]
        ]
        lines = [line for line in lines if line["text"]]
        if not lines:
            return False
        partner = (partner_name or "Kumpel").strip()[:80] or "Kumpel"
        await self._async_save_transcript(
            lines, {station_id}, partner, f"Raum-Anruf mit {partner}"
        )
        return True

    def forward_transcription(
        self, sender_id: str, target_id: str, text: str, is_final: bool
    ) -> None:
        """Forward speech transcription subtitles to peer (local or remote)."""
        station = self.get_station(sender_id)
        sender_name = station.label if station else sender_id

        if text and is_final and self._in_call(sender_id):
            pair_key = self._transcript_key(sender_id, target_id)
            if pair_key not in self._session_transcripts:
                self._session_transcripts[pair_key] = []
            self._session_transcripts[pair_key].append(
                {"sender": sender_name, "text": text.strip(), "time": time.time()}
            )

        if station and station.conference_id:
            conf_id = station.conference_id
            if is_final and text:
                # Finished sentences only: each one is an HTTP request (v2.18.0)
                self.fconf.relay_out(sender_id, "conf_tx", {"text": text})
            for peer_id in self._conferences.get(conf_id, set()):
                if peer_id != sender_id:
                    self.send_to_station(
                        peer_id,
                        {
                            "event_type": "transcription",
                            "sender_id": sender_id,
                            "text": text,
                            "is_final": is_final,
                            "is_conference": True,
                        },
                    )
            return

        if target_id == "all" and station is not None:
            target_id = station.current_peer_id or target_id
        target = self.get_station(target_id)
        # Like chat messages: only to the other side of the call (v2.11.17)
        if (
            station is None
            or target is None
            or (
                station.current_peer_id != target_id
                and target.current_peer_id != sender_id
            )
        ):
            return
        if target.is_remote:
            if not is_final:
                # Interim words would cost one HTTP request each; the partner
                # gets the finished sentence instead
                return
            self.hass.async_create_task(
                self.async_send_to_remote(
                    "transcription",
                    {
                        "sender_id": sender_id,
                        "text": text,
                        "is_final": is_final,
                    },
                    target_url=target.remote_url,
                )
            )
        else:
            self.send_to_station(
                target_id,
                {
                    "event_type": "transcription",
                    "sender_id": sender_id,
                    "text": text,
                    "is_final": is_final,
                },
            )

    async def _async_store_remote_media(self, media: Any) -> dict[str, Any] | str | None:
        """Save a file the partner sent inline; "bad" if it does not check out."""
        if media is None:
            return None
        if not isinstance(media, dict) or media.get("kind") not in CALL_MEDIA_KINDS:
            return "bad"
        raw = media.get("data")
        if not isinstance(raw, str) or len(raw) > CALL_MEDIA_REMOTE_MAX_BYTES * 4 // 3 + 8:
            return "bad"
        try:
            data = base64.b64decode(raw, validate=True)
            stored = await self.hass.async_add_executor_job(
                save_media, self.hass, data, str(media.get("mime") or ""), media["kind"]
            )
        except (ValueError, OSError) as err:
            _LOGGER.debug("Partner media refused: %s", err)
            return "bad"
        duration = media.get("duration")
        return {
            "id": stored.media_id,
            "kind": stored.kind,
            "mime": stored.mime,
            "size": stored.size,
            "name": str(media.get("name") or "")[:100],
            "duration": float(duration) if isinstance(duration, (int, float)) else None,
        }

    # ---------- Friends (v2.14.0) ----------

    async def async_setup_friends(self) -> None:
        """Load the friends once, list them and check now and then who is online."""
        if not self._friends_loaded:
            await self.friends.async_load()
            self._friends_loaded = True
        self.sync_friend_stations()
        if self._friend_ping_unsub is None:
            self._friend_ping_unsub = async_track_time_interval(
                self.hass, self._async_ping_friends, timedelta(minutes=5)
            )
        self.hass.async_create_task(self._async_ping_friends())

    def sync_friend_stations(self) -> None:
        """Mirror the saved friends into the station list."""
        wanted = {f.station_id: f for f in self.friends.friends.values() if f.kind == "ha"}
        for station_id in [
            sid for sid in self._stations if sid.startswith(FRIEND_STATION_PREFIX)
        ]:
            if station_id not in wanted:
                self._stations.pop(station_id, None)
        for station_id, friend in wanted.items():
            station = self._stations.get(station_id)
            if station is None:
                self._stations[station_id] = StationInfo(
                    station_id=station_id,
                    name=friend.name,
                    is_remote=True,
                    remote_url=friend.url,
                    remote_provider="friend",
                    status=STATUS_IDLE,
                    friend_id=friend.friend_id,
                    user_id=friend.owner,
                    online=False,
                )
            else:
                station.name = friend.name
                station.remote_url = friend.url
                station.user_id = friend.owner
        self.broadcast_station_list()
        # Online sensors per friend come and go with the friends (v2.20.0)
        async_dispatcher_send(self.hass, SIGNAL_FRIENDS_UPDATED)

    async def _async_ping_friends(self, _now: Any = None) -> None:
        """Ask every friend at once whether it is reachable."""
        friends = [
            f
            for f in self.friends.friends.values()
            if f.kind == "ha" and f.friend_id not in self._refused_friends
        ]
        if not friends:
            return
        results = await asyncio.gather(
            *(
                self._async_post_remote(
                    f.url, f.secret, "ping", {"sender_id": "system"}, 8,
                    queueable=False, quiet=True,
                )
                for f in friends
            )
        )
        changed = False
        for friend, res in zip(friends, results, strict=True):
            if res and res.get("status") == "unauthorized":
                # The other side no longer knows us: stop knocking, or its
                # IP ban would count every ping as a wrong login
                self._refused_friends.add(friend.friend_id)
            station = self._stations.get(friend.station_id)
            if station is None:
                continue
            online = bool(res and res.get("status") == "ok")
            if online:
                station.last_seen = time.time()
            if station.online != online:
                station.online = online
                changed = True
        if changed:
            self.broadcast_station_list()

    def create_friend_invite(self, user_id: str | None, shared: bool, my_name: str) -> dict[str, Any]:
        """One-time invite code, valid for INVITE_TTL."""
        url = clean_url(self.get_my_nabu_url())
        if not url:
            raise HomeAssistantError("no_external_url")
        token = self.friends.create_invite(None if shared else user_id)
        code = encode_invite(url, token, clean_name(my_name, "Home Assistant"))
        return {"code": code, "expires": time.time() + INVITE_TTL}

    async def async_accept_friend_invite(
        self,
        code: str,
        user_id: str | None,
        shared: bool,
        my_name: str,
        name: str | None = None,
    ) -> Friend:
        """Redeem an invite at the other Home Assistant and save the friend."""
        invite = decode_invite(code)
        if invite is None:
            raise HomeAssistantError("invalid_code")
        my_url = clean_url(self.get_my_nabu_url())
        if not my_url:
            raise HomeAssistantError("no_external_url")
        if my_url == invite["url"]:
            raise HomeAssistantError("own_code")
        session = async_get_clientsession(self.hass)
        result: Any = None
        try:
            async with session.post(
                f"{invite['url']}/api/chatassistant/remote_signal",
                json={
                    "action": "friend_request",
                    "token": invite["token"],
                    "url": my_url,
                    "name": clean_name(my_name, "Home Assistant"),
                },
                timeout=aiohttp.ClientTimeout(total=15),
                allow_redirects=False,
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            _LOGGER.warning("Friend invite could not be redeemed: %s", err)
            raise HomeAssistantError("unreachable") from err
        secret = result.get("secret") if isinstance(result, dict) else None
        if not isinstance(secret, str) or not 32 <= len(secret) <= 200:
            raise HomeAssistantError("invite_refused")
        try:
            friend = self.friends.add(
                name or invite["name"], invite["url"], secret, None if shared else user_id
            )
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err
        self._refused_friends.discard(friend.friend_id)
        self.sync_friend_stations()
        self.hass.async_create_task(self._async_ping_friends())
        return friend

    def handle_friend_request(self, data: dict[str, Any]) -> dict[str, Any] | None:
        """The other side redeems our invite: answer with the friendship secret."""
        token = data.get("token")
        url = clean_url(data.get("url"))
        if not isinstance(token, str) or not url:
            return None
        invite = self.friends.redeem_invite(token)
        if invite is None:
            return None
        secret = secrets.token_urlsafe(32)
        try:
            friend = self.friends.add(clean_name(data.get("name")), url, secret, invite.get("owner"))
        except ValueError:
            return None
        self.sync_friend_stations()
        station = self._stations.get(friend.station_id)
        if station:
            station.online = True
            station.last_seen = time.time()
        for local in self._stations.values():
            if not local.is_remote and station and station.visible_to(local.user_id):
                self.send_to_station(
                    local.station_id, {"event_type": "friend_added", "name": friend.name}
                )
        self.broadcast_station_list()
        return {"status": "ok", "secret": secret}

    def friend_for_user(self, friend_id: str, user_id: str | None) -> Friend | None:
        """A friend the user may see."""
        friend = self.friends.friends.get(friend_id)
        if friend is None or (friend.owner is not None and friend.owner != user_id):
            return None
        return friend

    def update_friend(self, friend: Friend, name: str | None, shared: bool | None) -> None:
        """Rename a friend or move it to the shared contacts."""
        self.friends.update(friend, name=name, shared=shared)
        self.sync_friend_stations()
        self.notify_friends_changed()

    def add_room_friend(self, name: str, room_id: str, owner: str | None) -> Friend:
        """Save a room partner (v2.15.0)."""
        try:
            friend = self.friends.add_room(name, room_id, owner)
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err
        self.notify_friends_changed()
        return friend

    def notify_friends_changed(self) -> None:
        """Cards reload their friends list (room friends are not stations)."""
        for station in self._stations.values():
            if not station.is_remote:
                self.send_to_station(station.station_id, {"event_type": "friends_changed"})

    async def async_remove_friend(self, friend: Friend) -> None:
        """Forget a friend here and tell the other side, so it stops calling."""
        url, secret = friend.url, friend.secret
        self._forget_friend(friend)
        if friend.kind != "ha":
            return
        await self._async_post_remote(
            url, secret, "friend_removed", {"sender_id": "system"}, 10,
            queueable=False, quiet=True,
        )

    def _forget_friend(self, friend: Friend) -> None:
        """Drop a friend and end a call with it."""
        self.fconf.forget_friend(friend)
        for station in self._stations.values():
            if not station.is_remote and station.current_peer_id == friend.station_id:
                station.status = STATUS_IDLE
                station.current_peer_id = None
                self.send_to_station(
                    station.station_id,
                    {"event_type": "call_ended", "sender_id": friend.station_id, "reason": "hangup"},
                )
        self._cancel_ring_timer(friend.station_id)
        self._refused_friends.discard(friend.friend_id)
        self.friends.remove(friend)
        self.sync_friend_stations()
        self.notify_friends_changed()

    async def async_handle_remote_signal(
        self, data: dict[str, Any], friend: Friend | None = None
    ) -> dict[str, Any]:
        """Process a signal from the configured partner or from a friend."""
        if friend is not None:
            return await self._async_handle_partner_signal(data, friend)
        return await self._async_handle_partner_signal(data, None)

    async def _async_handle_partner_signal(
        self, data: dict[str, Any], friend: Friend | None
    ) -> dict[str, Any]:
        """Signals of one partner; rid is its id in the station list."""
        rid = friend.station_id if friend else REMOTE_PARTNER_ID
        action = data.get("action")
        sender_url = data.get("sender_nabu_url")
        sender_provider = data.get("remote_provider")

        if action == "poll_signals":
            if friend is not None:
                return {"error": "unsupported_action", "action": action}
            self._partner_polled_at = time.time()

        if isinstance(action, str) and action.startswith("conf_"):
            if friend is None:
                return {"error": "unsupported_action", "action": action}
            return await self.fconf.async_handle(action, data, friend)

        if action == "friend_removed":
            if friend is None:
                return {"error": "unsupported_action", "action": action}
            self._forget_friend(friend)
            return {"status": "ok"}

        # Automatically record remote partner station info
        remote_station = self._stations.get(rid)
        if not remote_station and friend is None and self.remote_enabled:
            self.sync_remote_station()
            remote_station = self._stations.get(rid)
        partner_name = remote_station.label if remote_station else self.remote_name

        if remote_station:
            remote_station.last_seen = time.time()
            if not remote_station.online:
                remote_station.online = True
                self.broadcast_station_list()
            if friend is None and sender_url and not remote_station.remote_url:
                remote_station.remote_url = sender_url
            if sender_provider:
                remote_station.remote_provider = sender_provider

        if action == "poll_signals":
            station_id = data.get("station_id", rid)
            queued = self._pop_partner_signals(station_id)
            return {
                "status": "ok",
                "signals": queued,
                "remote_provider": self.remote_provider,
            }

        if action == "ping":
            return {
                "status": "ok",
                "name": self.hass.config.location_name or "Home Assistant",
                "state": STATUS_IDLE,
                "remote_provider": self.remote_provider,
            }

        if action == "call_offer":
            # A friend shows with the name saved here, not the one it sends
            caller_name = partner_name if friend else data.get("caller_name", self.remote_name)
            if not isinstance(caller_name, str):
                caller_name = self.remote_name
            caller_name = caller_name[:80]
            call_mode = data.get("call_mode", MODE_VIDEO)
            sdp = data.get("sdp", {})
            session_id = data.get("session_id", f"remote_{int(time.time())}")

            # Only free stations ring; they remember who calls, so a hangup,
            # a decline or another station picking up reaches all of them
            targets = [
                station
                for station in self._stations.values()
                if not station.is_remote
                and station.subscription_id is not None
                and station.status == STATUS_IDLE
                and not station.dnd
                # A personal friend rings only its owner's devices
                and (friend is None or friend.owner is None or station.user_id == friend.owner)
            ]
            if not targets:
                # Tell the caller right away (also works in polling mode)
                self.hass.async_create_task(
                    self.async_send_to_remote(
                        "call_reject",
                        {"callee_id": rid, "reason": "busy"},
                        target_url=remote_station.remote_url if remote_station else None,
                    )
                )
                return {"status": "busy", "session_id": session_id}

            if remote_station:
                remote_station.status = STATUS_RINGING
            for station in targets:
                station.status = STATUS_RINGING
                station.current_peer_id = rid

            # Fire HA event
            self.hass.bus.async_fire(
                f"{DOMAIN}_call_event",
                {
                    "action": "incoming_call",
                    "caller_id": rid,
                    "caller_name": f"{caller_name} (Remote)",
                    "call_mode": call_mode,
                    "is_remote": True,
                },
            )

            if friend is None or friend.owner is None:
                self.announce_call(caller_name, "alle", call_mode)
            if friend is not None:
                self.friends.touch(friend)

            # Push to the ringing local stations
            for station in targets:
                self.send_to_station(
                    station.station_id,
                    {
                        "event_type": "incoming_call",
                        "session_id": session_id,
                        "caller_id": rid,
                        "caller_name": f"{caller_name} (Remote)",
                        "call_mode": call_mode,
                        "sdp": sdp,
                    },
                )

            self.broadcast_station_list()
            self._start_remote_ring_timer(rid)
            return {"status": "ringing", "session_id": session_id}

        if action == "call_answer":
            accepted_mode = data.get("accepted_mode", MODE_VIDEO)
            sdp = data.get("sdp", {})

            # Find local station currently in call with remote partner
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    station.status = STATUS_CONNECTED
                    if remote_station:
                        remote_station.status = STATUS_CONNECTED
                        remote_station.current_peer_id = station.station_id

                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "call_answered",
                            "callee_id": rid,
                            "accepted_mode": accepted_mode,
                            "sdp": sdp,
                        },
                    )
                    break

            self.broadcast_station_list()
            return {"status": "connected"}

        if action == "call_reject":
            reason = data.get("reason", "declined")
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    station.status = STATUS_IDLE
                    station.current_peer_id = None
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "call_rejected",
                            "callee_id": rid,
                            "reason": reason,
                        },
                    )

            if remote_station:
                remote_station.status = STATUS_IDLE
                remote_station.current_peer_id = None

            self.broadcast_station_list()
            return {"status": "rejected"}

        if action == "call_end":
            reason = data.get("reason", "hangup")
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    station.status = STATUS_IDLE
                    station.current_peer_id = None
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "call_ended",
                            "sender_id": rid,
                            "reason": reason,
                        },
                    )

            if remote_station:
                remote_station.status = STATUS_IDLE
                remote_station.current_peer_id = None

            self.broadcast_station_list()
            return {"status": "ended"}

        if action == "ice_candidate":
            candidate = data.get("candidate", {})
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "ice_candidate",
                            "sender_id": rid,
                            "candidate": candidate,
                        },
                    )
            return {"status": "ok"}

        if action == "chat_message":
            text = data.get("text")
            image = data.get("image")
            media = await self._async_store_remote_media(data.get("media"))
            if media == "bad":
                return {"error": "bad_request"}
            timestamp = data.get("timestamp", time.time())
            # The partner is trusted by secret, but its data still goes into
            # every card: only plain text and inline pictures of sane size
            if text is not None and (not isinstance(text, str) or len(text) > 4000):
                return {"error": "bad_request"}
            if image is not None and (
                not isinstance(image, str)
                or not image.startswith(
                    ("data:image/jpeg;", "data:image/png;", "data:image/webp;")
                )
                or len(image) > SNAPSHOT_MAX_BYTES * 4 // 3 + 64
            ):
                return {"error": "bad_request"}
            if not text and not image and not media:
                return {"error": "bad_request"}
            if not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool):
                timestamp = time.time()
            remote = self.get_station(rid)
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    if text and text.strip():
                        # Like local chat: the partner's lines belong in the transcript
                        self._session_transcripts.setdefault(
                            self._get_pair_key(station.station_id, rid),
                            [],
                        ).append(
                            {
                                "sender": remote.label if remote else partner_name,
                                "text": text.strip(),
                                "time": time.time(),
                            }
                        )
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "chat_message",
                            "sender_id": rid,
                            "text": text,
                            "image": image,
                            "media": media,
                            "timestamp": timestamp,
                        },
                    )
            return {"status": "ok"}

        if action == "transcript_consent":
            consent = data.get("consent")
            if consent not in ("request", "accept", "decline", "stop"):
                return {"error": "bad_request"}
            remote = self.get_station(rid)
            sender_name = str(data.get("sender_name") or "")[:80] or (
                remote.label if remote else partner_name
            )
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "transcript_consent",
                            "sender_id": rid,
                            "sender_name": sender_name,
                            "action": consent,
                            "is_conference": False,
                        },
                    )
            return {"status": "ok"}

        if action == "transcription":
            text = data.get("text", "")
            is_final = data.get("is_final", True)
            if not isinstance(text, str) or not isinstance(is_final, bool):
                return {"error": "bad_request"}
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    if text.strip() and is_final:
                        # Partner's words belong into the call summary too
                        remote = self.get_station(rid)
                        self._session_transcripts.setdefault(
                            self._get_pair_key(station.station_id, rid),
                            [],
                        ).append(
                            {
                                "sender": remote.label if remote else partner_name,
                                "text": text.strip(),
                                "time": time.time(),
                            }
                        )
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "transcription",
                            "sender_id": rid,
                            "text": text,
                            "is_final": is_final,
                        },
                    )
            return {"status": "ok"}

        return {"error": "unsupported_action", "action": action}

    def get_ice_servers(self, user_id: str | None = None) -> list[dict[str, Any]]:
        """Return configured ICE servers (STUN + optional TURN relay).

        With a TURN secret (coturn ``use-auth-secret``) every user gets
        credentials that expire after TURN_CREDENTIAL_TTL, so a leaked
        dashboard config cannot use the relay forever.
        """
        servers: list[dict[str, Any]] = [
            {"urls": "stun:stun.l.google.com:19302"},
            {"urls": "stun:stun1.l.google.com:19302"},
            {"urls": "stun:stun2.l.google.com:19302"},
            {"urls": "stun:stun.cloudflare.com:3478"},
        ]
        if self.turn_server:
            turn_entry: dict[str, Any] = {"urls": self.turn_server}
            if self.turn_secret:
                turn_entry.update(turn_rest_credentials(self.turn_secret, user_id))
            elif self.turn_username:
                turn_entry["username"] = self.turn_username
            if self.turn_password and not self.turn_secret:
                turn_entry["credential"] = self.turn_password
            servers.insert(0, turn_entry)
        return servers

    async def _async_asymmetric_poll_loop(self) -> None:
        """Background worker polling remote partner when operating in asymmetric reverse mode."""
        _LOGGER.info("Starting asymmetric reverse polling loop for remote federation")
        while self.asymmetric_reverse and self.remote_enabled and self.remote_url:
            try:
                res = await self.async_send_to_remote(
                    "poll_signals",
                    {"station_id": REMOTE_PARTNER_ID},
                )
                if res is not None and not self._poll_partner_online:
                    _LOGGER.info("Remote partner reachable again for polling")
                    self._poll_partner_online = True
                if res and isinstance(res, dict):
                    signals = res.get("signals")
                    if signals and isinstance(signals, list):
                        for sig in signals:
                            if isinstance(sig, dict):
                                await self.async_handle_remote_signal(sig)
            except asyncio.CancelledError:
                break
            except Exception as err:
                _LOGGER.debug("Error in asymmetric poll iteration: %s", err)

            try:
                await asyncio.sleep(2.5)
            except asyncio.CancelledError:
                break
        _LOGGER.info("Asymmetric reverse polling loop stopped")

    async def async_unload(self) -> None:
        """Stop background work and messenger listeners on entry unload.

        The manager outlives a config entry reload, and connected dashboards
        register only once per websocket connection, so local stations,
        sessions and conferences are kept; the remote partner station is
        rebuilt from the new options by update_config().
        """
        if self._asymmetric_poll_task and not self._asymmetric_poll_task.done():
            self._asymmetric_poll_task.cancel()
        self._asymmetric_poll_task = None
        self.fconf.async_unload()

        for unsub in (*self._telegram_unsub, *self._whatsapp_unsub, *self._signal_unsub):
            unsub()
        self._telegram_unsub.clear()
        self._whatsapp_unsub.clear()
        self._signal_unsub.clear()

        if self._generic_msg_unsub:
            self._generic_msg_unsub()
            self._generic_msg_unsub = None

        self._asymmetric_poll_queue.clear()
        self._stations.pop(REMOTE_PARTNER_ID, None)
        if self._friend_ping_unsub:
            self._friend_ping_unsub()
            self._friend_ping_unsub = None
        for station_id in [sid for sid in self._stations if sid.startswith(FRIEND_STATION_PREFIX)]:
            self._stations.pop(station_id, None)
        for unsub in self._ring_timers.values():
            unsub()
        self._ring_timers.clear()
