🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Entitäten-und-Speicher)

All entities of the **ChatAssistant Hub** device, their attributes, storage paths, and authenticated HTTP endpoints.

> [!NOTE]
> Entity IDs follow Home Assistant's configured language at the time the integration was first added. Both **English** and **German** default entity IDs are listed below.

## Data updates

The card sends changes over its local WebSocket connection to Home Assistant.
When a station joins, rings or hangs up, ChatAssistant updates the station and
call sensors directly. You can leave the page open without refreshing it.

- **Friends.** ChatAssistant checks reachability every five minutes. Online status can lag by a few minutes.
- **Messengers.** Telegram delivers new messages as events. WhatsApp (WAHA), Signal and 🧪 Discord use WebSockets. During ongoing Matrix sync, the server waits up to 30 seconds for changes and responds as soon as new messages arrive.
- **Xplora.** The watch integration sets the notification polling interval. [Chat history and notifications](Automations-and-Examples#xplora-triggers) are fetched separately.
- **Local storage.** ChatAssistant batches writes after changes. The delay is one second for quiet mode, two for the call log and five for message statistics. These delays do not affect when the card shows new data.

## Sensors

| Entity (EN / DE) | State | Attributes & Notes |
| :--- | :--- | :--- |
| `sensor.chatassistant_hub_online_stations`<br>`sensor.chatassistant_hub_online_stationen` | Count of connected stations | `stations` (detailed list), `station_names` |
| `sensor.chatassistant_hub_active_calls`<br>`sensor.chatassistant_hub_aktive_gesprache` | Count of active calls | Computed from connected stations |
| `sensor.chatassistant_hub_last_ai_call_summary`<br>`sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung` | Disabled by default. Latest AI summary *(capped at 255 chars in state; `unknown` until first summary)* | `summary`, `caller`, `timestamp`, `transcript`, `agent_used`. `summary` and `transcript` are excluded from the recorder (`_unrecorded_attributes`). |
| `sensor.chatassistant_hub_night_light_off_at`<br>`sensor.chatassistant_hub_nachtlicht_aus_um` | Disabled by default. Time when the timer of the [baby monitor](Baby-Monitor#night-light-and-room-climate) switches the next night light off. `unknown` without a running timer | `night_lights` (entity and time for every lamp, the next one first) |
| `sensor.chatassistant_hub_talk_time_today`<br>`sensor.chatassistant_hub_gesprachszeit_heute` | Today's talk time in `min` *(optional)* | `calls` (answered calls count). Requires *Statistics sensors* enabled. |
| `sensor.chatassistant_hub_talk_time_this_month`<br>`sensor.chatassistant_hub_gesprachszeit_diesen_monat` | Monthly talk time in `min` *(optional)* | `calls`. Requires *Statistics sensors* enabled. |
| `sensor.chatassistant_hub_calls_today`<br>`sensor.chatassistant_hub_anrufe_heute` | Answered calls today *(optional)* | Resets at midnight. Requires *Statistics sensors* enabled. |
| `sensor.chatassistant_hub_missed_calls_today`<br>`sensor.chatassistant_hub_verpasste_anrufe_heute` | Missed calls today *(optional)* | `last_caller` (name of the most recent missed caller; for the landline only a name from the phone book, never a number). |
| `sensor.chatassistant_hub_messages_today`<br>`sensor.chatassistant_hub_nachrichten_heute` | Messenger messages today *(optional)* | `received`, `sent`. Requires *Statistics sensors* **and** *Count messenger messages* enabled. |

## Binary Sensors

| Entity (EN / DE) | Device Class | Attributes & Notes |
| :--- | :--- | :--- |
| `binary_sensor.chatassistant_hub_call_ringing`<br>`binary_sensor.chatassistant_hub_anruf_klingelt` | – | `on` while any station is ringing. Attribute: `ringing_stations`. |
| `binary_sensor.chatassistant_hub_landline_connected`<br>`binary_sensor.chatassistant_hub_festnetz_verbunden` | `connectivity` | `on` when the phone app is connected and at least one SIP line is registered (`unavailable` when landline is disabled). Attributes: `app_connected`, `registered`, `fritz_reachable`, `fritz_error`, `lines`, `error`, `calls`, `phonebook_contacts`, `phonebook_error`. |
| `binary_sensor.chatassistant_hub_<name>_online` | `connectivity` | One per HA friend; checked every 5 min. Attributes: `last_seen`, `last_talked`, `in_call`, `shared`. **Personal friends start disabled** and can be enabled under *Settings → Entities*. Room friends have no online sensor. |
| `binary_sensor.chatassistant_hub_baby_monitor_active`<br>`binary_sensor.chatassistant_hub_babyphone_aktiv` | `running` | Disabled by default. `on` while at least one [baby monitor](Baby-Monitor) is listening. With the baby monitor app as the source: `listening`, `stream_error`. |
| `binary_sensor.chatassistant_hub_baby_monitor_detected_noise`<br>`binary_sensor.chatassistant_hub_babyphone_hat_ein_gerausch_erkannt` | `sound` | Disabled by default. `on` when a sound is detected. Attribute: `source`. |
| `binary_sensor.chatassistant_hub_baby_detected`<br>`binary_sensor.chatassistant_hub_baby_erkannt` | `sound` | Crying detected, then `on` for about 5 seconds. Attributes of all sound sensors: `source`, `score`, `duration`. [Choose sounds](Baby-Monitor#choose-sounds) |
| `binary_sensor.chatassistant_hub_dog_detected`<br>`binary_sensor.chatassistant_hub_hund_erkannt` | `sound` | Dog detected |
| `binary_sensor.chatassistant_hub_cat_detected`<br>`binary_sensor.chatassistant_hub_katze_erkannt` | `sound` | Cat detected |
| `binary_sensor.chatassistant_hub_mouse_detected`<br>`binary_sensor.chatassistant_hub_maus_erkannt` | `sound` | Mouse detected |
| `binary_sensor.chatassistant_hub_alarm_detected`<br>`binary_sensor.chatassistant_hub_alarm_erkannt` | `sound` | Smoke or other alarm detected |
| `binary_sensor.chatassistant_hub_custom_sound_detected`<br>`binary_sensor.chatassistant_hub_eigenes_gerausch_erkannt` | `sound` | Your own trained sound detected |

## Media player

| Entity (EN / DE) | State | Attributes & Notes |
| :--- | :--- | :--- |
| `media_player.chatassistant_hub_baby_monitor_music`<br>`media_player.chatassistant_hub_babyphone_musik` | `playing`, `idle` or `unavailable` without a current music report | Disabled by default. Start or stop [sleep music](Baby-Monitor#control-the-music-from-home-assistant), set volume and skip tracks when supported. Reports `volume_level` and `media_title`. The recorder excludes the title. |

## Switches

| Entity (EN / DE) | Purpose | Attributes & Notes |
| :--- | :--- | :--- |
| `switch.chatassistant_hub_<station>_quiet`<br>`switch.chatassistant_hub_<station>_lautlos` | Quiet mode per local station | `on` = calls arrive without ringtone, Echo announcement, or push sound (until turned off; set duration via `chatassistant.set_quiet`). Attributes: `station_id`, `until`, `connected`. Stations unseen for 30 days are cleaned up. |
| `switch.chatassistant_hub_baby_monitor_music`<br>`switch.chatassistant_hub_babyphone_musik` | Start and stop [sleep music](Baby-Monitor#control-the-music-from-home-assistant) | Disabled by default. `on` during playback, otherwise `off`. Without a current music report, `unavailable`. |

## Incoming switches and covers

When a friend [allows control](Friends-and-Remote-Connections#let-a-friend-control-a-device), lights, switches, input booleans and fans appear as `switch` entities and covers as `cover` entities. HA actions require a local administrator to opt in per device. The other home supplies the state. Mirrors remain unavailable after a restart until the first update.

## Presence selector

`select.chatassistant_hub_presence_mode` (German default `select.chatassistant_hub_prasenzstatus`) sets hub presence to `online`, `away`, `dnd` or `invisible`. When a timed status is set in the card or via `chatassistant.set_presence`, the selector exposes `until`.

---

## Local Directories & `.storage` Files

ChatAssistant keeps all user files outside `/config/www/` and serves them only to authenticated users:

### Directories under `/config/chatassistant/`

| Path | Contents | Limit / Retention |
| :--- | :--- | :--- |
| `/config/chatassistant/snapshots/` | Visitor snapshots (`snap_*.jpg`) | Max **50 files** (max 5 MB each), 14 days by default |
| `/config/chatassistant/call_media/` | In-call chat videos & voice clips, messages left at the door | Max 20 MB; available for **24 hours**, then the next cleanup deletes the file (every 6 hours and at startup) |
| `/config/chatassistant/door_messages/` | Voice messages from visitors of the QR doorbell | Max **50 messages** (max 1 MB/file), same period as the call log |
| `/config/chatassistant/transcripts/` | Saved call transcripts (`call_*.txt`) | Max **200 files**, 30 days by default |
| `/config/chatassistant/ringtones/` | Uploaded custom ringtones | Max **40 files** (max 3 MB each) |

### Protected Store Files under `/config/.storage/`

* `chatassistant.shared_entities.<entry_id>` – [Shared entities](Friends-and-Remote-Connections#share-entities) live on a separate device per friend. ChatAssistant stores descriptions, deadlines and delivery bookkeeping without readings or command sessions. The selection lives in the integration options.
* `chatassistant.friends` – Friends (including 256-bit secrets) & saved room friends
* `chatassistant.quiet` – Known local stations & active quiet timers
* `chatassistant.call_log` – Household call log (max 10,000 records, default 90 days retention)
* `chatassistant.call_transcripts` – Index of saved call transcripts
* `chatassistant.transcripts` – Cached messenger voice transcripts (max 3000 entries)
* `chatassistant.message_stats` – Daily messenger counts (counts & chat names only)
* `chatassistant.babyphone_stats` – Daily counts for the baby monitor and noise guard (counts, device ID & device name only)
* `chatassistant.child_unread` – Unread counts of the child messenger (user, account and contact IDs, counts only)
* `chatassistant.babyphone` – Learned sound features of the baby monitor, no audio
* `chatassistant.dream_post` – List of the [dream jar post](Baby-Monitor#dream-jar-post-a-voice-in-a-golden-jar), its recordings are in `/config/chatassistant/dream_post`
* `chatassistant.babyphone_receivers` – Phones selected for baby monitor alerts
* `chatassistant.door` – Settings and public texts of the classic door assistant
* `chatassistant.door_flows` – Custom conversation flows of the autonomous door assistant
* `chatassistant.door_signs` – signs of the QR doorbell with their codes, and messages left
* `chatassistant.bridges` – Family groups with members and approvals
* `chatassistant.translations` – Live translation cache
* `chatassistant.scheduled` – Scheduled messenger messages (persists across restarts)
* `chatassistant.once_texts` – One-time text deletion tasks with messenger, account fingerprint, chat and message IDs, deadlines and retry status. No message text. After a final deletion failure, ChatAssistant keeps this metadata without an expiry date so that reloading the chat cannot archive the text.
* `chatassistant.phonebook` – Cached FRITZ!Box phone book
* `chatassistant.ringtones` – Metadata & owners of uploaded custom ringtones
* `chatassistant.telegram_session`, `chatassistant.signal_history`, `chatassistant.matrix_session`, `chatassistant.discord_session` – Messenger sessions and local Signal history
* `chatassistant.direct_chats` and `chatassistant.privacy_key` — optional direct-chat history and the local encryption key.
* `chatassistant.presence` and `chatassistant.user_mutes` — hub/station presence and per-user muted contacts or chats.
* `chatassistant_archive.sqlite3` — optional local messenger archive and imported WhatsApp history.
* `chatassistant.weekly_review` — latest weekly review.
* `chatassistant.archived_chats` — up to 1,000 archived messenger chats per Home Assistant user with service, chat ID, name and type. Removed when the user is deleted.
* `chatassistant.starred` — up to 2,000 starred messenger messages per Home Assistant user, with short previews. Stars follow the message archive retention setting and are removed when the user is deleted. See [starred messages](Messenger-Modules#starred-messages) for the card controls.

## Registered HTTP Endpoints

Media, ringtones and the phone proxy require Home Assistant authentication and the applicable permissions. The card is served as a static frontend module. `/api/chatassistant/remote_signal` checks the partner or friend secret or the one-time invitation key.

* `/chatassistant_card/chatassistant-card.js` – Bundled Lovelace card
* `/api/chatassistant/snapshot/{filename}` – Visitor snapshots
* `/api/chatassistant/door/{code}` & `/api/chatassistant/door/{code}/{action}` – page of the QR doorbell, **without login**. Without a sign it always answers "not found".
* `/api/chatassistant/door_message/{message_id}` – voice messages from visitors, login required
* `/api/chatassistant/call_media` & `/api/chatassistant/call_media/{media_id}` – In-call chat media
* `/api/chatassistant/messenger/media/{module}/{chat_id}/{message_id}` & `/api/chatassistant/messenger/upload/{module}/{chat_id}` – Messenger media
* `/api/chatassistant/ringtones` & `/api/chatassistant/ringtones/{tone_id}` – Custom ringtones
* `/api/chatassistant/phone/ws` – Authenticated WebSocket proxy to `addon/telefon`

## Backups

* **What is included in Home Assistant backups:** All protected configuration and history files under `/config/.storage/chatassistant*` (including `chatassistant_archive.sqlite3`), as well as local media, snapshots, transcripts, and ringtones under `/config/chatassistant/`. Before each backup, ChatAssistant flushes pending changes. If the archive is enabled, ChatAssistant pauses archive writes and runs an SQLite `wal_checkpoint(TRUNCATE)` (messages arriving during the backup are buffered and written afterwards).
* **Keep backups encrypted:** Backups contain active messenger sessions, friend secrets, and local chat history. Always store Home Assistant backups **encrypted**.
* **Strict E2EE mode (device key):** In strict E2EE mode, the private chat key is stored only in the browser on each device and **not** in Home Assistant backups. After a browser reset or lost device without a backed-up key, strictly E2EE-encrypted direct chat histories cannot be recovered.
