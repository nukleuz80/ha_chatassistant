# Signal (ChatAssistant)

Stellt ein Signal-Konto für den Reiter „💬 Chats“ der ChatAssistant-Karte bereit.
Grundlage ist [signal-cli-rest-api](https://github.com/bbernhard/signal-cli-rest-api)
(signal-cli, json-rpc-Modus).

## Einrichtung
1. App installieren und starten (keine Optionen nötig).
2. In Home Assistant: ChatAssistant → Konfigurieren → „Messenger: Signal“,
   Adresse `http://local-signal:8080`, dann eine Aktion wählen:
   - **Neue Nummer registrieren:** Nummer eintragen, Captcha auf
     signalcaptchas.org lösen, Link einfügen, Code aus SMS/Anruf eingeben.
     Die Nummer ist danach ein eigenes Signal-Konto von Home Assistant.
     **Nicht mit deiner eigenen Handynummer:** Signal erlaubt nur ein
     Hauptgerät pro Nummer, dein Handy würde abgemeldet.
   - **Mit Handy koppeln:** Im Chats-Reiter erscheint ein QR-Code; am Handy
     Signal → Einstellungen → Gekoppelte Geräte → ➕. Richtig für deine
     eigene Nummer: Das Handy bleibt Hauptgerät, trennen jederzeit dort.

## Hinweise
- Der Port 8080 ist standardmäßig **nicht** freigegeben. Die API hat keinen
  eigenen Passwortschutz – nur freigeben, wenn du weißt, was du tust.
  ChatAssistant erreicht die App über das interne Home-Assistant-Netz.
- Kontodaten und Schlüssel liegen in `/data/signal-cli` und sind in
  HA-Backups enthalten. Backups daher sicher aufbewahren.
- Signal speichert keinen Verlauf auf dem Server; ChatAssistant speichert die
  Chats ab der Einrichtung lokal.
