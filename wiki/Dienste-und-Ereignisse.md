🏠 [Start](Home) · 🇬🇧 [English version](Services-and-Events)

Referenz der Home-Assistant-Aktionen (`chatassistant.*`) und ihrer Bus-Ereignisse.

## Dienste (`chatassistant.*`)

### Aktionen und eingeschränkte Benutzer

Hast du einen Benutzer unter [Erlaubte Bereiche je Benutzer](Einstellungen#22--erlaubte-bereiche-je-benutzer-user_access) eingeschränkt, gilt das auch für diese Aktionen:

| Aktion | Was er braucht |
| :--- | :--- |
| `call` | Bereich **Anrufe, Video, Konferenz, Rundruf und Freunde**, und `caller_id` muss eine eigene Station sein |
| `generate_summary` | Bereich **Anrufe, Video, Konferenz, Rundruf und Freunde**, **Festnetz** oder **Anrufbuch, Protokolle und Statistik** |
| `search_transcripts` | Bereich **Anrufbuch, Protokolle und Statistik** |
| `set_dnd`, `set_quiet`, `set_presence` | Eigene Station, nicht für das ganze Haus |
| Alle anderen | Administrator, wie bei jedem Benutzer |

- **Eigene Station:** Ein Gerät, das gerade mit seinem Benutzer verbunden ist.
- **Skripte:** Startet der Benutzer ein Skript selbst, gelten seine Grenzen auch darin.
- **Automationen:** Sie laufen ohne Benutzer und dürfen alles, auch wenn er den Auslöser betätigt hat, zum Beispiel einen Schalter.

### `chatassistant.call`

Fordert eine lokale Dashboard-Station auf, einen Anruf an eine andere Station oder an alle (`all`) aufzubauen.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `caller_id` | Ja | – | ID der lokalen Station, die den Ruf startet |
| `target_id` | Ja | – | Ziel-Stations-ID oder `'all'` für Rundruf |
| `call_mode` | Nein | `video` | `video` oder `audio` |

```yaml
action: chatassistant.call
data:
  caller_id: wandtablet_flur
  target_id: all
  call_mode: video
```

*(Hinweis: Ist `caller_id` offline, bereits im Gespräch oder gleich `target_id`, wird ein `ServiceValidationError` ausgelöst.)*

---

### `chatassistant.babyphone`

**🧪 Experimentell** · Nur für Administratoren. Die lokale Station muss geöffnet sein und Kamera sowie Mikrofon zulassen. Zum Stoppen genügen `station_id` und `active: false`.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `station_id` | Ja | – | ID der Kamerastation |
| `active` | Ja | – | Starten oder stoppen |
| `detect` | Nein | `[baby]` | Geräusche frei kombinieren, mindestens ein Profil |
| `profiles` | Nein | `{}` | Einstellungen je Profil, siehe unten |
| `priority` | Nein | `[]` | Vorrang bei gleichzeitigen Treffern, z. B. `[baby, cat]` |
| `targets` | Nein | `[]` | Verbundene lokale Stationen für Bild, Ton und Klingeln |
| `dark` | Nein | `false` | Anzeige bis auf Status und Bedienelemente abdunkeln |
| `listener_warning` | Nein | `true` | Melden, wenn die Live-Ansicht am letzten Elterngerät abreißt |
| `sensitivity` | Nein | 60 | 1–100, Empfindlichkeit des Lautstärkealarms bei Ausfall von YAMNet |
| `cry_prefilter` | Nein | `auto` | 1–100, höhere Werte lassen leisere Geräusche zu YAMNet durch |
| `cry_sensitivity` | Nein | `medium` | Weinerkennung mit `low` (0,30), `medium` (0,20) oder `high` (0,15) |
| `duration` | Nein | 2 | Mindestdauer in Sekunden (1–30, bei Weinen mindestens 2) |
| `cooldown` | Nein | 60 | Alarmpause in Sekunden (5–3600) |
| `phones` | Nein | `[]` | Liste externer Push-Dienste mit Präfix `mobile_app_` ohne `notify.` |
| `echo` | Nein | `[]` | Liste von Mediaplayern für Alexa-Durchsagen |
| `watch` | Nein | – | Xplora-Nachrichtensensor für eine Textmeldung |

Mit `auto` misst die Weinerkennung die ersten 25 Sekunden Ton. Bis dahin gilt der Vorfilterwert 80. Danach bleibt die Schwelle beim doppelten RMS-Median (rund 6 dB über dem Ruhepegel, mindestens 0,0001 RMS). Für einen festen Wert die Automatik in der Karte abwählen oder in YAML 1–100 angeben. Der Lautstärkealarm bleibt unabhängig davon.

Das Babyphone fordert Mono ohne Echounterdrückung, Rauschunterdrückung und automatische Verstärkung an. Der Status zeigt die vom Browser gemeldeten Einstellungen (`?` für unbekannt). Bei `OverconstrainedError` versucht es die Standardeinstellungen.

```yaml
action: chatassistant.babyphone
data:
  station_id: nursery_tablet
  active: true
  targets: [parent_phone, living_room]
  dark: true
```

#### Geräuschwächter (experimentell)

In der Karte die gewünschten Geräusche ankreuzen. Alle Profile teilen sich Vorfilter und eine lokale YAMNet-Auswertung je Fenster. Nur `baby` nutzt die persönliche Weinerkennung, Rückmeldungen und bei Ausfall den Lautstärkealarm.

- `dog` erkennt Bellen, Heulen, Winseln und Knurren, `cat` Miauen, Schnurren, Fauchen und Katzenjammer.
- `mouse` steht für die ganze Klasse „Rodents, rats, mice“. `alarm` umfasst Rauchmelder, Glas, Zersplittern und Schreie. Fehlalarme und verpasste Geräusche sind möglich.
- `custom` benötigt `classes` mit YAMNet-Indizes ab 0 aus `yamnet_label_list.txt` im mitgelieferten Modell. Beispielsweise bedeutet `[70, 78]` Bellen oder Miauen.

Pro Profil gilt der höchste Klassenscore. `min_score` (0,001–1) ersetzt die Standardschwelle von 0,20 bzw. bei Baby die Einstellung `cry_sensitivity`. Die erste gleichzeitig erkannte Klasse in `priority` hat Vorrang vor den übrigen dort genannten Profilen. Alle anderen laufen parallel.

`duration`, `cooldown`, `targets`, `phones`, `echo` und `watch` werden vom Dienst übernommen, sofern das Profil sie nicht überschreibt. Für `targets`, `phones` und `echo` sind je Liste maximal 20 Einträge erlaubt. Mit `[]` lässt sich eine Liste leeren. Jede ausgewählte Zielstation darf Bild und Ton der Sitzung abrufen. Externe Ziele sind ab Werk aus. `frigate` wählt einen Audio-Binärsensor. `mode: trigger` (Standard mit Sensor) meldet die steigende Flanke auch bei schlafender Kamera. `confirm` verlangt für lokale Treffer den Zustand `on`, `off` deaktiviert Frigate. Die zentrale Frigate-Einstellung gilt nur für Baby.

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

Alle sechs Profile haben dauerhaft einen standardmäßig aktivierten Binärsensor. Die Profilwahl steuert nur die Erkennung. Manuell deaktivierte Sensoren bleiben deaktiviert.

Ein aktivierter Sensor bleibt ohne laufende Sitzung verfügbar und steht auf `off`. Während der Sitzung bleibt er unabhängig von der Alarmpause fünf Sekunden nach dem letzten Treffer auf `on`. Die Attribute zeigen Quelle (`source`), Mindestscore (`score`) und Treffersekunden im Prüfzeitfenster (`duration`). Frigate liefert nur die Quelle. Beispiel für fünf Minuten Bellen bei leerer Wohnung, Sensor-ID anpassen.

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
      message: "Der Hund bellt seit fünf Minuten."
```

---

### `chatassistant.babyphone_retrain`

Nur für Administratoren, ohne Felder. Home Assistant trainiert Weinen und Hund getrennt und lokal, nach jeweils 40 neuen Fenstern oder auf Abruf. Für den Hund sind drei bestätigte Alarme und drei Fehlalarme nötig, gelernt wird eine kleine Korrektur zu den Hundeklassen von YAMNet. Für Weinen gilt: Mindestens zwei Rückmeldungen sind nötig. Die neueste und jede fünfte frühere Rückmeldung dienen der Prüfung. Ausgangspunkt und Anker sind die ausgelieferten Gewichte. Bei höherem Prüfverlust bleiben die bisherigen Gewichte aktiv. Die Babyphone-Ansicht an der Kamera zeigt die Ablehnung an.

```yaml
action: chatassistant.babyphone_retrain
```

Die erste Bewertung eines YAMNet-Alarms zählt. Offene Alarme bleiben bis zum nächsten Start desselben Geräts bewertbar. Die Kamera sendet zu jedem Alarm Merkmalsvektoren (1.024 Zahlen pro Fenster) über den angemeldeten WebSocket. Home Assistant hält sie im Arbeitsspeicher, speichert nur bewertete lokal in `.storage` und entfernt die ältesten ab 2.000 Beispielen je Geräusch. Kein Ton wird gespeichert. Die Merkmale gehen weder an eine KI noch an Dritte. Die Diagnose enthält nur die Anzahl je Bewertung, den letzten Trainingszeitpunkt und das Prüfergebnis (`accepted`, `rejected` oder `insufficient`). Fehlt NumPy, meldet die Diagnose `unavailable`. Die Erkennung läuft mit den bisherigen Gewichten weiter.

### `chatassistant.babyphone_reset`

Nur für Administratoren. Löscht für alle Räume Beispiele, Prüfergebnis und persönliche Gewichte. Mit `sound: baby` oder `sound: dog` betrifft das nur Weinen oder nur den Hund, ohne Angabe beides. Die Kameras verwenden wieder die mitgelieferten Gewichte. Dieselbe Aktion gibt es in den Feineinstellungen des Babyphones.

```yaml
action: chatassistant.babyphone_reset
data:
  sound: dog
```

---

### `chatassistant.set_dnd`

Schaltet den Modus „Bitte nicht stören“ für eine verbundene lokale Station ein oder aus.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `station_id` | Ja | – | Stations-ID |
| `dnd` | Nein | `true` | `true` = Nicht stören ein, `false` = aus |

```yaml
action: chatassistant.set_dnd
data:
  station_id: wandtablet_schlafzimmer
  dnd: true
```

---

### `chatassistant.reload_cards`

Administratoren können lokale Stationen mit älterer Karte bitten, die Seite neu zu laden. [Stationen aus der Ferne neu laden](Fehlerbehebung-und-FAQ#stationen-aus-der-ferne-neu-laden) erklärt, wann die Tabs warten und wann du selbst neu laden musst.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `stations` | Nein | Alle verbundenen veralteten Stationen | 1–200 unterschiedliche lokale Stations-IDs. Eine unbekannte ID bricht die gesamte Anfrage ab. |

```yaml
action: chatassistant.reload_cards
data:
  stations: [wall_tablet]
response_variable: ergebnis
```

Lasse `data` weg, um alle veralteten Stationen anzufragen. Die optionale Antwort `ergebnis.stations` enthält für jede ID den aktuellen Stand. Die Aktion wartet das Neuladen nicht ab. Den Fortschritt siehst du unter **Stationen**.

| Stand | Bedeutung |
| :--- | :--- |
| `sent` | Angefragt, Antwort steht noch aus |
| `waiting` | Der Tab wartet auf fünf freie Sekunden |
| `reloading` | Die Seite lädt neu |
| `failed` | Der Versuch ist gescheitert oder der Tab konnte ihn nicht speichern |
| `current` | Die Karte ist bereits aktuell |
| `offline` | Bekannte Station nicht erreichbar, kein Auftrag vorgemerkt |

---

### `chatassistant.set_quiet`

Aktiviert oder beendet den **Lautlos-Modus** einer Station (funktioniert auch, wenn die Station gerade offline ist).

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `station_id` | Ja | – | ID der Station |
| `duration` | Nein | `always` | `1h`, `8h`, `morning` (bis 7 Uhr), `always` oder `off` |
| `minutes` | Nein | – | Eigene Dauer in Minuten (`1`–`10080`), überschreibt `duration` |

```yaml
action: chatassistant.set_quiet
data:
  station_id: wandtablet_kinderzimmer
  duration: morning
```

---

### `chatassistant.set_presence`

Setzt den Präsenzstatus für das ganze Zuhause oder eine Station. Bei `invisible` sehen Freunde dich nicht online, und eingehende Anrufe werden abgelehnt.

| Feld | Pflicht | Beschreibung |
| :--- | :--- | :--- |
| `presence` | ja | `online`, `away`, `dnd` oder `invisible` |
| `station_id` | nein | Eine lokale Station; leer = ganzes Zuhause |
| `duration` | nein | `1h`, `8h`, `morning` (bis 7 Uhr), `always` *(Standard)* oder `off` (zurück auf online) |
| `minutes` | nein | Eigene Dauer in Minuten (1–10080), ersetzt `duration` |

```yaml
action: chatassistant.set_presence
data:
  presence: away
  duration: 8h
```

### `chatassistant.read_unread`

Liest ungelesene Messenger-Chats auf einem Echo oder Lautsprecher vor und markiert sie danach als gelesen (ohne Lesebestätigung nur lokal). Nur für Administratoren. Stimme und Lautsprecher: *Konfigurieren → 🔔 Benachrichtigungen & Ansagen → 🔊 Vorlesen*.

| Feld | Pflicht | Beschreibung |
| :--- | :--- | :--- |
| `target` | ja | Echo (Alexa Media Player) oder anderer `media_player` |
| `modules` | nein | Nur diese Messenger (`telegram`, `whatsapp`, `signal`, `matrix`, `discord`); leer = alle |
| `include_muted` | nein | Auch stummgeschaltete Chats (Standard `false`) |
| `mark_read` | nein | Danach als gelesen markieren (Standard `true`) |
| `max_chats` | nein | Höchstens so viele der neuesten Chats (1–30, Standard 10) |
| `ignore_quiet` | nein | Auch während der Ruhezeit aus „Ansagen“ (Standard `false`) |

```yaml
# Beim Heimkommen ungelesene Telegram- und WhatsApp-Chats in der Küche vorlesen
action: chatassistant.read_unread
data:
  target: media_player.echo_kueche
  modules: [telegram, whatsapp]
  max_chats: 5
```

### `chatassistant.send_messenger_message`

Sendet Text, ein Kamerabild oder beides an freigegebene Chats. Automationen und Skripte dürfen ohne Benutzerkontext senden. Bei einem Aufruf mit Benutzerkontext sind Administratorrechte erforderlich.

| Feld | Pflicht | Beschreibung |
| :--- | :--- | :--- |
| `messenger` | ja | `whatsapp`, `telegram`, `signal`, `matrix`, `discord` oder `playstation` |
| `contact` | ja | 1–20 freigegebene Chats. Wähle aus der Liste oder gib gespeicherte Namen oder Chat-IDs ein. IDs haben Vorrang. Gib Namen mit den gleichen Satzzeichen und Emojis ein. Groß- und Kleinschreibung spielt keine Rolle. Wähle Namen, die wie Chat-IDs aussehen, aus der Liste aus. |
| `message` | außer bei einem Bild | Bis zu 4.096 Zeichen nach Auswertung der Vorlage |
| `camera_entity` | nein | Aktuelles JPEG oder PNG bis 5 MiB. Der Messenger kann eine kleinere Grenze vorgeben. |

- **Empfänger freigeben** unter [Kontakte für Automationen](Einstellungen#-kontakte-für-automationen-action_contacts). Ab Werk ist der Versand gesperrt. Alle angemeldeten Benutzer sehen freigegebene Namen und IDs. Der Editor speichert die Auswahl als `messenger:chat_id`. Sie muss zum gewählten Messenger passen. Auch manuell eingegebene Empfänger brauchen eine Freigabe.
- **Vor dem Versand** prüft die Aktion alle Empfänger und holt das Bild einmal ab. Mehrdeutige Namen, ein nicht verfügbarer Messenger, fehlender Text ohne Bild oder ein unbrauchbares Bild stoppen den gesamten Auftrag. Bei Matrix musst du dem Raum beigetreten sein und er muss nachweislich unverschlüsselt sein.
- Beim **Versand** überspringt die Aktion doppelte Empfänger und fährt nach einzelnen Fehlern mit den übrigen Chats fort. Die Fehlermeldung nennt fehlgeschlagene, teilweise gesendete oder unbestätigte Zustellungen anhand der Position in der Eingabeliste, beginnend bei 1. Prüfe vor erneutem Versand den Verlauf. Die Aktion wiederholt unklare Sendungen nie automatisch.
- Die **Versandgrenze** liegt bei 20 Sendeversuchen in jeweils 60 Sekunden über alle Aufrufe hinweg. Jeder Discord-Textteil zählt einzeln. Discord-Bildunterschriften dürfen höchstens 2.000 Zeichen enthalten. PlayStation akzeptiert Bilder bis 1 MiB und sendet den Text getrennt.
- Das **interne Ereignis zum Dienstaufruf** enthält als Eingabe nur den Messenger. Bei Fehlern im Hintergrund bleiben Nachricht, Empfänger und Kamera aus dem Fehlerprotokoll des Dienstes heraus. Automationen und ihre Ablaufverfolgung können weiterhin private Daten enthalten. Übergib bei Aufrufen aus Python jedes Mal ein neues Dictionary, da die Prüfung die privaten Felder daraus entfernt.

```yaml
action: chatassistant.send_messenger_message
data:
  messenger: telegram
  contact: Familiengruppe
  message: "Die Waschmaschine ist fertig."
response_variable: gesendet
```

Die optionale Antwort nennt unter `messages` je Chat `messenger`, `chat_id` und `message_id`. Die ID gehört zum letzten Teil mit ID und bleibt leer, falls der Messenger keine liefert. Offene Karten zeigen jeden Teil mit ID sofort an. Siehe [Automationen und Beispiele](Automationen-und-Beispiele#8-waschmaschine-fertig-als-messenger-nachricht).

### `chatassistant.send_broadcast_message`

Speist eine externe Textnachricht (max. 2000 Zeichen) in den In-Call-Chat-Drawer aller verbundenen lokalen Stationen ein.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `message` | Ja | – | Nachrichtentext (1–2000 Zeichen) |
| `sender` | Nein | `System` | Absendername (max. 64 Zeichen) |
| `platform` | Nein | `system` | Badge-Typ: `whatsapp`, `signal`, `telegram` oder `system` |

```yaml
action: chatassistant.send_broadcast_message
data:
  message: "Paketbote steht am Gartentor!"
  sender: "Tor-Sensor"
  platform: system
```

---

### `chatassistant.announce_with_replies`

Schickt eine Durchsage mit Antwortknöpfen an ausgewählte Handys, auf Wunsch auch an Stationen und Echos. Nur für Administratoren.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `message` | Ja | – | Durchsage, bis zu 300 Zeichen |
| `phones` | Ja | – | 1–20 Companion-Apps, z. B. `mobile_app_example` (ohne `notify.`) |
| `replies` | Nein | „Komme“, „5 Minuten“, „Bin unterwegs“ | 1–3 Knöpfe mit je bis zu 60 Zeichen |
| `stations` | Nein | `[]` | Stations-IDs für eine zusätzliche Chatnachricht ohne Knöpfe |
| `echoes` | Nein | `[]` | Echo-Geräte, die die Durchsage vorlesen. Sie zählen nicht als Antwort. |
| `timeout` | Nein | 30 | Wartezeit in Sekunden (1–300) |

```yaml
action: chatassistant.announce_with_replies
data:
  message: "Essen ist fertig!"
  phones: [mobile_app_example]
  timeout: 60
response_variable: antworten
```

Die Rückgabe enthält `announcement_id`, `answered`, `total` und `counts` in der Reihenfolge der Knöpfe. Jede Antwort löst außerdem das Ereignis `chatassistant_announcement_progress` aus. Pro Handy zählt die erste Antwort.

### `chatassistant.search_transcripts`

Durchsucht deine gespeicherten Gesprächsprotokolle lokal nach einem Text. Du findest nur Protokolle, die dein Konto auch in der Karte sehen darf.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `query` | Ja | – | Suchtext innerhalb einer Zeile, 1–100 Zeichen, Groß- und Kleinschreibung egal |
| `limit` | Nein | 10 | Höchstzahl der Gespräche (1–30), neueste zuerst |

```yaml
action: chatassistant.search_transcripts
data:
  query: "Handwerker"
response_variable: treffer
```

Home Assistant gibt den Suchtext im Ereignis `call_service` weiter. Suche deshalb nicht nach vertraulichen Angaben.

---

### `chatassistant.transcribe`

Schreibt eine Audiodatei oder eine Messenger-Sprachnachricht über Home Assistant STT ab und gibt den Text als `response_variable` zurück (`SupportsResponse.ONLY`).

| Feld | Pflicht | Beschreibung |
| :--- | :--- | :--- |
| `file` | *(entweder `file` oder `message_id`)* | Pfad zur Datei (max. 20 MB; erlaubt sind `/media`, `/config/www` und `allowlist_external_dirs`) |
| `module` | *(bei `message_id`)* | `telegram`, `whatsapp`, `signal`, `matrix` oder `discord` über YAML |
| `chat_id` | *(bei `message_id`)* | Chat-ID im Messenger |
| `message_id` | *(entweder `file` oder `message_id`)* | ID der Sprachnachricht |
| `language` | Nein | Sprachcode wie `de-DE` (leer = Standard aus Einstellungen) |

```yaml
action: chatassistant.transcribe
data:
  file: /media/klingel/nachricht.ogg
  language: de-DE
response_variable: ergebnis
# Rückgabe bei Datei: ergebnis.text, ergebnis.engine, ergebnis.language
# Rückgabe bei Messenger-Nachricht: ergebnis.text
```

---

### `chatassistant.generate_summary`

Erzeugt über den konfigurierten Conversation-Agent eine KI-Zusammenfassung für beliebigen Text.

Die Aktion meldet einen Fehler, wenn der Text leer ist, KI-Zusammenfassungen deaktiviert sind oder die Zusammenfassung fehlschlägt.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `text` | Ja | – | Gesprächs- oder Nachrichtentext |
| `caller` | Nein | `Besucher` | Name des Anrufers / Besuchers |

```yaml
action: chatassistant.generate_summary
data:
  text: "Das Paket liegt in der Paketbox."
  caller: "Zustelldienst"
```

---

### `chatassistant.test_doorbell`

Administratoren können ein Klingeln für ein aktives Türklingelprofil auslösen. Ohne `profile_id` verwendet die Aktion das erste aktive Profil. `push` ist standardmäßig `true`. Mit `false` prüfst du die Anzeige ohne Handy-Benachrichtigungen. Filtere in Automationen nach `action: ring`, damit sie nur auf echtes Klingeln reagieren.

Die optionale Antwort enthält `profile`, die Anzahl der erreichten Stationen in `stations` und einen Eintrag je Push-Ziel in `push`. `result` ist `sent` bei erfolgreicher Übergabe an Home Assistant, `missing` bei fehlender Notify-Aktion oder `failed` bei einem Versandfehler. Bei `failed` enthält `error` den Typ des Fehlers. Die Aktion versucht weiterhin die übrigen Push-Ziele. Bei `push: false` oder ohne konfigurierte Ziele ist `push` eine leere Liste.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `profile_id` | Nein | – | ID des Türklingelprofils (leer = erstes aktives Profil) |
| `push` | Nein | `true` | `true` = mobile Push-Benachrichtigungen senden, `false` = nur Anzeige testen |

```yaml
action: chatassistant.test_doorbell
data:
  push: false
response_variable: klingeltest
```

### `chatassistant.door_talkback_test`

Spricht einen Testsatz draußen über die Eufy-Klingel, ohne Klingeln und ohne Benachrichtigung. Nur für Administratoren. Das Klingelprofil muss auf **Autonom (Klingel)** stehen.

| Feld | Pflicht | Beschreibung |
| :--- | :--- | :--- |
| `text` | Ja | Bis zu 300 Zeichen und 30 Sekunden |
| `profile_id` | *(bei mehreren autonomen Profilen)* | ID des Klingelprofils |
| `variant` | Nein | Klangvariante, Standard ist `standard`. Weitere Felder zur Tonübertragung erklärt der Aktionseditor. |

```yaml
action: chatassistant.door_talkback_test
data:
  text: "Das ist ein Test."
```

---

### `chatassistant.door_camera_audio_test`

Misst Sprechbeginn (`time_to_first_audio_s`), Stream-Verzögerung (`stream_delay_s`), Echo-Nachlauf (`echo_tail_s`) und Stream-Aufbauzeit (`stream_start_s`) über eine in ChatAssistant eingerichtete Reolink-Kamera, ohne Aufnahmen zu speichern. Nur für Administratoren. Braucht eine Antwortvariable.

| Feld | Pflicht | Beschreibung |
| :--- | :--- | :--- |
| `camera_entity` | Ja | In ChatAssistant eingerichtete Kamera-Entität |
| `text` | Nein | 1 bis 300 Zeichen; Standard ist ein kurzer Satz in der Sprache des Hauses |
| `repeat` | Nein | Anzahl der Messungen (1 bis 5, Standard 3) |

```yaml
action: chatassistant.door_camera_audio_test
data:
  camera_entity: camera.example_door
  repeat: 3
response_variable: ergebnis
```

---

### `chatassistant.door_flow_get`, `door_flow_set`, `door_flow_reset`

Lesen, speichern oder verwerfen den [eigenen Gesprächsablauf](Autonomer-Türassistent#ablauf-bearbeiten-und-testen) einer Klingel. Nur für Administratoren. Für die Bedienung von Hand ist das Formular in den Integrationsoptionen einfacher.

| Feld | Aktion | Beschreibung |
| :--- | :--- | :--- |
| `profile_id` | alle, Pflicht | ID des Klingelprofils aus `chatassistant_doorbell_event` |
| `revision` | `set`, `reset` | Revision aus `door_flow_get`. Verhindert, dass du zwischenzeitliche Änderungen überschreibst. |
| `flow` | `set`, Pflicht | Objekt mit `schema: 1`, `start` und `steps` |

`door_flow_get` gibt `flow`, `revision` und `custom` zurück und braucht eine Antwortvariable.

---

### `chatassistant.door_decision`

Beantwortet eine offene Rückfrage des autonomen Türassistenten oder beendet das Gespräch mit einer Schnellantwort. Nur für Administratoren. Öffnet keine Tür.

| Feld | Pflicht | Beschreibung |
| :--- | :--- | :--- |
| `session` | Ja | Sitzung aus `chatassistant_door_step` oder `chatassistant_door_decision` |
| `answer` | *(entweder `answer` oder `reply`)* | `true` für Ja, `false` für Nein |
| `reply` | *(entweder `answer` oder `reply`)* | `coming`, `leave`, `tomorrow` oder `takeover`, siehe [Antworten vom Handy](Autonomer-Türassistent#antworten-vom-handy) |

---

### `chatassistant.weekly_review`

Administratoren können den aktivierten [Wochenrückblick](Transkription-Protokolle-und-KI#wochenrückblick) auf Abruf starten. Die Aktion hat keine Eingabefelder und braucht eine Antwortvariable. Das Ergebnis enthält `period_start`, `period_end`, `transcript_count`, `summary` und `open_points`. Jeder offene Punkt enthält `text`, `in_brainstorm` und `brainstorm_category`.

```yaml
action: chatassistant.weekly_review
response_variable: rueckblick
```

## Native Bus-Ereignisse

### `chatassistant_call_event`

Wird bei Anrufereignissen und gespeicherten Protokollen ausgelöst:

| `action` | Typische Felder | Bedeutung |
| :--- | :--- | :--- |
| `incoming_call` | `caller_id`, `caller_name`, `call_mode`, ggf. `callee_id`, `callee_name`, `is_remote` | Eingehender 1:1- oder Remote-Anruf |
| `broadcast_incoming_call` | `caller_id`, `caller_name`, `call_mode` | Eingehender Rundruf an alle Stationen |
| `call_connected` | `caller_id`, `callee_id`, `call_mode` | Anruf wurde angenommen |
| `call_rejected` | `caller_id`, `callee_id`, `reason` | Anruf abgelehnt (z. B. `busy`, `dnd`, `declined`) |
| `call_ended` | `station_id`, `peer_id`, `reason` | Gespräch beendet |
| `transcript_saved` | `lines` | Gesprächsprotokoll wurde gespeichert |

### `chatassistant_phone_event`

Das Ereignis meldet Anrufe und Verbindungsprobleme. Ist die Telefon-App über AMI zwei Minuten lang nicht erreichbar, meldet ChatAssistant `ami_unreachable` als `action` und `reason` und legt einen Reparaturhinweis an. Bei Wiederverbindung folgt `ami_recovered`. Die Anruffelder entfallen bei diesen Meldungen.

| Feld | Werte / Beispiel |
| :--- | :--- |
| `action` | `incoming`, `outgoing`, `answered`, `ended`, `hold`, `unhold`, `transferred`, `transferred_in`, `assistant`, `fritz_unreachable`, `fritz_recovered`, `ami_unreachable`, `ami_recovered` |
| `direction` | `in` oder `out` |
| `number` | Rufnummer |
| `name` | Kontaktname (aus FRITZ!Box-Telefonbuch bzw. Caller-ID) |
| `station_id` | Beteiligte Station |
| `status` *(bei `ended`)* | `answered`, `missed`, `declined`, `no_answer` |

Bei Anrufen können `line` und `line_label` enthalten sein. Weiterleitungsereignisse enthalten Ausgangs- und Zielstation. Bei Leitungsfehlern kann `reason` enthalten sein, bei mehreren Leitungen auch `line`.

> [!NOTE]
> Der Home-Assistant-Recorder speichert Events inklusive Rufnummer in der Datenbank. Schließe `chatassistant_phone_event` bei Bedarf in deiner `recorder:`-Konfiguration aus.

### `chatassistant_door_unlock_requested`

Ausgelöst, wenn jemand in Telegram auf `[🔓 Haustür öffnen]` (`/ca_door`) tippt *(erfordert eine gesetzte `telegram_chat_id` in den ChatAssistant-Optionen)*:
* Felder: `source` (`"telegram"`), `chat_id`, `user_id`

### `chatassistant_doorbell_event`

- `action: ring` bei echtem Klingeln, `test_ring` beim Testklingeln. Felder sind `profile_id`, `profile_name`, `adapter`, `ring_entity`, `camera_entity`, `stations` und `push_targets`.
- `action: push` meldet einen Sendeversuch je Ziel. Felder sind `profile_id`, `profile_name`, `target`, `result`, `error` und `test`. Eine erfolgreiche Übergabe bedeutet, dass Home Assistant den Versandauftrag angenommen hat.

### `chatassistant_door_sign_event`

Meldet Besuche über die QR-Klingel. `action` ist `ring`, `answered`, `missed` oder `message`. Weitere Felder sind `sign_id` und `sign_name`. Texte und Daten des Besuchers stehen nicht darin.

> [!IMPORTANT]
> Jeder mit dem Code kann dieses Ereignis auslösen, auch von weit weg. Öffne damit keine Tür.

### `chatassistant_door_step` und `chatassistant_door_decision`

Melden den Fortschritt des autonomen Türassistenten und offene Rückfragen ans Haus. Felder und eine Beispielautomation stehen unter [Autonomer Türassistent](Autonomer-Türassistent#ereignisse-und-rückfrage-ans-haus).

### `chatassistant_ai_summary_ready`

Wird ausgelöst, wenn eine KI-Zusammenfassung vorliegt. Das Ereignis enthält `caller` und `timestamp`. Der [Zusammenfassungssensor](Entitäten-und-Speicher#sensoren) kann abhängig von den Datenschutzoptionen Zusammenfassung und Transkript anzeigen.

### `chatassistant_xplora_message`

Wird ausgelöst, wenn eine neue Nachricht von der Uhr erkannt wurde. Felder sind `device_id`, `direction` (`incoming`), `media_type` und `timestamp_ms`. Damit kannst du eine Automation starten. Siehe [Xplora-Beispiele](Automationen-und-Beispiele#xplora-auslöser).

### `chatassistant_messenger_call`

Wird ausgelöst, wenn ein Anruf über WhatsApp, Telegram oder Signal klingelt und wenn er endet. Felder sind `state` (`ringing` oder `ended`), `module`, `chat_id`, `name`, `video` und `group`. `name` ist leer, wenn WhatsApp statt der Nummer nur eine interne Kennung liefert. Spätestens nach 60 Sekunden folgt `ended`, auch wenn der Dienst das Ende nicht meldet.

### `chatassistant_incoming_message` (eingehend)

Dieses Ereignis hört ChatAssistant ab: Feuert eine Automation oder ein Webhook es, erscheint der Text im Chat aller laufenden Gespräche.
* Felder: `text` (oder `message`, max. 4000 Zeichen), optional `sender` und `platform`

## Messenger-WebSocket-Befehle

### `chatassistant/messenger/chat_info`

Liefert Metadaten, Stummschaltungs-/Anpinn-Status, Zähler (`media`, `documents`, `links`) und – sofern vom Modul unterstützt – die Mitgliederliste eines Chats (nur Administratoren).

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `module` | Ja | – | Modul-Schlüssel (`whatsapp`, `telegram`, `signal`, `matrix`, `discord`) |
| `chat_id` | Ja | – | ID des Chats |

Antwort: `{name, kind, avatar?, description?, members?: [{id, name, admin?}], muted, pinned, counts: {media, documents, links}}`. `kind` ist `direct`, `group` oder `channel`. `members` wird weggelassen, wenn das Modul keine Mitglieder liefert. Lässt sich die Ablaufzeit setzen, enthält die Antwort `chat_timer` (Sekunden, `null` wenn unbekannt) und `chat_timer_options`.

### `chatassistant/messenger/search_all`

Durchsucht parallel alle eingeschalteten Messenger-Module sowie das lokale SQLite-Archiv (nur Administratoren). Langsame oder fehlerhafte Module blockieren nicht, sondern erscheinen unter `errors[modul]`. Live- und Archiv-Treffer werden ohne Doppelte zusammengeführt, neueste zuerst.

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `query` | Ja | – | Suchbegriff (2–100 Zeichen) |
| `kinds` | Nein | alle | Filter auf Typen: `text`, `media`, `link`, `document` |
| `modules` | Nein | alle aktiven | Liste der zu durchsuchenden Module |
| `limit` | Nein | `30` | Treffer pro Seite (1–100) |
| `before` | Nein | – | Paging-Cursor (`next_before` aus vorheriger Antwort oder Zeitstempel) |

Antwort: `{messages, has_more, next_before, errors}`. Jeder Treffer enthält `module`, `chat_id`, `chat_name`, `message_id`, `ts`, `sender`, `kind`, `snippet` (`{text, matches: [{start, end}]}` ohne HTML) sowie vorhandene `media`-, `file`-, `link`-, `links`- und `anchor`-Felder.

### `chatassistant/messenger/messages`

Übergebe als Administrator neben `module` und `chat_id` die ID eines Archivtreffers als `archive_context_id`. Das Feld `messages` enthält den Treffer mit bis zu 20 Nachrichten davor und danach in zeitlicher Reihenfolge.

### Mehrere Nachrichten und Gruppen

Diese WebSocket-Befehle erfordern Administratorrechte und die Unterstützung des jeweiligen Moduls.

* `chatassistant/messenger/delete_many` löscht Nachrichten aus einem Chat. Gib `module`, `chat_id` und eine Liste `message_ids` mit 1 bis 50 IDs an.
* `chatassistant/messenger/forward_many` leitet die Auswahl weiter. Ergänze `target_module` und `target_chat_id`. Prüfe bei beiden Befehlen für jede ID in `results` das Feld `ok` und bei Fehlern `error`.
* `chatassistant/messenger/chat_timer_set` setzt mit `module`, `chat_id` und `seconds` die Ablaufzeit. Erlaubt sind die Werte aus `chat_timer_options`.
* `chatassistant/messenger/status_list` liefert `items` aller verbundenen Dienste und in `errors` die nicht erreichbaren.
* `chatassistant/messenger/status_send` veröffentlicht mit `module` und `text` einen Text. `chatassistant/messenger/status_delete` löscht mit `module` und `status_id` einen eigenen Status.
* `chatassistant/messenger/calls` nennt die gerade klingelnden Anrufe. `chatassistant/messenger/call_reject` lehnt mit `module` und `call_id` einen Anruf ab.
* `chatassistant/messenger/group_member_tag` setzt mit `module`, `chat_id`, `member_id` und `tag` eine Mitgliederkennzeichnung mit bis zu 32 Zeichen. Ein leerer Text entfernt sie. Gruppenänderungen meldet der Messenger intern als `group_changed` mit Details in `group_event`.
