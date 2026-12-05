🏠 [Start](Home) · 🇬🇧 [English version](Services-and-Events)

Referenz aller sechs Home-Assistant-Dienste (`chatassistant.*`) und der vier nativen Bus-Ereignisse.

## Dienste (`chatassistant.*`)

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

### `chatassistant.transcribe`

Schreibt eine Audiodatei oder eine Messenger-Sprachnachricht über Home Assistant STT ab und gibt den Text als `response_variable` zurück (`SupportsResponse.ONLY`).

| Feld | Pflicht | Beschreibung |
| :--- | :--- | :--- |
| `file` | *(entweder `file` oder `message_id`)* | Pfad zur Datei (max. 20 MB; erlaubt sind `/media`, `/config/www` und `allowlist_external_dirs`) |
| `module` | *(bei `message_id`)* | `telegram`, `whatsapp`, `signal`, `matrix` oder `discord` |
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

| Feld | Pflicht | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `text` | Ja | – | Gesprächs- oder Nachrichtentext |
| `caller` | Nein | `Besucher` | Name des Anrufers / Besuchers |

```yaml
action: chatassistant.generate_summary
data:
  text: "Paket für Familie Müller liegt in der Paketbox."
  caller: "DHL Zusteller"
```

---

## Native Bus-Ereignisse

### `chatassistant_call_event`

Wird bei Anrufereignissen und gespeicherten Protokollen ausgelöst:

| `action` | Typische Felder | Bedeutung |
| :--- | :--- | :--- |
| `incoming_call` | `caller_id`, `caller_name`, `callee_id`, `call_mode` | Eingehender 1:1- oder Remote-Anruf |
| `broadcast_incoming_call` | `caller_id`, `caller_name`, `call_mode` | Eingehender Rundruf an alle Stationen |
| `call_connected` | `caller_id`, `callee_id`, `call_mode` | Anruf wurde angenommen |
| `call_rejected` | `caller_id`, `callee_id`, `reason` | Anruf abgelehnt (z. B. `busy`, `dnd`, `declined`) |
| `call_ended` | `station_id`, `peer_id`, `reason` | Gespräch beendet |
| `transcript_saved` | `filename`, `stations`, `lines` | Gesprächsprotokoll wurde gespeichert |

### `chatassistant_phone_event`

Seit **v2.32.0** bei Festnetz-Anrufen über die FRITZ!Box:

| Feld | Werte / Beispiel |
| :--- | :--- |
| `action` | `incoming`, `outgoing`, `answered`, `ended` |
| `direction` | `in` oder `out` |
| `number` | Rufnummer |
| `name` | Kontaktname (aus FRITZ!Box-Telefonbuch bzw. Caller-ID) |
| `station_id` | Beteiligte Station |
| `status` *(bei `ended`)* | `answered`, `missed`, `declined`, `no_answer` |

> [!NOTE]
> Der Home-Assistant-Recorder speichert Events inklusive Rufnummer in der Datenbank. Schließe `chatassistant_phone_event` bei Bedarf in deiner `recorder:`-Konfiguration aus.

### `chatassistant_door_unlock_requested`

Ausgelöst, wenn jemand in Telegram auf `[🔓 Haustür öffnen]` (`/ca_door`) tippt *(erfordert eine gesetzte `telegram_chat_id` in den ChatAssistant-Optionen)*:
* Felder: `source` (`"telegram"`), `chat_id`, `user_id`

### `chatassistant_doorbell_event`

Wird einmal ausgelöst, nachdem ein konfiguriertes ChatAssistant-Türklingelprofil ein Klingeln angenommen hat:

* `action`: `ring`
* `profile_id`: stabile Profil-ID zum Filtern einer bestimmten Türklingel
* `profile_name`: Anzeigename des Profils
* `adapter`: `generic` oder Herstelleradapter wie `eufy`
* `ring_entity`: konfigurierte `binary_sensor.*`- oder `event.*`-Entität
* `camera_entity`: universelle Home-Assistant-Kamera des Profils

### `chatassistant_ai_summary_ready`

Ausgelöst, sobald eine KI-Zusammenfassung vorliegt:
* Felder: `summary`, `caller`, `timestamp` *(Das vollständige Transkript steht bewusst nicht im Event, damit es nicht im Recorder landet, sondern liegt unaufgezeichnet im Attribut `transcript` des Summary-Sensors.)*
