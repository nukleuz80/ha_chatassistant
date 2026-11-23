# Changelog: ChatAssistant

All notable changes to this project are documented in this file.

---

## [1.3.0] - 2026-11-23

### 🔐 Anonymous P2P Room & Magic Invite Token (No Nabu Casa URL Needed)
* **Privacy-Preserving Remote Intercom:** Connect to friends and family without sharing personal Nabu Casa URLs, DuckDNS domains, or public IP addresses.
* **Global Anonymous WebRTC Signaling Broker:** Utilizes the global, secure WebRTC broker `0.peerjs.com` directly from the Lovelace card frontend.
* **Secret Room-Code Pairing:** Both parties enter the same room code (e.g. `secret-chat-2026` or a randomly generated `ca-7x4k9m`).
* **1-Click Magic Invite Copy:** Copies a pre-formatted invite text for messengers (WhatsApp, Signal, Telegram) with room ID and peer roles.
* **Role Switcher:** Dynamic `🔄 Switch Role` button resolves collisions if both parties join under the same default role.
* **Automated Partner Presence:** Continuous heartbeats and PING/PONG handshakes verify partner online status in real-time.
* **Full Feature Parity in Rooms:** Crystal-clear audio, HD video, live transcription subtitles, in-call chat, snapshots, and canned quick replies.
* **Dual Configuration Support:** Configure room codes either system-wide in Integration Options or directly in the card's interactive room modal.

---

## [1.2.0] - 2026-11-23

### 🚪 Door Strike & Quick Actions (P1)
* **In-Call Door Unlock:** Quick action button (`🔓`) in active call toolbar to trigger configured `lock.*`, `switch.*`, or `button.*` entities without leaving the video stream.
* **Visual Confirmation:** Animated overlay banner confirming unlock events.

### ⚡ Pre-Recorded Quick Replies (P1)
* **1-Click Canned Responses:** Selectable chips in the incoming call modal (📦 *Drop package*, ⏳ *Coming right down*, 🚫 *Later*) for couriers and visitors.
* **Instant Relay:** Canned messages are transmitted to the caller followed by clean call termination.

### 📢 Simultaneous Ringing & Call Hunting (P1)
* **House-Wide Broadcast:** `📢 Call All Stations` button rings all idle tablets simultaneously.
* **First-to-Answer Handshake:** First station to accept claims the call (`call_claimed_by_peer`); others stop ringing immediately.

### 📜 Call History & History Tab (P2)
* **Persistent Call Log:** Dedicated `📜 History` tab displaying past calls (Connected, Missed, Rejected, Quick Reply) with timestamps and durations.
* **Clear History:** 1-click purge button for stored call records.

---

## [1.1.0] - 2026-11-23

### 🌐 Remote Federation & Nabu Casa Cloud
* **Global Remote Federation:** Connect two separate Home Assistant instances directly via Nabu Casa Cloud without router port-forwarding.
* **Secure Signaling Endpoint:** Added `/api/chatassistant/remote_signal` HTTP view to route call offers, ICE candidates, transcriptions, and chat messages via HTTPS.
* **Pre-Shared Key Authentication (PSK):** Constant-time cryptographic digest verification prevents unauthorized signaling and timing attacks.
* **Automatic Nabu Casa URL Detection:** Own cloud URL is auto-discovered and displayed with a one-click copy button on the card.
* **STUN Server Expansion:** Added Google and Cloudflare STUN servers (`stun:stun.l.google.com:19302`, `stun:stun.cloudflare.com:3478`) for resilient NAT traversal.
* **Options Flow & UI Configuration:** Added interactive Options Flow under *Settings → Devices & Services → ChatAssistant → Configure*.
* **Live Connection Ping:** Added `chatassistant/ping_remote` WebSocket command and card button for instant partner status checks.

---

## [1.0.1] - 2026-11-23

### 🎨 Design & Branding
* **Vector Logo & Assets:** Added official vector graphics (`logo.svg`, `icon.svg`) across documentation and branding assets.
* **Card Header Branding:** Incorporated ChatAssistant icon into the Lovelace card header.
* **Auto-Import Flow:** Initialized automatic config entry import.

---

## [1.0.0] - 2026-11-23

### 🎉 Initial Release
* **🔒 End-to-End Encryption (E2EE):** WebRTC media with hardware-grade DTLS-SRTP encryption.
* **🤝 Mutual Consent:** Recipient must approve camera and microphone activation before streaming begins.
* **🎥 HD Video & Duplex Audio:** High-definition video with floating local camera preview and noise suppression.
* **🎙️ Live Transcription:** Real-time subtitle overlay for spoken dialogue.
* **💬 Text & Media Chat:** In-call drawer for instant messages and photo snapshots.
* **📊 Home Assistant Entities:** Sensors and binary sensors for call state and station monitoring.
