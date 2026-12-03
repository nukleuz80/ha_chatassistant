🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Einstellungen)

Complete reference for all eleven menu sections under **Settings → Devices & services → ChatAssistant → Configure**.

## Options Menu

| Menu Entry | Step ID | Contents |
| :--- | :--- | :--- |
| 📞 **Calls, Remote Access & Notifications** | `remote` | Partner federation, TURN relay, room code, legacy notify, doorbell bridges & AI summaries |
| 📢 **Echo Announcements & User Names** | `announce` | User name suffix, Echo targets, announcement templates & quiet hours |
| 📝 **Transcription (Captions & Voice Messages)** | `transcription` | Caption mode, STT engine, language, auto voice transcription & saved transcripts |
| ✈️ **Messenger: Telegram (own account)** | `telegram` | MTProto login via API ID, API hash, phone number & login code |
| 🟢 **Messenger: WhatsApp (linked device)** | `whatsapp` | Local WAHA add-on connection & logout |
| 💬 **Messenger: Signal (new number or linked device)** | `signal` | Local Signal add-on connection, number registration or QR link |
| 🟩 **Messenger: Matrix (any homeserver, incl. bridges)** | `matrix` | Homeserver, Matrix ID, password or access token |
| 🎮 **Messenger: Discord (own bot)** | `discord` | Store or forget Discord bot token |
| 📊 **Call Log & Statistics** | `statistics` | Retention, visibility, messenger counter, statistics sensors & clear data |
| 📱 **Push to Phones (with reply buttons)** | `push` | Companion app targets, user filtering, events & quick replies |
| ☎️ **Landline (FRITZ!Box via Telefon app)** | `phone` | Connection to `addon/telefon` & FRITZ!Box phone book |

---

## 1. Calls, Remote Access & Notifications (`remote`)

* **`remote_enabled`**: Enable direct instance federation.
* **`remote_provider`**: `nabu_casa` *(default)*, `cloudflare`, `tailscale`, `custom`.
* **`remote_name`** / **`remote_url`** / **`shared_secret`**: Remote partner label, external URL, and pre-shared key.
* **`cf_client_id`** / **`cf_client_secret`**: Optional Cloudflare Access service token headers.
* **`turn_server`** / **`turn_username`** / **`turn_password`** / **`turn_secret`**: Optional TURN relay (`turn_secret` uses coturn `use-auth-secret` with a 12h TTL; static username/password are ignored when set).
* **`asymmetric_reverse`**: Polling mode for strict CGNAT without incoming connectivity.
* **`my_nabu_url`**: Your own Nabu Casa / remote URL (optional, auto-detected if empty).
* **`my_extra_urls`**: Additional own URLs (one per line), shown in *Your addresses* on the card.
* **`room_id`** / **`room_name`**: Default room code and room partner name.
* **`notify_service`**: Legacy `notify` service for calls *(prefer **📱 Push to Phones** for modern actionable pushes)*.
* **Doorbell Bridges:**
  * `telegram_enabled`, `telegram_chat_id`, `telegram_send_snapshot`
  * `whatsapp_enabled`, `whatsapp_notify_service`, `whatsapp_recipient`, `whatsapp_send_snapshot`
  * `signal_enabled`, `signal_notify_service`, `signal_recipient`, `signal_send_snapshot`
* **AI Summary:**
  * `ai_summary_enabled`: Enable automatic call summaries
  * `conversation_agent`: Target `conversation.*` agent
  * `ai_prompt`: Prompt template containing `{transcript}`

---

## 2. Echo Announcements & User Names (`announce`)

* **`show_user_name`**: Append the signed-in HA user name next to station names, e.g., `Windows-PC (Alex)`.
* **`announce_echos`**: List of Echo `media_player` entities (Alexa Media Player).
* **`announce_text`**: Default `{art} von {anrufer} für {ziel}`.
* **`announce_conference_text`**: Default `{anrufer} startet eine Hauskonferenz`.
* **`announce_quiet_from`** / **`announce_quiet_to`**: Quiet hours window (may cross midnight, e.g., `22:00` to `07:00`).

---

## 3. Transcription (`transcription`)

* **`call_transcription`**: `auto` *(default)*, `ha`, `browser`, `off`.
* **`stt_engine`**: `stt.*` entity (empty = preferred Assist pipeline engine).
* **`stt_language`**: Language code like `de-DE` (empty = pipeline/HA language).
* **`voice_auto_transcribe`**: Automatically transcribe incoming messenger voice messages.
* **`save_transcripts`**: Save call transcripts as text files under `/config/chatassistant/transcripts/` (max 200 files).

---

## 4–8. Messenger Modules

* **Telegram (`telegram`):** `messenger_telegram_enabled`, `tg_api_id`, `tg_api_hash`, `tg_phone`, `tg_logout` (follow-up steps: `telegram_code`, `telegram_password`).
* **WhatsApp (`whatsapp`):** `messenger_whatsapp_enabled`, `waha_url` (default `http://local-waha:3000`), `waha_api_key`, `wa_logout`.
* **Signal (`signal`):** `messenger_signal_enabled`, `signal_url` (default `http://local-signal:8080`), `signal_number`, `signal_action` (`keep`, `register`, `register_voice`, `link`), followed by `signal_captcha` and `signal_verify` (`code`, `profile_name`, `pin`).
* **Matrix (`matrix`):** `messenger_matrix_enabled`, `matrix_homeserver`, `matrix_user`, `matrix_password` *(not persisted)*, `matrix_token`, `mx_logout`.
* **Discord (`discord`):** `messenger_discord_enabled`, `discord_token`, `discord_forget`.

---

## 9. Call Log & Statistics (`statistics`)

* **`call_log_enabled`**: Enable the household call log & *Statistik* tab.
* **`call_log_days`**: Retention in days (default `365`; `0` = keep forever).
* **`call_log_visibility`**: `own` (*Own calls only*) or `all` (*All household calls*; admins always see all).
* **`message_stats_enabled`**: Count messenger messages *(counts only, no text stored)*.
* **`stats_sensors`**: Create the 4–5 statistics sensors on the hub device.
* **`call_log_clear`**: One-time wipe of all stored call log and message count entries on save.

---

## 10. Push to Phones (`push`)

* **`push_targets`**: Selected `mobile_app_*` services.
* **`push_own_user_only`**: When enabled *(default)*, only notifies phones belonging to the user of the ringing station (stations without a logged-in user and ring-all calls notify all selected phones).
* **`push_events`**: List containing `incoming` and `missed`.
* **`push_replies`**: Up to 10 quick replies, one per line (max 60 characters each).

---

## 11. Landline (`phone`)

* **`phone_enabled`**: Enable landline calling via `addon/telefon`.
* **`phone_host`**: Default `127.0.0.1` (or LAN IP of the add-on).
* **`phone_secret`**: Shared secret (at least 16 characters, matching the add-on's `secret` option).
* **`phone_ami_port`**: Default `5038`.
* **`phone_ws_port`**: Default `8188`.
* **`phonebook_entry`**: Existing **FRITZ!Box Tools** entry or `✏️` for custom login details.
* **`phonebook_host`** / **`phonebook_user`** / **`phonebook_password`**: FRITZ!Box TR-064 credentials (used with `✏️`).
