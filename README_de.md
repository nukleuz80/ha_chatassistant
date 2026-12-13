<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="560">

### Gegensprechanlage, Messenger und Festnetz in einer Home-Assistant-Karte – lokal und Ende-zu-Ende verschlüsselt

`Hauskonferenz` · `Freunde & Raum-Code` · `Telegram · WhatsApp · Signal · Matrix · Discord` · `Xplora-Uhr` · `FRITZ!Box-Festnetz` · `Untertitel & KI`

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)** &nbsp;|&nbsp; **[📚 Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki)**

[![Im Marketplace öffnen](https://img.shields.io/badge/Marketplace-Repository%20%C3%B6ffnen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)
[![Integration hinzufügen](https://img.shields.io/badge/Home%20Assistant-Integration%20hinzuf%C3%BCgen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)
[![Release](https://img.shields.io/badge/Release-v2.74.1-blue.svg?style=flat-square)](CHANGELOG_de.md)
[![Datenschutz](https://img.shields.io/badge/DSGVO-Datenschutzrichtlinie-green.svg?style=flat-square)](PRIVACY_de.md)
[![Wiki](https://img.shields.io/badge/Doku-Wiki-6f42c1.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki)
[![E2EE](https://img.shields.io/badge/Security-DTLS--SRTP%20E2EE-green.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)
![Vibe Coded](https://img.shields.io/badge/Entwickelt%20mit-Vibe%20Coding-ff69b4?style=flat-square)

</div>

---

## 💡 Was ist ChatAssistant?

**ChatAssistant** macht aus deinen Home-Assistant-Dashboards, Wandtablets, Handys und Computern eine private **Video- und Sprach-Gegensprechanlage**, eine **Messenger-Zentrale** und ein **Festnetztelefon über die FRITZ!Box**. Alles steckt in einer einzigen Karte (`custom:chatassistant-card`), die die Integration selbst mitbringt.

Du rufst das Kinderzimmer vom Küchentablet an, sprichst mit allen Räumen gleichzeitig, siehst beim Klingeln sofort das Kamerabild der Tür, beantwortest Telegram- und WhatsApp-Nachrichten am Wandtablet oder telefonierst über deine FRITZ!Box – ohne Cloud-Konto und ohne Medienserver.

> [!TIP]
> **📚 Vollständige Dokumentation im [ChatAssistant Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki):** [Schnellstart in 5 Minuten](https://github.com/nukleuz80/ha_chatassistant/wiki/Schnellstart), Schritt-für-Schritt-Anleitungen für alle Module, [Einstellungs-Referenz](https://github.com/nukleuz80/ha_chatassistant/wiki/Einstellungen), [Dienste & Bus-Ereignisse](https://github.com/nukleuz80/ha_chatassistant/wiki/Dienste-und-Ereignisse), [Automationsbeispiele](https://github.com/nukleuz80/ha_chatassistant/wiki/Automationen-und-Beispiele) und [Fehlerbehebung](https://github.com/nukleuz80/ha_chatassistant/wiki/Fehlerbehebung-und-FAQ).

### 👥 Für wen?

| Zielgruppe | Wie ChatAssistant hilft |
| :--- | :--- |
| 🏠 **Familien mit Wandtablet** | Von Raum zu Raum sprechen, statt durchs ganze Haus zu rufen |
| 🔔 **Video-Türklingel-Besitzer** | Livebild sofort auf jedem Tablet & Handy, inklusive direktem Türöffner |
| 💬 **Messenger am großen Bildschirm** | Nachrichten lesen, vorlesen lassen (auch auf Echo) oder direkt beantworten |
| ☎️ **FRITZ!Box- & SIP-Haushalte** | Festnetz auf Tablet und Handy im WLAN nutzen – ganz ohne Zusatzhardware |
| 🤝 **Freunde & Familie mit HA** | Ein Einladungscode, danach reicht ein Tipp für verschlüsselte Anrufe |

### ⭐ Drei Gründe für ChatAssistant

| 🧩 Alles in einer Karte | 🏠 Lokal statt Cloud | ⚡ In Minuten eingerichtet |
| :--- | :--- | :--- |
| Gegensprechanlage, Hauskonferenz, Türklingel, fünf Messenger und Festnetz teilen sich eine Oberfläche, Anrufliste und Statistik. | Bild und Ton laufen direkt zwischen deinen Geräten, Ende-zu-Ende verschlüsselt (DTLS-SRTP). Kamera, Mikrofon und Untertitel nur mit Zustimmung beider Seiten. Ab Werk geht nichts nach außen außer STUN für Anrufe übers Internet. | Über den Marketplace installieren, der Assistent legt die Karte an. Keine Portfreigaben, kein Cloud-Konto, keine Dashboard-Ressource von Hand. |

---

## 📑 Inhalt

* [Installation & Update](#-installation--update)
* [Was verlässt das Haus?](#-was-verlässt-das-haus)
* [Funktionen im Überblick](#-funktionen-im-überblick)
* [Hauskonferenz & Gegensprechanlage](#-hauskonferenz--gegensprechanlage)
* [Freunde & anonymer Raum-Code](#-freunde--anonymer-raum-code)
* [Festnetz über die FRITZ!Box](#️-festnetz-über-die-fritzbox)
* [Messenger-Module, Xplora & Türklingel](#-messenger-module-xplora--türklingel)
* [Transkription, Protokolle & KI](#️-transkription-protokolle--ki)
* [Anrufbuch, Statistik & Push aufs Handy](#-anrufbuch-statistik--push-aufs-handy)
* [Dashboard-Karte, Audio & Einstellungen](#-dashboard-karte-audio--einstellungen)
* [Home Assistant Referenz](#-home-assistant-referenz)
* [Dokumentation & Links](#-dokumentation--links)

---

## 🚀 Installation & Update

### 1. Über den Marketplace (empfohlen)

[![Im Marketplace öffnen](https://img.shields.io/badge/Marketplace-Repository%20%C3%B6ffnen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

1. Button oben anklicken oder im **Marketplace → ⋮ → Benutzerdefinierte Repositories** hinzufügen:
   * **URL:** `https://github.com/nukleuz80/ha_chatassistant` · **Typ:** `Integration`
2. **ChatAssistant** herunterladen und Home Assistant neu starten.
3. Integration über **Einstellungen → Geräte & Dienste → Integration hinzufügen** einrichten (oder Klick auf [![Einrichten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)).
4. Am Ende der Einrichtung fragt die Integration, wo die Karte hin soll: eigene Seite **ChatAssistant** in der Seitenleiste, oben in eine Ansicht eines Dashboards (Dashboard und Ansicht wählbar) oder gar nicht. Später geht das über **Optionen → 🧩 Karte anzeigen**. Von Hand: Karte `ChatAssistant` (`custom:chatassistant-card`) hinzufügen.

> [!NOTE]
> **Updates:** Der Marketplace bietet nur stabile Versionen an, die etwa gebündelt erscheinen. Kleine Zwischenstände kommen als Beta (Pre-release). Wer sie sofort haben möchte, schaltet bei ChatAssistant im Marketplace **⋮ → Neu herunterladen → Beta-Versionen anzeigen** ein. Ein Update holt immer gleich die neueste Version, Zwischenstände muss man nicht einzeln installieren.

### 2. Manuell

`chatassistant.zip` aus dem [neuesten Release](https://github.com/nukleuz80/ha_chatassistant/releases/latest) nach `/config/custom_components/chatassistant/` entpacken und Home Assistant neu starten.

> [!TIP]
> **Update von v2.8.0 oder älter?** Alte Dashboard-Ressource `/local/chatassistant/chatassistant-card.js` entfernen; die Integration lädt die Karte jetzt selbst. Für Besucher-Fotos via `telegram_bot` in `configuration.yaml` ergänzen: `homeassistant: allowlist_external_dirs: [/config/chatassistant]`.

→ Alle Details inkl. lokaler Add-ons (`telefon`, `waha`, `signal`): [Installation & Einrichtung](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-und-Einrichtung)

---

## 🌍 Was verlässt das Haus?

ChatAssistant läuft lokal in deinem Home Assistant. Bild und Ton zwischen deinen Geräten bleiben im Heimnetz. Nach außen geht nur etwas, wenn du eine der folgenden Funktionen einschaltest. In den Optionen steht bei jeder davon ein Satz **🌍 Verlässt das Haus**.

| Funktion | Was das Haus verlässt | Ab Werk |
| :--- | :--- | :--- |
| Anrufe übers Internet (STUN) | Deine öffentliche IP-Adresse an Cloudflare (bei „Alle“ auch an Google) | an, abschaltbar unter Datenschutz |
| KI-Zusammenfassung | Die Mitschrift an deinen KI-Assistenten, wenn er ein Cloud-Dienst ist | aus |
| Untertitel „Automatisch“ / „Browser“ | Mikrofon-Audio an Google oder Microsoft (Spracherkennung von Chrome bzw. Edge) | aus („Nur Home Assistant“) |
| Spracherkennung / Vorlesen über HA Cloud | Audio bzw. Text an Nabu Casa (Whisper und Piper bleiben lokal) | je nach deiner Assist-Einrichtung |
| Push aufs Handy | Anrufer- und Gerätename über den Push-Dienst von Apple bzw. Google | aus |
| Ansagen und Vorlesen auf Echo | Ansagetext mit Namen an Amazon | aus |
| Messenger-Module | Deine Nachrichten an den jeweiligen Dienst (wie in der App) | aus |
| Lesebestätigungen | Dass du einen Chat geöffnet hast | aus |
| Raum-Code | Raum-Code und Verbindungsdaten an 0.peerjs.com | nur bei Nutzung |
| Freunde | Anrufe und Chat an das Home Assistant deines Freundes, Ende-zu-Ende verschlüsselt | nur bei Nutzung |

Namen in Push und Ansagen lassen sich unter *Datenschutz → anonymisieren* weglassen.

---

## ✨ Funktionen im Überblick

| Bereich | Highlights | Wiki |
| :--- | :--- | :--- |
| **Gegensprechanlage** | 1:1 Video/Audio, Rundruf, **Hauskonferenz** (Full-Mesh Grid 1x1 bis 3x2), Türöffner (`🔓`), Besucher-Schnappschüsse, E2EE-Kontaktchat und Medienchat | [Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Lokale-Gegensprechanlage-und-Hauskonferenz) |
| **Freunde & Remote** | **Freunde** (andere Home Assistants per Einladungscode `CAF1.…` / `CAF2.…` oder QR-Code, auch als Konferenz-Gäste), **Raum-Code** über `0.peerjs.com` (auch als Raum-Freund speicherbar), Multi-Provider-Federation & TURN | [Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen) |
| **FRITZ!Box-Festnetz** | IP-Telefon über `addon/telefon`, Reiter **Telefon** mit Wählfeld & `*43` Echo-Test, **FRITZ!Box-Telefonbuch** (TR-064 / FRITZ!Box Tools), **8 eingebaute + eigene Klingeltöne** | [Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Festnetz-ueber-die-FRITZBox) |
| **Messenger-Module** | Eigene Reiter für **Telegram**, **WhatsApp** (`addon/waha`), **Signal** (`addon/signal`), **Matrix**, **Discord** & **Xplora-Uhr**; Sprachnachrichten, Antworten, Mediengalerie, Suche, **geplante Nachrichten** | [Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module) |
| **Transkription & KI** | Live-Untertitel (HA STT oder Browser, nur mit Zustimmung), automatische Sprachnachrichten-Abschrift, Reiter **Protokolle** (TXT/MD/VTT) & **KI-Assistent**, automatische **KI-Anrufzusammenfassung** | [Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Transkription-Protokolle-und-KI) |
| **Anrufbuch & Push** | Haushaltsweites Anrufbuch, Reiter **Statistik**, optionaler Messenger-Zähler & Sensoren, **Push aufs Handy mit Antwort-Knöpfen**, **Echo-Ansagen**, **Lautlos-Modus** & DND mit Dauer | [Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Anrufbuch-Statistik-und-Push) |
| **Automationen** | Nur für Administratoren: **Automationen**-Tab mit exakter Erkennung, Status-/Editorlinks, sicheren nativen Schnellstarts sowie Label und Kategorie „ChatAssistant“ | [Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Automationen-und-Beispiele) |
| **Bedienung & Audio** | Geräteauswahl (Mikrofon, Kamera, Lautsprecher) mit Vorschau, Testton & 4s-Echoprobe, aufgeräumte Anrufleiste (`⋯`), Kamera drehen, Stumm-Erkennung + Taste `M`, *Deine Adressen* | [Anleitung](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Karten-und-Bedienung) |

---

## 👥 Hauskonferenz & Gegensprechanlage

<div align="center">
<img src="images/ha_start_friends.png" alt="Startansicht: Hauskonferenz, Stationen und Freunde" width="760">
<br><sub>Startansicht: Hauskonferenz, lokale Stationen und Freunde (Beispieldaten)</sub>
</div>

* **WebRTC Full-Mesh:** Gruppen-Videoanrufe zwischen Wandtablets, PCs und Smartphones ganz ohne externen Medienserver. Das Grid passt sich automatisch an (`1x1`, `1x2`, `2x2`, `3x2`).
* **Türöffner & Schnellantworten:** Über `door_entity` (`lock.*`, `button.*`, `switch.*`) entriegelst du im Videobild per `🔓`. Ein Klick auf `📸` speichert manuell einen Schnappschuss (zusätzlich zum automatischen Bild bei Rufannahme).
* **Aufgeräumte Anrufleiste:** Hauptleiste mit **Stumm** (Taste `M`, mit Stumm-Hinweis beim Sprechen), **Kamera an/aus**, **Kamera drehen**, **Tür**, **Chat**, **`⋯`** (Gerätewechsel im Gespräch, Untertitel, Schnappschuss, Freund einladen) und **Auflegen**.
* **Chat ohne Anruf:** Neben Sprache und Video steht für erreichbare Stationen, Freunde und Raum-Partner ein Chatknopf bereit. Er öffnet denselben gemeinsamen Text-/Medien-Drawer ohne Mikrofon- oder Kameraanforderung; eingehende Nachrichten bleiben beim Dashboard- und PiP-Wechsel erhalten.
* **Kontakt- und 1:1-Chat mit Ende-zu-Ende-Verschlüsselung:** Text, Bilder, Videos und Sprachnachrichten werden im Browser mit P-256-ECDH und AES-GCM verschlüsselt. Der private Schlüssel verbleibt im lokalen Browser; Home Assistant und der Raum-Broker leiten nur Ciphertext weiter. Standalone-Direktnachrichten lehnen Klartext ab; verschlüsselte Medien laufen nach 24 Stunden ab (Grenzen: 20 MB lokal, 8 MB Partner/Freund, 1,5 MB Raum).
* **Chat wie im Messenger & Nachrichtenmenü:** Emoji-Reaktionen, Emoji-Auswahl, Diktieren per Mikrofon-Knopf („getippt“ ⌨ / „gesprochen“ 🎤), Live-Status „schreibt …“ / „spricht …“ und Live-Kamerabilder mit Front-/Rückkamera – alles im verschlüsselten Umschlag. Lange drücken oder Rechtsklick auf eine Nachricht für Reaktionen, Antworten mit Zitat, Kopieren, Weiterleiten (neu verschlüsselt), Speichern, Bearbeiten (15 Min.), Für alle löschen (24 h), Anheften, Auf Echo vorlesen, Merken (Brainstorm/To-do) und KI-Assistent (Antwort vorschlagen, übersetzen, zusammenfassen).
* **Versionshinweis:** Chips zeigen, wenn Freunde, Raum-Partner oder Stationen eine andere Version nutzen; rot und gesperrt nur bei inkompatiblem Protokoll, „Neu laden“ bei veralteter Karte im Browser.

→ Ausführlich im Wiki: [Lokale Gegensprechanlage & Hauskonferenz](https://github.com/nukleuz80/ha_chatassistant/wiki/Lokale-Gegensprechanlage-und-Hauskonferenz)

---

## 🔐 Freunde & anonymer Raum-Code

* **🤝 Freunde (andere Home Assistants):** Unter **Freunde → Hinzufügen → Einladungscode erstellen** entsteht ein Einmal-Code (`CAF2.…` mit 6-stelligem Einmal-PIN, verschlüsselt per AES-GCM; bestehende `CAF1.`-Verbindungen bleiben kompatibel, 24 Stunden gültig, inklusive **QR-Code**). Nach Eingabe auf der Gegenseite ruft ihr euch mit einem Tipp an, seht den Online-Status (`binary_sensor.…_online`) und könnt Freunde per **`👤+`** als Gäste in die **Hauskonferenz** einladen (bis zu 3 gleichzeitig). Jede Freundschaft nutzt ein eigenes 256-Bit-Geheimnis.
* **🔑 Anonymer Raum-Code & Magic Invite (ohne eigenes HA):** Beide Seiten wählen denselben Raum-Code (oder generieren `ca-…`) und teilen ihn über `📋 Einladung kopieren`. Das Signaling läuft anonym über `0.peerjs.com`, Medien fließen direkt Ende-zu-Ende verschlüsselt (DTLS-SRTP). Über **☆** lässt sich ein Raum-Partner als **Raum-Freund** speichern.
* **🌐 Multi-Provider Federation (optional):** Direkte Instanz-Kopplung über Nabu Casa, Cloudflare Tunnel (Service Tokens), Tailscale oder eigene URL, inklusive asymmetrischem Polling-Modus bei CGNAT und TURN-Relay: mit Nabu Casa automatisch über Cloudflare, sonst optional eigener `coturn` (`use-auth-secret`).

→ Ausführlich im Wiki: [Freunde & Remote-Verbindungen](https://github.com/nukleuz80/ha_chatassistant/wiki/Freunde-und-Remote-Verbindungen)

---

## ☎️ Festnetz über die FRITZ!Box

<div align="center">
<img src="images/ha_telefon.png" alt="Festnetz über die FRITZ!Box" width="760">
<br><sub>Reiter „Telefon“: Wählfeld, FRITZ!Box-Telefonbuch & Anrufsteuerung (Beispieldaten)</sub>
</div>

Jede ChatAssistant-Karte wird zum Festnetztelefon: Das lokale Add-on **Telefon (ChatAssistant)** (`addon/telefon`) meldet sich als IP-Telefon an der FRITZ!Box an; die Karten verbinden sich über Home Assistant per WebSocket – das funktioniert auch hinter HTTPS und Nabu Casa ohne offene Router-Ports.

1. **FRITZ!Box:** Unter *Telefonie → Telefoniegeräte* ein neues *IP-Telefon* anlegen.
2. **Add-on installieren:** Füge `https://github.com/nukleuz80/ha_chatassistant` als App-Repository hinzu ([direkt öffnen](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)), installiere **Telefon (ChatAssistant)**, trage Zugangsdaten sowie ein zufälliges `secret` (≥ 16 Zeichen) ein und starte die App.
3. **In ChatAssistant aktivieren:** *Konfigurieren → ☎️ Festnetz* einschalten, Adresse `127.0.0.1` und dasselbe Geheimnis eintragen.
4. **Telefonbuch & Klingeltöne:** Unter *Telefonbuch aus* den vorhandenen Eintrag **FRITZ!Box Tools** wählen oder eigene Zugangsdaten eintragen (Abgleich alle 6 Stunden). Unter **⚙️ → Mikrofon & Ton** wählst du für Anrufe und Festnetz getrennt aus **8 eingebauten Klingeltönen** oder lädst eigene Töne hoch (MP3/M4A/WAV/OGG/FLAC/AAC/WebM bis 3 MB).

> [!TIP]
> **Unterwegs, Dual-Leitung & SIP-Anbieter:** Neben der FRITZ!Box lässt sich über `sip2_provider` ein direkter SIP-Anbieter (`sipgate`, `telekom`, `easybell`, `1und1`, `custom`) parallel mit **Leitung**-Auswahl im **Telefon**-Reiter betreiben; Karten nutzen unterwegs automatisch konfigurierte TURN-/ICE-Server.

→ Ausführlich im Wiki: [Festnetz über die FRITZ!Box](https://github.com/nukleuz80/ha_chatassistant/wiki/Festnetz-ueber-die-FRITZBox)

---

## 💬 Messenger-Module, Xplora & Türklingel

<div align="center">
<img src="images/ha_messenger_telegram.png" alt="Messenger-Reiter (Telegram)" width="760">
<br><sub>Eigener Messenger-Reiter (Telegram) mit Medien, Sprachnachrichten & Antworten (Beispieldaten)</sub>
</div>

### Chat mit einer Xplora-Uhr

Mit installierter und verbundener [HA Xplora Watch](https://github.com/distante/ha-xplora-watch) ab v1.6.0 können Home-Assistant-Administratoren im Reiter **Xplora** eine erkannte Uhr hinzufügen. Falls der Nachrichtensensor standardmäßig deaktiviert ist, wähle **Nachrichtensensor aktivieren und Chat hinzufügen**. Der Chat öffnet sich, sobald Home Assistant den Sensor geladen hat. Über **Aktualisieren** rufst du Antworten ab. Mehrere Xplora-Konten erscheinen als getrennte Chats.

Ist genau eine Uhr mit aktivem Nachrichtensensor verfügbar, öffnet der Reiter **Xplora** für Administratoren direkt ihren Chat. Eine zuvor gespeicherte Auswahl hat Vorrang.

Mit `?ca_tab=xplora` an der URL deiner ChatAssistant-Ansicht (zum Beispiel `/chatassistant/home?ca_tab=xplora`) öffnet ein Dashboard-Link direkt den Reiter **Xplora**, wenn der angemeldete Benutzer Zugriff hat.

Zum Teilen öffne **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Xplora-Freigaben**. Wähle die Uhr mit dem gewünschten Xplora-Konto und danach die Home-Assistant-Benutzer aus. Falls der Nachrichtensensor deaktiviert ist, aktiviere ihn als Administrator. Benutzer mit reinen Leserechten in Home Assistant können den zuletzt geladenen Verlauf sehen.

Kurztexte, Bildvorschau und Sprachaufnahme sind im Xplora-Tab verfügbar. Cloud-Vorlagen und Medienversand benötigen eine passende Version der Xplora-Integration. [Xplora-Chat-Anleitung](docs/XPLORA_CHAT.md)

### Eigene Messenger-Reiter in der Karte
Jeder Messenger ist ein eigenes, einzeln schaltbares Modul mit eigenem Reiter (nur für Administratoren sichtbar):

| Modul | Anbindung | Besonderheiten |
| :--- | :--- | :--- |
| ✈️ **Telegram** | Offizielle MTProto-API (Telethon), eigenes Konto | Login per Code (optional 2FA-Passwort); Serversuche & Medienfilter |
| 🟢 **WhatsApp** | Gekoppeltes Gerät über `addon/waha` (GOWS) | QR-Code direkt in der Karte |
| 💬 **Signal** | Neue Nummer oder gekoppeltes Gerät via `addon/signal` | Lokaler Verlauf (max. 500 Nachrichten/Chat); unterstützt Captcha-Registrierung |
| 🟩 **Matrix** | Beliebiger Homeserver (`matrix.org` oder eigen) | Passwort oder Access-Token; auch Bridges (unverschlüsselte Räume) |
| 🎮 **Discord** | Eigener Bot über Bot-Token | Textkanäle (`#kanal · Server`) & DMs; Message Content Intent nötig |

Alle Module bieten **Dateianhänge** (bis 15 MB, auch Strg+V), **Sprachnachrichten** (max. 5 Min., ffmpeg Opus/AAC + automatische Abschrift), **Antworten (`↩`)**, **Mediengalerie** (Medien / Dokumente / Links nach Monaten), **Suche** und **geplante Nachrichten** (inkl. Neustart-Persistenz, 12h Nachholfenster und 10-Minuten-Wiederholung).

### Chat mit einer Xplora-Uhr

Mit installierter und verbundener [HA Xplora Watch](https://github.com/distante/ha-xplora-watch) ab v1.6.0 können Home-Assistant-Administratoren im Reiter **Xplora** eine erkannte Uhr hinzufügen. Falls der Nachrichtensensor standardmäßig deaktiviert ist, wähle **Nachrichtensensor aktivieren und Chat hinzufügen**. Der Chat öffnet sich, sobald Home Assistant den Sensor geladen hat. Über **Aktualisieren** rufst du Antworten ab. Mehrere Xplora-Konten erscheinen als getrennte Chats.

Ist genau eine Uhr mit aktivem Nachrichtensensor verfügbar, öffnet der Reiter **Xplora** für Administratoren direkt ihren Chat. Eine zuvor gespeicherte Auswahl hat Vorrang.

Zum Teilen öffne **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Xplora-Freigaben**. Wähle die Uhr mit dem gewünschten Xplora-Konto und danach die Home-Assistant-Benutzer aus. Falls der Nachrichtensensor deaktiviert ist, aktiviere ihn als Administrator. Benutzer mit reinen Leserechten in Home Assistant können den zuletzt geladenen Verlauf sehen.

### Türklingel-Liveoverlay & Schnappschuss-Bridges
ChatAssistant unterstützt mehrere Türklingelprofile über ein universelles Home-Assistant-Modell: `event.*` oder `binary_sensor.*` als Klingelsignal, `camera.*` direkt als Livequelle, optional `image.*` als Poster und optional ein go2rtc-Override. Ein geführter Assistent erkennt passende Kameras und Klingel-Entitäten.

Beim Klingeln öffnet jede ausgewählte verbundene Station sofort das Kamera-Overlay (zuerst Ereignisbild oder Kamera-Proxy, danach WebRTC/MSE nach dem ersten decodierten Frame, mit automatischem Fallback auf die direkte HA-Kamera). Unter **Einstellungen → Anrufe & Ton** kann **Türklingel auf allen HA-Seiten** für eine Station aktiviert werden. Eine Bestätigung kann das profilbezogene Türöffner-Skript starten; laufende Haus- oder Festnetzanrufe bleiben bestehen.

Zusätzlich sendet ChatAssistant unter *Konfigurieren → 🌐 Fernverbindung & Raum-Code → Anruf-Meldungen über Home-Assistant-Dienste* bei eingehenden Rufen Besucher-Schnappschüsse an `telegram_bot` (mit Inline-Buttons `[📦 Paket ablegen]`, `[⏳ Gleich da]`, `[🔓 Haustür öffnen]`, `[🚫 Beenden]` und bidirektionalem Text-Rückkanal), `notify.whatsapp` oder `notify.signal`.

→ Ausführlich im Wiki: [Messenger-Module](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Module) · [Türklingel](https://github.com/nukleuz80/ha_chatassistant/wiki/Türklingel)

**Matrix-Bilder und Gruppen:** Die Chatliste zeigt das Raumbild oder bei Einzelchats das Profilbild des Gegenübers. Fehlt ein Bild oder lässt es sich nicht laden, bleiben die Initialen sichtbar. Einzelchats startest du mit der Matrix-ID über **Neuer Chat**. Gruppenräume erstellst du in einem Matrix-Client und lädst das verbundene Konto ein. Ende-zu-Ende-verschlüsselte Matrix-Nachrichten sind in ChatAssistant nicht lesbar.

---

## 🎙️ Transkription, Protokolle & KI

* **Live-Untertitel (nur mit Zustimmung):** Über den Knopf **Mitschreiben (`CC`)** fragt die Karte die Gegenseite. Spracherkennung wahlweise über Home Assistant (`stt.*`, z. B. Whisper oder HA Cloud) oder den Browser (`auto | ha | browser | off`, pro Karte überschreibbar).
* **Festnetz-Textprotokolle:** Während eines FRITZ!Box- oder direkten SIP-Telefonats (auch sipgate) lässt sich über **Protokoll** eine Mitschrift mit „Ich“ und „Gegenstelle“ einschalten, nachdem die Zustimmung der Gegenseite bestätigt wurde. Audio wird nie gespeichert.
* **Sprachnachrichten abschreiben:** Eingehende Sprachnachrichten in Messengern werden auf Wunsch automatisch abgeschrieben (oder per Tipp auf `📝 Text`) und als Cache in `.storage/chatassistant.transcripts` (max. 3000) vorgehalten.
* **Reiter „Protokolle“ & KI-Assistent:** Gesprächsprotokolle werden in `/config/chatassistant/transcripts/` gespeichert (max. 200 Dateien), lassen sich als `.txt`, `.md` oder `.vtt` herunterladen und direkt an einen Home-Assistant-Conversation-Agenten übergeben (Zusammenfassung, Aufgaben & Termine, Beschlussprotokoll, englische Übersetzung, eigene Frage). Den Assistenten wählt man unter *Optionen → 🤖 KI-Assistent*.
* **Protokoll → Brainstorm:** Mit der Option **Nach Brainstorm** in der KI-Auswahl sucht der KI-Assistent Aufgaben, Einkäufe, Termine und Ideen im Protokoll und schlägt passende Brainstorm-Kategorien, Fälligkeit und Person vor; Unsicheres steht auf Inbox. Per Häkchen auswählen und alles in einem Rutsch anlegen.
* **Transkription testen & Automatische KI-Zusammenfassung:** In den Einstellungen ohne Anruf mit bis zu drei Personen testen. Verpasste Anrufe oder Nachrichten werden über Assist/LLM zusammengefasst, in `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung` gespeichert und per `chatassistant_ai_summary_ready` gemeldet.

→ Ausführlich im Wiki: [Transkription, Protokolle & KI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transkription-Protokolle-und-KI)

---

## 📊 Anrufbuch, Statistik & Push aufs Handy

<div align="center">

| Anrufliste (Helles Design) | Anrufstatistik |
| :---: | :---: |
| <img src="images/ha_anrufe_light.png" alt="Anrufliste, helles Design" width="420"> | <img src="images/ha_statistik.png" alt="Anrufstatistik" width="420"> |

<sub>Haushaltsweites Anrufbuch und interaktive Auswertungen (Beispieldaten)</sub>
</div>

* **Anrufbuch & Statistik:** Einheitliche Anrufliste auf allen Geräten (Standard 365 Tage Aufbewahrung, bis 10.000 Einträge). Der Reiter **Statistik** zeigt Gesprächszeiten, Annahmequote, Top-Kontakte, Wochentag × Uhrzeit, Rekorde und „Lange nicht gesprochen“ (> 14 Tage). Optional zählt der **Messenger-Zähler** nur Stückzahlen ohne Nachrichtentexte und legt 5 **Statistik-Sensoren** am Hub-Gerät an.
* **Push aufs Handy mit Antwort-Knöpfen:** Unter *Konfigurieren → 📱 Push aufs Handy* wählst du Companion-Apps und bis zu 10 Schnellantworten. Eingehende Anrufe senden eine Push (standardmäßig nur an die Handys der angerufenen Person) mit Quick-Replies (`⚡ Schnellantwort: …`), freier Textantwort und Ablehnen; unbeantwortete Anrufe werden zu „Verpasster Anruf“ mit **Zurückrufen**.
* **Lautlos-Modus & Nicht stören mit Dauer:** Unter **⚙️ → Lautlos** (oder per Schalter/Dienst) bleiben Anrufe sichtbar, klingeln aber ohne Ton, ohne Echo-Ansage und mit stiller Push (`1 Stunde`, `8 Stunden`, `Bis 7 Uhr`, `Bis zum Ausschalten`). Auch **Nicht stören (DND)** unterstützt dieselben Laufzeiten.
* **Echo-Ansagen & Benutzernamen:** Ansagen auf gewählten `media_player`-Echos (Alexa Media Player) mit `{anrufer}`, `{ziel}`, `{art}` sowie optionaler Nachtruhe.

→ Ausführlich im Wiki: [Anrufbuch, Statistik & Push](https://github.com/nukleuz80/ha_chatassistant/wiki/Anrufbuch-Statistik-und-Push)

---

## 📱 Dashboard-Karte, Audio & Settings

<div align="center">

| Einstellungen der Karte | Audio, Kamera & Klingeltöne | Am Handy (Helles Design) |
| :---: | :---: | :---: |
| <img src="images/ha_settings.png" alt="Einstellungen der Karte" width="280"> | <img src="images/ha_settings_audio.png" alt="Mikrofon, Kamera, Lautsprecher und Klingeltöne" width="280"> | <img src="images/ha_mobile_light.png" alt="Am Handy, helles Design" width="280"> |

<sub>Geräteeinstellungen, Audio-/Klingelton-Setup & mobiles Layout (Beispieldaten)</sub>
</div>

> [!NOTE]
> Die Integration liefert `chatassistant-card.js` automatisch unter `/chatassistant_card/chatassistant-card.js` aus – eine manuelle Dashboard-Ressource ist nicht nötig. Im Kartenkopf zeigt sie stets die aktive Version.

| Option | Standard | Beschreibung |
| :--- | :--- | :--- |
| `layout` | `detail` | `tile` (kompakte 1-Zeilen-Kachel mit `⛶`), `detail` (volle Konsole mit Reitern) oder `panel` (Kiosk-Vollansicht) |
| `title` | `ChatAssistant` | Kartentitel im Kopf |
| `station_name` | Gerätename | Vorgabename für Geräte ohne manuell gesetzten Namen (`✏️`) |
| `station_id` | automatisch | Feste Stations-ID für diese Karte |
| `door_entity` | – | Entität für den Türöffner (`lock.*`, `button.*`, `switch.*`) |
| `room_id` / `room_name` | – | Fester anonymer Raum-Code und Partnername für diese Karte |
| `transcription` | `auto` | Untertitel-Modus pro Karte (`auto`, `ha`, `browser`, `off`) |
| `show_chats` | `true` | `false` blendet alle Messenger-Reiter auf dieser Karte aus |

```yaml
type: custom:chatassistant-card
title: Haustür Intercom
station_name: Flur Tablet
layout: detail # tile | detail | panel
door_entity: lock.haustuer_schloss
transcription: auto
show_chats: true
```

Auch als modales Pop-up mit `custom:bubble-card` (`card_type: pop-up`, `hash: '#intercom'`) nutzbar – siehe [Dashboard-Karten & Bedienung](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Karten-und-Bedienung).

---

## 📊 Home Assistant Referenz

> [!NOTE]
> Die Entitäts-IDs richten sich nach der Sprache bei der Einrichtung (Beispiele unten in Deutsch; englische Pendants stehen im Wiki unter [Entitäten & Speicher](https://github.com/nukleuz80/ha_chatassistant/wiki/Entities-and-Storage)).

<details>
<summary><b>🧩 Entitäten</b> (Sensoren, Binary-Sensoren & Lautlos-Schalter)</summary>

| Entität | Typ | Beschreibung |
| :--- | :--- | :--- |
| `sensor.chatassistant_hub_online_stationen` | Sensor | Anzahl verbundener Stationen (Attribute: `stations`, `station_names`) |
| `sensor.chatassistant_hub_aktive_gesprache` | Sensor | Anzahl aktuell aktiver Gespräche |
| `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung` | Sensor | Letzte KI-Zusammenfassung (`summary`, `caller`, `timestamp`, `transcript`, `agent_used`) |
| `sensor.chatassistant_hub_gesprachszeit_heute` | Sensor *(opt.)* | Heutige Gesprächszeit in Minuten (`calls`), aktivierbar unter *Anrufbuch & Statistik* |
| `sensor.chatassistant_hub_gesprachszeit_diesen_monat` | Sensor *(opt.)* | Monatliche Gesprächszeit in Minuten (`calls`) |
| `sensor.chatassistant_hub_anrufe_heute` | Sensor *(opt.)* | Angenommene Anrufe heute |
| `sensor.chatassistant_hub_verpasste_anrufe_heute` | Sensor *(opt.)* | Verpasste Anrufe heute (Attribut `last_caller`) |
| `sensor.chatassistant_hub_nachrichten_heute` | Sensor *(opt.)* | Messenger-Nachrichten heute (`received`, `sent`; erfordert Messenger-Zähler) |
| `binary_sensor.chatassistant_hub_anruf_klingelt` | Binary Sensor | `on`, solange eine Station klingelt (`ringing_stations`) |
| `binary_sensor.chatassistant_hub_festnetz_verbunden` | Binary Sensor | `on`, wenn `addon/telefon` an der FRITZ!Box registriert ist (`app_connected`, `registered`, `phonebook_contacts`, …) |
| `binary_sensor.chatassistant_hub_<name>_online` | Binary Sensor | Pro HA-Freund (persönliche Freunde starten deaktiviert); Prüfung alle 5 Min. (`last_seen`, `last_talked`, `in_call`, `shared`) |
| `switch.chatassistant_hub_<station>_lautlos` | Switch | Pro lokaler Station; `on` = Lautlos bis zum Ausschalten (`station_id`, `until`, `connected`) |

</details>

<details>
<summary><b>🛠️ Dienste (<code>chatassistant.*</code>)</b></summary>

* **`chatassistant.call`** – Startet Anruf (`caller_id`, `target_id` oder `'all'`, optional `call_mode: video | audio`)
* **`chatassistant.set_dnd`** – Schaltet Nicht stören (`station_id`, `dnd: true | false`)
* **`chatassistant.set_quiet`** – Setzt Lautlos-Modus (`station_id`, `duration: 1h | 8h | morning | always | off` oder `minutes: 1..10080`)
* **`chatassistant.send_broadcast_message`** – Sendet Text in den Chat aller aktiven Gespräche (`message`, `sender`, `platform`)
* **`chatassistant.transcribe`** – Schreibt eine Audiodatei (`file`) oder Messenger-Sprachnachricht (`module`, `chat_id`, `message_id`) ab und liefert `{text, engine, language}` als Antwortvariable
* **`chatassistant.generate_summary`** – Erzeugt manuell eine KI-Zusammenfassung (`text`, `caller`)

</details>

<details>
<summary><b>📡 Bus-Ereignisse</b></summary>

* **`chatassistant_call_event`** – `action`: `incoming_call`, `broadcast_incoming_call`, `call_connected`, `call_rejected`, `call_ended`, `transcript_saved`
* **`chatassistant_phone_event`** – `action`: `incoming`, `outgoing`, `answered`, `ended` (mit `direction`, `number`, `name`, `station_id`, `status`)
* **`chatassistant_door_unlock_requested`** – Bei `/ca_door` in Telegram (`source`, `chat_id`, `user_id`; erfordert konfigurierte `telegram_chat_id`)
* **`chatassistant_doorbell_event`** – Einmal pro erkannter Türklingel (`action: ring`, `profile_id`, `profile_name`, `adapter`, `ring_entity`, `camera_entity`)
* **`chatassistant_ai_summary_ready`** – Nach fertiger KI-Zusammenfassung (`summary`, `caller`, `timestamp`)

</details>

→ Vollständige Referenz mit YAML-Beispielen im Wiki: [Dienste & Ereignisse](https://github.com/nukleuz80/ha_chatassistant/wiki/Dienste-und-Ereignisse) · [Entitäten & Speicher](https://github.com/nukleuz80/ha_chatassistant/wiki/Entitäten-und-Speicher)

---

## 📄 Dokumentation & Links

| Ressource | Link |
| :--- | :--- |
| 📚 **Wiki (DE & EN)** | [github.com/nukleuz80/ha_chatassistant/wiki](https://github.com/nukleuz80/ha_chatassistant/wiki) |
| 📜 **Versionshistorie** | [CHANGELOG_de.md](CHANGELOG_de.md) · [CHANGELOG.md](CHANGELOG.md) |
| 🛡️ **Datenschutzrichtlinie (DSGVO)** | [PRIVACY_de.md](PRIVACY_de.md) · [PRIVACY.md](PRIVACY.md) |
| 🗺️ **Roadmap & Backlog** | [BACKLOG_de.md](BACKLOG_de.md) · [BACKLOG.md](BACKLOG.md) |
| 🐞 **Fehler & Wünsche** | [GitHub Issues](https://github.com/nukleuz80/ha_chatassistant/issues) |
| ⚖️ **Lizenz** | [MIT-Lizenz](https://opensource.org/licenses/MIT) |
