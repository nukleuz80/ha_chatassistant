"""Constants for the ChatAssistant integration."""
from __future__ import annotations

DOMAIN = "chatassistant"
CONF_CHILD_MESSENGER = "child_messenger"
# Option, rolling window in seconds, default message count. Check the longer
# window first so a daily block does not also trigger short-term alerts.
CHILD_SEND_LIMITS = (("limit_24h", 86400, 200), ("limit_10min", 600, 20))
CONF_XPLORA_ACCESS = "xplora_access"
CONF_XPLORA_PHONES = "xplora_phones"
# {user id: allowed areas}; a user without an entry is not restricted
CONF_USER_AREAS = "user_areas"
# Answer buttons of the door assistant, skipped by the Telegram chat bridge
DOOR_BUTTON = "ca-door/"
# The integration serves its own card from cards/ under this path
CARD_URL_BASE = "/chatassistant_card"
PUSH_ICONS_URL_BASE = "/chatassistant_push_icons"
PUSH_ICONS_VERSION = "v1"

# Call Statuses
STATUS_IDLE = "idle"
STATUS_DND = "dnd"
STATUS_AWAY = "away"
STATUS_INVISIBLE = "invisible"
STATUS_RINGING = "ringing"
STATUS_CONNECTED = "connected"
STATUS_CONFERENCE = "conference"
STATUS_ENDED = "ended"

# Presence / Availability Modes (v2.35.2)
PRESENCE_ONLINE = "online"
PRESENCE_AWAY = "away"
PRESENCE_DND = "dnd"
PRESENCE_INVISIBLE = "invisible"
PRESENCE_MODES = [PRESENCE_ONLINE, PRESENCE_AWAY, PRESENCE_DND, PRESENCE_INVISIBLE]

FRIEND_VISIBILITY_FOLLOW = "follow_hub"
FRIEND_VISIBILITY_HIDE = "hide"
FRIEND_VISIBILITY_ALLOW = "allow"
FRIEND_VISIBILITIES = [
    FRIEND_VISIBILITY_FOLLOW,
    FRIEND_VISIBILITY_HIDE,
    FRIEND_VISIBILITY_ALLOW,
]

CONF_AWAY_BEHAVIOR = "away_behavior"
AWAY_BEHAVIOR_RING = "ring_silent"
AWAY_BEHAVIOR_REJECT = "auto_reject"
AWAY_BEHAVIORS = [AWAY_BEHAVIOR_RING, AWAY_BEHAVIOR_REJECT]

# Call Modes
MODE_VIDEO = "video"
MODE_AUDIO = "audio"

# Events & Signals
SIGNAL_STATION_UPDATED = f"{DOMAIN}_station_updated"
SIGNAL_FRIENDS_UPDATED = f"{DOMAIN}_friends_updated"
SIGNAL_CALL_STATE = f"{DOMAIN}_call_state"
SIGNAL_NIGHT_LIGHT = f"{DOMAIN}_night_light"
SIGNAL_SUMMARY_UPDATED = f"{DOMAIN}_summary_updated"
# A local station appeared or was renamed: its quiet switch follows (v2.31.0)
SIGNAL_QUIET_STATIONS = f"{DOMAIN}_quiet_stations"
SIGNAL_PRESENCE_UPDATED = f"{DOMAIN}_presence_updated"

# Timeouts in seconds
CALL_RING_TIMEOUT = 45
STATION_TIMEOUT = 120

# Remote / Federation Configuration
CONF_REMOTE_ENABLED = "remote_enabled"
CONF_REMOTE_NAME = "remote_name"
CONF_REMOTE_URL = "remote_url"
CONF_SHARED_SECRET = "shared_secret"
CONF_MY_NABU_URL = "my_nabu_url"
CONF_MY_EXTRA_URLS = "my_extra_urls"
CONF_ROOM_ID = "room_id"
CONF_ROOM_NAME = "room_name"
CONF_NOTIFY_SERVICE = "notify_service"

# Telegram Chat Bridge Configuration
CONF_TELEGRAM_ENABLED = "telegram_enabled"
CONF_TELEGRAM_CHAT_ID = "telegram_chat_id"
CONF_TELEGRAM_SEND_SNAPSHOT = "telegram_send_snapshot"

# WhatsApp Chat Bridge Configuration
CONF_WHATSAPP_ENABLED = "whatsapp_enabled"
CONF_WHATSAPP_NOTIFY_SERVICE = "whatsapp_notify_service"
CONF_WHATSAPP_RECIPIENT = "whatsapp_recipient"
CONF_WHATSAPP_SEND_SNAPSHOT = "whatsapp_send_snapshot"

# Signal Chat Bridge Configuration
CONF_SIGNAL_ENABLED = "signal_enabled"
CONF_SIGNAL_NOTIFY_SERVICE = "signal_notify_service"
CONF_SIGNAL_RECIPIENT = "signal_recipient"
CONF_SIGNAL_SEND_SNAPSHOT = "signal_send_snapshot"

# AI Call Summary Configuration (Assist & LLM)
CONF_AI_SUMMARY_ENABLED = "ai_summary_enabled"
CONF_CONVERSATION_AGENT = "conversation_agent"
# Own sidebar page with the card (v2.54.0)
CONF_SIDEBAR_PANEL = "sidebar_panel"
CONF_AUTO_REGISTER = "auto_register"
CONF_GLOBAL_REACHABILITY = "global_reachability"
CONF_AI_PROMPT = "ai_prompt"
CONF_AI_VOCABULARY = "ai_vocabulary"
# Default up to v2.11.50, written only for door visitors; treated as the default
LEGACY_AI_PROMPT = "Fasse die folgende Nachricht/das Gespräch des Besuchers an der Haustür-Gegensprechanlage prägnant in 1-2 Sätzen zusammen:\n\n{transcript}"

HEADER_AUTH_KEY = "X-ChatAssistant-Key"
REMOTE_STATION_PREFIX = "remote_"

# Multi-Provider Federation & TURN Relay (v2.1.0)
CONF_REMOTE_PROVIDER = "remote_provider"
REMOTE_PROVIDER_NABU = "nabu_casa"
REMOTE_PROVIDER_CLOUDFLARE = "cloudflare"
REMOTE_PROVIDER_TAILSCALE = "tailscale"
REMOTE_PROVIDER_CUSTOM = "custom"
DEFAULT_REMOTE_PROVIDER = REMOTE_PROVIDER_NABU

CONF_CF_CLIENT_ID = "cf_client_id"
CONF_CF_CLIENT_SECRET = "cf_client_secret"
CONF_TURN_SERVER = "turn_server"
CONF_TURN_USERNAME = "turn_username"
CONF_TURN_PASSWORD = "turn_password"
# coturn use-auth-secret: short-lived credentials per user instead of a password
CONF_TURN_SECRET = "turn_secret"
TURN_CREDENTIAL_TTL = 12 * 3600  # seconds
CONF_ASYMMETRIC_REVERSE = "asymmetric_reverse"

# Signals buffered for a polling (asymmetric) remote partner
POLL_QUEUE_MAX = 100
POLL_QUEUE_TTL = 30  # seconds
# A partner that polled within this time gets its signals through the queue
POLL_PARTNER_WINDOW = 15  # seconds

# Visitor snapshots: stored outside /config/www and served only to logged-in users
SNAPSHOT_DIR = ("chatassistant", "snapshots")
SNAPSHOT_URL_PREFIX = "/api/chatassistant/snapshot/"
SNAPSHOT_MAX_FILES = 50
SNAPSHOT_MAX_BYTES = 5 * 1024 * 1024
SNAPSHOT_FILENAME_RE = (
    r"^(?:snap_[0-9]+_[0-9a-f]{16}\.jpg|door_[0-9a-f]{32}\.(?:jpg|png))$"
)

# Messenger modules (each one can be switched on and off in the options)
SIGNAL_MESSENGER_EVENT = f"{DOMAIN}_messenger_event"
# Sent with the user id and the event for that user's cards
SIGNAL_ARCHIVED_CHATS = f"{DOMAIN}_archived_chats"
EVENT_MESSENGER_CALL = f"{DOMAIN}_messenger_call"
MESSENGER_TELEGRAM = "telegram"
CONF_MSG_TELEGRAM_ENABLED = "messenger_telegram_enabled"
CONF_TG_API_ID = "tg_api_id"
CONF_TG_API_HASH = "tg_api_hash"
CONF_TG_PHONE = "tg_phone"
MESSENGER_WHATSAPP = "whatsapp"
CONF_MSG_WHATSAPP_ENABLED = "messenger_whatsapp_enabled"
CONF_WAHA_URL = "waha_url"
CONF_WAHA_API_KEY = "waha_api_key"
CONF_WAHA_SESSION = "waha_session"
CONF_WAHA_SUBSCRIBE_PRESENCE = "waha_subscribe_presence"
DEFAULT_WAHA_URL = "http://local-waha:3000"
DEFAULT_WAHA_SESSION = "default"
MESSENGER_SIGNAL = "signal"
CONF_MSG_SIGNAL_ENABLED = "messenger_signal_enabled"
CONF_SIGNAL_URL = "signal_url"
CONF_SIGNAL_NUMBER = "signal_number"
# Accounts that existed when "link to phone" was chosen; set while linking
CONF_SIGNAL_LINK_KNOWN = "signal_link_known"
DEFAULT_SIGNAL_URL = "http://local-signal:8080"
SIGNAL_HISTORY_STORE_KEY = f"{DOMAIN}.signal_history"
SIGNAL_HISTORY_STORE_VERSION = 1
SIGNAL_HISTORY_MAX_MESSAGES = 500
SIGNAL_HISTORY_MAX_CHATS = 300
MESSENGER_MATRIX = "matrix"
CONF_MSG_MATRIX_ENABLED = "messenger_matrix_enabled"
CONF_MATRIX_HOMESERVER = "matrix_homeserver"
CONF_MATRIX_USER = "matrix_user"
MATRIX_SESSION_STORE_KEY = f"{DOMAIN}.matrix_session"
MATRIX_SESSION_STORE_VERSION = 1
CONF_MSG_FACEBOOK_ENABLED = "messenger_facebook_enabled"
CONF_MSG_PLAYSTATION_ENABLED = "messenger_playstation_enabled"

MESSENGER_DISCORD = "discord"
CONF_MSG_DISCORD_ENABLED = "messenger_discord_enabled"
DISCORD_SESSION_STORE_KEY = f"{DOMAIN}.discord_session"
DISCORD_SESSION_STORE_VERSION = 1
TELEGRAM_SESSION_STORE_KEY = f"{DOMAIN}.telegram_session"
TELEGRAM_SESSION_STORE_VERSION = 1
MESSENGER_MEDIA_URL_PREFIX = "/api/chatassistant/messenger/media/"
MESSENGER_MEDIA_MAX_BYTES = 20 * 1024 * 1024
# Home Assistant accepts request bodies up to 16 MiB
MESSENGER_UPLOAD_MAX_BYTES = 15 * 1024 * 1024
MESSENGER_UPLOAD_URL = "/api/chatassistant/messenger/upload/{module}/{chat_id}"

# Speech-to-text (v2.9.0)
CONF_STT_ENGINE = "stt_engine"
CONF_STT_LANGUAGE = "stt_language"
CONF_CALL_TRANSCRIPTION = "call_transcription"
CONF_VOICE_AUTO_TRANSCRIBE = "voice_auto_transcribe"
CALL_TRANSCRIPTION_AUTO = "auto"
CALL_TRANSCRIPTION_HA = "ha"
CALL_TRANSCRIPTION_BROWSER = "browser"
CALL_TRANSCRIPTION_OFF = "off"
CALL_TRANSCRIPTION_MODES = [
    CALL_TRANSCRIPTION_AUTO,
    CALL_TRANSCRIPTION_HA,
    CALL_TRANSCRIPTION_BROWSER,
    CALL_TRANSCRIPTION_OFF,
]
TRANSCRIPT_STORE_KEY = "chatassistant.transcripts"
TRANSCRIPT_STORE_VERSION = 1
CONF_SAVE_TRANSCRIPTS = "save_transcripts"

# Live translation of chat messages and call captions (v1.1.0)
CONF_TRANSLATION_AGENT = "translation_agent"
CONF_TRANSLATION_LANGUAGE = "translation_language"
CONF_TRANSLATION_AUTO = "translation_auto"
TRANSLATION_STORE_KEY = "chatassistant.translations"
TRANSLATION_STORE_VERSION = 1

# Doorbell camera overlay (v2.45.0)
CONF_DOORBELL_ENABLED = "doorbell_enabled"
CONF_DOORBELL_RING_ENTITY = "doorbell_ring_entity"
CONF_DOORBELL_CAMERA_ENTITY = "doorbell_camera_entity"
CONF_DOORBELL_IMAGE_ENTITY = "doorbell_image_entity"
CONF_DOORBELL_STREAM = "doorbell_stream"
CONF_DOORBELL_UNLOCK_SCRIPT = "doorbell_unlock_script"
CONF_DOORBELL_TIMEOUT = "doorbell_timeout"
CONF_DOORBELL_PROFILES = "doorbell_profiles"
CONF_CAMERAS = "cameras"
CAMERA_STREAM_NAME_PATTERN = r"[A-Za-z0-9._~-]+"
DEFAULT_DOORBELL_TIMEOUT = 45

# User names next to device names, Echo announcements (v2.13.0)
CONF_SHOW_USER_NAME = "show_user_name"
CONF_ANNOUNCE_ECHOS = "announce_echos"
CONF_ANNOUNCE_TEXT = "announce_text"
CONF_ANNOUNCE_CONFERENCE_TEXT = "announce_conference_text"
CONF_ANNOUNCE_QUIET_FROM = "announce_quiet_from"
CONF_ANNOUNCE_QUIET_TO = "announce_quiet_to"
TRANSCRIPT_DIR = ("chatassistant", "transcripts")
TRANSCRIPT_FILENAME_RE = r"^call_\d+_[0-9a-f]{16}\.txt$"
TRANSCRIPT_MAX_FILES = 200

# Call log and statistics (v2.22.0)
CALL_LOG_STORE_KEY = f"{DOMAIN}.call_log"
CALL_LOG_MAX_RECORDS = 10000
SIGNAL_CALL_LOG_UPDATED = f"{DOMAIN}_call_log_updated"
CONF_CALL_LOG_ENABLED = "call_log_enabled"
CONF_CALL_LOG_DAYS = "call_log_days"
CONF_CALL_LOG_VISIBILITY = "call_log_visibility"
CONF_CALL_LOG_CLEAR = "call_log_clear"
DEFAULT_CALL_LOG_DAYS = 90
CALL_LOG_VISIBILITIES = ["own", "all"]

# DSGVO / Privacy Settings (v2.35.3)
CONF_ICE_PRIVACY_MODE = "ice_privacy_mode"
ICE_PRIVACY_NO_GOOGLE = "no_google"
ICE_PRIVACY_LOCAL_ONLY = "local_or_own_turn"
ICE_PRIVACY_ALL = "all"
ICE_PRIVACY_MODES = [ICE_PRIVACY_NO_GOOGLE, ICE_PRIVACY_LOCAL_ONLY, ICE_PRIVACY_ALL]

CONF_SNAPSHOT_RETENTION_DAYS = "snapshot_retention_days"
DEFAULT_SNAPSHOT_RETENTION_DAYS = 14
CONF_AUTO_SNAPSHOT_ON_CALL = "auto_snapshot_on_call"
CONF_TRANSCRIPT_RETENTION_DAYS = "transcript_retention_days"
DEFAULT_TRANSCRIPT_RETENTION_DAYS = 30
CONF_SUMMARY_SENSOR_PRIVACY = "summary_sensor_privacy"
CONF_ANONYMIZE_NOTIFICATIONS = "anonymize_notifications"
CONF_MESSENGER_READ_RECEIPTS = "messenger_send_read_receipts"
CONF_MESSENGER_SEND_TYPING = "messenger_send_typing"
# Local SQLite message archive (v2.43.0)
CONF_ARCHIVE_ENABLED = "messenger_archive_enabled"
CONF_ARCHIVE_RETENTION_DAYS = "archive_retention_days"
DEFAULT_ARCHIVE_RETENTION_DAYS = 0
CONF_LINK_PREVIEW = "link_preview"

# Statistics stage 3 (v2.23.0): messenger counter and sensors
MESSAGE_STATS_STORE_KEY = f"{DOMAIN}.message_stats"
SIGNAL_MESSAGE_STATS_UPDATED = f"{DOMAIN}_message_stats_updated"
CONF_MESSAGE_STATS_ENABLED = "message_stats_enabled"
CONF_STATS_SENSORS = "stats_sensors"

# Scheduled messenger messages (v2.24.0)
SCHEDULED_STORE_KEY = f"{DOMAIN}.scheduled"
ONCE_TEXT_STORE_KEY = f"{DOMAIN}.once_texts"

# Push notifications with reply buttons (v2.25.0)
CARD_DASHBOARD_PATH = "/chatassistant/home"
CONF_PUSH_TARGETS = "push_targets"
CONF_PUSH_OWN_USER_ONLY = "push_own_user_only"
CONF_PUSH_EVENTS = "push_events"
CONF_PUSH_REPLIES = "push_replies"
PUSH_EVENT_INCOMING = "incoming"
PUSH_EVENT_MISSED = "missed"

# Push for messenger messages, answered from the notification
CONF_MESSENGER_PUSH_TARGETS = "messenger_push_targets"
CONF_MESSENGER_PUSH_MODULES = "messenger_push_modules"
CONF_MESSENGER_PUSH_GROUPS = "messenger_push_groups"
DEFAULT_MESSENGER_PUSH_MODULES = [
    "whatsapp",
    "telegram",
    "signal",
    "matrix",
    "discord",
]
MESSENGER_PUSH_MODULES = [
    *DEFAULT_MESSENGER_PUSH_MODULES,
    "facebook",
    "playstation",
]

# Landline through the Asterisk app "Telefon (ChatAssistant)" (v2.32.0)
SIGNAL_PHONE_UPDATED = f"{DOMAIN}_phone_updated"
CONF_PHONE_ENABLED = "phone_enabled"
CONF_PHONE_HOST = "phone_host"
CONF_PHONE_SECRET = "phone_secret"
CONF_PHONE_AMI_PORT = "phone_ami_port"
CONF_PHONE_WS_PORT = "phone_ws_port"
# Phone doorman: {"enabled", "pipeline", "delay"}
CONF_PHONE_GUARD = "phone_guard"
DEFAULT_PHONE_GUARD_DELAY = 25
DEFAULT_PHONE_HOST = "127.0.0.1"
DEFAULT_PHONE_AMI_PORT = 5038
DEFAULT_PHONE_WS_PORT = 8188
PHONE_WS_PATH = "/api/chatassistant/phone/ws"
# FRITZ!Box phone book (v2.33.0) & CardDAV without FRITZ!Box (v2.39.0)
CONF_PHONEBOOK_ENTRY = "phonebook_entry"
CONF_PHONEBOOK_HOST = "phonebook_host"
CONF_PHONEBOOK_USER = "phonebook_user"
CONF_PHONEBOOK_PASSWORD = "phonebook_password"
DEFAULT_TR064_PORT = 49000
CONF_CARDDAV_URL = "carddav_url"
CONF_CARDDAV_USER = "carddav_user"
CONF_CARDDAV_PASSWORD = "carddav_password"
# Version notice between connection partners (v2.49.0). Raise PROTOCOL_VERSION
# only when older partners can no longer understand the signalling, and
# MIN_PROTOCOL_VERSION to the oldest protocol this version still talks to.
PROTOCOL_VERSION = 1
MIN_PROTOCOL_VERSION = 1
# Abilities a partner may lack; the card names the missing ones
PARTNER_FEATURES: tuple[str, ...] = (
    "chat",
    "call_media",
    "guest_conference",
    "guest_chat",
    "turn_relay",
    "chat_extras",
    "chat_edit",
)

# Read messenger chats aloud (v2.57.0 card, v2.58.0 speakers and settings)
CONF_READ_ENGINE = "read_tts_engine"
CONF_READ_TARGETS = "read_targets"
CONF_READ_LONG = "read_long_chars"
CONF_READ_SENDER = "read_sender"
CONF_READ_SKIP_MUTED = "read_skip_muted"
# Messengers by voice through Assist (#478)
CONF_VOICE_MESSAGES = "voice_messages"
# Chats an administrator offers to automations (#771)
CONF_ACTION_CONTACTS = "action_contacts"
CONF_VOICE_CONFIRM = "voice_confirm"
DEFAULT_READ_LONG = 300

# Direct chat history on Home Assistant (optional, encrypted with privacy_key or E2EE consent)
CONF_DIRECT_CHAT_HISTORY = "direct_chat_history"
CONF_DIRECT_CHAT_E2EE_DEFAULT = "direct_chat_e2ee_default"
DIRECT_CHAT_STORE_KEY = f"{DOMAIN}.direct_chats"
DIRECT_CHAT_STORE_VERSION = 1
DIRECT_CHAT_MAX_MESSAGES = 200
