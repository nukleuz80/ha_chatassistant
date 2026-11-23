"""Constants for the ChatAssistant integration."""
from __future__ import annotations

DOMAIN = "chatassistant"

# Call Statuses
STATUS_IDLE = "idle"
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
