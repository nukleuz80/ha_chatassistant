<div align="center">

<img src="brand/logo.svg" alt="ChatAssistant Logo" width="620">

### Lokale, Ende-zu-Ende verschlüsselte Video- & Sprach-Gegensprechanlage mit beidseitiger Zustimmung, Live-Transkription und Medien-Chat

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)**

</div>

---

## 🌟 Überblick

**ChatAssistant** verwandelt Home-Assistant-Dashboards, Wandtablets und Smartphones in eine vollwertige, private Gegensprechanlage. Die gesamte Kommunikation läuft **zu 100 % lokal** über Peer-to-Peer-Verbindungen (WebRTC) ohne externe Cloud-Server.

### 🛡️ Hauptmerkmale

* **🔒 Ende-zu-Ende-Verschlüsselung (E2EE):** Bild und Ton werden standardmäßig per **DTLS-SRTP** hardwarenah auf den Endgeräten verschlüsselt.
* **🤝 Beidseitige Zustimmung („Mutual Consent“):** Bei einem Anruf klingelt das Zielgerät. Kamera und Mikrofon werden erst nach Klick auf **`[Mit Video annehmen]`** oder **`[Nur Audio annehmen]`** aktiviert.
* **🎥 HD-Video mit Picture-in-Picture (PiP):** Großes Bild des Gesprächspartners plus frei schwebendes eigenes Vorschaubild.
* **🎙️ Live-Transkription (Untertitel):** Gesprochene Sätze beider Teilnehmer werden in Echtzeit erkannt und als dynamischer Untertitel-Ticker über dem Videobild eingeblendet.
* **💬 Text- & Bild-Chat:** Ausklappbarer Drawer für Textnachrichten und Kamera-Schnappschüsse direkt während des Gesprächs.
* **📊 Home-Assistant-Entitäten:**
  * `sensor.chatassistant_online_stations`: Anzahl und Namen verbundener Stationen.
  * `sensor.chatassistant_active_calls`: Aktuell laufende Gespräche.
  * `binary_sensor.chatassistant_ringing`: Signalisiert ein eingehendes Klingeln im Haus (perfekt für Automationen).
  * `chatassistant_call_event`: Native Bus-Events für Klingel-Popups via `browser_mod` oder Tablet-Aktivierung.

---

## 🏗️ Modulare Architektur

Das Projekt ist strikt modular aufgebaut:

### Backend (`custom_components/chatassistant/`)
* `const.py` – Status-Definitionen (`idle`, `ringing`, `connected`, `ended`) und Timeouts.
* `models.py` – Typisierte Datenklassen (`StationInfo`, `CallSession`, `ChatMessage`).
* `session_manager.py` – Anruf-Lifecycle, Besetzt-Prüfung und Event-Dispatching.
* `websocket.py` – Home Assistant WebSocket API Signaling-Hub.
* `stt_bridge.py` – Schnittstelle zur Sprachtranskription.
* `sensor.py` & `binary_sensor.py` – Entitäten für Dashboard & Automationen.

### Frontend (`www/chatassistant/`)
* `chatassistant-card.js` – Haupt-Lovelace-Element.
* `modules/audio-synth.js` – Web-Audio-Synthesizer für Klingel- und Besetztzeichen.
* `modules/signaling-client.js` – WebSocket-Kommunikation mit Home Assistant.
* `modules/webrtc-manager.js` – RTCPeerConnection, Medien-Streams und DTLS-SRTP.
* `modules/consent-dialog.js` – UI für den Zustimmungs-Handshake.
* `modules/chat-overlay.js` – Medien- und Text-Chat Drawer.
* `modules/transcription.js` – Live-Spracherkennung und Untertitel-Ticker.

---

## 🚀 Installation & Einrichtung

### 1. Manuelle Installation / HACS
1. Ordner `custom_components/chatassistant/` in dein Home Assistant Verzeichnis `/config/custom_components/` kopieren.
2. Ordner `cards/` (bzw. Frontend-Dateien) nach `/config/www/chatassistant/` ablegen.
3. In `configuration.yaml` eintragen:
   ```yaml
   chatassistant:
   ```
4. Ressource in Home Assistant registrieren:
   * **URL:** `/local/chatassistant/chatassistant-card.js?v=1.0.0`
   * **Typ:** `JavaScript-Modul`
5. Home Assistant neu starten.

---

## 📱 Dashboard-Integration

### Als modales Pop-up (z. B. mit `custom:bubble-card`):
```yaml
type: custom:bubble-card
card_type: pop-up
hash: '#chatassistant'
name: Gegensprechanlage
icon: mdi:phone-in-talk
cards:
  - type: custom:chatassistant-card
    title: ChatAssistant
    station_name: Wandtablet Flur
```

### Als Standard-Kartenansicht:
```yaml
type: custom:chatassistant-card
title: ChatAssistant
station_name: Wandtablet Flur
```

---

## 📄 Lizenz & Changelog

* **Lizenz:** MIT
* Siehe [CHANGELOG_de.md](CHANGELOG_de.md) für die Versionshistorie.
