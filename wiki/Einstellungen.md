🏠 [Start](Home) · 🇬🇧 [English version](Settings)

Referenz für die 19 Bereiche unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren**.

> [!NOTE]
> Einstellungen mit **🌍 Verlässt das Haus** geben Daten nach außen. Die Voreinstellungen findest du unter [Datenschutz & DSGVO](Datenschutz-und-DSGVO).

## Hauptmenü

| | Menüpunkt | Schritt-ID |
| ---: | :--- | :--- |
| 1 | 🧩 Karte anzeigen (Seite in der Seitenleiste oder Dashboard) | `card` |
| 2 | 📱 Push aufs Handy (mit Antwort-Knöpfen) | `push` |
| 3 | 📢 Ansagen auf Echo & Benutzernamen | `announce` |
| 4 | 🔊 Vorlesen (Stimme & Lautsprecher) | `read_aloud` |
| 5 | 🔔 Türklingel-Bild & Liveansicht | `doorbell` |
| 6 | Kameras | `cameras` |
| 7 | 📝 Transkription (Untertitel & Sprachnachrichten) | `transcription` |
| 8 | 🤖 KI-Assistent (Zusammenfassung & Protokolle) | `ai` |
| 9 | Wochenrückblick | `weekly_review` |
| 10 | 📊 Anrufbuch & Statistik | `statistics` |
| 11 | ✈️ Messenger: Telegram (eigenes Konto) | `telegram` |
| 12 | 🟢 Messenger: WhatsApp (gekoppeltes Gerät) | `whatsapp` |
| 13 | 💬 Messenger: Signal (neue Nummer oder gekoppeltes Gerät) | `signal` |
| 14 | 🟩 Messenger: Matrix (beliebiger Homeserver, auch Bridges) | `matrix` |
| 15 | 🎮 Messenger: Discord (eigener Bot) | `discord` |
| 16 | Xplora-Freigaben | `xplora_access` |
| 17 | ☎️ Festnetz (FRITZ!Box über die App Telefon) | `phone` |
| 18 | 🌐 Fernverbindung & Raum-Code (für Fortgeschrittene) | `remote` |
| 19 | 🛡️ Datenschutz & Speicherdauer | `privacy` |

---

## 1. 🧩 Karte anzeigen (Seite in der Seitenleiste oder Dashboard) (`card`)

> Wo soll die Karte erscheinen? Am einfachsten ist eine eigene Seite in der Seitenleiste. Du kannst die Karte auch oben in eine Ansicht eines deiner … Dashboards einfügen. Angeboten werden nur Dashboards, die in der Oberfläche bearbeitet werden; YAML-Dashboards und die automatische Übersicht bleiben unangetastet. Das lässt sich später in den Optionen ändern.

* **Ort** (`place`)

### Folgeschritt: Ansicht wählen (`card_view`)

> Die Karte kommt oben in diese Ansicht (bei Ansichten mit Abschnitten als eigener Abschnitt).

* **Ansicht** (`view`)

---

## 2. 📱 Push aufs Handy (mit Antwort-Knöpfen) (`push`)

> Bei einem Anruf bekommt das Handy eine Push der Home-Assistant-App. Ein Tipp öffnet ChatAssistant. Die Knöpfe schicken dem Anrufer eine kurze Antwort und lehnen ab, z. B. „Bin einkaufen“. Bleibt ein Anruf unbeantwortet, wird daraus „Verpasster Anruf“ mit **Zurückrufen**.
>
> Android zeigt höchstens drei Knöpfe: die erste Antwort, **Antworten …** (eigener Text) und **Ablehnen**. Auf dem iPhone lange drücken, dann erscheinen alle.

* **Handys** (`push_targets`): Geräte mit der Home-Assistant-App. Keins gewählt = keine Push. 🌍 Verlässt das Haus: Anrufer- und Gerätename gehen über den Push-Dienst von Apple bzw. Google aufs Handy. Ohne Namen: Datenschutz → anonymisieren.
* **Nur die Handys der angerufenen Person** (`push_own_user_only`): Beim Anruf an eine persönliche Station erhält nur der angemeldete Benutzer die Push auf seinem gewählten Handy. Stationen ohne angemeldeten Benutzer (z. B. Wandtablet) und Rundumrufe schicken an alle gewählten Handys.
* **Push bei** (`push_events`): „Verpasster Anruf“ braucht das Anrufbuch (Optionen → Anrufbuch & Statistik).
* **Antwort-Knöpfe (eine pro Zeile)** (`push_replies`): Bis zu 10 Antworten, je höchstens 60 Zeichen. Der Anrufer sieht sie als „⚡ Schnellantwort: …“.

---

## 3. 📢 Ansagen auf Echo & Benutzernamen (`announce`)

> Bei einem Anruf kann ChatAssistant auf ausgewählten Echo-Geräten ansagen, wer anruft (über die Integration Alexa Media Player).
>
> Platzhalter im Text: **{anrufer}** (z. B. „Windows-PC (Demo)“), **{ziel}** (angerufenes Gerät oder „alle“), **{art}** („Anruf“ oder „Videoanruf“).

* **Benutzernamen neben dem Gerätenamen zeigen** (`show_user_name`): Zeigt z. B. „Windows-PC (Demo)“: in der Stationsliste, beim Anruf, im Chat und in Protokollen. Der Name kommt vom angemeldeten Home-Assistant-Benutzer.
* **Echo-Geräte für Ansagen** (`announce_echos`): Leer = keine Ansagen. Angesagt wird, solange es klingelt; wer vorher abnimmt oder ablehnt, unterbricht nichts. 🌍 Verlässt das Haus: Der Ansagetext mit dem Namen des Anrufers geht an Amazon.
* **Text bei Anrufen** (`announce_text`): Standard: {art} von {anrufer} für {ziel}
* **Text bei Hauskonferenz** (`announce_conference_text`): Wird gesagt, wenn jemand als Erster die Hauskonferenz startet.
* **Ruhezeit von** (`announce_quiet_from`): In diesem Zeitraum wird nicht angesagt. Leer = keine Ruhezeit.
* **Ruhezeit bis** (`announce_quiet_to`): Darf über Mitternacht gehen, z. B. 22:00 bis 07:00.

---

## 4. 🔊 Vorlesen (Stimme & Lautsprecher) (`read_aloud`)

> Ungelesene Chats und einzelne Nachrichten vorlesen lassen. Auf dem eigenen Gerät immer möglich; hier ausgewählte Echos und Lautsprecher erscheinen zusätzlich als Ausgabe. Für Echos und Lautsprecher gilt die Ruhezeit aus „Ansagen“.

* **Stimme (Sprachausgabe)** (`read_tts_engine`): Leer = Home Assistant Cloud (Nabu Casa), sonst der erste TTS-Dienst. Für eine lokale Stimme Piper (Wyoming) einrichten und hier wählen. Echos sprechen immer mit der Alexa-Stimme. 🌍 Verlässt das Haus: Vorgelesene Nachrichten gehen bei Home Assistant Cloud an Nabu Casa, bei Echos an Amazon; Piper bleibt lokal.
* **Echos und Lautsprecher zum Vorlesen** (`read_targets`): Echos laufen über Alexa Media Player, andere Lautsprecher über die gewählte Stimme.
* **Lange Nachricht ab** (`read_long_chars`): Längere Nachrichten werden in der Sammel-Ansage nur angelesen; einzeln vorgelesen immer komplett.
* **In Gruppen den Absender nennen** (`read_sender`)
* **Stummgeschaltete Chats überspringen** (`read_skip_muted`)

---

## 5. 🔔 Türklingel-Bild & Liveansicht (`doorbell`)

> Pro Türklingel wird ein Profil angelegt. ChatAssistant kann Kameras, passende Klingelsignale, Ereignisbilder und Herstellerprofile automatisch vorschlagen.

* **Türklingel zum Einrichten** (`profile_action`)

### Folgeschritt: Kamera auswählen (`doorbell_camera`)

> Erkannte Kamerageräte stehen zuerst. Eine Home-Assistant-Kamera kann direkt genutzt werden; go2rtc bleibt ein optionaler Schnellpfad.

* **Kamera** (`doorbell_camera_entity`)

### Folgeschritt: Türklingel-Profil (`doorbell_edit`)

> Nur die Fähigkeiten auswählen, die diese Türklingel wirklich hat. Standard ist eine HA-Kamera plus Event- oder Binärsensor als Klingelsignal.

* **Profil aktiv** (`enabled`)
* **Name der Türklingel** (`name`)
* **Herstellerprofil** (`adapter`)
* **Klingel-Entität** (`trigger_entity`): Wenn möglich eine Event-Entität wählen. Binärsensoren reagieren auf den gewählten Klingelzustand.
* **Klingel-Typ** (`trigger_kind`)
* **Klingel-Zustand** (`trigger_state`)
* **Event-Typ** (`trigger_event_type`): Exakten Wert aus den event_types der Event-Entität übernehmen; nur für beliebiges Event leer lassen.
* **Kamera-Entität** (`camera_entity`). Universelle Livequelle. Der Player liest direkt die Home-Assistant-Kamera.
* **Ereignisbild** (`image_entity`): Schnelle Posterquelle. Fallback ist der Kamera-Proxy.
* **go2rtc-Streamname (optional)** (`stream`): Erweiterter go2rtc-Override; für direkte HA-Kamera leer lassen.
* **Stream vorbereiten per Skript (optional)** (`prepare_script`): Optionale Alternative zum Herstelleradapter. Darf den Stream wecken, aber kein Schloss öffnen.
* **Türöffner-Skript (optional)** (`unlock_script`): Nur ein dashboard-sicheres Skript. Es muss Impulsdauer, Absicherung und Protokollierung selbst enthalten.
* **Overlay schließen nach** (`timeout_s`)
* **Nur diese Stationen (leer = alle offenen Stationen)** (`target_stations`): Leer lassen, um alle aktuell verbundenen lokalen Stationen zu erreichen.
* **Dieses Profil löschen** (`delete`): Nur das Profil wird entfernt; Kamera und Integration bleiben bestehen.
* **Push aufs Handy (Companion-App)** (`notify_targets`): Kommt auch an, wenn keine HA-Seite offen ist: Ereignisbild, Live-Kamera beim langen Drücken, zeitkritisch.
* **Knopf „Tür öffnen“ in der Push-Nachricht** (`notify_unlock`): Nur mit Türöffner-Skript. Das iPhone verlangt vorher Entsperren; gilt nur während des Klingelns (max. 3 Minuten).

---

## 6. Kameras (`cameras`)

- **Kamera hinzufügen** (`camera_add`). Wähle eine Kamera (`camera_entity`), einen Namen für den Reiter (`name`) und bei Bedarf einen go2rtc-Stream (`stream`).
- **Kamera bearbeiten oder entfernen** (`camera_choose` / `camera_choose_edit`). Wähle den Reiter (`camera_id`), ändere dieselben Felder oder entferne ihn (`delete`). Siehe [Kamera-Reiter](Türklingel#kamera-reiter).

## 7. 📝 Transkription (Untertitel & Sprachnachrichten) (`transcription`)

> ChatAssistant schreibt mit, was gesagt wird: Live-Untertitel in Anrufen und den Text von Sprachnachrichten. Dafür nutzt es die Spracherkennung von Home Assistant (Home Assistant Cloud, Whisper …), dieselbe wie Assist.
>
> … Aktuell: **…**, Sprache **…**.

* **Untertitel in Anrufen** (`call_transcription`): „Nur Home Assistant“: Untertitel nur mit eingerichteter Spracherkennung, sonst aus. „Automatisch“ und „Browser“ nutzen sonst die Spracherkennung des Browsers. 🌍 Verlässt das Haus: Chrome und Edge schicken dafür das Mikrofon-Audio an Google bzw. Microsoft.
* **Spracherkennung** (`stt_engine`): Leer = die Spracherkennung deiner bevorzugten Assist-Pipeline. 🌍 Verlässt das Haus: Bei Home Assistant Cloud geht das Audio an Nabu Casa; Whisper bleibt lokal.
* **Sprache** (`stt_language`): z. B. de-DE. Leer = Sprache der Assist-Pipeline bzw. von Home Assistant.
* **Eingehende Sprachnachrichten automatisch abschreiben** (`voice_auto_transcribe`): Der Text erscheint unter der Sprachnachricht. Aus: auf 📝 an der Sprachnachricht tippen.
* **Gesprächsprotokolle speichern** (`save_transcripts`): Was im Gespräch gesagt wurde, wird als Textdatei in /config/chatassistant/transcripts gespeichert (die neuesten 200), auch für bewusst eingeschaltete FRITZ!Box- und SIP-Festnetzgespräche. Audio wird nicht gespeichert. Im Anrufverlauf öffnet sich das Protokoll über „Protokoll“. Aus: der Text steht für zugelassene automatische KI-Zusammenfassungen zur Verfügung.

---

## 8. 🤖 KI-Assistent (Zusammenfassung & Protokolle) (`ai`)

> Welcher Assistent Anrufe zusammenfasst und Protokolle auswertet (Zusammenfassung, Aufgaben, Brainstorm). Der eingebaute Home-Assistant-Assistent kennt nur Gerätebefehle; bitte eine KI wie Google AI, OpenAI oder Anthropic wählen. Läuft der Assistent in der Cloud, verlässt der Text dafür das Haus.

* **KI-Assistent** (`conversation_agent`): Wird im Protokoll-Dialog vorgewählt und für Zusammenfassungen genutzt. 🌍 Verlässt das Haus: Die Mitschrift geht an diesen Assistenten. Bei einem Cloud-Dienst (z. B. Google AI, OpenAI) landet sie dort. Bei einem lokal eingerichteten Assistenten wie Ollama bleibt sie im Heimnetz.
* **Anrufe automatisch zusammenfassen** (`ai_summary_enabled`): Nach einem Anruf mit Mitschrift schreibt der Assistent eine kurze Zusammenfassung. Ab Werk aus. 🌍 Verlässt das Haus: die ganze Mitschrift, wenn der Assistent ein Cloud-Dienst ist.
* **Anweisung für die Zusammenfassung** (`ai_prompt`): Was der Assistent mit der Mitschrift eines Anrufs tun soll.
* **Automatische Brainstorm-Vorschläge** (`brainstorm_auto_suggestions`). Ab Werk aus. Erfordert den Brainstorm-Datenschutzmodus, einen unterstützten Assistenten und die Zustimmung zur Auswertung.

---

## 9. Wochenrückblick (`weekly_review`)

- **Wochenrückblick aktivieren** (`weekly_review_enabled`). Ab Werk aus. Wertet gespeicherte Protokolle der letzten sieben Tage aus.
- **Wochentag und Uhrzeit** (`weekly_review_day`, `weekly_review_time`). Standard Sonntag, 18 Uhr, in der Home-Assistant-Zeitzone.
- **KI-Assistent** (`weekly_review_agent`). Ein unterstützter Conversation-Agent ohne Gerätesteuerung. Siehe [Wochenrückblick](Transkription-Protokolle-und-KI#wochenrückblick).

## 10. 📊 Anrufbuch & Statistik (`statistics`)

> Home Assistant schreibt jeden Anruf mit (wer, wann, wie lange, angenommen oder verpasst). Die Anrufliste ist dann auf allen Geräten gleich, und die Karte zeigt einen Reiter **Statistik**. Alles bleibt lokal in Home Assistant.

* **Anrufbuch führen** (`call_log_enabled`): Aus: Es wird nichts gespeichert, der Reiter Statistik verschwindet auf allen Geräten.
* **Einträge aufbewahren** (`call_log_days`): Ältere Einträge werden automatisch gelöscht. 0 = unbegrenzt.
* **Wer sieht welche Anrufe** (`call_log_visibility`): Administratoren sehen immer alle Anrufe.
* **Messenger-Nachrichten zählen** (`message_stats_enabled`): Zählt ab jetzt empfangene und gesendete Nachrichten pro Chat und Tag (Telegram, WhatsApp, Signal, Matrix, Discord). Gespeichert werden nur Zahlen und Chatnamen, nie Texte. Sichtbar für Administratoren im Reiter Statistik.
* **Statistik-Sensoren** (`stats_sensors`): Legt am Hub-Gerät Sensoren an: Gesprächszeit heute und im Monat, verpasste Anrufe heute und mit dem Zähler die Nachrichten heute. Für Dashboards und Automationen.
* **Alle gespeicherten Einträge jetzt löschen** (`call_log_clear`): Löscht beim Speichern einmalig das ganze Anrufbuch. Lässt sich nicht rückgängig machen.

---

## 11. ✈️ Messenger: Telegram (eigenes Konto) (`telegram`)

> Telegram mit deinem eigenen Konto – wie die App am Handy: alle Chats, Gruppen und Verlauf im eigenen Reiter der Karte.
>
> API-ID und API-Hash bekommst du auf https://my.telegram.org unter „API development tools“. Danach schickt Telegram dir einen Login-Code in die App.

* **Telegram-Modul aktiv** (`messenger_telegram_enabled`)
* **API-ID** (`tg_api_id`)
* **API-Hash** (`tg_api_hash`)
* **Telefonnummer (mit Ländervorwahl)** (`tg_phone`)
* **Abmelden und Sitzung löschen** (`tg_logout`): Entfernt die Anmeldung von diesem Home Assistant und schaltet das Modul aus. In Telegram unter Einstellungen → Geräte siehst du die Sitzung als „Home Assistant“.

### Folgeschritt: Telegram-Login-Code (`telegram_code`)

> Telegram hat dir einen Code geschickt – meist als Nachricht vom Konto „Telegram“ in der App. Gib ihn hier ein.

* **Login-Code** (`code`)

### Folgeschritt: Zweistufige Bestätigung (`telegram_password`)

> Dein Konto ist mit einem zusätzlichen Passwort geschützt. Gib das Telegram-Cloud-Passwort ein.

* **Passwort** (`password`)

---

## 12. 🟢 Messenger: WhatsApp (gekoppeltes Gerät) (`whatsapp`)

> WhatsApp als gekoppeltes Gerät – wie WhatsApp Web – über die lokale App „WAHA WhatsApp (ChatAssistant)“. Nach dem Speichern erscheint im Messenger-Reiter ein QR-Code: am Handy WhatsApp → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen.
>
> ⚠️ WAHA nutzt das inoffizielle WhatsApp-Web-Protokoll (verstößt gegen die WhatsApp-Nutzungsbedingungen, Sperre selten, aber möglich).

* **WhatsApp-Modul aktiv** (`messenger_whatsapp_enabled`)
* **Adresse der WAHA-App** (`waha_url`): Lokale App: http://local-waha:3000
* **API-Key der WAHA-App** (`waha_api_key`)
* **WhatsApp-Präsenz abonnieren** (`waha_subscribe_presence`). Ab Werk aus. Fragt über WAHA Präsenz und Tippstatus für Einzelchats ab.
* **WhatsApp abmelden (Kopplung aufheben)** (`wa_logout`)

---

## 13. 💬 Messenger: Signal (neue Nummer oder gekoppeltes Gerät) (`signal`)

> Signal über die lokale App „Signal (ChatAssistant)“. Was möchtest du tun?
>
> • **Neue Nummer registrieren** – die Nummer wird ein eigenes Signal-Konto von Home Assistant (keine Handy-App nötig; ein Handy, das diese Nummer in Signal nutzt, wird abgemeldet).
> • **Mit Handy koppeln** – nach dem Speichern zeigt der Messenger-Reiter einen QR-Code: am Handy Signal → Einstellungen → Gekoppelte Geräte → ➕.
>
> Signal speichert keinen Verlauf auf dem Server: Die Chats beginnen mit der Verbindung und werden lokal in Home Assistant gespeichert.

* **Signal-Modul aktiv** (`messenger_signal_enabled`)
* **Adresse der Signal-App** (`signal_url`): Lokale App: http://local-signal:8080
* **Telefonnummer mit Ländervorwahl** (`signal_number`): Für die Registrierung nötig; beim Koppeln leer lassen.
* **Aktion** (`signal_action`)

### Folgeschritt: Signal: Captcha (`signal_captcha`)

> Signal möchte sicher sein, dass ein Mensch **…** registriert.
>
> 1. … öffnen und das Captcha lösen.
> 2. Den Link **„Open Signal“** mit Rechtsklick (oder lange drücken) kopieren – er beginnt mit `signalcaptcha://`.
> 3. Hier einfügen. Der Link gilt etwa eine Minute.

* **Captcha-Link** (`captcha`)

### Folgeschritt: Signal: Bestätigungscode (`signal_verify`)

> Signal hat einen Code an **…** geschickt (SMS oder Anruf). Bitte hier eingeben.

* **Bestätigungscode** (`code`)
* **Profilname (für deine Kontakte sichtbar)** (`profile_name`)
* **Signal-PIN (optional, 4–20 Zeichen)** (`pin`): Schützt die Nummer davor, dass jemand anderes sie neu registriert. Gut aufbewahren.

---

## 14. 🟩 Messenger: Matrix (beliebiger Homeserver, auch Bridges) (`matrix`)

> Dein Matrix-Konto (matrix.org oder eigener Homeserver). Räume von Bridges (Discord, Slack, IRC …) erscheinen als normale Chats.
>
> Anmeldung mit Benutzername und Passwort oder mit einem Zugangstoken (Element: Einstellungen → Hilfe & Info → Zugriffstoken), falls dein Server nur Single Sign-on erlaubt. Das Token liegt im privaten Speicher von Home Assistant, das Passwort wird nicht gespeichert.
>
> 🔒 Ende-zu-Ende-verschlüsselte Räume können hier nicht gelesen oder beschrieben werden; sie sind mit einem Schloss markiert.

* **Matrix-Modul eingeschaltet** (`messenger_matrix_enabled`)
* **Homeserver** (`matrix_homeserver`): z. B. matrix.org – kann leer bleiben, wenn du eine volle Matrix-ID wie @name:matrix.org einträgst
* **Matrix-ID oder Benutzername** (`matrix_user`)
* **Passwort (nur zum Anmelden)** (`matrix_password`): Leer lassen, um die bestehende Anmeldung zu behalten.
* **Zugangstoken (statt Passwort)** (`matrix_token`)
* **Abmelden (dieses Gerät aus dem Konto entfernen)** (`mx_logout`)

---

## 15. 🎮 Messenger: Discord (eigener Bot) (`discord`)

> Discord über einen eigenen Bot. Lege im Discord Developer Portal (discord.com/developers) eine Anwendung an, füge einen Bot hinzu, schalte unter Bot → Privileged Gateway Intents den **Message Content Intent** ein, kopiere das Token und lade den Bot auf deinen Server ein (OAuth2 → URL Generator: Scope bot, Rechte Kanäle ansehen, Nachrichten senden, Nachrichtenverlauf lesen, Dateien anhängen).
>
> Der Bot sieht die Textkanäle seiner Server und Direktnachrichten an ihn. Das Token liegt im geschützten Speicher von Home Assistant.
>
> Aktueller Bot: …

* **Discord-Modul aktiv** (`messenger_discord_enabled`)
* **Bot-Token** (`discord_token`): Leer lassen, um den aktuellen Bot zu behalten.
* **Bot-Token vergessen** (`discord_forget`)

---

## 16. Xplora-Freigaben (`xplora_access`)

- Wähle die Uhr unter dem passenden Konto (`watch`). Im nächsten Schritt (`xplora_users`) wählst du die Benutzer aus (`users`).
- Die Home-Assistant-Entitätsrechte gelten weiterhin. Die berechtigten Benutzer können den Reiter gemäß der [Xplora-Anleitung](Xplora-Uhr) nutzen.

## 17. ☎️ Festnetz (FRITZ!Box über die App Telefon) (`phone`)

> Festnetz-Anrufe in der Karte: Die App **Telefon (ChatAssistant)** meldet sich als IP-Telefon an der FRITZ!Box an, die Karten klingeln und rufen darüber an. Installiere zuerst die App (siehe Anleitung), trage dort das FRITZ!Box-Konto und dasselbe Geheimnis wie hier ein.
>
> Geheimnis gespeichert: …
>
> **Telefonbuch:** Namen bei Anrufen und die Suche beim Wählen kommen aus dem FRITZ!Box-Telefonbuch. Wähle deinen Eintrag „FRITZ!Box Tools“ oder ✏️ für einen eigenen FRITZ!Box-Zugang (ein FRITZ!Box-Benutzer mit dem Recht *FRITZ!Box Einstellungen* oder *Sprachnachrichten, Faxnachrichten, FRITZ!App Fon und Anrufliste*). Kontakte der Smartphones kommen über den Google-/iCloud-Abgleich der FRITZ!Box dorthin. Telefonbuch jetzt: …

* **Festnetz verwenden** (`phone_enabled`)
* **Adresse der App** (`phone_host`): Verwende die vorbelegte lokale Adresse, wenn die App auf diesem Home Assistant läuft, sonst ihre IP-Adresse (dann in der App listen_lan einschalten).
* **Geheimnis (wie in der App)** (`phone_secret`): Mindestens 16 Zeichen. Leer lassen, um das gespeicherte zu behalten.
* **Manager-Port (AMI)** (`phone_ami_port`): Standard 5038.
* **WebSocket-Port** (`phone_ws_port`): Standard 8188.
* **Telefonbuch aus** (`phonebook_entry`): Wird alle 6 Stunden gelesen und gemerkt, falls die FRITZ!Box nicht antwortet.
* **FRITZ!Box-Adresse (nur ✏️)** (`phonebook_host`): z. B. FRITZBOX-ADRESSE oder fritz.box
* **FRITZ!Box-Benutzer (nur ✏️)** (`phonebook_user`)
* **FRITZ!Box-Kennwort (nur ✏️)** (`phonebook_password`): Leer lassen, um das gespeicherte zu behalten.
* **CardDAV-URL (ohne FRITZ!Box)** (`carddav_url`): z. B. https://contacts.icloud.com (iCloud mit App-Passwort) oder Nextcloud-/Synology-CardDAV-Link.
* **CardDAV-Benutzer / E-Mail** (`carddav_user`)
* **CardDAV-Passwort / App-Passwort** (`carddav_password`): Leer lassen, um das gespeicherte zu behalten.

---

## 18. 🌐 Fernverbindung & Raum-Code (für Fortgeschrittene) (`remote`)

> Freunde mit eigenem Home Assistant lädst du am einfachsten in der Karte ein (Freunde → Hinzufügen). Hier stellst du nur Sonderfälle ein: eine feste Verbindung zu einem Partner, einen festen Raum-Code oder einen eigenen TURN-Server.
>
> Erkannte eigene Nabu-Casa-Adresse: …

* **Feste Partner-Verbindung einschalten** (`remote_enabled`): Nur nötig für eine fest eingetragene Verbindung ohne Einladungscode.
* **Verbindungsweg** (`remote_provider`): Wie das Home Assistant des Partners von außen erreichbar ist.
* **Name des Partners** (`remote_name`): z. B. „Demo-Partner“. Erscheint in der Stationsliste.
* **Adresse des Partners** (`remote_url`): z. B. https://xyz.ui.nabu.casa, eine Cloudflare- oder Tailscale-Adresse.
* **Gemeinsamer Schlüssel** (`shared_secret`): Beide Seiten tragen denselben Schlüssel ein.

### Eigene Adressen · Abschnitt (einklappbar)

> Damit deine Freunde dich erreichen. Meist wird die Nabu-Casa-Adresse erkannt.

* **Eigene Nabu-Casa- oder Fernzugriffs-Adresse** (`my_nabu_url`)
* **Weitere eigene Adressen (eine pro Zeile)** (`my_extra_urls`): z. B. Tailscale oder eigene Domain. Nur in deiner eigenen Karte sichtbar.

### Fester Raum-Code · Abschnitt (einklappbar)

> Für Partner ohne eigenes Home Assistant. Raum-Codes lassen sich auch direkt in der Karte erstellen und teilen.

* **Raum-Code** (`room_id`): Beide Seiten nutzen denselben Code. 🌍 Verlässt das Haus: Raum-Code und Verbindungsdaten (IP-Adressen) gehen an 0.peerjs.com; Bild und Ton gehen direkt und verschlüsselt.
* **Name des Raum-Partners** (`room_name`)

### Cloudflare Access · Abschnitt (einklappbar)

> Nur wenn das Home Assistant des Partners hinter Cloudflare Access liegt.

* **Client-ID (Service-Token)** (`cf_client_id`)
* **Client-Secret (Service-Token)** (`cf_client_secret`)

### TURN-Server & schwierige Netze · Abschnitt (einklappbar)

> Wenn Anrufe über das Internet keine Verbindung bekommen (z. B. Mobilfunk oder Anschluss ohne eigene IPv4-Adresse), leitet ein TURN-Server Bild und Ton weiter.

* **TURN-Server** (`turn_server`): z. B. turn:turn.meinedomain.de:3478
* **Benutzername** (`turn_username`)
* **Passwort** (`turn_password`)
* **TURN-Secret (empfohlen)** (`turn_secret`): Mit Secret bekommt jeder Nutzer Zugangsdaten, die nach 12 Stunden ablaufen; Benutzername und Passwort werden dann ignoriert. coturn: use-auth-secret und static-auth-secret=<gleicher Wert>.
* **Abfrage-Modus bei Anschluss ohne Portfreigabe** (`asymmetric_reverse`): Für Anschlüsse ohne erreichbaren Port (CGNAT): Dein Home Assistant fragt beim Partner nach, statt angerufen zu werden.

### Anruf-Meldungen über Home-Assistant-Dienste · Abschnitt (einklappbar)

> Ältere Variante: schickt Anrufe und Besucherfotos über vorhandene notify-Dienste. Für richtige Chats die Messenger-Module im Menü nutzen, für Push aufs Handy „Push aufs Handy“.

* **Push-Dienst für Anrufe** (`notify_service`): z. B. notify.mobile_app_handy
* **Über Telegram-Bot melden** (`telegram_enabled`)
* **Telegram-Chat-ID** (`telegram_chat_id`): Leer = alle berechtigten Chats der Telegram-Bot-Integration.
* **Besucherfoto an Telegram senden** (`telegram_send_snapshot`): 🌍 Verlässt das Haus: Das Besucherfoto geht an Telegram.
* **Über WhatsApp-notify melden** (`whatsapp_enabled`)
* **WhatsApp-Dienst** (`whatsapp_notify_service`): z. B. notify.whatsapp
* **WhatsApp-Empfänger** (`whatsapp_recipient`): den Empfänger aus deiner Notify-Einrichtung eintragen
* **Besucherfoto an WhatsApp senden** (`whatsapp_send_snapshot`): 🌍 Verlässt das Haus: Das Besucherfoto geht an WhatsApp.
* **Über Signal-notify melden** (`signal_enabled`)
* **Signal-Dienst** (`signal_notify_service`): z. B. notify.signal
* **Signal-Empfänger oder Gruppe** (`signal_recipient`): den Empfänger aus deiner Notify-Einrichtung eintragen
* **Besucherfoto an Signal senden** (`signal_send_snapshot`): 🌍 Verlässt das Haus: Das Besucherfoto geht an Signal.

---

## 19. 🛡️ Datenschutz & Speicherdauer (`privacy`)

> Lege fest, wie lange Fotos, Protokolle und Nachrichten aufbewahrt werden, was Ansagen und Push verraten und welche Server für den Verbindungsaufbau genutzt werden.
>
> STUN für Anrufe übers Internet ist ab Werk an. KI-Zusammenfassungen, Browser-Spracherkennung, Push, Echo-Ansagen, Lesebestätigungen und Messenger sind aus, bis du sie einschaltest.

* **Server für den Verbindungsaufbau (STUN/TURN)** (`ice_privacy_mode`): 🌍 Verlässt das Haus: Für Anrufe übers Internet erfahren STUN-Server deine öffentliche IP-Adresse, sonst nichts. Standard nutzt Cloudflare statt Google. „Nur lokal / eigener TURN“ nutzt keine öffentlichen Server; Anrufe von außen klappen dann nur mit eigenem TURN-Server.
* **Verhalten bei Status Abwesend** (`away_behavior`): Legt fest, ob Anrufe bei Status „Abwesend“ still klingeln oder automatisch abgewiesen werden.
* **Automatischer Schnappschuss beim Annehmen von Videoanrufen** (`auto_snapshot_on_call`): Standardmäßig aus (Privacy by Default). Der manuelle Schnappschuss-Knopf im Gespräch bleibt verfügbar.
* **Besucher-Schnappschüsse aufbewahren** (`snapshot_retention_days`): Ältere Schnappschüsse werden automatisch gelöscht (0 = keine automatische Löschung).
* **Gesprächsprotokolle aufbewahren** (`transcript_retention_days`): Ältere Transkripte werden automatisch gelöscht (0 = keine automatische Löschung).
* **Zusammenfassung im HA-Sensor verbergen** (`summary_sensor_privacy`): Verhindert, dass Anrufernamen und KI-Zusammenfassungen im HA-Sensor und den Attributen angezeigt werden.
* **Echo-Ansagen & Push-Nachrichten anonymisieren** (`anonymize_notifications`): Lässt Anrufer- und Zielnamen in Echo-Durchsagen sowie Push-Mitteilungen weg, damit sie nicht bei Amazon, Apple oder Google landen.
* **Messenger-Lesebestätigungen senden** (`messenger_send_read_receipts`): Ab Werk aus. 🌍 Verlässt das Haus: Eingeschaltet erfährt der Absender, wann du seinen Chat geöffnet hast.
* **Tippstatus senden** (`messenger_send_typing`). Ab Werk aus. Unterstützte Messenger erhalten deinen Tippstatus.
* **Lokale Linkvorschau abrufen** (`link_preview`, ab v2.74.2). Ab Werk an. Auf Anfrage holt Home Assistant Titel, Beschreibung und, falls vorhanden, ein kleines Vorschaubild direkt von der öffentlichen Zielseite. Adressen im Heimnetz werden übersprungen. Die Anzeige dieser Vorschauen in der Karte folgt in einer späteren Version. [Lokale Linkvorschau](Messenger-Module#lokale-linkvorschau)
* **Messenger-Chats in eigener SQLite-Datenbank archivieren** (`messenger_archive_enabled`): Speichert ein-/ausgehende und angesehene Nachrichten lokal in .storage/chatassistant_archive.sqlite3 für unbegrenzten Verlauf & Suche.
* **Nachrichtenarchiv aufbewahren** (`archive_retention_days`): 0 = unbegrenzter Verlauf; >0 löscht archivierte Nachrichten nach Ablauf dieser Tage.
* **Alle gespeicherten Schnappschüsse jetzt löschen** (`clear_snapshots_now`): Löscht beim Speichern sofort alle gespeicherten Besucher-Schnappschüsse.
* **Alle gespeicherten Protokolle jetzt löschen** (`clear_transcripts_now`): Löscht beim Speichern sofort alle gespeicherten Gesprächsprotokolle.
* **SQLite-Nachrichtenarchiv jetzt leeren** (`clear_archive_now`): Löscht beim Speichern sofort alle Nachrichten aus dem lokalen SQLite-Archiv.
* **Direktchat-Verlauf auf Home Assistant speichern** (`direct_chat_history`). Ab Werk an. Die Kopie auf dem Server übersteht Neustarts und ist deinem Benutzer zugeordnet.
* **Strikte Ende-zu-Ende-Verschlüsselung standardmäßig anfragen** (`direct_chat_e2ee_default`). Ab Werk aus. Beide Seiten müssen zustimmen, bevor für den gespeicherten Verlauf ausschließlich Browser-Chiffretext verwendet wird.
* **Direktchats jetzt löschen** (`clear_direct_chats_now`). Entfernt beim Speichern die gespeicherten Direktchat-Verläufe auf dieser Home-Assistant-Instanz.
