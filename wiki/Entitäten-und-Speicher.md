🏠 [Start](Home) · 🇬🇧 [English version](Entities-and-Storage)

Alle Entitäten des Geräts **ChatAssistant Hub**, Attribute, Speicherpfade und geschützte HTTP-Endpunkte.

> [!NOTE]
> Die Entitäts-IDs richten sich nach der Sprache, die Home Assistant bei der ersten Einrichtung der Integration aktiv hatte. Unten stehen jeweils die **deutschen** und **englischen** Standard-IDs.

## Datenaktualisierung

Die Karte meldet Änderungen über die lokale WebSocket-Verbindung zu Home Assistant.
Wenn eine Station beitritt, klingelt oder auflegt, aktualisiert ChatAssistant die
Stations- und Anrufsensoren direkt. Du musst die Seite dafür nicht neu laden.

- **Freunde.** ChatAssistant prüft die Erreichbarkeit alle fünf Minuten. Der Online-Status kann daher einige Minuten hinterherhinken.
- **Messenger.** Telegram meldet neue Nachrichten über Ereignisse. WhatsApp (WAHA), Signal und 🧪 Discord nutzen WebSockets. Bei Matrix wartet der Server bei laufender Synchronisierung bis zu 30 Sekunden auf Änderungen und antwortet bei neuen Nachrichten sofort.
- **Xplora.** Für Benachrichtigungen gilt das Intervall der Uhrenintegration. [Chat und Benachrichtigungen](Automationen-und-Beispiele#xplora-auslöser) werden getrennt abgerufen.
- **Lokale Speicherung.** ChatAssistant bündelt Schreibvorgänge nach Änderungen. Die Verzögerung beträgt eine Sekunde für den Lautlos-Modus, zwei für das Anrufbuch und fünf für die Nachrichtenstatistik. Diese Zeiten bestimmen nicht, wann die Karte neue Daten zeigt.

## Sensoren

| Entität (DE / EN) | Zustand | Attribute & Hinweise |
| :--- | :--- | :--- |
| `sensor.chatassistant_hub_online_stationen`<br>`sensor.chatassistant_hub_online_stations` | Anzahl registrierter Stationen | `stations` (Liste mit Details), `station_names` |
| `sensor.chatassistant_hub_aktive_gesprache`<br>`sensor.chatassistant_hub_active_calls` | Anzahl aktiver Gespräche | Berechnet aus verbundenen Stationen |
| `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung`<br>`sensor.chatassistant_hub_last_ai_call_summary` | Ab Werk deaktiviert. Text der letzten KI-Zusammenfassung *(max. 255 Zeichen im State; `unknown` bis zur ersten Zusammenfassung)* | `summary`, `caller`, `timestamp`, `transcript`, `agent_used`. `summary` und `transcript` sind vom Recorder ausgenommen (`_unrecorded_attributes`). |
| `sensor.chatassistant_hub_nachtlicht_aus_um`<br>`sensor.chatassistant_hub_night_light_off_at` | Ab Werk deaktiviert. Zeitpunkt, zu dem der Timer des [Babyphones](Babyphone#nachtlicht-und-raumklima) das nächste Nachtlicht ausschaltet. Ohne laufenden Timer `unknown` | `night_lights` (Entität und Zeitpunkt für jede Lampe, die nächste zuerst) |
| `sensor.chatassistant_hub_gesprachszeit_heute`<br>`sensor.chatassistant_hub_talk_time_today` | Heutige Gesprächszeit in `min` *(optional)* | `calls` (Anzahl angenommener Anrufe). Nur mit *Statistik-Sensoren = an*. |
| `sensor.chatassistant_hub_gesprachszeit_diesen_monat`<br>`sensor.chatassistant_hub_talk_time_this_month` | Monatliche Gesprächszeit in `min` *(optional)* | `calls`. Nur mit *Statistik-Sensoren = an*. |
| `sensor.chatassistant_hub_anrufe_heute`<br>`sensor.chatassistant_hub_calls_today` | Angenommene Anrufe heute *(optional)* | Reset um 00:00 Uhr. Nur mit *Statistik-Sensoren = an*. |
| `sensor.chatassistant_hub_verpasste_anrufe_heute`<br>`sensor.chatassistant_hub_missed_calls_today` | Verpasste Anrufe heute *(optional)* | `last_caller` (Name des letzten verpassten Anrufers; im Festnetz nur ein Name aus dem Telefonbuch, nie eine Nummer). |
| `sensor.chatassistant_hub_nachrichten_heute`<br>`sensor.chatassistant_hub_messages_today` | Messenger-Nachrichten heute *(optional)* | `received`, `sent`. Erfordert *Statistik-Sensoren = an* **und** *Messenger-Nachrichten zählen = an*. |

## Binary Sensors

| Entität (DE / EN) | Typ | Attribute & Hinweise |
| :--- | :--- | :--- |
| `binary_sensor.chatassistant_hub_anruf_klingelt`<br>`binary_sensor.chatassistant_hub_call_ringing` | – | `on`, sobald mindestens eine Station klingelt. Attribut: `ringing_stations`. |
| `binary_sensor.chatassistant_hub_festnetz_verbunden`<br>`binary_sensor.chatassistant_hub_landline_connected` | `connectivity` | `on`, wenn die Telefon-App verbunden und mindestens eine SIP-Leitung registriert ist (`unavailable`, wenn Festnetz deaktiviert). Attribute: `app_connected`, `registered`, `fritz_reachable`, `fritz_error`, `lines`, `error`, `calls`, `phonebook_contacts`, `phonebook_error`. |
| `binary_sensor.chatassistant_hub_<name>_online` | `connectivity` | Einer pro HA-Freund; Prüfung alle 5 Min. Attribute: `last_seen`, `last_talked`, `in_call`, `shared`. **Persönliche Freunde starten deaktiviert** und können unter *Einstellungen → Entitäten* aktiviert werden. Raum-Freunde haben keinen Online-Sensor. |
| `binary_sensor.chatassistant_hub_babyphone_aktiv`<br>`binary_sensor.chatassistant_hub_baby_monitor_active` | `running` | Ab Werk deaktiviert. `on`, solange mindestens ein [Babyphone](Babyphone) zuhört. Mit der Babyphone-App als Quelle: `listening`, `stream_error`. |
| `binary_sensor.chatassistant_hub_babyphone_hat_ein_gerausch_erkannt`<br>`binary_sensor.chatassistant_hub_baby_monitor_detected_noise` | `sound` | Ab Werk deaktiviert. `on` bei einem erkannten Geräusch. Attribut: `source`. |
| `binary_sensor.chatassistant_hub_baby_erkannt`<br>`binary_sensor.chatassistant_hub_baby_detected` | `sound` | Weinen erkannt, danach etwa 5 Sekunden `on`. Attribute aller Geräusch-Sensoren: `source`, `score`, `duration`. [Geräusche wählen](Babyphone#geräusche-wählen) |
| `binary_sensor.chatassistant_hub_hund_erkannt`<br>`binary_sensor.chatassistant_hub_dog_detected` | `sound` | Hund erkannt |
| `binary_sensor.chatassistant_hub_katze_erkannt`<br>`binary_sensor.chatassistant_hub_cat_detected` | `sound` | Katze erkannt |
| `binary_sensor.chatassistant_hub_maus_erkannt`<br>`binary_sensor.chatassistant_hub_mouse_detected` | `sound` | Maus erkannt |
| `binary_sensor.chatassistant_hub_alarm_erkannt`<br>`binary_sensor.chatassistant_hub_alarm_detected` | `sound` | Rauch- oder anderer Alarm erkannt |
| `binary_sensor.chatassistant_hub_eigenes_gerausch_erkannt`<br>`binary_sensor.chatassistant_hub_custom_sound_detected` | `sound` | Eigenes, angelerntes Geräusch erkannt |

## Media Player

| Entität (DE / EN) | Zustand | Attribute & Hinweise |
| :--- | :--- | :--- |
| `media_player.chatassistant_hub_babyphone_musik`<br>`media_player.chatassistant_hub_baby_monitor_music` | `playing`, `idle` oder ohne aktuellen Musikstatus `unavailable` | Ab Werk deaktiviert. [Einschlafmusik](Babyphone#musik-über-home-assistant-steuern) starten, stoppen, Lautstärke ändern und bei Bedarf Titel wechseln. `volume_level` und `media_title`, letzterer ohne Aufzeichnung im Recorder. |

## Schalter (`switch`)

| Entität (DE / EN) | Funktion | Attribute & Hinweise |
| :--- | :--- | :--- |
| `switch.chatassistant_hub_<station>_lautlos`<br>`switch.chatassistant_hub_<station>_quiet` | Lautlos-Modus pro lokaler Station | `on` = Klingelt ohne Ton, ohne Echo-Ansage und mit stiller Push (bis zum Ausschalten; Dauer über `chatassistant.set_quiet`). Attribute: `station_id`, `until`, `connected`. Stationen, die 30 Tage nicht aktiv waren, werden bereinigt. |
| `switch.chatassistant_hub_babyphone_musik`<br>`switch.chatassistant_hub_baby_monitor_music` | [Einschlafmusik](Babyphone#musik-über-home-assistant-steuern) starten und stoppen | Ab Werk deaktiviert. `on` bei Wiedergabe, sonst `off`. Ohne aktuellen Musikstatus `unavailable`. |

## Empfangene Schalter und Abdeckungen

Bei einer [Schaltfreigabe](Freunde-und-Remote-Verbindungen#einen-freund-schalten-lassen) erscheinen Lichter, Schalter, boolesche Helfer und Ventilatoren als `switch`, Abdeckungen als `cover`. Für HA-Aktionen muss ein Admin die Geräte vor Ort einzeln freigeben. Die Zustände stammen vom anderen Haus. Beim Neustart sind die Spiegel bis zur ersten Aktualisierung nicht verfügbar.

## Präsenz-Auswahlliste

`select.chatassistant_hub_prasenzstatus` (englischer Standard `select.chatassistant_hub_presence_mode`) setzt den Hub auf `online`, `away`, `dnd` oder `invisible`. Bei einem befristeten Status aus der Karte oder über `chatassistant.set_presence` steht die Ablaufzeit unter `until`.

---

## Lokale Ordner & `.storage`-Dateien

ChatAssistant legt alle Nutzerdaten außerhalb von `/config/www/` ab und liefert Dateien ausschließlich authentifiziert aus:

### Dateien unter `/config/chatassistant/`

| Pfad | Inhalt | Limit / Aufbewahrung |
| :--- | :--- | :--- |
| `/config/chatassistant/snapshots/` | Besucher-Schnappschüsse (`snap_*.jpg`) | Max. **50 Dateien** (max. 5 MB/Bild), standardmäßig 14 Tage |
| `/config/chatassistant/call_media/` | Videos & Sprachnachrichten aus dem Anruf-Chat, Nachrichten an der Tür | Max. 20 MB; **24 Stunden** abrufbar, danach löscht die nächste Bereinigung die Datei (alle 6 Stunden und beim Start) |
| `/config/chatassistant/door_messages/` | Sprachnachrichten von Besuchern der QR-Klingel | Max. **50 Nachrichten** (max. 1 MB/Datei), Frist wie beim Anrufbuch |
| `/config/chatassistant/transcripts/` | Gesprächsprotokolle (`call_*.txt`) | Max. **200 Dateien**, standardmäßig 30 Tage |
| `/config/chatassistant/ringtones/` | Hochgeladene eigene Klingeltöne | Max. **40 Dateien** (max. 3 MB/Datei) |

### Geschützte Speicherdateien unter `/config/.storage/`

* `chatassistant.shared_entities.<entry_id>` – [Geteilte Entitäten](Freunde-und-Remote-Verbindungen#entitäten-teilen) erscheinen auf einem eigenen Gerät pro Freund. ChatAssistant speichert Beschreibungen, Fristen und den Zustellstand ohne Messwerte oder Befehlssitzungen. Die Auswahl liegt in den Integrationsoptionen.
* `chatassistant.friends` – Freunde (inkl. 256-Bit-Geheimnissen) & gespeicherte Raum-Freunde
* `chatassistant.quiet` – Bekannte lokale Stationen & aktive Lautlos-Laufzeiten
* `chatassistant.call_log` – Haushaltsweites Anrufbuch (max. 10.000 Einträge, Standard-Aufbewahrung 90 Tage)
* `chatassistant.call_transcripts` – Index der gespeicherten Gesprächsprotokolle
* `chatassistant.transcripts` – Cache abgeschriebener Messenger-Sprachnachrichten (max. 3000 Einträge)
* `chatassistant.message_stats` – Tageszähler der Messenger-Nachrichten (nur Zahlen & Chatnamen)
* `chatassistant.babyphone_stats` – Tageszähler für Babyphone und Geräuschwächter (nur Zahlen, Gerätekennung & Gerätename)
* `chatassistant.child_unread` – Ungelesen-Zähler des Kinder-Messengers (Benutzer-, Konto- und Kontaktkennung, nur Zahlen)
* `chatassistant.babyphone` – gelernte Klangmerkmale des Babyphones, kein Ton
* `chatassistant.dream_post` – Liste der [Traumglas-Post](Babyphone#traumglas-post-eine-stimme-im-goldenen-glas), die Aufnahmen liegen in `/config/chatassistant/dream_post`
* `chatassistant.babyphone_receivers` – gewählte Handys für Babyphone-Alarme
* `chatassistant.door` – Einstellungen und öffentliche Texte des klassischen Türassistenten
* `chatassistant.door_flows` – eigene Gesprächsabläufe des autonomen Türassistenten
* `chatassistant.door_signs` – Schilder der QR-Klingel mit ihren Codes und hinterlassene Nachrichten
* `chatassistant.bridges` – Familiengruppen mit Mitgliedern und Zustimmungen
* `chatassistant.translations` – Zwischenspeicher der Live-Übersetzung
* `chatassistant.scheduled` – Geplante Messenger-Nachrichten (überstehen Neustarts)
* `chatassistant.once_texts` – Löschaufträge für Einmal-Texte mit Messenger, Kontokennung als Fingerabdruck, Chat- und Nachrichten-ID, Fristen und Versuchsstatus. Kein Nachrichtentext. Nach einem endgültigen Löschfehler bleiben diese Daten unbefristet gespeichert, damit der Text beim erneuten Laden des Chats nicht ins Archiv gelangt.
* `chatassistant.phonebook` – Gecachtes FRITZ!Box-Telefonbuch
* `chatassistant.ringtones` – Metadaten und Besitzer hochgeladener Klingeltöne
* `chatassistant.telegram_session`, `chatassistant.signal_history`, `chatassistant.matrix_session`, `chatassistant.discord_session` – Messenger-Sitzungen und lokaler Signal-Verlauf
* `chatassistant.direct_chats` und `chatassistant.privacy_key` – optionaler Direktchat-Verlauf und lokaler Verschlüsselungsschlüssel.
* `chatassistant.presence` und `chatassistant.user_mutes` – Hub- und Stationspräsenz sowie pro Benutzer stummgeschaltete Kontakte oder Chats.
* `chatassistant_archive.sqlite3` – optionales lokales Messenger-Archiv und importierter WhatsApp-Verlauf.
* `chatassistant.weekly_review` – letzter Wochenrückblick.
* `chatassistant.archived_chats` – bis zu 1.000 archivierte Messenger-Chats je Home-Assistant-Benutzer mit Dienst, Chat-ID, Name und Art. Wird beim Löschen des Benutzers entfernt.
* `chatassistant.starred` – bis zu 2.000 markierte Messenger-Nachrichten je Home-Assistant-Benutzer mit kurzen Vorschauen. Die Markierungen folgen der Aufbewahrungsdauer des Nachrichtenarchivs und werden beim Löschen des Benutzers entfernt. Die Bedienung erklärt [Markierte Nachrichten](Messenger-Module#markierte-nachrichten).

## Registrierte HTTP-Endpunkte

Medien, Klingeltöne und Telefon-Proxy verlangen eine Home-Assistant-Anmeldung und die jeweiligen Zugriffsrechte. Die Karte wird als statisches Frontend-Modul ausgeliefert. `/api/chatassistant/remote_signal` prüft das Partner- bzw. Freundesgeheimnis oder den einmaligen Einladungsschlüssel.

* `/chatassistant_card/chatassistant-card.js` – Selbst ausgelieferte Frontend-Karte
* `/api/chatassistant/snapshot/{filename}` – Besucher-Schnappschüsse
* `/api/chatassistant/door/{code}` & `/api/chatassistant/door/{code}/{action}` – Seite der QR-Klingel, **ohne Anmeldung**. Ohne angelegtes Schild antwortet sie immer mit „nicht gefunden“.
* `/api/chatassistant/door_message/{message_id}` – Sprachnachrichten von Besuchern, nur angemeldet
* `/api/chatassistant/call_media` & `/api/chatassistant/call_media/{media_id}` – Anruf-Chat-Medien
* `/api/chatassistant/messenger/media/{module}/{chat_id}/{message_id}` & `/api/chatassistant/messenger/upload/{module}/{chat_id}` – Messenger-Medien
* `/api/chatassistant/ringtones` & `/api/chatassistant/ringtones/{tone_id}` – Eigene Klingeltöne
* `/api/chatassistant/phone/ws` – Geschützter WebSocket-Proxy zur Festnetz-App `addon/telefon`

## Backups

* **Was im Home-Assistant-Backup liegt:** Alle geschützten Konfigurations- und Verlaufsdaten unter `/config/.storage/chatassistant*` (inklusive `chatassistant_archive.sqlite3`) sowie lokale Medien, Schnappschüsse, Protokolle und Klingeltöne unter `/config/chatassistant/`. Vor dem Backup schreibt ChatAssistant ausstehende Änderungen auf die Festplatte. Nur bei aktiviertem Archiv pausiert ChatAssistant die Schreibzugriffe und führt ein SQLite-`wal_checkpoint(TRUNCATE)` durch (eingehende Nachrichten während des Backups werden gepuffert und danach geschrieben).
* **Verschlüsselung empfohlen:** Backups enthalten aktive Messenger-Sitzungen, Freunde-Geheimnisse und lokale Verläufe. Bewahre Backups daher immer **verschlüsselt** auf (z. B. Home-Assistant-Backup-Verschlüsselung aktivieren).
* **Strenger E2EE-Modus (Geräteschlüssel):** Im strengen E2EE-Modus liegt der private Chat-Schlüssel ausschließlich lokal im Browser des jeweiligen Geräts und **nicht** im Home-Assistant-Backup. Nach einem Browser-Reset oder Geräteverlust ohne gesicherten Schlüssel sind streng E2EE-verschlüsselte Direktchat-Verläufe nicht wiederherstellbar.
