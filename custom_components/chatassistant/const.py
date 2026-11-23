"""Constants for the ChatAssistant integration."""
from __future__ import annotations

DOMAIN = "chatassistant"

# Call Statuses
STATUS_IDLE = "idle"
STATUS_DND = "dnd"
STATUS_RINGING = "ringing"
STATUS_CONNECTED = "connected"
STATUS_ENDED = "ended"

# Call Modes
MODE_VIDEO = "video"
MODE_AUDIO = "audio"

# Events & Signals
SIGNAL_STATION_UPDATED = f"{DOMAIN}_station_updated"
SIGNAL_CALL_STATE = f"{DOMAIN}_call_state"

# Timeouts in seconds
CALL_RING_TIMEOUT = 45
STATION_TIMEOUT = 120

# Remote / Federation Configuration
CONF_REMOTE_ENABLED = "remote_enabled"
CONF_REMOTE_NAME = "remote_name"
CONF_REMOTE_URL = "remote_url"
CONF_SHARED_SECRET = "shared_secret"
CONF_MY_NABU_URL = "my_nabu_url"
CONF_ROOM_ID = "room_id"
CONF_ROOM_NAME = "room_name"
CONF_NOTIFY_SERVICE = "notify_service"

# Telegram Chat Bridge Configuration
CONF_TELEGRAM_ENABLED = "telegram_enabled"
CONF_TELEGRAM_CHAT_ID = "telegram_chat_id"
CONF_TELEGRAM_SEND_SNAPSHOT = "telegram_send_snapshot"

DEFAULT_REMOTE_NAME = "Kumpel (Remote)"
HEADER_AUTH_KEY = "X-ChatAssistant-Key"
REMOTE_STATION_PREFIX = "remote_"
