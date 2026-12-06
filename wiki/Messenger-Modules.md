🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Messenger-Module)

ChatAssistant brings five full messenger clients as **dedicated tabs** inside the card (**Telegram**, **WhatsApp**, **Signal**, **Matrix**, **Discord**), plus classic **doorbell snapshot bridges**.

> [!NOTE]
> **Privacy & permissions:** Messenger tabs are visible to **administrators only** (and can be hidden per card with `show_chats: false`). Telegram and WhatsApp chats are loaded live rather than stored on disk.

---

## Overview of the Five Messenger Modules

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/ha_messenger_telegram.png" alt="Telegram Messenger Tab in Home Assistant" width="760">
</div>

| Module | Connection | Extra Add-on? | Highlights |
| :--- | :--- | :--- | :--- |
| ✈️ **Telegram** | Official MTProto API (Telethon), own account | No | Code login (+ optional 2FA password), server search & media filters |
| 🟢 **WhatsApp** | Linked device via WAHA (GOWS) | Yes (`addon/waha`) | QR pairing inside the card; a secondary number is safest |
| 💬 **Signal** | `signal-cli-rest-api` (json-rpc) | Yes (`addon/signal`) | Register a new number or link your phone; local history (max 500/chat) |
| 🟩 **Matrix** | Any homeserver (`matrix.org` or custom) | No | Password or access token; supports bridges (unencrypted rooms) |
| 🎮 **Discord** | Dedicated Discord bot | No | Server text channels & DMs; requires Message Content Intent |

---

## Setting up Telegram

1. Sign in at [my.telegram.org](https://my.telegram.org) → **API development tools** → create an app (any name) and note **API ID** and **API hash**.
2. Open **Settings → Devices & services → ChatAssistant → Configure → ✈️ Messenger: Telegram**.
3. Enable the module and enter **API ID**, **API hash**, and **phone number** (including country code, e.g. `+49…`).
4. Enter the **login code** sent to your Telegram app (and your 2FA cloud password if enabled).
5. The **Telegram** tab appears in the card. Your session is stored in `.storage/chatassistant.telegram_session` and shows up in Telegram under *Settings → Devices* as *Home Assistant*.

---

## Setting up WhatsApp

> [!WARNING]
> WAHA uses the unofficial WhatsApp Web protocol, which violates WhatsApp's Terms of Service. Bans are rare but possible; using a secondary phone number is safest.

1. Add the Home Assistant App repository `https://github.com/nukleuz80/ha_chatassistant` ([open directly](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)) and install **WAHA WhatsApp (ChatAssistant)**.
2. Set a random `api_key` (at least 16 characters) in the add-on options and start it. Port 3000 stays closed.
3. Under **ChatAssistant → Configure → 🟢 Messenger: WhatsApp**, enable the module and enter `http://local-waha:3000` and the same API key.
4. A **QR code** appears in the **WhatsApp** tab — scan it from *WhatsApp → Settings → Linked devices → Link a device*.

---

## Setting up Signal

Signal tolerates the open-source `signal-cli` client (also used by Home Assistant's built-in Signal integration).

1. From the same App repository (`https://github.com/nukleuz80/ha_chatassistant`), install **Signal (ChatAssistant)** and start it (no options needed; port 8080 stays closed).
2. Under **ChatAssistant → Configure → 💬 Messenger: Signal**, enable the module, enter `http://local-signal:8080`, and choose an action:
   * **Register new number (SMS or voice call):** Enter `+49…`, solve the captcha at [signalcaptchas.org](https://signalcaptchas.org/registration/generate.html), copy/paste the `signalcaptcha://…` link from *Open Signal*, enter the verification code, and set a profile name and recommended **Signal PIN** (4–20 characters).
   * **Link to phone:** The **Signal** tab displays a QR code — scan it via *Signal → Settings → Linked devices → ➕*.
3. Use **✏️** in the chat list to start a conversation with any phone number on Signal.

> [!NOTE]
> Signal keeps no history on its servers. ChatAssistant stores messages locally from setup onward in `.storage/chatassistant.signal_history` (max **500 messages** per chat, max **300 chats**). Disappearing messages are pruned locally too; view-once media remains on your phone.

---

## Setting up Matrix

1. Open **ChatAssistant → Configure → 🟩 Messenger: Matrix** and switch the module on.
2. Enter **Homeserver** (e.g. `matrix.org`) and **Matrix ID** (`@name:matrix.org`). With a full Matrix ID, the homeserver field can stay empty for auto-discovery.
3. Enter your **password** (not stored) or — for SSO servers — an **access token** (Element: *Settings → Help & About → Access token*). The token is saved in `.storage/chatassistant.matrix_session`.
4. Room invitations appear at the top of the chat list (opening one accepts it). Use **✏️** to start a new direct chat.

> [!NOTE]
> **Encrypted rooms (E2EE):** ChatAssistant cannot read end-to-end encrypted rooms yet. They show a lock icon, display "Encrypted message", and block sending. Because Element encrypts new direct chats by default, start direct chats from ChatAssistant. Unencrypted bridge rooms (Discord, Slack, IRC, …) work like normal chats.

---

## Setting up Discord

Discord runs through a **bot of your own** (Discord forbids automating user accounts).

1. In the [Discord Developer Portal](https://discord.com/developers/applications), create an **Application** → **Bot** → **Reset Token** and copy the token.
2. Under **Bot → Privileged Gateway Intents**, enable **Message Content Intent** (otherwise messages arrive without text).
3. Under **OAuth2 → URL Generator**, select scope `bot` and permissions *View Channels*, *Send Messages*, *Read Message History*, *Attach Files*. Invite the bot to your server using the generated URL.
4. Under **ChatAssistant → Configure → 🎮 Messenger: Discord**, enable the module and paste the bot token (stored in `.storage/chatassistant.discord_session`).

* Channels appear as `#channel · Server`. Use **✏️** to open a DM by Discord **user ID** (Discord *Developer Mode* → right-click user → *Copy ID*).
* Messages over **2000 characters** are split automatically; files up to **10 MB** can be sent. `@everyone` and role pings are blocked. Discord does not track read state for bots; search scans the latest 1000 messages.

---

## Chat Features Across All Messengers

* **📎 Attachments:** Pick photos, videos, or files up to **15 MB**, or paste images with **Ctrl+V** (input text becomes the caption). Executable file types are offered as downloads only.
* **🎤 Voice messages:** When the input field is empty, the send button turns into a microphone. Tap to record, **➤** to send, or **🗑️** to discard (max **5 minutes**, requires HTTPS or the Companion app). `ffmpeg` converts audio to Opus (Telegram/WhatsApp) or AAC (Signal). Incoming voice messages are transcribed automatically or on tap (`📝 Text`).
* **↩ Replies:** Tap `↩` next to a message (desktop: double-click). Clicking a quote jumps to the original message.
* **🖼️ Media, documents & links (since v2.21.0):** The gallery button in the chat header opens a monthly overview with a full-screen viewer (swipe, arrow keys, download, *Show in chat*).
* **⏰ Scheduled messages (since v2.24.0):** Type text, tap the **clock icon** next to Send, and choose a preset (*In 1 Std.*, *Heute 18:00*, *Morgen 07:00*, …) or any date and time. A bar above the input lets you *Send now* or *Delete*.
  * Survives restarts (`.storage/chatassistant.scheduled`).
  * If Home Assistant was offline at the scheduled time, it sends on startup if less than **12 hours** late (otherwise marked *Not sent*).
  * On temporary send failures, Home Assistant retries every minute for **10 minutes**, then raises a notification.
* **🔍 Search:** In the chat header; Telegram searches server history, WhatsApp/Discord/Matrix scan up to 1000 messages per step, and Signal searches the local history.

---

## Doorbell Directly in ChatAssistant (v2.45.0, multi-profile since v2.46.0)

Under **Configure → 🔔 Doorbell image & live view**, create one profile per
camera. The wizard suggests cameras, ring entities and event images from the
device/entity registry and explains each match.

* Ring signals can be `event.*` or `binary_sensor.*`; `event.*` is preferred.
  Every selected connected local station opens the overlay immediately.
* The latest event image or camera proxy appears first; go2rtc WebRTC/MSE takes
  over after the first decoded video frame.
* For Eufy cameras, the P2P stream is started in parallel when the ring arrives
  and the camera is idle. The poster remains immediate while the T8200 wakes and
  delivers its first live frames.
* The default live source is the Home Assistant `camera.*`; go2rtc remains an
  optional advanced fast path.
* **Open door** asks for one confirmation and then calls only the configured
  `script.*`. The raw relay or `switch.*` is never exposed to the card.
* During an active house conference or landline call, the doorbell stays compact
  in the persistent dock and does not interrupt the call.
* Concurrent rings remain separate and show as profile tabs; unlock actions stay
  attached to the selected doorbell.
* Optionally, an already configured station can enable **ChatAssistant →
  Settings → This device → Doorbell on all HA pages**. The same ChatAssistant
  runtime then starts after a direct reload on `/history`, `/energy`, settings
  or any other Home Assistant page and displays the full-screen overlay.
* This is deliberately per device and off by default. Other signed-in HA users
  and new browsers are not turned into doorbell stations automatically.
* If an optional go2rtc stream fails, the player automatically retries the direct
  `camera.*` entity after a short poster-first wait.
* With the Companion App fully closed no live overlay can appear. Use a push
  automation triggered by `chatassistant_doorbell_event` for that case.
* No additional recording and no external push are added; poster and video stay
  on the Home Assistant/go2rtc path.

## Doorbell Snapshot Bridges (`telegram_bot` & `notify.*`)

Separate from the messenger tabs, *Configure → 📞 Calls, Remote Access & Notifications* supports automatic visitor alerts:

* **Telegram Bridge (`telegram_bot`):** Sends a snapshot from `/config/chatassistant/snapshots/` on ring events (requires `allowlist_external_dirs: [/config/chatassistant]` in `configuration.yaml`) with inline buttons:
  * `[📦 Leave package]` / `[⏳ Coming soon]` → Sends quick replies into active station call chats
  * `[🔓 Open door]` → Fires `chatassistant_door_unlock_requested` *(requires `telegram_chat_id` to be configured for sender verification!)*
  * `[🚫 Dismiss]` → Cancels the call
  * Text replies in Telegram appear live in active call chats with a blue `✈️ Telegram` badge.
* **WhatsApp & Signal Bridges (`notify.whatsapp` / `notify.signal`):** Send visitor snapshots and notifications to configured recipients.
