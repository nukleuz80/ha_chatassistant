<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="620">

### Ende-zu-Ende verschlüsselte Video- & Sprach-Gegensprechanlage mit beidseitiger Zustimmung, Live-Transkription, Medien-Chat und weltweiter Remote-Verbindung über Nabu Casa Cloud

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)**

</div>

---

## 🌟 Überblick

**ChatAssistant** verwandelt Home-Assistant-Dashboards, Wandtablets, Laptops und Smartphones in eine vollwertige, private Gegensprechanlage. Die Kommunikation läuft sowohl **lokal im eigenen Heimnetz** als auch **weltweit über das Internet** zwischen zwei unabhängigen Home-Assistant-Instanzen (z. B. mit Freunden oder Verwandten via Nabu Casa Cloud) – stets direkt, hardwarenah und **Ende-zu-Ende verschlüsselt (DTLS-SRTP)**.

### 🛡️ Hauptmerkmale

* **👥 Mehrteilnehmer-Konferenz (WebRTC Mesh & Multi-Video-Grid):** Gruppen-Videoanrufe zwischen 3+ Wandtablets und Dashboards im Haus mit dynamischem 1x1, 1x2, 2x2 oder 3x2 Video-Grid und 1-Klick-Beitritt („Hauskonferenz“) ganz ohne externen SFU/Media-Server.
* **🔒 Ende-zu-Ende-Verschlüsselung (E2EE):** Bild und Ton werden standardmäßig per **DTLS-SRTP** hardwarenah auf den Endgeräten verschlüsselt. Kein Videostrom passiert je fremde Cloud-Server.
* **🔐 Anonymer Raum-Code & Magic Invite (Ohne Nabu Casa URL):** Wer seine persönliche Nabu Casa Cloud-URL oder DuckDNS-Domain nicht herausgeben möchte, nutzt einfach einen geheimen Raum-Code (z. B. `kumpel-chat-2026`). Das Signaling läuft anonym über den weltweiten Broker `0.peerjs.com` – völlig ohne Nabu-Casa- oder IP-Offenlegung!
* **🌐 Weltweite Remote-Verbindung (Nabu Casa Cloud):** Zwei getrennte Home-Assistant-Instanzen können sich über das Internet direkt miteinander verbinden. Perfekt, um mit Freunden oder Familie sicher und privat per Video zu sprechen.
* **🤝 Beidseitige Zustimmung („Mutual Consent“):** Bei einem Anruf klingelt das Zielgerät. Kamera und Mikrofon werden erst nach Klick auf **`[Mit Video annehmen]`** oder **`[Nur Audio annehmen]`** aktiviert.
* **🎥 HD-Video mit Picture-in-Picture (PiP):** Großes Bild des Gesprächspartners plus frei schwebendes eigenes Vorschaubild.
* **🎙️ Live-Transkription (Untertitel):** Gesprochene Sätze beider Teilnehmer werden in Echtzeit erkannt und als dynamischer Untertitel-Ticker über dem Videobild eingeblendet.
* **✈️ Universelle Messenger-Bridges (Telegram, WhatsApp, Signal):** Eingehende Nachrichten aus Telegram, WhatsApp (`notify.whatsapp`) oder Signal (`notify.signal`) werden live in den Video-Chat-Drawer aller Wandstationen eingespeist (mit stylishen Pro-Badges). Bei Türklingel-Events wird automatisch ein Besucher-Foto an alle konfigurierten Messenger versendet. Im Chat-Drawer verfasste Antworten werden automatisch an die Messenger zurückgespiegelt.
* **🎨 WashData / Bubble Card Pro Layout-Modi:** Wähle zwischen `layout: tile` (kompakte 1-Zeilen-Kachel im Pro Card / Bubble Card Stil mit Live-Status, 1-Click DND, Anruf-Button und Expander `⛶`), `detail` (klassische Intercom-Konsole) und `panel` (großflächiges Wandtablet-Display).
* **💬 Text- & Bild-Chat mit Service `chatassistant.send_broadcast_message`:** Ausklappbarer Drawer für Textnachrichten und Kamera-Schnappschüsse direkt während des Gesprächs, inklusive externer Einspeisung aus Home Assistant Automationen.
* **✨ KI-Gesprächszusammenfassung via Assist & LLM:** Automatische 1–2-Satz-Zusammenfassung von verpassten Anrufen oder Voicemails über Home Assistant Conversation Agents (Assist, Google AI, Claude, Ollama) inklusive schicker Pro Card Box im Verlauf.
* **📊 Home-Assistant-Entitäten:**
  * `sensor.chatassistant_online_stations`: Anzahl und Namen verbundener Stationen.
  * `sensor.chatassistant_active_calls`: Aktuell laufende Gespräche.
  * `sensor.chatassistant_last_call_summary`: Letzte KI-Gesprächszusammenfassung mit Metadaten.
  * `binary_sensor.chatassistant_ringing`: Signalisiert ein eingehendes Klingeln im Haus (perfekt für Automationen).
  * `chatassistant_call_event`: Native Bus-Events für Klingel-Popups via `browser_mod` oder Tablet-Aktivierung.
  * `chatassistant_ai_summary_ready`: Event bei neu erzeugter KI-Zusammenfassung.

---

## 🌐 Anleitung: Remote-Verbindung mit einem Kumpel (über Nabu Casa Cloud)

Mit ChatAssistant können sich zwei Home-Assistant-Instanzen über das Internet verbinden, ohne Ports im Router öffnen zu müssen. Beide Seiten nutzen einfach ihre offizielle **Home Assistant Cloud (Nabu Casa)**.

```
+-----------------------------------+              +-----------------------------------+
|      Deine HA-Instanz             |              |      HA-Instanz deines Kumpels    |
|   (https://deine-id.ui.nabu.casa) |              |   (https://kumpel-id.ui.nabu.casa)|
+-----------------+-----------------+              +-----------------+-----------------+
                  |                                                  |
                  |  1. Signaling via HTTPS / Nabu Casa Cloud        |
                  |  (/api/chatassistant/remote_signal mit PSK)      |
                  +------------------------------------------------->+
                  |  2. Mutual Consent: Kumpel bestätigt Annahme     |
                  |<-------------------------------------------------+
                  |                                                  |
                  |  3. Direkter P2P WebRTC-Stream via STUN          |
                  |<================================================>|
                  |  🔒 DTLS-SRTP Ende-zu-Ende verschlüsselt         |
```

### Voraussetzungen
1. **Beide Seiten** haben `ChatAssistant` in Home Assistant installiert.
2. **Beide Seiten** nutzen **Home Assistant Cloud (Nabu Casa)** mit aktivierter Remote-Verbindung (`https://<deine-id>.ui.nabu.casa`).
3. Ihr vereinbart ein gemeinsames Passwort bzw. einen Schlüssel (**Shared Secret / Pairing Token**), z. B. `mein_geheimer_schluessel_2026`.

---

### Schritt-für-Schritt-Einrichtung

#### Schritt 1: Eigene Nabu Casa Cloud-URL ermitteln
* Öffne deine ChatAssistant-Dashboard-Karte: Unten in der Box **„Deine Nabu Casa Cloud-Adresse“** wird deine URL automatisch angezeigt. Klicke einfach auf **`[Kopieren]`**.
* *Alternativ:* In Home Assistant unter **Einstellungen → Home Assistant Cloud** findest du deine Adresse (`https://xxxxxxxx.ui.nabu.casa`).
* **Sende diese URL deinem Kumpel** (z. B. per WhatsApp, Signal oder E-Mail). Dein Kumpel sendet dir im Gegenzug seine Nabu Casa URL.

#### Schritt 2: Remote-Verbindung bei dir einrichten
1. Gehe in Home Assistant auf **Einstellungen → Geräte & Dienste**.
2. Suche den Eintrag **ChatAssistant** und klicke auf **Konfigurieren**.
3. Fülle das Konfigurationsmenü aus:
   * **Remote-Verbindung aktivieren:** `[x]` (Häkchen setzen)
   * **Name des Partners:** Name deines Kumpels (z. B. `Kumpel Alex`)
   * **Nabu Casa URL des Partners:** Die vollständige Nabu Casa URL deines Kumpels (z. B. `https://kumpel-id.ui.nabu.casa`)
   * **Gemeinsamer Partnerschlüssel:** Das vereinbarte Geheimnis (z. B. `mein_geheimer_schluessel_2026`)
4. Klicke auf **Absenden**.

#### Schritt 3: Dein Kumpel richtet die Verbindung bei sich ein
Dein Kumpel macht genau dasselbe auf seiner Home Assistant Instanz:
1. **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren**.
2. **Remote-Verbindung aktivieren:** `[x]`.
3. **Name des Partners:** Dein Name (z. B. `Stefan`).
4. **Nabu Casa URL des Partners:** **Deine** Nabu Casa URL (z. B. `https://deine-id.ui.nabu.casa`).
5. **Gemeinsamer Partnerschlüssel:** Exakt **dasselbe** Passwort (`mein_geheimer_schluessel_2026`).
6. Klick auf **Absenden**.

#### Schritt 4: Verbindung testen & anrufen
1. Öffne dein Dashboard mit der ChatAssistant-Karte.
2. In der Liste erscheint nun dein Kumpel mit dem Badge **`🌐 Nabu Casa`**.
3. Klicke auf **`🔄 Verbindung prüfen`**: Die Karte sendet einen verschlüsselten Ping. Sobald die Bestätigung **`✅ Partner online und erreichbar!`** erscheint, steht die Verbindung!
4. Klicke auf **`📹 Video`** oder **`🎙️ Audio`**:
   * Bei deinem Kumpel klingelt das Dashboard mit einem angenehmen Klingelton.
   * Das Zustimmungs-Fenster („Mutual Consent“) erscheint.
   * Sobald er auf **`Mit Video annehmen`** klickt, öffnet sich sofort der voll verschlüsselte Live-Videostream!

---

## 🔒 Datenschutz & Sicherheit bei Remote-Gesprächen

* **Kein zentraler Vermittlungsserver:** Der Medien-Stream fließt über Peer-to-Peer (WebRTC) direkt von Browser zu Browser.
* **DTLS-SRTP Standard:** Videobilder und Audiodaten sind kryptografisch abgesichert.
* **Schutz vor Fremdzugriff:** Der Signalisierungs-Endpunkt (`/api/chatassistant/remote_signal`) akzeptiert nur Anfragen, wenn der hinterlegte Partnerschlüssel exakt übereinstimmt (gesichert durch Timing-Attack-resistente Hash-Prüfung).

---

## 🏗️ Modulare Architektur

Das Projekt ist strikt modular aufgebaut:

### Backend (`custom_components/chatassistant/`)
* `views.py` – Sicherer Remote-Signalisierungs-Endpunkt (`/api/chatassistant/remote_signal`) für Nabu Casa Cloud-Handshakes.
* `const.py` – Status-Definitionen, Remote-Konfigurationskonstanten und Timeouts.
* `models.py` – Typisierte Datenklassen (`StationInfo`, `CallSession`, `ChatMessage`) inklusive Remote-Partner-Kennzeichnung.
* `session_manager.py` – Anruf-Lifecycle, Routing von lokalen und weltweiten Remote-Anrufen, STUN-Signal-Relay.
* `websocket.py` – Home Assistant WebSocket API Signaling-Hub mit Remote-Ping- und Status-Befehlen.
* `config_flow.py` – Benutzeroberfläche zur Konfiguration (Options Flow) für Nabu Casa URLs und Partnerschlüssel.
* `stt_bridge.py` – Schnittstelle zur Sprachtranskription.
* `sensor.py` & `binary_sensor.py` – Entitäten für Dashboard & Automationen.

### Frontend (`www/chatassistant/`)
* `chatassistant-card.js` – Selbstständige, gebündelte Lovelace-Karte mit integrierten Google- & Cloudflare-STUN-Servern.
* `modules/audio-synth.js` – Web-Audio-Synthesizer für Klingel- und Besetztzeichen.
* `modules/signaling-client.js` – WebSocket-Kommunikation mit Home Assistant.
* `modules/webrtc-manager.js` – RTCPeerConnection, STUN-Server-Konfiguration und DTLS-SRTP.
* `modules/consent-dialog.js` – UI für den Zustimmungs-Handshake.
* `modules/chat-overlay.js` – Medien- und Text-Chat Drawer.
* `modules/transcription.js` – Live-Spracherkennung und Untertitel-Ticker.

---

## 🚀 Installation & Einrichtung

### 1. Installation via HACS oder manuell
1. Ordner `custom_components/chatassistant/` in dein Home Assistant Verzeichnis `/config/custom_components/` kopieren.
2. Den Ordner `custom_components/chatassistant/cards/` nach `/config/www/chatassistant/` ablegen.
3. In `configuration.yaml` sicherstellen:
   ```yaml
   chatassistant:
   ```
4. Ressource in Home Assistant registrieren:
   * **URL:** `/local/chatassistant/chatassistant-card.js?v=2.0.2`
   * **Typ:** `JavaScript-Modul`
5. Home Assistant neu starten.

---

## 📱 Dashboard-Integration

### Als kompakte Pro-Kachel (`layout: tile` - Bubble Card Stil):
```yaml
type: custom:chatassistant-card
title: Haustür Intercom
station_name: Flur Tablet
layout: tile
```

### Als Standard-Kartenansicht (`layout: detail`):
```yaml
type: custom:chatassistant-card
title: ChatAssistant
station_name: Wohnzimmer Wandtablet
layout: detail
```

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
    station_name: Flur Tablet
```

---

## ❓ Häufige Fragen & Fehlerbehebung (FAQ)

### Brauche ich eine Portweiterleitung im Router?
**Nein!** Da beide Seiten die Nabu Casa Cloud nutzen, läuft die Signalisierung über den sicheren Nabu-Casa-Tunnel. Die Videodaten werden über Standard-STUN-Server direkt zwischen den Browsern ausgehandelt.

### Warum erhalte ich „Partner nicht erreichbar“ beim Klick auf Verbindung prüfen?
1. Überprüfe, ob die Nabu Casa URL deines Kumpels korrekt mit `https://` beginnt und kein Tippfehler vorliegt.
2. Stelle sicher, dass der **Partnerschlüssel (Shared Secret)** bei beiden exakt identisch geschrieben ist (Groß-/Kleinschreibung beachten).
3. Vergewissere dich, dass beide Home-Assistant-Instanzen online sind und die Remote-Verbindung in Nabu Casa aktiviert ist.

### Funktioniert die Kamera auf Smartphones und Tablets?
Ja! Browser wie Chrome, Safari und Firefox auf Android und iOS unterstützen WebRTC nativ. Wichtig ist nur, dass beim ersten Anruf dem Browser der Zugriff auf Kamera und Mikrofon erlaubt wird.

---

## 🗺️ Roadmap & Backlog

Alle geplanten Erweiterungen, Markt-Must-Haves (Türöffner-Relais, TTS-Schnellantworten, paralleles Klingeln, Schnappschuss-Historie) und Meilensteine findest du in unserem ausführlichen **[Produkt-Backlog (BACKLOG_de.md)](BACKLOG_de.md)**.

---

## 📄 Lizenz & Changelog

* **Lizenz:** MIT
* Siehe [CHANGELOG_de.md](CHANGELOG_de.md) für die vollständige Versionshistorie.
* Siehe [BACKLOG_de.md](BACKLOG_de.md) für anstehende Features.
