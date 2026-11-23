# Versionshistorie & Changelog: ChatAssistant

Alle nennenswerten Änderungen an diesem Projekt werden in dieser Datei dokumentiert.

---

## [1.1.0] - 2026-11-23

### 🌐 Remote-Verbindung & Nabu Casa Cloud Federation
* **Weltweite Remote-Verbindung:** Direkte Verbindung zweier unabhängiger Home Assistant Instanzen über Nabu Casa Cloud ohne Portweiterleitungen im Router.
* **Sicherer Signalisierungs-Endpunkt:** Neuer aiohttp-View `/api/chatassistant/remote_signal` zur Vermittlung von Anrufen, ICE-Kandidaten, Transkriptionen und Chatnachrichten via HTTPS.
* **Pre-Shared Key Authentifizierung (PSK):** Kryptografischer Handshake mit Constant-Time Hash-Vergleich zur Abwehr von Brute-Force- und Timing-Angriffen.
* **Automatische Nabu-Casa-Erkennung:** Eigene Nabu-Casa-Adresse wird automatisch ermittelt und in der Lovelace-Karte mit Ein-Klick-Kopierbutton bereitgestellt.
* **STUN-Server-Erweiterung:** Google- und Cloudflare-STUN-Server (`stun:stun.l.google.com:19302`, `stun:stun.cloudflare.com:3478`) für zuverlässige NAT-Traversal-Verbindungen.
* **Options Flow & UI-Konfiguration:** Vollständig geführter Einstellungsdialog unter *Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren*.
* **Live-Verbindungstest:** Neuer Ping-Befehl (`chatassistant/ping_remote`) und Karten-Button zur sofortigen Prüfung des Remote-Partner-Status.

---

## [1.0.1] - 2026-11-23

### 🎨 Design & Branding
* **Offizielles Vektor-Logo eingebunden:** Integration des hochauflösenden ChatAssistant-Logos (`logo.svg` und `icon.svg`) in die Dokumentation (`README.md`, `README_de.md`) und im Repository-Root (`brand/`).
* **Lovelace-Karten-Header:** Einbindung des ChatAssistant-Emblems (`icon.svg`) direkt im Kopfbereich der Dashboard-Karte.
* **Auto-Import Flow:** Automatische Initialisierung der Konfigurationseinträge beim Laden der Integration.

---

## [1.0.0] - 2026-11-23

### 🎉 Initialer Release

* **🔒 Ende-zu-Ende-Verschlüsselung (E2EE):** Vollständig lokale Audio- und Videokommunikation über WebRTC mit erzwungenem DTLS-SRTP Standard.
* **🤝 Beidseitige Zustimmung („Mutual Consent“):** Privacy-First-Anrufannahme. Kamera und Mikrofon werden erst nach expliziter Auswahl (`[Mit Video annehmen]` oder `[Nur Audio annehmen]`) freigeschaltet.
* **🎥 HD-Video & Duplex-Audio:** Unterstützung für H.264 / VP8 Video mit adaptiver Bildrate sowie Opus 48 kHz Audio mit Echo- und Rauschunterdrückung.
* **🎙️ Live-Transkription:** Echtzeit-Spracherkennung beider Teilnehmer als interaktiver Untertitel-Ticker direkt über dem Videobild.
* **💬 Text- & Medien-Chat:** Integrierter Drawer zum Versenden von Textnachrichten und Kamera-Schnappschüssen während des Gesprächs.
* **📊 Home-Assistant-Integration & Entitäten:**
  * `sensor.chatassistant_online_stations`: Anzahl verbundener Stationen.
  * `sensor.chatassistant_active_calls`: Laufende Gespräche im Haus.
  * `binary_sensor.chatassistant_ringing`: Klingel-Zustand für Automationen.
  * `chatassistant_call_event`: Native Bus-Events für `browser_mod` Popups und Medien-Gongs.
* **🧩 Strikte Modularität:** Saubere Trennung in ES-Module im Frontend und typisierte Service-Klassen im Backend.
