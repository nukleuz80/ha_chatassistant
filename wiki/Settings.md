🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Einstellungen)

Reference for the 19 sections under **Settings → Devices & services → ChatAssistant → Configure**.

> [!NOTE]
> Settings marked **🌍 Leaves your home** send data outside. See [Privacy & GDPR](Privacy-and-GDPR) for defaults.

## Main menu

| | Menu entry | Step ID |
| ---: | :--- | :--- |
| 1 | 🧩 Show the card (sidebar page or dashboard) | `card` |
| 2 | 📱 Push to phones (with reply buttons) | `push` |
| 3 | 📢 Echo announcements & user names | `announce` |
| 4 | 🔊 Read aloud (voice & speakers) | `read_aloud` |
| 5 | 🔔 Doorbell image & live view | `doorbell` |
| 6 | Cameras | `cameras` |
| 7 | 📝 Transcription (captions & voice messages) | `transcription` |
| 8 | 🤖 AI assistant (summaries & protocols) | `ai` |
| 9 | Weekly review | `weekly_review` |
| 10 | 📊 Call log & statistics | `statistics` |
| 11 | ✈️ Messenger: Telegram (your own account) | `telegram` |
| 12 | 🟢 Messenger: WhatsApp (linked device) | `whatsapp` |
| 13 | 💬 Messenger: Signal (new number or linked device) | `signal` |
| 14 | 🟩 Messenger: Matrix (any homeserver, also bridges) | `matrix` |
| 15 | 🎮 Messenger: Discord (your own bot) | `discord` |
| 16 | Xplora sharing | `xplora_access` |
| 17 | ☎️ Landline (FRITZ!Box via the Telefon app) | `phone` |
| 18 | 🌐 Remote connection & room code (advanced) | `remote` |
| 19 | 🛡️ Privacy & data retention | `privacy` |

---

## 1. 🧩 Show the card (sidebar page or dashboard) (`card`)

> Where should the card appear? An own page in the sidebar is the easiest way. You can also add the card to the top of a view of one of your … dashboards. Only dashboards edited in the UI are listed; YAML dashboards and the automatic overview stay untouched. You can change this later in the options.

* **Place** (`place`)

### Follow-up step: Choose the view (`card_view`)

> The card is added at the top of this view (as its own section in section views).

* **View** (`view`)

---

## 2. 📱 Push to phones (with reply buttons) (`push`)

> When a call comes in, the phone gets a push from the Home Assistant app. Tapping it opens ChatAssistant. The buttons send the caller a short reply and decline, e.g. "Bin einkaufen". If a call stays unanswered, the push turns into "missed call" with **call back**.
>
> Android shows at most three buttons: the first reply, **reply …** (own text) and **decline**. On an iPhone, long-press to see all of them.

* **Phones** (`push_targets`): Devices with the Home Assistant app. None selected = no push. 🌍 Leaves your home: caller and device names go to the phone through Apple's or Google's push service. Without names: Privacy → anonymize.
* **Only the phones of the person called** (`push_own_user_only`): When a personal station rings, the push goes only to the signed-in user’s selected phone. Stations without a logged-in user (e.g. a wall tablet) and ring-all calls send to every chosen phone.
* **Push on** (`push_events`): "Missed call" needs the call log (options → call log & statistics).
* **Reply buttons (one per line)** (`push_replies`): Up to 10 replies, 60 characters each. The caller sees them as "⚡ Schnellantwort: …".

---

## 3. 📢 Echo announcements & user names (`announce`)

> When a call comes in, ChatAssistant can say who is calling on selected Echo devices (through the Alexa Media Player integration).
>
> Placeholders in the text: **{anrufer}** (caller, e.g. "Windows-PC (Demo)"), **{ziel}** (called device or "alle"), **{art}** ("Anruf" or "Videoanruf").

* **Show the user name next to the device name** (`show_user_name`): Shows e.g. "Windows-PC (Demo)" in the station list, on calls, in the chat and in transcripts. The name is the logged-in Home Assistant user.
* **Echo devices for announcements** (`announce_echos`): Empty = no announcements. Announced while ringing; answering or declining earlier interrupts nothing. 🌍 Leaves your home: the announcement text with the caller's name goes to Amazon.
* **Text for calls** (`announce_text`): Default: {art} von {anrufer} für {ziel}
* **Text for the house conference** (`announce_conference_text`): Said when someone starts the house conference as the first one.
* **Quiet time from** (`announce_quiet_from`): No announcements in this window. Empty = no quiet time.
* **Quiet time until** (`announce_quiet_to`): May run past midnight, e.g. 22:00 to 07:00.

---

## 4. 🔊 Read aloud (voice & speakers) (`read_aloud`)

> Have unread chats and single messages read aloud. Always possible on your own device; Echos and speakers chosen here are offered as extra outputs. Echos and speakers follow the quiet time from "Announcements".

* **Voice (text-to-speech)** (`read_tts_engine`): Empty = Home Assistant Cloud (Nabu Casa), otherwise the first TTS service. For a local voice set up Piper (Wyoming) and pick it here. Echos always speak with the Alexa voice. 🌍 Leaves your home: messages read aloud go to Nabu Casa with Home Assistant Cloud, to Amazon on Echos; Piper stays local.
* **Echos and speakers for reading aloud** (`read_targets`): Echos go through Alexa Media Player, other speakers through the chosen voice.
* **Long message from** (`read_long_chars`): Longer messages are only started in the round-up; read singly they are always complete.
* **Name the sender in groups** (`read_sender`)
* **Skip muted chats** (`read_skip_muted`)

---

## 5. 🔔 Doorbell image & live view (`doorbell`)

> Add one profile per doorbell. ChatAssistant can automatically discover cameras, matching ring entities, event images and provider adapters.

* **Doorbell to configure** (`profile_action`)

### Follow-up step: Choose the camera (`doorbell_camera`)

> Detected camera devices are ranked first. A camera can be used directly by Home Assistant; go2rtc is an optional faster path.

* **Camera** (`doorbell_camera_entity`)

### Follow-up step: Doorbell profile (`doorbell_edit`)

> Only choose the capabilities this doorbell actually provides. The default is an HA camera plus an event or binary ring sensor.

* **Profile enabled** (`enabled`)
* **Doorbell name** (`name`)
* **Provider profile** (`adapter`)
* **Ring entity** (`trigger_entity`): Prefer an event entity. Binary sensors work when they change to the selected ring state.
* **Ring type** (`trigger_kind`)
* **Ring state** (`trigger_state`)
* **Event type** (`trigger_event_type`): Read the exact value from the event entity's event_types; leave empty only for any event.
* **Camera entity** (`camera_entity`). Universal live source. The player reads this directly from Home Assistant.
* **Event image** (`image_entity`): Fast poster source. The camera proxy is the fallback.
* **go2rtc stream name (optional)** (`stream`): Advanced override for a go2rtc key; leave empty for direct HA camera streaming.
* **Prepare stream script (optional)** (`prepare_script`): Optional alternative to a built-in provider adapter. It may wake the stream but must not open a lock.
* **Unlock script (optional)** (`unlock_script`): Only a dashboard-safe script. It must own impulse duration, safety checks and audit notifications.
* **Close overlay after** (`timeout_s`)
* **Only these stations (empty = all open stations)** (`target_stations`): Leave empty to reach every currently connected local station.
* **Delete this profile** (`delete`): The profile is removed; the camera and integration remain untouched.
* **Push to phones (Companion app)** (`notify_targets`): Arrives even when no HA page is open: event picture, live camera on long press, time-sensitive.
* **"Open door" button in the push** (`notify_unlock`): Needs the door opener script. The phone asks to unlock first; works only while it rings (max. 3 minutes).

---

## 6. Cameras (`cameras`)

- **Add camera** (`camera_add`). Choose a Home Assistant camera (`camera_entity`), enter a tab name (`name`) and optionally a go2rtc stream name (`stream`).
- **Edit or remove camera** (`camera_choose` / `camera_choose_edit`). Select the camera tab (`camera_id`), update the same fields or remove the tab (`delete`). See [camera tabs](Doorbell#camera-tabs).

## 7. 📝 Transcription (captions & voice messages) (`transcription`)

> ChatAssistant writes down what is said: live captions in calls and the text of voice messages. It uses the speech-to-text engines of Home Assistant (Home Assistant Cloud, Whisper, …), the same ones Assist uses.
>
> … Currently used: **…**, language **…**.

* **Captions in calls** (`call_transcription`): “Home Assistant only”: subtitles only with a speech-to-text engine set up, otherwise off. “Automatic” and “Browser” otherwise use the browser's speech recognition. 🌍 Leaves your home: Chrome and Edge send the microphone audio to Google or Microsoft for this.
* **Speech-to-text engine** (`stt_engine`): Empty = the speech-to-text of your preferred Assist pipeline. 🌍 Leaves your home: with Home Assistant Cloud the audio goes to Nabu Casa; Whisper stays local.
* **Language** (`stt_language`): e.g. de-DE. Empty = the language of the Assist pipeline or of Home Assistant.
* **Transcribe incoming voice messages automatically** (`voice_auto_transcribe`): The text appears below the voice message. Off: tap 📝 on a voice message.
* **Save call transcripts** (`save_transcripts`): What was said in a call is saved as a text file in /config/chatassistant/transcripts (the newest 200), including opted-in FRITZ!Box and SIP landline calls. No call audio is stored. In the call history it opens with "Transcript". Off: the text can still be used for eligible automatic AI summaries.

---

## 8. 🤖 AI assistant (summaries & protocols) (`ai`)

> Which assistant writes call summaries and works on protocols (summary, to-dos, Brainstorm). The built-in Home Assistant assistant only knows device commands; pick an AI such as Google AI, OpenAI or Anthropic. Text sent to it leaves your home if the assistant runs in the cloud.

* **AI assistant** (`conversation_agent`): Preselected in the transcript dialog and used for summaries. 🌍 Leaves your home: the transcript goes to this assistant. A cloud provider receives the transcript when you choose a cloud assistant. An assistant such as Ollama can process it on your own network if you run it locally.
* **Summarise calls automatically** (`ai_summary_enabled`): After a call with a transcript the assistant writes a short summary. Off by default. 🌍 Leaves your home: the whole transcript, if the assistant is a cloud service.
* **Instruction for the summary** (`ai_prompt`): What the assistant should do with a call transcript.
* **Automatic Brainstorm suggestions** (`brainstorm_auto_suggestions`). Off by default. Requires Brainstorm privacy mode, a supported AI assistant and permission to analyse the call.

---

## 9. Weekly review (`weekly_review`)

- **Enable weekly review** (`weekly_review_enabled`). Off by default. Review saved transcripts from the previous seven days.
- **Day and time** (`weekly_review_day`, `weekly_review_time`). Sunday at 6 p.m. by default, in Home Assistant's time zone.
- **AI assistant** (`weekly_review_agent`). A supported conversation agent with device control disabled. See [weekly review](Transcription-Transcripts-and-AI#weekly-review).

## 10. 📊 Call log & statistics (`statistics`)

> Home Assistant writes down every call (who, when, how long, answered or missed). The call list then looks the same on every device, and the card shows a **Statistics** tab. Everything stays local in Home Assistant.

* **Keep a call log** (`call_log_enabled`): Off: nothing is saved and the Statistics tab disappears on all devices.
* **Keep entries for** (`call_log_days`): Older entries are deleted automatically. 0 = keep forever.
* **Who sees which calls** (`call_log_visibility`): Administrators always see all calls.
* **Count messenger messages** (`message_stats_enabled`): Counts received and sent messages per chat and day from now on (Telegram, WhatsApp, Signal, Matrix, Discord). Only numbers and chat names are stored, never text. Shown to administrators in the statistics tab.
* **Statistics sensors** (`stats_sensors`): Adds sensors to the hub device: talk time today and this month, missed calls today and, with the counter, messages today. For dashboards and automations.
* **Delete all saved entries now** (`call_log_clear`): Deletes the whole call log once when saving. Cannot be undone.

---

## 11. ✈️ Messenger: Telegram (your own account) (`telegram`)

> Telegram with your own account – like the phone app: all chats, groups and history in its own tab of the card.
>
> Get the API ID and API hash at https://my.telegram.org under "API development tools". Telegram then sends a login code to your app.

* **Telegram module enabled** (`messenger_telegram_enabled`)
* **API ID** (`tg_api_id`)
* **API hash** (`tg_api_hash`)
* **Phone number (with country code)** (`tg_phone`)
* **Log out and delete the session** (`tg_logout`): Removes the login from this Home Assistant and switches the module off. In Telegram under Settings → Devices the session is shown as "Home Assistant".

### Follow-up step: Telegram login code (`telegram_code`)

> Telegram sent you a code – usually as a message from the "Telegram" account in the app. Enter it here.

* **Login code** (`code`)

### Follow-up step: Two-step verification (`telegram_password`)

> Your account is protected with an additional password. Enter your Telegram cloud password.

* **Password** (`password`)

---

## 12. 🟢 Messenger: WhatsApp (linked device) (`whatsapp`)

> WhatsApp as a linked device – like WhatsApp Web – through the local app "WAHA WhatsApp (ChatAssistant)". After saving, a QR code appears in the messenger tab: on your phone open WhatsApp → Settings → Linked devices → Link a device.
>
> ⚠️ WAHA uses the unofficial WhatsApp Web protocol (against WhatsApp's terms of service; bans are rare but possible).

* **WhatsApp module enabled** (`messenger_whatsapp_enabled`)
* **WAHA app address** (`waha_url`): Local app: http://local-waha:3000
* **WAHA app API key** (`waha_api_key`)
* **Subscribe to WhatsApp presence** (`waha_subscribe_presence`). Off by default. Ask WAHA for presence and typing information for direct chats.
* **Log out of WhatsApp (unlink)** (`wa_logout`)

---

## 13. 💬 Messenger: Signal (new number or linked device) (`signal`)

> Signal through the local app “Signal (ChatAssistant)”. Choose what to do:
>
> • **Register new number** – the number becomes a Signal account of Home Assistant (no phone app needed; a phone using this number in Signal is signed out).
> • **Link to phone** – after saving, the messenger tab shows a QR code: Signal on the phone → Settings → Linked devices → ➕.
>
> Signal keeps no history on its servers: chats start when the module is connected and are stored locally in Home Assistant.

* **Signal module enabled** (`messenger_signal_enabled`)
* **Address of the Signal app** (`signal_url`): Local app: http://local-signal:8080
* **Phone number with country code** (`signal_number`): Required for registration; leave empty when linking.
* **Action** (`signal_action`)

### Follow-up step: Signal: captcha (`signal_captcha`)

> Signal wants to make sure a human registers **…**.
>
> 1. Open … and solve the captcha.
> 2. Right-click (or long-press) the link **“Open Signal”** and copy it – it starts with `signalcaptcha://`.
> 3. Paste it here. The link is valid for about one minute.

* **Captcha link** (`captcha`)

### Follow-up step: Signal: verification code (`signal_verify`)

> Signal sent a code to **…** (SMS or call). Enter it here.

* **Verification code** (`code`)
* **Profile name (visible to your contacts)** (`profile_name`)
* **Signal PIN (optional, 4–20 characters)** (`pin`): Protects the number against re-registration by others. Keep it safe.

---

## 14. 🟩 Messenger: Matrix (any homeserver, also bridges) (`matrix`)

> Your Matrix account (matrix.org or your own homeserver). Rooms of bridges (Discord, Slack, IRC …) show up as normal chats.
>
> Log in with user name and password, or paste an access token (Element: Settings → Help & About → Access token) if your server only allows single sign-on. The token is stored in Home Assistant's private storage, the password is not stored.
>
> 🔒 End-to-end encrypted rooms cannot be read or written here; they are marked with a lock.

* **Matrix module enabled** (`messenger_matrix_enabled`)
* **Homeserver** (`matrix_homeserver`): e.g. matrix.org – can stay empty if you enter a full Matrix ID like @name:matrix.org
* **Matrix ID or user name** (`matrix_user`)
* **Password (only for logging in)** (`matrix_password`): Leave empty to keep the current login.
* **Access token (instead of a password)** (`matrix_token`)
* **Log out (remove this device from the account)** (`mx_logout`)

---

## 15. 🎮 Messenger: Discord (your own bot) (`discord`)

> Discord through a bot of your own. Create an application in the Discord Developer Portal (discord.com/developers), add a bot, switch on **Message Content Intent** under Bot → Privileged Gateway Intents, copy the token and invite the bot to your server (OAuth2 → URL Generator: scope bot, permissions View Channels, Send Messages, Read Message History, Attach Files).
>
> The bot sees the text channels of its servers and direct messages to it. The token is stored in Home Assistant's private storage.
>
> Current bot: …

* **Discord module enabled** (`messenger_discord_enabled`)
* **Bot token** (`discord_token`): Leave empty to keep the current bot.
* **Forget the bot token** (`discord_forget`)

---

## 16. Xplora sharing (`xplora_access`)

- Select the watch under the correct account (`watch`). In the next step (`xplora_users`), select the users (`users`).
- Home Assistant entity permissions still apply. The selected users can use the tab with the access described in the [Xplora guide](Xplora-Watch).

## 17. ☎️ Landline (FRITZ!Box via the Telefon app) (`phone`)

> Calls on your landline in the card: the app **Telefon (ChatAssistant)** registers as IP phone at the FRITZ!Box, the cards ring and call out through it. Install the app first (see the documentation), set the FRITZ!Box account there and the same secret as here.
>
> Secret stored: …
>
> **Phone book:** names for callers and search while dialling come from the FRITZ!Box phone book. Choose your FRITZ!Box Tools entry, or ✏️ for an own FRITZ!Box login (a FRITZ!Box user with the right *FRITZ!Box settings* or *Voice messages, faxes, FRITZ!App Fon and call list*). Contacts of your smartphones get there through the FRITZ!Box's Google/iCloud sync. Phone book now: …

* **Use the landline** (`phone_enabled`)
* **Address of the app** (`phone_host`): Keep the prefilled local address when the app runs on this Home Assistant, otherwise its IP address (then switch on listen_lan in the app).
* **Secret (as in the app)** (`phone_secret`): At least 16 characters. Leave empty to keep the stored one.
* **Manager port (AMI)** (`phone_ami_port`): Default 5038.
* **WebSocket port** (`phone_ws_port`): Default 8188.
* **Phone book from** (`phonebook_entry`): Read every 6 hours and kept for when the FRITZ!Box does not answer.
* **FRITZ!Box address (✏️ only)** (`phonebook_host`): e.g. FRITZBOX-ADRESSE or fritz.box
* **FRITZ!Box user (✏️ only)** (`phonebook_user`)
* **FRITZ!Box password (✏️ only)** (`phonebook_password`): Leave empty to keep the stored one.
* **CardDAV URL (without FRITZ!Box)** (`carddav_url`): e.g. https://contacts.icloud.com (iCloud with app-specific password) or your Nextcloud/Synology CardDAV URL.
* **CardDAV user / email** (`carddav_user`)
* **CardDAV password / app password** (`carddav_password`): Leave empty to keep the stored one.

---

## 18. 🌐 Remote connection & room code (advanced) (`remote`)

> The easiest way to add friends with their own Home Assistant is the card (Friends → Add). Here you only set special cases: a fixed connection to a partner, a fixed room code or your own TURN server.
>
> Detected own Nabu Casa address: …

* **Turn on fixed partner connection** (`remote_enabled`): Only needed for a fixed connection without an invite code.
* **Connection type** (`remote_provider`): How the partner's Home Assistant is reachable from outside.
* **Partner name** (`remote_name`): e.g. “Demo partner”. Shown in the station list.
* **Partner address** (`remote_url`): e.g. https://xyz.ui.nabu.casa, a Cloudflare or Tailscale address.
* **Shared key** (`shared_secret`): Both sides enter the same key.

### Own addresses · Section (collapsible)

> So your friends can reach you. Usually the Nabu Casa address is detected.

* **Own Nabu Casa or remote access address** (`my_nabu_url`)
* **Further own addresses (one per line)** (`my_extra_urls`): e.g. Tailscale or your own domain. Only shown in your own card.

### Fixed room code · Section (collapsible)

> For partners without their own Home Assistant. Room codes can also be created and shared right in the card.

* **Room code** (`room_id`): Both sides use the same code. 🌍 Leaves your home: the room code and connection details (IP addresses) go to 0.peerjs.com; audio and video go directly and encrypted.
* **Room partner name** (`room_name`)

### Cloudflare Access · Section (collapsible)

> Only if the partner's Home Assistant is behind Cloudflare Access.

* **Client ID (service token)** (`cf_client_id`)
* **Client secret (service token)** (`cf_client_secret`)

### TURN server & difficult networks · Section (collapsible)

> If calls over the internet do not connect (e.g. mobile data or a line without its own IPv4 address), a TURN server relays audio and video.

* **TURN server** (`turn_server`): e.g. turn:turn.mydomain.com:3478
* **Username** (`turn_username`)
* **Password** (`turn_password`)
* **TURN secret (recommended)** (`turn_secret`): With a secret every user gets credentials that expire after 12 hours; username and password are then ignored. coturn: use-auth-secret and static-auth-secret=<same value>.
* **Polling mode for lines without port forwarding** (`asymmetric_reverse`): For lines without a reachable port (CGNAT): your Home Assistant polls the partner instead of being called.

### Call alerts via Home Assistant services · Section (collapsible)

> Older option: sends calls and visitor photos through existing notify services. For real chats use the messenger modules in the menu, for phone push use “Push to phone”.

* **Push service for calls** (`notify_service`): e.g. notify.mobile_app_phone
* **Alert via Telegram bot** (`telegram_enabled`)
* **Telegram chat ID** (`telegram_chat_id`): Empty = all authorized chats of the Telegram bot integration.
* **Send visitor photo to Telegram** (`telegram_send_snapshot`): 🌍 Leaves your home: the visitor photo goes to Telegram.
* **Alert via WhatsApp notify** (`whatsapp_enabled`)
* **WhatsApp service** (`whatsapp_notify_service`): e.g. notify.whatsapp
* **WhatsApp recipient** (`whatsapp_recipient`): enter the recipient from your notify setup
* **Send visitor photo to WhatsApp** (`whatsapp_send_snapshot`): 🌍 Leaves your home: the visitor photo goes to WhatsApp.
* **Alert via Signal notify** (`signal_enabled`)
* **Signal service** (`signal_notify_service`): e.g. notify.signal
* **Signal recipient or group** (`signal_recipient`): enter the recipient from your notify setup
* **Send visitor photo to Signal** (`signal_send_snapshot`): 🌍 Leaves your home: the visitor photo goes to Signal.

---

## 19. 🛡️ Privacy & data retention (`privacy`)

> Choose how long photos, transcripts and messages are kept, what announcements and push reveal, and which servers are used to set up connections.
>
> STUN for calls over the internet is on by default. AI summaries, browser speech recognition, push, Echo announcements, read receipts and messengers stay off until you turn them on.

* **Servers for connection setup (STUN/TURN)** (`ice_privacy_mode`): 🌍 Leaves your home: for calls over the internet, STUN servers learn your public IP address, nothing else. Default uses Cloudflare instead of Google. “Local only / own TURN” uses no public servers; calls from outside then only work with your own TURN server.
* **Behavior when status is Away** (`away_behavior`): Choose whether calls still ring quietly when Away or are declined automatically.
* **Automatic visitor snapshot when answering video calls** (`auto_snapshot_on_call`): Off by default for privacy. Manual snapshot capture in the call remains available.
* **Keep visitor snapshots for** (`snapshot_retention_days`): Snapshots older than this are deleted automatically (0 = disable TTL pruning).
* **Keep call transcripts for** (`transcript_retention_days`): Transcripts older than this are deleted automatically (0 = disable TTL pruning).
* **Hide call summaries in HA sensor** (`summary_sensor_privacy`): Keeps caller names and AI summaries out of Home Assistant sensor states/attributes.
* **Anonymize Echo announcements & push notifications** (`anonymize_notifications`): Leaves caller and target names out of Echo announcements and push notifications, so they do not end up at Amazon, Apple or Google.
* **Send messenger read receipts** (`messenger_send_read_receipts`): Off by default. 🌍 Leaves your home: when on, the sender learns when you opened their chat.
* **Send typing indicators** (`messenger_send_typing`). Off by default. The enabled messenger receives your typing status when its module supports it.
* **Fetch local link previews** (`link_preview`, since v2.74.2). On by default. On request, Home Assistant retrieves a public page's title, description and any available thumbnail directly from the site. Home network addresses are skipped. Display of these previews in the card will follow in a later release. [Local link previews](Messenger-Modules#local-link-previews)
* **Archive messenger chats in SQLite database** (`messenger_archive_enabled`): Stores incoming, outgoing, and viewed messenger messages locally in .storage/chatassistant_archive.sqlite3 for unlimited scrolling and search.
* **Keep archived messenger history for** (`archive_retention_days`): 0 = unlimited history; >0 deletes archived messages older than that many days.
* **Delete all saved snapshots now** (`clear_snapshots_now`): Deletes every saved visitor snapshot immediately when saving.
* **Delete all saved transcripts now** (`clear_transcripts_now`): Deletes every saved call transcript immediately when saving.
* **Clear SQLite message archive now** (`clear_archive_now`): Deletes all messages stored in the local SQLite archive immediately when saving.
* **Save direct-chat history on Home Assistant** (`direct_chat_history`). On by default. A server copy of your history survives restarts and is available to your user.
* **Request strict end-to-end encryption by default** (`direct_chat_e2ee_default`). Off by default. Both sides must agree before the stored history uses browser ciphertext only.
* **Clear direct chats now** (`clear_direct_chats_now`). Removes saved direct-chat histories on this Home Assistant instance when you save.
