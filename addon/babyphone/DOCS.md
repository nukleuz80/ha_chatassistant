# Babyphone (ChatAssistant)

🇬🇧 [English version](#english)

Die App hört den Ton lokaler Kameras ab. Dafür muss im Kinderzimmer kein
Tablet laufen. Jede Kamera meldet sich als eigene Babyphone-Quelle an.
Bei erkanntem Weinen verschickt ChatAssistant die gewohnten Alarme.

## Einrichten

1. Aktualisiere die ChatAssistant-Integration und installiere die App. Die
   Kamera sollte Home Assistant einen lokalen RTSP-Stream **mit Ton über TCP**
   bereitstellen. Verwende möglichst einen Kamerazugang mit reinen Leserechten.
2. Trage unter **Konfiguration** pro Raum die Kamera-Entität und unter
   `targets` die gewünschten HA-Konten ein. Ersetze die Beispielwerte.
   Im Beispiel darf das Konto mit dem Benutzernamen `beispiel_konto` beide
   Kameras öffnen. Das Konto mit dem Anzeigenamen `Beispiel Gast` darf nur
   ins Spielzimmer schauen. Beide benötigen Leserechte für die jeweilige Kamera.

```yaml
streams:
  - name: Kinderzimmer
    camera: camera.beispiel_kinderzimmer
    sensitivity: medium
    duration: 2
    targets:
      - name: beispiel_konto
    phones: []
  - name: Spielzimmer
    camera: camera.beispiel_spielzimmer
    sensitivity: high
    duration: 3
    targets:
      - name: beispiel_konto
      - name: "Beispiel Gast"
    phones: []
```

3. Speichere die Einstellungen und starte die App. Der automatische Start ist
   voreingestellt. Prüfe bei einem Update die Einstellung **Beim Booten starten**.
   Auf einer freigegebenen Station findest du unter **Babyphone**
   die Quelle **Server · Kinderzimmer**. Bei Auswahl hörst du den Ton. Mit
   **Bild einschalten** holt die App das Bild von der angegebenen HA-Kamera
   über deren MJPEG-Schnittstelle. Das Konto benötigt Leserechte für die
   konfigurierte Kamera. Die App nutzt das Host-Netz für direkte WebRTC-
   Verbindungen im Heimnetz. Sie verwendet keine externen STUN- oder TURN-Server.
4. Aktiviere bei Bedarf in der Integration den optionalen Binärsensor
   **Babyphone aktiv**. Er ist eingeschaltet, solange mindestens ein Sender
   bereit ist. Das Attribut `listening` zählt die empfangenen Kamerastreams,
   `stream_error` die noch nicht bereiten oder gestörten Streams. Beide
   Attribute entfallen, wenn keine App-Quelle mehr angemeldet ist.
   **Babyphone hat ein Geräusch erkannt** zeigt einen Alarm fünf Sekunden an.

## Einstellungen je Raum

- `name` muss eindeutig sein. Erlaubt sind bis zu 48 Buchstaben, Ziffern,
  Unterstriche, Leerzeichen, Punkte und Bindestriche. Beginne mit einem
  Buchstaben, einer Ziffer oder einem Unterstrich.
- `camera` ist die HA-Entität (`camera.*`) für Ton und Livebild. Die App fragt
  die Stream-Adresse beim Verbindungsaufbau intern über Home Assistant ab.
- `url` ist eine optionale lokale RTSP-Ersatzadresse für Kameras, deren
  HA-Stream fehlt oder keinen nutzbaren Ton liefert. Für go2rtc kannst du
  beispielsweise unter `camera` auf gleicher Ebene
  `url: "rtsp://kamera.example:8554/spielzimmer"` ergänzen. Verwende nur eine Quelle
  derselben Kamera. Sonderzeichen in Zugangsdaten müssen URL-kodiert sein.
  Die App prüft die aufgelöste Adresse vor dem Verbindungsaufbau.
  Bestehende Einträge mit `url` allein funktionieren weiter für Ton.
  Ohne `camera` entfallen Livebild und Prüfung der Kamera-Leserechte.
- `sensitivity` legt die Erkennungsschwelle fest. Bei `low` liegt sie bei
  0,30, bei `medium` (Standard) bei 0,20 und bei `high` bei 0,15.
- `duration` gibt die Mindestdauer in Sekunden an (2 bis 30, Standard 2).
  Wie in der Karte zählt nur jeder zweite direkt aufeinanderfolgende Treffer.
  Die Integration begrenzt Benachrichtigungen pro Raum auf einen Alarm pro Minute.
- `targets` erlaubt Popups und Livezugriff. Mit `[]` hat keine Station Zugriff.
  Gib je Eintrag unter `name` einen eindeutigen HA-Benutzer- oder Anzeigenamen
  an. Groß- und Kleinschreibung spielen keine Rolle. Die Freigabe gilt für
  alle verbundenen lokalen ChatAssistant-Stationen dieses Kontos, auch wenn
  sie erst später hinzukommen. Für nur eine Station kannst du wie bisher
  `station_id` und `user_id` zusammen angeben. Beide Formen dürfen in
  derselben Liste stehen, jeweils in einem eigenen Eintrag.
  Unbekannte oder mehrdeutige Namen überspringt die App. Das Protokoll nennt
  die Positionen von Raum und Empfänger (ab 1). Prüfe bei einer Warnung
  die Schreibweise und ob das Konto aktiv ist. Nach einer Namensänderung
  die Konfiguration anpassen und die App neu starten.
- `phones` enthält bei Bedarf bis zu 20 Mobile-App-Dienste ohne `notify.`,
  etwa `[mobile_app_beispiel]`. Mit `[]` ist diese Push-Route aus. Alternativ
  kann ein Betrachter in der Karte sein eigenes Gerät für die Sitzung auswählen.
- `watch` ist die optionale Sensor-Entität einer Xplora-Uhr, etwa
  `sensor.beispiel_uhr`. Ohne Eintrag gehen keine Alarme an die Uhr.

## Verarbeitung und Störungen

ffmpeg liefert 16-kHz-Monoton direkt in einen RAM-Puffer. YAMNet bewertet
je 15.600 Samples (0,975 s) in Schritten von 7.680 Samples (0,48 s).
Die App prüft die SHA-256-Summe vor dem Laden. Sie nutzt den persönlichen
Klassifikator aus der Integration, andernfalls die mitgelieferten Gewichte
aus `cry.json`. Ohne passende Gewichte gelten die YAMNet-Klassen 20, 19 und 21.
Änderungen und Zurücksetzen des persönlichen Modells übernimmt die App im
Betrieb. Das Training bleibt in der Integration und der Karte.

Die App speichert keine Aufnahmen und sendet weder Ton noch Kamera-URL an
die Erkennung in Home Assistant. Sie meldet Treffer mit Mindestscore und
Dauer. Nur ausdrücklich eingerichtete Push- und Uhrziele können Meldungen
über externe Dienste erhalten. Behandle die App-Optionen und Sicherungen
vertraulich. Die App braucht den [Supervisor-Zugriff auf die HA-API](https://contributors.home-assistant.io/apps/guides/communication/)
für die Anmeldung, die Stream-Abfrage, die Meldungen und das Kamerabild.
Die App schreibt weder Stream-Adressen noch Empfängernamen in ihr Protokoll.

Nach einem HA-Neustart oder Verbindungsabbruch meldet sich jeder Raum
selbst wieder an. Die Wartezeit verdoppelt sich von 1 auf 2, 4 und bis zu
60 Sekunden. Bei Tonausfall verwirft die App das alte Audiofenster und
fragt beim nächsten Versuch die Stream-Adresse erneut ab. Prüfe bei anhaltenden
Störungen den Tonkanal und den RTSP-Zugang.
Fehlt nur das Bild, prüfe die Kamera-Entität, die Leserechte und die
MJPEG-Unterstützung. Die Erkennung kann Geräusche übersehen oder verwechseln.

## English

The app listens to the audio of local cameras, so the nursery does not need
a tablet. Each camera registers as its own baby monitor source. When it
detects crying, ChatAssistant sends the usual alerts.

### Setup

1. Update the ChatAssistant integration and install the app. The camera should
   provide Home Assistant with a local RTSP stream **with audio over TCP**.
   If possible, use a camera login with read-only access.
2. Under **Configuration**, enter the camera entity for each room and the
   permitted HA accounts under `targets`. Replace the example values.
   In this example, the account with the username `example_account` may open
   both cameras. The account with the display name `Example Guest` may only
   watch the playroom. Both need read access to the respective camera.

```yaml
streams:
  - name: Nursery
    camera: camera.example_nursery
    sensitivity: medium
    duration: 2
    targets:
      - name: example_account
    phones: []
  - name: Playroom
    camera: camera.example_playroom
    sensitivity: high
    duration: 3
    targets:
      - name: example_account
      - name: "Example Guest"
    phones: []
```

3. Save the settings and start the app. Automatic startup is enabled by
   default. After an update, check the **Start on boot** setting.
   On a permitted station, the source **Server · Nursery** appears under
   **Baby monitor**. Select it to hear the audio. With **Enable video**, the
   app fetches the picture from the HA camera through its MJPEG interface.
   The account needs read access to the configured camera. The app uses the
   host network for direct WebRTC connections in your home network. It does
   not use external STUN or TURN servers.
4. If you need it, enable the optional **Baby monitor active** binary sensor
   in the integration. It is on while at least one sender is ready. The
   `listening` attribute counts the camera streams being received,
   `stream_error` those that are not ready or have failed. Both attributes
   disappear when no app source is registered.
   **Baby monitor detected noise** shows an alert for five seconds.

### Options per room

- `name` must be unique. It may contain up to 48 letters, digits, underscores,
  spaces, periods and hyphens. Start with a letter, a digit or an underscore.
- `camera` is the HA entity (`camera.*`) for audio and live video. The app asks
  Home Assistant internally for the stream address when it connects.
- `url` is an optional local RTSP fallback address for cameras whose HA stream
  is missing or has no usable audio. For go2rtc, for example, add
  `url: "rtsp://camera.example:8554/playroom"` at the same level as `camera`.
  Only use a source of the same camera. Special characters in credentials must
  be URL-encoded. The app checks the resolved address before it connects.
  Existing entries with only `url` still work for audio. Without `camera`,
  there is no live video and no check of camera read access.
- `sensitivity` sets the detection threshold: 0.30 for `low`, 0.20 for
  `medium` (default) and 0.15 for `high`.
- `duration` is the minimum duration in seconds (2 to 30, default 2).
  As in the card, only every second consecutive hit counts.
  The integration limits notifications to one alert per minute and room.
- `targets` allows pop-ups and live access. With `[]`, no station has access.
  In each entry, set `name` to a unique HA username or display name. Upper and
  lower case do not matter. The permission applies to all connected local
  ChatAssistant stations of this account, including those added later.
  To allow a single station only, you can still enter `station_id` and
  `user_id` together. Both forms may appear in the same list, each in its own
  entry. The app skips unknown or ambiguous names. The log states the
  positions of the room and the recipient (starting at 1). If you see a
  warning, check the spelling and whether the account is active. After a name
  change, update the configuration and restart the app.
- `phones` can hold up to 20 Mobile App services without `notify.`, such as
  `[mobile_app_example]`. With `[]`, this push route is off. Alternatively,
  viewers can select their own device for the session in the card.
- `watch` is the optional sensor entity of an Xplora watch, such as
  `sensor.example_watch`. Without it, the watch receives no alerts.

### Processing and faults

ffmpeg writes 16 kHz mono audio directly to a buffer in memory. YAMNet
evaluates 15,600 samples (0.975 s) at a time in steps of 7,680 samples (0.48 s).
The app verifies the SHA-256 checksum before loading the model. It uses the
personal classifier from the integration, or otherwise the bundled weights from
`cry.json`. Without matching weights, YAMNet classes 20, 19 and 21 apply.
The app picks up changes to the personal model, including a reset, while
running. Training stays in the integration and the card.

The app does not store recordings, and it sends neither audio nor the camera
URL to detection in Home Assistant. It reports hits with their minimum score
and duration. Only push and watch targets you set up explicitly can receive
messages through external services. Treat the app options and backups as
confidential. The app needs [Supervisor access to the HA API](https://contributors.home-assistant.io/apps/guides/communication/)
to register, look up the stream, send alerts and fetch the camera picture.
It writes neither stream addresses nor recipient names to its log.

After an HA restart or a lost connection, each room registers again by itself.
The delay doubles from 1 to 2, 4 and up to 60 seconds. If the audio fails, the
app discards the old audio window and asks for the stream address again on the
next attempt. If the problem persists, check the audio channel and RTSP access.
If only the picture is missing, check the camera entity, read access and MJPEG
support. Detection can miss sounds or confuse them.

## Lokale Tests

Im Ordner `addon/babyphone` mit Python 3.12 in einer virtuellen Umgebung
ausführen. Die Tests verwenden synthetische Daten und lokale Testserver.

```sh
python -m pip install -r requirements.txt pytest
python -m pytest -q
docker build -t chatassistant-babyphone .
```
