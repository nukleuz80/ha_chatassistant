"""Session manager for ChatAssistant calling logic and remote federation."""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable
import hashlib
import hmac
import json
import logging
import platform
import time
from typing import Any
from uuid import uuid4

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.core import CALLBACK_TYPE, Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from . import brainstorm_bridge
from .announce import async_announce, in_quiet_time, render_text
from .call_log import CallLog
from .call_media import (
    CALL_MEDIA_KINDS,
    CALL_MEDIA_REMOTE_MAX_BYTES,
    find_media,
    save_media,
)
from .const import (
    AWAY_BEHAVIOR_REJECT,
    AWAY_BEHAVIOR_RING,
    CALL_RING_TIMEOUT,
    CONF_AI_PROMPT,
    CONF_AI_SUMMARY_ENABLED,
    CONF_ANNOUNCE_CONFERENCE_TEXT,
    CONF_ANNOUNCE_ECHOS,
    CONF_ANNOUNCE_QUIET_FROM,
    CONF_ANNOUNCE_QUIET_TO,
    CONF_ANNOUNCE_TEXT,
    CONF_ANONYMIZE_NOTIFICATIONS,
    CONF_ASYMMETRIC_REVERSE,
    CONF_AUTO_SNAPSHOT_ON_CALL,
    CONF_AWAY_BEHAVIOR,
    CONF_CALL_LOG_DAYS,
    CONF_CALL_LOG_ENABLED,
    CONF_CALL_LOG_VISIBILITY,
    CONF_CAMERAS,
    CONF_CF_CLIENT_ID,
    CONF_CF_CLIENT_SECRET,
    CONF_CONVERSATION_AGENT,
    CONF_DIRECT_CHAT_E2EE_DEFAULT,
    CONF_DIRECT_CHAT_HISTORY,
    CONF_ICE_PRIVACY_MODE,
    CONF_MESSENGER_READ_RECEIPTS,
    CONF_MY_EXTRA_URLS,
    CONF_MY_NABU_URL,
    CONF_NOTIFY_SERVICE,
    CONF_PHONE_AMI_PORT,
    CONF_PHONE_ENABLED,
    CONF_PHONE_HOST,
    CONF_PHONE_SECRET,
    CONF_PHONE_WS_PORT,
    CONF_PUSH_EVENTS,
    CONF_PUSH_OWN_USER_ONLY,
    CONF_PUSH_REPLIES,
    CONF_PUSH_TARGETS,
    CONF_REMOTE_ENABLED,
    CONF_REMOTE_NAME,
    CONF_REMOTE_PROVIDER,
    CONF_REMOTE_URL,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_SAVE_TRANSCRIPTS,
    CONF_SHARED_SECRET,
    CONF_SHOW_USER_NAME,
    CONF_SIGNAL_ENABLED,
    CONF_SIGNAL_NOTIFY_SERVICE,
    CONF_SIGNAL_RECIPIENT,
    CONF_SIGNAL_SEND_SNAPSHOT,
    CONF_SNAPSHOT_RETENTION_DAYS,
    CONF_SUMMARY_SENSOR_PRIVACY,
    CONF_TELEGRAM_CHAT_ID,
    CONF_TELEGRAM_ENABLED,
    CONF_TELEGRAM_SEND_SNAPSHOT,
    CONF_TRANSCRIPT_RETENTION_DAYS,
    CONF_TURN_PASSWORD,
    CONF_TURN_SECRET,
    CONF_TURN_SERVER,
    CONF_TURN_USERNAME,
    CONF_WHATSAPP_ENABLED,
    CONF_WHATSAPP_NOTIFY_SERVICE,
    CONF_WHATSAPP_RECIPIENT,
    CONF_WHATSAPP_SEND_SNAPSHOT,
    DEFAULT_AI_PROMPT,
    DEFAULT_ANNOUNCE_CONFERENCE_TEXT,
    DEFAULT_ANNOUNCE_TEXT,
    DEFAULT_CALL_LOG_DAYS,
    DEFAULT_PHONE_AMI_PORT,
    DEFAULT_PHONE_HOST,
    DEFAULT_PHONE_WS_PORT,
    DEFAULT_PUSH_REPLIES,
    DEFAULT_REMOTE_NAME,
    DEFAULT_REMOTE_PROVIDER,
    DEFAULT_SNAPSHOT_RETENTION_DAYS,
    DEFAULT_TRANSCRIPT_RETENTION_DAYS,
    DOMAIN,
    FRIEND_VISIBILITY_ALLOW,
    FRIEND_VISIBILITY_HIDE,
    HEADER_AUTH_KEY,
    ICE_PRIVACY_ALL,
    ICE_PRIVACY_LOCAL_ONLY,
    ICE_PRIVACY_NO_GOOGLE,
    LEGACY_AI_PROMPT,
    MODE_VIDEO,
    POLL_PARTNER_WINDOW,
    POLL_QUEUE_MAX,
    POLL_QUEUE_TTL,
    PRESENCE_AWAY,
    PRESENCE_DND,
    PRESENCE_INVISIBLE,
    PRESENCE_ONLINE,
    PUSH_EVENT_INCOMING,
    PUSH_EVENT_MISSED,
    REMOTE_STATION_PREFIX,
    SIGNAL_PRESENCE_UPDATED,
    SIGNAL_QUIET_STATIONS,
    SIGNAL_STATION_UPDATED,
    SIGNAL_SUMMARY_UPDATED,
    SNAPSHOT_MAX_BYTES,
    STATUS_AWAY,
    STATUS_CONFERENCE,
    STATUS_CONNECTED,
    STATUS_DND,
    STATUS_IDLE,
    STATUS_RINGING,
    TURN_CREDENTIAL_TTL,
)
from .direct_chat_store import DirectChatStore
from .doorbell import DoorbellManager, DoorbellProfile
from .friend_conference import GUEST_CONF_PREFIX, FriendConference, is_virtual
from .friend_manager import FriendsMixin
from .friends import FRIEND_STATION_PREFIX, Friend, FriendStore
from .models import CallSession, StationInfo
from .mute_store import UserMuteStore
from .notify_channels import NotifyChannelsMixin
from .phonebook import carddav_from_options, login_from_options
from .presence import PresenceStore
from .privacy import UrlCipher, mask_url, redact_sensitive_text, url_provider
from .push import SILENT_PUSH, PushNotifier
from .quiet import DURATION_ALWAYS, QuietStore
from .remote_payload import sanitize_remote_payload
from .snapshots import clear_snapshots, prune_snapshots
from .telephony import ECHO_TEST, PhoneManager, clean_number
from .transcript_index import PREVIEW_LINES, TranscriptIndex
from .transcripts import (
    BUILTIN_AGENTS,
    async_analyze_transcript,
    clear_transcripts,
    format_transcript,
    get_transcript_agent,
    prune_transcripts,
    save_transcript,
    transcript_agent_supported,
)
from .versioning import (
    CHAT_EDIT_KEYS,
    CHAT_EDIT_SINCE,
    CHAT_EXTRAS_SINCE,
    own_version_info,
    understands_chat_extras,
)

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
# A phone switching from Wi-Fi to mobile data needs well over 5 s to reach
# Home Assistant again; the call waits this long for it (v2.59.0)
DISCONNECT_GRACE_SECONDS = 30.0
# Events for a station that is reconnecting are held this long (v2.59.0)
HELD_EVENT_SECONDS = 60.0
HELD_EVENT_MAX = 200
_RENEGOTIATE_TYPES = ("offer", "answer")
_RENEGOTIATE_MAX_SDP = 32_000
_MEDIA_LOG_LABEL = {
    "voice": "🎤 Sprachnachricht",
    "video": "🎬 Video",
    "audio": "🎵 Audio",
}


def turn_rest_credentials(
    secret: str, user_id: str | None, now: float | None = None
) -> dict[str, str]:
    """Time-limited TURN credentials (TURN REST API, coturn use-auth-secret)."""
    expires = int(now if now is not None else time.time()) + TURN_CREDENTIAL_TTL
    username = f"{expires}:{user_id or 'chatassistant'}"
    digest = hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()
    return {"username": username, "credential": base64.b64encode(digest).decode()}


def ha_ice_servers(hass: HomeAssistant) -> list[dict[str, Any]]:
    """STUN/TURN servers Home Assistant knows (web_rtc, Nabu Casa relay)."""
    if "web_rtc" not in hass.config.components:
        return []
    try:
        from homeassistant.components.web_rtc import async_get_ice_servers
    except ImportError:
        return []
    out: list[dict[str, Any]] = []
    try:
        for server in async_get_ice_servers(hass):
            entry: dict[str, Any] = {"urls": server.urls}
            if server.username:
                entry["username"] = server.username
            if server.credential:
                entry["credential"] = server.credential
            out.append(entry)
    except Exception as err:  # noqa: BLE001 - a provider must not break calls
        _LOGGER.debug("Could not read Home Assistant ICE servers: %s", err)
    return out


class SessionManager(NotifyChannelsMixin, FriendsMixin):
    """Coordinates stations, call lifecycles, and signaling dispatch."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize SessionManager."""
        self.hass = hass
        # Integration version from the manifest, set in async_setup (v2.49.0)
        self.version = ""
        self._stations: dict[str, StationInfo] = {}
        self._sessions: dict[str, CallSession] = {}
        # Friends: saved partner instances, each with its own secret (v2.14.0)
        self.friends = FriendStore(hass)
        self._friends_loaded = False
        self._friend_ping_unsub: CALLBACK_TYPE | None = None
        self._refused_friends: set[str] = set()
        self._conferences: dict[str, set[str]] = {}
        self._conference_hosts: dict[str, str] = {}
        self.fconf = FriendConference(self)

        # Remote Federation Config (Multi-Provider & Relay v2.1.0)
        self.remote_enabled: bool = False
        self.remote_name: str = DEFAULT_REMOTE_NAME
        self.remote_provider: str = DEFAULT_REMOTE_PROVIDER
        self.remote_url: str = ""
        self.shared_secret: str = ""
        self.my_nabu_url: str = ""
        self.my_extra_urls: str = ""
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
        self._disconnect_timers: dict[str, CALLBACK_TYPE] = {}
        # Signaling events kept while a station reconnects mid-call (v2.59.0)
        self._held_events: dict[str, list[tuple[float, dict[str, Any]]]] = {}
        self._asymmetric_poll_task: asyncio.Task | None = None
        self.doorbells = DoorbellManager(hass, self._deliver_doorbell)
        self.cameras: list[dict[str, str]] = []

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
        self.ai_summary_enabled: bool = False
        self.conversation_agent: str = "conversation.home_assistant"
        self.ai_prompt: str = DEFAULT_AI_PROMPT
        self.last_call_summary: dict[str, Any] = {}
        self._session_transcripts: dict[str, list[dict[str, Any]]] = {}
        self._transcript_consents: dict[str, tuple[set[str], set[str]]] = {}
        self._room_transcript_consents: dict[str, str] = {}
        self._phone_transcript_consents: dict[str, str] = {}
        self.transcript_index = TranscriptIndex(hass)
        self.brainstorm_auto_suggestions = False
        self._brainstorm_tasks: set[asyncio.Task[None]] = set()
        self.call_log = CallLog(hass)
        # Pushes with reply buttons (v2.25.0); missed calls come from the log
        self.push = PushNotifier(hass, self)
        self.call_log.on_finished = self.push.call_finished
        # Quiet mode per station: rings without a sound (v2.31.0)
        self.quiet = QuietStore(hass)
        self.quiet.on_change = self.broadcast_station_list
        # Presence & availability (v2.35.2): online, away, dnd, invisible
        self.presence = PresenceStore(hass)
        self.presence.on_change = self._on_presence_change
        self.away_behavior: str = AWAY_BEHAVIOR_RING
        # Per-user mutes for contacts & messenger chats (v2.35.5)
        self.user_mutes = UserMuteStore(hass)
        self.user_mutes.on_change = self._on_user_mutes_changed
        # Privacy & retention defaults (v2.35.3)
        self.ice_privacy_mode: str = ICE_PRIVACY_NO_GOOGLE
        self.auto_snapshot_on_call: bool = False
        self.snapshot_retention_days: int = DEFAULT_SNAPSHOT_RETENTION_DAYS
        self.transcript_retention_days: int = DEFAULT_TRANSCRIPT_RETENTION_DAYS
        self.summary_sensor_privacy: bool = False
        self.anonymize_notifications: bool = False
        self.messenger_send_read_receipts: bool = False
        # Landline through the Asterisk app (v2.32.0)
        self.phone = PhoneManager(hass, self)
        self.call_log.stations_lookup = self.get_station
        self._warned_builtin_agent = False
        self.save_transcripts: bool = True
        # Direct chat history on HA (optional, default: on without strict E2EE)
        self.direct_chats = DirectChatStore(hass, UrlCipher(hass))
        self._chat_consent_requests: dict[tuple[str, str], tuple[float, str]] = {}
        self.direct_chat_history: bool = True
        self.direct_chat_e2ee_default: bool = False
        # Everyone who took part in a conference, to hand them its transcript
        self._conference_members: dict[str, set[str]] = {}
        self._conference_users: dict[str, dict[str, set[str]]] = {}
        self._conferences_without_verified_consent: set[str] = set()

    def _get_pair_key(self, a: str, b: str) -> str:
        """Key for two stations, with an unambiguous boundary between their IDs."""
        return json.dumps(sorted((a, b)))

    def update_config(self, options: dict[str, Any]) -> None:
        """Update federation configuration from Options Flow or entry data."""
        self.remote_enabled = options.get(CONF_REMOTE_ENABLED, False)
        self.remote_name = options.get(CONF_REMOTE_NAME, DEFAULT_REMOTE_NAME)
        self.remote_provider = options.get(
            CONF_REMOTE_PROVIDER, DEFAULT_REMOTE_PROVIDER
        )
        self.remote_url = (options.get(CONF_REMOTE_URL) or "").strip().rstrip("/")
        self.shared_secret = (options.get(CONF_SHARED_SECRET) or "").strip()
        self.my_nabu_url = (options.get(CONF_MY_NABU_URL) or "").strip().rstrip("/")
        self.my_extra_urls = str(options.get(CONF_MY_EXTRA_URLS) or "")
        self.room_id = (options.get(CONF_ROOM_ID) or "").strip().lower()
        self.room_name = options.get(CONF_ROOM_NAME, "Kumpel (Raum)")
        self.notify_service = (options.get(CONF_NOTIFY_SERVICE) or "").strip()
        push_targets = options.get(CONF_PUSH_TARGETS)
        if push_targets is None and self.notify_service.startswith(
            "notify.mobile_app_"
        ):
            # Older setups named one phone as notify service: keep it, now with buttons
            push_targets = [self.notify_service]
        replies = options.get(CONF_PUSH_REPLIES)
        self.push.configure(
            list(push_targets or []),
            bool(options.get(CONF_PUSH_OWN_USER_ONLY, True)),
            # An empty choice means "no push events", not the default
            [PUSH_EVENT_INCOMING, PUSH_EVENT_MISSED]
            if options.get(CONF_PUSH_EVENTS) is None
            else list(options[CONF_PUSH_EVENTS]),
            list(DEFAULT_PUSH_REPLIES)
            if replies is None
            else str(replies).splitlines(),
        )
        self.show_user_name = bool(options.get(CONF_SHOW_USER_NAME, True))
        for known in self._stations.values():
            known.show_user = self.show_user_name
        echos = options.get(CONF_ANNOUNCE_ECHOS) or []
        self.announce_echos = [echos] if isinstance(echos, str) else list(echos)
        self.announce_text = str(
            options.get(CONF_ANNOUNCE_TEXT) or DEFAULT_ANNOUNCE_TEXT
        ).strip()
        self.announce_conference_text = str(
            options.get(CONF_ANNOUNCE_CONFERENCE_TEXT)
            or DEFAULT_ANNOUNCE_CONFERENCE_TEXT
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
        away_behavior = str(options.get(CONF_AWAY_BEHAVIOR) or AWAY_BEHAVIOR_RING)
        self.away_behavior = (
            away_behavior
            if away_behavior in (AWAY_BEHAVIOR_RING, AWAY_BEHAVIOR_REJECT)
            else AWAY_BEHAVIOR_RING
        )
        ice_mode = str(options.get(CONF_ICE_PRIVACY_MODE) or ICE_PRIVACY_NO_GOOGLE)
        self.ice_privacy_mode = (
            ice_mode
            if ice_mode
            in (ICE_PRIVACY_NO_GOOGLE, ICE_PRIVACY_LOCAL_ONLY, ICE_PRIVACY_ALL)
            else ICE_PRIVACY_NO_GOOGLE
        )
        self.auto_snapshot_on_call = bool(
            options.get(CONF_AUTO_SNAPSHOT_ON_CALL, False)
        )
        self.doorbells.configure(options)
        self.cameras = list(options.get(CONF_CAMERAS) or [])
        for station_id in self._local_ids():
            self.send_to_station(station_id, {"event_type": "cameras_updated"})
        self.snapshot_retention_days = max(
            0,
            int(
                options.get(
                    CONF_SNAPSHOT_RETENTION_DAYS, DEFAULT_SNAPSHOT_RETENTION_DAYS
                )
            ),
        )
        self.transcript_retention_days = max(
            0,
            int(
                options.get(
                    CONF_TRANSCRIPT_RETENTION_DAYS, DEFAULT_TRANSCRIPT_RETENTION_DAYS
                )
            ),
        )
        prev_summary_privacy = self.summary_sensor_privacy
        self.summary_sensor_privacy = bool(
            options.get(CONF_SUMMARY_SENSOR_PRIVACY, False)
        )
        self.anonymize_notifications = bool(
            options.get(CONF_ANONYMIZE_NOTIFICATIONS, False)
        )
        self.messenger_send_read_receipts = bool(
            options.get(CONF_MESSENGER_READ_RECEIPTS, False)
        )
        self.direct_chat_history = bool(options.get(CONF_DIRECT_CHAT_HISTORY, True))
        self.direct_chat_e2ee_default = bool(
            options.get(CONF_DIRECT_CHAT_E2EE_DEFAULT, False)
        )
        if prev_summary_privacy != self.summary_sensor_privacy:
            async_dispatcher_send(self.hass, SIGNAL_SUMMARY_UPDATED)

        self.telegram_enabled = options.get(CONF_TELEGRAM_ENABLED, False)
        self.telegram_chat_id = str(options.get(CONF_TELEGRAM_CHAT_ID) or "").strip()
        self.telegram_send_snapshot = options.get(CONF_TELEGRAM_SEND_SNAPSHOT, True)
        self._setup_telegram_listeners()

        self.whatsapp_enabled = options.get(CONF_WHATSAPP_ENABLED, False)
        self.whatsapp_notify_service = str(
            options.get(CONF_WHATSAPP_NOTIFY_SERVICE) or "notify.whatsapp"
        ).strip()
        self.whatsapp_recipient = str(
            options.get(CONF_WHATSAPP_RECIPIENT) or ""
        ).strip()
        self.whatsapp_send_snapshot = options.get(CONF_WHATSAPP_SEND_SNAPSHOT, True)
        self._setup_whatsapp_listeners()

        self.signal_enabled = options.get(CONF_SIGNAL_ENABLED, False)
        self.signal_notify_service = str(
            options.get(CONF_SIGNAL_NOTIFY_SERVICE) or "notify.signal"
        ).strip()
        self.signal_recipient = str(options.get(CONF_SIGNAL_RECIPIENT) or "").strip()
        self.signal_send_snapshot = options.get(CONF_SIGNAL_SEND_SNAPSHOT, True)
        self._setup_signal_listeners()
        self._setup_generic_listener()

        self.phone.configure(
            bool(options.get(CONF_PHONE_ENABLED, False)),
            str(options.get(CONF_PHONE_HOST) or DEFAULT_PHONE_HOST).strip(),
            int(options.get(CONF_PHONE_AMI_PORT) or DEFAULT_PHONE_AMI_PORT),
            int(options.get(CONF_PHONE_WS_PORT) or DEFAULT_PHONE_WS_PORT),
            str(options.get(CONF_PHONE_SECRET) or "").strip(),
        )
        self.phone.phonebook.configure(
            login_from_options(self.hass, options) if self.phone.enabled else None,
            carddav_from_options(options),
        )

        self.ai_summary_enabled = options.get(CONF_AI_SUMMARY_ENABLED, False)
        self.brainstorm_auto_suggestions = bool(
            options.get(brainstorm_bridge.CONF_BRAINSTORM_AUTO, False)
        )
        self.save_transcripts = options.get(CONF_SAVE_TRANSCRIPTS, True)
        self.call_log.configure(
            bool(options.get(CONF_CALL_LOG_ENABLED, True)),
            int(options.get(CONF_CALL_LOG_DAYS, DEFAULT_CALL_LOG_DAYS) or 0),
            str(options.get(CONF_CALL_LOG_VISIBILITY) or "own"),
        )
        self.conversation_agent = str(
            options.get(CONF_CONVERSATION_AGENT) or "conversation.home_assistant"
        ).strip()
        self.ai_prompt = str(options.get(CONF_AI_PROMPT) or DEFAULT_AI_PROMPT).strip()
        if self.ai_prompt == LEGACY_AI_PROMPT.strip():
            self.ai_prompt = DEFAULT_AI_PROMPT

        self.sync_remote_station()
        if self.remote_enabled and self.remote_url and self.shared_secret:
            self.hass.async_create_task(self.async_ping_remote())

        # Manage asymmetric reverse background polling loop
        if (
            self.asymmetric_reverse
            and self.remote_enabled
            and self.remote_url
            and self.shared_secret
        ):
            if not self._asymmetric_poll_task or self._asymmetric_poll_task.done():
                self._asymmetric_poll_task = self.hass.async_create_background_task(
                    self._async_asymmetric_poll_loop(),
                    name="chatassistant_asymmetric_poll",
                )
        else:
            if self._asymmetric_poll_task and not self._asymmetric_poll_task.done():
                self._asymmetric_poll_task.cancel()
                self._asymmetric_poll_task = None

    @callback
    def _deliver_doorbell(
        self, profile: DoorbellProfile, payload: dict[str, Any]
    ) -> int:
        """Send one profile event to all allowed open stations; count them."""
        targets = set(profile.target_stations)
        sent = 0
        for station_id in self._local_ids():
            if targets and station_id not in targets:
                continue
            if self.send_to_station(station_id, payload):
                sent += 1
        return sent

    def doorbell_payloads(self, station_id: str | None = None) -> list[dict[str, Any]]:
        """Replay each configured ring that is still actionable."""
        return self.doorbells.active_payloads(station_id)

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
            if self.presence.loaded:
                self.presence.set_station(
                    station_id, PRESENCE_DND if dnd else PRESENCE_ONLINE
                )
            self._apply_station_presence(station)
            self.broadcast_station_list()
            async_dispatcher_send(self.hass, SIGNAL_PRESENCE_UPDATED)
            _LOGGER.debug("Station %s DND set to %s", station_id, dnd)
            return True
        return False

    def _apply_station_presence(self, station: StationInfo) -> None:
        if station.is_remote:
            return
        eff = self.presence.effective(station.station_id)
        station.presence = eff
        station.dnd = eff == PRESENCE_DND or (
            station.dnd and self.presence.station(station.station_id) == PRESENCE_DND
        )
        if station.status in (STATUS_IDLE, STATUS_DND):
            station.status = STATUS_DND if station.dnd else STATUS_IDLE

    @callback
    def _on_presence_change(self) -> None:
        for st in self._stations.values():
            if not st.is_remote:
                self._apply_station_presence(st)
        self.broadcast_station_list()
        async_dispatcher_send(self.hass, SIGNAL_PRESENCE_UPDATED)

    async def async_setup_presence(self) -> None:
        """Load persisted presence settings and sync connected stations."""
        if not self.presence.loaded:
            await self.presence.async_load()
        self._on_presence_change()

    def set_hub_presence(
        self, presence: str, duration: str | int = DURATION_ALWAYS
    ) -> float | None:
        """Set hub-wide availability mode (online, away, dnd, invisible)."""
        until = self.presence.set_hub(presence, duration)
        self._on_presence_change()
        return until

    def set_station_presence(
        self,
        station_id: str,
        presence: str,
        duration: str | int = DURATION_ALWAYS,
    ) -> float | None:
        """Set availability mode for a single local station."""
        until = self.presence.set_station(station_id, presence, duration)
        self._on_presence_change()
        return until

    def _external_presence_for(self, friend: Friend | None) -> str:
        """Determine what availability status a friend/partner is allowed to see."""
        hub_mode = self.presence.hub()
        if hub_mode == PRESENCE_INVISIBLE:
            return PRESENCE_INVISIBLE
        if friend is not None:
            if friend.visibility == FRIEND_VISIBILITY_HIDE:
                return PRESENCE_INVISIBLE
            if friend.visibility == FRIEND_VISIBILITY_ALLOW:
                return PRESENCE_ONLINE
        return hub_mode

    def _station_accepts_incoming(self, station: StationInfo) -> bool:
        """True if a local station accepts an incoming call right now."""
        if station.is_remote or station.status != STATUS_IDLE or station.dnd:
            return False
        eff = self.presence.effective(station.station_id)
        if eff in (PRESENCE_DND, PRESENCE_INVISIBLE):
            return False
        return not (eff == PRESENCE_AWAY and self.away_behavior == AWAY_BEHAVIOR_REJECT)

    def set_station_quiet(self, station_id: str, duration: str | int) -> float | None:
        """Quiet mode on for a duration or off ("off"); returns its end."""
        until = self.quiet.set(station_id, duration)
        _LOGGER.debug("Station %s quiet: %s", station_id, duration)
        self.broadcast_station_list()
        return until

    async def async_setup_quiet(self) -> None:
        """Load quiet mode once and remember the stations already connected."""
        if not self.quiet.loaded:
            await self.quiet.async_load()
        for station in list(self._stations.values()):
            if not station.is_remote:
                self.quiet.seen(station.station_id, station.name)

    def _remember_station(self, station_id: str, name: str) -> None:
        if self.quiet.loaded and self.quiet.seen(station_id, name):
            async_dispatcher_send(self.hass, SIGNAL_QUIET_STATIONS)

    def rename_station(self, station_id: str, name: str) -> bool:
        """Give a local station a new display name."""
        station = self._stations.get(station_id)
        if station is None or station.is_remote:
            return False
        station.name = name
        self._remember_station(station_id, name)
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
        stations: set[str] | None = None,
    ) -> None:
        """Say the call on the chosen Echo devices (v2.13.0).

        Skipped when every called station is in quiet mode (v2.31.0).
        """
        if not self.announce_echos or in_quiet_time(
            self.announce_quiet_from, self.announce_quiet_to
        ):
            return
        if stations is not None and self.quiet.all_quiet(stations):
            return
        if self.anonymize_notifications:
            message = (
                "Es gibt eine neue ChatAssistant-Konferenz"
                if conference
                else (
                    "Es geht ein Videoanruf über ChatAssistant ein"
                    if call_mode == MODE_VIDEO
                    else "Es geht ein Anruf über ChatAssistant ein"
                )
            )
        else:
            template = (
                self.announce_conference_text if conference else self.announce_text
            )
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
            if session_id is not None and (
                session is None or session.state != STATUS_RINGING
            ):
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
        quiet_ids = (
            {sid for sid in self._local_ids() if self._stations[sid].current_peer_id}
            if callee_id == "all"
            else {callee_id}
        )
        target_label = (
            "Rundumruf"
            if callee_id == "all"
            else (
                self._stations[callee_id].label
                if callee_id in self._stations
                else callee_id
            )
        )
        try:
            await self.hass.services.async_call(
                domain,
                service,
                {
                    "title": "📞 Eingehender Anruf: ChatAssistant",
                    "message": (
                        "Eingehender Anruf · tippen zum Öffnen"
                        if self.anonymize_notifications
                        else f"{caller_name} ruft an ({target_label})"
                    ),
                    "data": {
                        "tag": f"chatassistant_call_{session_id}",
                        "clickAction": "/chatassistant/home",
                        "url": "/chatassistant/home",
                        **(SILENT_PUSH if self.quiet.all_quiet(quiet_ids) else {}),
                        "actions": [
                            {
                                "action": "open_call",
                                "title": "📹 Anruf öffnen",
                                "uri": "/chatassistant/home",
                            },
                            {
                                "action": "quick_reply_package",
                                "title": "📦 Paket ablegen",
                            },
                            {"action": "reject_call", "title": "🚫 Ablehnen"},
                        ],
                    },
                },
            )
        except Exception as err:
            _LOGGER.warning(
                "Could not send push notification via %s: %s", self.notify_service, err
            )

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
        if self.conversation_agent in BUILTIN_AGENTS:
            if not self._warned_builtin_agent:
                self._warned_builtin_agent = True
                _LOGGER.info(
                    "AI call summaries need a text assistant. "
                    "Choose one under ChatAssistant → Configure → AI"
                )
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
        try:
            summary = await async_analyze_transcript(
                self.hass, self.conversation_agent, prompt, Context()
            )
            if summary and not summary.startswith("Sorry, I had a problem"):
                _LOGGER.debug("AI call summary generated (%d characters)", len(summary))
                self.last_call_summary = {
                    "summary": summary,
                    "caller": caller_name,
                    "timestamp": time.time(),
                    "agent_used": self.conversation_agent or "default",
                }
                async_dispatcher_send(self.hass, SIGNAL_SUMMARY_UPDATED)

                # The automation event can be recorded. Its payload is metadata.
                self.hass.bus.async_fire(
                    f"{DOMAIN}_ai_summary_ready",
                    {
                        "caller": caller_name,
                        "timestamp": self.last_call_summary["timestamp"],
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
                        if pid != sid and (other := self.get_station(pid)) is not None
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
        except HomeAssistantError as err:
            _LOGGER.warning(
                "Could not generate AI call summary (%s)", err.translation_key
            )
        except Exception:  # noqa: BLE001 - outgoing text may be present in exceptions
            _LOGGER.warning("Could not publish AI call summary")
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
        public_key: dict[str, Any] | None = None,
        *,
        resume: bool = False,
        version: str | None = None,
        protocol: int | None = None,
    ) -> StationInfo:
        """Register a new station or resume an interrupted active connection."""
        grace_unsub = self._disconnect_timers.pop(station_id, None)
        was_in_grace = grace_unsub is not None
        if grace_unsub is not None:
            grace_unsub()

        old = self._stations.get(station_id)
        if old is not None and not old.is_remote:
            can_resume = (
                (was_in_grace or resume)
                and (old.current_peer_id is not None or old.conference_id is not None)
                and (old.user_id is None or old.user_id == user_id)
            )
            if can_resume:
                old.name = name
                old.connection = connection
                old.subscription_id = None
                old.last_seen = time.time()
                old.user_name = (user_name or "").strip()[:64] or None
                old.show_user = self.show_user_name
                old.user_id = user_id
                old.public_key = public_key
                old.version = version
                old.protocol = protocol
                self._remember_station(station_id, name)
                _LOGGER.debug(
                    "Station resumed active call/conference: %s (%s)", name, station_id
                )
                self.broadcast_station_list()
                return old
            # Reload or crash without a goodbye: end what the old instance
            # left open, or the peers stay "in call" with this station
            if old.conference_id:
                self.leave_conference(station_id)
            if old.current_peer_id:
                self.end_call(station_id, reason="peer_disconnected")
        self._room_transcript_consents.pop(station_id, None)
        self._phone_transcript_consents.pop(station_id, None)
        if dnd and self.presence.loaded:
            self.presence.set_station(station_id, PRESENCE_DND)
        eff = self.presence.effective(station_id)
        effective_dnd = dnd or eff == PRESENCE_DND
        self._held_events.pop(station_id, None)
        station = StationInfo(
            station_id=station_id,
            name=name,
            connection=connection,
            last_seen=time.time(),
            is_remote=False,
            dnd=effective_dnd,
            status=STATUS_DND if effective_dnd else STATUS_IDLE,
            user_name=(user_name or "").strip()[:64] or None,
            show_user=self.show_user_name,
            user_id=user_id,
            public_key=public_key,
            presence=eff,
            availability=eff,
            version=version,
            protocol=protocol,
        )
        self._stations[station_id] = station
        self._remember_station(station_id, name)
        _LOGGER.debug("Station registered: %s (%s)", name, station_id)
        self.broadcast_station_list()
        return station

    def unregister_station(
        self,
        station_id: str,
        connection: websocket_api.ActiveConnection | None = None,
        *,
        immediate: bool = False,
    ) -> None:
        """Unregister a station on disconnect, keeping a brief grace window mid-call.

        With a connection given, only that connection's registration is
        removed, so a closing old tab cannot drop a newer registration.
        """
        if station_id in self._stations and not self._stations[station_id].is_remote:
            station = self._stations[station_id]
            if connection is not None and station.connection is not connection:
                return
            if not immediate and (
                station.conference_id is not None or station.current_peer_id is not None
            ):
                # Short grace window lets mobile/Wi-Fi switches or HA WS reconnects
                # resume the open call or conference seamlessly (v2.36.0).
                old_timer = self._disconnect_timers.pop(station_id, None)
                if old_timer is not None:
                    old_timer()
                station.connection = None
                station.subscription_id = None

                @callback
                def _finalize(_now: Any = None) -> None:
                    self._disconnect_timers.pop(station_id, None)
                    self.unregister_station(station_id, immediate=True)

                self._disconnect_timers[station_id] = async_call_later(
                    self.hass, DISCONNECT_GRACE_SECONDS, _finalize
                )
                return

            grace_unsub = self._disconnect_timers.pop(station_id, None)
            if grace_unsub is not None:
                grace_unsub()
            if station.conference_id:
                self.leave_conference(station_id)
            if station.current_peer_id:
                self.end_call(station_id, reason="peer_disconnected")
            self._room_transcript_consents.pop(station_id, None)
            self._phone_transcript_consents.pop(station_id, None)
            del self._stations[station_id]
            self._held_events.pop(station_id, None)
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
            self._conference_hosts[conference_id] = station_id
            self.announce_call(
                station.label,
                "alle",
                MODE_VIDEO,
                conference=True,
                stations=self._local_ids(exclude=station_id),
            )

        existing_peers = [
            {"peer_id": peer_id, "peer_name": s.label}
            for peer_id in self._conferences[conference_id]
            if (s := self.get_station(peer_id)) and s.status == STATUS_CONFERENCE
        ]
        # Friends from other homes in this conference (v2.17.0)
        guest_peers = self.fconf.guest_peers(conference_id)

        self._conferences[conference_id].add(station_id)
        self._conference_members.setdefault(conference_id, set()).add(station_id)
        users = self._conference_users.setdefault(conference_id, {}).setdefault(
            station_id, set()
        )
        if station.user_id:
            if users and station.user_id not in users:
                self._conferences_without_verified_consent.add(conference_id)
            users.add(station.user_id)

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

            key = f"conf:{conference_id}"
            members = self._conference_members[conference_id]
            analysis_allowed = (
                conference_id not in self._conferences_without_verified_consent
                and self._transcript_analysis_allowed(key, members)
            )
            if remaining_count and self.save_transcripts:
                # Whoever leaves early gets what was said so far; the others
                # keep going and everyone gets the whole one at the end
                entries = list(
                    self._session_transcripts.get(f"conf:{conference_id}", [])
                )
                if entries:
                    self.hass.async_create_task(
                        self._async_save_transcript(
                            entries,
                            {station_id},
                            "Hauskonferenz",
                            f"{self._conference_title(conference_id)} (bis zum Verlassen)",
                            self._transcript_users({station_id}),
                            analysis_allowed=analysis_allowed,
                            is_conference=True,
                            partial=True,
                        )
                    )

            self.fconf.host_participant_left(
                conference_id, station_id, remaining_count == 0
            )
            if remaining_count == 0:
                del self._conferences[conference_id]
                self._conference_hosts.pop(conference_id, None)
                self._conference_members.pop(conference_id)
                self._conferences_without_verified_consent.discard(conference_id)
                accounts = self._conference_users.pop(conference_id, {})
                self._finish_transcript(
                    key,
                    members,
                    "Hauskonferenz",
                    self._conference_title(conference_id),
                    participant_users={
                        user_id
                        for users in accounts.values()
                        for user_id in users
                    },
                    analysis_allowed=analysis_allowed,
                )
            elif self._conference_hosts.get(conference_id) == station_id:
                self._conference_hosts[conference_id] = sorted(
                    self._conferences[conference_id]
                )[0]

        self.broadcast_conference_state(conference_id)
        self.broadcast_station_list()
        _LOGGER.info("Station %s left conference '%s'", station.label, conference_id)

    def is_conference_host(self, station_id: str, conference_id: str) -> bool:
        """True if this station is the active host of the conference."""
        return self._conference_hosts.get(conference_id) == station_id

    def conference_mute_all_others(
        self, station_id: str
    ) -> tuple[bool, str | None, int]:
        """Request every other conference participant to mute their microphone (host only)."""
        station = self.get_station(station_id)
        if station is None or not station.conference_id:
            return False, "not_in_conference", 0
        conf_id = station.conference_id
        if self._conference_hosts.get(conf_id) != station_id:
            return False, "not_host", 0
        count = 0
        for peer_id in self._conferences.get(conf_id, set()):
            if peer_id == station_id:
                continue
            self.send_to_station(
                peer_id,
                {
                    "event_type": "conference_force_mute",
                    "conference_id": conf_id,
                    "by": station.label,
                },
            )
            count += 1
        return True, None, count

    async def async_setup_user_mutes(self) -> None:
        """Load per-user mute preferences once."""
        if not self.user_mutes.loaded:
            await self.user_mutes.async_load()

    @callback
    def _on_user_mutes_changed(self, user_key: str) -> None:
        """Push updated mute preferences to connected stations of this user."""
        user_id = None if user_key == "anonymous" else user_key
        mutes = self.user_mutes.list_for(user_id)
        for station in self._stations.values():
            if not station.is_remote and (station.user_id or "anonymous") == user_key:
                self.send_to_station(
                    station.station_id,
                    {"event_type": "mutes_updated", "mutes": mutes},
                )

    def broadcast_conference_state(self, conference_id: str) -> None:
        """Notify all registered local stations about conference activity."""
        participants = len(self._conferences.get(conference_id, set()))
        payload = {
            "event_type": "conference_state_updated",
            "conference_id": conference_id,
            "participants": participants,
            "active": participants > 0,
            "host_id": self._conference_hosts.get(conference_id),
        }
        for s in self._stations.values():
            if not s.is_remote:
                self.send_to_station(s.station_id, payload)

    def broadcast_phone_transfer(
        self,
        *,
        from_station_id: str,
        from_name: str,
        target_station_id: str,
        target_name: str,
        number: str,
        label: str,
    ) -> None:
        """Notify local stations that a landline call is being transferred (v2.37.0)."""
        payload = {
            "event_type": "phone_transfer",
            "from_station_id": from_station_id,
            "from_name": from_name,
            "target_station_id": target_station_id,
            "target_name": target_name,
            "number": number,
            "label": label,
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
            cutoff = time.time() - HELD_EVENT_SECONDS
            for at, event in self._held_events.pop(station_id, []):
                if at >= cutoff:
                    self.send_to_station(station_id, event)

    def get_station(self, station_id: str) -> StationInfo | None:
        """Retrieve station info by ID."""
        return self._stations.get(station_id)

    def _caller_picture(
        self, caller_id: str, connection: websocket_api.ActiveConnection
    ) -> str | None:
        """Return the caller's picture if the recipient can read the person."""
        caller = self.get_station(caller_id)
        user = connection.user
        if caller is None or caller.is_remote or not caller.user_id or user is None:
            return None

        for person in self.hass.states.async_all("person"):
            if person.attributes.get("user_id") != caller.user_id:
                continue
            picture = person.attributes.get("entity_picture")
            if (
                isinstance(picture, str)
                and picture
                and user.permissions.check_entity(person.entity_id, POLICY_READ)
            ):
                return picture
        return None

    def list_stations(self, user_id: str | None = None) -> list[dict[str, Any]]:
        """List the stations a user may see; personal friends only for their owner."""
        out: list[dict[str, Any]] = []
        for s in self._stations.values():
            if not s.visible_to(user_id):
                continue
            item = {
                **s.to_dict(),
                "quiet": self.quiet.is_quiet(s.station_id),
                "quiet_until": self.quiet.until(s.station_id),
            }
            if not s.is_remote:
                eff = self.presence.effective(s.station_id)
                item["presence"] = eff
                item["availability"] = eff
                item["presence_until"] = (
                    self.presence.station_until_ts(s.station_id)
                    or self.presence.hub_until_ts()
                )
            out.append(item)
        return out

    def _local_ids(self, exclude: str | None = None) -> set[str]:
        """Connected local stations, e.g. everyone a conference start reaches."""
        return {
            s.station_id
            for s in self._stations.values()
            if not s.is_remote and s.station_id != exclude
        }

    def send_to_station(self, station_id: str, event_data: dict[str, Any]) -> bool:
        """Deliver a signaling event directly to a local station's WebSocket."""
        station = self._stations.get(station_id)
        if not station or station.is_remote:
            return False
        if station.subscription_id is None or station.connection is None:
            # Reconnecting mid-call (network switch): keep it for the resume
            if station.current_peer_id is None and station.conference_id is None:
                return False
            held = self._held_events.setdefault(station_id, [])
            held.append((time.time(), event_data))
            del held[:-HELD_EVENT_MAX]
            return True
        if (
            event_data.get("event_type") == "incoming_call"
            and not event_data.get("is_conference")
        ):
            # Check at delivery time, including replay on a new connection.
            picture = self._caller_picture(event_data["caller_id"], station.connection)
            if picture is not None:
                event_data = {**event_data, "caller_picture": picture}
        station.connection.send_message(
            websocket_api.event_message(station.subscription_id, event_data)
        )
        return True

    def broadcast_station_list(self) -> None:
        """Broadcast updated station directory and notify HA entity platform."""
        # Every call state change ends here: the call log follows it (v2.22.0)
        self.call_log.observe(self._stations, self._sessions.values())
        self.push.observe()
        by_user: dict[str | None, list[dict[str, Any]]] = {}
        for station in self._stations.values():
            if (
                not station.is_remote
                and station.subscription_id is not None
                and station.connection
            ):
                if station.user_id not in by_user:
                    by_user[station.user_id] = self.list_stations(station.user_id)
                station.connection.send_message(
                    websocket_api.event_message(
                        station.subscription_id,
                        {
                            "event_type": "stations_updated",
                            "stations": by_user[station.user_id],
                        },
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
        *,
        direct: bool = False,
        encrypted: dict[str, Any] | None = None,
    ) -> None:
        """Send a chat message to the paired Home Assistant; files go inline."""
        payload: dict[str, Any] = {
            "sender_id": sender_id,
            "text": text,
            "image": image,
            "timestamp": timestamp,
            "direct": direct,
        }
        if encrypted:
            payload["encrypted"] = encrypted
        if media:
            found = await self.hass.async_add_executor_job(
                find_media, self.hass, media["id"]
            )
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
        queueable = action not in ("ping", "poll_signals", "chat_e2ee_consent")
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
            "remote_provider": self.remote_provider,
            **payload,
        }
        # Only legacy non-friend pairing ever falls back to sender_nabu_url on call_offer
        if (
            action == "call_offer"
            and not self.asymmetric_reverse
            and self.friends.by_url(url_base) is None
        ):
            body["sender_nabu_url"] = self.get_my_nabu_url()

        masked_target = mask_url(url_base)
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(
                endpoint, json=body, headers=headers, timeout=timeout
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                if resp.status == 401:
                    log(
                        "Remote signal '%s' to %s was refused (401)",
                        action,
                        masked_target,
                    )
                    return {"status": "unauthorized"}
                log(
                    "Remote signal '%s' to %s returned HTTP %d",
                    action,
                    masked_target,
                    resp.status,
                )
                # 502/530 from Cloudflare or Nabu Casa: the partner is offline,
                # keep the signal for its next poll like a network error
                if self.asymmetric_reverse and queueable:
                    self._queue_partner_signal(action, payload)
        except Exception as err:  # noqa: BLE001 - network errors of any kind
            safe_err = redact_sensitive_text(str(err)) or type(err).__name__
            if action == "poll_signals":
                # The poll loop retries every few seconds; log only on state change
                if self._poll_partner_online:
                    _LOGGER.warning(
                        "Remote partner %s unreachable for polling: %s",
                        masked_target,
                        safe_err,
                    )
                self._poll_partner_online = False
                return None
            log(
                "Failed to send remote signal '%s' to %s: %s",
                action,
                masked_target,
                safe_err,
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
            return (
                (True, f"conf_{caller_id}_{callee_id}")
                if ok
                else (False, "Gast nicht erreichbar.")
            )

        if callee_id == "all":
            idle_stations = [
                s
                for s in self._stations.values()
                if s.station_id != caller_id and self._station_accepts_incoming(s)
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
            if self.push.enabled:
                self.push.incoming_call(
                    caller_id,
                    caller.label if caller else caller_id,
                    "Rundumruf",
                    call_mode,
                )
            elif self.notify_service:
                self.hass.async_create_task(
                    self.async_send_push_notification(
                        caller.label if caller else caller_id,
                        "all",
                        session_id,
                        call_mode,
                    )
                )
            self.announce_call(
                caller.label if caller else caller_id,
                "alle",
                call_mode,
                session_id,
                stations={s.station_id for s in idle_stations},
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

        if not is_conference and not callee.is_remote:
            eff_callee = self.presence.effective(callee.station_id)
            if eff_callee == PRESENCE_INVISIBLE:
                return False, f"Zielstation '{callee_id}' ist nicht erreichbar."
            if (
                eff_callee == PRESENCE_AWAY
                and self.away_behavior == AWAY_BEHAVIOR_REJECT
            ):
                return False, f"Zielstation '{callee_id}' ist derzeit abwesend."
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
        if self.push.enabled:
            if not callee.is_remote:
                self.push.incoming_call(
                    caller_id,
                    caller.label if caller else caller_id,
                    callee.label,
                    call_mode,
                    {callee_id},
                )
        elif self.notify_service:
            self.hass.async_create_task(
                self.async_send_push_notification(
                    caller.label if caller else caller_id,
                    callee_id,
                    session_id,
                    call_mode,
                )
            )
        if not callee.is_remote:
            self.announce_call(
                caller.label if caller else caller_id,
                callee.label,
                call_mode,
                session_id,
                stations={callee_id},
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
        self.call_log.note_declined(callee_id, reason)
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

        if (
            caller
            and caller.is_remote
            and any(
                s.station_id != callee_id
                and not s.is_remote
                and s.current_peer_id == caller_id
                and s.status == STATUS_RINGING
                for s in self._stations.values()
            )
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
            key = self._get_pair_key(client_id, "all")
            self._session_transcripts.pop(key, None)
            self._transcript_consents.pop(key, None)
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
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="transcript_empty")
        if len(transcript) > SUMMARY_TRANSCRIPT_MAX:
            half = SUMMARY_TRANSCRIPT_MAX // 2
            transcript = f"{transcript[:half]}\n…\n{transcript[-half:]}"
        if action == "custom":
            task = prompt.strip()
            if not task:
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="prompt_missing")
        else:
            task = TRANSCRIPT_ACTIONS[action]
        text = (
            f"{task}\n\nAntworte nur mit dem Ergebnis, ohne Rückfragen."
            f"\n\nGesprächsprotokoll:\n{transcript}"
        )
        answer = await async_analyze_transcript(
            self.hass,
            agent_id.strip() or self.conversation_agent,
            text,
            Context(),
            require_answer=True,
        )
        return answer.strip()

    async def async_brainstorm_extract(
        self, transcript: str, agent_id: str = ""
    ) -> dict[str, Any]:
        """Suggestions for Brainstorm from a protocol (v2.61.0)."""
        if not brainstorm_bridge.available(self.hass):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="brainstorm_missing")
        cats = brainstorm_bridge.categories(self.hass)
        people = brainstorm_bridge.persons(self.hass)
        prompt = brainstorm_bridge.build_prompt(cats, people, dt_util.now())
        answer = await self.async_process_transcript(
            transcript, "custom", prompt, agent_id
        )
        return {
            "items": brainstorm_bridge.parse_items(answer, cats, people, []),
            "categories": cats,
            "persons": people,
        }

    async def _async_suggest_brainstorm(
        self, filename: str, text: str, station_ids: set[str],
        participant_users: set[str],
    ) -> None:
        """Analyze a saved transcript once and publish only its proposal count."""
        try:
            agent_id = self.conversation_agent
            if (
                not self.brainstorm_auto_suggestions
                or not brainstorm_bridge.privacy_enabled(self.hass)
                or not transcript_agent_supported(
                    get_transcript_agent(self.hass, agent_id)
                )
                or not await self.transcript_index.async_start_suggestions(filename)
            ):
                return
            data = await self.async_brainstorm_extract(text, agent_id)
            proposals = [
                {**item, "suggestion_id": index}
                for index, item in enumerate(data["items"])
            ]
            if not proposals or not self.brainstorm_auto_suggestions:
                return
            if await self.transcript_index.async_set_suggestions(
                filename, proposals
            ) is None:
                return
            for station_id in station_ids:
                station = self.get_station(station_id)
                if station is not None and station.user_id in participant_users:
                    self.send_to_station(
                        station_id, {"event_type": "transcript_suggestions"}
                    )
            await self.push.async_transcript_suggestions(
                filename, len(proposals), participant_users
            )
        except Exception:  # noqa: BLE001 - errors can include the private transcript
            _LOGGER.debug("Could not prepare automatic Brainstorm suggestions")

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

    def _transcript_users(self, station_ids: set[str]) -> set[str]:
        """Snapshot local participant accounts before stations can disappear."""
        return {
            station.user_id
            for sid in station_ids
            if (station := self.get_station(sid))
            and not station.is_remote
            and station.user_id
        }

    def _transcript_analysis_allowed(self, key: str, participants: set[str]) -> bool:
        consent = self._transcript_consents.get(key)
        return bool(consent and participants <= consent[1])

    @callback
    def _finish_transcript(
        self,
        key: str,
        station_ids: set[str],
        peer_name: str,
        title: str,
        *,
        participant_users: set[str] | None = None,
        analysis_allowed: bool | None = None,
    ) -> None:
        """Hand over what was said in a finished call: file, stations, summary."""
        if analysis_allowed is None:
            analysis_allowed = (
                not key.startswith("conf:")
                and self._transcript_analysis_allowed(key, station_ids)
            )
        self._transcript_consents.pop(key, None)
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
                    participant_users if participant_users is not None
                    else self._transcript_users(station_ids),
                    analysis_allowed=analysis_allowed,
                    is_conference=key.startswith("conf:"),
                )
            )

    async def _async_save_transcript(
        self,
        entries: list[dict[str, Any]],
        station_ids: set[str],
        peer_name: str,
        title: str,
        participant_users: set[str],
        *,
        analysis_allowed: bool = False,
        is_conference: bool = False,
        partial: bool = False,
        extra: dict[str, Any] | None = None,
        notify: bool = True,
    ) -> str | None:
        """Write the transcript file and tell the stations where it is."""
        text = format_transcript(title, entries)
        try:
            filename = await self.hass.async_add_executor_job(
                save_transcript, self.hass, text
            )
        except OSError as err:
            _LOGGER.warning("Could not save call transcript: %s", err)
            return None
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
                "user_ids": sorted(participant_users),
                "conference": is_conference,
                "partial": partial,
                "preview": [
                    f"{e.get('sender', '?')}: {e.get('text', '')}"
                    for e in entries[:PREVIEW_LINES]
                ],
                **(extra or {}),
            }
        )
        for sid in station_ids if notify else ():
            station = self.get_station(sid)
            if station is None or station.user_id not in participant_users:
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
                "lines": len(entries),
            },
        )
        if analysis_allowed and self.brainstorm_auto_suggestions:
            task = self.hass.async_create_task(
                self._async_suggest_brainstorm(
                    filename, text, station_ids, participant_users
                ),
                name="chatassistant Brainstorm suggestions",
                eager_start=False,
            )
            self._brainstorm_tasks.add(task)
            task.add_done_callback(self._brainstorm_tasks.discard)
        return filename

    def phone_transcript_call_id(
        self, station_id: str, number: str, direction: str, started: float
    ) -> str | None:
        """Bind the dialog to a single live call before the user answers it."""
        candidates = (*self.phone.calls.values(), *self.phone._recent_calls.values())
        calls = [
            call for call in candidates
            if call.station_id == station_id
            and call.direction == direction
            and clean_number(call.number) == clean_number(number)
            and abs(call.started - started / 1000) < 30
            and call.answered is not None
            and call.number != ECHO_TEST
        ]
        if len(calls) == 1 and calls[0].key in self.phone.calls:
            return calls[0].key
        return None

    def grant_phone_transcript_analysis(
        self, station_id: str, call_id: str,
    ) -> bool:
        """Record the station's consent confirmation against a live phone call."""
        call = self.phone.calls.get(call_id)
        if (
            call is None
            or call.station_id != station_id
            or call.answered is None
            or call.number == ECHO_TEST
        ):
            return False
        self._phone_transcript_consents[station_id] = call.key
        return True

    async def async_save_phone_transcript(
        self,
        station_id: str,
        number: str,
        direction: str,
        started: float,
        entries: list[dict[str, Any]],
        call_id: str | None = None,
    ) -> str | None:
        """Save an opted-in landline transcript and link it to the Asterisk call."""
        if not self.save_transcripts:
            return None
        call = (
            self.phone.calls.get(call_id) or self.phone._recent_calls.get(call_id)
            if call_id is not None
            else self.phone.find_call_for_transcript(
                station_id, number, direction, started
            )
        )
        if (
            call is None
            or call.station_id != station_id
            or call.answered is None
            or call.number == ECHO_TEST
        ):
            raise HomeAssistantError("phone_call_not_found")
        lines = [
            {
                "sender": "Ich" if str(entry.get("sender")) == "Ich" else "Gegenstelle",
                "text": str(entry.get("text") or "").strip()[:2000],
                "time": float(entry.get("time") or time.time()),
            }
            for entry in entries[:3000]
        ]
        lines = [line for line in lines if line["text"]]
        if not lines:
            return None
        title = f"Telefonat mit {call.label}"
        full_transcript = "\n".join(
            f"{entry['sender']}: {entry['text']}" for entry in lines
        )
        analysis_allowed = (
            call_id is not None
            and self._phone_transcript_consents.get(station_id) == call_id
        )
        if analysis_allowed:
            del self._phone_transcript_consents[station_id]
        if self.ai_summary_enabled and analysis_allowed:
            self.hass.async_create_task(
                self.async_generate_call_summary(
                    full_transcript, call.label, {station_id}
                )
            )
        filename = await self._async_save_transcript(
            lines,
            {station_id},
            call.label,
            title,
            self._transcript_users({station_id}),
            analysis_allowed=analysis_allowed,
            extra={
                "kind": "phone",
                "phone_call_id": call.key,
                "number": call.number,
                "direction": call.direction,
                "line": call.line,
                "line_label": self.phone.line_label(call.line),
            },
        )
        if filename is not None:
            self.phone.attach_transcript(call, filename, len(lines))
        return filename

    def forward_ice_candidate(
        self, sender_id: str, target_id: str, candidate: dict[str, Any]
    ) -> None:
        """Forward an ICE candidate to peer (local or remote)."""
        if is_virtual(target_id):
            self.fconf.send_signal(
                sender_id, target_id, "ice", {"candidate": candidate}
            )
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

    def forward_renegotiate(
        self, sender_id: str, target_id: str, sdp: dict[str, Any]
    ) -> bool:
        """Pass an ICE-restart offer or answer to the partner of a running call.

        Phones that switch between Wi-Fi and mobile data get a new address;
        the media connection is then negotiated again instead of ending the
        call (v2.59.0). Only partners of the same call or conference.
        """
        if (
            sdp.get("type") not in _RENEGOTIATE_TYPES
            or not isinstance(sdp.get("sdp"), str)
            or len(sdp["sdp"]) > _RENEGOTIATE_MAX_SDP
        ):
            return False
        clean = {"type": sdp["type"], "sdp": sdp["sdp"]}
        sender = self.get_station(sender_id)
        if sender is None or sender.is_remote:
            return False
        if is_virtual(target_id):
            if sender.conference_id is None:
                return False
            return self.fconf.send_signal(sender_id, target_id, "renego", {"sdp": clean})
        target = self.get_station(target_id)
        if target is None:
            return False
        same_conf = (
            sender.conference_id is not None
            and sender.conference_id == target.conference_id
        )
        in_call = sender.current_peer_id == target_id or (
            target.current_peer_id == sender_id
        )
        if not (same_conf or in_call):
            return False
        if target.is_remote:
            self.hass.async_create_task(
                self.async_send_to_remote(
                    "renegotiate",
                    {"sender_id": sender_id, "sdp": clean},
                    target_url=target.remote_url,
                )
            )
            return True
        return self.send_to_station(
            target_id,
            {"event_type": "renegotiate", "sender_id": sender_id, "sdp": clean},
        )

    def can_direct_chat(self, sender_id: str, target_id: str) -> bool:
        """Return whether two known stations may chat without a call."""
        sender = self.get_station(sender_id)
        target = self.get_station(target_id)
        if (
            sender is None
            or sender.is_remote
            or sender_id == target_id
            or target is None
            or not target.visible_to(sender.user_id)
        ):
            return False
        if target.is_remote:
            return bool(target.online and target.remote_url)
        return bool(
            target.subscription_id is not None
            and target.connection is not None
        )

    async def async_direct_chat_keys(
        self, sender_id: str, target_id: str
    ) -> dict[str, dict[str, Any]]:
        """Return public recipient keys for an authorized direct chat."""
        if not self.can_direct_chat(sender_id, target_id):
            return {}
        target = self.get_station(target_id)
        if target is None:
            return {}
        if not target.is_remote:
            return (
                {target_id: target.public_key}
                if target.public_key is not None
                else {}
            )
        result = await self.async_send_to_remote(
            "chat_keys",
            {"sender_id": sender_id},
            target_url=target.remote_url,
            timeout=12,
        )
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("keys"), dict)
            or len(result["keys"]) > 100
        ):
            return {}
        return {
            str(station_id): key
            for station_id, key in result["keys"].items()
            if isinstance(station_id, str)
            and isinstance(key, dict)
            and 1 <= len(station_id) <= 64
            and key.get("kty") == "EC"
            and key.get("crv") == "P-256"
            and isinstance(key.get("x"), str)
            and isinstance(key.get("y"), str)
            and len(key["x"]) == 43
            and len(key["y"]) == 43
            and key["x"].replace("-", "").replace("_", "").isalnum()
            and key["y"].replace("-", "").replace("_", "").isalnum()
        }

    def forward_chat_message(
        self,
        sender_id: str,
        target_id: str,
        text: str | None,
        image: str | None,
        timestamp: float,
        media: dict[str, Any] | None = None,
        *,
        direct: bool = False,
        encrypted: dict[str, Any] | None = None,
        meta: dict[str, Any] | None = None,
    ) -> bool:
        """Forward a chat message, photo, video or voice message to the peer(s)."""
        if direct and not encrypted:
            return False
        sender_station = self.get_station(sender_id)
        if sender_station and sender_station.conference_id and not direct:
            conf_id = sender_station.conference_id
            # Guests from other homes get text and photos; uploaded videos and
            # voice messages stay on this Home Assistant (v2.18.0)
            note = text or (
                "📎 Video oder Sprachnachricht (nur im Haus abrufbar)" if media else ""
            )
            if note or image:
                self.fconf.relay_out(
                    sender_id,
                    "conf_chat",
                    {"text": note, "image": image, "timestamp": timestamp},
                )
            # A reaction or live status alone would be an empty bubble on
            # older cards: those only get real messages (v2.50.0)
            extras_only = bool(meta) and not (text or image or media)
            since = (
                CHAT_EDIT_SINCE
                if meta and any(k in meta for k in CHAT_EDIT_KEYS)
                else CHAT_EXTRAS_SINCE
            )
            for peer_id in self._conferences.get(conf_id, set()):
                if peer_id == sender_id:
                    continue
                peer = self.get_station(peer_id)
                if extras_only and (
                    peer is None or not understands_chat_extras(peer.version, since)
                ):
                    continue
                event: dict[str, Any] = {
                    "event_type": "chat_message",
                    "sender_id": sender_id,
                    "sender_name": sender_station.label,
                    "text": text,
                    "image": image,
                    "media": media,
                    "timestamp": timestamp,
                    "is_conference": True,
                }
                if meta:
                    event["meta"] = meta
                self.send_to_station(peer_id, event)
        else:
            if target_id == "all" and sender_station is not None:
                # Ring-all: the caller's card may still address everyone
                target_id = sender_station.current_peer_id or target_id
            target = self.get_station(target_id)
            if direct:
                allowed = self.can_direct_chat(sender_id, target_id)
            else:
                # Only between the two sides of a call: the card files a message
                # under its call partner's name, so a third station must not get
                # one in.
                allowed = (
                    sender_station is not None
                    and target is not None
                    and (
                        sender_station.current_peer_id == target_id
                        or target.current_peer_id == sender_id
                    )
                )
            if not allowed:
                _LOGGER.debug(
                    "Chat message from %s to %s dropped: %s",
                    sender_id,
                    target_id,
                    "direct target unavailable" if direct else "not in a call together",
                )
                return False
            if target.is_remote:
                self.hass.async_create_task(
                    self._async_send_chat_remote(
                        sender_id,
                        text,
                        image,
                        media,
                        timestamp,
                        target.remote_url,
                        direct=direct,
                        encrypted=encrypted,
                    )
                )
            else:
                if not self.send_to_station(
                    target_id,
                    {
                        "event_type": "chat_message",
                        "sender_id": sender_id,
                        "sender_name": sender_station.label,
                        "text": text,
                        "image": image,
                        "media": media,
                        "timestamp": timestamp,
                        "direct": direct,
                        "encrypted": encrypted,
                    },
                ):
                    return False

        station = self.get_station(sender_id)
        sender_name = station.label if station else sender_id
        if not direct:
            if media and not text:
                # The protocol notes that something was sent (v2.12.0)
                text_for_log = _MEDIA_LOG_LABEL.get(media.get("kind", ""), "📎 Datei")
                if self._in_call(sender_id):
                    self._session_transcripts.setdefault(
                        self._transcript_key(sender_id, target_id), []
                    ).append(
                        {
                            "sender": sender_name,
                            "text": text_for_log,
                            "time": time.time(),
                        }
                    )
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
        return True

    def owner_key_for_station(self, station_id: str) -> str:
        """Return a stable owner key for HA-side direct-chat history."""
        station = self.get_station(station_id)
        if station and station.user_id:
            return f"user:{station.user_id}"
        return f"station:{station_id}"

    def own_chat_keys(self, station_id: str) -> dict[str, dict[str, Any]]:
        """Return public keys for all local stations of the same HA user."""
        station = self.get_station(station_id)
        if station is None:
            return {}
        keys: dict[str, dict[str, Any]] = {}
        for item in self._stations.values():
            if item.is_remote or item.public_key is None:
                continue
            if station.user_id:
                if item.user_id != station.user_id:
                    continue
            elif item.station_id != station_id:
                continue
            keys[item.station_id] = item.public_key
        return keys

    def _chat_consent_pending(self) -> dict[tuple[str, str], tuple[float, str]]:
        """Get live consent requests, dropping unanswered requests after ten minutes."""
        now = time.monotonic()
        for pair, (expiry, _) in list(self._chat_consent_requests.items()):
            if expiry <= now:
                self._chat_consent_requests.pop(pair, None)
        return self._chat_consent_requests

    async def async_forward_chat_e2ee_consent(
        self, sender_id: str, target_id: str, action: str
    ) -> bool:
        """Deliver a consent decision and persist the accepted state."""
        if not self.can_direct_chat(sender_id, target_id):
            return False
        sender = self.get_station(sender_id)
        target = self.get_station(target_id)
        if sender is None or target is None:
            return False

        outgoing = (sender_id, target_id)
        incoming = (target_id, sender_id)
        pending = self._chat_consent_pending()
        request = pending.get(incoming)
        if action in ("accept", "decline") and request is None:
            return False
        if action == "request":
            request = (time.monotonic() + 600, uuid4().hex)
            pending[outgoing] = request
        request_id = request[1] if request else None

        if target.is_remote:
            result = await self.async_send_to_remote(
                "chat_e2ee_consent",
                {"sender_name": sender.label, "consent": action, "request_id": request_id},
                target_url=target.remote_url,
                timeout=12,
            )
            if not isinstance(result, dict) or result.get("status") != "ok":
                if action == "request" and pending.get(outgoing) == request:
                    pending.pop(outgoing, None)
                return False
            if action in ("accept", "decline"):
                # The remote friend is one thread, even when several local
                # stations were notified of its request.
                for pair, (_, correlation) in list(pending.items()):
                    if pair[0] == target_id and correlation == request_id:
                        pending.pop(pair, None)
        elif action in ("accept", "decline"):
            pending.pop(incoming, None)

        if action in ("accept", "disable"):
            threads = [(self.owner_key_for_station(sender_id), target_id)]
            if not target.is_remote:
                threads.append((self.owner_key_for_station(target_id), sender_id))
            await self.direct_chats.async_set_e2ee(threads, action == "accept")
        if action == "disable":
            pending.pop(outgoing, None)
            pending.pop(incoming, None)
        if target.is_remote:
            return True

        delivered = self.send_to_station(
            target_id,
            {
                "event_type": "chat_e2ee_consent",
                "sender_id": sender_id,
                "sender_name": sender.label,
                "action": action,
            },
        )
        if action == "request" and not delivered:
            pending.pop(outgoing, None)
        return delivered or action in ("accept", "disable")

    def _record_transcript_consent(
        self, key: str, sender_id: str, targets: set[str], action: str, informed: bool
    ) -> None:
        """Track an informed request and the answers from that conversation."""
        if action in ("decline", "stop"):
            self._transcript_consents.pop(key, None)
        elif informed and action == "request":
            expected, agreed = self._transcript_consents.setdefault(key, (set(), set()))
            expected.update(targets)
            agreed.add(sender_id)
        elif informed and (consent := self._transcript_consents.get(key)):
            expected, agreed = consent
            if sender_id in expected:
                agreed.add(sender_id)

    def room_transcript_consent(
        self, station_id: str, consent_id: str, action: str, local_confirmation: bool
    ) -> None:
        """Record the local user's explicit approval for one room upload."""
        if action == "accept" and local_confirmation:
            self._room_transcript_consents[station_id] = consent_id
        elif action in ("decline", "stop") and (
            self._room_transcript_consents.get(station_id) == consent_id
        ):
            del self._room_transcript_consents[station_id]

    def forward_transcript_consent(
        self, sender_id: str, action: str, informed: bool = False
    ) -> int:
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
        if targets and (station.conference_id or station.status == STATUS_CONNECTED):
            key = self._transcript_key(sender_id, targets[0])
            self._record_transcript_consent(
                key, sender_id, set(targets), action, informed
            )
        event = {
            "event_type": "transcript_consent",
            "analysis_notice": informed,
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
                        {
                            "consent": action, "sender_name": station.label,
                            **({"analysis_notice": True} if informed else {}),
                        },
                        target_url=peer.remote_url,
                    )
                )
                delivered += 1
                continue
            if self.send_to_station(peer_id, event):
                delivered += 1
        return delivered

    async def async_save_external_transcript(
        self, station_id: str, partner_name: str, entries: list[dict[str, Any]],
        consent_id: str | None = None,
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
        analysis_allowed = (
            consent_id is not None
            and self._room_transcript_consents.get(station_id) == consent_id
        )
        if analysis_allowed:
            del self._room_transcript_consents[station_id]
        filename = await self._async_save_transcript(
            lines, {station_id}, partner, f"Raum-Anruf mit {partner}",
            self._transcript_users({station_id}), analysis_allowed=analysis_allowed,
        )
        return filename is not None

    async def async_save_test_transcript(
        self, station_id: str, entries: list[dict[str, Any]]
    ) -> str | None:
        """Save a conversation simulated in the settings (v2.60.0).

        Lets the transcription and the protocol evaluation be tried without a
        call. No call_transcript event: it would attach to a recent call.
        """
        if not self.save_transcripts:
            return None
        now = time.time()
        lines = [
            {
                "sender": str(entry.get("sender") or "?").strip()[:80] or "?",
                "text": str(entry.get("text") or "").strip()[:2000],
                "time": float(entry.get("time") or now),
            }
            for entry in entries[:500]
        ]
        lines = [line for line in lines if line["text"]]
        if not lines:
            return None
        names = list(dict.fromkeys(line["sender"] for line in lines))
        return await self._async_save_transcript(
            lines,
            {station_id},
            ", ".join(names),
            f"Testgespräch: {', '.join(names)}",
            self._transcript_users({station_id}),
            analysis_allowed=True,
            extra={"test": True},
            notify=False,
        )

    def forward_mute_state(self, sender_id: str, target_id: str, muted: bool) -> None:
        """Tell the other side(s) of a call that this microphone is muted (v2.27.0)."""
        station = self.get_station(sender_id)
        if station is None:
            return
        event = {"event_type": "peer_muted", "sender_id": sender_id, "muted": muted}
        if station.conference_id:
            self.fconf.relay_out(sender_id, "conf_mute", {"muted": muted})
            for peer_id in self._conferences.get(station.conference_id, set()):
                if peer_id != sender_id:
                    self.send_to_station(peer_id, {**event, "is_conference": True})
            return
        if target_id == "all":
            target_id = station.current_peer_id or target_id
        target = self.get_station(target_id)
        # Only to the other side of the call, like chat and subtitles
        if target is None or (
            station.current_peer_id != target_id and target.current_peer_id != sender_id
        ):
            return
        if target.is_remote:
            self.hass.async_create_task(
                self.async_send_to_remote(
                    "mute_state",
                    {"sender_id": sender_id, "muted": muted},
                    target_url=target.remote_url,
                )
            )
        else:
            self.send_to_station(target_id, event)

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

    async def _async_store_remote_media(
        self, media: Any
    ) -> dict[str, Any] | str | None:
        """Save a file the partner sent inline; "bad" if it does not check out."""
        if media is None:
            return None
        if not isinstance(media, dict) or media.get("kind") not in CALL_MEDIA_KINDS:
            return "bad"
        raw = media.get("data")
        if (
            not isinstance(raw, str)
            or len(raw) > CALL_MEDIA_REMOTE_MAX_BYTES * 4 // 3 + 8
        ):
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
            result = await self.fconf.async_handle(action, data, friend)
            if action == "conf_join" and "error" not in result:
                self._conferences_without_verified_consent.update(
                    conf for conf, guests in self.fconf.guests.items() if guests
                )
            return result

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

        if action == "chat_keys":
            if self._external_presence_for(friend) == PRESENCE_INVISIBLE:
                return {"status": "offline", "keys": {}}
            owner_id = friend.user_id if friend is not None else None
            keys = {
                station.station_id: station.public_key
                for station in self._stations.values()
                if not station.is_remote
                and station.public_key is not None
                and station.connection is not None
                and station.subscription_id is not None
                and (owner_id is None or station.user_id == owner_id)
            }
            return {"status": "ok", "keys": keys}

        ext_presence = self._external_presence_for(friend)

        if action == "ping":
            if ext_presence == PRESENCE_INVISIBLE:
                return {"status": "offline", "availability": "hidden"}
            # Our version only goes to partners that may see us at all (v2.49.0)
            version = own_version_info(self.version)
            if ext_presence == PRESENCE_AWAY:
                return {"status": "ok", "availability": "away", "state": STATUS_AWAY, **version}
            if ext_presence == PRESENCE_DND:
                return {"status": "ok", "availability": "dnd", "state": STATUS_DND, **version}
            return {
                "status": "ok",
                "availability": "online",
                "state": STATUS_IDLE,
                **version,
            }

        if action == "call_offer":
            session_id = data.get("session_id", f"remote_{int(time.time())}")
            if ext_presence == PRESENCE_INVISIBLE:
                # Invisible mode hides reachability and refuses all incoming calls
                self.hass.async_create_task(
                    self.async_send_to_remote(
                        "call_reject",
                        {"callee_id": rid, "reason": "offline"},
                        target_url=remote_station.remote_url
                        if remote_station
                        else None,
                    )
                )
                return {"status": "offline", "session_id": session_id}
            if (
                ext_presence == PRESENCE_AWAY
                and self.away_behavior == AWAY_BEHAVIOR_REJECT
            ):
                self.hass.async_create_task(
                    self.async_send_to_remote(
                        "call_reject",
                        {"callee_id": rid, "reason": "away"},
                        target_url=remote_station.remote_url
                        if remote_station
                        else None,
                    )
                )
                return {"status": "away", "session_id": session_id}

            # A friend shows with the name saved here, not the one it sends
            caller_name = (
                partner_name if friend else data.get("caller_name", self.remote_name)
            )
            if not isinstance(caller_name, str):
                caller_name = self.remote_name
            caller_name = caller_name[:80]
            call_mode = data.get("call_mode", MODE_VIDEO)
            sdp = data.get("sdp", {})

            # Only free stations ring; they remember who calls, so a hangup,
            # a decline or another station picking up reaches all of them
            targets = [
                station
                for station in self._stations.values()
                if station.subscription_id is not None
                and self._station_accepts_incoming(station)
                # A personal friend rings only its owner's devices
                and (
                    friend is None
                    or friend.owner is None
                    or station.user_id == friend.owner
                )
            ]
            if not targets:
                # Tell the caller right away (also works in polling mode)
                self.hass.async_create_task(
                    self.async_send_to_remote(
                        "call_reject",
                        {"callee_id": rid, "reason": "busy"},
                        target_url=remote_station.remote_url
                        if remote_station
                        else None,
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
                self.announce_call(
                    caller_name,
                    "alle",
                    call_mode,
                    stations={station.station_id for station in targets},
                )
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

            self.push.incoming_call(
                rid,
                caller_name,
                "Freund" if friend is not None else "Partner",
                call_mode,
                {station.station_id for station in targets},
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
                    self.call_log.note_declined(station.station_id, reason)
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

        if action == "renegotiate":
            sdp = data.get("sdp")
            if (
                not isinstance(sdp, dict)
                or sdp.get("type") not in _RENEGOTIATE_TYPES
                or not isinstance(sdp.get("sdp"), str)
                or len(sdp["sdp"]) > _RENEGOTIATE_MAX_SDP
            ):
                return {"status": "invalid"}
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "renegotiate",
                            "sender_id": rid,
                            "sdp": {"type": sdp["type"], "sdp": sdp["sdp"]},
                        },
                    )
            return {"status": "ok"}

        if action == "call_end":
            reason = data.get("reason", "hangup")
            ended: list[str] = []
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    ended.append(station.station_id)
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

            # The partner hung up: save what was written along here as well
            # (v2.34.2; before, only the side that hung up kept a transcript)
            partner = remote_station.label if remote_station else partner_name
            for sid in ended:
                me = self.get_station(sid)
                self._finish_transcript(
                    self._get_pair_key(sid, rid),
                    {sid, rid},
                    partner,
                    f"Gespräch {me.label if me else sid} ↔ {partner}",
                )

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
            direct = data.get("direct") is True
            encrypted = data.get("encrypted")
            if direct and not isinstance(encrypted, dict):
                return {"error": "bad_request"}
            if direct and ext_presence == PRESENCE_INVISIBLE:
                return {"status": "offline"}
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
            if not text and not image and not media and not encrypted:
                return {"error": "bad_request"}
            if not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool):
                timestamp = time.time()
            remote = self.get_station(rid)
            for station in self._stations.values():
                if station.is_remote:
                    continue
                direct_recipient = (
                    direct
                    and remote is not None
                    and remote.visible_to(station.user_id)
                    and station.connection is not None
                    and station.subscription_id is not None
                )
                if direct_recipient or station.current_peer_id == rid:
                    if not direct and text and text.strip():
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
                            "sender_name": remote.label if remote else partner_name,
                            "direct": direct,
                            "encrypted": encrypted,
                        },
                    )
            return {"status": "ok"}

        if action == "chat_e2ee_consent":
            consent = data.get("consent")
            if consent not in ("request", "accept", "decline", "disable"):
                return {"error": "bad_request"}
            request_id = data.get("request_id")
            if consent != "disable" and (
                not isinstance(request_id, str) or len(request_id) != 32
            ):
                return {"error": "bad_request"}
            remote = self.get_station(rid)
            if remote is None:
                return {"error": "unavailable"}
            sender_name = str(data.get("sender_name") or "")[:80] or remote.label
            pending = self._chat_consent_pending()
            await self.direct_chats.async_load()
            stations = [
                station for station in self._stations.values()
                if not station.is_remote
                and remote.visible_to(station.user_id)
                and station.connection is not None
                and station.subscription_id is not None
            ]
            if consent in ("accept", "decline"):
                stations = [
                    station for station in stations
                    if pending.get((station.station_id, rid), (0, ""))[1] == request_id
                ]
            elif consent == "disable":
                stations = [
                    station for station in stations
                    if self.direct_chats.is_e2ee_enabled(
                        self.owner_key_for_station(station.station_id), rid
                    )
                ]
            if not stations:
                return {"error": "unavailable"}

            if consent in ("accept", "disable"):
                await self.direct_chats.async_set_e2ee(
                    [(self.owner_key_for_station(station.station_id), rid)
                     for station in stations],
                    consent == "accept",
                )
            for station in stations:
                station_id = station.station_id
                if consent == "request":
                    pending[rid, station_id] = (time.monotonic() + 600, request_id)
                else:
                    pending.pop((station_id, rid), None)
                    if consent == "disable":
                        pending.pop((rid, station_id), None)
                self.send_to_station(
                    station_id,
                    {
                        "event_type": "chat_e2ee_consent",
                        "sender_id": rid,
                        "sender_name": sender_name,
                        "action": consent,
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
            informed = data.get("analysis_notice") is True
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    if station.status == STATUS_CONNECTED:
                        self._record_transcript_consent(
                            self._get_pair_key(station.station_id, rid), rid,
                            {station.station_id}, consent, informed,
                        )
                    self.send_to_station(
                        station.station_id,
                        {
                            "event_type": "transcript_consent",
                            "analysis_notice": informed,
                            "sender_id": rid,
                            "sender_name": sender_name,
                            "action": consent,
                            "is_conference": False,
                        },
                    )
            return {"status": "ok"}

        if action == "mute_state":
            # The partner muted or unmuted its microphone (v2.27.0)
            muted = data.get("muted")
            if not isinstance(muted, bool):
                return {"error": "bad_request"}
            for station in self._stations.values():
                if not station.is_remote and station.current_peer_id == rid:
                    self.send_to_station(
                        station.station_id,
                        {"event_type": "peer_muted", "sender_id": rid, "muted": muted},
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

    def get_ice_servers(
        self, user_id: str | None = None, *, local_only: bool = False
    ) -> list[dict[str, Any]]:
        """Return configured ICE servers respecting ice_privacy_mode (v2.35.3)."""
        if local_only:
            return []
        servers: list[dict[str, Any]] = []
        if self.turn_server:
            turn_entry: dict[str, Any] = {"urls": self.turn_server}
            if self.turn_secret:
                turn_entry.update(turn_rest_credentials(self.turn_secret, user_id))
            elif self.turn_username:
                turn_entry["username"] = self.turn_username
            if self.turn_password and not self.turn_secret:
                turn_entry["credential"] = self.turn_password
            servers.append(turn_entry)

        ha_servers = ha_ice_servers(self.hass)
        if self.ice_privacy_mode == ICE_PRIVACY_LOCAL_ONLY:
            # Keep only user-configured / private TURN relays, suppress public STUN
            for entry in ha_servers:
                urls = entry.get("urls", "")
                if isinstance(urls, list):
                    urls_text = " ".join(str(u) for u in urls).lower()
                else:
                    urls_text = str(urls).lower()
                if (
                    "turn:" in urls_text
                    or "turns:" in urls_text
                    or entry.get("credential")
                ):
                    servers.append(entry)
            return servers

        if self.ice_privacy_mode == ICE_PRIVACY_ALL:
            servers.extend(ha_servers)
            servers.extend(
                [
                    {"urls": "stun:stun.l.google.com:19302"},
                    {"urls": "stun:stun.cloudflare.com:3478"},
                ]
            )
            return servers

        # Default (ICE_PRIVACY_NO_GOOGLE): omit Google STUN, keep HA relays & Cloudflare STUN
        for entry in ha_servers:
            urls = entry.get("urls", "")
            urls_text = (
                " ".join(str(u) for u in urls) if isinstance(urls, list) else str(urls)
            )
            if "stun.l.google.com" in urls_text.lower():
                continue
            servers.append(entry)
        servers.append({"urls": "stun:stun.cloudflare.com:3478"})
        return servers

    async def async_prune_privacy_files(self, _now: Any = None) -> dict[str, int]:
        """Prune expired snapshots, transcripts, and archived messages per TTLs."""
        removed_snaps = await self.hass.async_add_executor_job(
            prune_snapshots, self.hass, self.snapshot_retention_days
        )
        removed_transcripts = await self.hass.async_add_executor_job(
            prune_transcripts, self.hass, self.transcript_retention_days
        )
        if removed_transcripts:
            await self.transcript_index.async_remove_many(removed_transcripts)
            self.call_log.remove_phone_transcripts(removed_transcripts)
        hub = self.hass.data.get(DOMAIN, {}).get("messenger_hub")
        removed_archive = await hub.archive.async_prune() if hub is not None else 0
        counts = {
            "snapshots": removed_snaps,
            "transcripts": len(removed_transcripts),
        }
        if removed_archive:
            counts["archive_messages"] = removed_archive
        return counts

    async def async_clear_archive(self) -> int:
        """Delete every message stored in the SQLite messenger archive."""
        hub = self.hass.data.get(DOMAIN, {}).get("messenger_hub")
        return await hub.archive.async_clear() if hub is not None else 0

    async def async_clear_direct_chats(self) -> None:
        """Delete all saved direct-chat histories from Home Assistant."""
        await self.direct_chats.async_clear_all()

    async def async_clear_snapshots(self) -> int:
        """Delete every stored snapshot file immediately."""
        return await self.hass.async_add_executor_job(clear_snapshots, self.hass)

    async def async_clear_transcripts(self) -> int:
        """Delete every saved call transcript and clear the index."""
        removed = await self.hass.async_add_executor_job(clear_transcripts, self.hass)
        await self.transcript_index.async_clear()
        self.call_log.clear_phone_transcripts()
        return removed

    def privacy_overview(self) -> dict[str, Any]:
        """Return a sanitized overview of active data flows, providers and retention."""
        friends_list = list(self.friends.friends.values())
        providers = sorted(
            {prov for f in friends_list if (prov := f.public().get("provider"))}
        )
        if (
            self.remote_enabled
            and self.remote_provider
            and self.remote_provider not in providers
        ):
            providers.append(self.remote_provider)
        external_services: list[dict[str, Any]] = []
        if self.remote_enabled or friends_list:
            external_services.append(
                {
                    "id": "remote_federation",
                    "name": "Remote-Verbindungen & Freunde",
                    "active": True,
                    "providers": providers,
                    "friend_count": len(friends_list),
                    "urls_encrypted_at_rest": True,
                }
            )
        external_services.append(
            {
                "id": "webrtc_ice",
                "name": "WebRTC ICE / STUN / TURN",
                "active": True,
                "mode": self.ice_privacy_mode,
                "custom_turn": bool(self.turn_server),
                "ha_webrtc": "web_rtc" in self.hass.config.components,
            }
        )
        external_services.append(
            {
                "id": "ai_summary",
                "name": "KI-Zusammenfassung (Conversation Agent)",
                "active": bool(self.ai_summary_enabled),
                "agent": self.conversation_agent if self.ai_summary_enabled else None,
            }
        )
        external_services.append(
            {
                "id": "call_log",
                "name": "Lokales Anrufbuch",
                "active": bool(self.call_log.enabled),
                "retention_days": self.call_log.retention_days,
                "visibility": self.call_log.visibility,
            }
        )
        return {
            "ice_privacy_mode": self.ice_privacy_mode,
            "presence_mode": self.presence.hub(),
            "away_behavior": self.away_behavior,
            "retention": {
                "call_log_days": self.call_log.retention_days,
                "snapshot_retention_days": self.snapshot_retention_days,
                "transcript_retention_days": self.transcript_retention_days,
                "auto_snapshot_on_call": self.auto_snapshot_on_call,
                "save_transcripts": self.save_transcripts,
            },
            "privacy_toggles": {
                "summary_sensor_privacy": self.summary_sensor_privacy,
                "anonymize_notifications": self.anonymize_notifications,
                "messenger_send_read_receipts": self.messenger_send_read_receipts,
                "messenger_archive_enabled": bool(
                    (hub := self.hass.data.get(DOMAIN, {}).get("messenger_hub"))
                    and hub.archive.enabled
                ),
                "archive_retention_days": hub.archive.retention_days if hub else 0,
            },
            "external_services": external_services,
        }

    async def async_export_user_data(self, user_id: str | None) -> dict[str, Any]:
        """Build a GDPR Art. 15 machine-readable JSON export for the requesting user."""
        user_stations = [
            {
                "station_id": st.station_id,
                "label": st.label,
                "presence": self.presence.effective(st.station_id),
                "quiet": self.quiet.is_quiet(st.station_id),
            }
            for st in self._stations.values()
            if not st.is_remote and (user_id is None or st.user_id == user_id)
        ]
        user_station_ids = {s["station_id"] for s in user_stations}
        transcripts = await self.transcript_index.async_list(
            None, everything=False, user_id=user_id
        )
        own_calls = [
            rec
            for rec in self.call_log.records(None, user_id, is_admin=False)
            if any(
                not p.get("remote")
                and (
                    (user_id and p.get("user_id") == user_id)
                    or p.get("id") in user_station_ids
                )
                for p in rec.get("participants", [])
            )
        ]
        return {
            "exported_at": int(time.time()),
            "user_id": user_id or "anonymous",
            "stations": user_stations,
            "friends": [f.public() for f in self.friends.visible(user_id)],
            "call_log": own_calls,
            "transcripts": transcripts,
        }

    async def async_anonymized_diagnostics(self) -> dict[str, Any]:
        """Build an anonymized diagnostic report for issue reports (v2.35.4).

        Contains zero cleartext URLs, hosts, IPs, secrets, user names, or IDs.
        """
        from homeassistant.const import __version__ as ha_version

        my_url = self.get_my_nabu_url()
        friends_list = list(self.friends.friends.values())
        provider_counts: dict[str, int] = {}
        visibility_counts: dict[str, int] = {}
        for friend in friends_list:
            prov = (
                friend.public().get("provider") or "unknown"
                if friend.kind == "ha"
                else "room"
            )
            provider_counts[prov] = provider_counts.get(prov, 0) + 1
            vis = friend.visibility or "follow_hub"
            visibility_counts[vis] = visibility_counts.get(vis, 0) + 1

        local_stations = [
            s
            for s in self._stations.values()
            if not s.is_remote and not s.station_id.startswith(FRIEND_STATION_PREFIX)
        ]
        status_counts: dict[str, int] = {}
        for station in local_stations:
            st_key = station.status or STATUS_IDLE
            status_counts[st_key] = status_counts.get(st_key, 0) + 1

        hub = self.hass.data.get(DOMAIN, {}).get("messenger_hub")
        messenger_modules: dict[str, dict[str, bool]] = {}
        if hub is not None and hasattr(hub, "modules"):
            for key, mod in hub.modules.items():
                messenger_modules[str(key)] = {
                    "enabled": bool(getattr(mod, "enabled", False)),
                    "connected": bool(getattr(mod, "connected", False)),
                }

        turn_auth = "none"
        if self.turn_server:
            turn_auth = (
                "secret"
                if self.turn_secret
                else ("static" if self.turn_username else "anonymous")
            )

        payload: dict[str, Any] = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "environment": {
                "ha_version": ha_version,
                "python_version": platform.python_version(),
                "webrtc_loaded": "web_rtc" in self.hass.config.components,
                "cloud_loaded": "cloud" in self.hass.config.components,
            },
            "config_summary": {
                "remote_enabled": bool(self.remote_enabled),
                "remote_provider": self.remote_provider,
                "remote_url_configured": bool(self.remote_url),
                "remote_url_masked": mask_url(self.remote_url)
                if self.remote_url
                else None,
                "my_url_provider": url_provider(my_url) if my_url else None,
                "my_url_masked": mask_url(my_url) if my_url else None,
                "asymmetric_reverse": bool(self.asymmetric_reverse),
                "room_configured": bool(self.room_id),
                "ice_privacy_mode": self.ice_privacy_mode,
                "turn_configured": bool(self.turn_server),
                "turn_auth_mode": turn_auth,
                "presence_hub": self.presence.hub(),
                "away_behavior": self.away_behavior,
                "retention": {
                    "call_log_enabled": bool(self.call_log.enabled),
                    "call_log_days": self.call_log.retention_days,
                    "snapshot_retention_days": self.snapshot_retention_days,
                    "transcript_retention_days": self.transcript_retention_days,
                },
                "privacy_toggles": {
                    "auto_snapshot_on_call": self.auto_snapshot_on_call,
                    "summary_sensor_privacy": self.summary_sensor_privacy,
                    "anonymize_notifications": self.anonymize_notifications,
                    "messenger_send_read_receipts": self.messenger_send_read_receipts,
                },
            },
            "runtime_counts": {
                "local_stations": len(local_stations),
                "station_statuses": status_counts,
                "active_sessions": len(self._sessions),
                "active_conferences": len(self._conferences),
                "friend_count": len(friends_list),
                "friends_by_provider": provider_counts,
                "friends_by_visibility": visibility_counts,
                "call_log_records": len(
                    self.call_log.records(None, None, is_admin=True)
                ),
            },
            "messenger_modules": messenger_modules,
            "phone_landline": {
                "enabled": bool(self.phone.enabled),
                "connected": bool(getattr(self.phone, "connected", False)),
            },
        }
        # Belt-and-suspenders scrub to guarantee zero leaked URLs/secrets
        return json.loads(redact_sensitive_text(json.dumps(payload)))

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
                                await self.async_handle_remote_signal(
                                    sanitize_remote_payload(sig)
                                )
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
        self.brainstorm_auto_suggestions = False
        if tasks := list(self._brainstorm_tasks):
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        if self._asymmetric_poll_task and not self._asymmetric_poll_task.done():
            self._asymmetric_poll_task.cancel()
        self._asymmetric_poll_task = None
        self.push.async_stop()
        self.quiet.async_stop()
        self.presence.async_stop()
        self.user_mutes.async_stop()
        await self.phone.async_stop()
        self.fconf.async_unload()

        for unsub in (
            *self._telegram_unsub,
            *self._whatsapp_unsub,
            *self._signal_unsub,
        ):
            unsub()
        self._telegram_unsub.clear()
        self._whatsapp_unsub.clear()
        self._signal_unsub.clear()

        if self._generic_msg_unsub:
            self._generic_msg_unsub()
            self._generic_msg_unsub = None
        self.doorbells.async_stop()

        self._asymmetric_poll_queue.clear()
        self._stations.pop(REMOTE_PARTNER_ID, None)
        if self._friend_ping_unsub:
            self._friend_ping_unsub()
            self._friend_ping_unsub = None
        for station_id in [
            sid for sid in self._stations if sid.startswith(FRIEND_STATION_PREFIX)
        ]:
            self._stations.pop(station_id, None)
        for unsub in self._ring_timers.values():
            unsub()
        self._ring_timers.clear()
        for unsub in self._disconnect_timers.values():
            unsub()
        self._disconnect_timers.clear()
