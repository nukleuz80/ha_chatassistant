🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Dienste-und-Ereignisse)

Reference for the Home Assistant actions (`chatassistant.*`) and their bus events.

## Services (`chatassistant.*`)

### Actions and restricted users

If you restricted a user under [Allowed areas per user](Settings#22--allowed-areas-per-user-user_access), this also applies to these actions:

| Action | What the user needs |
| :--- | :--- |
| `call` | Area **Calls, video, conference, ring all and friends**, and `caller_id` must be an own station |
| `generate_summary` | Area **Calls, video, conference, ring all and friends**, **Landline** or **Call log, protocols and statistics** |
| `search_transcripts` | Area **Call log, protocols and statistics** |
| `set_dnd`, `set_quiet`, `set_presence` | Own station, not for the whole home |
| All others | Administrator, as for every user |

- **Own station:** a device currently connected with this user.
- **Scripts:** If the user starts a script directly, the limits also apply inside it.
- **Automations:** They run without a user and may do everything, even if the user operated the trigger, for example a switch.

### `chatassistant.call`

Asks a local dashboard station to initiate a call to a target station or to all stations (`all`).

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `caller_id` | Yes | – | Local station ID initiating the call |
| `target_id` | Yes | – | Target station ID or `'all'` for ring-all |
| `call_mode` | No | `video` | `video` or `audio` |

```yaml
action: chatassistant.call
data:
  caller_id: hallway_tablet
  target_id: all
  call_mode: video
```

*(Note: Raises `ServiceValidationError` if `caller_id` is offline, already in a call/conference, or equals `target_id`.)*

---

### `chatassistant.babyphone`

**🧪 Experimental** · Administrators only. The local station must be open with camera and microphone permission. To stop, send just `station_id` and `active: false`.

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `station_id` | Yes | – | Camera station ID |
| `active` | Yes | – | Start or stop |
| `detect` | No | `[baby]` | Combine any sounds, at least one profile |
| `profiles` | No | `{}` | Settings by profile, see below |
| `priority` | No | `[]` | Priority for simultaneous hits, e.g. `[baby, cat]` |
| `targets` | No | `[]` | Connected local stations for video, audio and ringing |
| `dark` | No | `false` | Dim the display except for status and controls |
| `listener_warning` | No | `true` | Report when the live view on the last parent device breaks off |
| `sensitivity` | No | 60 | 1–100, volume alert sensitivity if YAMNet fails |
| `cry_prefilter` | No | `auto` | 1–100, higher values pass quieter sounds to YAMNet |
| `cry_sensitivity` | No | `medium` | Cry detection with `low` (0.30), `medium` (0.20) or `high` (0.15) |
| `duration` | No | 2 | Minimum duration in seconds (1–30, at least 2 for crying) |
| `cooldown` | No | 60 | Alert interval in seconds (5–3600) |
| `phones` | No | `[]` | List of external push services starting with `mobile_app_` without `notify.` |
| `echo` | No | `[]` | List of media players for Alexa announcements |
| `watch` | No | – | Xplora message sensor for a text alert |

With `auto`, cry detection measures the first 25 seconds of audio. The pre-filter starts at 80, then stays at twice the median RMS (about 6 dB above ambient, minimum 0.0001 RMS). For a fixed value, disable automatic calibration in the card or set 1–100 in YAML. The volume alarm is independent.

The baby monitor requests mono without echo cancellation, noise suppression or automatic gain control. The status shows the settings reported by the browser (`?` means unknown). On `OverconstrainedError` it retries with browser defaults.

```yaml
action: chatassistant.babyphone
data:
  station_id: nursery_tablet
  active: true
  targets: [parent_phone, living_room]
  dark: true
```

#### Sound monitor (experimental)

Check the sounds to detect in the card. All profiles share the pre-filter and one local YAMNet inference per window. Only `baby` uses personal cry detection, feedback and the fallback volume alert.

- `dog` detects barking, howling, whimpering and growling. `cat` covers meowing, purring, hissing and caterwauling.
- `mouse` covers the entire “Rodents, rats, mice” class. `alarm` includes smoke detectors, glass, shattering and screaming. False alerts and missed sounds are possible.
- `custom` requires `classes` with zero-based YAMNet indices from `yamnet_label_list.txt` inside the bundled model. For example, `[70, 78]` means barking or meowing.

Each profile uses its highest class score. `min_score` (0.001–1) overrides the default 0.20 threshold or the baby's `cry_sensitivity`. For simultaneous hits in `priority`, the first matching profile wins. Unlisted profiles run independently.

Profiles inherit `duration`, `cooldown`, `targets`, `phones`, `echo` and `watch` unless overridden. Each `targets`, `phones` or `echo` list accepts up to 20 entries. Use `[]` to clear a list. Every selected target station can access the session's video and audio. External destinations are off by default. Set `frigate` to an audio binary sensor. With a sensor, `mode: trigger` defaults to alerting on a rising edge even when the camera sleeps. Use `confirm` to require an `on` state for local hits or `off` to disable Frigate. The integration-wide Frigate setting applies only to Baby.

```yaml
action: chatassistant.babyphone
data:
  station_id: living_room
  active: true
  detect: [dog, cat, mouse]
  profiles:
    dog:
      min_score: 0.35
      duration: 3
      cooldown: 600
      targets: [hall_tablet]
    cat:
      frigate: binary_sensor.example_cat_audio
      mode: confirm
    mouse:
      duration: 1
```

All six profiles have permanent binary sensors enabled by default. Profile selection controls only sound detection. Manually disabled sensors stay disabled.

An enabled sensor stays available and `off` when no session is running. During a session it stays `on` for five seconds after the last hit, independently of notification cooldown. Attributes show the source (`source`), minimum score (`score`) and matching seconds in the detection window (`duration`). Frigate provides only the source. Adapt the sensor ID for this example of five minutes of barking while nobody is home.

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.chatassistant_hub_dog_detected
    to: "on"
    for: "00:05:00"
conditions:
  - condition: state
    entity_id: zone.home
    state: "0"
actions:
  - action: persistent_notification.create
    data:
      message: "The dog has been barking for five minutes."
```

---

### `chatassistant.babyphone_retrain`

Administrators only, no fields. Home Assistant trains crying and dogs separately and locally, after every 40 new windows or on demand. Dogs need three confirmed alerts and three false alarms, and learn a small correction to the dog classes of YAMNet. For crying: It needs at least two reports. The latest report and every fifth earlier report are reserved for validation. Training starts from and stays anchored to the bundled weights. If validation loss increases, the camera keeps the previous weights and displays a notice.

```yaml
action: chatassistant.babyphone_retrain
```

The first rating counts. Open alerts can be rated until the same device starts again. For each alert, the camera sends feature vectors (1,024 numbers per window) over the authenticated WebSocket. Home Assistant keeps them in memory, stores only rated ones locally in `.storage` and drops the oldest beyond 2,000 examples per sound. No audio is saved. Features never go to AI services or third parties. Diagnostics include only counts by label, the last training time and validation result (`accepted`, `rejected` or `insufficient`). If NumPy is missing, diagnostics report `unavailable` and detection continues with the previous weights.

### `chatassistant.babyphone_reset`

Administrators only. Deletes examples, validation results and personal weights for all rooms. `sound: baby` or `sound: dog` limits this to crying or dogs, without it both are deleted. Cameras resume using the bundled weights. The same action is available in the fine-tuning of the baby monitor.

```yaml
action: chatassistant.babyphone_reset
data:
  sound: dog
```

---

### `chatassistant.set_dnd`

Enables or disables Do Not Disturb mode for a connected local station.

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `station_id` | Yes | – | Target station ID |
| `dnd` | No | `true` | `true` = DND on, `false` = off |

```yaml
action: chatassistant.set_dnd
data:
  station_id: bedroom_tablet
  dnd: true
```

---

### `chatassistant.reload_cards`

Administrators can request a page reload on local stations running an older card. [Reload stations remotely](Troubleshooting-and-FAQ#reload-stations-remotely) explains how tabs wait and when a manual reload is needed.

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `stations` | No | All connected outdated stations | 1–200 distinct local station IDs. An unknown ID cancels the entire request. |

```yaml
action: chatassistant.reload_cards
data:
  stations: [wall_tablet]
response_variable: result
```

Omit `data` to request all outdated stations. The optional `result.stations` maps each ID to its immediate status. The action returns before the pages finish reloading. Follow progress under **Stations**.

| Status | Meaning |
| :--- | :--- |
| `sent` | Request sent, awaiting a reply |
| `waiting` | The tab is waiting for five idle seconds |
| `reloading` | Reload in progress |
| `failed` | The attempt failed or the tab could not save its marker |
| `current` | The card is already up to date |
| `offline` | Known station unavailable, no request queued |

---

### `chatassistant.set_quiet`

Turns **Quiet mode** on or off for a station (works even while the station is offline).

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `station_id` | Yes | – | Station ID |
| `duration` | No | `always` | `1h`, `8h`, `morning` (until 7 am), `always`, or `off` |
| `minutes` | No | – | Custom duration in minutes (`1`–`10080`), overrides `duration` |

```yaml
action: chatassistant.set_quiet
data:
  station_id: kids_tablet
  duration: morning
```

---

### `chatassistant.set_presence`

Sets the presence status for the whole home or one station. With `invisible` friends do not see you online and incoming calls are rejected.

| Field | Required | Description |
| :--- | :--- | :--- |
| `presence` | yes | `online`, `away`, `dnd` or `invisible` |
| `station_id` | no | One local station; empty = whole home |
| `duration` | no | `1h`, `8h`, `morning` (until 7 am), `always` *(default)* or `off` (back to online) |
| `minutes` | no | Custom duration in minutes (1–10080), replaces `duration` |

```yaml
action: chatassistant.set_presence
data:
  presence: away
  duration: 8h
```

### `chatassistant.read_unread`

Reads unread messenger chats on an Echo or speaker and marks them as read afterwards (only locally without read receipts). Administrators only. Voice and speakers: *Configure → 🔔 Notifications & announcements → 🔊 Read aloud*.

| Field | Required | Description |
| :--- | :--- | :--- |
| `target` | yes | Echo (Alexa Media Player) or another `media_player` |
| `modules` | no | Only these messengers (`telegram`, `whatsapp`, `signal`, `matrix`, `discord`); empty = all |
| `include_muted` | no | Muted chats too (default `false`) |
| `mark_read` | no | Mark as read afterwards (default `true`) |
| `max_chats` | no | At most this many of the newest chats (1–30, default 10) |
| `ignore_quiet` | no | Even during the quiet hours from "Announcements" (default `false`) |

```yaml
# Read unread Telegram and WhatsApp chats in the kitchen when you get home
action: chatassistant.read_unread
data:
  target: media_player.echo_kitchen
  modules: [telegram, whatsapp]
  max_chats: 5
```

### `chatassistant.send_messenger_message`

Sends text, a camera picture or both to approved chats. Automations and scripts may send without a user context. If a user context is present, the user must be an administrator.

| Field | Required | Description |
| :--- | :--- | :--- |
| `messenger` | yes | `whatsapp`, `telegram`, `signal`, `matrix`, `discord` or `playstation` |
| `contact` | yes | 1–20 approved chats. Pick from the list or enter a saved name or chat ID. IDs take precedence. Enter names with the same punctuation and emoji. Letter case is ignored. For a name that looks like a chat ID, use the picker. |
| `message` | unless sending a picture | Up to 4,096 characters, including the rendered result of any template |
| `camera_entity` | no | Current JPEG or PNG snapshot up to 5 MiB, subject to the messenger’s own limit |

- **Approve recipients first** under [Contacts for automations](Settings#-contacts-for-automations-action_contacts). Sending is off by default. All signed-in users can see approved names and IDs. The editor saves each choice as `messenger:chat_id`. It must match the selected messenger. Manually entered recipients need the same approval.
- **Before sending**, the action checks all recipients and obtains the picture once. Ambiguous names, an unavailable messenger, missing text and picture, or an invalid snapshot stop the whole batch. Matrix requires a joined room confirmed to be unencrypted.
- The action skips **duplicate recipients** and continues after individual failures. Errors identify failed, partially sent or unconfirmed deliveries by their position in the input list, starting at 1. Check delivery before resending. The action never retries an uncertain send.
- The **rate limit** allows 20 delivery attempts per rolling minute across all calls. Each Discord text part counts separately. Discord captions are limited to 2,000 characters. PlayStation accepts pictures up to 1 MiB and sends the text separately.
- The **internal service call event** contains only the messenger as input. The action keeps the message, recipient and camera out of background service error logs. Automation definitions and traces may still contain private data. Python callers should pass a fresh data dictionary for each call because validation removes the private fields in place.

```yaml
action: chatassistant.send_messenger_message
data:
  messenger: telegram
  contact: Family group
  message: "The washing machine is done."
response_variable: sent
```

The optional response lists `messenger`, `chat_id` and `message_id` per chat under `messages`. The ID refers to the last part with an ID and is empty if the messenger returned none. Open cards display each part with an ID immediately. See [Automations and Examples](Automations-and-Examples#8-washing-machine-done-as-a-messenger-message).

### `chatassistant.send_broadcast_message`

Injects an external text message (max 2000 chars) into the in-call chat drawer of all connected local stations.

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `message` | Yes | – | Message text (1–2000 characters) |
| `sender` | No | `System` | Sender display name (max 64 characters) |
| `platform` | No | `system` | Badge type: `whatsapp`, `signal`, `telegram`, or `system` |

```yaml
action: chatassistant.send_broadcast_message
data:
  message: "Courier is at the front gate!"
  sender: "Gate Sensor"
  platform: system
```

---

### `chatassistant.announce_with_replies`

Sends an announcement with reply buttons to selected phones, and to stations and Echo devices if you want. Administrators only.

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `message` | Yes | – | Announcement, up to 300 characters |
| `phones` | Yes | – | 1–20 companion apps, e.g. `mobile_app_example` (without `notify.`) |
| `replies` | No | “Coming”, “5 minutes”, “On my way” | 1–3 buttons with up to 60 characters each |
| `stations` | No | `[]` | Station IDs for an additional chat message without buttons |
| `echoes` | No | `[]` | Echo devices that read the announcement. They do not count as replies. |
| `timeout` | No | 30 | Waiting time in seconds (1–300) |

```yaml
action: chatassistant.announce_with_replies
data:
  message: "Dinner is ready!"
  phones: [mobile_app_example]
  timeout: 60
response_variable: replies
```

The response contains `announcement_id`, `answered`, `total` and `counts` in button order. Each reply also fires the `chatassistant_announcement_progress` event. The first reply per phone counts.

### `chatassistant.search_transcripts`

Searches your stored call transcripts locally. You only find transcripts your account can also see in the card.

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `query` | Yes | – | Text within one line, 1–100 characters, not case-sensitive |
| `limit` | No | 10 | Maximum number of calls (1–30), newest first |

```yaml
action: chatassistant.search_transcripts
data:
  query: "plumber"
response_variable: matches
```

Home Assistant passes the search text on in the `call_service` event, so do not search for confidential details.

---

### `chatassistant.transcribe`

Transcribes an audio file or a messenger voice message via Home Assistant STT and returns the text in `response_variable` (`SupportsResponse.ONLY`).

| Field | Required | Description |
| :--- | :--- | :--- |
| `file` | *(either `file` or `message_id`)* | Path to recording (max 20 MB; allowed in `/media`, `/config/www`, and `allowlist_external_dirs`) |
| `module` | *(with `message_id`)* | `telegram`, `whatsapp`, `signal`, `matrix`, or `discord` via YAML |
| `chat_id` | *(with `message_id`)* | Messenger chat ID |
| `message_id` | *(either `file` or `message_id`)* | Voice message ID |
| `language` | No | Language code like `en-US` (empty = default from settings) |

```yaml
action: chatassistant.transcribe
data:
  file: /media/doorbell/message.ogg
  language: en-US
response_variable: result
# File response: result.text, result.engine, result.language
# Messenger response: result.text
```

---

### `chatassistant.generate_summary`

Triggers an AI summary via the configured conversation agent for any text.

The action raises an error if the text is blank, AI summaries are disabled, or the summary cannot be generated.

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `text` | Yes | – | Transcript or voicemail text |
| `caller` | No | `Besucher` | Caller display name |

```yaml
action: chatassistant.generate_summary
data:
  text: "Left the parcel in the garage."
  caller: "DHL Courier"
```

---

### `chatassistant.test_doorbell`

Administrators can simulate a ring on an enabled doorbell profile. Omit `profile_id` to use the first enabled profile. `push` defaults to `true`. Set it to `false` to test the display without sending mobile notifications. Filter automations on `action: ring` to skip test rings.

The optional response includes `profile`, the number of stations reached in `stations`, and one entry per push target in `push`. The `result` is `sent` when Home Assistant accepts the request, `missing` when the notify action is unavailable, or `failed` when the send attempt fails. For `failed`, `error` contains the exception type. The action continues with the remaining push targets. With `push: false` or no configured targets, `push` is an empty list.

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `profile_id` | No | – | Doorbell profile ID (empty = first enabled profile) |
| `push` | No | `true` | `true` = send mobile push notifications, `false` = test display only |

```yaml
action: chatassistant.test_doorbell
data:
  push: false
response_variable: doorbell_test
```

### `chatassistant.door_talkback_test`

Speaks a test phrase outside through the Eufy doorbell, without ringing or sending notifications. Administrators only. The doorbell profile must be set to **Autonomous (doorbell)**.

| Field | Required | Description |
| :--- | :--- | :--- |
| `text` | Yes | Up to 300 characters and 30 seconds |
| `profile_id` | *(with several autonomous profiles)* | Doorbell profile ID |
| `variant` | No | Sound variant, `standard` by default. The action editor explains the other audio fields. |

```yaml
action: chatassistant.door_talkback_test
data:
  text: "This is a test."
```

---

### `chatassistant.door_camera_audio_test`

Measures speaker startup (`time_to_first_audio_s`), camera stream delay (`stream_delay_s`), acoustic echo tail (`echo_tail_s`), and stream startup time (`stream_start_s`) on a configured Reolink camera without saving recordings. Administrators only. Requires a response variable.

| Field | Required | Description |
| :--- | :--- | :--- |
| `camera_entity` | Yes | Camera entity configured in ChatAssistant |
| `text` | No | 1 to 300 characters; defaults to a short sentence in the home language |
| `repeat` | No | Number of measurements (1 to 5, default 3) |

```yaml
action: chatassistant.door_camera_audio_test
data:
  camera_entity: camera.example_door
  repeat: 3
response_variable: result
```

---

### `chatassistant.door_flow_get`, `door_flow_set`, `door_flow_reset`

Read, save or discard the [custom conversation flow](Autonomous-Door-Assistant#edit-and-test-the-flow) of a doorbell. Administrators only. For manual editing, the form in the integration options is easier.

| Field | Action | Description |
| :--- | :--- | :--- |
| `profile_id` | all, required | Doorbell profile ID from `chatassistant_doorbell_event` |
| `revision` | `set`, `reset` | Revision from `door_flow_get`. Prevents overwriting changes made in the meantime. |
| `flow` | `set`, required | Object with `schema: 1`, `start` and `steps` |

`door_flow_get` returns `flow`, `revision` and `custom` and needs a response variable.

---

### `chatassistant.door_decision`

Answers a pending question from the autonomous door assistant or ends the conversation with a quick reply. Administrators only. Never opens a door.

| Field | Required | Description |
| :--- | :--- | :--- |
| `session` | Yes | Session from `chatassistant_door_step` or `chatassistant_door_decision` |
| `answer` | *(either `answer` or `reply`)* | `true` for yes, `false` for no |
| `reply` | *(either `answer` or `reply`)* | `coming`, `leave`, `tomorrow` or `takeover`, see [Reply from your phone](Autonomous-Door-Assistant#reply-from-your-phone) |

---

### `chatassistant.weekly_review`

Administrators can run the enabled [weekly review](Transcription-Transcripts-and-AI#weekly-review) on demand. The action has no input fields and requires a response variable. The result has `period_start`, `period_end`, `transcript_count`, `summary` and `open_points`. Each open point has `text`, `in_brainstorm` and `brainstorm_category`.

```yaml
action: chatassistant.weekly_review
response_variable: review
```

## Native Bus Events

### `chatassistant_call_event`

Fired on intercom call lifecycle events and saved transcripts:

| `action` | Typical Fields | Meaning |
| :--- | :--- | :--- |
| `incoming_call` | `caller_id`, `caller_name`, `call_mode`, optional `callee_id`, `callee_name`, `is_remote` | Incoming 1:1 or remote call |
| `broadcast_incoming_call` | `caller_id`, `caller_name`, `call_mode` | Incoming ring-all broadcast call |
| `call_connected` | `caller_id`, `callee_id`, `call_mode` | Call accepted |
| `call_rejected` | `caller_id`, `callee_id`, `reason` | Call rejected (e.g., `busy`, `dnd`, `declined`) |
| `call_ended` | `station_id`, `peer_id`, `reason` | Call ended |
| `transcript_saved` | `lines` | Call transcript saved to disk |

### `chatassistant_phone_event`

This event reports calls and connection issues. If the Telefon app is unreachable via AMI for two minutes, ChatAssistant emits `ami_unreachable` as both `action` and `reason` and creates a repair issue. Reconnection triggers `ami_recovered`. These events omit call details.

| Field | Values / Example |
| :--- | :--- |
| `action` | `incoming`, `outgoing`, `answered`, `ended`, `hold`, `unhold`, `transferred`, `transferred_in`, `assistant`, `fritz_unreachable`, `fritz_recovered`, `ami_unreachable`, `ami_recovered` |
| `direction` | `in` or `out` |
| `number` | Phone number |
| `name` | Contact name (from FRITZ!Box phone book or caller ID) |
| `station_id` | Participating station |
| `status` *(on `ended`)* | `answered`, `missed`, `declined`, `no_answer` |

Call events can include `line` and `line_label`. Transfer events include source and target stations. Line health events can include `reason` and, with multiple lines, `line`.

> [!NOTE]
> The Home Assistant recorder stores events including phone numbers in the database. Exclude `chatassistant_phone_event` in `recorder:` if you do not want numbers recorded.

### `chatassistant_door_unlock_requested`

Fired when someone taps `[🔓 Open front door]` (`/ca_door`) in Telegram *(only active when `telegram_chat_id` is configured in ChatAssistant options)*:
* Fields: `source` (`"telegram"`), `chat_id`, `user_id`

### `chatassistant_doorbell_event`

- `action: ring` for a real ring, `test_ring` for a simulated ring. Fields include `profile_id`, `profile_name`, `adapter`, `ring_entity`, `camera_entity`, `stations` and `push_targets`.
- `action: push` reports a send attempt for a target. Fields include `profile_id`, `profile_name`, `target`, `result`, `error` and `test`. A successful handoff means Home Assistant accepted the request.

### `chatassistant_door_sign_event`

Reports visits through the QR doorbell. `action` is `ring`, `answered`, `missed` or `message`. Other fields are `sign_id` and `sign_name`. It never contains text or data from the visitor.

> [!IMPORTANT]
> Anyone with the code can trigger this event, even from far away. Do not open a door with it.

### `chatassistant_door_step` and `chatassistant_door_decision`

Report the progress of the autonomous door assistant and pending questions to the house. Fields and a sample automation are under [Autonomous door assistant](Autonomous-Door-Assistant#events-and-indoor-decisions).

### `chatassistant_ai_summary_ready`

Fires when an AI summary is ready. The event has `caller` and `timestamp`. The [summary sensor](Entities-and-Storage#sensors) can show the summary and transcript, subject to your privacy settings.

### `chatassistant_xplora_message`

Fires when a new incoming watch message is detected. Fields are `device_id`, `direction` (`incoming`), `media_type` and `timestamp_ms`. Use the metadata to trigger an automation. See [Xplora examples](Automations-and-Examples#xplora-triggers).

### `chatassistant_messenger_call`

Fires when a WhatsApp, Telegram or Signal call starts ringing and when it ends. Fields are `state` (`ringing` or `ended`), `module`, `chat_id`, `name`, `video` and `group`. `name` is empty if WhatsApp only provides an internal ID instead of the number. `ended` follows after 60 seconds at the latest, even if the service does not report the end.

### `chatassistant_incoming_message` (incoming)

ChatAssistant listens for this event: when an automation or webhook fires it, the text appears in the chat of all running calls.
* Fields: `text` (or `message`, max 4000 characters), optional `sender` and `platform`

## Messenger WebSocket Commands

### `chatassistant/messenger/chat_info`

Returns metadata, mute/pin state, media/document/link counts, and optional member list for one chat (admin users only).

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `module` | Yes | – | Module key (`whatsapp`, `telegram`, `signal`, `matrix`, `discord`) |
| `chat_id` | Yes | – | Chat ID |

Response: `{name, kind, avatar?, description?, members?: [{id, name, admin?}], muted, pinned, counts: {media, documents, links}}`. `kind` is `direct`, `group`, or `channel`. `members` is omitted when the module does not provide it. If the message timer can be set, the response includes `chat_timer` (seconds, `null` if unknown) and `chat_timer_options`.

### `chatassistant/messenger/search_all`

Searches all enabled messenger modules and the local SQLite archive in parallel (admin users only). Slow or failing modules do not block other results and are reported under `errors[module]`. Live and archive hits are merged without duplicates, newest first.

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `query` | Yes | – | Search text (2–100 characters) |
| `kinds` | No | all | Filter by kind: `text`, `media`, `link`, `document` |
| `modules` | No | all active | List of module keys to search |
| `limit` | No | `30` | Hits per page (1–100) |
| `before` | No | – | Paging cursor (`next_before` from previous response or timestamp) |

Response: `{messages, has_more, next_before, errors}`. Each hit includes `module`, `chat_id`, `chat_name`, `message_id`, `ts`, `sender`, `kind`, `snippet` (`{text, matches: [{start, end}]}` without HTML), plus existing `media`, `file`, `link`, `links`, and `anchor` fields when present.

### `chatassistant/messenger/messages`

As an administrator, supply `module`, `chat_id` and the archive hit ID as `archive_context_id`. The `messages` field returns the hit with up to 20 messages on each side in chronological order.

### Multiple messages and groups

These WebSocket commands require administrator privileges and support from the relevant module.

* `chatassistant/messenger/delete_many` deletes messages from one chat. Supply `module`, `chat_id` and a list of 1 to 50 IDs in `message_ids`.
* `chatassistant/messenger/forward_many` forwards the selection. Add `target_module` and `target_chat_id`. For both commands, check `ok` and, on failure, `error` for each ID in `results`.
* `chatassistant/messenger/chat_timer_set` sets the message timer with `module`, `chat_id` and `seconds`. Use a value from `chat_timer_options`.
* `chatassistant/messenger/status_list` returns `items` from all connected services and lists unreachable ones in `errors`.
* `chatassistant/messenger/status_send` publishes a text with `module` and `text`. `chatassistant/messenger/status_delete` deletes one of your own status updates with `module` and `status_id`.
* `chatassistant/messenger/calls` lists the calls ringing right now. `chatassistant/messenger/call_reject` declines a call with `module` and `call_id`.
* `chatassistant/messenger/group_member_tag` takes `module`, `chat_id`, `member_id` and a `tag` of up to 32 characters. An empty string clears the tag. The messenger reports group changes internally as `group_changed` with details in `group_event`.
