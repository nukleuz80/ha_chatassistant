# Babyphone (ChatAssistant)

Die App hört den Ton lokaler Kameras ab. Dafür muss im Kinderzimmer kein
Tablet laufen. Jede Kamera meldet sich als eigene Babyphone-Quelle an.
Bei erkanntem Weinen verschickt ChatAssistant die gewohnten Alarme.

## Einrichten

1. Installiere die ChatAssistant-Integration mit Server-Modus. Prüfe, dass die
   Kamera im Heimnetz einen RTSP-Stream **mit Ton über TCP** liefert. Auch der
   RTSP-Ausgang von go2rtc funktioniert. Verwende für die App nach Möglichkeit
   einen eigenen Kamerazugang mit reinen Leserechten.
2. Trage unter **Konfiguration** mindestens einen Stream ein. Ersetze die
   Beispielwerte durch deine eigenen. Unter `targets` gehören die Stations-ID
   aus ChatAssistant und die Benutzer-ID des zugehörigen Kontos aus der
   HA-Benutzerverwaltung zusammen. Ein Anzeigename allein reicht nicht aus.

```yaml
streams:
  - name: Kinderzimmer
    url: "rtsp://kamera.example:8554/kinderzimmer"
    sensitivity: medium
    duration: 2
    camera: camera.beispiel
    targets:
      - station_id: station_beispiel
        user_id: "00000000000000000000000000000000"
    phones: []
  - name: Spielzimmer
    url: "rtsp://kamera.example:8554/spielzimmer"
    sensitivity: high
    duration: 3
    targets: []
    phones: []
```

3. Speichere die Einstellungen und starte die App. Der automatische Start ist
   zunächst aus. Auf einer freigegebenen Station findest du unter **Babyphone**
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
- `url` ist die lokale RTSP-Adresse. Sonderzeichen in Zugangsdaten müssen
  URL-kodiert sein. Die App prüft die aufgelöste Adresse vor dem Verbindungsaufbau.
- `sensitivity` legt die Erkennungsschwelle fest. Bei `low` liegt sie bei
  0,30, bei `medium` (Standard) bei 0,20 und bei `high` bei 0,15.
- `duration` gibt die Mindestdauer in Sekunden an (2 bis 30, Standard 2).
  Wie in der Karte zählt nur jeder zweite direkt aufeinanderfolgende Treffer.
  Die Integration begrenzt Benachrichtigungen pro Raum auf einen Alarm pro Minute.
- `camera` ist für die Bildübertragung optional. Der Ton kommt aus `url`.
- `targets` legt fest, welche Stationen Popups erhalten und live mithören
  dürfen. Mit `[]` hat keine Station Zugriff. Die Freigabe gilt auch für
  Stationen, die sich erst später verbinden.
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
für die Anmeldung, die Meldungen und das Kamerabild.

Fehlt der Ton oder reißt die Verbindung ab, verwirft die App das alte
Audiofenster. Sie versucht die Verbindung nach 1, 2, 4 und bis zu 60 Sekunden
erneut. Prüfe bei anhaltenden Störungen den Tonkanal und den RTSP-Zugang.
Fehlt nur das Bild, prüfe die Kamera-Entität, die Leserechte und die
MJPEG-Unterstützung. Die Erkennung kann Geräusche übersehen oder verwechseln.

## Lokale Tests

Im Ordner `addon/babyphone` mit Python 3.12 in einer virtuellen Umgebung
ausführen. Die Tests verwenden synthetische Daten und lokale Testserver.

```sh
python -m pip install -r requirements.txt pytest
python -m pytest -q
docker build -t chatassistant-babyphone .
```
