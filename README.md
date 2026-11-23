<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="620">

### End-to-End Encrypted Video & Voice Intercom with Mutual Consent, Live Transcription, Media Chat, and Worldwide Remote Federation via Nabu Casa Cloud

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)**

</div>

---

## 🌟 Overview

**ChatAssistant** turns Home Assistant dashboards, wall tablets, laptops, and smartphones into a private, high-definition intercom system. Communication functions both **locally on the local area network** and **globally across the internet** between two independent Home Assistant instances (e.g. connecting with friends or family via Nabu Casa Cloud) — fully hardware-accelerated and **end-to-end encrypted with DTLS-SRTP**.

### 🛡️ Key Features

* **👥 Multi-Party Intercom Conference (WebRTC Mesh & Multi-Video Grid):** Group video intercom between 3+ wall tablets and dashboards with dynamic responsive 1x1, 1x2, 2x2, or 3x2 video grid and 1-click join ("Hauskonferenz") without requiring an external SFU or media server.
* **🔒 End-to-End Encryption (E2EE):** Media streams are encrypted directly on devices using standard **DTLS-SRTP**. No video or audio is ever decrypted on third-party servers.
* **🔐 Anonymous Room-Code & Magic Invite (No Nabu Casa URL Needed):** For users who do not want to share their personal Nabu Casa URL or public IP, simply agree on a secret room code (e.g. `kumpel-chat-2026`). Signaling is anonymized via the global `0.peerjs.com` broker without exposing any instance addresses!
* **🌐 Worldwide Remote Federation (Nabu Casa Cloud):** Connect two separate Home Assistant instances securely over the internet without exposing router ports.
* **🤝 Mutual Consent:** Calls require active recipient consent. Camera and microphone only turn on after clicking **`[Accept with Video]`** or **`[Accept Audio Only]`**.
* **🎥 HD Video with Picture-in-Picture (PiP):** Full-screen remote participant stream plus a floating local camera preview.
* **🎙️ Live Transcription:** Real-time speech-to-text overlay displays spoken sentences as dynamic subtitles on top of the video feed.
* **✈️ Universal Messenger Bridges (Telegram, WhatsApp, Signal):** Inbound messages from Telegram, WhatsApp (`notify.whatsapp`), or Signal (`notify.signal`) are injected live into the in-call chat drawer across all wall stations with distinctive Pro badges. Doorbell ring events automatically dispatch snapshot photos to all configured messengers, and replies in the drawer are mirrored back to messengers.
* **🎨 WashData / Bubble Card Pro Layouts:** Switch seamlessly between `layout: tile` (compact 1-row tile in Bubble Card / Pro Card style with animated status, 1-click DND, call button, and expander `⛶`), `detail` (standard intercom console), and `panel` (maximized wall display).
* **💬 Text & Media Chat with `chatassistant.send_broadcast_message`:** Integrated drawer to send text messages and live snapshots during the call, plus programmatic injection from Home Assistant automations.
* **✨ AI Call Summary via Assist & LLMs:** Automated 1–2 sentence summary of missed calls or voicemail messages using Home Assistant Conversation agents (Assist, Google AI, Claude, Ollama) with stylish Pro Card callouts.
* **📊 Home Assistant Entities:**
  * `sensor.chatassistant_online_stations`: Count and names of online stations.
  * `sensor.chatassistant_active_calls`: Currently active calls.
  * `sensor.chatassistant_last_call_summary`: Last AI conversation summary with metadata.
  * `binary_sensor.chatassistant_ringing`: Ringing status indicator for automations.
  * `chatassistant_call_event`: Native bus events for popups and notifications.
  * `chatassistant_ai_summary_ready`: Event triggered when an AI summary is ready.

---

## 🌐 Guide: Remote Connection with a Friend (via Nabu Casa Cloud)

ChatAssistant allows two Home Assistant instances to connect across the internet without opening ports in your home router. Both parties simply use their official **Home Assistant Cloud (Nabu Casa)** subscription.

```
+-----------------------------------+              +-----------------------------------+
|      Your HA Instance             |              |      Friend's HA Instance         |
|   (https://your-id.ui.nabu.casa)  |              |   (https://friend-id.ui.nabu.casa)|
+-----------------+-----------------+              +-----------------+-----------------+
                  |                                                  |
                  |  1. Signaling via HTTPS / Nabu Casa Cloud        |
                  |  (/api/chatassistant/remote_signal with PSK)      |
                  +------------------------------------------------->+
                  |  2. Mutual Consent: Friend accepts call          |
                  |<-------------------------------------------------+
                  |                                                  |
                  |  3. Direct P2P WebRTC Stream via STUN            |
                  |<================================================>|
                  |  🔒 DTLS-SRTP End-to-End Encrypted               |
```

### Requirements
1. **Both instances** have `ChatAssistant` installed.
2. **Both instances** are logged into **Home Assistant Cloud (Nabu Casa)** with Remote Control enabled (`https://<id>.ui.nabu.casa`).
3. Agree on a shared secret / pairing key (e.g., `our_secret_key_2026`).

---

### Step-by-Step Setup

#### Step 1: Find your Nabu Casa URL
* Open your ChatAssistant dashboard card: At the bottom in **"Your Nabu Casa Cloud Address"**, your URL is automatically displayed. Click **`[Copy]`**.
* Send this URL to your friend. In return, ask your friend for their Nabu Casa URL.

#### Step 2: Configure ChatAssistant on your instance
1. In Home Assistant, go to **Settings → Devices & Services**.
2. Find **ChatAssistant** and click **Configure**.
3. Fill in the options:
   * **Enable Remote Connection:** `[x]` (Checked)
   * **Partner Name:** Your friend's name (e.g., `Friend Alex`)
   * **Partner's Nabu Casa URL:** The full Nabu Casa URL of your friend (`https://friend-id.ui.nabu.casa`)
   * **Shared Secret:** The agreed secret key (`our_secret_key_2026`)
4. Click **Submit**.

#### Step 3: Your friend configures their instance
Your friend performs the identical steps on their Home Assistant instance:
1. **Settings → Devices & Services → ChatAssistant → Configure**.
2. **Enable Remote Connection:** `[x]`.
3. **Partner Name:** Your name.
4. **Partner's Nabu Casa URL:** **Your** Nabu Casa URL (`https://your-id.ui.nabu.casa`).
5. **Shared Secret:** Exactly the **same** secret key (`our_secret_key_2026`).
6. Click **Submit**.

#### Step 4: Test connection and place a call
1. Open your dashboard with the ChatAssistant card.
2. Your friend now appears with a **`🌐 Nabu Casa`** badge in the station list.
3. Click **`🔄 Check Connection`**: ChatAssistant sends an encrypted ping. Once **`✅ Partner online and reachable!`** appears, you are connected!
4. Click **`📹 Video`** or **`🎙️ Audio`**:
   * Your friend's dashboard will chime with an incoming call popup.
   * As soon as they accept, the encrypted HD video/audio stream starts!

---

## 🔒 Security & Privacy

* **Direct Peer-to-Peer:** Media streams travel directly between browsers via WebRTC (NAT-traversal facilitated by Google and Cloudflare STUN servers).
* **DTLS-SRTP Encryption:** High-grade cryptographic protection on video and audio.
* **Pre-Shared Key Authentication:** The signaling endpoint (`/api/chatassistant/remote_signal`) rejects unauthorized requests with `401 Unauthorized` using constant-time comparison to prevent timing attacks.

---

## 🚀 Installation

1. Copy `custom_components/chatassistant/` into `/config/custom_components/`.
2. Copy `custom_components/chatassistant/cards/` into `/config/www/chatassistant/`.
3. Ensure `chatassistant:` is present in `configuration.yaml`.
4. Register the Lovelace resource:
   * **URL:** `/local/chatassistant/chatassistant-card.js?v=1.8.0`
   * **Type:** `JavaScript Module`
5. Restart Home Assistant.

---

## 📱 Dashboard Integration

### As a Compact Pro Tile (`layout: tile` - Bubble Card Style):
```yaml
type: custom:chatassistant-card
title: Front Door Intercom
station_name: Hallway Tablet
layout: tile
```

### As Standard Card View (`layout: detail`):
```yaml
type: custom:chatassistant-card
title: ChatAssistant
station_name: Living Room Tablet
layout: detail
```

---

## 🗺️ Roadmap & Backlog

All planned features, market must-haves (door buzzer triggers, canned TTS quick replies, simultaneous ringing, snapshot history), and epics are documented in our **[Product Backlog (BACKLOG.md)](BACKLOG.md)**.

---

## 📄 License & Changelog

* **License:** MIT
* See [CHANGELOG.md](CHANGELOG.md) for full version history.
* See [BACKLOG.md](BACKLOG.md) for upcoming features.
