🏠 [Start](Home) · 🇬🇧 [English version](Automations-and-Examples)

Praxisnahe YAML-Automationen für Türklingel, Türöffner, Nachtruhe, Festnetz und Sprachtranskription.

## ChatAssistant-Automationen-Tab (v2.47.0)

Administratoren sehen in der ChatAssistant-Karte einen eigenen Reiter
**Automationen**. Er ist keine zweite Automations-Engine, sondern zeigt native
Home-Assistant-Automationen, die mit ChatAssistant zusammenhängen:

1. über das Label oder die Kategorie `ChatAssistant`,
2. über Home Assistants Verknüpfungen oder
3. über exakte ChatAssistant-Dienste, Events und Entitäten in der Konfiguration.

Die Schnellstarts für Anrufe, Festnetz, KI-Zusammenfassung, Protokolle,
Türklingeln und geprüfte Türöffnungs-Anfragen erzeugen normale
Home-Assistant-Automationen mit leerer `actions:`-Liste und öffnen anschließend
den nativen HA-Editor. ChatAssistant führt darüber keine beliebige Automation aus.

Neue Regeln erhalten Label und Kategorie `ChatAssistant`; vorhandene lassen sich
direkt in der Liste markieren. Das Entfernen der Markierung löscht oder verändert
die Automation nicht.

## Xplora-Uhr als Auslöser

Mit **HA Xplora Watch** stehen unter **ChatAssistant → Automationen → Neue Automation starten** vier Vorlagen zur Verfügung. Beim Öffnen der Vorlage kannst du im Home-Assistant-Editor Bedingungen und Aktionen ergänzen.

| Vorlage | Ereignis | Filter |
| --- | --- | --- |
| Xplora-SOS | `xplora_watch_sos` | |
| Xplora-Anruf verpasst | `xplora_watch_call` | `missed: true` |
| Xplora-Akku schwach | `xplora_watch_low_power` | |
| Xplora-Uhr ausgeschaltet | `xplora_watch_power` | `state: "off"` |

Aktiviere die jeweilige Benachrichtigungskategorie in **HA Xplora Watch**. Die Integration liest den Benachrichtigungsverlauf im eingestellten Intervall oder über die Aktion `xplora_watch.refresh_notifications`. Die erste Abfrage setzt den Ausgangspunkt. Automationen reagieren anschließend auf neu erkannte Ereignisse. Der Zeitpunkt hängt vom Abrufintervall ab. [Xplora-Dokumentation](https://github.com/distante/ha-xplora-watch/blob/main/docs/services.md#notifications)

Bei mehreren Uhren kannst du im Ereignisfilter zusätzlich die Home-Assistant-Geräte-ID als `device_id` angeben. Beispiel für einen verpassten Anruf mit einer Meldung in Home Assistant.

```yaml
alias: Xplora-Anruf verpasst
mode: single
triggers:
  - trigger: event
    event_type: xplora_watch_call
    event_data:
      missed: true
actions:
  - action: persistent_notification.create
    data:
      title: Xplora
      message: Die Xplora-Uhr meldet einen verpassten Anruf.
```

## Schnellstart: Türklingel-Ereignis

```yaml
alias: "Haustür: ChatAssistant-Klingelmeldung"
triggers:
  - trigger: event
    event_type: chatassistant_doorbell_event
    event_data:
      action: ring
      profile_id: front
actions:
  - action: notify.mobile_app_mein_handy
    data:
      title: "Türklingel"
      message: "Es klingelt an {{ trigger.event.data.profile_name }}."
```

## 1. Türklingel löst Rundruf aus

Startet von der Türstation automatisch einen Video-Rundruf an alle Stationen im Haus, sobald der Klingeltaster gedrückt wird:

```yaml
alias: "Haustür: Klingel startet Video-Rundruf"
trigger:
  - trigger: state
    entity_id: binary_sensor.haustuer_klingel
    to: "on"
action:
  - action: chatassistant.call
    data:
      caller_id: tuerstation_eingang
      target_id: all
      call_mode: video
```

## 2. Pop-up auf Wandtablets bei eingehendem Anruf (`browser_mod`)

Öffnet per `browser_mod` automatisch das Gegensprech-Dashboard, sobald `chatassistant_call_event` mit `action: incoming_call` oder `broadcast_incoming_call` eintrifft:

```yaml
alias: "ChatAssistant: Wandtablet bei Anruf aufwecken"
trigger:
  - trigger: event
    event_type: chatassistant_call_event
condition:
  - condition: template
    value_template: >
      {{ trigger.event.data.action in ['incoming_call', 'broadcast_incoming_call'] }}
action:
  - action: browser_mod.navigate
    data:
      path: /dashboard-tablet/intercom
```

## 3. Telegram-Türöffner (`/ca_door`) sicher freigeben

Prüft beim Klick auf `[🔓 Haustür öffnen]` in Telegram die erlaubte `user_id` und öffnet danach das Schloss:

```yaml
alias: "Haustür per Telegram-Button öffnen"
trigger:
  - trigger: event
    event_type: chatassistant_door_unlock_requested
condition:
  - condition: template
    value_template: "{{ trigger.event.data.user_id | int in [123456789] }}"
action:
  - action: lock.unlock
    target:
      entity_id: lock.haustuer_schloss
```

## 4. Kinderzimmer abends automatisch lautlos schalten

Setzt das Kinderzimmer-Tablet jeden Abend um 20:00 Uhr bis 07:00 Uhr in den Lautlos-Modus (Anrufe kommen sichtbar an, aber ohne Ton):

```yaml
alias: "Kinderzimmer: Ab 20 Uhr lautlos"
trigger:
  - trigger: time
    at: "20:00:00"
action:
  - action: chatassistant.set_quiet
    data:
      station_id: kinderzimmer_tablet
      duration: morning
```

## 5. Festnetz-Anruf pausiert den Fernseher

Nutzt `chatassistant_phone_event` aus der FRITZ!Box-Telefonie, um beim Klingeln oder Annehmen den Media-Player zu pausieren:

```yaml
alias: "Festnetz: TV bei Anruf pausieren"
trigger:
  - trigger: event
    event_type: chatassistant_phone_event
    event_data:
      action: incoming
action:
  - action: media_player.media_pause
    target:
      entity_id: media_player.wohnzimmer_tv
```

## 6. Paket-Hinweis in den aktiven Gesprächschat einblenden

```yaml
alias: "Paketbox geöffnet: Hinweis im Gesprächschat"
trigger:
  - trigger: state
    entity_id: binary_sensor.paketbox_klappe
    to: "on"
action:
  - action: chatassistant.send_broadcast_message
    data:
      message: "Die Paketbox wurde gerade geöffnet."
      sender: "Paketbox"
      platform: system
```

## 7. Externe Audio-Aufnahme abschreiben & per KI zusammenfassen

```yaml
alias: "Voicemail abschreiben und zusammenfassen"
trigger:
  - trigger: state
    entity_id: input_boolean.test_voicemail
    to: "on"
action:
  - action: chatassistant.transcribe
    data:
      file: /media/klingel/nachricht.ogg
      language: de-DE
    response_variable: stt_result
  - action: chatassistant.generate_summary
    data:
      text: "{{ stt_result.text }}"
      caller: "Haustür-Nachricht"
```
