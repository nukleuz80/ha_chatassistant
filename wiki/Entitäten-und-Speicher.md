🏠 [Start](Home) · 🇬🇧 [English version](Entities-and-Storage)

Alle Entitäten des Geräts **ChatAssistant Hub**, Attribute, Speicherpfade und geschützte HTTP-Endpunkte.

> [!NOTE]
> Die Entitäts-IDs richten sich nach der Sprache, die Home Assistant bei der ersten Einrichtung der Integration aktiv hatte. Unten stehen jeweils die **deutschen** und **englischen** Standard-IDs.

## Sensoren

| Entität (DE / EN) | Zustand | Attribute & Hinweise |
| :--- | :--- | :--- |
| `sensor.chatassistant_hub_online_stationen`<br>`sensor.chatassistant_hub_online_stations` | Anzahl registrierter Stationen | `stations` (Liste mit Details), `station_names` |
| `sensor.chatassistant_hub_aktive_gesprache`<br>`sensor.chatassistant_hub_active_calls` | Anzahl aktiver Gespräche | Berechnet aus verbundenen Stationen |
| `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung`<br>`sensor.chatassistant_hub_last_ai_call_summary` | Text der letzten KI-Zusammenfassung *(max. 255 Zeichen im State; `unknown` bis zur ersten Zusammenfassung)* | `summary`, `caller`, `timestamp`, `transcript`, `agent_used`. `summary` und `transcript` sind vom Recorder ausgenommen (`_unrecorded_attributes`). |
| `sensor.chatassistant_hub_gesprachszeit_heute`<br>`sensor.chatassistant_hub_talk_time_today` | Heutige Gesprächszeit in `min` *(optional)* | `calls` (Anzahl angenommener Anrufe). Nur mit *Statistik-Sensoren = an*. |
| `sensor.chatassistant_hub_gesprachszeit_diesen_monat`<br>`sensor.chatassistant_hub_talk_time_this_month` | Monatliche Gesprächszeit in `min` *(optional)* | `calls`. Nur mit *Statistik-Sensoren = an*. |
| `sensor.chatassistant_hub_anrufe_heute`<br>`sensor.chatassistant_hub_calls_today` | Angenommene Anrufe heute *(optional)* | Reset um 00:00 Uhr. Nur mit *Statistik-Sensoren = an*. |
| `sensor.chatassistant_hub_verpasste_anrufe_heute`<br>`sensor.chatassistant_hub_missed_calls_today` | Verpasste Anrufe heute *(optional)* | `last_caller` (Name/ID des letzten verpassten Anrufers). |
| `sensor.chatassistant_hub_nachrichten_heute`<br>`sensor.chatassistant_hub_messages_today` | Messenger-Nachrichten heute *(optional)* | `received`, `sent`. Erfordert *Statistik-Sensoren = an* **und** *Messenger-Nachrichten zählen = an*. |

## Binary Sensors

| Entität (DE / EN) | Typ | Attribute & Hinweise |
| :--- | :--- | :--- |
| `binary_sensor.chatassistant_hub_anruf_klingelt`<br>`binary_sensor.chatassistant_hub_call_ringing` | – | `on`, sobald mindestens eine Station klingelt. Attribut: `ringing_stations`. |
| `binary_sensor.chatassistant_hub_festnetz_verbunden`<br>`binary_sensor.chatassistant_hub_landline_connected` | `connectivity` | `on`, wenn `addon/telefon` antwortet und an der FRITZ!Box registriert ist (`unavailable`, wenn Festnetz deaktiviert). Attribute: `app_connected`, `registered`, `error`, `calls`, `phonebook_contacts`, `phonebook_error`. |
| `binary_sensor.chatassistant_hub_<name>_online` | `connectivity` | Einer pro HA-Freund; Prüfung alle 5 Min. Attribute: `last_seen`, `last_talked`, `in_call`, `shared`. **Persönliche Freunde starten deaktiviert** und können unter *Einstellungen → Entitäten* aktiviert werden. Raum-Freunde haben keinen Online-Sensor. |

## Schalter (`switch`)

| Entität (DE / EN) | Funktion | Attribute & Hinweise |
| :--- | :--- | :--- |
| `switch.chatassistant_hub_<station>_lautlos`<br>`switch.chatassistant_hub_<station>_quiet` | Lautlos-Modus pro lokaler Station | `on` = Klingelt ohne Ton, ohne Echo-Ansage und mit stiller Push (bis zum Ausschalten; Dauer über `chatassistant.set_quiet`). Attribute: `station_id`, `until`, `connected`. Stationen, die 30 Tage nicht aktiv waren, werden bereinigt. |

---

## Lokale Ordner & `.storage`-Dateien

ChatAssistant legt alle Nutzerdaten außerhalb von `/config/www/` ab und liefert Dateien ausschließlich authentifiziert aus:

### Dateien unter `/config/chatassistant/`

| Pfad | Inhalt | Limit / Aufbewahrung |
| :--- | :--- | :--- |
| `/config/chatassistant/snapshots/` | Besucher-Schnappschüsse (`snap_*.jpg`) | Max. **50 Dateien** (max. 5 MB/Bild) |
| `/config/chatassistant/call_media/` | Videos & Sprachnachrichten aus dem Anruf-Chat | Max. 20 MB; automatische Löschung nach **24 Stunden** |
| `/config/chatassistant/transcripts/` | Gesprächsprotokolle (`call_*.txt`) | Max. **200 Dateien** |
| `/config/chatassistant/ringtones/` | Hochgeladene eigene Klingeltöne | Max. **40 Dateien** (max. 3 MB/Datei) |

### Geschützte Speicherdateien unter `/config/.storage/`

* `chatassistant.friends` – Freunde (inkl. 256-Bit-Geheimnissen) & gespeicherte Raum-Freunde
* `chatassistant.quiet` – Bekannte lokale Stationen & aktive Lautlos-Laufzeiten
* `chatassistant.call_log` – Haushaltsweites Anrufbuch (max. 10.000 Einträge, Standard-Aufbewahrung 365 Tage)
* `chatassistant.call_transcripts` – Index der gespeicherten Gesprächsprotokolle
* `chatassistant.transcripts` – Cache abgeschriebener Messenger-Sprachnachrichten (max. 3000 Einträge)
* `chatassistant.message_stats` – Tageszähler der Messenger-Nachrichten (nur Zahlen & Chatnamen)
* `chatassistant.scheduled` – Geplante Messenger-Nachrichten (überstehen Neustarts)
* `chatassistant.phonebook` – Gecachtes FRITZ!Box-Telefonbuch
* `chatassistant.ringtones` – Metadaten und Besitzer hochgeladener Klingeltöne
* `chatassistant.telegram_session`, `chatassistant.signal_history`, `chatassistant.matrix_session`, `chatassistant.discord_session` – Messenger-Sitzungen und lokaler Signal-Verlauf

## Registrierte HTTP-Endpunkte

Alle Endpunkte (außer dem mit `X-ChatAssistant-Key` bzw. Freundes-Secret geschützten `/api/chatassistant/remote_signal`) verlangen eine gültige Home-Assistant-Anmeldung:

* `/chatassistant_card/chatassistant-card.js` – Selbst ausgelieferte Frontend-Karte
* `/api/chatassistant/snapshot/{filename}` – Besucher-Schnappschüsse
* `/api/chatassistant/call_media` & `/api/chatassistant/call_media/{media_id}` – Anruf-Chat-Medien
* `/api/chatassistant/messenger/media/{module}/{chat_id}/{message_id}` & `/api/chatassistant/messenger/upload/{module}/{chat_id}` – Messenger-Medien
* `/api/chatassistant/ringtones` & `/api/chatassistant/ringtones/{tone_id}` – Eigene Klingeltöne
* `/api/chatassistant/phone/ws` – Geschützter WebSocket-Proxy zur Festnetz-App `addon/telefon`
