🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Messenger-Module)

ChatAssistant brings five messenger clients as **dedicated tabs** inside the card (**Telegram**, **WhatsApp**, **Signal**, **Matrix**, **Discord**), plus classic **doorbell snapshot bridges**.

> [!NOTE]
> **Privacy & permissions:** Messenger tabs are visible to **administrators only** (and can be hidden per card with `show_chats: false`). Telegram and WhatsApp chats are loaded live rather than stored on disk.

---

## The five messenger modules

| Module | Connection | Extra Add-on? | Highlights |
| :--- | :--- | :--- | :--- |
| ✈️ **Telegram** | Official MTProto API (Telethon), own account | No | Code login (+ optional 2FA password), server search & media filters |
| 🟢 **WhatsApp** | Linked device via WAHA (GOWS) | Yes (`addon/waha`) | QR pairing inside the card; a secondary number is safest |
| 💬 **Signal** | `signal-cli-rest-api` (json-rpc) | Yes (`addon/signal`) | Register a new number or link your phone; local history (max 500/chat) |
| 🟩 **Matrix** **🧪 Experimental** | Any homeserver (`matrix.org` or custom) | No | Password or access token; supports bridges (unencrypted rooms) |
| 🎮 **Discord** **🧪 Experimental** | Dedicated Discord bot | No | Server text channels & DMs; requires Message Content Intent |

---

## Setting up Telegram

1. Sign in at [my.telegram.org](https://my.telegram.org) → **API development tools** → create an app (any name) and note **API ID** and **API hash**.
2. Open **Settings → Devices & services → ChatAssistant → Configure → ✈️ Messenger: Telegram**.
3. Enable the module and enter **API ID**, **API hash**, and **phone number** (including country code).
4. Enter the **login code** sent to your Telegram app (and your 2FA cloud password if enabled).
5. The **Telegram** tab appears in the card. Your session is stored in `.storage/chatassistant.telegram_session` and shows up in Telegram under *Settings → Devices* as *Home Assistant*.

---

## Setting up WhatsApp

> [!WARNING]
> WAHA connects as a linked device through an unofficial WhatsApp Web client. The connection depends on compatibility with WhatsApp.

> [!CAUTION]
> **Risk to your WhatsApp account:** An unofficial client breaks WhatsApp's terms of service. WhatsApp can therefore ban the account, often temporarily at first; you can appeal a ban in the app. The phone number itself keeps working, only WhatsApp access is affected. With normal private use this is rare. Typical triggers are bulk messaging, many messages to strangers, data-center servers instead of a home connection, and freshly activated SIM cards.
>
> **Testing safely:** Test with a secondary number first, for example a prepaid SIM that has been used normally for a few days. Your phone always stays the primary device. You can unlink Home Assistant at any time under *WhatsApp → Settings → Linked devices*.

1. Add the Home Assistant App repository `https://github.com/nukleuz80/ha_chatassistant` ([open directly](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)) and install **WAHA WhatsApp (ChatAssistant)**.
2. Set a random `api_key` (at least 16 characters) in the add-on options and start it. Port 3000 stays closed.
3. Under **ChatAssistant → Configure → 🟢 Messenger: WhatsApp**, enable the module and enter `http://local-waha:3000` and the same API key.
4. A **QR code** appears in the **WhatsApp** tab — scan it from *WhatsApp → Settings → Linked devices → Link a device*.

### WAHA Engines (Recommendation)

The `addon/waha` app defaults to the **GOWS** engine (`WHATSAPP_DEFAULT_ENGINE=GOWS`, no Chromium required). For Home Assistant (1–2 household sessions, often on Raspberry Pi / ARM64), **GOWS** is the recommended default: low footprint (~200 MB RAM, ~0.1 CPU instead of ~400+ MB with Chromium) while supporting all core ChatAssistant operations. **WEBJS** (Chromium-based) is only recommended as an x86_64 fallback if an upstream protocol change temporarily affects socket engines, and **NOWEB** as a browserless Node.js fallback. Using a secondary phone number is safest; see [`docs/MESSENGER_FEATURES.md`](https://github.com/nukleuz80/ha_chatassistant/blob/main/docs/MESSENGER_FEATURES.md#waha-engines-empfehlung) for the full comparison and test plan.

---

## Setting up Signal

The Signal app uses the open-source `signal-cli` client.

1. From the same App repository (`https://github.com/nukleuz80/ha_chatassistant`), install **Signal (ChatAssistant)** and start it (no options needed; port 8080 stays closed).
2. Under **ChatAssistant → Configure → 💬 Messenger: Signal**, enable the module, enter `http://local-signal:8080`, and choose an action:
   * **Register new number (SMS or voice call):** Enter the phone number with country code, solve the captcha at [signalcaptchas.org](https://signalcaptchas.org/registration/generate.html), copy/paste the `signalcaptcha://…` link from *Open Signal*, enter the verification code, and set a profile name and recommended **Signal PIN** (4–20 characters).
   * **Link to phone:** The **Signal** tab displays a QR code — scan it via *Signal → Settings → Linked devices → ➕*.
3. Use **✏️** in the chat list to start a conversation with any phone number on Signal.

> [!CAUTION]
> **Do not register your own number:** Signal allows only one primary device per number. If you register a number that already runs in the Signal app on your phone, the phone gets signed out. For your own number, always choose **Link to phone**. Home Assistant then becomes a linked device like Signal Desktop, and your phone stays the primary device. You can unlink it at any time under *Signal → Settings → Linked devices*. **Register new number** is only meant for a number of Home Assistant's own, such as a secondary number.

> [!NOTE]
> Signal keeps no history on its servers. ChatAssistant stores messages locally from setup onward in `.storage/chatassistant.signal_history` (max **500 messages** per chat, max **300 chats**). Disappearing messages are pruned locally too; view-once media remains on your phone.

---

## Setting up Matrix

1. Open **ChatAssistant → Configure → 🟩 Messenger: Matrix** and switch the module on.
2. Enter **Homeserver** (e.g. `matrix.org`) and **Matrix ID** (`@name:matrix.org`). With a full Matrix ID, the homeserver field can stay empty for auto-discovery.
3. Enter your **password** (not stored) or — for SSO servers — an **access token** (Element: *Settings → Help & About → Access token*). The token is saved in `.storage/chatassistant.matrix_session`.
4. Room invitations appear at the top of the chat list (opening one accepts it). Use **✏️** to start a new direct chat.

> [!NOTE]
> **Encrypted rooms (E2EE):** Read end-to-end encrypted rooms in your Matrix client. The chat list shows the room picture or the other person’s avatar in a direct chat. To add a group room, create it in a Matrix client and invite the connected account. They show a lock icon, display "Encrypted message", and block sending. Because Element encrypts new direct chats by default, start direct chats from ChatAssistant. Unencrypted bridge rooms (Discord, Slack, IRC, …) work like normal chats.

---

## Setting up Discord

Discord runs through a **bot of your own** (Discord forbids automating user accounts).

1. In the [Discord Developer Portal](https://discord.com/developers/applications), create an **Application** → **Bot** → **Reset Token** and copy the token.
2. Under **Bot → Privileged Gateway Intents**, enable **Message Content Intent** (otherwise messages arrive without text).
3. Under **OAuth2 → URL Generator**, select scope `bot` and permissions *View Channels*, *Send Messages*, *Read Message History*, *Attach Files*, *Add Reactions*. Invite the bot to your server using the generated URL.
4. Under **ChatAssistant → Configure → 🎮 Messenger: Discord**, enable the module and paste the bot token (stored in `.storage/chatassistant.discord_session`).

* Channels appear as `#channel · Server`. Use **✏️** to open a DM by Discord **user ID** (Discord *Developer Mode* → right-click user → *Copy ID*).
* Messages over **2000 characters** are split automatically; files up to **10 MB** can be sent. `@everyone` and role pings are blocked. Discord does not track read state for bots; search scans the latest 1,000 messages. The bot sends voice recordings as audio attachments.

---

## Chat Features Across All Messengers

* **📎 Attachments:** Pick photos, videos, or files up to **15 MB**, or paste images with **Ctrl+V** (input text becomes the caption). Executable file types are offered as downloads only.
* **🎤 Voice messages:** When the input field is empty, the send button turns into a microphone. Tap to record, **➤** to send, or **🗑️** to discard (max **5 minutes**, requires HTTPS or the Companion app). `ffmpeg` converts audio to Opus (Telegram/WhatsApp) or AAC (Signal). Incoming voice messages are transcribed automatically or on tap (`📝 Text`).
* **↩ Replies:** Tap `↩` next to a message (desktop: double-click). Clicking a quote jumps to the original message.
* **🖼️ Media, documents & links (since v2.21.0):** The gallery button in the chat header opens a monthly overview with a full-screen viewer (swipe, arrow keys, download, *Show in chat*).
* **⏰ Scheduled messages (since v2.24.0):** Type text, tap the **clock icon** next to Send, and choose a preset (*In 1 hour*, *Today at 6 p.m.*, *Tomorrow at 7 a.m.*, …) or any date and time. A bar above the input lets you *Send now* or *Delete*.
  * Survives restarts (`.storage/chatassistant.scheduled`).
  * If Home Assistant was offline at the scheduled time, it sends on startup if less than **12 hours** late (otherwise marked *Not sent*).
  * On temporary send failures, Home Assistant retries every minute for **10 minutes**, then raises a notification.
* **🔍 Search:** In the chat header; Telegram searches server history, Matrix searches unencrypted rooms on the server, WhatsApp and Discord scan up to 1,000 recent messages, and Signal searches its local history.

---

## Drafts, filters, emojis, mentions and locations

These controls are available from v2.73.0.

- **Drafts.** The card remembers unsent text for each chat in the current browser and shows **Draft** in the chat list. When you reopen the chat, the text is restored. When opened, the card shows drafts from the last 30 days for the signed-in user. The next save removes older drafts from browser storage. Only the text is saved.
- **Chat filters.** Use **All**, **Unread**, **Groups** or **Pinned**, and narrow the results by chat name. **Pinned** shows pinned Telegram and WhatsApp chats when the service supplies pin status.
- **Emoji.** Use the smiley next to the text field, choose a category or open your recently used emojis. Selecting an emoji inserts it where you are typing.
- **Mentions.** In a supported group chat, type `@` at the start of the field or after a space, then type part of a name. Select a suggestion by tapping or with the arrow keys and Enter or Tab. Suggestions depend on which participants the linked account can see. The card highlights mentioned names and messages that mention you. An `@` appears next to the chat in the list.
- **Location.** Received locations appear as a card with coordinates and any available name, Home Assistant zone or address. Selecting the card opens OpenStreetMap in a new tab. To send a location as an administrator in Telegram, WhatsApp or an unencrypted Matrix chat, open the paperclip menu. Choose **Send my location**, confirm and allow location access in the browser, or select a Home Assistant zone. This sends a single location.

## Message actions

Long-press a message or open its menu with a right-click or **Shift+F10**. Available actions depend on the service, conversation and message. Select a reaction below a message to see its details when the service provides them.

| Module | Reactions | Edit or delete your own message for everyone | Forward | Group management (backend) | Polls (backend) |
| --- | --- | --- | --- | --- | --- |
| Telegram | Yes | When Telegram allows it | Native within Telegram, otherwise a copy | Name, description, photo, members, admin rights, leave | Create & vote |
| WhatsApp | Yes | Edit within 15 minutes. Delete within two days. | Native within WhatsApp, otherwise a copy | Name, description, picture, members, admin rights, leave | Create & vote |
| Signal | Yes | When the gateway supports the action. Up to 24 hours, with at most ten edits. | Copy | Not supported | Not supported |
| Matrix | In unencrypted rooms | In unencrypted rooms, subject to room permissions | Copy | Unencrypted rooms (name, topic, avatar, invite/kick, moderator level, leave) | Unencrypted rooms (`m.poll`) |
| Discord | With bot permissions | The bot's own messages | Native within Discord, otherwise a copy | Not supported | Create & display (bots cannot vote) |

Forwarding as a copy sends a new message to the selected chat, which can be on another service. The destination picker shows which mode it will use. A copy needs access to the text or attachment. Check the recipient before confirming. Imported, deleted or archive-only messages may have fewer available actions.

Under **Privacy & data retention**, you can enable read receipts, typing indicators and the local message archive individually. WhatsApp also has a separate presence setting in its options. Use **Message archive** in the chat list to search archived messages or import a WhatsApp TXT or ZIP export made without media. Enable the archive in the privacy options to keep copies of messages going forward. The archive is off by default. You can clear it in the privacy options.

### Starred messages

From v2.74.0, choose **Star** in the message menu to add a star, or **Unstar** to remove it. Select **Starred** above the chat list to see your starred messages for that messenger. Select an entry to jump to the message if it is loaded. If the original is unavailable, the card shows the saved preview.

Stars belong to your Home Assistant user and follow the message archive retention setting. See [storage](Entities-and-Storage) for limits.

## Local link previews

From v2.74.2, **Fetch local link previews** is available under **Configure → Privacy & data retention** and is on by default. On request, Home Assistant fetches the page title, description and any available thumbnail directly from the public site. It skips addresses on the home network. Display of these previews in the card will follow in a later release.

## 🔊 Read aloud

* **Read unread:** The button at the top of each messenger tab reads all unread chats one after another. Muted chats are skipped. Every chat with unread messages also has its own 🔊 in the chat list.
* **Single message:** The 🔊 next to a received message reads it completely, long texts in parts. Voice messages are read from their transcript; photos, documents and links are named briefly. In the batch reading long messages are only started.
* **Bar while reading** with pause, next chat and stop. A chat read to the end counts as read.
* **Echo and speakers:** Under *Configure → 🔊 Read aloud* you pick the voice and speakers. "Read unread" then asks for the target (this device or an Echo/speaker), remembered per device. Echos and speakers follow the quiet hours from "Announcements".
* **For automations:** service [`chatassistant.read_unread`](Services-and-Events#chatassistantread_unread), e.g. in the kitchen when you get home.

> [!NOTE]
> 🌍 Leaves your home: with Home Assistant Cloud as the voice the texts go to Nabu Casa, on Echos to Amazon. With Piper everything stays local.

## Read state, read receipts and long press

* **Read receipts are off by default** (*Privacy → Send messenger read receipts*). ChatAssistant still remembers what you have read and only counts new messages. Reading on your phone resets the count as usual.
* A messenger tab always opens at the newest message. New messages are appended at the bottom; a voice message or video keeps playing.
* Chats open with the keyboard: Tab to the row, then Enter or Space.

---

## Limits and troubleshooting

- **Sign-in or QR code missing.** Check that the module is enabled. For Signal and WhatsApp, check that the app is running and ChatAssistant can reach its configured address. The WAHA API key must also match.
- **Discord messages arrive empty.** Enable **Message Content Intent** for the bot. If channels or reactions are missing, check its channel permissions.
- **Matrix shows a lock.** Read encrypted rooms in your Matrix client. ChatAssistant supports messages in unencrypted rooms.
- **Locations, mentions or stars missing.** Locations and mentions require v2.73.0 and a supported chat. Starring messages in the card requires v2.74.0.
- **Want to chat with a watch?** See [Xplora watch](Xplora-Watch).

## Doorbell

Camera overlay, push to phone and snapshot bridges have their own page: [Doorbell](Doorbell).
