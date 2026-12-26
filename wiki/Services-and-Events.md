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

Administrators only, no fields. Home Assistant retrains the shared cry detector locally after every 40 new windows or on demand. It needs at least two reports. The latest report and every fifth earlier report are reserved for validation. Training starts from and stays anchored to the bundled weights. If validation loss increases, the camera keeps the previous weights and displays a notice.

```yaml
action: chatassistant.babyphone_retrain
```

The first rating counts. A YAMNet alert can be rated until the next alert or the end of the session. The camera sends only rated feature vectors (1,024 numbers per window) over the authenticated WebSocket. Home Assistant stores them locally in `.storage`, dropping the oldest beyond 2,000 examples. No audio is saved. Features never go to AI services or third parties. Diagnostics include only counts by label, the last training time and validation result (`accepted`, `rejected` or `insufficient`). If NumPy is missing, diagnostics report `unavailable` and detection continues with the previous weights.

### `chatassistant.babyphone_reset`

Administrators only, no fields. Deletes examples, validation results and personal weights for all rooms. Cameras resume using the bundled weights. The same action is available under **Reset learning** in the baby monitor menu.

```yaml
action: chatassistant.babyphone_reset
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

### `chatassistant.phone_call`

Rings a number over your landline (FRITZ!Box or sipgate line of the Telefon app). The callee hears a spoken message, is put through to a station, or both. Administrators only. **Every call costs money and rings a real person.**

| Field | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `number` | *(either `number` or `name`)* | – | German number with area code, such as `030 1234567` or `+49 30 1234567` |
| `name` | *(either `number` or `name`)* | – | Exact name from the phone book with exactly one number |
| `line` | No | first registered line | `line1`, `line2` or the label, such as `sipgate` |
| `station_id` | No | – | Station that rings once the call is answered, after the message |
| `message` | No | – | Up to 300 characters, spoken by the text-to-speech of the assistant |
| `repeat` | No | 1 | How often the message is spoken (1–5) |
| `pipeline` | No | preferred assistant | Assistant whose voice speaks the message |

You need `message`, `station_id` or both. A spoken message needs the Telefon app on the same Home Assistant and Telefon app version 2026.12.11 or later.

```yaml
action: chatassistant.phone_call
data:
  name: "Neighbour"
  message: "The water alarm in the basement went off. Please take a look."
  repeat: 2
response_variable: call
```

The response contains `call_id`, `status` (`answered`, `transferred`, `no_answer`, `busy`, `failed`), `number`, `name`, `line`, `line_label`, `station_id` and `duration` in seconds. Without `response_variable` the action returns as soon as the number is dialled, and the `chatassistant_phone_call` event reports the result.

Safeguards:

- Only German landline, mobile (015, 016, 017) and freephone (0800) numbers are dialled. Everything else is refused: emergency and service numbers (110, 112, 116xxx, 118xx), premium-rate and shared-cost numbers (0900, 0137, 018x), personal numbers (0700) and foreign numbers.
- A number that is not clear is refused instead of guessed: `*` and `#`, a number without area code, `0049` with a further 0. `+49 (0)30 …` is dialled as `030 …`.
- For now, automated calls need Germany as the country of Home Assistant.
- Only registered lines are used.
- One automated call at a time. The same number at most three times in ten minutes, at most 20 calls a day. The counters start again after a restart.
- The voice is made before anybody is rung, so nobody picks up to silence.
- A station only rings if its user may use the landline.
- Automated calls don't show up in the call log unless they are put through to a station.
- A reload ends a running call and a voice still being made; nothing is dialled after it.
- Keys are not read: the Telefon app's AudioSocket always ends the call when the message is over.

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

### `chatassistant_phone_call`

Fired when a call of `chatassistant.phone_call` ends, with `call_id`, `status`, `line`, `station_id` and `duration`. Number and name stay out of the event. The action's data, including the message, is part of Home Assistant's own `call_service` event.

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
