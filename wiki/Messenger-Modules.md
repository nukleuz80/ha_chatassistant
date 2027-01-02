🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Messenger-Module)

ChatAssistant brings seven messenger clients as **dedicated tabs** inside the card (**Telegram**, **WhatsApp**, **Signal**, **Matrix**, 🧪 **Discord**, 🧪 **Facebook**, 🧪 **PlayStation**), plus classic **doorbell snapshot bridges**.

> [!NOTE]
> **Privacy & permissions:** Messenger tabs are visible to **administrators only** (and can be hidden per card with `show_chats: false`). The card loads Telegram and WhatsApp chats live. ChatAssistant keeps Signal history [locally](#setting-up-signal). If you turn on the local archive, Home Assistant also stores messages on disk. The archive is off by default.

---

<a name="the-five-messenger-modules"></a>

## Messenger modules

| Module | Connection | Extra Add-on? | Highlights |
| :--- | :--- | :--- | :--- |
| ✈️ **Telegram** | Official MTProto API (Telethon), own account | No | Code login (+ optional 2FA password), server search & media filters |
| 🟢 **WhatsApp** | Linked device via WAHA (GOWS) | Yes (`addon/waha`) | QR pairing inside the card; a secondary number is safest |
| 💬 **Signal** | `signal-cli-rest-api` (json-rpc) | Yes (`addon/signal`) | Register a new number or link your phone; local history (max 500/chat) |
| 🟩 **Matrix** | Any homeserver (`matrix.org` or custom) | No | Password or access token; supports bridges (unencrypted rooms) |
| 🎮 **Discord** **🧪 Experimental** | Dedicated Discord bot | No | Server text channels & DMs; requires Message Content Intent |
| 💬 **Facebook** 🧪 | Private Matrix bridge | Messenger Bridge | Direct and group chats, text and pictures |
| 🕹️ **PlayStation** **🧪 Experimental** | Unofficial access via NPSSO | No | Existing direct and group conversations, text and photos |

---

## Setting up Telegram

1. Sign in at [my.telegram.org](https://my.telegram.org) → **API development tools** → create an app (any name) and note **API ID** and **API hash**.
2. Open **Settings → Devices & services → ChatAssistant → Configure → 💬 Messengers → ✈️ Telegram**.
3. Enable the module and enter **API ID**, **API hash**, and **phone number** (including country code).
4. Enter the **login code** sent to your Telegram app (and your 2FA cloud password if enabled).
5. The **Telegram** tab appears in the card. Your session is stored in `.storage/chatassistant.telegram_session` and shows up in Telegram under *Settings → Devices* as *Home Assistant*.

If Telegram is unreachable when Home Assistant starts, ChatAssistant retries automatically. The delay grows from five seconds to a maximum of five minutes. Home Assistant asks you to sign in again if the session has expired.

**Advanced → Log out and delete the session** ends the session on Telegram and removes it from Home Assistant. If Telegram cannot confirm sign-out, the session stays saved so you can retry. You can also end it in Telegram under **Settings → Devices**. Switching off the module alone keeps the session.

---

Telegram photos sent together appear as an album in the chat.

## Setting up WhatsApp

> [!WARNING]
> WAHA connects as a linked device through an unofficial WhatsApp Web client. The connection depends on compatibility with WhatsApp.

> [!CAUTION]
> **Risk to your WhatsApp account:** An unofficial client breaks WhatsApp's terms of service. WhatsApp can therefore ban the account, often temporarily at first; you can appeal a ban in the app. The phone number itself keeps working, only WhatsApp access is affected. With normal private use this is rare. Typical triggers are bulk messaging, many messages to strangers, data-center servers instead of a home connection, and freshly activated SIM cards.
>
> **Testing safely:** Test with a secondary number first, for example a prepaid SIM that has been used normally for a few days. Your phone always stays the primary device. You can unlink Home Assistant at any time under *WhatsApp → Settings → Linked devices*.

1. Add the Home Assistant App repository `https://github.com/nukleuz80/ha_chatassistant` ([open directly](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)) and install **WAHA WhatsApp (ChatAssistant)**.
2. Set a random `api_key` (at least 16 characters) in the add-on options and start it. Port 3000 stays closed.
3. Under **ChatAssistant → Configure → 💬 Messengers → 🟢 WhatsApp**, enable the module, check the proposed address and enter the same API key. The hostname on the app's info page counts: `http://local-waha:3000` for a local app; installed from a repository, it starts with the repository ID, for example `http://1a2b3c4d-waha:3000`. On HA OS, ChatAssistant proposes the installed app itself.
4. A **QR code** appears in the **WhatsApp** tab — scan it from *WhatsApp → Settings → Linked devices → Link a device*.

### WAHA Engines (Recommendation)

The `addon/waha` app defaults to the **GOWS** engine (`WHATSAPP_DEFAULT_ENGINE=GOWS`, no Chromium required). For Home Assistant (1–2 household sessions, often on Raspberry Pi / ARM64), **GOWS** is the recommended default: low footprint (~200 MB RAM, ~0.1 CPU instead of ~400+ MB with Chromium) while supporting all core ChatAssistant operations. **WEBJS** (Chromium-based) is only recommended as an x86_64 fallback if an upstream protocol change temporarily affects socket engines, and **NOWEB** as a browserless Node.js fallback. Using a secondary phone number is safest; see [`docs/MESSENGER_FEATURES.md`](https://github.com/nukleuz80/ha_chatassistant/blob/main/docs/MESSENGER_FEATURES.md#waha-engines-empfehlung) for the full comparison and test plan.

---

## Setting up Signal

The Signal app uses the open-source `signal-cli` client.

1. From the same App repository (`https://github.com/nukleuz80/ha_chatassistant`), install **Signal (ChatAssistant)** and start it (no options needed; port 8080 stays closed).
2. Under **ChatAssistant → Configure → 💬 Messengers → 💬 Signal**, enable the module, check the address (`http://local-signal:8080` for a local app, for example `http://1a2b3c4d-signal:8080` from a repository; on HA OS the installed app is proposed), and choose an action:
   * **Register new number (SMS or voice call):** Enter the phone number with country code, solve the captcha at [signalcaptchas.org](https://signalcaptchas.org/registration/generate.html), copy/paste the `signalcaptcha://…` link from *Open Signal*, enter the verification code, and set a profile name and recommended **Signal PIN** (4–20 characters). If the name or PIN cannot be set, a separate step asks for it again. An empty field skips it.
   * **Link to phone:** The **Signal** tab displays a QR code — scan it via *Signal → Settings → Linked devices → ➕*.
3. Use **✏️** in the chat list to start a conversation with any phone number on Signal.

**Several accounts in the Signal app.** ChatAssistant uses exactly one of them:

* If the app has only one account, it is used and remembered for good. Adding a second one later changes nothing.
* If the app has several accounts and none is remembered yet, ChatAssistant opens none of them. The tab and Home Assistant point this out. Choose the account through that notice or under **ChatAssistant → Configure → 💬 Messengers → 💬 Signal** in **Phone number**. Leave the field empty and save, then the selection appears.
* If the remembered account disappears from the app, ChatAssistant does not switch to another one. It asks you to reconnect the account or choose a different one.

> [!CAUTION]
> **Do not register your own number:** Signal allows only one primary device per number. If you register a number that already runs in the Signal app on your phone, the phone gets signed out. For your own number, always choose **Link to phone**. Home Assistant then becomes a linked device like Signal Desktop, and your phone stays the primary device. You can unlink it at any time under *Signal → Settings → Linked devices*. **Register new number** is only meant for a number of Home Assistant's own, such as a secondary number.

> [!NOTE]
> Signal keeps no history on its servers. ChatAssistant stores messages locally from setup onward in `.storage/chatassistant.signal_history` (max **500 messages** per chat, max **300 chats**). Disappearing messages are pruned locally too; view-once media remains on your phone.

---

## Setting up Matrix

Matrix has been tested with unencrypted rooms.

1. Open **ChatAssistant → Configure → 💬 Messengers → 🟩 Matrix** and switch the module on.
2. Enter **Homeserver** (e.g. `matrix.org`) and **Matrix ID** (`@name:matrix.org`). With a full Matrix ID, the homeserver field can stay empty for auto-discovery.
3. Enter your **password** (not stored) or — for SSO servers — an **access token** (Element: *Settings → Help & About → Access token*). The token is saved in `.storage/chatassistant.matrix_session`.
4. Room invitations appear at the top of the chat list (opening one accepts it). Use **✏️** to start a new direct chat.

Sign in again when changing accounts or homeservers. When you sign out or replace a session, ChatAssistant only removes imported tokens and older tokens of unknown origin locally. A password login creates a separate session that ChatAssistant signs out on the server.

> [!NOTE]
> **Encrypted rooms (E2EE)** show a lock. Read and send messages there with your Matrix client. The homeserver can enable encryption for new direct chats and groups. After joining or creating a room, you can send only once Matrix has confirmed that the room is unencrypted. This also applies to bridged rooms.

---

## Setting up Discord

Discord runs through a **bot of your own** (Discord forbids automating user accounts).

1. In the [Discord Developer Portal](https://discord.com/developers/applications), create an **Application** → **Bot** → **Reset Token** and copy the token.
2. Under **Bot → Privileged Gateway Intents**, turn on **Message Content Intent** and save changes. Without this permission Discord rejects the connection.
3. Under **OAuth2 → URL Generator**, select scope `bot` and permissions *View Channels*, *Send Messages*, *Read Message History*, *Attach Files*, *Add Reactions*. Invite the bot to your server using the generated URL.
4. Under **ChatAssistant → Configure → 💬 Messengers → 🎮 Discord**, enable the module and paste the bot token (stored in `.storage/chatassistant.discord_session`).

* Channels appear as `#channel · Server`. Use **✏️** to open a DM by Discord **user ID** (Discord *Developer Mode* → right-click user → *Copy ID*). ChatAssistant stores the channel ID, user ID, display name and latest message ID of known DMs locally for each bot so they reappear after a restart.
* Messages over **2000 characters** are split automatically; files up to **10 MB** can be sent. `@everyone` and role pings are blocked. Discord does not track read state for bots; search scans the latest 1,000 messages. The bot sends voice recordings as audio attachments.

---

## Setting up Facebook Messenger

**Unofficial and off by default.** Meta may lock or restrict the account.
A second account is safest for the first test. Two-factor sign-in lowers the risk.

1. Install and start **Messenger Bridge (ChatAssistant)** in Home Assistant. It needs Supervisor and no port mapping. Use a trusted app network. Your Matrix account stays separate.
2. Sign in to your own account on Facebook in your browser. Open developer tools and select **Application** (Firefox **Storage**) → Cookies → Facebook. Copy only the individual values of **c_user**, **xs** and **datr**. They grant access to your session. Never share them and clear the clipboard afterwards.
3. Enable **ChatAssistant → Configure → Messengers → Facebook** and paste the three values. Never enter your Facebook password. The local bridge stores the login and history. Protect your backups.
4. For a checkpoint, open Facebook and confirm the sign-in. If the session expires, use the Home Assistant repair with fresh values. If the app is unreachable, first check whether it is running.

The **Facebook** tab shows the connection status, existing direct and group chats and unread counts. Open a chat and type your reply. Choose **+ → Photos** to send a picture with an optional caption. On a phone you can also choose **Camera**. Older encrypted history may be missing. Calls, stories and reels are unsupported.

**Disabling and signing out** are separate. Turning Facebook off keeps the bridge signed in. Leave all three fields blank when enabling it again to reuse the saved session. To sign out, keep the app running and choose **Sign out of the bridge and disable Facebook**. Local messages and pictures remain in the app data. Before switching accounts, uninstall the app and delete its data. This leaves any separate ChatAssistant archive intact.

## Setting up PlayStation

> [!WARNING]
> Sony may block this unofficial access or restrict your account. We recommend a separate account. The module is off by default and has only been tested with simulated responses.

1. Sign in to your own PlayStation account in a browser. In the same browser, open [Sony’s NPSSO page](https://ca.account.sony.com/api/v1/ssocookie). Copy only the value of `npsso` without quotes. Protect it like a password and never share it.
2. Open **ChatAssistant → Configure → Messengers → PlayStation**. Enable chat and paste the NPSSO token. Never enter your PlayStation password in ChatAssistant.
3. Open an existing conversation in the card. Send text or a JPEG or PNG up to 1 MiB. Send captions separately. Reactions, quoted replies, editing, deletion and voice parties are unavailable. Read markers stay local.

ChatAssistant checks the 200 most recent chats every three minutes. The card checks a visible conversation about every 20 seconds. The module waits longer after server errors or rate limits. If delivery is uncertain, check the conversation before sending again.

ChatAssistant exchanges the NPSSO token for a session. Only the account ID and session details go into private storage at `.storage/chatassistant.playstation_session`. If sign-in is refused, polling stops. Open the Home Assistant repair and supply a fresh NPSSO token for the same account. Disabling chat keeps the session. **Forget the saved session and disable chat** removes it locally.

---

## Chat Features Across All Messengers

* **➕ Attachments:** Tap the plus next to the message field. It offers everything the service supports, such as photos, file, location, contact and poll. On a phone, the camera button opens the camera directly. On narrow screens, **Send later** and **Translate** are in the plus menu too, once you have typed some text.
* **📎 Files:** Pick photos, videos, or files up to **15 MB** (Discord **10 MB**), or paste images with **Ctrl+V** (input text becomes the caption). Executable file types are offered as downloads only.
* **🎤 Voice messages:** When the input field is empty, the send button turns into a microphone. Tap to record, **➤** to send, or **🗑️** to discard (max **5 minutes**, requires HTTPS or the Companion app). `ffmpeg` converts audio to Opus (Telegram/WhatsApp) or AAC (Signal). Choose **⋯ → Show transcript** to display the text in the bubble. Automatic transcription of incoming messages remains optional.
* **Message menu** – Tap **⋯** next to a message, long-press the bubble or right-click. Depending on the message, you can reply, read aloud, forward, select multiple messages or delete. Press **Shift+F10** to open the menu, use the arrow keys to navigate and press **Esc** to close it. Double-click to reply directly.
* **⋯ → Copy** copies the entire message, including line breaks. For voice messages, it copies the transcript if available, even when collapsed. For media, it copies the caption or link. **Copied** briefly confirms success.
* **🖼️ Media, documents & links:** The gallery button in the chat header opens a monthly overview with a full-screen viewer (swipe, arrow keys, download, *Show in chat*).
* **⏰ Scheduled messages:** Type text, tap the **clock icon** next to Send, and choose a preset (*In 1 hour*, *Today at 6 p.m.*, *Tomorrow at 7 a.m.*, …) or any date and time. A bar above the input lets you *Send now* or *Delete*.
  * Survives restarts (`.storage/chatassistant.scheduled`).
  * If Home Assistant was offline at the scheduled time, it sends the message after startup if it is no more than **12 hours** late (otherwise marked *Not sent*).
  * On temporary send failures, Home Assistant retries every minute for **10 minutes**, then raises a notification.
  * If the connection breaks while sending, the message is marked *Not sure if delivered*. Check the chat first. Home Assistant does not send it again on its own, and *Send now* asks before it does.
* **🔍 Search:** In the chat header; Telegram searches server history, Matrix searches unencrypted rooms on the server, WhatsApp and Discord scan up to 1,000 recent messages, and Signal searches its local history.

---

## Drafts, filters, emojis, mentions and locations

Use **Search all messengers** to find messages across chats. **Search chats** filters the chat list. In Signal, **New chat** lets you search Signal contacts from the linked phone.

- **Drafts.** The card remembers unsent text for each chat in the current browser and shows **Draft** in the chat list. When you reopen the chat, the text is restored. When opened, the card shows drafts from the last 30 days for the signed-in user. The next save removes older drafts from browser storage. Only the text is saved. If you link the messenger to another account, the card closes the open chat and discards its draft, so nothing goes out through the wrong account. If only the connection drops, both stay.
- **WhatsApp profile pictures.** The chat list and chat header show the pictures of people and groups. After a restart they appear one by one. If someone has no picture or does not share it with you, you see their initials. A changed picture can take up to a day to appear.
- **Chat filters.** Use **All**, **Unread**, **Groups** or **Pinned**, and narrow the results by chat name. **Pinned** shows pinned Telegram and WhatsApp chats when the service supplies pin status.
- **Archive chats.** Tap the name in the chat and choose **Archive**. The chat leaves the list and moves to **Archived** above it, even when new messages arrive. The number on that line shows unread messages; they are not part of the total. Notifications keep coming, use **Mute chat** for those. **Unarchive** brings the chat back. This applies to your Home Assistant user on all devices, but only in ChatAssistant: nothing changes on your phone. The **message archive** is something else, it stores messages.
- **Emoji.** Use the smiley next to the text field, choose a category or open your recently used emojis. Selecting an emoji inserts it where you are typing.
- **Mentions.** In a supported group chat, type `@` at the start of the field or after a space, then type part of a name. Select a suggestion by tapping or with the arrow keys and Enter or Tab. Suggestions depend on which participants the linked account can see. The card highlights mentioned names and messages that mention you. An `@` appears next to the chat in the list.
- **Location.** Received locations appear as a card with coordinates and any available name, Home Assistant zone or address. Selecting the card opens OpenStreetMap in a new tab. To send a location as an administrator in Telegram, WhatsApp or an unencrypted Matrix chat, tap the plus. Choose **Location**, confirm and allow location access in the browser, or select a Home Assistant zone. This sends a single location.

## Answer messenger messages in the push

When somebody writes to you on Telegram, WhatsApp, Signal, Matrix or Discord, your phone notifies you through the Home Assistant app. You answer right in the notification. The other person gets a normal message in the same messenger.

Choose your phone under *Configure → 🔔 Notifications & announcements → 📱 Push to phones → Phones for messenger messages*. Under **Messages from**, leave out the messengers whose app you already have on the phone. Otherwise every message notifies you twice.

* **Reply:** On an iPhone, press and hold the notification. On Android, tap **Reply …**. The chat then counts as read.
* **Icon:** Each messenger (Telegram, WhatsApp, Signal, Matrix, Discord, Facebook, PlayStation) shows its own symbol in its colour (`icon_url`). With anonymised notifications, no messenger icon is sent so that the lock screen reveals nothing.
* **Open:** Tapping the notification opens the chat in ChatAssistant.
* **Silent:** Muted and archived chats do not notify you. If your device is set to **Quiet**, the notification makes no sound.
* **Gone:** Once you read the chat or answer elsewhere, the notification disappears.
* **Not sent:** If the messenger was disconnected or Home Assistant has restarted in the meantime, you get a notification about it.

## Message actions

Long-press a message or open its menu with a right-click or **Shift+F10**. Available actions depend on the service, conversation and message. Select a reaction below a message to see its details when the service provides them.

- **Other emoji.** In WhatsApp, Signal, Matrix and Discord, the plus next to the reactions opens a larger selection. If your emoji is missing, enter it in the search field with your keyboard. Telegram only allows certain emoji, so the plus is missing there.
- **Info.** Shows when a message was sent, received or edited, and whether your own message was reported as read. **Not reported yet** does not mean it is unread: the other person may have turned off read receipts.
- **Forward.** Photos and links have their own button for this.
- **Long messages** are collapsed. **Read more** shows the whole text.

Tap the chat name to open **Chat info**. Depending on your permissions, you can manage members and edit the group description there. Find **New group** in the chat list. Use the plus next to the message field to share phone book contacts, send stickers or GIFs and create polls. Tap an answer in the chat to vote.

**Select multiple messages.** As a Home Assistant admin, choose **Select messages** from the message menu. Tap other messages or focus a message and press Space. You can select up to 50 messages in one chat. Choose **Cancel** or press **Esc** to exit selection mode.

- **Forward** lists destinations that support the entire selection. Check the recipient and forwarding mode before confirming. Messages keep their order in the chat.
- **Delete for everyone** is available only if you can still delete every selected message. Confirm the prompt to proceed.

The card shows how many messages were deleted or forwarded. If the action failed for some messages, only those remain selected.

**Member tags.** Tap the chat name and open **Chat info → Members**. If you are a Home Assistant admin with group management rights and the service supports tags, choose **Edit member tag**. Enter up to 32 characters and tap **Save**. Save an empty field to remove the tag. Telegram restricts these titles to admins in supergroups and channels. In WhatsApp, members set only their own tag (2 to 30 characters), which needs no admin rights in the group.

**Disappearing messages.** Tap **Message timer** in **Chat info** and choose 24 hours, 7 days or 90 days. The timer applies to new messages and to everyone in the chat. For Signal, you can only turn it off in the Signal app.

**View once.** Tap the plus and choose **View once**. If you have already picked a photo, tap **View once** next to the file name before sending. Open view-once photos you receive on your phone. The card only shows a note.

**One-time text.** As an administrator, choose **Plus → One-time text** in a connected chat and enter up to 500 characters. You opt in for each message. Regular messages and the chat timer stay unchanged. The menu item appears only in supported chats.

* **View-once picture.** On Signal with gateway 0.94 or later and in Telegram direct chats, the card draws a picture on your device in a monospace font. The picture can contain up to 30 lines after wrapping. The recipient can still photograph it.
* **Normal message with timed deletion.** On WhatsApp, Matrix, Discord and in Telegram groups, choose 1, 5, 15 or 60 minutes. Until deletion the recipient can copy the text. Notifications may also contain it. WhatsApp, Telegram and Discord use a code block to preserve asterisks and underscores. Backticks are unavailable there.

ChatAssistant excludes confirmed one-time texts from the archive and family group and blocks forwarding, even after a permanent deletion failure. In Matrix rooms where you lack permission to redact your own messages, ChatAssistant refuses to send the text. It saves only [deletion metadata](Entities-and-Storage), never the text. Confirmed deletions remain scheduled across restarts. If delivery is unconfirmed, check the chat and delete the message yourself if necessary. While running, ChatAssistant can still match a late confirmation for up to ten minutes. If deletion fails, it retries every minute. Home Assistant displays a notification after ten failed attempts while connected or one day without success.

**Status and stories.** The circle button above the chat list shows status updates from the last 24 hours without sending a read receipt. Use **New status** to publish a photo or, for WhatsApp, plain text. Your contacts on the selected service can see it. Delete your own status with the bin button. Channels you follow in the app are listed under **Channels**.

**Calls.** A ringing messenger call appears above the chat list, and as a notification if you enabled messages on all pages. You can decline WhatsApp and Telegram calls there. Answering works only on your phone, because none of the services passes the conversation to Home Assistant. Automations can use the [`chatassistant_messenger_call`](Services-and-Events#chatassistant_messenger_call) event.

| Module | Message timer | View once | Status | Calls |
| --- | --- | --- | --- | --- |
| Telegram | Set and turn off | Photos and videos in direct chats | View, photo, delete | Show, decline |
| WhatsApp | Phone only | Phone only | View, text, photo, delete | Show, decline |
| Signal | Set, gateway 0.90 or later | Photos and videos, gateway 0.94 or later | Not supported | Show |
| Matrix, Discord, PlayStation | Not supported | Not supported | Not supported | Not supported |

| Module | Reactions | Edit or delete your own message for everyone | Forward | Group management | Polls |
| --- | --- | --- | --- | --- | --- |
| Telegram | Yes | When Telegram allows it | Native within Telegram, otherwise a copy | Name, description, photo, members, admin rights, leave | Create & vote |
| WhatsApp | Yes | Edit within 15 minutes. Delete within two days. | Native within WhatsApp, otherwise a copy | Name, description, picture, members, admin rights, leave | Create & vote |
| Signal | Yes | When the gateway supports the action. Up to 24 hours, with at most ten edits. | Copy | Not supported | Not supported |
| Matrix | In unencrypted rooms | In unencrypted rooms, subject to room permissions | Copy | Unencrypted rooms (name, topic, avatar, invite/kick, moderator level, leave) | Unencrypted rooms (`m.poll`) |
| Discord | With bot permissions | The bot's own messages | Native within Discord, otherwise a copy | Not supported | Create & display (bots cannot vote) |
| PlayStation | Not supported | Not supported | Not supported | Not supported | Not supported |

Forwarding as a copy sends a new message to the selected chat, which can be on another service. The destination picker shows which mode it will use. A copy needs access to the text or attachment. Check the recipient before confirming. Imported, deleted or archive-only messages may have fewer available actions.

Under **Privacy & data retention**, you can enable read receipts, typing indicators and the local message archive individually. WhatsApp also has a separate presence setting in its options. Use **Message archive** in the chat list to search archived messages or import a WhatsApp TXT or ZIP export made without media. Enable the archive in the privacy options to keep copies of messages going forward. The archive is off by default. You can clear it in the privacy options.

Select an archive result to read up to 20 messages before it and 20 after it from the same chat. View-once messages are excluded from the archive. Expired messages disappear from it.

### Starred messages

Choose **Star** in the message menu to add a star, or **Unstar** to remove it. Select **Starred** above the chat list to see your starred messages for that messenger. Select an entry to jump to the message if it is loaded. If the original is unavailable, the card shows the saved preview.

Stars belong to your Home Assistant user and follow the message archive retention setting. See [storage](Entities-and-Storage) for limits.

## Family group (experimental)

A bridge connects two to eight chats from different messengers. Grandma can stay on Signal and still write with the WhatsApp group. Messages appear in the other chats as “Name: text”.

1. Set up the messengers involved.
2. As an administrator, choose **Create bridge** in the card, give it a name and select the chats.
3. Each chat gets an invitation and answers **YES** or **NO**. The invitation is valid for seven days.

Nothing is forwarded before a chat agrees. **STOP** lets a chat leave at any time. The bridge has its own tab in the card, where you can write to everyone.

Disappearing and view-once messages stay in their original chat. ChatAssistant forwards at most 20 messages per minute per bridge. Keep in mind that the texts reach every service involved, even if one of the chats is encrypted.

## Live translation (experimental)

ChatAssistant can translate foreign-language messages into your household language and show the result below the original.

1. Open **Configure → 🤖 AI & transcription → 📝 Transcription**.
2. Choose an **AI task for translation** and enter the **Household language**, for example `en`.
3. **Translate foreign-language messages automatically** is on by default. If you turn it off, translate single messages from the message menu.

You can have your reply translated into the language of the chat before sending. The chat info lets you turn off automatic translation for single chats. In calls, the translation appears below the captions once everyone has agreed to transcription. With a cloud AI, the texts are sent to its provider.

## Child messenger

Your child only gets Telegram in the card, and only the contacts you approve. They see and write plain text, without media, links or forwarding.

1. Create a Home Assistant user without administrator rights for your child.
2. Set up Telegram, ideally with a separate account for the child. The child writes as the account signed in here.
3. Under **Configure → 💬 Messengers → 🧒 Child messenger**, choose the user and the contacts.

Approvals take effect at once, even while the card is open. Each contact is limited to 20 messages in 10 minutes and 200 in 24 hours. You can change both limits, and 0 turns them off. When a limit is reached, Home Assistant shows a notice without the message text. If you select phones under **Parents’ phones (optional)**, the notice only goes there, at most once per contact and period. Administrators see all conversations of the account.

The number of messages your child has not read yet appears on the chats and in the sidebar. It is counted only for your child, while Home Assistant is running. Telegram and the senders do not learn when your child reads.

## Messengers by voice (experimental)

Use Assist to send messages and have them read to you, in every connected messenger.

- “Send a message to Anna on WhatsApp: On my way”
- “What did Anna write?”
- “Read my new messages”
- “Reply OK”

Turn it on under **Configure → 🔔 Notifications & announcements → 🔊 Read aloud → Messengers by voice (Assist)**. By default, Assist reads the message back before sending and waits for “send it” or “don't send”. You can turn this off with **Ask before sending**.

> ⚠️ Anyone who can talk to an Assist device in the room can then hear and send messages. Typed commands are limited to administrators.

## Local link previews

**Fetch local link previews** is on by default under **Configure → 🔒 Privacy & statistics → Privacy & data retention**. As you type, the card previews the first web address below the input field. Select **✕** to hide the preview in the draft.

When you read a chat, the card loads previews as messages come into view. Select a preview to open the page in a new tab. Home Assistant fetches the title, site name, description and image directly from the public site when available. It skips internal addresses.

## 🔊 Read aloud

* **Read unread:** The button at the top of each messenger tab reads all unread chats one after another. Muted chats are skipped. Every chat with unread messages also has its own 🔊 in the chat list.
* **Single message:** **⋯ → Read aloud** on a received message reads it completely, long texts in parts. Voice messages are read from their transcript; photos, documents and links are named briefly. In the batch reading long messages are only started.
* **Bar while reading** with pause, next chat and stop. A chat read to the end counts as read.
* **Echo and speakers:** Under *Configure → 🔔 Notifications & announcements → 🔊 Read aloud* you pick the voice and speakers. "Read unread" then asks for the target (this device or an Echo/speaker), remembered per device. Echos and speakers follow the quiet hours from "Announcements".
* **For automations:** service [`chatassistant.read_unread`](Services-and-Events#chatassistantread_unread), e.g. in the kitchen when you get home.

> [!NOTE]
> 🌍 Leaves your home: with Home Assistant Cloud as the voice the texts go to Nabu Casa, on Echos to Amazon. With Piper everything stays local.

## Read state, read receipts and long press

* **Read receipts are off by default** (*Privacy → Send messenger read receipts*). ChatAssistant still remembers what you have read and only counts new messages. Reading on your phone resets the count as usual.
* A messenger tab always opens at the newest message. New messages are appended at the bottom; a voice message or video keeps playing.
* Chats open with the keyboard: Tab to the row, then Enter or Space.

---

## Automatic reply while away

Automatic replies are off by default. In the card, open **Settings → Device → Automatic reply → Set up**.

1. Choose **Own chat** for direct messages between stations in this home. You need chat access. Administrators can also set a separate reply for each household account on WhatsApp, Telegram, Signal, Matrix and Discord. If you switch accounts, set up the reply separately for the new account.
2. Select **On** and enter a message of 1 to 500 characters.
3. Choose presence or **During a set period**. Enter the start and end in the device’s local time. Messengers use the home’s Away status. Own chat uses the effective status of the station receiving the message. Do not disturb and Invisible take priority over Away there.
4. Select contacts and choose **Save**. With the default settings, an empty selection means nobody gets a reply. Own chat lists people with a chat station you can see. Temporarily unavailable contacts stay selected until you deselect them.

**Answer everyone** is off by default. Enabling it can tell strangers that you are away. To include messenger groups, enable **Also answer in groups** and select each group individually. Channels and identified bots never receive a reply. Matrix only replies in joined rooms known to be unencrypted. If a Matrix direct chat becomes a group, select it again under **Groups**. This also applies to older selections without recorded group approval.

The 🤖 icon in the header means at least one reply is enabled, even outside the selected period. Tap it and confirm to turn off all the replies listed. To turn off just one reply, open its settings.

Each contact gets at most one reply per absence, even after a restart, a text edit or switching the reply off and back on. Each account and each user’s own chat allow up to 20 attempts per hour. ChatAssistant records the attempt before sending and never retries a failed delivery. Logs contain no message text or contacts.

Replies start with “🤖 Automatic reply:” and are marked as automatic in the chat. Outgoing messages, messages starting with 🤖, group events and messages sent before the absence began or over ten minutes ago never trigger a reply.

> **Own chat** · Home Assistant sends the chosen text as a separate notice without end-to-end encryption. Only the station that wrote the message sees it live. The notice is omitted from chat history. Older cards and friends from other homes receive no notice.

## Limits and troubleshooting

- **Session expired.** Follow the Home Assistant prompt to sign in again for the affected module.
- **Sign-in or QR code missing.** Check that the module is enabled. For Signal and WhatsApp, check that the app is running and ChatAssistant can reach its configured address. The WAHA API key must also match.
- **Discord cannot connect.** In your application in the Discord Developer Portal, check **Bot → Privileged Gateway Intents → Message Content Intent**. Save changes and reload the ChatAssistant entry under **Settings → Devices & services**. If channels or reactions are missing, check the bot’s channel permissions.
- **Matrix shows a lock.** Read encrypted rooms in your Matrix client. ChatAssistant supports messages in unencrypted rooms.
- **Locations, mentions or stars missing.** Check whether the chat supports locations and mentions. Look for your stars under **Starred** in the relevant messenger.
- **Want to chat with a watch?** See [Xplora watch](Xplora-Watch).

## Doorbell

Camera overlay, push to phone and snapshot bridges have their own page: [Doorbell](Doorbell).
