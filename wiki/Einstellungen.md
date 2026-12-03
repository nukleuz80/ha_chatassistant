🏠 [Start](Home) · 🇬🇧 [English version](Settings)

Vollständige Übersicht aller elf Konfigurationsbereiche unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren**.

## Hauptmenü

| Menüpunkt | Schritt-ID | Inhalt |
| :--- | :--- | :--- |
| 📞 **Anrufe, Fernzugriff & Benachrichtigungen** | `remote` | Partner-Federation, TURN-Relay, Raum-Code, Legacy-Push, Türklingel-Bridges & KI-Zusammenfassung |
| 📢 **Ansagen auf Echo & Benutzernamen** | `announce` | Benutzername am Stationsnamen, Echo-Geräte, Ansagetexte & Ruhezeit |
| 📝 **Transkription (Untertitel & Sprachnachrichten)** | `transcription` | Modus für Live-Untertitel, STT-Engine, Sprache, automatische Abschrift & Protokolle |
| ✈️ **Messenger: Telegram (eigenes Konto)** | `telegram` | MTProto-Anmeldung über API-ID, API-Hash, Telefonnummer & Login-Code |
| 🟢 **Messenger: WhatsApp (gekoppeltes Gerät)** | `whatsapp` | Verbindung zur lokalen WAHA-App & Abmeldung |
| 💬 **Messenger: Signal (neue Nummer oder gekoppeltes Gerät)** | `signal` | Verbindung zur lokalen Signal-App, Registrierung oder QR-Kopplung |
| 🟩 **Messenger: Matrix (beliebiger Homeserver, auch Bridges)** | `matrix` | Homeserver, Matrix-ID, Passwort oder Access-Token |
| 🎮 **Messenger: Discord (eigener Bot)** | `discord` | Bot-Token speichern / vergessen |
| 📊 **Anrufbuch & Statistik** | `statistics` | Aufbewahrung, Sichtbarkeit, Messenger-Zähler, Statistik-Sensoren & Löschen |
| 📱 **Push aufs Handy (mit Antwort-Knöpfen)** | `push` | Companion-App-Ziele, Benutzerfilter, Ereignisse & Schnellantwort-Knöpfe |
| ☎️ **Festnetz (FRITZ!Box über die App Telefon)** | `phone` | Verbindung zu `addon/telefon` & FRITZ!Box-Telefonbuch |

---

## 1. Anrufe, Fernzugriff & Benachrichtigungen (`remote`)

* **`remote_enabled`**: Direkte Instanz-Federation aktivieren.
* **`remote_provider`**: `nabu_casa` *(Standard)*, `cloudflare`, `tailscale`, `custom`.
* **`remote_name`** / **`remote_url`** / **`shared_secret`**: Name, externe URL und gemeinsames Geheimnis des Remote-Partners.
* **`cf_client_id`** / **`cf_client_secret`**: Optionale Cloudflare Access Service-Token-Header.
* **`turn_server`** / **`turn_username`** / **`turn_password`** / **`turn_secret`**: Optionaler TURN-Relay-Server (`turn_secret` nutzt coturn `use-auth-secret` mit 12h TTL; Benutzername/Passwort werden dann ignoriert).
* **`asymmetric_reverse`**: Polling-Modus bei striktem CGNAT ohne eingehende Erreichbarkeit.
* **`my_nabu_url`**: Eigene Nabu-Casa-/Remote-URL (optional, sonst automatisch erkannt).
* **`my_extra_urls`**: Weitere eigene Adressen (eine pro Zeile), die im Bereich *Deine Adressen* der Karte erscheinen.
* **`room_id`** / **`room_name`**: Standard-Raum-Code und Partnername.
* **`notify_service`**: Legacy-`notify`-Dienst für Anrufe *(neue Einrichtungen nutzen besser **📱 Push aufs Handy**)*.
* **Türklingel-Bridges:**
  * `telegram_enabled`, `telegram_chat_id`, `telegram_send_snapshot`
  * `whatsapp_enabled`, `whatsapp_notify_service`, `whatsapp_recipient`, `whatsapp_send_snapshot`
  * `signal_enabled`, `signal_notify_service`, `signal_recipient`, `signal_send_snapshot`
* **KI-Zusammenfassung:**
  * `ai_summary_enabled`: Automatische Zusammenfassung aktivieren
  * `conversation_agent`: Zu verwendender `conversation.*`-Agent
  * `ai_prompt`: Prompt-Vorlage mit `{transcript}`-Platzhalter

---

## 2. Ansagen auf Echo & Benutzernamen (`announce`)

* **`show_user_name`**: Angemeldeten HA-Benutzer hinter dem Gerätenamen anzeigen, z. B. `Windows-PC (Alex)`.
* **`announce_echos`**: Liste von Echo-`media_player`-Entitäten (Alexa Media Player).
* **`announce_text`**: Standard `{art} von {anrufer} für {ziel}`.
* **`announce_conference_text`**: Standard `{anrufer} startet eine Hauskonferenz`.
* **`announce_quiet_from`** / **`announce_quiet_to`**: Ruhezeit-Fenster (darf über Mitternacht gehen, z. B. `22:00` bis `07:00`).

---

## 3. Transkription (`transcription`)

* **`call_transcription`**: `auto` *(Standard)*, `ha`, `browser`, `off`.
* **`stt_engine`**: `stt.*`-Entität (leer = Engine der bevorzugten Assist-Pipeline).
* **`stt_language`**: Sprachcode wie `de-DE` (leer = Pipeline-/HA-Sprache).
* **`voice_auto_transcribe`**: Eingehende Messenger-Sprachnachrichten automatisch abschreiben.
* **`save_transcripts`**: Gesprächsprotokolle als Textdateien in `/config/chatassistant/transcripts/` speichern (max. 200 Dateien).

---

## 4–8. Messenger-Module

* **Telegram (`telegram`):** `messenger_telegram_enabled`, `tg_api_id`, `tg_api_hash`, `tg_phone`, `tg_logout` (nachgeschaltete Dialoge: `telegram_code`, `telegram_password`).
* **WhatsApp (`whatsapp`):** `messenger_whatsapp_enabled`, `waha_url` (Standard `http://local-waha:3000`), `waha_api_key`, `wa_logout`.
* **Signal (`signal`):** `messenger_signal_enabled`, `signal_url` (Standard `http://local-signal:8080`), `signal_number`, `signal_action` (`keep`, `register`, `register_voice`, `link`), gefolgt von `signal_captcha` und `signal_verify` (`code`, `profile_name`, `pin`).
* **Matrix (`matrix`):** `messenger_matrix_enabled`, `matrix_homeserver`, `matrix_user`, `matrix_password` *(nicht gespeichert)*, `matrix_token`, `mx_logout`.
* **Discord (`discord`):** `messenger_discord_enabled`, `discord_token`, `discord_forget`.

---

## 9. Anrufbuch & Statistik (`statistics`)

* **`call_log_enabled`**: Anrufbuch & Reiter *Statistik* aktivieren.
* **`call_log_days`**: Aufbewahrungsdauer in Tagen (Standard `365`; `0` = unbegrenzt).
* **`call_log_visibility`**: `own` (*Nur eigene Anrufe*) oder `all` (*Alle im Haushalt*; Admins sehen immer alles).
* **`message_stats_enabled`**: Messenger-Nachrichten zählen *(nur Zähler, keine Texte)*.
* **`stats_sensors`**: Legt die 4 bzw. 5 Statistik-Sensoren am Hub-Gerät an.
* **`call_log_clear`**: Einmaliges Löschen aller gespeicherten Anruf- und Nachrichtenzähl-Einträge beim Speichern.

---

## 10. Push aufs Handy (`push`)

* **`push_targets`**: Ausgewählte `mobile_app_*`-Dienste.
* **`push_own_user_only`**: Wenn aktiv *(Standard)*, erhalten nur die Handys des Benutzers der klingelnden Station eine Push (Stations ohne Benutzer & Rundrufe gehen an alle gewählten Handys).
* **`push_events`**: Liste aus `incoming` (*Eingehender Anruf*) und `missed` (*Verpasster Anruf*).
* **`push_replies`**: Bis zu 10 Schnellantworten, eine pro Zeile (max. 60 Zeichen pro Antwort).

---

## 11. Festnetz (`phone`)

* **`phone_enabled`**: Festnetz-Telefonie über `addon/telefon` aktivieren.
* **`phone_host`**: Standard `127.0.0.1` (oder LAN-IP der App).
* **`phone_secret`**: Gemeinsames Geheimnis (mind. 16 Zeichen, identisch zur App-Option `secret`).
* **`phone_ami_port`**: Standard `5038`.
* **`phone_ws_port`**: Standard `8188`.
* **`phonebook_entry`**: Vorhandener **FRITZ!Box Tools**-Eintrag oder `✏️` für eigene Zugangsdaten.
* **`phonebook_host`** / **`phonebook_user`** / **`phonebook_password`**: TR-064-Zugangsdaten der FRITZ!Box (nur bei `✏️`).
