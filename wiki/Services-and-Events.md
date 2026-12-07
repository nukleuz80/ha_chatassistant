🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Dienste-und-Ereignisse)

Reference for all six Home Assistant service actions (`chatassistant.*`) and all four native bus events.

## Services (`chatassistant.*`)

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

Reads unread messenger chats on an Echo or speaker and marks them as read afterwards (only locally without read receipts). Administrators only. Voice and speakers: *Configure → 🔊 Read aloud*.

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

### `chatassistant.transcribe`

Transcribes an audio file or a messenger voice message via Home Assistant STT and returns the text in `response_variable` (`SupportsResponse.ONLY`).

| Field | Required | Description |
| :--- | :--- | :--- |
| `file` | *(either `file` or `message_id`)* | Path to recording (max 20 MB; allowed in `/media`, `/config/www`, and `allowlist_external_dirs`) |
| `module` | *(with `message_id`)* | `telegram`, `whatsapp`, `signal`, `matrix`, or `discord` |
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

## Native Bus Events

### `chatassistant_call_event`

Fired on intercom call lifecycle events and saved transcripts:

| `action` | Typical Fields | Meaning |
| :--- | :--- | :--- |
| `incoming_call` | `caller_id`, `caller_name`, `callee_id`, `call_mode` | Incoming 1:1 or remote call |
| `broadcast_incoming_call` | `caller_id`, `caller_name`, `call_mode` | Incoming ring-all broadcast call |
| `call_connected` | `caller_id`, `callee_id`, `call_mode` | Call accepted |
| `call_rejected` | `caller_id`, `callee_id`, `reason` | Call rejected (e.g., `busy`, `dnd`, `declined`) |
| `call_ended` | `station_id`, `peer_id`, `reason` | Call ended |
| `transcript_saved` | `filename`, `stations`, `lines` | Call transcript saved to disk |

### `chatassistant_phone_event`

Fired since **v2.32.0** for FRITZ!Box landline calls:

| Field | Values / Example |
| :--- | :--- |
| `action` | `incoming`, `outgoing`, `answered`, `ended` |
| `direction` | `in` or `out` |
| `number` | Phone number |
| `name` | Contact name (from FRITZ!Box phone book or caller ID) |
| `station_id` | Participating station |
| `status` *(on `ended`)* | `answered`, `missed`, `declined`, `no_answer` |

> [!NOTE]
> The Home Assistant recorder stores events including phone numbers in the database. Exclude `chatassistant_phone_event` in `recorder:` if you do not want numbers recorded.

### `chatassistant_door_unlock_requested`

Fired when someone taps `[🔓 Open door]` (`/ca_door`) in Telegram *(only active when `telegram_chat_id` is configured in ChatAssistant options)*:
* Fields: `source` (`"telegram"`), `chat_id`, `user_id`

### `chatassistant_doorbell_event`

Fired once after a configured ChatAssistant doorbell profile accepts a ring:

* `action`: `ring`
* `profile_id`: stable profile ID, suitable for filtering one doorbell
* `profile_name`: friendly profile name
* `adapter`: `generic` or provider adapter such as `eufy`
* `ring_entity`: the configured `binary_sensor.*` or `event.*`
* `camera_entity`: the universal Home Assistant camera used by the profile

### `chatassistant_ai_summary_ready`

Fired when a new AI summary is generated:
* Fields: `summary`, `caller`, `timestamp` *(The full transcript is intentionally omitted so it is not stored by the recorder; read the unrecorded `transcript` attribute on the summary sensor instead.)*

### `chatassistant_incoming_message` (incoming)

ChatAssistant listens for this event: when an automation or webhook fires it, the text appears in the chat of all running calls.
* Fields: `text` (or `message`, max 4000 characters), optional `sender` and `platform`
