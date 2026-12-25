/**
 * ChatAssistant Lovelace Card
 * Self-contained modular architecture: E2EE Video & Voice Intercom with Mutual Consent,
 * Multi-Party WebRTC Mesh Intercom, Doorbell Snapshot Archiving, Live Transcription & Chat.
 * Version: 1.1.0-rc.9
 */

// Served by the integration itself (v2.8.1+), whichever way the card is loaded
const CA_ICON_URL = '/chatassistant_card/icon.svg';
const CA_XPLORA_CHAT_URL = '/chatassistant_card/xplora-chat.js';
const CA_XPLORA_DISCOVERY_INTERVAL = 60_000;
const CA_XPLORA_BANNER_DURATION = 10_000;
// Shown next to the title, so the active version is visible at a glance (v2.26.0)
const CA_VERSION = '1.1.0-rc.9';
const CA_GLOBAL_DOORBELL_KEY = 'chatassistant_global_doorbell_';
const CA_GLOBAL_REACHABILITY_KEY = 'chatassistant_global_reachability';

