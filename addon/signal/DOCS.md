# Signal (ChatAssistant)

🇬🇧 [English version](#english)

Stellt ein Signal-Konto für den Reiter **Signal** der ChatAssistant-Karte bereit.
Grundlage ist [signal-cli-rest-api](https://github.com/bbernhard/signal-cli-rest-api)
(signal-cli, json-rpc-Modus).

## Einrichtung
1. App installieren und starten (keine Optionen nötig).
2. In Home Assistant: ChatAssistant → Konfigurieren → 💬 Messenger → 💬 Signal,
   die vorgeschlagene Adresse prüfen (Hostname auf der Infoseite dieser App, z. B.
   `http://1a2b3c4d-signal:8080` aus einem Repository, `http://local-signal:8080` lokal),
   dann eine Aktion wählen:
   - **Neue Nummer registrieren:** Nummer eintragen, Captcha auf
     signalcaptchas.org lösen, Link einfügen, Code aus SMS/Anruf eingeben.
     Die Nummer ist danach ein eigenes Signal-Konto von Home Assistant.
     **Nicht mit deiner eigenen Handynummer:** Signal erlaubt nur ein
     Hauptgerät pro Nummer, dein Handy würde abgemeldet.
   - **Mit Handy koppeln:** Im Reiter **Signal** erscheint ein QR-Code; am Handy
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
- Die Log-Stufe `debug` schreibt vollständige Anfragen ins Protokoll der App,
  auch vertrauliche Eingaben wie Bestätigungscodes und die Signal-PIN. Nur kurz
  zur Fehlersuche einschalten.

## English

Provides a Signal account for the **Signal** tab of the ChatAssistant card.
It is based on [signal-cli-rest-api](https://github.com/bbernhard/signal-cli-rest-api)
(signal-cli, json-rpc mode).

### Setup
1. Install and start the app (no options needed).
2. In Home Assistant, go to ChatAssistant → Configure → 💬 Messengers → 💬 Signal,
   check the proposed address (the hostname on this app's info page, for example
   `http://1a2b3c4d-signal:8080` from a repository, `http://local-signal:8080` for a local app),
   then choose an action:
   - **Register a new number:** Enter the number, solve the captcha on
     signalcaptchas.org, paste the link and enter the code from the text message
     or call. The number then is a separate Signal account for Home Assistant.
     **Do not use your own mobile number:** Signal allows only one primary
     device per number, so your phone would be signed out.
   - **Link to your phone:** A QR code appears in the **Signal** tab. On your
     phone, open Signal → Settings → Linked devices → ➕. This is the right
     choice for your own number: the phone stays the primary device, and you can
     unlink there at any time.

### Notes
- Port 8080 is **not** exposed by default. The API has no password protection
  of its own, so only expose it if you know what you are doing.
  ChatAssistant reaches the app through the internal Home Assistant network.
- Account data and keys are stored in `/data/signal-cli` and are included in
  HA backups. Keep backups safe.
- Signal keeps no history on the server. ChatAssistant stores the chats locally
  from the time of setup.
- The log level `debug` writes full requests to the app log, including
  confidential input such as verification codes and the Signal PIN. Turn it on
  only briefly for troubleshooting.
