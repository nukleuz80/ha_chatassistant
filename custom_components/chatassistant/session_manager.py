"""Session manager for ChatAssistant calling logic and remote federation."""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable
from functools import partial
import hashlib
import hmac
import json
import logging
import platform
import re
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send

from . import brainstorm_bridge
from .access import CALLS, UserAccess
from .announce import (
    ScheduledAnnouncements,
    VolumePlan,
    async_announce,
    in_quiet_time,
    render_text,
)
from .babyphone import Babyphones
from .call_log import CallLog
from .call_media import prune_media
from .camera_talk import CameraTalk
from .const import (
    AWAY_BEHAVIOR_REJECT,
    AWAY_BEHAVIOR_RING,
    CONF_AI_PROMPT,
    CONF_AI_SUMMARY_ENABLED,
    CONF_AI_VOCABULARY,
    CONF_ANNOUNCE_CONFERENCE_TEXT,
    CONF_ANNOUNCE_ECHOS,
    CONF_ANNOUNCE_QUIET_FROM,
    CONF_ANNOUNCE_QUIET_TO,
    CONF_ANNOUNCE_TEXT,
    CONF_ANONYMIZE_NOTIFICATIONS,
    CONF_ASYMMETRIC_REVERSE,
    CONF_AUTO_REGISTER,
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
    CONF_GLOBAL_REACHABILITY,
    CONF_ICE_PRIVACY_MODE,
    CONF_MESSENGER_READ_RECEIPTS,
    CONF_MY_EXTRA_URLS,
    CONF_MY_NABU_URL,
    CONF_NOTIFY_SERVICE,
    CONF_PHONE_AMI_PORT,
    CONF_PHONE_ENABLED,
    CONF_PHONE_GUARD,
    CONF_PHONE_HOST,
    CONF_PHONE_SECRET,
    CONF_PHONE_WS_PORT,
    CONF_PHONEBOOK_ENTRY,
    CONF_PHONEBOOK_HOST,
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
    DEFAULT_CALL_LOG_DAYS,
    DEFAULT_PHONE_AMI_PORT,
    DEFAULT_PHONE_HOST,
    DEFAULT_PHONE_WS_PORT,
    DEFAULT_REMOTE_PROVIDER,
    DEFAULT_SNAPSHOT_RETENTION_DAYS,
    DEFAULT_TRANSCRIPT_RETENTION_DAYS,
    DOMAIN,
    ICE_PRIVACY_ALL,
    ICE_PRIVACY_LOCAL_ONLY,
    ICE_PRIVACY_NO_GOOGLE,
    MODE_VIDEO,
    PUSH_EVENT_INCOMING,
    PUSH_EVENT_MISSED,
    REMOTE_STATION_PREFIX,
    SIGNAL_SUMMARY_UPDATED,
    STATUS_IDLE,
    STATUS_RINGING,
    TURN_CREDENTIAL_TTL,
)
from .direct_chat_store import DirectChatStore
from .door_sign import DoorSigns
from .doorbell import DoorbellManager, DoorbellProfile
from .friend_conference import FriendConference
from .friend_manager import FriendsMixin
from .friends import FRIEND_STATION_PREFIX, Friend, FriendStore
from .long_transcripts import async_evaluate_transcript
from .models import CallSession, StationInfo
from .mute_store import UserMuteStore
from .notify_channels import NotifyChannelsMixin
from .phonebook import carddav_from_options, login_from_options
from .presence import PresenceStore
from .privacy import UrlCipher, mask_url, redact_sensitive_text, url_provider
from .push import PushNotifier, silent_push
from .quiet import DURATION_ALWAYS, QuietStore
from .runtime_data import get_runtime_data
from .session import (
    CallCoordinator,
    ConferenceCoordinator,
    RemoteLink,
    StationRegistry,
    TranscriptCoordinator,
)
from .session.deadline import Deadline
from .snapshot_index import SnapshotIndex
from .snapshots import clear_snapshots_removed, prune_snapshots_removed
from .tablet_wake import TabletWake
from .telephony import PhoneManager
from .texts import home_text, preset
from .transcript_index import TranscriptIndex
from .transcripts import BUILTIN_AGENTS, clear_transcripts, prune_transcripts
from .vocabulary import clean_terms, vocabulary_request

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection


_LOGGER = logging.getLogger(__name__)
_PHONE_NUMBER = re.compile(r"[+*#()\d\s/.-]{3,}")

# Characters of a transcript sent to the conversation agent and kept on the sensor
REMOTE_PARTNER_ID = f"{REMOTE_STATION_PREFIX}partner"
# A phone switching from Wi-Fi to mobile data needs well over 5 s to reach
# Home Assistant again; the call waits this long for it (v2.59.0)
DISCONNECT_GRACE_SECONDS = 30.0
# Events for a station that is reconnecting are held this long (v2.59.0)
HELD_EVENT_SECONDS = 60.0
HELD_EVENT_MAX = 200
_RENEGOTIATE_TYPES = ("offer", "answer")
_RENEGOTIATE_MAX_SDP = 32_000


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
        self.access = UserAccess(self)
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
        self.remote_name: str = home_text(hass, "default_remote_name")
        self.remote_provider: str = DEFAULT_REMOTE_PROVIDER
        self.remote_url: str = ""
        self.shared_secret: str = ""
        self.my_nabu_url: str = ""
        self.my_extra_urls: str = ""
        self.room_id: str = ""
        self.room_name: str = home_text(hass, "default_room_name")
        self.notify_service: str = ""
        self.show_user_name: bool = True
        self.scheduled_announcements: ScheduledAnnouncements | None = None
        self.announce_echos: list[str] = []
        self.announce_text: str = home_text(hass, "default_announce_text")
        self.announce_conference_text: str = home_text(
            hass, "default_announce_conference_text"
        )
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
        self._ring_timers: dict[str, Deadline] = {}
        self._disconnect_timers: dict[str, Deadline] = {}
        # Signaling events kept while a station reconnects mid-call (v2.59.0)
        self._held_events: dict[str, list[tuple[float, dict[str, Any]]]] = {}
        self._asymmetric_poll_task: asyncio.Task[None] | None = None
        self.doorbells = DoorbellManager(hass, self._deliver_doorbell)
        self.cameras: list[dict[str, str]] = []
        self.camera_talks: dict[
            tuple[str, int], tuple[CameraTalk, asyncio.Task[None]]
        ] = {}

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
        self.ai_prompt: str = home_text(hass, "default_ai_prompt")
        self.ai_vocabulary: list[str] = []
        self.last_call_summary: dict[str, Any] = {}
        self._session_transcripts: dict[str, list[dict[str, Any]]] = {}
        self._transcript_consents: dict[str, tuple[set[str], set[str]]] = {}
        self._phone_transcript_consents: dict[str, str] = {}
        self.transcript_index = TranscriptIndex(hass)
        self.snapshot_index = SnapshotIndex(hass)
        self._camera_picture_locks: dict[str, float] = {}
        self._camera_picture_active: set[str] = set()
        self._camera_picture_hashes: dict[str, bytes] = {}
        self._camera_picture_tasks: set[asyncio.Task[Any]] = set()
        self._camera_picture_closing = False
        self._camera_picture_gen = 0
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
        self.global_reachability = True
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
        self.babyphones = Babyphones(self)
        self.door_signs = DoorSigns(hass, self)
        self.tablets = TabletWake(self)
        self.doorbells.on_question = self.tablets.doorbell
        self.stations = StationRegistry(self)
        self.conference = ConferenceCoordinator(self)
        self.calls = CallCoordinator(self)
        self.transcripts = TranscriptCoordinator(self)
        self.remote = RemoteLink(self)
        self._skip_reload = False

    def skip_next_reload(self) -> None:
        """Skip one config entry reload when only live picture switches changed."""
        self._skip_reload = True

    def take_skip_reload(self) -> bool:
        """Consume the pending skip-reload flag."""
        skip = self._skip_reload
        self._skip_reload = False
        return skip

    def _get_pair_key(self, a: str, b: str) -> str:
        """Key for two stations, with an unambiguous boundary between their IDs."""
        return json.dumps(sorted((a, b)))

    def update_config(self, options: dict[str, Any]) -> None:
        """Update federation configuration from Options Flow or entry data."""
        if self.global_reachability != (
            enabled := options.get(CONF_GLOBAL_REACHABILITY, True)
        ):
            self.global_reachability = enabled
            for station_id in self._local_ids():
                self.send_to_station(
                    station_id,
                    {"event_type": "global_reachability", "enabled": enabled},
                )
        self.remote_enabled = options.get(CONF_REMOTE_ENABLED, False)
        self.remote_name = preset(
            self.hass, "default_remote_name", options.get(CONF_REMOTE_NAME)
        )
        self.remote_provider = options.get(
            CONF_REMOTE_PROVIDER, DEFAULT_REMOTE_PROVIDER
        )
        self.remote_url = (options.get(CONF_REMOTE_URL) or "").strip().rstrip("/")
        self.shared_secret = (options.get(CONF_SHARED_SECRET) or "").strip()
        self.my_nabu_url = (options.get(CONF_MY_NABU_URL) or "").strip().rstrip("/")
        self.my_extra_urls = str(options.get(CONF_MY_EXTRA_URLS) or "")
        self.room_id = (options.get(CONF_ROOM_ID) or "").strip().lower()
        self.room_name = preset(
            self.hass, "default_room_name", options.get(CONF_ROOM_NAME)
        )
        self.notify_service = (options.get(CONF_NOTIFY_SERVICE) or "").strip()
        push_targets = options.get(CONF_PUSH_TARGETS)
        if push_targets is None and self.notify_service.startswith(
            "notify.mobile_app_"
        ):
            # Older setups named one phone as notify service: keep it, now with buttons
            push_targets = [self.notify_service]
        replies = options.get(CONF_PUSH_REPLIES)
        self.tablets.configure(options)
        self.push.configure(
            list(push_targets or []),
            bool(options.get(CONF_PUSH_OWN_USER_ONLY, True)),
            # An empty choice means "no push events", not the default
            [PUSH_EVENT_INCOMING, PUSH_EVENT_MISSED]
            if options.get(CONF_PUSH_EVENTS) is None
            else list(options[CONF_PUSH_EVENTS]),
            # An emptied field means "no quick replies", not the preset
            []
            if replies is not None and not str(replies).strip()
            else preset(self.hass, "default_push_replies", replies).splitlines(),
        )
        self.show_user_name = bool(options.get(CONF_SHOW_USER_NAME, True))
        for known in self._stations.values():
            known.show_user = self.show_user_name
        self.stations.set_auto_register(options.get(CONF_AUTO_REGISTER, False))
        plan = VolumePlan.from_options(options)
        self.scheduled_announcements = (
            ScheduledAnnouncements(self.hass, plan) if plan else None
        )
        echos = options.get(CONF_ANNOUNCE_ECHOS) or []
        self.announce_echos = [echos] if isinstance(echos, str) else list(echos)
        self.announce_text = preset(
            self.hass, "default_announce_text", options.get(CONF_ANNOUNCE_TEXT)
        )
        self.announce_conference_text = preset(
            self.hass,
            "default_announce_conference_text",
            options.get(CONF_ANNOUNCE_CONFERENCE_TEXT),
        )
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
        self.doorbells.save = (
            self._async_save_transcript
            if options.get(CONF_SAVE_TRANSCRIPTS, True)
            else None
        )
        self.doorbells.configure(options)
        self.cameras = [dict(c) for c in (options.get(CONF_CAMERAS) or [])]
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

        self.phone.guard.configure(options.get(CONF_PHONE_GUARD) or {})
        self.phone.configure(
            bool(options.get(CONF_PHONE_ENABLED, False)),
            str(options.get(CONF_PHONE_HOST) or DEFAULT_PHONE_HOST).strip(),
            int(options.get(CONF_PHONE_AMI_PORT) or DEFAULT_PHONE_AMI_PORT),
            int(options.get(CONF_PHONE_WS_PORT) or DEFAULT_PHONE_WS_PORT),
            str(options.get(CONF_PHONE_SECRET) or "").strip(),
        )
        self.phone.phonebook.configure(
            login_from_options(options) if self.phone.enabled else None,
            carddav_from_options(options),
        )
        if (
            self.phone.enabled
            and options.get(CONF_PHONEBOOK_ENTRY)
            and not options.get(CONF_PHONEBOOK_HOST)
        ):
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                "phonebook_login_needed",
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="phonebook_login_needed",
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, "phonebook_login_needed")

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
        self.ai_prompt = preset(
            self.hass, "default_ai_prompt", options.get(CONF_AI_PROMPT)
        )
        self.ai_vocabulary = clean_terms(options.get(CONF_AI_VOCABULARY))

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
            if station_id == payload.get("rung_by"):
                continue
            if self.send_to_station(station_id, payload):
                sent += 1
        self.tablets.doorbell(profile, rung_by=str(payload.get("rung_by") or ""))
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
        return self.stations.set_station_dnd(station_id, dnd)

    def _apply_station_presence(self, station: StationInfo) -> None:
        return self.stations._apply_station_presence(station)

    @callback
    def _on_presence_change(self) -> None:
        return self.stations._on_presence_change()

    async def async_setup_presence(self) -> None:
        return await self.stations.async_setup_presence()

    def set_hub_presence(self, presence: str, duration: str | int = DURATION_ALWAYS) -> float | None:
        return self.stations.set_hub_presence(presence, duration)

    def set_station_presence(self, station_id: str, presence: str, duration: str | int = DURATION_ALWAYS) -> float | None:
        return self.stations.set_station_presence(station_id, presence, duration)

    def _external_presence_for(self, friend: Friend | None) -> str:
        return self.stations._external_presence_for(friend)

    def _station_accepts_incoming(
        self, station: StationInfo, area: str = CALLS
    ) -> bool:
        return self.stations._station_accepts_incoming(station, area)

    def set_station_quiet(self, station_id: str, duration: str | int) -> float | None:
        return self.stations.set_station_quiet(station_id, duration)

    async def async_setup_quiet(self) -> None:
        return await self.stations.async_setup_quiet()

    def _remember_station(
        self, station_id: str, name: str, *, login: str | None = None
    ) -> None:
        return self.stations._remember_station(station_id, name, login=login)

    def rename_station(
        self, station_id: str, name: str, *, manual: bool = True
    ) -> bool:
        return self.stations.rename_station(station_id, name, manual=manual)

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
                home_text(self.hass, "announce_private_conference")
                if conference
                else (
                    home_text(self.hass, "announce_private_video")
                    if call_mode == MODE_VIDEO
                    else home_text(self.hass, "announce_private_audio")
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
                    "art": home_text(
                        self.hass,
                        "call_video" if call_mode == MODE_VIDEO else "call_audio",
                    ),
                },
            )

        def allowed() -> bool:
            if stations is not None and self.quiet.all_quiet(stations):
                return False
            if session_id is None:
                return True
            session = self._sessions.get(session_id)
            return session is not None and session.state == STATUS_RINGING

        if self.scheduled_announcements:
            self.scheduled_announcements.submit(
                self.announce_echos,
                message,
                allowed,
                kind="conference" if conference else call_mode,
            )
            return

        async def _run() -> None:
            if not allowed():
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
            home_text(self.hass, "call_broadcast")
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
                    "title": home_text(self.hass, "push_simple_title"),
                    "message": (
                        home_text(self.hass, "push_simple_tap")
                        if self.anonymize_notifications
                        else home_text(
                            self.hass,
                            "push_simple_calling",
                            name=caller_name,
                            target=target_label,
                        )
                    ),
                    "data": {
                        "tag": f"chatassistant_call_{session_id}",
                        "clickAction": "/chatassistant/home",
                        "url": "/chatassistant/home",
                        **(
                            silent_push(self.hass)
                            if self.quiet.all_quiet(quiet_ids)
                            else {}
                        ),
                        "actions": [
                            {
                                "action": "open_call",
                                "title": home_text(self.hass, "push_open_call"),
                                "uri": "/chatassistant/home",
                            },
                            {
                                "action": "quick_reply_package",
                                "title": home_text(self.hass, "push_parcel"),
                            },
                            {"action": "reject_call", "title": home_text(self.hass, "push_decline")},
                        ],
                    },
                },
            )
        except Exception as err:  # noqa: BLE001 - push failure must not break call setup
            _LOGGER.warning("Could not send push notification (%s)", type(err).__name__)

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
            _LOGGER.debug(
                "Could not clear the call notification (%s)", type(err).__name__
            )

    async def async_generate_call_summary(
        self,
        transcript: str,
        caller_name: str = "",
        station_ids: set[str] | None = None,
        is_conference: bool = False,
    ) -> str | None:
        """Generate an AI summary of a conversation using Home Assistant conversation agent."""
        if not self.ai_summary_enabled or not transcript.strip():
            return None
        caller_name = caller_name or home_text(self.hass, "call_visitor")
        if self.conversation_agent in BUILTIN_AGENTS:
            if not self._warned_builtin_agent:
                self._warned_builtin_agent = True
                _LOGGER.info(
                    "AI call summaries need a text assistant. "
                    "Choose one under ChatAssistant → Configure → AI"
                )
            return None
        template = self.ai_prompt
        if "{transcript}" not in template:
            template += "\n\n{transcript}"
        try:
            summary = await async_evaluate_transcript(
                self.hass,
                self.conversation_agent,
                transcript,
                vocabulary_request(
                    self.hass,
                    self.ai_vocabulary,
                    partial(template.replace, "{transcript}"),
                ),
                require_answer=False,
            )
            if summary and not summary.startswith("Sorry, I had a problem"):
                _LOGGER.debug("AI call summary generated (%d characters)", len(summary))
                # Sensor attribute and event are recorded: never a phone number
                public_caller = (
                    "Unbekannt" if _PHONE_NUMBER.fullmatch(caller_name) else caller_name
                )
                self.last_call_summary = {
                    "summary": summary,
                    "caller": public_caller,
                    "timestamp": time.time(),
                    "agent_used": self.conversation_agent or "default",
                }
                async_dispatcher_send(self.hass, SIGNAL_SUMMARY_UPDATED)

                # The automation event can be recorded. Its payload is metadata.
                self.hass.bus.async_fire(
                    f"{DOMAIN}_ai_summary_ready",
                    {
                        "caller": public_caller,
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
                summary_msg = (
                    f"✨ *{home_text(self.hass, 'summary_title', name=caller_name)}*:"
                    f"\n{summary}"
                )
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
        return self.remote._partner_polling()

    def sync_remote_station(self) -> None:
        return self.remote.sync_remote_station()

    def register_station(
        self,
        station_id: str,
        name: str,
        connection: ActiveConnection,
        dnd: bool = False,
        user_name: str | None = None,
        user_id: str | None = None,
        public_key: dict[str, Any] | None = None,
        *,
        resume: bool = False,
        version: str | None = None,
        protocol: int | None = None,
        login: str | None = None,
    ) -> StationInfo:
        return self.stations.register_station(station_id, name, connection, dnd, user_name, user_id, public_key, resume=resume, version=version, protocol=protocol, login=login)

    def unregister_station(
        self,
        station_id: str,
        connection: ActiveConnection | None = None,
        *,
        immediate: bool = False,
    ) -> None:
        return self.stations.unregister_station(station_id, connection, immediate=immediate)

    def join_conference(self, station_id: str, conference_id: str = 'hauskonferenz') -> tuple[bool, list[dict[str, Any]]]:
        return self.conference.join_conference(station_id, conference_id)

    def leave_conference(self, station_id: str) -> None:
        return self.conference.leave_conference(station_id)

    def is_conference_host(self, station_id: str, conference_id: str) -> bool:
        return self.conference.is_conference_host(station_id, conference_id)

    def conference_mute_all_others(self, station_id: str) -> tuple[bool, str | None, int]:
        return self.conference.conference_mute_all_others(station_id)

    async def async_setup_user_mutes(self) -> None:
        return await self.conference.async_setup_user_mutes()

    @callback
    def _on_user_mutes_changed(self, user_key: str) -> None:
        return self.conference._on_user_mutes_changed(user_key)

    def broadcast_conference_state(self, conference_id: str) -> None:
        return self.conference.broadcast_conference_state(conference_id)

    def broadcast_phone_transfer(self, *, from_station_id: str, from_name: str, target_station_id: str, target_name: str, number: str, label: str) -> None:
        return self.conference.broadcast_phone_transfer(from_station_id=from_station_id, from_name=from_name, target_station_id=target_station_id, target_name=target_name, number=number, label=label)

    def set_station_subscription(self, station_id: str, sub_id: int) -> None:
        return self.stations.set_station_subscription(station_id, sub_id)

    def get_station(self, station_id: str) -> StationInfo | None:
        return self.stations.get_station(station_id)

    def _caller_picture(
        self, caller_id: str, connection: ActiveConnection
    ) -> str | None:
        return self.stations._caller_picture(caller_id, connection)

    def list_stations(self, user_id: str | None = None) -> list[dict[str, Any]]:
        return self.stations.list_stations(user_id)

    def _local_ids(self, exclude: str | None = None) -> set[str]:
        return self.stations._local_ids(exclude)

    def send_to_station(self, station_id: str, event_data: dict[str, Any]) -> bool:
        return self.stations.send_to_station(station_id, event_data)

    def broadcast_station_list(self) -> None:
        return self.stations.broadcast_station_list()

    async def _async_send_chat_remote(self, sender_id: str, text: str | None, image: str | None, media: dict[str, Any] | None, timestamp: float, target_url: str | None, *, direct: bool = False, encrypted: dict[str, Any] | None = None) -> None:
        return await self.remote._async_send_chat_remote(sender_id, text, image, media, timestamp, target_url, direct=direct, encrypted=encrypted)

    async def async_send_to_remote(self, action: str, payload: dict[str, Any], target_url: str | None = None, timeout: float = 12) -> dict[str, Any] | None:
        return await self.remote.async_send_to_remote(action, payload, target_url, timeout)

    async def _async_post_remote(self, url_base: str, secret: str, action: str, payload: dict[str, Any], timeout: float, queueable: bool, quiet: bool = False) -> dict[str, Any] | None:
        return await self.remote._async_post_remote(url_base, secret, action, payload, timeout, queueable, quiet)

    def _queue_partner_signal(self, action: str, payload: dict[str, Any]) -> None:
        return self.remote._queue_partner_signal(action, payload)

    def _pop_partner_signals(self, station_id: str) -> list[dict[str, Any]]:
        return self.remote._pop_partner_signals(station_id)

    async def async_ping_remote(self) -> bool:
        return await self.remote.async_ping_remote()

    def initiate_call_offer(self, caller_id: str, callee_id: str, call_mode: str, sdp: dict[str, Any]) -> tuple[bool, str]:
        return self.calls.initiate_call_offer(caller_id, callee_id, call_mode, sdp)

    def accept_call(self, callee_id: str, caller_id: str, accepted_mode: str, sdp: dict[str, Any]) -> bool:
        return self.calls.accept_call(callee_id, caller_id, accepted_mode, sdp)

    def reject_call(self, callee_id: str, caller_id: str, reason: str = 'declined') -> None:
        return self.calls.reject_call(callee_id, caller_id, reason)

    def _start_ring_timer(self, caller_id: str, session_id: str) -> None:
        return self.calls._start_ring_timer(caller_id, session_id)

    def _start_remote_ring_timer(self, rid: str = REMOTE_PARTNER_ID) -> None:
        return self.calls._start_remote_ring_timer(rid)

    def _cancel_ring_timer(self, station_id: str) -> None:
        return self.calls._cancel_ring_timer(station_id)

    def _drop_sessions(self, station_id: str) -> None:
        return self.calls._drop_sessions(station_id)

    def end_call(self, client_id: str, reason: str = 'hangup') -> None:
        return self.calls.end_call(client_id, reason)

    def _in_call(self, sender_id: str) -> bool:
        return self.calls._in_call(sender_id)

    def _conference_title(self, conference_id: str) -> str:
        return self.conference._conference_title(conference_id)

    def current_transcript(self, station_id: str) -> list[dict[str, Any]] | None:
        return self.transcripts.current_transcript(station_id)

    async def async_process_transcript(
        self,
        transcript: str,
        action: str,
        prompt: str = "",
        agent_id: str = "",
        keywords: str = "",
    ) -> str:
        return await self.transcripts.async_process_transcript(
            transcript, action, prompt, agent_id, keywords
        )

    async def async_brainstorm_extract(self, transcript: str, agent_id: str = '') -> dict[str, Any]:
        return await self.transcripts.async_brainstorm_extract(transcript, agent_id)

    async def _async_suggest_brainstorm(self, filename: str, text: str, station_ids: set[str], participant_users: set[str]) -> None:
        return await self.transcripts._async_suggest_brainstorm(filename, text, station_ids, participant_users)

    def _transcript_key(self, sender_id: str, target_id: str) -> str:
        return self.transcripts._transcript_key(sender_id, target_id)

    def _transcript_users(self, station_ids: set[str]) -> set[str]:
        return self.transcripts._transcript_users(station_ids)

    def _transcript_analysis_allowed(self, key: str, participants: set[str]) -> bool:
        return self.transcripts._transcript_analysis_allowed(key, participants)

    @callback
    def _finish_transcript(self, key: str, station_ids: set[str], peer_name: str, title: str, *, participant_users: set[str] | None = None, analysis_allowed: bool | None = None) -> None:
        return self.transcripts._finish_transcript(key, station_ids, peer_name, title, participant_users=participant_users, analysis_allowed=analysis_allowed)

    async def _async_save_transcript(self, entries: list[dict[str, Any]], station_ids: set[str], peer_name: str, title: str, participant_users: set[str], *, analysis_allowed: bool = False, is_conference: bool = False, partial: bool = False, extra: dict[str, Any] | None = None, notify: bool = True) -> str | None:
        return await self.transcripts._async_save_transcript(entries, station_ids, peer_name, title, participant_users, analysis_allowed=analysis_allowed, is_conference=is_conference, partial=partial, extra=extra, notify=notify)

    def phone_transcript_call_id(self, station_id: str, number: str, direction: str, started: float) -> str | None:
        return self.transcripts.phone_transcript_call_id(station_id, number, direction, started)

    def grant_phone_transcript_analysis(self, station_id: str, call_id: str) -> bool:
        return self.transcripts.grant_phone_transcript_analysis(station_id, call_id)

    async def async_save_phone_transcript(self, station_id: str, number: str, direction: str, started: float, entries: list[dict[str, Any]], call_id: str | None = None) -> str | None:
        return await self.transcripts.async_save_phone_transcript(station_id, number, direction, started, entries, call_id)

    def forward_ice_candidate(self, sender_id: str, target_id: str, candidate: dict[str, Any]) -> None:
        return self.calls.forward_ice_candidate(sender_id, target_id, candidate)

    def forward_renegotiate(self, sender_id: str, target_id: str, sdp: dict[str, Any]) -> bool:
        return self.calls.forward_renegotiate(sender_id, target_id, sdp)

    def can_direct_chat(self, sender_id: str, target_id: str) -> bool:
        return self.remote.can_direct_chat(sender_id, target_id)

    async def async_direct_chat_keys(self, sender_id: str, target_id: str) -> dict[str, dict[str, Any]]:
        return await self.remote.async_direct_chat_keys(sender_id, target_id)

    def forward_chat_message(self, sender_id: str, target_id: str, text: str | None, image: str | None, timestamp: float, media: dict[str, Any] | None = None, *, direct: bool = False, encrypted: dict[str, Any] | None = None, meta: dict[str, Any] | None = None) -> bool:
        return self.remote.forward_chat_message(sender_id, target_id, text, image, timestamp, media, direct=direct, encrypted=encrypted, meta=meta)

    def owner_key_for_station(self, station_id: str) -> str:
        return self.remote.owner_key_for_station(station_id)

    def own_chat_keys(self, station_id: str) -> dict[str, dict[str, Any]]:
        return self.remote.own_chat_keys(station_id)

    def _chat_consent_pending(self) -> dict[tuple[str, str], tuple[float, str]]:
        return self.remote._chat_consent_pending()

    async def async_forward_chat_e2ee_consent(self, sender_id: str, target_id: str, action: str) -> bool:
        return await self.remote.async_forward_chat_e2ee_consent(sender_id, target_id, action)

    def _record_transcript_consent(self, key: str, sender_id: str, targets: set[str], action: str, informed: bool) -> None:
        return self.transcripts._record_transcript_consent(key, sender_id, targets, action, informed)

    def forward_transcript_consent(self, sender_id: str, action: str, informed: bool = False) -> int:
        return self.transcripts.forward_transcript_consent(sender_id, action, informed)

    async def async_save_external_transcript(self, station_id: str, partner_name: str, entries: list[dict[str, Any]]) -> bool:
        return await self.transcripts.async_save_external_transcript(station_id, partner_name, entries)

    async def async_save_test_transcript(self, station_id: str, entries: list[dict[str, Any]]) -> str | None:
        return await self.transcripts.async_save_test_transcript(station_id, entries)

    def forward_mute_state(self, sender_id: str, target_id: str, muted: bool) -> None:
        return self.calls.forward_mute_state(sender_id, target_id, muted)

    def forward_transcription(self, sender_id: str, target_id: str, text: str, is_final: bool) -> None:
        return self.transcripts.forward_transcription(sender_id, target_id, text, is_final)

    async def _async_store_remote_media(self, media: Any) -> dict[str, Any] | str | None:
        return await self.remote._async_store_remote_media(media)

    async def async_handle_remote_signal(self, data: dict[str, Any], friend: Friend | None = None) -> dict[str, Any]:
        return await self.remote.async_handle_remote_signal(data, friend)

    async def _async_handle_partner_signal(self, data: dict[str, Any], friend: Friend | None) -> dict[str, Any]:
        return await self.remote._async_handle_partner_signal(data, friend)

    def get_ice_servers(self, user_id: str | None = None, *, local_only: bool = False) -> list[dict[str, Any]]:
        return self.calls.get_ice_servers(user_id, local_only=local_only)

    async def async_prune_privacy_files(self, _now: Any = None) -> dict[str, int]:
        """Prune expired snapshots, transcripts, and archived messages per TTLs."""
        try:
            await self.hass.async_add_executor_job(prune_media, self.hass)
        except OSError as err:
            _LOGGER.warning("Call media cleanup failed: %s", type(err).__name__)
        removed_snaps = 0
        try:
            kept = await self.snapshot_index.async_kept()
            removed_snapshot_names = await self.hass.async_add_executor_job(
                lambda: prune_snapshots_removed(
                    self.hass, self.snapshot_retention_days, keep_names=kept
                )
            )
            removed_snaps = len(removed_snapshot_names)
            if removed_snapshot_names:
                await self.snapshot_index.async_remove_many(removed_snapshot_names)
        except Exception as err:  # noqa: BLE001 - never block transcript/archive cleanup
            _LOGGER.warning("Snapshot cleanup failed: %s", type(err).__name__)
        removed_transcripts = await self.hass.async_add_executor_job(
            prune_transcripts, self.hass, self.transcript_retention_days
        )
        if removed_transcripts:
            await self.transcript_index.async_remove_many(removed_transcripts)
            self.call_log.remove_phone_transcripts(removed_transcripts)
        runtime_data = get_runtime_data(self.hass)
        hub = runtime_data.messenger_hub if runtime_data is not None else None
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
        runtime_data = get_runtime_data(self.hass)
        hub = runtime_data.messenger_hub if runtime_data is not None else None
        return await hub.archive.async_clear() if hub is not None else 0

    async def async_clear_direct_chats(self) -> None:
        """Delete all saved direct-chat histories from Home Assistant."""
        await self.direct_chats.async_clear_all()

    async def async_clear_snapshots(self) -> int:
        """Delete every stored snapshot file immediately."""
        removed, removed_names = await self.hass.async_add_executor_job(
            clear_snapshots_removed, self.hass
        )
        if removed_names:
            await self.snapshot_index.async_remove_many(removed_names)
        return removed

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
                    "name": home_text(self.hass, "privacy_remote"),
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
                "name": home_text(self.hass, "privacy_ai"),
                "active": bool(self.ai_summary_enabled),
                "agent": self.conversation_agent if self.ai_summary_enabled else None,
            }
        )
        external_services.append(
            {
                "id": "call_log",
                "name": home_text(self.hass, "privacy_call_log"),
                "active": bool(self.call_log.enabled),
                "retention_days": self.call_log.retention_days,
                "visibility": self.call_log.visibility,
            }
        )
        return {
            "ice_privacy_mode": self.ice_privacy_mode,
            "global_reachability": self.global_reachability,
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
                    (rt := get_runtime_data(self.hass))
                    and (hub := rt.messenger_hub)
                    and hub.archive.enabled
                ),
                "archive_retention_days": hub.archive.retention_days if rt and hub else 0,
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
            for rec in self.call_log.records(
                None, user_id, is_admin=False, areas=self.access.areas(user_id)
            )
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

        runtime_data = get_runtime_data(self.hass)
        hub = runtime_data.messenger_hub if runtime_data is not None else None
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
        scrubbed: dict[str, Any] = json.loads(
            redact_sensitive_text(json.dumps(payload))
        )
        return scrubbed

    async def _async_asymmetric_poll_loop(self) -> None:
        return await self.remote._async_asymmetric_poll_loop()

    @callback
    def resume_deadlines(self) -> None:
        """Ring and reconnect deadlines go on after a reload where they stopped."""
        for deadline in (
            *self._ring_timers.values(),
            *self._disconnect_timers.values(),
        ):
            deadline.resume()

    async def async_unload(self) -> None:
        """Stop background work and messenger listeners on entry unload.

        The manager outlives a config entry reload, and connected dashboards
        register only once per websocket connection, so local stations,
        sessions and conferences are kept; the remote partner station is
        rebuilt from the new options by update_config().
        """
        for source in list(self.babyphones.sessions):
            self.babyphones.stop(source)
        await self.babyphones.stop_music()
        if talks := [task for _, task in self.camera_talks.values()]:
            for task in talks:
                if not task.cancelling():
                    task.cancel()
            await asyncio.gather(*talks, return_exceptions=True)
        self.brainstorm_auto_suggestions = False
        if self.scheduled_announcements:
            await self.scheduled_announcements.async_stop()
        if tasks := list(self._brainstorm_tasks):
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        if self._asymmetric_poll_task and not self._asymmetric_poll_task.done():
            self._asymmetric_poll_task.cancel()
        self._asymmetric_poll_task = None
        await self.door_signs.async_stop()
        # Before the pushes: calls that end here still clear or send theirs
        await self.phone.async_stop()
        self.push.async_stop()
        self.tablets.async_stop()
        self.quiet.async_stop()
        self.presence.async_stop()
        self.user_mutes.async_stop()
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
        self._camera_picture_closing = True
        self._camera_picture_gen += 1
        pic_tasks = list(self._camera_picture_tasks)
        for task in pic_tasks:
            task.cancel()
        if pic_tasks:
            await asyncio.gather(*pic_tasks, return_exceptions=True)
        await self.doorbells.unload()

        self._asymmetric_poll_queue.clear()
        self._stations.pop(REMOTE_PARTNER_ID, None)
        if self._friend_ping_unsub:
            self._friend_ping_unsub()
            self._friend_ping_unsub = None
        self._clear_friend_url_issue()
        for station_id in [
            sid for sid in self._stations if sid.startswith(FRIEND_STATION_PREFIX)
        ]:
            self._stations.pop(station_id, None)
        # Calls and stations stay with the manager: their deadlines wait for
        # the next setup instead of being lost (resume_deadlines).
        for deadline in (
            *self._ring_timers.values(),
            *self._disconnect_timers.values(),
        ):
            deadline.pause()
