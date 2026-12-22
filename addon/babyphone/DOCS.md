# Babyphone (ChatAssistant)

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

## English setup and options

Update the ChatAssistant integration first. Copy the [two-camera example](#einrichten)
into the app configuration, replace the example entities and account names,
then save and start the app. Automatic startup is enabled by default.
After a disconnect, each room registers again with delays of 1, 2, 4 and
up to 60 seconds.

| Option | Meaning |
| --- | --- |
| `name` | Unique room name, up to 48 characters. |
| `camera` | HA camera entity for local RTSP audio over TCP and optional MJPEG video. Viewers need read access. |
| `url` | Optional local RTSP fallback for the same camera. Existing URL-only entries provide audio without an HA camera permission check. |
| `sensitivity` | Detection sensitivity, either `low`, `medium` (default) or `high`. |
| `duration` | Minimum duration in seconds, 2 to 30 (default 2). |
| `targets` | Use `name` for an HA username or display name to allow all current and future local stations of that account. Use `station_id` and `user_id` together for one station. An empty list disables access. |
| `phones` | Optional Mobile App notification services without the `notify.` prefix. An empty list disables this route. |
| `watch` | Optional Xplora watch sensor entity for alerts. |

Unknown or ambiguous names are skipped. The log identifies the room and
recipient by their positions in the lists, starting at 1. Correct the entry
and restart the app to resolve the names again.

## Lokale Tests

Im Ordner `addon/babyphone` mit Python 3.12 in einer virtuellen Umgebung
ausführen. Die Tests verwenden synthetische Daten und lokale Testserver.

```sh
python -m pip install -r requirements.txt pytest
python -m pytest -q
docker build -t chatassistant-babyphone .
```
