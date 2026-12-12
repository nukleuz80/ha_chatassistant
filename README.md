<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="560">

### Intercom, messengers and landline in one Home Assistant card – local and end-to-end encrypted

`House Conference` · `Friends & Room-Code` · `Telegram · WhatsApp · Signal · Matrix · Discord` · `Xplora Watch` · `FRITZ!Box Landline` · `Subtitles & AI`

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)** &nbsp;|&nbsp; **[📚 Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki)**

[![Open in the Marketplace](https://img.shields.io/badge/Marketplace-Open%20Repository-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)
[![Add Integration](https://img.shields.io/badge/Home%20Assistant-Add%20Integration-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)
[![Release](https://img.shields.io/badge/Release-v2.66.0-blue.svg?style=flat-square)](CHANGELOG.md)
[![Privacy](https://img.shields.io/badge/GDPR-Privacy%20Policy-green.svg?style=flat-square)](PRIVACY.md)
[![Wiki](https://img.shields.io/badge/Docs-Wiki-6f42c1.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki)
[![E2EE](https://img.shields.io/badge/Security-DTLS--SRTP%20E2EE-green.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki/Friends-and-Remote-Connections)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)
![Vibe Coded](https://img.shields.io/badge/Built%20with-Vibe%20Coding-ff69b4?style=flat-square)

</div>

---

## 💡 What is ChatAssistant?

**ChatAssistant** turns your Home Assistant dashboards, wall tablets, phones and computers into a private **video and voice intercom**, a **messenger hub** and a **landline phone via your FRITZ!Box**. Everything lives in a single card (`custom:chatassistant-card`) that the integration ships itself.

Call the kids' room from the kitchen tablet, talk to every room at once, see the door camera the moment someone rings, answer Telegram and WhatsApp messages on the wall tablet, or make calls through your FRITZ!Box – without a cloud account and without a media server.

> [!TIP]
> **📚 Complete documentation in the [ChatAssistant Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki):** [Quick Start in 5 minutes](https://github.com/nukleuz80/ha_chatassistant/wiki/Quick-Start), step-by-step guides for every module, [Settings reference](https://github.com/nukleuz80/ha_chatassistant/wiki/Settings), [Services & Bus Events](https://github.com/nukleuz80/ha_chatassistant/wiki/Services-and-Events), [Automations & Examples](https://github.com/nukleuz80/ha_chatassistant/wiki/Automations-and-Examples), and [Troubleshooting](https://github.com/nukleuz80/ha_chatassistant/wiki/Troubleshooting-and-FAQ).

### 👥 Who is it for?

| Audience | How ChatAssistant helps |
| :--- | :--- |
| 🏠 **Families with wall tablets** | Talk room to room instead of shouting through the house |
| 🔔 **Video doorbell owners** | Instant live picture on every tablet & phone, with direct door unlock |
| 💬 **Big-screen messenger users** | Read, have messages read aloud (including Echo), or reply right from the dashboard |
| ☎️ **FRITZ!Box & SIP households** | Use your landline on tablets and phones over Wi-Fi without extra hardware |
| 🤝 **Friends & family on HA** | Exchange one invite code and start encrypted calls with a single tap |

### ⭐ Three reasons for ChatAssistant

| 🧩 Everything in one card | 🏠 Local, not cloud | ⚡ Set up in minutes |
| :--- | :--- | :--- |
| Intercom, house conference, doorbell, five messengers and landline share one interface, call list and statistics. | Audio and video flow directly between your devices, end-to-end encrypted (DTLS-SRTP). Camera, microphone and subtitles only with both sides' consent. Out of the box nothing goes out except STUN for calls over the internet. | Install from the Marketplace, the setup places the card for you. No port forwarding, no cloud account, no manual dashboard resource. |

---

## 📑 Contents

* [Installation & Update](#-installation--update)
* [What leaves your home?](#-what-leaves-your-home)
* [Feature Overview](#-feature-overview)
* [House Conference & Intercom](#-house-conference--intercom)
* [Friends & Anonymous Room-Code](#-friends--anonymous-room-code)
* [Landline via FRITZ!Box](#️-landline-via-fritzbox)
* [Messenger Modules, Xplora & Doorbell](#-messenger-modules-xplora--doorbell)
* [Transcription, Transcripts & AI](#️-transcription-transcripts--ai)
* [Call Log, Statistics & Mobile Push](#-call-log-statistics--mobile-push)
* [Dashboard Card, Audio & Settings](#-dashboard-card-audio--settings)
* [Home Assistant Reference](#-home-assistant-reference)
* [Documentation & Links](#-documentation--links)

---

## 🚀 Installation & Update

### 1. Via the Marketplace (recommended)

[![Open in the Marketplace](https://img.shields.io/badge/Marketplace-Open%20Repository-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

1. Click the badge above or add manually in **Marketplace → ⋮ → Custom repositories**:
   * **URL:** `https://github.com/nukleuz80/ha_chatassistant` · **Type:** `Integration`
2. Download **ChatAssistant** and restart Home Assistant.
3. Add the integration under **Settings → Devices & services → Add integration** (or click [![Add Integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)).
4. At the end of the setup the integration asks where the card should go: an own **ChatAssistant** page in the sidebar, the top of a view of a dashboard (dashboard and view selectable) or nowhere. Later via **Options → 🧩 Show the card**. By hand: add the `ChatAssistant` card (`custom:chatassistant-card`).

> [!NOTE]
> **Updates:** The Marketplace offers only stable versions, which come out in bundles. Small in-between versions are betas (pre-releases). To get them right away, turn on **⋮ → Redownload → Show beta versions** for ChatAssistant in the Marketplace. An update always installs the newest version, so you never need to install versions one by one.

### 2. Manual Installation

Unpack `chatassistant.zip` from the [latest release](https://github.com/nukleuz80/ha_chatassistant/releases/latest) into `/config/custom_components/chatassistant/` and restart Home Assistant.

> [!TIP]
> **Upgrading from v2.8.0 or older?** Remove the old `/local/chatassistant/chatassistant-card.js` dashboard resource; the integration now serves the card automatically. For Telegram doorbell photos, add `homeassistant: allowlist_external_dirs: [/config/chatassistant]` in `configuration.yaml`.

→ Full setup including local add-ons (`telefon`, `waha`, `signal`): [Installation & Setup](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-and-Setup)

---

## 🌍 What leaves your home?

ChatAssistant runs locally in your Home Assistant. Audio and video between your devices stay in your home network. Something only goes out when you turn on one of the following features. In the options each of them carries a sentence **🌍 Leaves your home**.

| Feature | What leaves your home | Default |
| :--- | :--- | :--- |
| Calls over the internet (STUN) | Your public IP address to Cloudflare (with “All” also to Google) | on, can be turned off under Privacy |
| AI summary | The transcript to your AI assistant, if it is a cloud service | off |
| Subtitles “Automatic” / “Browser” | Microphone audio to Google or Microsoft (speech recognition of Chrome or Edge) | off (“Home Assistant only”) |
| Speech-to-text / read aloud via HA Cloud | Audio or text to Nabu Casa (Whisper and Piper stay local) | depends on your Assist setup |
| Push to phone | Caller and device name through Apple's or Google's push service | off |
| Announcements and read aloud on Echo | Announcement text with names to Amazon | off |
| Messenger modules | Your messages to the respective service (as in the app) | off |
| Read receipts | That you opened a chat | off |
| Room code | Room code and connection details to 0.peerjs.com | only when used |
| Friends | Calls and chat to your friend's Home Assistant, end-to-end encrypted | only when used |

Names in push and announcements can be left out under *Privacy → anonymize*.

---

## ✨ Feature Overview

| Area | Highlights | Wiki |
| :--- | :--- | :--- |
| **Intercom** | 1:1 video/audio, ring-all, **house conference** (Full-Mesh grid 1x1 to 3x2), door opener (`🔓`), visitor snapshots, E2EE contact chat and in-call media chat | [Guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Local-Intercom-and-House-Conference) |
| **Friends & Remote** | **Friends** (other Home Assistants via `CAF1.…` / `CAF2.…` invite or QR code, also as conference guests), **Room-Code** via `0.peerjs.com` (savable as room friend), multi-provider federation & TURN | [Guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Friends-and-Remote-Connections) |
| **FRITZ!Box Landline** | IP phone via `addon/telefon`, **Telefon** tab with dial pad & `*43` echo test, **FRITZ!Box phone book** (TR-064 / FRITZ!Box Tools), **8 built-in + custom ringtones** | [Guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Landline-via-FRITZBox) |
| **Messenger Modules** | Dedicated tabs for **Telegram**, **WhatsApp** (`addon/waha`), **Signal** (`addon/signal`), **Matrix**, **Discord** & **Xplora Watch**; voice messages, replies, media gallery, search, **scheduled messages** | [Guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Modules) |
| **Transcription & AI** | Live captions (HA STT or browser, with consent), automatic voice message transcription, **Protokolle** tab (TXT/MD/VTT) & **AI assistant**, automatic **AI call summaries** | [Guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Transcription-Transcripts-and-AI) |
| **Call Log & Push** | Household call log, **Statistik** tab, optional messenger counter & sensors, **mobile push with reply buttons**, **Echo announcements**, **quiet mode** & DND with duration | [Guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Call-Log-Statistics-and-Push) |
| **Automations** | Administrator-only **Automationen** tab with exact discovery, status/editor links, safe native starters, and ChatAssistant label/category organization | [Guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Automations-and-Examples) |
| **Card & Audio** | Per-device selection (mic, camera, speaker) with preview, test tone & 4s loopback, clean call bar (`⋯`), camera flip, mute detection + `M` key, *Your addresses* | [Guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Card-and-Usage) |

---

## 👥 House Conference & Intercom

<div align="center">
<img src="images/en/ha_start_friends.png" alt="Start view: house conference, stations and friends" width="760">
<br><sub>Start view: house conference, local stations and friends (sample data)</sub>
</div>

* **WebRTC Full-Mesh:** Group video calls between wall tablets, PCs, and smartphones without any central media server. The grid scales automatically (`1x1`, `1x2`, `2x2`, `3x2`).
* **Door Release & Quick Actions:** With `door_entity` (`lock.*`, `button.*`, `switch.*`), unlock the door right from the video overlay via `🔓`. Tap `📸` to save a manual snapshot alongside automatic answer snapshots.
* **Clean Call Bar:** Main bar with **Mute** (`M` key on PC, plus speaking-while-muted reminder), **Camera on/off**, **Flip camera**, **Door**, **Chat**, **`⋯`** (switch devices mid-call, subtitles, snapshot, invite friend), and **Hang up**.
* **Chat without a call:** A chat button sits next to voice and video for reachable stations, friends, and room partners. It opens the same shared text/media drawer without requesting camera or microphone, while incoming messages survive dashboard-view and PiP changes.
* **End-to-End Encrypted Contact & 1:1 Chat:** Text, pictures, videos, and voice messages are encrypted in the browser with P-256 ECDH and AES-GCM. The private key stays in the local browser; Home Assistant and the room broker only relay ciphertext. Standalone direct chats refuse plaintext and encrypted call-media files expire after 24 hours (limits: 20 MB local, 8 MB partner/friend, 1.5 MB room).
* **Messenger-style Chat & Message Menu:** Emoji reactions, emoji picker, dictation via microphone button marked "typed" ⌨ / "spoken" 🎤, live status "typing …" / "speaking …" and live camera pictures with front/back camera – all inside the encrypted envelope. Long press or right click any message for reactions, quote replies, copy, forward (freshly encrypted), save, edit (15 min), delete for everyone (24 h), pin, read aloud on Echo, keep (Brainstorm/to-do) and AI assistant (suggest a reply, translate, summarise).
* **Version notice:** Chips show when friends, room partners or stations run another version; red and blocked only for an incompatible protocol, "Reload" for an outdated card in the browser.

→ Full guide in the Wiki: [Local Intercom & House Conference](https://github.com/nukleuz80/ha_chatassistant/wiki/Local-Intercom-and-House-Conference)

---

## 🔐 Friends & Anonymous Room-Code

* **🤝 Friends (other Home Assistants):** Under **Friends → Add → Create invite code**, generate a single-use `CAF2.…` code encrypted with a 6-digit one-time PIN (AES-GCM; legacy `CAF1.` codes remain supported), valid 24 hours, including a **QR code**. Once redeemed, both sides can call with one tap, see live reachability (`binary_sensor.…_online`), and invite friends as guests into **house conferences** via **`👤+`** (up to 3 simultaneously). Every friendship uses its own 256-bit secret.
* **🔑 Anonymous Room-Code & Magic Invite (no HA needed on the other side):** Agree on a shared room code (or generate `ca-…`) and share it via `📋 Copy invite`. Signaling runs anonymously over `0.peerjs.com` while media stays DTLS-SRTP encrypted. Tap **☆** to save a room partner as a **room friend**.
* **🌐 Multi-Provider Federation (optional):** Direct instance linking over Nabu Casa, Cloudflare Tunnel (Access Service Tokens), Tailscale, or a custom URL, including asymmetric polling mode for CGNAT and a TURN relay: automatic over Cloudflare with Nabu Casa, otherwise your own `coturn` (`use-auth-secret`).

→ Full guide in the Wiki: [Friends & Remote Connections](https://github.com/nukleuz80/ha_chatassistant/wiki/Friends-and-Remote-Connections)

---

## ☎️ Landline via FRITZ!Box

<div align="center">
<img src="images/en/ha_telefon.png" alt="Landline via FRITZ!Box" width="760">
<br><sub>Telefon tab: dial pad, FRITZ!Box phone book & call controls (sample data)</sub>
</div>

Every ChatAssistant card doubles as a landline phone: the local add-on **Telefon (ChatAssistant)** (`addon/telefon`) registers as an IP telephone on your FRITZ!Box, and cards connect to it via Home Assistant WebSockets — working over HTTPS and Nabu Casa with zero open router ports.

1. **FRITZ!Box:** Under *Telephony → Telephony Devices*, create a new *LAN/WLAN (IP telephone)*.
2. **Install add-on:** Add `https://github.com/nukleuz80/ha_chatassistant` as an App repository ([open directly](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)), install **Telefon (ChatAssistant)**, set your SIP credentials and a random `secret` (≥ 16 chars), and start it.
3. **Enable in ChatAssistant:** Under *Configure → ☎️ Landline*, enable it, enter `127.0.0.1` and the same secret.
4. **Phone Book & Ringtones:** Select an existing **FRITZ!Box Tools** entry or enter TR-064 credentials (synced every 6 hours). In **⚙️ → Microphone & sound**, choose independently for calls and landline from **8 built-in ringtones** or upload custom audio (MP3/M4A/WAV/OGG/FLAC/AAC/WebM up to 3 MB).

> [!TIP]
> **Away from home, Multi-Line & SIP Providers:** In addition to FRITZ!Box, direct SIP providers (`sipgate`, `telekom`, `easybell`, `1und1`, `custom`) can run in parallel as a second line (`sip2_provider`) with an inline **Leitung** selector in the **Telefon** tab, and cards automatically receive configured TURN/ICE relays for landline calls on the go.

→ Full guide in the Wiki: [Landline via FRITZ!Box](https://github.com/nukleuz80/ha_chatassistant/wiki/Landline-via-FRITZBox)

---

## 💬 Messenger Modules, Xplora & Doorbell

<div align="center">
<img src="images/en/ha_messenger_telegram.png" alt="Messenger tab (Telegram)" width="760">
<br><sub>Dedicated Messenger tab (Telegram) with media, voice messages & replies (sample data)</sub>
</div>

### Xplora Watch chat

Append `?ca_tab=xplora` to your ChatAssistant view URL (for example `/chatassistant/home?ca_tab=xplora`) to open the **Xplora** tab directly when the signed-in user has access.

With [HA Xplora Watch](https://github.com/distante/ha-xplora-watch) v1.6.0 installed and connected, Home Assistant administrators can open the **Xplora** tab and add a detected watch. If its message sensor is disabled by default, select **Enable message sensor and add chat**. The tab opens the conversation when Home Assistant has loaded the sensor. Use **Refresh** to fetch replies. Separate Xplora accounts appear as separate conversations.

If exactly one watch is available and its message sensor is enabled, opening **Xplora** as an administrator goes directly to that chat. A watch you previously selected takes priority.

To share a chat, open **Settings → Devices & services → ChatAssistant → Configure → Xplora sharing**. Select the watch and Xplora account, then select the Home Assistant users who may use that chat. Enable the Xplora message sensor as an administrator if it is still disabled. Users with read-only Home Assistant permissions can see the cached history.

The tab offers quick-message buttons, image previews, and a voice recorder. Cloud presets and media sending require a compatible build of the Xplora integration. [Xplora chat guide](docs/XPLORA_CHAT.md)

### Dedicated Messenger Tabs in the Card
Each messenger is an independent, toggleable module with its own tab (visible to administrators only):

| Module | Connection | Highlights |
| :--- | :--- | :--- |
| ✈️ **Telegram** | Official MTProto API (Telethon), own account | Code login (optional 2FA cloud password); server-side search & media filters |
| 🟢 **WhatsApp** | Linked device via `addon/waha` (GOWS) | QR code pairing directly in the card |
| 💬 **Signal** | New number or linked phone via `addon/signal` | Local history (max 500 msgs/chat); supports captcha registration |
| 🟩 **Matrix** | Any homeserver (`matrix.org` or self-hosted) | Password or access token; supports bridges (unencrypted rooms) |
| 🎮 **Discord** | Dedicated bot via bot token | Text channels (`#channel · server`) & DMs; requires Message Content Intent |

All modules support **attachments** (up to 15 MB, including Ctrl+V paste), **voice messages** (max 5 min, ffmpeg Opus/AAC + auto-transcription), **replies (`↩`)**, **media gallery** (Media / Documents / Links by month), **search**, and **scheduled messages** (survives restarts with 12h catch-up and 10-min retries).

### Xplora Watch Chat

With [HA Xplora Watch](https://github.com/distante/ha-xplora-watch) v1.6.0 installed and connected, Home Assistant administrators can open the **Xplora** tab and add a detected watch. If its message sensor is disabled by default, select **Enable message sensor and add chat**. The tab opens the conversation when Home Assistant has loaded the sensor. Use **Refresh** to fetch replies. Separate Xplora accounts appear as separate conversations.

If exactly one watch is available and its message sensor is enabled, opening **Xplora** as an administrator goes directly to that chat. A watch you previously selected takes priority.

To share a chat, open **Settings → Devices & services → ChatAssistant → Configure → Xplora sharing**. Select the watch and Xplora account, then select the Home Assistant users who may use that chat. Enable the Xplora message sensor as an administrator if it is still disabled. Users with read-only Home Assistant permissions can see the cached history.

### Doorbell Camera Overlay & Snapshot Bridges
ChatAssistant supports multiple doorbell profiles through one universal Home Assistant model: `event.*` or `binary_sensor.*` as the ring trigger, `camera.*` as direct live source, optional `image.*` poster and optional go2rtc override. A guided wizard discovers likely cameras and matching ring entities.

When a profile rings, every selected connected station opens an immediate camera overlay (first showing the event image or camera proxy, then switching to WebRTC/MSE after the first decoded frame, with automatic fallback to the direct HA camera). Under **Settings → Calls & sound**, **Doorbell on all HA pages** can opt one station into the same full-screen overlay on any Home Assistant page. A single confirmation can call the profile's dashboard-safe unlock script; active intercom or landline calls continue undisturbed.

Additionally, under *Configure → 🌐 Remote connection & room code → Call alerts via Home Assistant services*, ChatAssistant can dispatch incoming doorbell snapshots to `telegram_bot` (with interactive inline buttons `[📦 Leave package]`, `[⏳ Coming soon]`, `[🔓 Open door]`, `[🚫 Dismiss]` and bidirectional text replies), `notify.whatsapp`, or `notify.signal`.

→ Full guide in the Wiki: [Messenger Modules](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Modules) · [Doorbell](https://github.com/nukleuz80/ha_chatassistant/wiki/Doorbell)

**Matrix avatars and groups:** The chat list shows the room picture or the other person's profile picture for a direct chat. Initials remain visible when an image is missing or fails to load. Enter a Matrix ID under **New chat** to start a direct conversation. Create group rooms in a Matrix client and invite the connected account. ChatAssistant cannot read end-to-end encrypted Matrix messages.

---

## 🎙️ Transcription, Transcripts & AI

* **Live Captions (consent-based):** Tapping **Mitschreiben (`CC`)** asks the other side first. Speech-to-text uses Home Assistant (`stt.*`, e.g., Whisper or HA Cloud) or the browser (`auto | ha | browser | off`, overridable per card).
* **Landline Text Protocols:** During an active FRITZ!Box or direct SIP call (including sipgate), tap **Protocol** to create a speaker-separated text transcript after confirming the other party was informed and consented. Audio is never stored.
* **Voice Message Transcription:** Incoming messenger voice messages can be transcribed automatically (or on demand via `📝 Text`) and cached in `.storage/chatassistant.transcripts` (latest 3000).
* **Protokolle Tab & AI Assistant:** Call transcripts are saved to `/config/chatassistant/transcripts/` (max 200 files), downloadable as `.txt`, `.md`, or `.vtt`, and can be sent to any Home Assistant conversation agent (summary, tasks & dates, minutes with decisions, English translation, or custom prompt). Pick the assistant under *Options → 🤖 AI assistant*.
* **Protocol → Brainstorm:** The **To Brainstorm** option in the AI choice lets the AI assistant find tasks, shopping items, appointments and ideas in a transcript and suggest existing Brainstorm categories, due date and person; unsure ones default to Inbox. Tick what you want and create it in one go.
* **Test transcription & Automatic AI Call Summary:** Test transcription in Settings without calling anyone (up to three speakers). Missed calls or messages can be summarized automatically via Assist/LLM, stored in `sensor.chatassistant_hub_last_ai_call_summary`, and announced via `chatassistant_ai_summary_ready`.

→ Full guide in the Wiki: [Transcription, Transcripts & AI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transcription-Transcripts-and-AI)

---

## 📊 Call Log, Statistics & Mobile Push

<div align="center">

| Call List (Light Theme) | Call Statistics |
| :---: | :---: |
| <img src="images/en/ha_anrufe_light.png" alt="Call list, light theme" width="420"> | <img src="images/en/ha_statistik.png" alt="Call statistics" width="420"> |

<sub>Unified household call history and interactive statistics (sample data)</sub>
</div>

* **Call Log & Statistics:** Unified call history across all devices (default 365-day retention, up to 10,000 records). The **Statistik** tab charts talk time, answer rate, top contacts, weekday × hour heatmap, records, and "not talked for a while" (> 14 days). The optional **messenger counter** stores counts only (never message text) and exposes 5 **statistics sensors** on the hub device.
* **Mobile Push with Reply Buttons:** Under *Configure → 📱 Push to phones*, pick companion apps and up to 10 quick replies. Incoming calls notify the called person's phone by default with quick replies (`⚡ Schnellantwort: …`), custom text reply, and decline; unanswered calls update to "Missed call" with **Call back**.
* **Quiet Mode & DND with Duration:** Under **⚙️ → Quiet** (or via switch/service), calls still arrive without ringtone, Echo announcement, or push sound (`1h`, `8h`, `morning`, `always`). **Do Not Disturb (DND)** supports the same durations.
* **Echo Announcements & User Names:** Spoken announcements on selected Echo `media_player` entities (Alexa Media Player) using `{anrufer}`, `{ziel}`, `{art}` and optional quiet hours.

→ Full guide in the Wiki: [Call Log, Statistics & Push](https://github.com/nukleuz80/ha_chatassistant/wiki/Call-Log-Statistics-and-Push)

---

## 📱 Dashboard Card, Audio & Settings

<div align="center">

| Card Settings | Audio, Camera & Ringtones | Mobile View (Light) |
| :---: | :---: | :---: |
| <img src="images/en/ha_settings.png" alt="Card settings" width="280"> | <img src="images/en/ha_settings_audio.png" alt="Microphone, camera, speaker and ringtones" width="280"> | <img src="images/en/ha_mobile_light.png" alt="On a phone, light theme" width="280"> |

<sub>Per-device settings, audio/ringtone setup & responsive mobile layout (sample data)</sub>
</div>

> [!NOTE]
> The integration serves and loads `chatassistant-card.js` automatically at `/chatassistant_card/chatassistant-card.js` — no manual dashboard resource required. The card header always shows the active version.

| Option | Default | Description |
| :--- | :--- | :--- |
| `layout` | `detail` | `tile` (compact single-row tile with `⛶`), `detail` (full tabbed console), or `panel` (kiosk view) |
| `title` | `ChatAssistant` | Card header title |
| `station_name` | Device name | Default name for devices without a manually set name (`✏️`) |
| `station_id` | auto | Fixed station ID for this card |
| `door_entity` | – | Door opener entity (`lock.*`, `button.*`, `switch.*`) |
| `room_id` / `room_name` | – | Fixed anonymous room code and partner name for this card |
| `transcription` | `auto` | Per-card caption mode (`auto`, `ha`, `browser`, `off`) |
| `show_chats` | `true` | Set `false` to hide all messenger tabs on this card |

```yaml
type: custom:chatassistant-card
title: Front Door Intercom
station_name: Hallway Tablet
layout: detail # tile | detail | panel
door_entity: lock.front_door
transcription: auto
show_chats: true
```

Can also be embedded in a `custom:bubble-card` pop-up (`card_type: pop-up`, `hash: '#intercom'`) — see [Dashboard Card & Usage](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Card-and-Usage).

---

## 📊 Home Assistant Reference

> [!NOTE]
> Entity IDs follow Home Assistant's language at setup time (English examples below; German defaults and full attribute tables live in [Entities & Storage](https://github.com/nukleuz80/ha_chatassistant/wiki/Entities-and-Storage)).

<details>
<summary><b>🧩 Entities</b> (Sensors, Binary Sensors & Quiet Switches)</summary>

| Entity | Type | Description |
| :--- | :--- | :--- |
| `sensor.chatassistant_hub_online_stations` | Sensor | Count of connected stations (attributes: `stations`, `station_names`) |
| `sensor.chatassistant_hub_active_calls` | Sensor | Count of currently active calls |
| `sensor.chatassistant_hub_last_ai_call_summary` | Sensor | Most recent AI summary (`summary`, `caller`, `timestamp`, `transcript`, `agent_used`) |
| `sensor.chatassistant_hub_talk_time_today` | Sensor *(opt.)* | Today's talk time in minutes (`calls`), enabled via *Call log & statistics* |
| `sensor.chatassistant_hub_talk_time_this_month` | Sensor *(opt.)* | Monthly talk time in minutes (`calls`) |
| `sensor.chatassistant_hub_calls_today` | Sensor *(opt.)* | Answered calls today |
| `sensor.chatassistant_hub_missed_calls_today` | Sensor *(opt.)* | Missed calls today (attribute `last_caller`) |
| `sensor.chatassistant_hub_messages_today` | Sensor *(opt.)* | Messenger messages today (`received`, `sent`; requires message counter) |
| `binary_sensor.chatassistant_hub_call_ringing` | Binary Sensor | `on` while any station is ringing (`ringing_stations`) |
| `binary_sensor.chatassistant_hub_landline_connected` | Binary Sensor | `on` when `addon/telefon` is registered at the FRITZ!Box (`app_connected`, `registered`, `phonebook_contacts`, …) |
| `binary_sensor.chatassistant_hub_<name>_online` | Binary Sensor | One per HA friend (personal friends start disabled); polled every 5 min (`last_seen`, `last_talked`, `in_call`, `shared`) |
| `switch.chatassistant_hub_<station>_quiet` | Switch | One per local station; `on` = quiet until turned off (`station_id`, `until`, `connected`) |

</details>

<details>
<summary><b>🛠️ Services (<code>chatassistant.*</code>)</b></summary>

* **`chatassistant.call`** – Start a call (`caller_id`, `target_id` or `'all'`, optional `call_mode: video | audio`)
* **`chatassistant.set_dnd`** – Toggle Do Not Disturb (`station_id`, `dnd: true | false`)
* **`chatassistant.set_quiet`** – Set Quiet Mode (`station_id`, `duration: 1h | 8h | morning | always | off` or `minutes: 1..10080`)
* **`chatassistant.send_broadcast_message`** – Inject text into all active call chats (`message`, `sender`, `platform`)
* **`chatassistant.transcribe`** – Transcribe an audio file (`file`) or messenger voice message (`module`, `chat_id`, `message_id`), returning `{text, engine, language}`
* **`chatassistant.generate_summary`** – Generate an AI summary for arbitrary text (`text`, `caller`)

</details>

<details>
<summary><b>📡 Native Bus Events</b></summary>

* **`chatassistant_call_event`** – `action`: `incoming_call`, `broadcast_incoming_call`, `call_connected`, `call_rejected`, `call_ended`, `transcript_saved`
* **`chatassistant_phone_event`** – `action`: `incoming`, `outgoing`, `answered`, `ended` (with `direction`, `number`, `name`, `station_id`, `status`)
* **`chatassistant_door_unlock_requested`** – Fired on `/ca_door` in Telegram (`source`, `chat_id`, `user_id`; requires `telegram_chat_id`)
* **`chatassistant_doorbell_event`** – Fired once per detected ring (`action: ring`, `profile_id`, `profile_name`, `adapter`, `ring_entity`, `camera_entity`)
* **`chatassistant_ai_summary_ready`** – Fired when an AI summary completes (`summary`, `caller`, `timestamp`)

</details>

→ Full reference with YAML examples in the Wiki: [Services & Events](https://github.com/nukleuz80/ha_chatassistant/wiki/Services-and-Events) · [Entities & Storage](https://github.com/nukleuz80/ha_chatassistant/wiki/Entities-and-Storage)

---

## 📄 Documentation & Links

| Resource | Link |
| :--- | :--- |
| 📚 **Wiki (DE & EN)** | [github.com/nukleuz80/ha_chatassistant/wiki](https://github.com/nukleuz80/ha_chatassistant/wiki) |
| 📜 **Changelog** | [CHANGELOG.md](CHANGELOG.md) · [CHANGELOG_de.md](CHANGELOG_de.md) |
| 🛡️ **Privacy Policy (GDPR)** | [PRIVACY.md](PRIVACY.md) · [PRIVACY_de.md](PRIVACY_de.md) |
| 🗺️ **Roadmap & Backlog** | [BACKLOG.md](BACKLOG.md) · [BACKLOG_de.md](BACKLOG_de.md) |
| 🐞 **Issues & Feature Requests** | [GitHub Issues](https://github.com/nukleuz80/ha_chatassistant/issues) |
| ⚖️ **License** | [MIT License](https://opensource.org/licenses/MIT) |
