🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Einstellungen)

Find all settings pages under **Settings → Devices & services → ChatAssistant → Configure**. The tables show the defaults before you save a choice. When you reopen a form, saved values or detected devices may be prefilled.

**🌍 Leaves your home** marks settings that can send data outside your home. [Privacy & GDPR](Privacy-and-GDPR)

## Main menu

Select one of the eight sections by its icon, then a page. **Phone**, **Phone doorman** and **Friends & remote access** open forms directly. ✅ means enabled or configured, – means off or unconfigured.

**↩ Back** in a submenu returns to the main menu. On forms the switch defaults to off. Turn it on to stay in the menu after saving. With the switch off, saving closes the dialog. Complete any required steps such as Telegram sign-in first. **🏁 Done** closes the dialog and keeps all saved changes.

Expand **Advanced** for classic AI assistant transcripts, the conference announcement text, phone ports or Telegram sign-out.

| Main menu | Pages and step IDs |
| --- | --- |
| 🏠 Intercom & card | 🧩 Show the card (sidebar page or dashboard) (`card`) · 🌐 Reachability on all HA pages (`reachability`) · 🖥️ Screen sharing (`screen_share`) · 👶 Baby monitor (experimental) (`babyphone`) · 🛟 Grandparents network (beta) (`family_alerts`) · 📡 Share entities (`shared_entities`) · 📷 Cameras (`cameras`) · 🖼️ Wake wall tablets (Browser Mod) (`tablet_wake`, only with Browser Mod) |
| 🔔 Notifications & announcements | 📱 Push to phones (with reply buttons) (`push`) · 📢 Echo announcements & user names (`announce`) · 🔊 Read aloud (voice & speakers) (`read_aloud`) |
| 🚪 Door assistant | 🔔 Doorbells and operating mode (`doorbell`) · 💬 Autonomous (doorbell): conversation flow (`door_dialog`) · 🤖 Classic AI (station) (`door_assistant`) |
| 💬 Messengers | ✈️ Telegram (your own account) (`telegram`) · 🟢 WhatsApp (linked device) (`whatsapp`) · 💬 Signal (new number or linked device) (`signal`) · 🟩 Matrix (any homeserver, also bridges) (`matrix`) · 🎮 Discord (your own bot) (`discord`) · 🧒 Child messenger (`child_messenger`) · ⌚ Xplora sharing (`xplora_access`) · 🤖 Contacts for automations (`action_contacts`, see [Services and Events](Services-and-Events#chatassistantsend_messenger_message)) |
| 📞 Phone | ☎️ Landline (FRITZ!Box via the Telefon app) (`phone`) · 🤵 Phone doorman (`phone_guard`, only with the landline) |
| 🌍 Friends & remote access | 🌐 Remote connection & room code (advanced) (`remote`) |
| 🤖 AI & transcription | 📝 Transcription (captions & voice messages) (`transcription`) · 🤖 AI assistant (summaries & protocols) (`ai`) · 📅 Weekly review (`weekly_review`) |
| 🔒 Privacy & statistics | 👤 Allowed areas per user (`user_access`) · 🛡️ Privacy & data retention (`privacy`) · 📊 Call log & statistics (`statistics`) |
| 🏁 Done | — |

## 1. 🧩 Show the card (sidebar page or dashboard) (`card`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Place** (`place`) | Own page in the sidebar. If the page is already active, its removal is preselected. | Adds or removes the sidebar page or inserts the card into a dashboard editable in the UI. **No, I will add the card myself** keeps the current placement. |

### Choose the view (`card_view`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **View** (`view`) | First available view | Appears after you choose a dashboard. Inserts the card at the top of the selected view, in its own section if the view uses sections. |

<a name="2-reachability-on-all-ha-pages-reachability"></a>

## 2. 🌐 Reachability on all HA pages (`reachability`)

**🧪 Experimental** · Passive stations and reachability on all HA pages

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Automatically register devices as stations when Home Assistant opens** (`auto_register`) | Off | Shows the device once on the **Chat** tab even with several HA tabs open. Registration alone does not enable calls or access the microphone. |
| **Allow ChatAssistant on pages without the card** (`global_reachability`) | On | To receive calls there, also enable **On all HA pages** in the card settings on each device that should ring. |

In the card, go to **Settings → Calls & sound**. Tap **Open** next to **On all HA pages**. The row shows **Off** or **On** with the selected notifications.

Select **Enable on this device** and choose what appears on pages without the card. **Landline** is available only if configured. Under **Calls on other pages**, switch between a small card in the top right and full screen. Changes take effect immediately. Close the dialog with **×** or **Esc**.

| Calls & sound | On all HA pages |
| --- | --- |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_calls_settings_mobile.png" alt="The row shows the active choices and the Open button" width="300"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_reachability_mobile.png" alt="Device settings for doorbell, calls, conferences and messages" width="300"> |

Under **On all HA pages**, you can also enable **New messages** per device. Pages without the card then show the sender and first line. Tap the notification to open the chat. Previews are off by default.

Passive stations do not receive ring-all calls. Device name changes appear in the station list.

### 🩺 System check

The system check shows what can be improved on this device. In the card, open **Settings → Device → System check**. A dot next to the name means there are suggestions. You never get a message about it, and nothing changes by itself.

| Check | Suggestion from |
| --- | --- |
| Camera picture too large for the device or the connection | throttled 30% of the time |
| Received video stutters | more than 5% of frames dropped |
| Unreliable connection | more than 3% packet loss |
| Delay | more than 300 ms round trip |
| Battery, if the device was started as a baby monitor | below 30% and not charging |
| HTTPS, microphone, camera, notifications | missing or blocked |

* **Measuring:** Values are taken during video calls while the page is visible. A call counts from one minute of video. A suggestion only appears once two of the last three calls were conspicuous.
* **Apply** turns on **Economical camera picture**. From the next video call the device asks its camera for 640 × 360 and 15 frames per second instead of 1280 × 720. Use **Undo** or the switch under **Device** to go back. Some cameras deliver other sizes. The system check shows the real value after the next call.
* **Live view runs for** (**Settings → Device**): Sets per device how long the live view in the camera tab (doorbells included) runs: **2 minutes** (default), **10 minutes**, or **While the view is open**. It always pauses when the app goes to the background or when you leave the view.
* **Hide** hides a suggestion until its value gets clearly worse. Bring it back under **Hidden**.
* **Not measurable** means neither good nor bad. No browser reports the Wi-Fi strength. Safari and Firefox do not report every value.
* **Privacy:** Measurements stay in this browser, at most ten calls and 30 days, without names or addresses. **Delete measurements** removes them at once.

### 🖼️ Wake wall tablets (`tablet_wake`)

This page only appears with [Browser Mod](https://github.com/thomasloven/hass-browser_mod) installed. Assign the tablet's browser to a station. For a call, the doorbell, the QR doorbell and a question from the door assistant, the screen switches on and ChatAssistant opens, for the doorbell with the camera tab.

| Field | Default | Effect and requirements |
| --- | --- | --- |
| **Station** (`station`) | Empty | One station per save. |
| **Browser from Browser Mod** (`browser`) | Empty | The tablet must be registered in Browser Mod. Leave empty to remove the assignment. |
| **Return to the previous page afterwards** (`return_page`) | On | Opens the earlier page again after the call or ring, unless somebody has opened another one in the meantime. |

- The quickest way is on the tablet itself: in the card **Settings → Device → Wake wall tablet**. The browser of the device is already selected there (administrators only).
- The tablet must be connected to Home Assistant. For calls to ring there, the station must be reachable, for example through **On all HA pages**.
- Quiet mode and do not disturb still apply. During a call or baby monitor the page stays as it is.
- Landline calls do not wake the tablet.

<a name="3-screen-sharing-screen_share"></a>

## 3. 🖥️ Screen sharing (`screen_share`)

**🧪 Experimental** · The same requirements apply to house calls and video calls with friends.

| Device or app | Share your screen | Share audio |
| --- | --- | --- |
| Chrome on a PC over HTTPS | Yes | Optional, off by default |
| Desktop Edge, Firefox or Safari over HTTPS | Yes | No |
| HA app on iOS or Android, mobile browsers | View only | No |
| HA app on Mac | Untested | Untested |

When sharing is enabled, the button appears greyed out if permission is missing, the connection is insecure or the device is unsupported. Tap it for the reason and possible solutions. Disabling sharing entirely hides the button.

Home Assistant checks permission each time you share. When you [share from the call bar](Dashboard-Card-and-Usage#share-your-screen), choose what to show in your browser.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **House calls** (`local`) | On | Allows sharing within your home. |
| **Calls with external friends and guests** (`external`) | On | 🌍 Allows sharing with people outside your home. |
| **Who can share?** (`access`) | Everyone | Restrict sharing to **Admins only** or **Selected HA users**. |
| **Selected HA users** (`users`) | None | Choose which accounts can share when you select this restriction. |
| **Quality** (`quality`) | Sharp (1080p, 15 fps) | Choose **Sharp (1080p, 15 fps)** for text or **Smooth (720p, 30 fps)** for motion. |
| **Share audio** (`audio`) | Off | Allows audio only in Chrome on a PC. Share a different tab from the call to avoid feedback. |

### 👶 Baby monitor (experimental) (`babyphone`)

[Set up and use the baby monitor](Baby-Monitor)

Every half second the camera station checks the last second of audio. Higher pre-filter settings (default 80 out of 100) let quieter sounds through. YAMNet uses the highest local score for baby crying, sobbing or whimpering. Sensitivity thresholds are 0.30 (low), 0.20 (medium, default) and 0.15 (high).

By default, two non-overlapping seconds in the last three must reach the threshold. Longer minimum durations apply in full. Detection always requires at least two seconds and allows one extra second for breathing pauses. Only a loading or processing failure switches to volume alerts. The model and runtime load from your own HA instance on start. Detection can confuse sounds or miss crying.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Frigate mode** (`mode`) | Off | **Confirm browser alerts** requires the sensor to be on at the time of detection. **Also trigger independently** also alerts on each off-to-on transition outside the shared cooldown. |
| **Audio binary sensor** (`sensor`) | None | Both modes require a `binary_sensor` for the desired sound. The setting applies to all baby monitors. |

In independent mode, only alert routes stay active when the camera disconnects. The video stream ends. Registering the camera station again, [stopping via the action](Services-and-Events#chatassistantbabyphone) or reloading the integration disarms those routes. Notifications and the optional noise sensor's `source` attribute identify the trigger during an alert (`yamnet`, `level` or `frigate`).

### 🛟 Grandparents network (beta) (`family_alerts`)

[Step-by-step setup](Friends-and-Remote-Connections#grandparents-network-beta)

| Field | Default | Effect and requirements |
| --- | --- | --- |
| **Shared HA friend** (`friend`) | None | The household at the other end. It must be connected as a shared friend. |
| **Receive from this friend** (`receive`) | Off | Accepts help and smoke alerts. |
| **Deliver alerts with sound** (`loud`) | On | Bypasses quiet hours. Needs selected phones or the Echo announcement. |
| **Phones for critical alerts** (`phones`) | None | 🌍 Delivered through Apple or Google. |
| **Announce alerts on Echo devices** (`announce`) | Off | 🌍 Alexa speaks the alert type without a name. |
| **Send to this friend** (`send`) | Off | Reports when one of the following sensors changes from off to on. |
| **Help button (binary sensor)** (`help`), **Smoke detector (binary sensor)** (`smoke`) | None | One `binary_sensor` each. |

### 📡 Share entities (`shared_entities`)

[Set up or revoke sharing](Friends-and-Remote-Connections#share-entities)

| Field | Default | Effect |
| --- | --- | --- |
| Household (`friend`) | None | Only administrators can select a shared HA friend. |
| Share states (`entities`) | None | Up to 50 numeric sensors, binary sensors or supported devices per friend. Everyone in the receiving home can see their states. |
| Also allow control (`controls`) | None | Select individual devices again to allow this household to switch them. Clear this field to keep sharing states only. |
| Allow HA actions and automations (`expose`) | None | In the receiving home, select incoming controls for use outside Chat. Voice assistants also require exposure in Home Assistant. |
| Share through (`until`) | Empty | Optional last day in your time zone. Clear the shared states selection to revoke sharing. |

## 4. 📱 Push to phones (with reply buttons) (`push`)

Tapping a call notification opens ChatAssistant. A quick reply sends text and declines the call. Missed-call notifications offer **Call back**. Android shows up to three buttons. On iOS, press and hold the notification to see all buttons.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Phones** (`push_targets`) | None | Selects devices with the Home Assistant Companion app. With none selected, you get no push notifications for calls. 🌍 Caller and device names may pass through Apple or Google. Anonymization is available under Privacy. |
| **Only the phones of the person called** (`push_own_user_only`) | On | For personal stations, alerts go only to selected phones belonging to the user called. Calls to all stations and stations with no signed-in user notify all selected phones. |
| **Push on** (`push_events`) | **Incoming call** and **Missed call** | Controls when an alert is sent. Missed-call alerts require the call log. |
| **Reply buttons (one per line)** (`push_replies`) | “Can’t talk right now”, “Out shopping”, “On my way”, “I’ll call you right back” | Sets the quick replies. Up to 10 lines, each with a maximum of 60 characters. |
| **Notify about Xplora messages** (`xplora_notify`) | Off | Sends alerts for new watch messages outside Echo quiet hours. The phone user must have read access to the watch chat. Alerts pause while that user has the chat open. |
| **Phones for Xplora messages** (`xplora_notify_targets`) | None | Choose phones with the Companion app separately from call alerts. With none selected, no Xplora alerts are sent to phones. 🌍 The watch name and message text may pass through Apple or Google. You can hide both under **Privacy**. |
| **Phones for messenger messages** (`messenger_push_targets`) | None | Notifies about new messenger messages. You answer right in the notification, and the reply goes back through the same messenger. Only for phones of administrators. 🌍 Name and message text pass through Apple or Google. You can hide both under **Privacy**, then there is no reply field. |
| **Messages from** (`messenger_push_modules`) | All | Chooses the messengers. Leave out those whose own app already notifies you on the phone. |
| **Groups and channels too** (`messenger_push_groups`) | Off | Off: groups only notify you when somebody mentions you. |

## 5. 📢 Echo announcements & user names (`announce`)

The preset texts are German if Home Assistant is set to German, otherwise English. Presets you have not changed follow the language; your own texts stay as they are.

Both announcement templates accept `{anrufer}` (caller), `{ziel}` (target device or everyone) and `{art}` (call type) as placeholders.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Show the user name next to the device name** (`show_user_name`) | On | Adds the signed-in Home Assistant user's name to the device name in the station list, calls, chats and transcripts. |
| **Echo devices for announcements** (`announce_echos`) | None | Selects Echo devices via Alexa Media Player to announce incoming calls while they ring. 🌍 The announcement text goes to Amazon. |
| **Text for calls** (`announce_text`) | `{art} from {anrufer} for {ziel}` | Sets the Echo announcement for calls. An empty field restores the template. |
| **Text for the house conference** (`announce_conference_text`) | `{anrufer} is starting a house conference` | Sets the Echo announcement when a house conference starts. An empty field restores the template. |
| **Quiet time from** (`announce_quiet_from`) | Empty | Starts the period when announcements and reading aloud on Echo devices and speakers are paused. Quiet time requires both a start and an end time. |
| **Quiet time until** (`announce_quiet_to`) | Empty | Ends quiet time. The period can span midnight. |
| **Announce Xplora text messages** (`xplora_announce`) | Off | Reads new Xplora watch texts aloud on the selected Echo devices outside quiet hours. 🌍 The watch name and message text may go to Amazon. Turn on anonymization under **Privacy** to hear a generic alert instead. |
| **Schedule announcement volume** (`announce_volume_enabled`) | Off | Temporarily adjusts the volume for announcements on the selected Echo devices. 🌍 Amazon receives the volume commands. |

### 📢 Announcements & names → Schedule announcement volume

**🧪 Experimental** · Enable the option and continue to the preview. You can edit the schedule and exceptions there. Select **💾 Save** when you’re done.

#### 🕒 Edit schedule (`announce_schedule`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Daytime volume** (`announce_volume_day`) | 6 | Daytime level on the Echo scale up to 10. |
| **Minimum volume** (`announce_volume_min`) | 3 | Lower limit for announcements. Cannot exceed the daytime level. |
| **First decrease at** (`announce_volume_start`) | 18:00 | Choose a time outside quiet hours. Volume drops one level then and every hour after that until it reaches the minimum. |

With these defaults, announcements play at level 5 from 6 pm, 4 from 7 pm and 3 from 8 pm. Announcements pause during quiet hours. Without quiet hours, daytime volume resumes at midnight.

With scheduling enabled, only idle, unmuted individual speakers with volume control and a volume above zero receive announcements. ChatAssistant restores the previous volume afterwards. If the connection drops, the volume may stay changed.

#### 🔕 Exceptions & Echo volume (`announce_exceptions`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Always use daytime volume** (`announce_volume_exceptions`) | None | Select audio calls, video calls, house conferences or Xplora messages to keep those announcements at each Echo’s daytime volume in the evening. Quiet hours still apply. |
| **Edit Echo** (`echo`) | None selected | Choose one of the Echo devices set up for announcements to adjust its volume. Leave this blank to return to the preview. |

#### Echo volume (`announce_echo`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Use custom levels** (`custom`) | Off | Enables separate levels for this Echo. Turn it off to remove the custom levels and restore the shared ones. All Echo devices share the same start time. |
| **Daytime volume** (`announce_volume_day`) | Shared daytime level (initially 6) | Sets this Echo’s daytime volume on a scale of 1 to 10. |
| **Minimum volume** (`announce_volume_min`) | Shared minimum (initially 3) | Limits how low this Echo’s volume drops in the evening. Choose a level between 1 and the device’s daytime level. |

## 6. 🔊 Read aloud (voice & speakers) (`read_aloud`)

You can also read unread chats and individual messages aloud on the device where the card is open.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Voice (text-to-speech)** (`read_tts_engine`) | Empty | Selects a TTS voice for regular speakers. With none selected, ChatAssistant uses Home Assistant Cloud if configured, otherwise the first available TTS voice. Echo devices use Alexa. 🌍 Cloud TTS sends the text to the provider. Local Piper keeps it on your network. |
| **Echos and speakers for reading aloud** (`read_targets`) | None | Adds Echo devices via Alexa Media Player and other media players to the list of reading destinations. These devices follow the quiet time under **Echo announcements & user names**. |
| **Long message from** (`read_long_chars`) | 300 characters | Shortens long messages when reading a batch aloud. Individual messages are read in full. Range 80 to 2,000 characters. |
| **Name the sender in groups** (`read_sender`) | On | Reads the sender's name aloud in group chats. |
| **Skip muted chats** (`read_skip_muted`) | On | Skips muted chats when reading a batch aloud. |
| **Messengers by voice (Assist)** (`voice_messages`) | Off | Send messages and have them read [through Assist](Messenger-Modules#messengers-by-voice-experimental). ⚠️ Applies to anyone who talks to an Assist device. |
| **Ask before sending** (`voice_confirm`) | On | Assist reads the message back and waits for your confirmation. |

<a name="5--doorbell-image--live-view-doorbell"></a>
<a name="7--doorbell-image--live-view-doorbell"></a>

## 7. 🔔 Doorbells and operating mode (`doorbell`)

Set up one profile per doorbell. The wizard can suggest a ring signal, event image and provider profile based on the camera.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Doorbell to configure** (`profile_action`) | **➕ Add doorbell** | Opens the camera picker for a new profile or goes directly to the form for an existing profile. |

### 🤖 Classic AI (station) (`door_assistant`)

**🧪 Experimental** · A station at the door talks to the visitor. All texts and switches are on this page and apply to all doorbell profiles.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Enable classic AI** (`door_ai`) | Off | Allows the assistant. Also select **Classic AI (station)** in the doorbell profile. |
| **Assist pipeline** (`door_pipeline`) | None | Selects local speech processing. Visits require a compatible pipeline. |
| **Take over automatically after 15 seconds (microphone and speaker)** (`auto_station`) | **Start manually** | Selects the station that starts the conversation on its own. |
| **Include a camera snapshot in the summary (also for Telegram)** (`snapshot`) | Off | Adds a picture from the doorbell camera. |
| **Telegram destination chat** (`telegram`) | **No target** | Everyone in the chat sees the transcript and quick replies. User accounts require the messenger archive to be off. 🌍 |
| **Load Telegram chats on submit without saving yet** (`load_chats`) | Off | Loads the chats of the connected Telegram account into the list and shows the form again. |
| **Allowed Telegram user IDs for groups** (`senders`) | Empty | Only these people can speak at the door from a group. |
| **Advanced → Show transcript in an HA notification for up to 24 hours** (`door_keep`) | Off | Applies when no Telegram chat is selected. |

Expandable sections for the [visit types](#visit-types) follow below.

1. Select a dedicated local Assist pipeline. Use Wyoming for recognition and speech output and Ollama with device control and tools disabled. Check that all three services run locally. Turn on **Enable classic AI**.
2. Open **Unknown visitors and default texts**. Under **Information for the door**, enter one complete public answer per line. Set up **Quick replies** the same way. Each list accepts twelve lines of up to 200 characters each. Save.
3. Open **🔔 Doorbells and operating mode** and set **Door assistant (experimental)** to **Classic AI (station)** in the doorbell profile.
4. When the doorbell rings, tap **Let AI answer** on the station **at the door** and allow microphone access. Keep the card open. It uses this browser’s microphone and speaker. A camera alone cannot provide two-way audio.

Examples for **Information for the door**

```text
Please leave parcels in front of the garage.
No advertising, please.
Contractors, please call …
```

The assistant introduces itself, listens in six-second intervals and selects a matching line. For unknown requests it offers to pass the message on. Only enter public information. The word filter can miss indirect clues about occupancy. A quick reply replaces a pending AI response. **Stop** ends the visit on all stations. Visits last at most three minutes after the assistant starts.

**Automatic takeover.** The selected station starts 15 seconds after a real ring. Keep the card open there, allow microphone access and audio playback in the browser, and choose an overlay timeout longer than 15 seconds in the doorbell profile. Answering or stopping first cancels the start. Test rings, push notifications and opening the overlay do not start a timer.

**Two-way audio.** During an AI conversation, tap **Answer** on a second registered admin station targeted by the doorbell. The assistant and transcription stop immediately. Allow microphone access. You hear the visitor first. Switch between **Speak** and **Listen**. Closing either station or losing the connection ends the conversation. Answering without a second station or before the assistant starts leaves only the camera view.

**Snapshot and transcript.** With the snapshot enabled, after the announcement and first spoken response the assistant requests a JPEG from the doorbell camera. It skips the photo on a stop request, if no image is available or if there is no summary destination. Without a Telegram chat, the transcript appears, if enabled, in an HA notification visible to all users with notification access. It expires after 24 hours or on reload or restart, whichever comes first. To send a photo via a Telegram bot, ChatAssistant temporarily saves it in an allowed media folder and deletes it after the send attempt. Without a suitable folder, the bot sends text only. ChatAssistant does not save audio.

**Optional Telegram access.** Under **Telegram destination chat**, choose an allowed Home Assistant Telegram bot chat using polling or webhooks (listed by integration entry name and chat ID), or load chats from the connected Telegram user account. User accounts require local messenger archiving to be off. Check the selected chat and choose **Telegram destination chat** under **Notification** for each relevant visit type. With **Off**, nothing is sent for that visit type.

Everyone in the chat sees one continuously updated message with the transcript, quick replies and optional photo. The direct contact can reply. For groups, enter a comma-separated list of approved residents’ numeric Telegram user IDs. Only these users can speak at the door. A bot shows buttons for the current visit type, a user account shows a numbered list. Use **Reply** on that exact message to send a number such as **1** or a short sentence. Correcting the visit type updates the available replies. Telegram has its own retention. Local deletion does not remove Telegram copies.

#### Visit types

Each visit type has its own section with **Information for the door**, **Quick replies**, **Notification** and **Push or Echo target**. **Unknown visitors and default texts** always applies. Turn on the others individually with **Enable visit type**. Under **Notification**, choose **Off**, **Ring stations**, **Telegram destination chat**, **Echo announcement** or **Mobile push**.

The assistant selects a visit type on the first match. The current type appears above the live transcript. Tap another enabled type to override the choice for this visit. Alerts already sent cannot be recalled.

| Visit type | Detection and response |
| --- | --- |
| **Appointment or physiotherapy** | Choose a calendar and enter comma-separated keywords. A keyword must occur both in speech and in the title of an appointment starting within 30 minutes either side of now. All-day events are excluded. The assistant asks the visitor to wait. Select Echo for an announcement. |
| **Parcel** | Enter courier names as keywords. Spoken parcel keywords take priority over an appointment. An optional matching label in the **Frigate label sensor** also qualifies, as does a sensor under **Shipment expected today** showing `on`, `today`, `heute` or today’s ISO date. Enter a sentence under **Public drop-off instructions** and select push for a short alert. |
| **Grocery delivery** | A keyword or the daily delivery window in HA local time is sufficient. Set both times. The window can span midnight. |
| **Personal visit** | When visitors introduce themselves with “I am …” or similar, the assistant checks HA person names and phonebook contacts. It greets matches by name and rings the target stations again by default. |
| **Unknown visitors** | Without a match, the general public replies apply. Avoid any indication of occupancy. |

Speech takes priority over sensors and time windows. For Frigate, choose an HA sensor whose state contains the current label or trained name. Only updates within 90 seconds count. For faces, also enable **Use Frigate face recognition as a hint** and list allowed trained names separated by commas. This defaults to off. A face hint alone gets a greeting without a name. There is no voice recognition. No visit type opens the door.

External routes default to off. Companion App push and Alexa Media Player announcements only send the visit type with a fixed title. Choose a target for each. Telegram sharing starts with the triggering utterance, or the next turn after a manual selection. Switching away stops sharing. The summary title also includes the visit type.

### 💬 Autonomous (doorbell): conversation flow (`door_dialog`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Doorbell** (`profile`) | No preselection | Opens the flow for this doorbell. If the list is empty, create a doorbell profile first. |

### Edit conversation flow (`door_dialog_edit`)

[Guide with examples](Autonomous-Door-Assistant#edit-and-test-the-flow)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **First step ID** (`start`) | From the default flow | Sets where the conversation begins. |
| **Repeat automatically and detect English** (`auto_repeat`) | On | Repeats the question after “Pardon?” and switches to English after “English please”. |
| **Conversation steps** (`steps`) | Default flow | List of all steps with prompt, response type and destinations. |
| **Action on submit** (`action`) | **Save** | **Test flow without devices** checks the flow without saving. **Delete custom flow and restore default** discards it. |
| **Test from step ID (empty to start)** (`current`) | Empty | Starts the test in the middle of the flow. |
| **Test answers** (`answer`) | Empty | One answer per line. An empty line stands for silence. |
| **Someone is home during the test** (`presence`) | On | Tests the path with or without someone at home. |

### Choose the camera (`doorbell_camera`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Camera** (`doorbell_camera_entity`) | No preselection | Selects the Home Assistant camera for the new profile. Detected candidates appear first. The selection prefills the next form. |

### Doorbell profile (`doorbell_edit`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Profile enabled** (`enabled`) | On for new profiles | Enables the profile. An active profile requires a camera and a valid ring signal. |
| **Doorbell name** (`name`) | Selected camera name, falling back to the entity ID | Names the profile in the card and in notifications. |
| **Provider profile** (`adapter`) | Detected provider, otherwise `generic` | Selects the generic Home Assistant integration or Eufy-specific stream preparation. |
| **Doorbell button** (`trigger_entity`) | Detected entity or empty | Choose an event entity, binary sensor, button, switch or toggle helper. Stays empty if only the button in the card rings. |
| **Ring type** (`trigger_kind`) | Detected type, otherwise `binary_sensor` | Chooses what rings: an event (`event`), a state (`binary_sensor`), a change from off to on (`switch`, `input_boolean`), a button press (`button`, `input_button`) or only the button in the card (`card`). |
| **Ring button in the card** (`card_button`) | Off | Shows the **Ring** button in the camera tab. Every signed-in user who may see the camera can ring. This camera view then has no door opener. |
| **Ring state** (`trigger_state`) | `on` | Sets the binary sensor state that triggers the doorbell. |
| **Event type** (`trigger_event_type`) | Detected event type or empty | Filters events by an exact type listed in the event entity's `event_types`. Empty accepts any event type from that entity. |
| **Camera entity** (`camera_entity`) | Previously selected camera | Sets the Home Assistant camera for live video and the fallback still image. |
| **Event image** (`image_entity`) | Detected image entity or empty | Sets the still image for the doorbell event. With no image entity, the camera supplies it. |
| **go2rtc stream name (optional)** (`stream`) | Empty | Uses an existing go2rtc stream. Empty uses the Home Assistant camera directly. |
| **Prepare stream script (optional)** (`prepare_script`) | Empty | Optionally selects a Home Assistant script to wake the stream. The script must never trigger the door release. |
| **Door opener (optional)** (`unlock_script`) | Empty | Selects a dashboard-safe script, switch, button, helper button or lock (`lock.*`). The script must handle pulse duration, safeguards and logging. A lock only opens from the card after a question, never from the push notification. Locks that ask for a code are not supported. |
| **Pulse length for switches** (`pulse_s`) | 3 seconds | Switches only, 1–10 seconds. A hardware pulse in the device is safer if Home Assistant crashes. |
| **Pull the door open instead of only unlocking** (`lock_open`) | Off | Pulls the door open with locks that support it. Otherwise the lock is only unlocked. |
| **Close overlay after** (`timeout_s`) | 45 seconds | Closes the doorbell overlay after 10 to 180 seconds. |
| **Only these stations (empty = all open stations)** (`target_stations`) | No selection, all open local stations | Limits the overlay to selected stations. The field appears when local stations are available to select. |
| **Take a picture when the doorbell rings** (`ring_picture`) | Off | Saves up to one picture per real ring, up to 50 across all doorbells. Record only your own entrance. [Pictures and delivery](Doorbell#doorbell-pictures) |
| **Messenger contacts for rings** (`ring_targets`) | None | Choose chats approved under [Contacts for automations](#-contacts-for-automations-action_contacts). After an account change, approve and select them again. 🌍 The messenger receives the text and any picture. |
| **Ring message** (`ring_text`) | Doorbell name and time | Up to 500 characters. Use `{doorbell}` for the name, `{time}` for local time, `{person}` for the approved form of address and `{visitor}` for the last known statement with transcription consent. Missing values are blank. |
| **Add a sign-in link to the door view** (`ring_link`) | Off | Save the opener first, then reopen the profile. The link to the door view carries no token and needs an external URL. 🌍 The messenger receives the external address and the door and ring IDs. |
| **Seconds between messages** (`ring_cooldown`) | 60 | Applies per doorbell to chat delivery only. Set to 0 to disable the cooldown. The shared automation rate limit still applies. |
| **Only when all selected people or groups are away** (`ring_away`) | None | If any selected person or group is home or has unknown status, chat delivery is blocked. |
| **Send from** (`ring_start`) | 00:00 | Start of the local chat delivery window. It can span midnight. |
| **Send until** (`ring_end`) | 00:00 | Delivery stops at this time. Equal start and end times allow all day. |
| **Push to phones (Companion app)** (`notify_targets`) | None | Sends doorbell alerts with a picture to Companion app devices, even when no HA page is open. The field appears when push destinations are available or already saved. 🌍 A push service may deliver the alert. |
| **"Open door" button in the push** (`notify_unlock`) | Off | Adds a door-release button to the push notification. Requires a push destination and a door-release script. The action is valid only while ringing, up to three minutes. iOS requires the device to be unlocked. |
| **Door assistant (experimental)** (`dialog_mode`) | **Off** | **Classic AI (station)** uses a station's microphone and speaker. **Autonomous (doorbell)** talks directly through a Eufy doorbell. [Autonomous door assistant](Autonomous-Door-Assistant) |
| **Listen for Eufy rings directly** (`dialog_rings`) | Off | In autonomous mode, replaces the ring entity with the signal from the Eufy WebSocket. |
| **Eufy WS URL** (`dialog_url`) | Empty | Address of `eufy-security-ws` using `ws://` or `wss://`, without credentials. |
| **Eufy doorbell serial number** (`dialog_serial`) | Empty | Selects the doorbell used for the conversation. |
| **Assist pipeline for autonomous mode** (`dialog_pipeline`) | Empty or the saved pipeline | Provides speech recognition and speech output. 🌍 Cloud services receive audio or text depending on the step. |
| **Conversation flow (experimental)** (`dialog_flow`) | **Default** | **Custom** uses the steps from **💬 Autonomous (doorbell): conversation flow**. The default applies until you save your own flow. |
| **Indoor alerts after each reply** (`dialog_targets`) | None | Selects mobile push, Echo or media players in the house. Speakers only announce when someone is home. Quiet hours apply. 🌍 Push and Echo use external services. |
| **Presence entities** (`dialog_presence`) | None | When nobody is home, the visitor can leave a message. [Message when nobody is home](Autonomous-Door-Assistant#message-when-nobody-is-home) |
| **Known faces** (`dialog_faces`, `dialog_face_names`, `dialog_face_seconds`) | None, 20 seconds | Greets people by name when an existing face recognition reports them. Only appears if there is a suitable entity. Never opens the door. [Greet known faces](Autonomous-Door-Assistant#greet-known-faces) |
| **Parcel placement approval sensor** (`dialog_delivery`) | Empty | Allows the drop-off location to be announced only for a delivery expected today. [Allow parcel drop-off](Autonomous-Door-Assistant#allow-parcel-drop-off) |
| **Ask for transcript consent** (`dialog_transcript`) | Off | Saves the text only if transcripts are enabled and the visitor explicitly says yes. Only administrators can see it. |
| **Quick replies (German)** (`dialog_replies_de`), **Quick replies (English)** (`dialog_replies_en`) | Default texts | One line per action with up to 100 characters, in this order: **I’ll be right there**, **Please leave it here** (only with delivery clearance), **Please come back tomorrow**, **I’ll take over** (not spoken). Missing lines use the default. |
| **Delete this profile** (`delete`) | Off | Appears for an existing profile and removes that profile when you save. |

## 8. 📷 Cameras (`cameras`)

Adds existing Home Assistant cameras as tabs in the card. **✏️ Edit or remove a camera** appears once a camera tab exists. [Camera tabs](Doorbell#camera-tabs)

### ➕ Add camera (`camera_add`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Camera** (`camera_entity`) | No preselection | Selects the Home Assistant camera for the new tab. |
| **Tab name (optional)** (`name`) | Empty | Sets a custom tab name. Empty uses the camera name. |
| **go2rtc stream name (optional)** (`stream`) | Empty | Uses an existing go2rtc stream. Empty uses the Home Assistant camera directly. |
| **Use as doorbell** (`use_doorbell`) | Off | Opens the second page for the ring button, door opener, stations and push phones. Turning it off disables the profile and keeps its settings. |

### ✏️ Edit or remove a camera (`camera_choose`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Camera tab** (`camera_id`) | No preselection | Opens the selected tab for editing or removal. |

### Edit camera tab (`camera_choose_edit`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Camera** (`camera_entity`) | Saved camera | Changes the Home Assistant camera for this tab. |
| **Tab name (optional)** (`name`) | Saved name or empty | Changes the tab name. Empty uses the camera name. |
| **go2rtc stream name (optional)** (`stream`) | Saved stream name or empty | Changes the go2rtc stream for this tab. Empty uses the Home Assistant camera directly. |
| **Use as doorbell** (`use_doorbell`) | Off | Opens the second page for the ring button, door opener, stations and push phones. Turning it off disables the profile and keeps its settings. |
| **Remove this tab** (`delete`) | Off | Removes the tab when you save. The camera remains available in Home Assistant. |

### Use camera as doorbell (`camera_doorbell`)

Use **Link existing profile** (`link_profile`) to select a matching profile. The remaining fields match the doorbell profile. The selected entity determines the ring type. When you select a new event entity, ChatAssistant filters for a recognised ring event if available. Check the event type in the profile if the entity also reports motion. To change the camera of a linked profile, use **Door assistant**. Removing the tab deletes only a profile created here.

## 9. 📝 Transcription (captions & voice messages) (`transcription`)

In the card, open **Settings → Calls & sound** to enable [Calls to read along](Transcription-Transcripts-and-AI#calls-to-read-along-for-hearing-loss). Large captions, the light signal and spoken replies are off by default for each account and browser.

The form shows the available speech recognition engine and its language. Open saved transcripts from **Transcript** in the call history. This also applies to landline calls with transcription enabled.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Captions in calls** (`call_transcription`) | **Home Assistant only (recommended)** | Selects the source for live captions or turns them off. **Automatic** prefers Home Assistant and falls back to the browser. **Browser speech recognition** uses the browser. 🌍 Browsers can send microphone audio to their provider. |
| **Speech-to-text engine** (`stt_engine`) | Empty | Selects the Home Assistant speech-to-text engine. Empty uses the preferred Assist pipeline or the Home Assistant default engine. 🌍 Cloud speech recognition sends audio to the provider. Locally configured Whisper processes it on your network. |
| **Language** (`stt_language`) | Empty | Sets the language, for example `de-DE`. If empty, ChatAssistant uses a matching language from the Assist pipeline or Home Assistant configuration, subject to engine support. |
| **Transcribe incoming voice messages automatically** (`voice_auto_transcribe`) | On | Transcribes incoming voice messages using the configured speech recognition engine. With automatic transcription off, start it from the message. |
| **Save call transcripts** (`save_transcripts`) | On | Saves available call transcripts as text under `/config/chatassistant/transcripts` (up to 200 files, subject to retention). Audio is excluded from transcripts. When automatic AI summaries are enabled, the assistant can analyze the text even with storage off. |
| **AI task for translation (experimental)** (`translation_agent`) | Empty | Translates messenger messages and call captions. Empty turns [live translation](Messenger-Modules#live-translation-experimental) off. 🌍 With a cloud AI, the texts are sent to its provider. |
| **Household language** (`translation_language`) | Empty | Target language, for example `en`. If empty, the language of Home Assistant is used. |
| **Translate foreign-language messages automatically** (`translation_auto`) | On | Only works with a selected AI task. Off: translate single messages from the message menu. |

## 10. 🤖 AI assistant (summaries & protocols) (`ai`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **AI assistant** (`conversation_agent`) | No selection | Sets the assistant for transcript analysis and call summaries. The list shows supported assistants without device control. 🌍 A cloud assistant sends the analyzed text to its provider. |
| **Summarise calls automatically** (`ai_summary_enabled`) | Off | Automatically summarizes available transcripts after calls using the selected assistant. 🌍 If Telegram, WhatsApp or Signal notification services are enabled under **Remote connection & room code**, they also receive the summary. |
| **Find Brainstorm suggestions automatically after saving conversations** (`brainstorm_auto_suggestions`) | Off | Automatically looks for Brainstorm suggestions after saving. The field appears when the Brainstorm integration and a supported assistant are available. Requires Brainstorm privacy mode and consent to automatic analysis. Accepting suggestions requires a private, unsynchronized category. Room calls are excluded. 🌍 With cloud AI, call data and Brainstorm categories go to the provider. |
| **Instruction for the summary** (`ai_prompt`) | Summary in 1–3 sentences, including a door visitor's reason | Sets the instruction for automatic call summaries. `{transcript}` stands for the transcript. An empty field restores the default instruction. |
| **Names and terms** (`ai_vocabulary`) | Empty | Words the AI should spell correctly in summaries, transcript evaluations, Brainstorm suggestions and the weekly review, such as family names or companies. Up to 100 entries of 60 characters each. The saved transcript stays unchanged. 🌍 With cloud AI, the whole list goes to the provider with every evaluation. [More](Transcription-Transcripts-and-AI#spelling-names-and-terms-correctly) |

## 11. 📅 Weekly review (`weekly_review`)

The review summarizes saved call transcripts from the last seven days on demand or on a schedule. 🌍 A cloud assistant sends the selected transcripts to its provider. [Weekly review](Transcription-Transcripts-and-AI#weekly-review)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Enable weekly review** (`weekly_review_enabled`) | Off | Enables the weekly review. Requires saved transcripts and a supported assistant. |
| **Day of the week** (`weekly_review_day`) | Sunday | Sets the day for the automatic review. |
| **Time** (`weekly_review_time`) | 18:00 | Sets the time for the automatic review in Home Assistant's time zone. |
| **AI assistant** (`weekly_review_agent`) | No selection | Selects the assistant for this review. The list offers supported assistants without device control. |

## 12. 📊 Call log & statistics (`statistics`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Keep a call log** (`call_log_enabled`) | On | Stores call participants, time, duration and outcome in Home Assistant. Required for the statistics tab and missed-call push alerts. |
| **Keep entries for** (`call_log_days`) | 90 days | Automatically deletes older records. A value of 0 disables time-based deletion. |
| **Who sees which calls** (`call_log_visibility`) | **Own calls only, plus all landline calls** | Controls whether users see only their own calls or all calls. Everyone in the household always sees landline calls. Administrators can always see all calls. |
| **Count messenger messages** (`message_stats_enabled`) | Off | Counts sent and received messages per chat and day for Telegram, WhatsApp, Signal, Matrix and Discord. Stores counts and chat names. Administrators can see these statistics. |
| **Statistics sensors** (`stats_sensors`) | Off | Creates sensors for call time and missed calls. With message counting enabled, it also creates a sensor for today's messages. |
| **Delete all saved entries now** (`call_log_clear`) | Off | Clears the call log, messenger message statistics and baby monitor counts once when you save. |

## 13. ✈️ Telegram (your own account) (`telegram`)

This module shows chats from your own Telegram account in the card. Get the API ID and hash under **API development tools** in the Telegram portal. [Telegram portal](https://my.telegram.org)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Telegram module enabled** (`messenger_telegram_enabled`) | Off | Enables the module. A new login requires an API ID, API hash and phone number. A valid session with the same account details can be reused. |
| **API ID** (`tg_api_id`) | Empty | Identifies the Telegram API application. Use digits only when enabling the module. |
| **API hash** (`tg_api_hash`) | Empty | Supplies the same application's API hash for Telegram login. |
| **Phone number (with country code, e.g. +49…)** (`tg_phone`) | Empty | Identifies the account to sign in to. The number must begin with a plus sign and country code. |
| **Log out and delete the session** (`tg_logout`) | Off | Ends this session on Telegram, deletes it locally and disables the module. If the connection fails, the session stays saved so you can retry. |

### Telegram login code (`telegram_code`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Login code** (`code`) | Empty | Confirms the new login with the code sent by Telegram. |

### Two-step verification (`telegram_password`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Password** (`password`) | Empty | Confirms login with the Telegram cloud password when the account requires two-step verification. |

## 14. 🟢 WhatsApp (linked device) (`whatsapp`)

The local **WAHA WhatsApp (ChatAssistant)** app provides the connection. After saving, the messenger tab shows the pairing QR code. In WhatsApp, open **Settings → Linked devices → Link a device**. WAHA uses the unofficial WhatsApp Web protocol.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **WhatsApp module enabled** (`messenger_whatsapp_enabled`) | Off | Enables the module. ChatAssistant checks its connection to the WAHA app when you enable it. |
| **WAHA app address** (`waha_url`) | detected app, otherwise `http://local-waha:3000` | Sets the WAHA app's HTTP or HTTPS address reachable from Home Assistant. With no saved address, the form proposes the installed app on HA OS (from a repository, for example `http://1a2b3c4d-waha:3000`). A saved address is never changed. |
| **WAHA app API key** (`waha_api_key`) | Empty | Authenticates ChatAssistant with WAHA when WAHA is configured with an API key. |
| **Subscribe to contact typing and presence** (`waha_subscribe_presence`) | Off | Subscribes to typing and presence updates. 🌍 This may cause your own account to appear online on WhatsApp. |
| **Log out of WhatsApp (unlink)** (`wa_logout`) | Off | Unlinks the account through the reachable WAHA app and disables the module. |

## 15. 💬 Signal (new number or linked device) (`signal`)

The local **Signal (ChatAssistant)** app provides the connection. Registering a number signs out any Signal app already using that number. When linking, the messenger tab shows a QR code after saving. Open **Settings → Linked devices** in Signal. Chat history starts with the connection.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Signal module enabled** (`messenger_signal_enabled`) | Off | Enables the module. The Signal app must be reachable through its JSON-RPC interface. |
| **Address of the Signal app** (`signal_url`) | detected app, otherwise `http://local-signal:8080` | Sets the Signal app's HTTP or HTTPS address reachable from Home Assistant. With no saved address, the form proposes the installed app on HA OS (from a repository, for example `http://1a2b3c4d-signal:8080`). A saved address is never changed. |
| **Phone number (+49…)** (`signal_number`) | Empty | Identifies the number with country code. Required for registration. Leave empty when linking. |
| **Action** (`signal_action`) | **Save only (number already registered)** | Saves the settings, registers a number by SMS or call, or starts linking by QR code. A new registration proceeds to the captcha. |

### Signal: captcha (`signal_captcha`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Captcha link** (`captcha`) | Empty | Solve the captcha through the link in the form and copy **Open Signal** into the field as a `signalcaptcha://` link. The app then requests a verification code by SMS or call. |

### Signal: verification code (`signal_verify`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Verification code** (`code`) | Empty | Confirms registration using the numeric code from the SMS or call. |
| **Profile name (visible to your contacts)** (`profile_name`) | Home Assistant | Sets the registered account's profile name visible to contacts. |
| **Signal PIN (optional, 4–20 characters)** (`pin`) | Empty | Optionally sets a 4–20 character Signal PIN to help protect the number from being registered again by someone else. |

After the code, ChatAssistant sets the profile name and the PIN separately. If both work, you are done. Otherwise the next step appears.

### Signal: name and PIN (`signal_finish`)

This step appears only if the profile name or the PIN could not be set. The number is already registered and saved at this point, even if you close the window. The field shows what did not work.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Profile name (visible to your contacts)** (`profile_name`) | Suggested: the name that could not be set | Tries again. If you clear the field, the name is skipped. |
| **Signal PIN (optional, 4–20 characters)** (`pin`) | Empty | Enter the PIN again. An empty field skips it. Without a PIN, anyone who receives an SMS for this number can take it over. If the Signal app gave no answer, it is unclear whether the PIN is set already, and the field says so. Set the same PIN again or check it in a Signal app. |

## 16. 🟩 Matrix (any homeserver, also bridges) (`matrix`)

This module shows rooms from your own account, including bridged rooms. The card cannot read or send messages in end-to-end encrypted rooms.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Matrix module enabled** (`messenger_matrix_enabled`) | Off | Enables the module using an existing session, a password login or an access token. |
| **Homeserver** (`matrix_homeserver`) | Empty | Sets the Matrix server. A full Matrix ID can supply the server when this field is empty. |
| **Matrix ID or user name** (`matrix_user`) | Empty | Identifies the account for password login. A full Matrix ID also contains the server domain. |
| **Password (only for logging in)** (`matrix_password`) | Empty | Signs in using the Matrix ID or username. The password is not stored. Leave both password and token empty to keep an existing session. Sign in again if you change accounts or homeservers. |
| **Access token (instead of a password)** (`matrix_token`) | Empty | Signs in with an existing access token, for example with single sign-on. Home Assistant keeps the token in private storage. |
| **Sign out of Matrix in ChatAssistant** (`mx_logout`) | Off | Disables the module. ChatAssistant signs out its own password sessions on the server. It removes imported tokens and older tokens of unknown origin only from local storage. |

## 17. 🎮 Discord (your own bot) (`discord`)

**🧪 Experimental** · Discord

Create a bot in the Discord Developer Portal and invite it to your server. Enable **Message Content Intent** and grant the bot access to the channels you want. For full functionality, give it permission to view channels, send messages, read message history and attach files. [Discord Developer Portal](https://discord.com/developers)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Discord module enabled** (`messenger_discord_enabled`) | Off | Enables the module for accessible text channels and direct messages to the bot. Requires a valid bot token. |
| **Bot token** (`discord_token`) | Empty | Supplies the token from the Discord Developer Portal. Empty retains the saved token and current bot. Home Assistant keeps the token in private storage. |
| **Forget the bot token** (`discord_forget`) | Off | Deletes the stored bot token from Home Assistant and disables the module. |

### 🧒 Child messenger (`child_messenger`)

[Step-by-step setup](Messenger-Modules#child-messenger)

| Field | Default | Effect and requirements |
| --- | --- | --- |
| **Child’s HA user** (`user`) | None | An account without administrator rights. |
| **Approved Telegram contacts** (`contacts`) | None | Saved contacts from the latest 200 chats. An empty selection ends sharing. |
| **Messages per contact in 10 minutes** (`limit_10min`) | 20 | 0 turns the limit off. |
| **Messages per contact in 24 hours** (`limit_24h`) | 200 | 0 turns the limit off. |
| **Parents’ phones (optional)** (`parent_phones`) | None | Only these phones receive the notice when a limit is reached. Without a selection, it appears for all users in Home Assistant. |
| **Revoke all child access** (`revoke`) | Off | Ends access when you save. |

## 18. ⌚ Xplora sharing (`xplora_access`)

Sharing requires a configured Xplora integration with an enabled message sensor in Home Assistant. Entity permissions still apply. [Xplora Watch](Xplora-Watch)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Watch and Xplora account** (`watch`) | No preselection | Selects the watch chat under the correct Xplora account. |

### Users and phone number for the selected watch (`xplora_users`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Home Assistant users** (`users`) | No additional access granted | Shares the selected watch chat with chosen active, non-system users without administrator rights. Saving an empty selection removes additional access to that watch. |
| **Phone number of the watch** (`phone`) | Empty | This number appears when you tap **Call** in the watch chat. Leave it empty if you do not call the watch. |

### 🤖 Contacts for automations (`action_contacts`)

By default, the [messenger action](Services-and-Events#chatassistantsend_messenger_message) cannot send to anyone. An administrator can open **Configure → 💬 Messengers → 🤖 Contacts for automations**, select chats and save. Check the messenger and chat ID before approving a name. All signed-in users can see approved names and IDs in the action editor.

Approvals are bound to the connected account using a local fingerprint. After switching accounts or upgrading from a version that saved approvals without a fingerprint, select the chats again while connected. Sending stays blocked until the account matches.

The list offers up to 200 recent chats per connected messenger and keeps previous selections available offline. To revoke access, deselect a chat and save. Clearing the list blocks all sends through this action. Voice messaging has its own settings.

## 19. ☎️ Landline (FRITZ!Box via the Telefon app) (`phone`)

The **Telefon (ChatAssistant)** app registers with the FRITZ!Box as an IP phone. First configure the app with your FRITZ!Box login. [Landline via FRITZ!Box](Landline-via-FRITZBox)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Use the landline** (`phone_enabled`) | Off | Enables landline calls in the card. Requires a reachable Telefon app and the same secret used there. |
| **Address of the app** (`phone_host`) | Home Assistant instance's IPv4 loopback | Sets the address of the Telefon app. If the app runs on another device, use its address and enable `listen_lan` in the app. |
| **Secret (as in the app)** (`phone_secret`) | Empty | Sets the shared secret of at least 16 characters. Empty retains the saved secret. |
| **Manager port (AMI)** (`phone_ami_port`) | 5038 | Port for the Telefon app's Asterisk Manager interface. Must match the app configuration. |
| **WebSocket port** (`phone_ws_port`) | 8188 | Port for the Telefon app's WebSocket connection. Must match the app configuration. |
| **FRITZ!Box address (phone book)** (`phonebook_host`) | Empty | Address of the FRITZ!Box for the phone book; empty = none. It supplies caller names and search results when dialing, refreshes every six hours and retains the last results if the connection fails. |
| **FRITZ!Box user** (`phonebook_user`) | Empty | User for the FRITZ!Box phone book. In the FRITZ!Box, the user needs permission for settings or for voice messages, faxes, FRITZ!App Fon and the call list. |
| **FRITZ!Box password** (`phonebook_password`) | Empty | Password for the FRITZ!Box phone book. Empty retains the saved password. |
| **CardDAV URL (without FRITZ!Box)** (`carddav_url`) | Empty | Sets the URL of a CardDAV address book for contact search, including when no FRITZ!Box phone book is configured. Use an address with `https://`; with `http://` the user and password cross the network unencrypted. ChatAssistant only sends them to this server (with iCloud also to other iCloud servers). If the address redirects elsewhere, even just from `http://` to `https://`, enter the target address instead. |
| **CardDAV user / email** (`carddav_user`) | Empty | Username or email address for the CardDAV account. |
| **CardDAV password / app password** (`carddav_password`) | Empty | Password or app-specific password required by the CardDAV provider. Empty retains the saved password. |

### 🤵 Phone doorman (`phone_guard`)

Appears once the landline is switched on. Takes calls nobody answers and sends you a summary. **Check yourself first whether you may legally use it.** [How it works and notes](Landline-via-FRITZBox#phone-doorman)

| Option | Default | Effect |
|---|---|---|
| **Use the phone doorman** (`enabled`) | Off | Can only be switched on after confirming the notes. The phone app must run on the same Home Assistant. |
| **Assistant** (`pipeline`) | Empty | Assist pipeline in German or English with speech recognition, a voice and an AI without device control. 🌍 With cloud services, what callers say goes to their providers. |
| **Takes the call after (seconds)** (`delay`) | 25 | 10 to 60 seconds. |
| **I have read the notes …** (`confirmed`) | Off | Needed the first time you switch it on. |

## 20. 🌐 Remote connection & room code (advanced) (`remote`)

For fixed partner connections, fixed room codes and your own TURN server. You can create friend invitations directly in the card. [Friends and remote connections](Friends-and-Remote-Connections)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Allow friends in the home network** (`friend_origins`) | Empty (off) | Admins only. Enter one HTTPS host per entry, with port (default 443). Both sides must allow each other. Paths, HTTP, wildcards and networks are refused. Only friend requests can use these grants. |
| **Turn on fixed partner connection** (`remote_enabled`) | Off | Enables a fixed connection to another Home Assistant instance without an invitation code. |
| **Connection type** (`remote_provider`) | Nabu Casa or detected from your own external URL | Sets how to reach the partner. Available options are Nabu Casa, Cloudflare Tunnel, Tailscale and a custom URL. |
| **Partner name** (`remote_name`) | `Buddy (remote)` | Names the fixed partner in the station list. |
| **Partner address** (`remote_url`) | Empty | Address where the partner's Home Assistant can be reached, with `https://`. For a new address, `http://` only works with an IP address from the home network or Tailscale, not with a name. An `http://` address that is already saved keeps working. |
| **Shared key** (`shared_secret`) | Empty | Authenticates the fixed connection. Both sides enter the same key. |

### Own addresses

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Own Nabu Casa or remote access address** (`my_nabu_url`) | Detected Nabu Casa address, otherwise empty | Sets your externally reachable address so friends can connect to you. |
| **Further own addresses (one per line)** (`my_extra_urls`) | Empty | Adds other reachable addresses, such as a Tailscale address or a custom domain, one per line. |

### Fixed room code

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Room code** (`room_id`) | Empty | Connects participants using the same fixed code, including people without their own Home Assistant instance. 🌍 The PeerJS signaling service receives the code and connection data. |
| **Room partner name** (`room_name`) | `Buddy (room)` | Names the room partner in the station list. |

### Cloudflare Access

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Client ID (service token)** (`cf_client_id`) | Empty | Client ID for the Cloudflare Access service token when the partner is behind Cloudflare Access. |
| **Client secret (service token)** (`cf_client_secret`) | Empty | Client secret for the same service token used to connect to the partner. |

### TURN server & difficult networks

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **TURN server** (`turn_server`) | Empty | Sets a TURN relay for audio and video. The address starts with `turn:` or `turns:`. |
| **Username** (`turn_username`) | Empty | Username for static TURN credentials. Unused when a TURN secret is set. |
| **Password** (`turn_password`) | Empty | Password for static TURN credentials. Unused when a TURN secret is set. |
| **TURN secret (recommended)** (`turn_secret`) | Empty | Generates temporary TURN credentials valid for 12 hours. Must match the TURN server secret, for example coturn's `static-auth-secret` with `use-auth-secret` enabled. |
| **Polling mode for lines without port forwarding** (`asymmetric_reverse`) | Off | Makes your Home Assistant poll a reachable partner when your connection cannot accept incoming connections. |

### Call alerts via Home Assistant services

These fields use existing Home Assistant services for call alerts and visitor photos. Set up chat modules in their own menu entries.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Push service for calls** (`notify_service`) | Empty | Selects an existing notify service for calls. |
| **Alert via Telegram bot** (`telegram_enabled`) | Off | Sends call alerts through the configured Telegram bot integration. |
| **Telegram chat ID** (`telegram_chat_id`) | Empty | Limits alerts to a chat ID. Empty uses all chats authorized in the Telegram bot integration. |
| **Send visitor photo to Telegram** (`telegram_send_snapshot`) | On | 🌍 Sends an available visitor photo when Telegram bot alerts are enabled. |
| **Alert via WhatsApp notify** (`whatsapp_enabled`) | Off | Sends call alerts through a configured WhatsApp notify service. |
| **WhatsApp service** (`whatsapp_notify_service`) | `notify.whatsapp` | Sets the Home Assistant service for WhatsApp alerts. |
| **WhatsApp recipient** (`whatsapp_recipient`) | Empty | Sets the destination, if required, in the format expected by the WhatsApp notify service. |
| **Send visitor photo to WhatsApp** (`whatsapp_send_snapshot`) | On | 🌍 Sends an available visitor photo when WhatsApp alerts are enabled. |
| **Alert via Signal notify** (`signal_enabled`) | Off | Sends call alerts through a configured Signal notify service. |
| **Signal service** (`signal_notify_service`) | `notify.signal` | Sets the Home Assistant service for Signal alerts. |
| **Signal recipient or group** (`signal_recipient`) | Empty | Sets the recipient or group, if required, in the format expected by the Signal notify service. |
| **Send visitor photo to Signal** (`signal_send_snapshot`) | On | 🌍 Sends an available visitor photo when Signal alerts are enabled. |

## 21. 🛡️ Privacy & data retention (`privacy`)

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Servers for connection setup (STUN/TURN)** (`ice_privacy_mode`) | **Without Google STUN (Cloudflare & HA TURN only — recommended)** | Selects servers used to establish connections. 🌍 Public STUN servers learn your public IP address. Local mode uses your own TURN server when needed. The all-servers mode includes Google STUN. |
| **Behavior when status is Away** (`away_behavior`) | **Ring silently (show on screen without ringtone)** | Shows calls without a ringtone when your status is **Away**, or automatically declines them. |
| **Automatic visitor snapshot when answering video calls** (`auto_snapshot_on_call`) | Off | Automatically saves a visitor snapshot when you answer a video call. Manual capture is still available. |
| **Keep visitor snapshots for** (`snapshot_retention_days`) | 14 days | Deletes older visitor snapshots. A value of 0 disables time-based deletion. |
| **Keep call transcripts for** (`transcript_retention_days`) | 30 days | Deletes older saved call transcripts. A value of 0 disables time-based deletion. |
| **Hide call summaries in HA sensor** (`summary_sensor_privacy`) | Off | Hides caller names and AI summaries from the Home Assistant sensor and its attributes. |
| **Anonymize Echo announcements & push notifications** (`anonymize_notifications`) | Off | Removes caller and target names from Echo announcements and push notifications. For incoming Xplora messages, a generic alert replaces the watch name and message text. Baby monitor alerts on phones, Echo and Xplora omit device names. |
| **Send messenger read receipts** (`messenger_send_read_receipts`) | Off | 🌍 Sends read receipts to chat partners on supported messenger modules. |
| **Send messenger typing indicators** (`messenger_send_typing`) | Off | 🌍 Shows chat partners when you are typing on supported messenger modules. The draft stays local. |
| **Archive messenger chats in SQLite database** (`messenger_archive_enabled`) | Off | Stores incoming, outgoing and viewed messenger messages locally in `.storage/chatassistant_archive.sqlite3` for history and search. |
| **Keep archived messenger history for** (`archive_retention_days`) | 0 days | Deletes older messages from the SQLite archive. A value of 0 disables time-based deletion. |
| **Delete all saved snapshots now** (`clear_snapshots_now`) | Off | Deletes all visitor snapshots once when you save. |
| **Delete all saved transcripts now** (`clear_transcripts_now`) | Off | Deletes all saved call transcripts once when you save. |
| **Clear SQLite message archive now** (`clear_archive_now`) | Off | Clears the local SQLite message archive once when you save. |
| **Save direct chat history on Home Assistant** (`direct_chat_history`) | On | Stores direct chat history on Home Assistant. History survives restarts and is linked to your user. |
| **Request strict end-to-end encryption by default** (`direct_chat_e2ee_default`) | Off | Requests strict end-to-end encryption by default in direct chats. When both sides agree, history is stored only as ciphertext encrypted in the browser. |
| **Fetch local link previews** (`link_preview`) | On | Fetches the title, description and any available thumbnail for public links in messenger chats. 🌍 Home Assistant contacts the public destination and skips addresses on the home network. [Local link previews](Messenger-Modules#local-link-previews) |
| **Delete all saved direct chat histories now** (`clear_direct_chats_now`) | Off | Deletes all direct chat histories stored on this Home Assistant instance once when you save. |

## 22. 👤 Allowed areas per user (`user_access`)

Decide what a user may use in ChatAssistant, for example only **Chat** and **Xplora watches** for a child. Everything else disappears from the card and is also refused by Home Assistant. The user cannot change this.

First choose the user. 🔒 marks users who are already restricted. Administrators can always use everything and are not listed.

| Field | Default | Effect and prerequisites |
| --- | --- | --- |
| **Restrict this user** (`restricted`) | Off | Off: the user can use everything. On: only the selected areas are allowed. |
| **Allowed areas** (`areas`) | All | With nothing selected, only the settings of the own device remain. |

| Area | Includes |
| --- | --- |
| **Chat** | Direct chats with other stations and with friends |
| **Calls, video, conference, ring all and friends** | Making and receiving calls, house conference, room code, screen sharing and the chat during a call |
| **Landline** | Phone calls, phone book and missed landline calls |
| **Xplora watches** | Chat and overview of the watch. It also needs the release under [Xplora sharing](#18--xplora-sharing-xplora_access). |
| **Baby monitor and noise guard** | Sending and watching |
| **Cameras and doorbell** | Camera tabs, rings at the door, QR doorbell and door opener |
| **Call log, protocols and statistics** | The tabs **Calls**, **Protocols** and **Statistics** |
| **Children's messenger** | The Telegram contacts released under **Child messenger** |

**Good to know**

- **Effective at once.** A change also applies to open cards. A running call ends if calls are no longer allowed.
- **Calls to this user.** If calls are blocked, nothing rings there. Others see no call button for that station, and ring all skips it.
- **Always available.** Device name, **Do not disturb**, **Silent**, ringtones and the export of the own data stay allowed.
- **The login counts.** A wall tablet has the rights of the user who is signed in there.
- **Actions and scripts.** The limits also apply to the [actions](Services-and-Events#actions-and-restricted-users) of ChatAssistant.

> [!IMPORTANT]
> This only restricts ChatAssistant, not the entities, cameras and dashboards of Home Assistant itself. Push messages about calls, the landline and the QR doorbell skip phones whose user may not use the area. Other messages, for example from the baby monitor, a doorbell with a camera, your own automations and Echo announcements, still go to the devices chosen there.
