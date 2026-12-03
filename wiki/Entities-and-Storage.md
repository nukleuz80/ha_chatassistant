🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Entitäten-und-Speicher)

All entities of the **ChatAssistant Hub** device, their attributes, storage paths, and authenticated HTTP endpoints.

> [!NOTE]
> Entity IDs follow Home Assistant's configured language at the time the integration was first added. Both **English** and **German** default entity IDs are listed below.

## Sensors

| Entity (EN / DE) | State | Attributes & Notes |
| :--- | :--- | :--- |
| `sensor.chatassistant_hub_online_stations`<br>`sensor.chatassistant_hub_online_stationen` | Count of connected stations | `stations` (detailed list), `station_names` |
| `sensor.chatassistant_hub_active_calls`<br>`sensor.chatassistant_hub_aktive_gesprache` | Count of active calls | Computed from connected stations |
| `sensor.chatassistant_hub_last_ai_call_summary`<br>`sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung` | Latest AI summary *(capped at 255 chars in state; `unknown` until first summary)* | `summary`, `caller`, `timestamp`, `transcript`, `agent_used`. `summary` and `transcript` are excluded from the recorder (`_unrecorded_attributes`). |
| `sensor.chatassistant_hub_talk_time_today`<br>`sensor.chatassistant_hub_gesprachszeit_heute` | Today's talk time in `min` *(optional)* | `calls` (answered calls count). Requires *Statistics sensors* enabled. |
| `sensor.chatassistant_hub_talk_time_this_month`<br>`sensor.chatassistant_hub_gesprachszeit_diesen_monat` | Monthly talk time in `min` *(optional)* | `calls`. Requires *Statistics sensors* enabled. |
| `sensor.chatassistant_hub_calls_today`<br>`sensor.chatassistant_hub_anrufe_heute` | Answered calls today *(optional)* | Resets at midnight. Requires *Statistics sensors* enabled. |
| `sensor.chatassistant_hub_missed_calls_today`<br>`sensor.chatassistant_hub_verpasste_anrufe_heute` | Missed calls today *(optional)* | `last_caller` (name/ID of most recent missed caller). |
| `sensor.chatassistant_hub_messages_today`<br>`sensor.chatassistant_hub_nachrichten_heute` | Messenger messages today *(optional)* | `received`, `sent`. Requires *Statistics sensors* **and** *Count messenger messages* enabled. |

## Binary Sensors

| Entity (EN / DE) | Device Class | Attributes & Notes |
| :--- | :--- | :--- |
| `binary_sensor.chatassistant_hub_call_ringing`<br>`binary_sensor.chatassistant_hub_anruf_klingelt` | – | `on` while any station is ringing. Attribute: `ringing_stations`. |
| `binary_sensor.chatassistant_hub_landline_connected`<br>`binary_sensor.chatassistant_hub_festnetz_verbunden` | `connectivity` | `on` when `addon/telefon` responds and is registered at the FRITZ!Box (`unavailable` when landline is disabled). Attributes: `app_connected`, `registered`, `error`, `calls`, `phonebook_contacts`, `phonebook_error`. |
| `binary_sensor.chatassistant_hub_<name>_online` | `connectivity` | One per HA friend; checked every 5 min. Attributes: `last_seen`, `last_talked`, `in_call`, `shared`. **Personal friends start disabled** and can be enabled under *Settings → Entities*. Room friends have no online sensor. |

## Switches

| Entity (EN / DE) | Purpose | Attributes & Notes |
| :--- | :--- | :--- |
| `switch.chatassistant_hub_<station>_quiet`<br>`switch.chatassistant_hub_<station>_lautlos` | Quiet mode per local station | `on` = calls arrive without ringtone, Echo announcement, or push sound (until turned off; set duration via `chatassistant.set_quiet`). Attributes: `station_id`, `until`, `connected`. Stations unseen for 30 days are cleaned up. |

---

## Local Directories & `.storage` Files

ChatAssistant keeps all user files outside `/config/www/` and serves them only to authenticated users:

### Directories under `/config/chatassistant/`

| Path | Contents | Limit / Retention |
| :--- | :--- | :--- |
| `/config/chatassistant/snapshots/` | Visitor snapshots (`snap_*.jpg`) | Max **50 files** (max 5 MB each) |
| `/config/chatassistant/call_media/` | In-call chat videos & voice clips | Max 20 MB; auto-deleted after **24 hours** |
| `/config/chatassistant/transcripts/` | Saved call transcripts (`call_*.txt`) | Max **200 files** |
| `/config/chatassistant/ringtones/` | Uploaded custom ringtones | Max **40 files** (max 3 MB each) |

### Protected Store Files under `/config/.storage/`

* `chatassistant.friends` – Friends (including 256-bit secrets) & saved room friends
* `chatassistant.quiet` – Known local stations & active quiet timers
* `chatassistant.call_log` – Household call log (max 10,000 records, default 365 days retention)
* `chatassistant.call_transcripts` – Index of saved call transcripts
* `chatassistant.transcripts` – Cached messenger voice transcripts (max 3000 entries)
* `chatassistant.message_stats` – Daily messenger counts (counts & chat names only)
* `chatassistant.scheduled` – Scheduled messenger messages (persists across restarts)
* `chatassistant.phonebook` – Cached FRITZ!Box phone book
* `chatassistant.ringtones` – Metadata & owners of uploaded custom ringtones
* `chatassistant.telegram_session`, `chatassistant.signal_history`, `chatassistant.matrix_session`, `chatassistant.discord_session` – Messenger sessions and local Signal history

## Registered HTTP Endpoints

All endpoints (except `/api/chatassistant/remote_signal`, which is authenticated via `X-ChatAssistant-Key` or friend secrets) require an authenticated Home Assistant user session:

* `/chatassistant_card/chatassistant-card.js` – Bundled Lovelace card
* `/api/chatassistant/snapshot/{filename}` – Visitor snapshots
* `/api/chatassistant/call_media` & `/api/chatassistant/call_media/{media_id}` – In-call chat media
* `/api/chatassistant/messenger/media/{module}/{chat_id}/{message_id}` & `/api/chatassistant/messenger/upload/{module}/{chat_id}` – Messenger media
* `/api/chatassistant/ringtones` & `/api/chatassistant/ringtones/{tone_id}` – Custom ringtones
* `/api/chatassistant/phone/ws` – Authenticated WebSocket proxy to `addon/telefon`
