# Changelog: ChatAssistant

All notable changes to this project will be documented in this file.

---

## [1.0.1] - 2026-11-23

### 🎨 Design & Branding
* **Official Vector Branding:** Integrated high-resolution ChatAssistant logo and icon assets (`logo.svg` and `icon.svg`) across documentation and repository root (`brand/`).
* **Card Header Branding:** Incorporated the ChatAssistant emblem directly into the Lovelace card header.
* **Auto-import Flow:** Automatic configuration entry initialization on integration startup.

---

## [1.0.0] - 2026-11-23

### 🎉 Initial Release

* **🔒 End-to-End Encryption (E2EE):** Fully local peer-to-peer WebRTC video and audio streams secured with DTLS-SRTP.
* **🤝 Mutual Consent Handshake:** Explicit privacy confirmation before microphone and camera hardware are activated.
* **🎥 HD Video & Full Duplex Audio:** Support for high definition video and Opus audio with noise suppression and echo cancellation.
* **🎙️ Live Transcription:** Real-time subtitle overlay for spoken dialogue.
* **💬 Text & Media Chat:** In-call drawer for instant messaging and camera snapshot sharing.
* **📊 Home Assistant Entities:**
  * `sensor.chatassistant_online_stations`: Count of online stations.
  * `sensor.chatassistant_active_calls`: Currently active calls.
  * `binary_sensor.chatassistant_ringing`: Ringing indicator for smart home automations.
  * `chatassistant_call_event`: Native Home Assistant bus events for custom automations.
* **🧩 Modular Architecture:** Clean separation into ES modules on the frontend and typed Python modules on the backend.
