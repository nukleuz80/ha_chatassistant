<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="620">

### End-to-End Encrypted Video & Voice Intercom for Home Assistant
**Multi-Party Mesh Conference • Multi-Provider Federation • Anonymous Room-Code • Messenger Bridges • AI Summaries**

[![Release](https://img.shields.io/badge/Release-v2.34.0-blue.svg?style=flat-square)](CHANGELOG.md)
[![E2EE](https://img.shields.io/badge/Security-DTLS--SRTP%20E2EE-green.svg?style=flat-square)](README.md)
[![Mesh Intercom](https://img.shields.io/badge/Conference-WebRTC%20Full--Mesh-purple.svg?style=flat-square)](README.md)
[![Privacy](https://img.shields.io/badge/Privacy-Zero%20Data%20Retention-orange.svg?style=flat-square)](README.md)
[![Marketplace](https://img.shields.io/badge/Marketplace-Custom%20Repository-blueviolet.svg?style=flat-square)](#-installation--update)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](LICENSE)

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)**

</div>

---

> [!IMPORTANT]
> ### 📢 Important Notice: What is Obsolete?
> **Manually exchanging personal Nabu Casa Cloud URLs (`https://xxxx.ui.nabu.casa`) and static shared secrets between two households is obsolete as of version 1.3.0!**
>
> * **Why is it obsolete?** The legacy mechanism (v1.1) required friends or family members to copy and exchange their private Nabu Casa instance addresses and shared secrets into Home Assistant integration settings. This was cumbersome, required Nabu Casa subscriptions on both sides, and exposed private access URLs.
> * **The modern, recommended method:** **[Anonymous Room-Code & Magic Invite](#-remote-connection-with-friends-anonymous-room-code--magic-invite)**. Both sides simply agree on a short shared codeword (e.g. `buddy-chat-2026`) or generate an anonymous token with one click (e.g. `ca-7x4k9m`). P2P signaling is encrypted and completely anonymized via the global broker `0.peerjs.com` — **zero URL exposure, zero IP disclosure, no DNS, and no router port forwarding**.
> *(Note: The legacy Nabu Casa direct endpoint `/api/chatassistant/remote_signal` remains available for backward compatibility, but is no longer necessary for normal remote intercom).*

---

## 🌟 Overview

**ChatAssistant** turns Home Assistant dashboards, wall tablets, laptops, and smartphones into a private, high-definition intercom system. Communication works both **locally on the local area network** and **globally across the internet** (connecting with friends, family, or remote locations) — fully hardware-accelerated and **end-to-end encrypted with DTLS-SRTP**.

### 🛡️ Key Features

* **👥 Multi-Party Home Conference (WebRTC Full-Mesh & Multi-Video Grid v2.0):**
  * Group video calls between 3+ wall tablets and dashboards in your home without requiring an external SFU or media server.
  * Dynamic multi-video grid: Responsively adapts to the participant count (1x1, 1x2, 2x2, 3x2).
  * 1-click join ("Hauskonferenz") directly from the Pro Card header with a live participant count indicator.
* **🔐 Anonymous Room-Code & Magic Invite (Modern Remote Method):**
  * Connect globally peer-to-peer without sharing personal Nabu Casa URLs, DuckDNS domains, or IP addresses.
  * 1-click Magic Invite link for easy sharing via WhatsApp, Signal, or Telegram.
* **🔒 End-to-End Encryption (DTLS-SRTP):**
  * Video and audio are hardware-encrypted directly on the edge devices. No video stream ever passes unencrypted through third-party servers.
* **🤝 Mutual Consent:**
  * Privacy-first design: Camera and microphone are only activated after clicking `[Accept with Video]` or `[Accept Audio Only]`.
* **✨ AI Call Summary via Assist & LLMs (v1.8):**
  * Automatic 1–2 sentence summary of missed calls or voicemail messages using local or cloud LLMs (Home Assistant Assist, OpenAI, Gemini, Claude, Ollama).
  * Dedicated sensor `sensor.chatassistant_hub_last_ai_call_summary` and Pro Card callout boxes in the call log.
* **✈️ Universal Messenger Bridges (Telegram, WhatsApp, Signal v1.6 & v1.7):**
  * Automatic dispatch of visitor snapshot photos to messengers during doorbell ring events.
  * Interactive Telegram inline action buttons: `[📦 Leave package]`, `[⏳ Coming soon]`, `[🔓 Open door]`.
  * Inbound messenger messages appear live in the in-call chat drawer with distinct Pro badges. Responses typed in the drawer are mirrored directly back to the messenger.
* **🚪 Door Opener & Quick Actions (v1.2):**
  * Direct door release button (`🔓`) on the active video screen supporting `lock.*`, `button.*`, and `switch.*` with floating confirmation toast.
  * Predefined 1-click quick responses (`📦 Leave package`, `⏳ Coming soon`, `🚫 Later`).
* **📸 Visitor Snapshot Archive & GDPR History (v1.5):**
  * Automatic snapshot capture upon call acceptance plus a manual in-call `📸` snapshot button.
  * Local GDPR-compliant storage (`/config/chatassistant/snapshots/`, login required) with auto-pruning (max 50 photos) and a lightbox viewer with zoom, download, and instant deletion.
* **🌙 Do Not Disturb (DND) & Sleep Mode (v1.4):**
  * 1-click DND toggle button, visual status badge, and automatic exclusion from broadcast calls.
* **📱 Mobile Companion Push Wakeup (v1.4):**
  * Actionable push notifications on smartphones during incoming calls with quick actions and auto-dismissal upon call answer.
  * **Reply buttons since v2.25.0:** under *Configure → 📱 Push to phones* pick the phones (Home Assistant app) and the replies, e.g. "Geht gerade nicht", "Bin einkaufen", "Bin unterwegs". Tapping the push opens ChatAssistant. A reply button sends the caller "⚡ Schnellantwort: …" and declines; **reply …** takes your own text. By default only the phone of the person called rings (wall tablets and ring-all calls: every chosen phone). Works for partner and friend calls too. An unanswered call turns into "missed call" with **call back**. Android shows at most three buttons (first reply, own text, decline).
* **🎛️ Audio DSP & Loopback Microphone Test (v1.4):**
  * Configurable Acoustic Echo Cancellation (AEC), Noise Suppression (NS), and Auto Gain Control (AGC) with an integrated 4-second loopback voice test.
* **🎨 WashData & Bubble Card Pro Layouts (v1.6):**
  * Select between `layout: tile` (compact 1-row tile in Pro Card / Bubble Card style), `layout: detail` (classic intercom console), and `layout: panel` (kiosk display).
* **🎙️ Live Transcription & In-Call Chat:**
  * Live captions for both sides through Home Assistant speech-to-text (or the browser), plus a sliding media chat drawer. Voice messages in the messenger chats are transcribed (since v2.9.0).

---

## 👥 Local Intercom & Home Conference (Multi-Video Grid)

<div align="center">
  <img src="images/screenshot_conference_grid.svg" alt="ChatAssistant Home Conference Multi-Video Grid" width="800">
</div>

With version 2.0, ChatAssistant supports group video conferences between multiple wall tablets, smartphones, and dashboards in the house — without a central video server (MCU/SFU), utilizing a high-performance **WebRTC Full-Mesh**.

```
       [ Hallway Tablet ]
          /           \
         /             \  (DTLS-SRTP E2EE)
        /               \
[ Living Room Tablet ] --- [ Office PC / Phone ]
```

### How to use Home Conference:
1. **Join:** Tap the **`👥 Hauskonferenz`** tile in the **Start** tab of the ChatAssistant card.
2. **Authorize Camera & Mic:** Confirm in the consent dialog whether you want to join with video or audio only.
3. **Multi-Video Grid:** As more stations join, the video canvas dynamically reorganizes:
   * **1 participant:** Full-size single view
   * **2 participants:** 1x2 two-column view (responsively stacked on mobile screens)
   * **3–4 participants:** 2x2 tile grid
   * **5–6 participants:** 3x2 widescreen grid
4. **Group Features:** Each tile displays the station name and active speaker indicator. In-call chat and live subtitles are automatically broadcast to all conference participants.
5. **Leave:** Clicking `✕ Leave Conference` disconnects your station cleanly while other participants continue talking uninterrupted.

---

## 🔐 Remote Connection with Friends: Anonymous Room-Code & Magic Invite

<div align="center">
  <img src="images/screenshot_anonymous_room.svg" alt="Anonymous Room-Code and Magic Invite Dialog" width="800">
</div>

> [!TIP]
> **The recommended method for connecting over the internet:** No need to share your friend's Nabu Casa URL, your domain name, or router ports.

```
+---------------------------+                      +---------------------------+
|    Your HA Instance       |                      |    Friend's HA Instance   |
| (e.g. Hallway Tablet)     |                      | (e.g. Living Room)        |
+-------------+-------------+                      +-------------+-------------+
              |                                                  |
              | 1. Both join the same room: "buddy-chat-2026"    |
              +-----------------> [ 0.peerjs.com ] <-------------+
              |             (Anonymous P2P Signaling)            |
              |                                                  |
              | 2. Direct DTLS-SRTP WebRTC Audio/Video Stream    |
              |<================================================>|
```

### Step-by-Step Setup (Under 60 Seconds):

1. **Agree on a Room Code:**
   * Open your ChatAssistant card. Tap **"Raum-Code beitreten oder erstellen"** (join or create a room code).
   * Enter a shared room name (e.g. `buddy-chat-2026`) or tap **`🎲 Neu`** (new) to generate a code (e.g. `ca-9x2k4m`).
2. **Send Magic Invite via Messenger:**
   * Tap **`📋 Einladung kopieren`** (copy invitation). ChatAssistant copies an invitation text with the room code and side (1 or 2) to your clipboard.
   * Send the invitation to your friend via WhatsApp, Signal, or Telegram.
3. **Friend Joins:**
   * Your friend opens their ChatAssistant card, enters the same room code, and picks the other side.
   * *(If both ended up on the same side, tap `🔄 Tauschen` (swap).)*
4. **Live Presence & Calling:**
   * Once both parties are in the room, your friend's station lights up with a **`🟢 Room Online`** badge.
   * Click **`📹 Video`** or **`🎙️ Audio`** — the remote station rings immediately with mutual consent!

---

## 🤝 Friends: call other Home Assistants with one tap (since v2.14.0)

The card's start page has a **Friends** section. A friend is another home with its own Home Assistant and ChatAssistant, e.g. grandma or a buddy. Once connected, one tap starts a voice or video call, including call chat, media and transcription.

1. **Friends → Add → "Create invite code"**. Choose **Just me** (only you see the friend, on all your devices, and only your devices ring) or **Shared contacts** (for everyone in the house).
2. Send the code (`CAF1.…`) to your friend, e.g. by messenger. It is valid for **24 hours and once only**.
3. Your friend taps **Friends → Add → "Enter invite code"** on their side. Done: you are in each other's list, with a green dot when the other side is reachable.

**Friends in the house conference (since v2.17.0):** during a house conference, the **👤+** button invites a friend (another Home Assistant). Their devices ring; with "Join" they take part as a guest, up to three friends at once, also from different homes. Both Home Assistants only relay the connection setup, picture and sound still go directly between the devices. Personal friends can only be invited by their owner. Since v2.18.0 guests also see the conference chat (text and photos) and the subtitles, their sentences go into the transcript, and every guest gets its own transcript "Konferenz bei …". Videos and voice messages stay within the home; guests see a note instead.

**QR code (since v2.16.0):** the invite dialog also shows the code as a QR code. On Android (Chrome), "Add" then offers **Scan QR code** with the camera; on the iPhone the Camera app reads the code as text to copy and paste under "Enter invite code".

**Room friends (since v2.15.0):** for friends without their own Home Assistant there is the room code. When a room partner is on the start page, the **☆** button saves it as a friend (just for you or shared). All saved rooms then appear under Friends; **🔗 Connect** switches the device to that room, then one tap starts a call. The room code lives in Home Assistant's protected storage and is available on all of the owner's devices.

Use **⋮** to rename a friend, move it to the shared contacts or remove it. Removing deletes it on both sides.

**Security:** Every friendship has **its own random secret** (256 bits), exchanged over HTTPS when the code is redeemed; the code itself only holds a one-time key. Wrong secrets and invalid codes count towards Home Assistant's IP ban. The server hands personal friends only to their owner; shared contacts can only be renamed or removed by administrators. Both sides need access from outside (Nabu Casa or an external URL).

---

## 💬 Messenger modules: chats like in the app (since v2.3.0)

Every messenger has **its own tab named after it** in the card (**Telegram**, **WhatsApp**, **Signal**, **Matrix**, **Discord**; since v2.13.3, before a shared "Chats" tab). It lets you use your messengers like on your phone or in the browser: chat list with unread counters, conversation history, photos, read receipts and an input field. On wide screens (tablet, wall display) the chat list and conversation sit side by side like Telegram Desktop. Every messenger is a **module of its own** and can be switched on and off separately.

| Module | Connection | Status |
| :--- | :--- | :--- |
| ✈️ **Telegram** | Your own account via the official Telegram API (MTProto, Telethon) – not a bot | ✅ since v2.3.0 |
| 🟢 **WhatsApp** | Linked device like WhatsApp Web, through the local WAHA app (GOWS engine, no browser) | ✅ since v2.4.0 |
| 💬 **Signal** | Register a **new number** directly in Home Assistant, or link to your phone – through the local Signal app (signal-cli) | ✅ since v2.5.0 |
| 🟩 **Matrix** | Your account on any homeserver (matrix.org or your own) – including bridges to Discord, Slack, IRC … | ✅ since v2.8.0 |
| 🎮 **Discord** | A bot of your own: text channels of your servers and direct messages to the bot | ✅ since v2.19.0 |

### Setting up Telegram
1. Log in at [my.telegram.org](https://my.telegram.org) → **API development tools** → create an app (any name). You get an **API ID** and **API hash**.
2. In Home Assistant: **Settings → Devices & services → ChatAssistant → Configure → ✈️ Messenger: Telegram**.
3. Switch the module on and enter API ID, API hash and phone number (with `+49…`).
4. Telegram sends a **login code** to your app – enter it. If your account has a cloud password, the dialog asks for it.
5. Done: the **Telegram** tab appears in the card. In Telegram under *Settings → Devices* the session shows up as "Home Assistant" and can be ended there at any time.

### Setting up WhatsApp
> ⚠️ WAHA uses the unofficial WhatsApp Web protocol. This is against WhatsApp's terms of service; bans are rare but possible. A second number is the safest choice.

1. **Install the app:** copy this repo's `addon/waha` folder to `/addons/waha` (e.g. in the terminal add-on: `cp -r /config/ha_chatassistant_repo/addon/waha /addons/`). Then *Settings → Apps → App store → ⋮ → Check for updates* and install "WAHA WhatsApp (ChatAssistant)" under *Local apps*.
2. Set a random `api_key` (at least 16 characters) in the app options and start the app. Port 3000 stays closed; ChatAssistant talks to the app internally.
3. **ChatAssistant → Configure → 🟢 Messenger: WhatsApp:** switch the module on and enter the address `http://local-waha:3000` and the same API key.
4. A QR code appears in the **WhatsApp** tab. On your phone: *WhatsApp → Settings → Linked devices → Link a device* and scan it.

### Setting up Signal
Signal tolerates the open-source client signal-cli; it is widely used (also by Home Assistant's own Signal integration).

1. **Install the app:** copy `addon/signal` to `/addons/signal` (terminal add-on: `cp -r /config/ha_chatassistant_repo/addon/signal /addons/`), then *Check for updates* and install "Signal (ChatAssistant)" under *Local apps* and start it (no options needed).
2. **ChatAssistant → Configure → 💬 Messenger: Signal:** switch the module on, address `http://local-signal:8080`, then choose an action:
   * **Register new number (SMS or call):** enter the number (`+49…`), solve the captcha on [signalcaptchas.org](https://signalcaptchas.org/registration/generate.html), copy the `signalcaptcha://…` link from "Open Signal" and paste it, then enter the code. Set a profile name and – recommended – a Signal PIN. The number becomes a Signal account of Home Assistant; no phone app needed.
   * **Link to phone:** the **Signal** tab shows a QR code. On the phone: *Signal → Settings → Linked devices → ➕*.
3. New chats: the ✏️ button in the chat list starts a chat with any phone number that uses Signal.

Signal keeps no history on its servers: chats start when the module is connected and are stored locally in `.storage/chatassistant.signal_history` (500 messages per chat). Disappearing messages are removed here as well; view-once media stays on the phone.

### Setting up Matrix (since v2.8.0)
Matrix is an open, decentralised chat network. You need an account on a homeserver (e.g. [matrix.org](https://matrix.org) or your own Synapse/Conduit). No extra app needed. Rooms of **bridges** (Discord, Slack, IRC, Telegram, WhatsApp …) show up as normal chats, so Matrix can connect almost any service.

1. **ChatAssistant → Configure → 🟩 Messenger: Matrix:** switch the module on.
2. Enter the **homeserver** (e.g. `matrix.org`) and your **Matrix ID** (e.g. `@name:matrix.org`). With a full Matrix ID the homeserver field can stay empty; the right server address is discovered automatically.
3. Enter your **password** – or, if your server only allows single sign-on, an **access token** (Element: *Settings → Help & About → Access token*). The password is not stored; the token is kept in private storage (`.storage/chatassistant.matrix_session`). Element shows the session as "Home Assistant (ChatAssistant)".
4. Invitations are listed at the top of the chat list; **opening one accepts it**. The ✏️ button starts a direct chat with a Matrix ID.

> 🔒 **Encrypted rooms:** ChatAssistant cannot read end-to-end encrypted rooms (yet). They are shown with a lock; messages in them read "Encrypted message", and sending is blocked so nothing is ever written unencrypted into an encrypted room. New chats started from ChatAssistant are unencrypted. Element encrypts new direct chats by default – so start chats with ChatAssistant from here.

### Setting up Discord (since v2.19.0)
Discord runs through a **bot of your own** – no bridge and no extra app. The bot writes under its own name, not as your account (Discord forbids automating user accounts).

1. In the [Discord Developer Portal](https://discord.com/developers/applications) create an **application** → **Bot** → **Reset Token** and copy the token.
2. Under **Bot → Privileged Gateway Intents** switch on the **Message Content Intent**, otherwise messages arrive without text.
3. **OAuth2 → URL Generator:** scope `bot`, permissions *View Channels*, *Send Messages*, *Read Message History*, *Attach Files*. Invite the bot to your server with the generated link.
4. **ChatAssistant → Configure → 🎮 Messenger: Discord:** switch the module on and enter the token. It is checked when saving and kept in private storage (`.storage/chatassistant.discord_session`).

The **Discord** tab lists all text channels as "#channel · server" plus direct messages to the bot. The ✏️ button opens a direct message with a **user ID** (Discord: *Settings → Advanced → Developer Mode*, then right-click the person → *Copy ID*); the person must share a server with the bot. Texts over 2000 characters are split, files up to 10 MB are sent. Home Assistant never pings `@everyone` or a role. Discord keeps no read state for bots: unread counters only apply here and there are no read receipts. Search scans the last 1000 messages of the channel.

### In the chat: photos, voice messages, replies, search (since v2.6.0)
Works for all messengers (for Matrix only in unencrypted rooms):
* **📎 Attachment:** pick a photo, video or file (up to 15 MB) or paste an image with Ctrl+V. The text in the input becomes the caption.
* **🎤 Voice message:** with an empty input the send button becomes a microphone. Tap to record, ➤ sends, 🗑️ discards (max. 5 minutes). Home Assistant converts the recording with ffmpeg (Opus for Telegram/WhatsApp, AAC for Signal) so it shows up as a real voice message. The microphone needs HTTPS or the Companion app.
* **Received media:** voice messages, audio and videos play right in the chat (▶), files can be downloaded (⬇). Files a browser could execute are only offered as download.
* **↩ Reply:** tap ↩ next to a message (desktop: double-click). Quotes are clickable and jump to the original message.
* **🖼️ Media, documents, links (since v2.21.0):** the pictures button in the chat header opens an overview like in WhatsApp with three tabs, grouped by month. Photos/videos in a full-screen viewer with swipe, arrow keys and download; "Show in chat" jumps to the message. Telegram filters on the server, the other messengers scan up to 1000 messages per step.
* **⏰ Scheduled messages (since v2.24.0):** type a text, tap the clock next to the send button and pick "In 1 Std.", "Heute 18:00", "Morgen 07:00" etc. or set any date and time. Home Assistant sends the message on time through the same messenger, even with no card open. A bar above the input shows the chat's scheduled messages with "send now" and "delete". Plans survive restarts: if HA was off at the send time, the message goes out after the start (up to 12 hours late), otherwise it is marked "not sent". If sending fails, HA retries for 10 minutes and then raises a notification. Text only, for all messenger modules.
* **🔍 Search:** in the chat header; tapping a hit jumps to that point in the history, "↓ Latest" goes back. Telegram searches the whole history on the server, WhatsApp the last 1000 messages, Signal the locally stored history.

### Chat during a call: photos, videos, voice messages (since v2.12.0)
The chat during a call (intercom, house conference, Nabu Casa partner, room code) also takes media:
* **📎 Paper clip:** send a photo, video or audio file. In video calls 📷 sends a photo of your own picture.
* **🎤 Microphone:** tap, speak, tap again to send (3 minutes at most).
* Playback right in the bubble, with a download link. Limits: 20 MB within your own Home Assistant, 8 MB to a Nabu Casa partner, 1.5 MB in a room.
* Files are kept in `/config/chatassistant/call_media`, need a login to fetch and are deleted after 24 hours.

### User names and announcements on Echo devices (since v2.13.0)
* The logged-in Home Assistant user shows next to the device name, e.g. "Windows-PC (Alex)". Can be switched off in the options.
* **📢 Announcement:** under *Options → Echo announcements & user names* pick Echo devices (needs the Alexa Media Player integration). On a call the Echo says e.g. "Videoanruf von Windows-PC (Alex) für Küche".
* Your own texts with the placeholders `{anrufer}`, `{ziel}` and `{art}`, separate for calls and the house conference, plus a quiet time (e.g. 22:00 to 07:00).

**Privacy:** Telegram and WhatsApp chats are not stored; they are loaded live. The Telegram login lives in `.storage/chatassistant.telegram_session`, the WhatsApp pairing in the WAHA app's data (part of HA backups). Chats and photos are visible to **administrators only**. *Log out and delete the session* in the same dialog removes the login.

## 🎙️ Transcription: live captions & voice messages (since v2.9.0)
ChatAssistant uses **Home Assistant speech-to-text** – the same as Assist. That can be Home Assistant Cloud, a local Whisper or any other STT integration.

* **Only with consent (since v2.11.48):** Nothing is transcribed in a call by itself. The **"Mitschreiben" (transcribe)** button (CC) asks the other side; only the voice of whoever agrees is transcribed. Anyone can end it at any time.
* **Live captions in calls:** the card detects when you speak and sends each sentence over the existing Home Assistant connection to speech-to-text. A grey live line shows that someone is talking; then the finished sentence appears. Nothing is sent while muted.
* **Mute in a call (since v2.27.0):** the microphone button (key **M** on a PC) mutes you while you still hear everything. The others see a 🔇 on your picture; if you talk anyway, the card reminds you.
* **Your addresses (since v2.28.0):** the card settings list every address of your Home Assistant (Nabu Casa, Tailscale, Cloudflare, DuckDNS, network settings, your own) to copy. Only your own users see them.
* **Device choice (since v2.29.0):** under ⚙️ → Mikrofon & Ton you set microphone, camera and speaker per device (e.g. headset or Bluetooth), with preview and test tone. During a call the button in the call bar switches devices without hanging up; if the chosen one is missing, the card uses the default device.
* **Call bar with ⋯ and camera flip (since v2.30.0):** main bar with mute, camera, flip camera (front/rear), door, chat and hang up; ⋯ opens devices, subtitles, snapshot and invite friend. Features the device cannot do are hidden.
* **Voice messages:** each voice message in Telegram, WhatsApp, Signal and Matrix shows its text. Incoming ones are transcribed automatically, otherwise tap *📝 Text*. Messages of several minutes are transcribed completely.
* **"Protokolle" tab (since v2.11.51):** All call transcripts are kept in Home Assistant and can be opened on every device that took part (administrators see all). Each card shows participants, time, duration and the first sentences as a preview; the newest one is shown as "Letztes Protokoll" on the start page. Download as text, Markdown or subtitles (.vtt), search from five transcripts on.
* **Call log & "Statistik" tab (since v2.22.0):** Home Assistant writes down every call (who, when, ringing and talk time, answered, missed or declined), including conferences, ring-all calls, friends and room calls. The "Anrufe" tab is therefore the same on every device; the history a browser already had is taken over once. The "Statistik" tab shows talk time compared with the previous period, calls, missed calls, answer rate, a ranking "who you talk to" (with a call button), talk time per day/month, weekday × hour, call types, devices, records and "not talked for a while" (over 14 days). Set it up under *Configure → Call log & statistics*: on/off, retention (default 365 days, 0 = forever), visibility (own calls only or all; administrators always see everything, with a "me / household" switch), delete everything. Each device can hide the tab in the card settings.
* **Messenger counter and statistics sensors (since v2.23.0, both off until switched on):** The same options step can count messenger messages: received and sent per chat and day, across all modules; only numbers and chat names are stored, never text, and only from switch-on. Administrators then see messages compared with the previous period, received/sent, the most active chats and the share per messenger in the "Statistik" tab. The statistics sensors add "Talk time today", "Talk time this month" (minutes), "Calls today", "Missed calls today" (attribute `last_caller`) and, with the counter, "Messages today" (`received`, `sent`) to the hub device – e.g. to get notified about missed calls. Switching them off removes the sensors again.
* **History, download and AI assistant (since v2.11.50):** While transcribing, the **Verlauf** (history) button at the top of the call shows everything written so far, from every participant. Anyone who leaves a conference early gets the part up to then in their call history; at the end everyone gets the whole transcript. Each transcript can be downloaded as text and handed to an installed conversation agent (Google AI, OpenAI, Anthropic, …): summary, tasks & dates, minutes with decisions, English translation or a question of your own. The result can be downloaded as well.

**Setup:** *Settings → Devices & services → ChatAssistant → Configure → Transcription*
* **Call captions:** *Automatic* (Home Assistant, otherwise the browser), *Home Assistant*, *Browser* or *Off*.
* **Speech-to-text engine / language:** leave empty to use the Assist pipeline's settings.
* **Transcribe incoming voice messages automatically:** on or off.

Each card can override the mode:
```yaml
type: custom:chatassistant-card
transcription: auto # auto | ha | browser | off
```

> ℹ️ *Browser* mode uses the Web Speech API (Chrome/Edge/Safari send the audio to Google or Apple; Firefox does not support it). With *Home Assistant* the audio stays with your speech-to-text engine – inside your home with a local engine. Without an engine, *Automatic* falls back to the browser; the status chip above the captions shows what is active.

**Privacy:** transcribed voice messages are cached in `.storage/chatassistant.transcripts` (newest 3000 only) so they are not created again each time. Like the chats they are visible to administrators only.

## ☎️ Landline through the FRITZ!Box (since v2.32.0)

The card becomes a landline phone: a small app (Asterisk) registers as IP phone at the FRITZ!Box, and the cards register at the app through Home Assistant. That works over HTTPS and Nabu Casa too, without open ports.

* **Incoming:** every card rings (Do not disturb declines, quiet mode rings silently), plus a push with *Open*/*Decline*, an Echo announcement and an entry in the call log. Missed → push with *Call back*.
* **Outgoing:** tab **Telefon** with a dial pad, recent landline calls to call back and an **echo test** (`*43`) that checks microphone and sound without the FRITZ!Box.
* **During the call:** mute, keypad for tone dialling, hang up.
* **Phone book (since v2.33.0):** names from the FRITZ!Box phone book on incoming and outgoing calls (card, push, Echo announcement, call log) and search by name or number while dialling. Smartphone contacts come along through the FRITZ!Box's Google/iCloud sync.
* **Ringtones (since v2.34.0):** eight built-in tones plus your own uploads (MP3/M4A/WAV/OGG/FLAC up to 3 MB, stored in HA for every device), chosen separately for calls and landline under *Settings → Microphone & sound*.
* **In Home Assistant:** `binary_sensor.…_landline_connected` and the bus event `chatassistant_phone_event` (`incoming`, `outgoing`, `answered`, `ended` with number, name, station and status) for your own automations.

### Setup
1. **FRITZ!Box:** *Telephony → Telephony Devices → Configure New Device → Telephone → LAN/WLAN (IP telephone)*, set a user name and password, choose the numbers.
2. **Install the app:** copy `addon/telefon` to `/addons/telefon` (Terminal add-on: `cp -r /config/ha_chatassistant_repo/addon/telefon /addons/`), then *Settings → Apps → App store → ⋮ → Check for updates* and install "Telefon (ChatAssistant)" under *Local apps*.
3. **App options:** FRITZ!Box address, user name and password from step 1 and a random `secret` (at least 16 characters), then start it.
4. **ChatAssistant → Configure → ☎️ Landline:** switch on, address `127.0.0.1`, the same secret. The dialog checks the connection right away.
5. **Phone book (optional):** in the same dialog under *Phone book from* pick the **FRITZ!Box Tools** entry or ✏️ with FRITZ!Box address, user and password (right *FRITZ!Box settings* or *Voice messages, faxes, FRITZ!App Fon and call list*; allow TR-064 under *Home Network → Network → Network Settings*). It is read every 6 hours; names stay without a FRITZ!Box connection.

> Away from home the registration works, but the audio is not reliable yet. A TURN relay for the app is planned as the next stage.

## ✈️ Universal Messenger Bridges (Telegram, WhatsApp, Signal)

Never miss a visitor at the door even when away from home! ChatAssistant connects natively to your preferred messengers.

### 1. Telegram Bridge (`telegram_bot`)
* **Automatic Visitor Photos:** When someone rings the doorbell, ChatAssistant immediately dispatches a high-resolution snapshot to your Telegram chat.
* **Interactive Inline Action Buttons:** Directly underneath the photo:
  * `[📦 Leave package]` – Plays an announcement at the outdoor intercom.
  * `[⏳ Coming soon]` – Informs the visitor that someone is on their way.
  * `[🔓 Open door]` – Triggers the door buzzer (protected by chat ID & user ID verification).
  * `[🚫 Dismiss]` – Cancels the call.
* **Bidirectional Chat:** Reply in Telegram with text. Your message appears live as a blue `✈️ Telegram` bubble in the in-call drawer of all wall stations!

### 2. WhatsApp & Signal Bridges
* **WhatsApp (`notify.whatsapp`):** Sends visitor snapshots directly to your configured mobile number. Inbound WhatsApp messages appear with a stylish green `🟢 WhatsApp` badge.
* **Signal (`notify.signal`):** Complete privacy via Signal-CLI. Visitor photos and notifications are delivered with end-to-end encryption (badged with `🔵 Signal`).

### Configuring Messenger Bridges:
1. In Home Assistant: **Settings → Devices & Services → ChatAssistant → Configure**.
2. Enable the desired bridges (Telegram, WhatsApp, and/or Signal).
3. Enter your chat IDs / phone numbers and enable **Send snapshot on ring**.

---

## ✨ AI Conversation Summary via Assist & LLMs

<div align="center">
  <img src="images/screenshot_history_ai_summary.svg" alt="Call History with Snapshots and AI Summary Callout" width="800">
</div>

If a call is missed or a visitor leaves a voice message, ChatAssistant automatically summarizes the interaction into 1–2 concise sentences.

* **Supported AI Engines:** Works with any Home Assistant conversation agent:
  * **Local:** Home Assistant Assist, Ollama (Llama 3, Mistral), LocalAI.
  * **Cloud:** OpenAI (GPT-4o), Google Generative AI (Gemini), Anthropic (Claude), OpenRouter.
* **Sensors & Call History:**
  * Summaries are stored in `sensor.chatassistant_hub_last_ai_call_summary` (with the attributes `caller`, `timestamp`, `transcript` and `agent_used`).
  * A purple Pro Card callout box (`✨ AI Summary`) appears directly in the **`Anrufe`** (calls) tab.
  * Summaries can be automatically forwarded to your smartphone via mobile push or Telegram.

---

## 🚪 Door Opener, Snapshot Archive & Audio DSP

<div align="center">
  <img src="images/screenshot_door_call.svg" alt="Doorbell Video Call with Door Opener and Quick Actions" width="800">
</div>

### 1. Door Release (`door_entity`)
Connect any smart lock, relay, or buzzer:
* Supports `lock.*` (calls `lock.unlock`), `button.*` (calls `button.press`), and `switch.*` (calls `switch.turn_on`).
* An unlock button (`🔓`) appears directly on the live video stream. Clicking it unlocks the door instantly and displays a floating toast confirmation (`🔓 Door unlocked! ✓`).

### 2. GDPR-Compliant Visitor Snapshot Archive
* An automated snapshot is saved when a video call is accepted. A manual `📸` button is also available during the call.
* Images are saved locally under `/config/chatassistant/snapshots/` (no third-party cloud storage) and are only served to logged-in users (`/api/chatassistant/snapshot/…`, signed links). Since v2.2.0 they no longer live in the public `www` folder; older photos are moved automatically on start-up.
* To send photos to Telegram, allow the folder: `homeassistant: allowlist_external_dirs: [/config/chatassistant]` in `configuration.yaml`.
* Automatic rolling pruning retains a maximum of 50 snapshots to conserve storage space.
* In the **`Anrufe`** (calls) tab, click any thumbnail to open the Lightbox modal with full zoom, download (`⬇️ Save`), or immediate GDPR deletion (`🗑️ Delete`).

### 3. Hardware Audio DSP & 4-Second Loopback Test
Click the settings gear (`⚙️`) to tune WebRTC audio processing to your wall tablet acoustics:
* **Acoustic Echo Cancellation (AEC):** Prevents feedback loops between tablet speakers and microphone.
* **Noise Suppression (NS):** Filters out background noise and fans.
* **Auto Gain Control (AGC):** Automatically balances microphone levels for optimal speech clarity.
* **4-Second Loopback Test:** Records 4 seconds of your voice and plays it back immediately for audio quality verification.

---

## 📱 Dashboard Integration & Layout Modes

<div align="center">
  <img src="images/screenshot_tile_layout.svg" alt="WashData and Bubble Card Pro Tile Layout" width="800">
</div>

ChatAssistant conforms to the latest **Pro Card & Bubble Card** guidelines:

> **Name of each device:** Without `station_name` every device names itself ("iPhone", "Windows-PC", "iPad" …) and adds a number on a tie ("iPhone 2"). Tapping the name at the top right (✏️) changes it for this device only. `station_name` in the card applies to every device showing this dashboard.

### 1. Compact Pro Tile (`layout: tile` - Bubble Card Style):
Designed for main dashboards. Occupies a single row with animated status, DND toggle, quick-call button, and an expander button `⛶` to open the full intercom:

```yaml
type: custom:chatassistant-card
title: Front Door Intercom
station_name: Hallway Tablet
layout: tile
door_entity: lock.front_door
```

### 2. Full Intercom Console (`layout: detail`):
Standard view for dedicated intercom screens. Since v2.11.51 in the style of WashData with the tabs **Start** (house conference, ring-all, latest transcript, stations), **Protokolle** (transcripts), **Anrufe** (calls), one tab per messenger (**Telegram**, **WhatsApp** …) and **⚙ Settings** (device name, do not disturb, microphone & sound, room code, remote):

```yaml
type: custom:chatassistant-card
title: ChatAssistant Intercom
station_name: Living Room Tablet
layout: detail
door_entity: switch.door_buzzer
```

### 3. Large Wall Kiosk Display (`layout: panel`):
Maximized layout for wall tablets with always-visible video and control bars.

### 4. Modal Pop-up with `custom:bubble-card`:
```yaml
type: custom:bubble-card
card_type: pop-up
hash: '#intercom'
name: Intercom
icon: mdi:phone-in-talk
cards:
  - type: custom:chatassistant-card
    title: ChatAssistant
    station_name: Wall Station
    layout: detail
    door_entity: lock.front_door
```

---

## 📊 Home Assistant Reference

### Entities

Entity IDs follow the language Home Assistant had when the integration was set up; with German they are for example `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung`.

| Entity | Type | Description |
| :--- | :--- | :--- |
| `sensor.chatassistant_hub_online_stations` | Sensor | Count of available online stations (attributes list all stations). |
| `sensor.chatassistant_hub_active_calls` | Sensor | Count of currently active calls in the home. |
| `sensor.chatassistant_hub_last_ai_call_summary` | Sensor | Text of the most recent AI summary (attributes: `caller`, `transcript`, `agent_used`, `timestamp`). |
| `binary_sensor.chatassistant_hub_call_ringing` | Binary Sensor | Turns `on` while an incoming call is ringing (ideal for automation chimes). |
| `switch.chatassistant_hub_<station>_quiet` | Switch | Since v2.31.0 one per station (every device that opened the card once): `on` = **quiet**, calls arrive without ringtone, Echo announcement or push sound. Switching on lasts until switched off; `chatassistant.set_quiet` sets a duration. Attributes `station_id`, `until`, `connected`. Stations not seen for 30 days lose their switch. |
| `binary_sensor.chatassistant_hub_landline_connected` | Binary Sensor (connectivity) | Since v2.32.0: `on` when the app "Telefon (ChatAssistant)" answers and is registered at the FRITZ!Box; unavailable while the landline is off in the options. Attributes `app_connected`, `registered`, `error`, `calls`, since v2.33.0 `phonebook_contacts`, `phonebook_error`. |
| `binary_sensor.chatassistant_hub_<name>_online` | Binary Sensor (connectivity) | Since v2.20.0 one per friend with their own Home Assistant: `on` when it answered the last check (every 5 minutes). Attributes `last_seen`, `last_talked`, `in_call`, `shared`. Sensors of personal friends start disabled because entities are visible to all users; enable them under Settings → Entities. Renaming changes the name, the entity id stays; removing the friend removes the sensor. Room friends have no online state. |

### Services

#### `chatassistant.call`
Initiates a targeted call to a specific station or all stations.
```yaml
service: chatassistant.call
data:
  caller_id: 'automation_trigger'
  target_id: 'all' # or specific station ID e.g. 'hallway_tablet'
```

#### `chatassistant.set_dnd`
Toggles Do Not Disturb mode on a station.
```yaml
service: chatassistant.set_dnd
data:
  station_id: 'bedroom_tablet'
  dnd: true
```

#### `chatassistant.set_quiet`
Quiet mode (since v2.31.0): the station still receives calls, but without ringtone, without Echo announcement and with a silent push. Duration `1h`, `8h`, `morning` (until 7 am), `always` (until switched off) or `off`; or `minutes`. Works while the station is offline. In the card under ⚙️ → Quiet. Do not disturb can now be switched on with a duration there as well.
```yaml
service: chatassistant.set_quiet
data:
  station_id: 'bedroom_tablet'
  duration: morning
```

#### `chatassistant.send_broadcast_message`
Injects an external text message directly into the in-call chat drawer of all active stations.
```yaml
service: chatassistant.send_broadcast_message
data:
  message: 'Courier is at the front gate!'
  sender: 'Gate Sensor'
  platform: 'system' # 'whatsapp', 'signal', 'telegram', or 'system'
```

#### `chatassistant.transcribe`
Transcribes an audio file (allowed: `/config/www`, `/media` and `allowlist_external_dirs`) or a voice message from a chat and returns the text (since v2.9.0).
```yaml
action: chatassistant.transcribe
data:
  file: /media/klingel/nachricht.ogg
  # or: module: telegram, chat_id: '42', message_id: 1234
  language: de-DE # optional
response_variable: result # result.text, result.engine, result.language
```

#### `chatassistant.generate_summary`
Triggers an AI summary for any arbitrary conversation text or voicemail.
```yaml
service: chatassistant.generate_summary
data:
  text: 'Visitor: Dropped off the parcel in the garage.'
  caller: 'Courier'
```

### Native Bus Events

* **`chatassistant_call_event`:** Fired on call start, answer, and termination (includes `event: 'incoming_call'`, `caller_id`, `target_id`). Perfect for `browser_mod` popups.
* **`chatassistant_door_unlock_requested`:** Fired when the door unlock action is triggered via Telegram (`/ca_door`), including `chat_id` and `user_id` for authorization checks.
* **`chatassistant_phone_event`:** Since v2.32.0 for landline calls: `action` (`incoming`, `outgoing`, `answered`, `ended`), `direction` (`in`/`out`), `number`, `name`, `station_id` and for `ended` the `status` (`answered`, `missed`, `declined`, `no_answer`). The recorder stores events including the number; exclude the event in the recorder if you do not want that.
* **`chatassistant_ai_summary_ready`:** Fired when a new AI conversation summary has been generated, with `summary`, `caller` and `timestamp`. The transcript is not part of the event, because the recorder stores events in the database; read it from the `transcript` attribute of `sensor.chatassistant_hub_last_ai_call_summary`, which is not recorded (since v2.11.12).

---

## 🌐 Optional Legacy Federation: Direct Nabu Casa URL Linking

> [!NOTE]
> This method from version 1.1 remains supported for backward compatibility, but is largely superseded by the **Anonymous Room-Code**.

For advanced administrators who wish to maintain a permanent direct HTTPS signaling hook (`/api/chatassistant/remote_signal`) between two Home Assistant instances:
1. **Find Nabu Casa URL:** In Home Assistant under *Settings → Home Assistant Cloud*, note your URL (`https://xxxx.ui.nabu.casa`).
2. **Agree on Pre-Shared Key:** Pick a shared secret password.
3. **Configure:** In *Settings → Devices & Services → ChatAssistant → Configure*, enable **Remote Connection**, enter the partner's URL, and paste the shared key.
4. The remote instance performs the inverse configuration using your URL.

---

## 🚀 Installation & Update

### 1. Installation via the Marketplace (recommended)
[![Open in the Marketplace](https://img.shields.io/badge/Marketplace-Open%20Repository-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

1. Click the button above, or add the repository by hand in the **Marketplace → three dots (top right) → Custom repositories**:
   * **URL:** `https://github.com/nukleuz80/ha_chatassistant`
   * **Type:** `Integration`
2. Search for **ChatAssistant** and click **Download**.
3. Restart Home Assistant and add ChatAssistant under **Settings → Devices & services → Add integration**.
4. Add the **ChatAssistant card** to a dashboard (card picker → *ChatAssistant*, or `type: custom:chatassistant-card`).

Since v2.8.1 the integration loads its card by itself: no dashboard resource and no files in `www/` are needed, and every update brings the matching card along.

### 2. Manual Installation
1. Download `chatassistant.zip` from the [latest release](https://github.com/nukleuz80/ha_chatassistant/releases/latest) and unpack it into `/config/custom_components/chatassistant/` (or copy the folder `custom_components/chatassistant/` from this repository).
2. Restart Home Assistant and add the integration as described above.

> **Upgrading from 2.8.0 or older with a manual card setup?** Remove the old dashboard resource or `extra_module_url` entry `/local/chatassistant/chatassistant-card.js` and the folder `/config/www/chatassistant/` (keep `history/` if it is still there); the integration now serves the card itself.

---

## ❓ Frequently Asked Questions (FAQ)

### Do I need to forward router ports?
**No, never!** Signaling runs through Home Assistant internally, via the secure broker `0.peerjs.com` (Room-Code), or via the Nabu Casa tunnel. Audio and video flow directly peer-to-peer over WebRTC STUN (Google & Cloudflare).

### Why is the Room Code preferred over exchanging Nabu Casa URLs?
The Room Code does not expose your private Home Assistant URLs, passwords, or public IP addresses. It works even if your friend does not have Home Assistant Cloud, and requires zero manual URL configuration.

### Why does camera or microphone access fail?
Ensure Home Assistant is accessed over **HTTPS** (or `localhost`). Browsers strictly block WebRTC camera and microphone access on unencrypted `http://` connections.

---

## 📄 License & Documentation

* **License:** MIT License
* **Changelog:** See [CHANGELOG.md](CHANGELOG.md)
* **Roadmap & Planned Features:** See [BACKLOG.md](BACKLOG.md)
