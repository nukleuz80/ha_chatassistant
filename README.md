<div align="center">

<img src="brand/logo.svg" alt="ChatAssistant Logo" width="620">

### Local, End-to-End Encrypted Video & Voice Intercom with Mutual Consent, Live Transcription, and Media Chat

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)**

</div>

---

## 🌟 Overview

**ChatAssistant** turns Home Assistant dashboards, wall-mounted tablets, and smartphones into a private intercom station. All media streaming runs **100% locally** over peer-to-peer WebRTC connections without third-party cloud servers.

### 🛡️ Key Features

* **🔒 End-to-End Encryption (E2EE):** Media streams are encrypted directly on devices using standard **DTLS-SRTP**.
* **🤝 Mutual Consent:** Incoming calls require the recipient to confirm before camera or microphone access is granted (`[Accept with Video]`, `[Accept Audio Only]`, or `[Decline]`).
* **🎥 HD Video with Picture-in-Picture (PiP):** Full-screen remote video with a floating local camera preview.
* **🎙️ Live Transcription:** Real-time speech-to-text overlay displays spoken dialogue as interactive subtitles.
* **💬 Text & Media Chat:** Built-in drawer to send text messages and live camera snapshots during the call.
* **📊 Home Assistant Entities:**
  * `sensor.chatassistant_online_stations`: Count and names of connected stations.
  * `sensor.chatassistant_active_calls`: Currently connected calls.
  * `binary_sensor.chatassistant_ringing`: Ringing state indicator for house-wide automations.
  * `chatassistant_call_event`: Native Home Assistant bus event for popup triggers.

---

## 🏗️ Architecture

### Backend (`custom_components/chatassistant/`)
* `const.py` – Call states (`idle`, `ringing`, `connected`, `ended`) and constants.
* `models.py` – Data structures (`StationInfo`, `CallSession`, `ChatMessage`).
* `session_manager.py` – Call lifecycle and peer state management.
* `websocket.py` – Signaling hub via Home Assistant WebSocket API.
* `stt_bridge.py` – Speech-to-text integration interface.
* `sensor.py` & `binary_sensor.py` – Entities for dashboard status and automations.

### Frontend (`www/chatassistant/`)
* `chatassistant-card.js` – Lovelace custom card entry point.
* `modules/audio-synth.js` – Web Audio API synthesizer for ring and busy tones.
* `modules/signaling-client.js` – WebSocket client communication.
* `modules/webrtc-manager.js` – RTCPeerConnection and stream management.
* `modules/consent-dialog.js` – Mutual consent UI dialog.
* `modules/chat-overlay.js` – Text and snapshot image drawer.
* `modules/transcription.js` – Live transcription subtitle renderer.

---

## 🚀 Setup & Lovelace Configuration

Add the card to any dashboard or wrap it inside a `custom:bubble-card` pop-up:

```yaml
type: custom:chatassistant-card
title: ChatAssistant
station_name: Kitchen Tablet
```

---

## 📄 License & Changelog

* **License:** MIT
* See [CHANGELOG.md](CHANGELOG.md) for version history.
