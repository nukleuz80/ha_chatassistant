🏠 [Start](Home) · 🇬🇧 [English version](Automations-and-Examples)

Praxisnahe YAML-Automationen für Türklingel, Türöffner, Nachtruhe, Festnetz und Sprachtranskription.

## ChatAssistant-Automationen-Tab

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

## Xplora-Auslöser

Unter **ChatAssistant → Automationen → Neue Automation starten** findest du die
Vorlagen für **HA Xplora Watch**. Im Home-Assistant-Editor ergänzt du Bedingungen
und Aktionen.

### Benachrichtigungsereignisse

Aktiviere die jeweilige Benachrichtigungskategorie in **HA Xplora Watch**.
Die Integration liest den Benachrichtigungsverlauf im eingestellten Intervall
oder über die Aktion `xplora_watch.refresh_notifications`. Die erste Abfrage
setzt den Ausgangspunkt. Automationen reagieren anschließend auf neu erkannte
Ereignisse. Bei mehreren Uhren kannst du im `event_data`-Filter zusätzlich die
Home-Assistant-Geräte-ID als `device_id` angeben. [Xplora-Dokumentation](https://github.com/distante/ha-xplora-watch/blob/v1.6.0/docs/notifications.md)

#### SOS

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_sos
```

#### Anruf

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_call
```

#### Verpasster Anruf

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

#### Akkuwarnung von Xplora

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_low_power
```

#### Uhr eingeschaltet

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_power
    event_data:
      state: "on"
```

#### Uhr ausgeschaltet

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_power
    event_data:
      state: "off"
```

### Neue Chat-Nachricht von der Uhr

Aktiviere den Nachrichtensensor von **HA Xplora Watch** für die Uhr. Der erste
geladene Verlauf setzt den Ausgangspunkt. Der Auslöser reagiert, wenn ein
späterer Verlaufsabruf eine neue Nachricht der Uhr liefert, etwa beim
Aktualisieren des Xplora-Chats. Die Automation bezieht ihre Daten aus diesen
vorhandenen Abrufen.

`chatassistant_xplora_message` enthält ausschließlich die Home-Assistant-Geräte-ID
(`device_id`), die Richtung (`direction: incoming`), den Medientyp
(`media_type`, beispielsweise `text` oder `image`) und den Unix-Zeitstempel in
Millisekunden (`timestamp_ms`). Über `event_data` kannst du nach Gerät oder
Medientyp filtern.

```yaml
triggers:
  - trigger: event
    event_type: chatassistant_xplora_message
```

### Akkustand und Laden

Die Vorlagen öffnen sich mit leerer Entitätsauswahl. Wähle die Akku- oder
Ladeentität deiner Uhr im Editor oder ersetze die Beispiel-Entitäts-ID im YAML.
Die Werte werden beim Abruf des Gerätestatus aktualisiert. Akku- und
Ladeentitäten sind für Uhren verfügbar, für die das
verbundene Xplora-Konto als Erziehungsberechtigter eingerichtet ist.
[Xplora-Dokumentation](https://github.com/distante/ha-xplora-watch/blob/v1.6.0/docs/polling.md)

#### Akkustand unterschreitet eine Schwelle

Passe `below` im Editor an. Der Auslöser reagiert beim Unterschreiten der
Schwelle. Bei genau 20 % löst dieses Beispiel noch nicht aus.

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.beispieluhr_akku
    below: 20
```

#### Laden beginnt

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.beispieluhr_laden
    from: "off"
    to: "on"
```

#### Laden endet

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.beispieluhr_laden
    from: "on"
    to: "off"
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

Die Anzeige kannst du mit [`chatassistant.test_doorbell`](Dienste-und-Ereignisse#chatassistanttest_doorbell) ausprobieren. Dieses Beispiel reagiert durch den Filter `action: ring` nur auf echtes Klingeln. Profil und Push richtest du nach der [Türklingel-Anleitung](Türklingel) ein.

## Stations-ID finden

Öffne die Karte auf der gewünschten Station. Suche in **Entwicklerwerkzeuge → Zustände** den Sensor **Online Stationen** des ChatAssistant Hub. Kopiere unter `stations` den Wert `station_id` neben dem passenden Namen. Setze ihn im YAML-Editor einer neuen Automation als `caller_id` (Beispiel 1) oder `station_id` (Beispiel 4) ein.

## 1. Türklingel löst Rundruf aus

Ersetze `binary_sensor.haustuer_klingel` durch deinen Klingelsensor und `tuerstation_eingang` durch die Stations-ID der Türstation. Lass dort die Karte geöffnet und erlaube Kamera und Mikrofon. Die Station muss frei sein. Beim Wechsel auf `on` fordert Home Assistant die Karte auf, alle Stationen anzurufen.

```yaml
alias: "Haustür: Klingel startet Video-Rundruf"
triggers:
  - trigger: state
    entity_id: binary_sensor.haustuer_klingel
    to: "on"
actions:
  - action: chatassistant.call
    data:
      caller_id: tuerstation_eingang
      target_id: all
      call_mode: video
```

## 2. Pop-up auf Wandtablets bei eingehendem Anruf (`browser_mod`)

Für einzelne Stationen geht das ohne Automation: [Wandtablets aufwecken](Einstellungen#2-erreichbarkeit-auf-allen-ha-seiten-reachability). Die Automation passt, wenn alle Browser gleichzeitig wechseln sollen.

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

Prüft beim Klick auf `[🔓 Haustür öffnen]` in Telegram die erlaubte `user_id` und öffnet danach das Schloss.

Ersetze `TELEGRAM_USER_ID` durch die berechtigte Benutzer-ID und setze deine Schloss-Entität ein, bevor du die Automation aktivierst.

```yaml
alias: "Haustür per Telegram-Button öffnen"
trigger:
  - trigger: event
    event_type: chatassistant_door_unlock_requested
condition:
  - condition: template
    value_template: "{{ (trigger.event.data.user_id | string) == 'TELEGRAM_USER_ID' }}"
action:
  - action: lock.unlock
    target:
      entity_id: lock.haustuer_schloss
```

## 4. Kinderzimmer abends automatisch lautlos schalten

Ersetze `kinderzimmer_tablet` durch die Stations-ID eines bereits angemeldeten lokalen Tablets. Ab 20 Uhr erscheinen Anrufe ohne Klingelton. Mit `morning` endet der Lautlos-Modus um 07:00 Uhr Ortszeit, auch wenn das Tablet beim Start der Automation offline war.

```yaml
alias: "Kinderzimmer: Ab 20 Uhr lautlos"
triggers:
  - trigger: time
    at: "20:00:00"
actions:
  - action: chatassistant.set_quiet
    data:
      station_id: kinderzimmer_tablet
      duration: morning
```

## 5. Festnetz-Anruf pausiert den Fernseher

Nutzt `chatassistant_phone_event` aus der FRITZ!Box-Telefonie, um beim Klingeln den Media-Player zu pausieren:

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

## 6. Paketbox meldet sich an allen lokalen Stationen

Ersetze `binary_sensor.paketbox_klappe` durch den Kontakt der Paketbox. Wenn er auf `on` wechselt, sendet ChatAssistant den Hinweis an alle verbundenen lokalen Stationen. Wähle einen Text, den alle im Haus lesen dürfen.

```yaml
alias: "Paketbox geöffnet: Hinweis an alle Stationen"
triggers:
  - trigger: state
    entity_id: binary_sensor.paketbox_klappe
    to: "on"
actions:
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

## 8. Waschmaschine fertig als Messenger-Nachricht

Schreibt in einen Chat, wenn die Waschmaschine drei Minuten lang kaum noch Strom zieht. Wähle den Chat unter *Konfigurieren → 💬 Messenger → 🤖 Kontakte für Automationen* aus, um den Versand freizugeben.

```yaml
alias: "Waschmaschine fertig"
triggers:
  - trigger: numeric_state
    entity_id: sensor.waschmaschine_leistung
    below: 5
    for: "00:03:00"
actions:
  - action: chatassistant.send_messenger_message
    data:
      messenger: whatsapp
      contact: Familiengruppe
      message: "Die Waschmaschine ist fertig ({{ now().strftime('%H:%M') }} Uhr)."
```

## 9. Türklingel mit Kamerabild

Sendet beim Klingeln ein Bild der Türkamera mit Bildunterschrift an zwei zuvor freigegebene Chats.

```yaml
alias: "Klingelbild in den Messenger"
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.tuerklingel
    to: "on"
actions:
  - action: chatassistant.send_messenger_message
    data:
      messenger: telegram
      contact:
        - Familiengruppe
        - Nachbarn
      message: "Jemand steht an der Tür."
      camera_entity: camera.haustuer
```
