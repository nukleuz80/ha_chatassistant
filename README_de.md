<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="620">

### Ende-zu-Ende verschlüsselte Video- & Sprach-Gegensprechanlage für Home Assistant
**Mehrteilnehmer-Hauskonferenz • Multi-Provider Federation • Anonymer Raum-Code • Messenger-Bridges • KI-Zusammenfassung**

[![Release](https://img.shields.io/badge/Release-v2.34.0-blue.svg?style=flat-square)](CHANGELOG_de.md)
[![E2EE](https://img.shields.io/badge/Security-DTLS--SRTP%20E2EE-green.svg?style=flat-square)](README_de.md)
[![Mesh Intercom](https://img.shields.io/badge/Conference-WebRTC%20Full--Mesh-purple.svg?style=flat-square)](README_de.md)
[![Privacy](https://img.shields.io/badge/Privacy-Zero%20Data%20Retention-orange.svg?style=flat-square)](README_de.md)
[![Marketplace](https://img.shields.io/badge/Marketplace-Custom%20Repository-blueviolet.svg?style=flat-square)](#-installation--update)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](LICENSE)

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)**

</div>

---

> [!IMPORTANT]
> ### 📢 Wichtiger Hinweis: Was ist mittlerweile obsolet?
> **Das manuelle Weitergeben und Hin- und Her-Kopieren persönlicher Nabu Casa Cloud-URLs (`https://xxxx.ui.nabu.casa`) sowie statischer Schlüssel zwischen zwei Haushalten ist seit Version 1.3.0 obsolet!**
>
> * **Warum obsolet?** Das frühere Verfahren (v1.1) verlangte, dass Freunde oder Verwandte ihre privaten Nabu-Casa-Instanz-URLs und Passwörter austauschen und in den Home Assistant Optionen eintragen. Das war umständlich, setzte Nabu Casa auf beiden Seiten voraus und legte persönliche Zugangs-URLs offen.
> * **Der moderne, empfohlene Weg:** **[Anonymer Raum-Code & Magic Invite](#-remote-verbindung-mit-freunden-anonymer-raum-code--magic-invite)**. Beide Seiten einigen sich einfach auf ein kurzes Codewort (z. B. `kumpel-chat-2026` oder ein per Klick generiertes Token wie `ca-7x4k9m`). Das P2P-Signaling läuft verschlüsselt und vollkommen anonym über den weltweiten Broker `0.peerjs.com` – **ohne URL-Preisgabe, ohne IP-Offenlegung, ohne DNS und ohne Portweiterleitungen**.
> *(Hinweis: Der alte Nabu-Casa-Direkt-Endpunkt `/api/chatassistant/remote_signal` bleibt aus Gründen der Abwärtskompatibilität als optionales Legacy-Verfahren erhalten, wird für normale Verbindungen aber nicht mehr benötigt).*

---

## 🌟 Überblick

**ChatAssistant** verwandelt Home-Assistant-Dashboards, Wandtablets, Laptops und Smartphones in eine vollwertige, private Gegensprechanlage. Die Kommunikation läuft sowohl **lokal im eigenen Heimnetz** als auch **weltweit über das Internet** (mit Freunden, Familie oder Außenstellen) – stets direkt, hardwarenah und **Ende-zu-Ende verschlüsselt (DTLS-SRTP)**.

### 🛡️ Hauptmerkmale

* **👥 Mehrteilnehmer-Hauskonferenz (WebRTC Full-Mesh & Multi-Video-Grid v2.0):**
  * Gruppen-Videoanrufe zwischen 3+ Wandtablets und Dashboards im Haus ganz ohne externen SFU- oder Media-Server.
  * Dynamisches Multi-Video-Grid: Passt sich responsiv an die Teilnehmerzahl an (1x1, 1x2, 2x2, 3x2).
  * 1-Klick-Beitritt („Hauskonferenz“) direkt über die Pro-Card-Kopfzeile mit Live-Teilnehmerzähler.
* **🔐 Anonymer Raum-Code & Magic Invite (Moderner Remote-Weg):**
  * Weltweite P2P-Verbindung ohne Austausch von persönlichen Nabu Casa URLs, DynDNS oder IP-Adressen.
  * 1-Klick Magic-Invite-Link zum bequemen Teilen via WhatsApp, Signal oder Telegram.
* **🔒 Ende-zu-Ende-Verschlüsselung (DTLS-SRTP):**
  * Bild und Ton werden hardwarenah auf den Endgeräten kryptografisch verschlüsselt. Kein Videostrom passiert je unverschlüsselte Cloud-Server.
* **🤝 Beidseitige Zustimmung („Mutual Consent“):**
  * Schutz vor unerwünschter Überwachung. Kamera und Mikrofon werden erst nach Klick auf `[Mit Video annehmen]` oder `[Nur Audio annehmen]` aktiviert.
* **✨ KI-Gesprächszusammenfassung via Assist & LLM (v1.8):**
  * Automatische 1–2-Satz-Zusammenfassung von verpassten Anrufen oder Voicemails über lokale oder Cloud-LLMs (Home Assistant Assist, OpenAI, Gemini, Claude, Ollama).
  * Eigener Sensor `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung` und edle Pro-Card-Callout-Box im Verlauf.
* **✈️ Universelle Messenger-Bridges (Telegram, WhatsApp, Signal v1.6 & v1.7):**
  * Automatischer Foto-Versand von Besucher-Schnappschüssen an Messenger bei Türklingel-Events.
  * Interaktive Telegram-Aktionsbuttons: `[📦 Paket ablegen]`, `[⏳ Gleich da]`, `[🔓 Haustür öffnen]`.
  * Eingehende Messenger-Nachrichten erscheinen live im In-Call Chat-Drawer mit farbigen Pro-Pill-Badges. Antworten aus dem Drawer werden direkt an den Messenger zurückgesendet.
* **🚪 Türöffner-Relais & Quick Actions (v1.2):**
  * Direkter Türöffner-Button (`🔓`) im Live-Videobild mit Unterstützung für `lock.*`, `button.*` und `switch.*` inklusive optischem Erfolgs-Toast.
  * Vordefinierte 1-Klick-Schnellantworten (`📦 Paket ablegen`, `⏳ Komme gleich`, `🚫 Später`).
* **📸 Besucher-Schnappschuss-Archiv & DSGVO-Historie (v1.5):**
  * Automatische Standbild-Erfassung bei Anrufannahme sowie manuelle `📸`-Taste im Gespräch.
  * Lokale DSGVO-konforme Speicherung (`/config/chatassistant/snapshots/`, nur mit Login abrufbar) mit Auto-Pruning (max. 50 Bilder) und Lightbox-Zoom/Download/Lösch-Modal.
* **🌙 „Bitte nicht stören“ (DND) & Ruhemodus (v1.4):**
  * 1-Klick DND-Schalter, optisches Ruhemodus-Badge und automatischer Ausschluss aus Rundumrufen.
* **📱 Mobile Companion Push-Aufweckung (v1.4):**
  * Actionable Push-Notifications auf Smartphones bei eingehenden Anrufen mit Schnellaktionen und automatischem Dismissal bei Rufannahme.
  * **Seit v2.25.0 mit Antwort-Knöpfen:** Unter *Konfigurieren → 📱 Push aufs Handy* wählst du die Handys (Home-Assistant-App) und die Antworten, z. B. „Geht gerade nicht“, „Bin einkaufen“, „Bin unterwegs“. Ein Tipp auf die Push öffnet ChatAssistant. Ein Antwort-Knopf schickt dem Anrufer „⚡ Schnellantwort: …“ und lehnt ab; **Antworten …** nimmt eigenen Text an. Standardmäßig klingelt nur das Handy der angerufenen Person (Wandtablets und Rundumrufe: alle gewählten Handys). Gilt auch für Anrufe von Partner und Freunden. Bleibt ein Anruf unbeantwortet, wird daraus „Verpasster Anruf“ mit **Zurückrufen**. Android zeigt höchstens drei Knöpfe (erste Antwort, eigener Text, Ablehnen).
* **🎛️ Audio-DSP & Loopback-Mikrofontest (v1.4):**
  * Einstellbare Echounterdrückung (AEC), Rauschfilter (NS) und Auto-Gain (AGC) inklusive integriertem 4-Sekunden-Sprachtest.
* **🎨 WashData & Bubble Card Pro Layouts (v1.6):**
  * Konfigurierbar über `layout: tile` (kompakte 1-Zeilen-Kachel im Pro Card / Bubble Card Stil), `layout: detail` (Intercom-Konsole) und `layout: panel` (Wanddisplay).
* **🎙️ Live-Transkription & In-Call Chat:**
  * Live-Untertitel beider Teilnehmer über die Spracherkennung von Home Assistant (oder den Browser) plus Medien-Chat-Drawer. Sprachnachrichten aus den Messenger-Chats werden abgeschrieben (seit v2.9.0).

---

## 👥 Lokales Intercom & Hauskonferenz (Multi-Video-Grid)

<div align="center">
  <img src="images/screenshot_conference_grid.svg" alt="ChatAssistant Hauskonferenz Multi-Video-Grid" width="800">
</div>

Mit Version 2.0 unterstützt ChatAssistant vollwertige Gruppen-Videokonferenzen zwischen mehreren Wandtablets, Smartphones und Dashboards im Haus – ganz ohne zentralen Video-Server (MCU/SFU), sondern über ein hocheffizientes **WebRTC Full-Mesh**.

```
       [ Wandtablet Flur ]
          /           \
         /             \  (DTLS-SRTP E2EE)
        /               \
[ Wohnzimmer Tablet ] --- [ Büro PC / Smartphone ]
```

### So funktioniert die Hauskonferenz:
1. **Beitreten:** Klicke in der ChatAssistant-Karte im Reiter **Start** auf die Kachel **`👥 Hauskonferenz`**.
2. **Kamera & Mikrofon freigeben:** Bestätige im Zustimmungsdialog, ob du mit Video oder nur mit Audio beitreten möchtest.
3. **Multi-Video-Grid:** Sobald weitere Stationen beitreten, teilt sich das Videobild vollautomatisch auf:
   * **1 Teilnehmer:** Großes Einzelbild
   * **2 Teilnehmer:** 1x2 Zweispalten-Ansicht (responsive Stapelung auf Smartphones)
   * **3–4 Teilnehmer:** 2x2 Kachel-Grid
   * **5–6 Teilnehmer:** 3x2 Breitwand-Grid
4. **Gruppen-Funktionen:** Jede Kachel zeigt den Stationsnamen und Sprecher-Status. Der Text-Chat und Live-Untertitel werden automatisch an alle Teilnehmer gespiegelt.
5. **Verlassen:** Ein Klick auf `✕ Konferenz verlassen` trennt die Station sauber, während das Gespräch der übrigen Teilnehmer ungestört weiterläuft.

---

## 🔐 Remote-Verbindung mit Freunden: Anonymer Raum-Code & Magic Invite

<div align="center">
  <img src="images/screenshot_anonymous_room.svg" alt="Anonymer Raum-Code & Magic Invite Dialog" width="800">
</div>

> [!TIP]
> **Das empfohlene Verfahren für Verbindungen über das Internet:** Du benötigst keine Nabu-Casa-URL deines Freundes, keine Domain und keine Portfreigaben im Router.

```
+---------------------------+                      +---------------------------+
|    Deine HA-Instanz       |                      |    Kumpel HA-Instanz      |
| (z. B. Flur Tablet)       |                      | (z. B. Wohnzimmer)        |
+-------------+-------------+                      +-------------+-------------+
              |                                                  |
              | 1. Treten demselben Raum bei: "kumpel-chat-2026" |
              +-----------------> [ 0.peerjs.com ] <-------------+
              |               (Anonymes P2P-Signaling)           |
              |                                                  |
              | 2. Direkter DTLS-SRTP WebRTC Audio/Videostream   |
              |<================================================>|
```

### Schritt-für-Schritt Einrichtung (in 60 Sekunden):

1. **Raum-Code vereinbaren:**
   * Öffne deine ChatAssistant-Karte. Tippe auf **„Raum-Code beitreten oder erstellen“**.
   * Wähle einen gemeinsamen Raumnamen (z. B. `kumpel-chat-2026`) oder tippe auf **`🎲 Neu`** für einen Zufallscode (z. B. `ca-9x2k4m`).
2. **Magic Invite per Messenger senden:**
   * Tippe auf **`📋 Einladung kopieren`**. ChatAssistant kopiert einen vorbereiteten Einladungstext mit Raum-Code und Seite (1 oder 2) in deine Zwischenablage.
   * Sende den Text per WhatsApp, Signal oder Telegram an deinen Freund.
3. **Freund tritt bei:**
   * Dein Kumpel öffnet seine ChatAssistant-Karte, gibt denselben Raum-Code ein und wählt die andere Seite.
   * *(Haben beide versehentlich dieselbe Seite, reicht ein Tipp auf `🔄 Tauschen`.)*
4. **Live-Presence & Anruf:**
   * Sobald beide im Raum sind, leuchtet der Partner mit dem Badge **`🟢 Raum Online`** auf.
   * Klicke auf **`📹 Video`** oder **`🎙️ Audio`** – die Gegenseite klingelt sofort mit beidseitiger Zustimmung!

---

## 🤝 Freunde: andere Home Assistants mit einem Tipp anrufen (seit v2.14.0)

Auf der Startseite der Karte gibt es den Bereich **Freunde**. Ein Freund ist ein anderes Zuhause mit eigenem Home Assistant und ChatAssistant, z. B. Oma oder ein Kumpel. Einmal verbunden, reicht ein Tipp für Sprach- oder Videoanruf, inklusive Anruf-Chat, Medien und Mitschreiben.

1. **Freunde → Hinzufügen → „Einladungscode erstellen“**. Du wählst **Nur für mich** (nur du siehst den Freund, auf allen deinen Geräten, und nur deine Geräte klingeln) oder **Gemeinsame Kontakte** (für alle im Haus).
2. Den Code (`CAF1.…`) schickst du deinem Freund, z. B. per Messenger. Er gilt **24 Stunden und nur einmal**.
3. Der Freund tippt bei sich auf **Freunde → Hinzufügen → „Einladungscode eingeben“**. Fertig: Ihr steht gegenseitig in der Liste, mit grünem Punkt, wenn der andere erreichbar ist.

**Freunde in der Hauskonferenz (seit v2.17.0):** In einer laufenden Hauskonferenz lädt der Knopf **👤+** einen Freund (anderes Home Assistant) ein. Bei ihm klingelt es auf den passenden Geräten; mit „Beitreten“ ist er als Gast dabei, bis zu drei Freunde gleichzeitig, auch aus verschiedenen Häusern. Beide Home Assistants vermitteln nur den Verbindungsaufbau, Bild und Ton gehen weiter direkt zwischen den Geräten. Eigene Freunde lädt nur ihr Besitzer ein. Seit v2.18.0 sehen Gäste auch den Konferenz-Chat (Text und Fotos) und die Untertitel, ihre Sätze landen im Protokoll, und jeder Gast bekommt ein eigenes Protokoll „Konferenz bei …“. Videos und Sprachnachrichten bleiben im Haus; Gäste sehen dafür einen Hinweis.

**QR-Code (seit v2.16.0):** Der Einladungsdialog zeigt den Code zusätzlich als QR-Code. Auf Android (Chrome) bietet „Hinzufügen“ dann **QR-Code scannen** mit der Kamera an; auf dem iPhone liest die Kamera-App den Code als Text, den man kopiert und unter „Einladungscode eingeben“ einfügt.

**Raum-Freunde (seit v2.15.0):** Für Freunde ohne eigenes Home Assistant gibt es den Raum-Code. Steht ein Raum-Partner auf der Startseite, speichert der **☆**-Knopf ihn als Freund (nur für dich oder gemeinsam). Danach stehen alle gespeicherten Räume bei den Freunden; mit **🔗 Verbinden** wechselt das Gerät in diesen Raum, dann reicht ein Tipp zum Anrufen. Der Raum-Code liegt im geschützten Speicher von Home Assistant und ist auf allen Geräten des Besitzers verfügbar.

Über **⋮** lässt sich ein Freund umbenennen, in die gemeinsamen Kontakte verschieben oder entfernen. Entfernen löscht ihn auf beiden Seiten.

**Sicherheit:** Jede Freundschaft hat ein **eigenes, zufälliges Geheimnis** (256 Bit), das beim Einlösen über HTTPS ausgetauscht wird; der Code selbst enthält nur einen Einmal-Schlüssel. Falsche Geheimnisse und ungültige Codes zählen für die IP-Sperre von Home Assistant. Eigene Freunde liefert der Server nur an ihren Besitzer aus; gemeinsame Kontakte dürfen nur Administratoren umbenennen oder entfernen. Voraussetzung auf beiden Seiten: Zugang von außen (Nabu Casa oder externe URL).

---

## 💬 Messenger-Module: Chats wie in der App (seit v2.3.0)

Jeder Messenger hat in der Karte einen **eigenen Reiter mit seinem Namen** (**Telegram**, **WhatsApp**, **Signal**, **Matrix**, **Discord**; seit v2.13.3, vorher gemeinsam „Chats“). Dort nutzt du deine Messenger wie am Handy oder im Browser: Chatliste mit Ungelesen-Zählern, Gesprächsverlauf, Fotos, Lesehaken und Eingabefeld. Auf breiten Bildschirmen (Tablet, Wanddisplay) stehen Chatliste und Gespräch nebeneinander wie bei Telegram Desktop. Jeder Messenger ist ein **eigenes Modul** und lässt sich einzeln ein- und ausschalten.

| Modul | Anbindung | Status |
| :--- | :--- | :--- |
| ✈️ **Telegram** | Dein eigenes Konto über die offizielle Telegram-API (MTProto, Telethon) – kein Bot | ✅ seit v2.3.0 |
| 🟢 **WhatsApp** | Gekoppeltes Gerät wie WhatsApp Web, über die lokale App WAHA (GOWS-Engine, ohne Browser) | ✅ seit v2.4.0 |
| 💬 **Signal** | **Neue Nummer** direkt in Home Assistant registrieren oder mit dem Handy koppeln – über die lokale Signal-App (signal-cli) | ✅ seit v2.5.0 |
| 🟩 **Matrix** | Dein Konto auf jedem Homeserver (matrix.org oder eigener) – auch Bridges zu Discord, Slack, IRC … | ✅ seit v2.8.0 |
| 🎮 **Discord** | Ein eigener Bot: Textkanäle deiner Server und Direktnachrichten an den Bot | ✅ seit v2.19.0 |

### Telegram einrichten
1. Auf [my.telegram.org](https://my.telegram.org) anmelden → **API development tools** → App anlegen (Name beliebig). Du bekommst **API-ID** und **API-Hash**.
2. In Home Assistant: **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → ✈️ Messenger: Telegram**.
3. Modul einschalten, API-ID, API-Hash und Telefonnummer (mit `+49…`) eintragen.
4. Telegram schickt dir einen **Login-Code** in die App – eintragen. Ist dein Konto mit einem Cloud-Passwort geschützt, fragt der Dialog danach.
5. Fertig: Der Reiter **Telegram** erscheint in der Karte. In Telegram unter *Einstellungen → Geräte* siehst du die Sitzung als „Home Assistant“ und kannst sie dort jederzeit beenden.

### WhatsApp einrichten
> ⚠️ WAHA nutzt das inoffizielle WhatsApp-Web-Protokoll. Das verstößt gegen die Nutzungsbedingungen von WhatsApp; eine Sperre ist selten, aber möglich. Am sichersten mit einer Zweitnummer.

1. **App installieren:** Den Ordner `addon/waha` dieses Repos nach `/addons/waha` kopieren (z. B. im Terminal-Add-on: `cp -r /config/ha_chatassistant_repo/addon/waha /addons/`). Dann *Einstellungen → Apps → App-Store → ⋮ → Nach Updates suchen* und unter *Lokale Apps* „WAHA WhatsApp (ChatAssistant)“ installieren.
2. In den App-Optionen einen zufälligen `api_key` (mindestens 16 Zeichen) setzen und die App starten. Port 3000 bleibt geschlossen; ChatAssistant spricht die App intern an.
3. **ChatAssistant → Konfigurieren → 🟢 Messenger: WhatsApp:** Modul einschalten, Adresse `http://local-waha:3000` und denselben API-Key eintragen.
4. Im Reiter **WhatsApp** erscheint ein QR-Code. Am Handy: *WhatsApp → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen* und scannen.

### Signal einrichten
Signal duldet den Open-Source-Client signal-cli; er ist weit verbreitet (auch die Signal-Integration von Home Assistant nutzt ihn).

1. **App installieren:** `addon/signal` nach `/addons/signal` kopieren (Terminal-Add-on: `cp -r /config/ha_chatassistant_repo/addon/signal /addons/`), dann *Nach Updates suchen*, unter *Lokale Apps* „Signal (ChatAssistant)“ installieren und starten (keine Optionen nötig).
2. **ChatAssistant → Konfigurieren → 💬 Messenger: Signal:** Modul einschalten, Adresse `http://local-signal:8080`, dann eine Aktion wählen:
   * **Neue Nummer registrieren (SMS oder Anruf):** Nummer (`+49…`) eintragen, Captcha auf [signalcaptchas.org](https://signalcaptchas.org/registration/generate.html) lösen, den `signalcaptcha://…`-Link von „Open Signal“ kopieren und einfügen, dann den Code eingeben. Profilname und – empfohlen – eine Signal-PIN setzen. Die Nummer wird ein eigenes Signal-Konto von Home Assistant; keine Handy-App nötig.
   * **Mit Handy koppeln:** Der Reiter **Signal** zeigt einen QR-Code. Am Handy: *Signal → Einstellungen → Gekoppelte Geräte → ➕*.
3. Neue Chats: Der ✏️-Knopf in der Chatliste startet einen Chat mit jeder Nummer, die Signal nutzt.

Signal speichert keinen Verlauf auf dem Server: Die Chats beginnen mit der Verbindung und liegen lokal in `.storage/chatassistant.signal_history` (500 Nachrichten pro Chat). Selbstlöschende Nachrichten werden auch hier gelöscht; Einmal-Ansicht-Medien bleiben auf dem Handy.

### Matrix einrichten (seit v2.8.0)
Matrix ist ein offenes, dezentrales Chat-Netz. Du brauchst ein Konto auf einem Homeserver (z. B. [matrix.org](https://matrix.org) oder ein eigener Synapse/Conduit). Keine Zusatz-App nötig. Räume von **Bridges** (Discord, Slack, IRC, Telegram, WhatsApp …) erscheinen als normale Chats, so lässt sich über Matrix fast jeder Dienst anbinden.

1. **ChatAssistant → Konfigurieren → 🟩 Messenger: Matrix:** Modul einschalten.
2. **Homeserver** (z. B. `matrix.org`) und **Matrix-ID** (z. B. `@name:matrix.org`) eintragen. Mit voller Matrix-ID kann das Homeserver-Feld leer bleiben; die richtige Server-Adresse wird automatisch gefunden.
3. **Passwort** eintragen – oder, wenn dein Server nur Single Sign-on erlaubt, ein **Zugangstoken** (Element: *Einstellungen → Hilfe & Info → Zugriffstoken*). Das Passwort wird nicht gespeichert; das Token liegt im privaten Speicher (`.storage/chatassistant.matrix_session`). In Element erscheint die Sitzung als „Home Assistant (ChatAssistant)“.
4. Einladungen stehen oben in der Chatliste; **Öffnen nimmt sie an**. Der ✏️-Knopf startet einen Direktchat mit einer Matrix-ID.

> 🔒 **Verschlüsselte Räume:** Ende-zu-Ende-verschlüsselte Räume kann ChatAssistant (noch) nicht lesen. Sie erscheinen mit Schloss; Nachrichten darin zeigen „Verschlüsselte Nachricht“, und Senden ist gesperrt, damit nie unverschlüsselt in einen verschlüsselten Raum geschrieben wird. Neue Chats aus ChatAssistant sind unverschlüsselt. Element verschlüsselt neue Direktchats standardmäßig – für Chats mit ChatAssistant den Chat daher von hier aus starten.

### Discord einrichten (seit v2.19.0)
Discord läuft über einen **eigenen Bot** – ohne Bridge und ohne Zusatz-App. Der Bot schreibt unter seinem eigenen Namen, nicht unter deinem Konto (Discord verbietet das Steuern von Benutzerkonten).

1. Im [Discord Developer Portal](https://discord.com/developers/applications) eine **Anwendung** anlegen → **Bot** → **Reset Token** und das Token kopieren.
2. Unter **Bot → Privileged Gateway Intents** den **Message Content Intent** einschalten, sonst kommen Nachrichten ohne Text an.
3. **OAuth2 → URL Generator:** Scope `bot`, Rechte *Kanäle ansehen*, *Nachrichten senden*, *Nachrichtenverlauf lesen*, *Dateien anhängen*. Mit dem erzeugten Link den Bot auf deinen Server einladen.
4. **ChatAssistant → Konfigurieren → 🎮 Messenger: Discord:** Modul einschalten und das Token eintragen. Es wird beim Speichern geprüft und liegt im privaten Speicher (`.storage/chatassistant.discord_session`).

Der Reiter **Discord** zeigt alle Textkanäle als „#kanal · Server“ und Direktnachrichten an den Bot. Der ✏️-Knopf öffnet eine Direktnachricht mit einer **Benutzer-ID** (Discord: *Einstellungen → Erweitert → Entwicklermodus*, dann Rechtsklick auf die Person → *ID kopieren*); die Person muss einen Server mit dem Bot teilen. Texte über 2000 Zeichen werden aufgeteilt, Dateien bis 10 MB gesendet. Aus Home Assistant heraus wird nie `@everyone` oder eine Rolle angepingt. Discord führt für Bots keinen Lesestatus: Ungelesen-Zähler gelten nur hier, Lesehaken gibt es nicht. Die Suche durchsucht die letzten 1000 Nachrichten des Kanals.

### Im Chat: Fotos, Sprachnachrichten, Antworten, Suche (seit v2.6.0)
Gilt für alle Messenger (bei Matrix nur in unverschlüsselten Räumen):
* **📎 Anhang:** Foto, Video oder Datei auswählen (bis 15 MB) oder ein Bild mit Strg+V einfügen. Der Text im Eingabefeld wird zur Bildunterschrift.
* **🎤 Sprachnachricht:** Ist das Eingabefeld leer, wird der Senden-Knopf zum Mikrofon. Tippen startet die Aufnahme, ➤ sendet, 🗑️ verwirft (höchstens 5 Minuten). Home Assistant wandelt die Aufnahme mit ffmpeg um (Opus für Telegram/WhatsApp, AAC für Signal), damit sie dort als echte Sprachnachricht erscheint. Das Mikrofon braucht HTTPS bzw. die Companion-App.
* **Empfangene Medien:** Sprachnachrichten, Audio und Videos spielen direkt im Chat (▶), Dateien lassen sich herunterladen (⬇). Dateien, die ein Browser ausführen könnte, kommen nur als Download.
* **↩ Antworten:** Am Rand einer Nachricht ↩ antippen (am PC: Doppelklick). Zitate in Nachrichten sind anklickbar und springen zur Originalnachricht.
* **🖼️ Medien, Dokumente, Links (seit v2.21.0):** Bilder-Knopf im Chat-Kopf öffnet die Übersicht wie bei WhatsApp mit drei Reitern, nach Monaten gruppiert. Fotos/Videos im Vollbild mit Wischen, Pfeiltasten und Download; „Im Chat zeigen“ springt an die Nachricht. Telegram filtert auf dem Server, die anderen Messenger durchsuchen je Schritt bis zu 1000 Nachrichten.
* **⏰ Geplante Nachrichten (seit v2.24.0):** Text eingeben, auf die Uhr neben dem Senden-Knopf tippen und „In 1 Std.“, „Heute 18:00“, „Morgen 07:00“ usw. wählen oder Datum und Uhrzeit frei einstellen. Home Assistant verschickt die Nachricht zur Zeit über denselben Messenger, auch wenn keine Karte offen ist. Über dem Eingabefeld zeigt eine Leiste die geplanten Nachrichten des Chats mit „Jetzt senden“ und „Löschen“. Die Planung übersteht Neustarts: war HA zur Sendezeit aus, geht die Nachricht nach dem Start raus (bis 12 Stunden zu spät), sonst steht sie als „Nicht gesendet“ da. Klappt das Senden nicht, versucht HA es 10 Minuten lang erneut und meldet sich dann per Benachrichtigung. Nur Text, für alle Messenger-Module.
* **🔍 Suche:** Im Chat-Kopf; Treffer antippen springt an die Stelle im Verlauf, „↓ Neueste“ führt zurück. Telegram durchsucht den ganzen Verlauf auf dem Server, WhatsApp die letzten 1000 Nachrichten, Signal den lokal gespeicherten Verlauf.

### Chat während eines Anrufs: Fotos, Videos, Sprachnachrichten (seit v2.12.0)
Auch im Chat während eines Anrufs (Gegensprechen, Hauskonferenz, Nabu-Casa-Partner, Raum-Code):
* **📎 Büroklammer:** Foto, Video oder Audiodatei senden. Bei Videoanrufen schickt 📷 ein Foto vom eigenen Bild.
* **🎤 Mikrofon:** antippen, sprechen, erneut antippen zum Senden (höchstens 3 Minuten).
* Abspielen direkt in der Sprechblase, mit Download-Link. Grenzen: 20 MB im eigenen Home Assistant, 8 MB zum Nabu-Casa-Partner, 1,5 MB im Raum.
* Die Dateien liegen unter `/config/chatassistant/call_media`, sind nur angemeldet abrufbar und werden nach 24 Stunden gelöscht.

### Benutzernamen und Ansagen auf Echo-Geräten (seit v2.13.0)
* Neben dem Gerätenamen steht der angemeldete Home-Assistant-Benutzer, z. B. „Windows-PC (Alex)“. Abschaltbar in den Optionen.
* **📢 Ansage:** Unter *Optionen → Ansagen auf Echo & Benutzernamen* Echo-Geräte auswählen (Integration Alexa Media Player nötig). Bei einem Anruf sagt der Echo z. B. „Videoanruf von Windows-PC (Alex) für Küche“.
* Eigene Texte mit den Platzhaltern `{anrufer}`, `{ziel}` und `{art}`, getrennt für Anrufe und die Hauskonferenz, dazu eine Ruhezeit (z. B. 22:00 bis 07:00).

**Datenschutz:** Telegram- und WhatsApp-Chats werden nicht gespeichert, sondern live geladen. Die Telegram-Anmeldung liegt in `.storage/chatassistant.telegram_session`, die WhatsApp-Kopplung in den Daten der WAHA-App (Teil der HA-Backups). Chats und Fotos sind **nur für Administratoren** sichtbar. Über *Abmelden und Sitzung löschen* im selben Dialog wird die Anmeldung entfernt.

## 🎙️ Transkription: Live-Untertitel & Sprachnachrichten (seit v2.9.0)
ChatAssistant nutzt die **Spracherkennung von Home Assistant** – dieselbe wie Assist. Das kann Home Assistant Cloud sein, ein lokales Whisper oder jede andere STT-Integration.

* **Nur mit Zustimmung (seit v2.11.48):** Im Gespräch wird nichts von selbst mitgeschrieben. Der Knopf **„Mitschreiben“** (CC) fragt die Gegenseite; erst wer zustimmt, dessen Stimme wird transkribiert. Jeder kann es jederzeit beenden.
* **Live-Untertitel im Anruf:** Die Karte erkennt, wann du sprichst, und schickt jeden Satz über die bestehende Home-Assistant-Verbindung zur Spracherkennung. Eine graue Live-Zeile zeigt, dass gerade gesprochen wird; danach erscheint der fertige Satz. Stummgeschaltet wird nichts übertragen.
* **Stumm im Gespräch (seit v2.27.0):** Der Mikrofon-Knopf (am PC Taste **M**) schaltet dich stumm, du hörst aber weiter alles. Die anderen sehen ein 🔇 an deinem Bild; sprichst du trotzdem, erinnert dich die Karte daran.
* **Deine Adressen (seit v2.28.0):** In den Einstellungen der Karte stehen alle Adressen deines Home Assistant (Nabu Casa, Tailscale, Cloudflare, DuckDNS, Netzwerk-Einstellungen, selbst eingetragene) zum Kopieren. Nur deine eigenen Benutzer sehen sie.
* **Geräteauswahl (seit v2.29.0):** Unter ⚙️ → Mikrofon & Ton legst du pro Gerät Mikrofon, Kamera und Lautsprecher fest (z. B. Headset oder Bluetooth), mit Vorschau und Testton. Im Gespräch wechselt der Knopf in der Anrufleiste das Gerät ohne Auflegen; fehlt das gewählte, nimmt die Karte das Standardgerät.
* **Anrufleiste mit ⋯ und Kamera drehen (seit v2.30.0):** Hauptleiste mit Stumm, Kamera, Kamera drehen (vorne/hinten), Tür, Chat und Auflegen; ⋯ öffnet Geräte, Untertitel, Schnappschuss und Freund einladen. Was das Gerät nicht kann, wird ausgeblendet.
* **Sprachnachrichten:** Unter jeder Sprachnachricht in Telegram, WhatsApp, Signal und Matrix steht der Text. Eingehende werden automatisch abgeschrieben, sonst genügt ein Tipp auf *📝 Text*. Auch mehrminütige Nachrichten werden vollständig abgeschrieben.
* **Reiter „Protokolle“ (seit v2.11.51):** Alle Gesprächsprotokolle liegen in Home Assistant und sind auf jedem Gerät abrufbar, an dem man teilgenommen hat (Administratoren sehen alle). Jede Karte zeigt Teilnehmer, Zeit, Dauer und die ersten Sätze als Vorschau; das neueste steht als „Letztes Protokoll“ auf der Startseite. Download als Text, Markdown oder Untertitel (.vtt), Suche ab fünf Protokollen.
* **Anrufbuch & Reiter „Statistik“ (seit v2.22.0):** Home Assistant schreibt jeden Anruf mit (wer, wann, Klingel- und Gesprächsdauer, angenommen, verpasst oder abgelehnt), auch Konferenzen, Rundumrufe, Freunde und Raum-Anrufe. Der Reiter „Anrufe“ ist dadurch auf allen Geräten gleich; der Verlauf, den ein Browser schon kannte, wird einmalig übernommen. Der Reiter „Statistik“ zeigt Gesprächszeit mit Vergleich zum Vorzeitraum, Gespräche, Verpasste, Annahmequote, Rangliste „Mit wem du sprichst“ (mit Anruf-Knopf), Gesprächszeit pro Tag/Monat, Wochentag × Uhrzeit, Anrufarten, Geräte, Rekorde und „Lange nicht gesprochen“ (über 14 Tage). Einstellbar unter *Konfigurieren → Anrufbuch & Statistik*: an/aus, Aufbewahrung (Standard 365 Tage, 0 = unbegrenzt), Sichtbarkeit (nur eigene Anrufe oder alle; Administratoren sehen immer alles, mit Umschalter „Ich / Haushalt“), alles löschen. Pro Gerät lässt sich der Reiter in den Karteneinstellungen ausblenden.
* **Messenger-Zähler und Statistik-Sensoren (seit v2.23.0, beide aus bis zum Einschalten):** Im selben Optionsschritt lässt sich das Zählen der Messenger-Nachrichten einschalten: empfangene und gesendete Nachrichten pro Chat und Tag, über alle Module; gespeichert werden nur Zahlen und Chatnamen, nie Texte, und erst ab dem Einschalten. Administratoren sehen im Reiter „Statistik“ dann Nachrichten mit Vergleich zum Vorzeitraum, Empfangen/Gesendet, die aktivsten Chats und die Verteilung auf die Messenger. Die Statistik-Sensoren legen am Hub-Gerät „Gesprächszeit heute“, „Gesprächszeit diesen Monat“ (Minuten), „Anrufe heute“, „Verpasste Anrufe heute“ (Attribut `last_caller`) und mit Zähler „Nachrichten heute“ (`received`, `sent`) an – z. B. für eine Benachrichtigung bei verpassten Anrufen. Ausschalten entfernt die Sensoren wieder.
* **Verlauf, Download und KI-Assistent (seit v2.11.50):** Beim Mitschreiben zeigt der Knopf **„Verlauf“** oben im Gespräch alles bisher Mitgeschriebene aller Teilnehmer. Wer eine Konferenz früher verlässt, bekommt den Teil bis dahin in seinen Anrufverlauf; am Ende bekommt jeder das ganze Protokoll. Jedes Protokoll lässt sich als Text herunterladen und an einen installierten KI-Assistenten (Google AI, OpenAI, Anthropic …) geben: Zusammenfassung, Aufgaben & Termine, Protokoll mit Beschlüssen, Übersetzung ins Englische oder eine eigene Frage. Auch das Ergebnis lässt sich herunterladen.

**Einrichten:** *Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Transkription*
* **Untertitel im Anruf:** *Automatisch* (Home Assistant, sonst Browser), *Home Assistant*, *Browser* oder *Aus*.
* **Spracherkennung / Sprache:** leer lassen, um die Einstellungen der Assist-Pipeline zu übernehmen.
* **Eingehende Sprachnachrichten automatisch abschreiben:** an oder aus.

Pro Karte lässt sich der Modus überschreiben:
```yaml
type: custom:chatassistant-card
transcription: auto # auto | ha | browser | off
```

> ℹ️ Der Modus *Browser* nutzt die Web Speech API (Chrome/Edge/Safari schicken das Audio dabei an Google bzw. Apple, Firefox kann es nicht). Mit *Home Assistant* bleibt das Audio bei deiner Spracherkennung – bei einer lokalen Engine im Haus. Ist keine Engine eingerichtet, fällt *Automatisch* auf den Browser zurück; der Status-Chip über den Untertiteln zeigt, was gerade aktiv ist.

**Datenschutz:** Abgeschriebene Sprachnachrichten werden in `.storage/chatassistant.transcripts` zwischengespeichert (nur die neuesten 3000), damit sie nicht jedes Mal neu erzeugt werden. Sie sind wie die Chats nur für Administratoren sichtbar.

## ☎️ Festnetz über die FRITZ!Box (seit v2.32.0)

Die Karte wird zum Festnetztelefon: Eine kleine App (Asterisk) meldet sich als IP-Telefon an der FRITZ!Box an, die Karten melden sich über Home Assistant bei ihr an. So geht es auch per HTTPS und Nabu Casa, ohne offene Ports.

* **Eingehend:** Alle Karten klingeln (Nicht stören lehnt ab, Lautlos klingelt stumm), dazu Push mit *Öffnen*/*Ablehnen*, Echo-Ansage („Anruf von 0 7 1 1 … für das Festnetz“) und ein Eintrag im Anrufbuch. Verpasst → Push mit *Zurückrufen*.
* **Ausgehend:** Reiter **Telefon** mit Wähltasten, letzten Festnetz-Anrufen zum Zurückrufen und einem **Echo-Test** (`*43`), der ohne FRITZ!Box Mikrofon und Ton prüft.
* **Im Gespräch:** Stumm, Tastatur für Tonwahl, Auflegen.
* **Telefonbuch (seit v2.33.0):** Namen aus dem FRITZ!Box-Telefonbuch bei ein- und ausgehenden Anrufen (Karte, Push, Echo-Ansage, Anrufbuch) und Suche nach Name oder Nummer beim Wählen. Kontakte der Smartphones kommen über den Google-/iCloud-Abgleich der FRITZ!Box dazu.
* **Klingeltöne (seit v2.34.0):** acht eingebaute Töne und eigene Uploads (MP3/M4A/WAV/OGG/FLAC bis 3 MB, für alle Geräte in HA gespeichert), getrennt wählbar für Anrufe und Festnetz unter *Einstellungen → Mikrofon & Ton*.
* **In Home Assistant:** `binary_sensor.…_festnetz_verbunden` und das Bus-Event `chatassistant_phone_event` (`incoming`, `outgoing`, `answered`, `ended` mit Nummer, Name, Station und Status) für eigene Automationen.

### Einrichten
1. **FRITZ!Box:** *Telefonie → Telefoniegeräte → Neues Gerät einrichten → Telefon → LAN/WLAN (IP-Telefon)*, Benutzername und Kennwort vergeben, Rufnummern wählen.
2. **App installieren:** `addon/telefon` nach `/addons/telefon` kopieren (Terminal-Add-on: `cp -r /config/ha_chatassistant_repo/addon/telefon /addons/`), dann *Einstellungen → Apps → App-Store → ⋮ → Nach Updates suchen* und unter *Lokale Apps* „Telefon (ChatAssistant)“ installieren.
3. **App-Optionen:** FRITZ!Box-Adresse, Benutzername und Kennwort aus Schritt 1 sowie ein zufälliges `secret` (mindestens 16 Zeichen) eintragen und starten.
4. **ChatAssistant → Konfigurieren → ☎️ Festnetz:** einschalten, Adresse `127.0.0.1`, dasselbe Geheimnis. Der Dialog prüft die Verbindung sofort.
5. **Telefonbuch (optional):** im selben Dialog unter *Telefonbuch aus* den Eintrag **FRITZ!Box Tools** wählen oder ✏️ mit FRITZ!Box-Adresse, Benutzer und Kennwort (Recht *FRITZ!Box Einstellungen* oder *Sprachnachrichten, Faxnachrichten, FRITZ!App Fon und Anrufliste*; TR-064 unter *Heimnetz → Netzwerk → Netzwerkeinstellungen* erlauben). Gelesen wird alle 6 Stunden, die Namen bleiben auch ohne FRITZ!Box-Verbindung.

> Unterwegs (außerhalb des Heimnetzes) klappt die Anmeldung, die Sprache aber noch nicht zuverlässig. Ein TURN-Relay für die App ist als nächste Etappe geplant.

## ✈️ Universelle Messenger-Bridges (Telegram, WhatsApp, Signal)

Verpasse keinen Besucher mehr an der Haustür, selbst wenn du unterwegs bist! ChatAssistant bindet sich nativ an deine bevorzugten Messenger an.

### 1. Telegram Bridge (`telegram_bot`)
* **Automatisches Besucher-Foto:** Klingelt jemand an der Tür, schickt ChatAssistant sofort ein hochauflösendes Schnappschuss-Foto an deinen Telegram-Chat.
* **Interaktive Inline-Buttons:** Direkt unter dem Foto kannst du Schnellaktionen ausführen:
  * `[📦 Paket ablegen]` – Sendet eine Durchsage an die Türstation.
  * `[⏳ Gleich da]` – Informiert den Besucher, dass du im Anmarsch bist.
  * `[🔓 Haustür öffnen]` – Löst den Türöffner aus (gesichert über Chat-ID & User-ID Prüfung).
  * `[🚫 Beenden]` – Bricht den Rufvorgang ab.
* **Bidirektionaler Chat:** Antworte in Telegram einfach als Text. Deine Nachricht erscheint sofort als blaue `✈️ Telegram`-Chatblase im Video-Drawer aller Wandstationen!

### 2. WhatsApp & Signal Bridges
* **WhatsApp (`notify.whatsapp`):** Sendet Besucher-Schnappschüsse direkt an deine hinterlegte Mobilnummer. Antworten aus WhatsApp fließen mit stylishem grünem `🟢 WhatsApp`-Badge in den Chat-Drawer ein.
* **Signal (`notify.signal`):** Maximale Privatsphäre via Signal-CLI. Besucher-Fotos und Benachrichtigungen werden Ende-zu-Ende verschlüsselt zugestellt (gekennzeichnet mit blauem `🔵 Signal`-Badge).

### Konfiguration der Messenger-Bridges:
1. In Home Assistant: **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren**.
2. Aktiviere die gewünschten Bridges (Telegram, WhatsApp und/oder Signal).
3. Trage deine Telegram Chat-ID bzw. Telefonnummern ein und aktiviere **Schnappschuss bei Klingeln senden**.

---

## ✨ KI-Gesprächszusammenfassung via Assist & LLM

<div align="center">
  <img src="images/screenshot_history_ai_summary.svg" alt="Klingel-Historie mit Schnappschüssen und KI-Zusammenfassung" width="800">
</div>

Wurde ein Anruf verpasst oder hat ein Besucher eine Nachricht hinterlassen, fasst ChatAssistant das Gespräch automatisch prägnant in 1–2 Sätzen zusammen.

* **Unterstützte KI-Modelle:** Funktioniert mit allen in Home Assistant hinterlegten Conversation-Agents:
  * **Lokal:** Home Assistant Assist, Ollama (Llama 3, Mistral), LocalAI.
  * **Cloud:** OpenAI (GPT-4o), Google Generative AI (Gemini), Anthropic (Claude), OpenRouter.
* **Sensoren & Verlauf:**
  * Die Zusammenfassung wird in `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung` gespeichert (mit den Attributen `caller`, `timestamp`, `transcript` und `agent_used`).
  * Im Reiter **`Anrufe`** erscheint für jeden Anruf eine edle lila Pro-Card-Callout-Box (`✨ KI-Zusammenfassung`).
  * Die Zusammenfassung wird bei Bedarf automatisch per Push / Telegram an dein Smartphone gesendet.

---

## 🚪 Türöffner, Schnappschuss-Archiv & Audio-DSP

<div align="center">
  <img src="images/screenshot_door_call.svg" alt="Aktiver Tür-Videoanruf mit Türöffner und Schnellaktionen" width="800">
</div>

### 1. Türöffner (`door_entity`)
Verknüpfe jedes smarte Schloss, jedes Relais oder jeden Summer:
* Unterstützt `lock.*` (ruft `lock.unlock` auf), `button.*` (ruft `button.press` auf) und `switch.*` (ruft `switch.turn_on` auf).
* Während des Live-Videoanrufs erscheint ein dezenter Türöffner-Knopf (`🔓`). Ein Klick entriegelt die Tür sofort und blendet den Erfolgs-Toast `🔓 Haustür entriegelt! ✓` ein.

### 2. DSGVO-konformes Besucher-Schnappschuss-Archiv
* Bei jedem Videoanruf wird automatisch ein Standbild erfasst. Zudem steht während des Gesprächs eine manuelle `📸`-Taste bereit.
* Die Bilder werden lokal unter `/config/chatassistant/snapshots/` abgelegt (keine Fremdserver) und nur an angemeldete Nutzer ausgeliefert (`/api/chatassistant/snapshot/…`, signierte Links). Seit v2.2.0 liegen sie nicht mehr im öffentlichen `www`-Ordner; ältere Fotos werden beim Start automatisch verschoben.
* Für den Foto-Versand an Telegram muss der Ordner erlaubt sein: `homeassistant: allowlist_external_dirs: [/config/chatassistant]` in der `configuration.yaml`.
* Ein automatisches Rollen-Pruning beschränkt den Speicherplatz auf maximal 50 Schnappschüsse.
* Im Reiter **`Anrufe`** lassen sich Bilder per Klick in einem Lightbox-Modal mit Vollbild-Zoom öffnen, als JPEG herunterladen (`⬇️ Speichern`) oder sofort DSGVO-konform löschen (`🗑️ Löschen`).

### 3. Hardware-Audio-DSP & 4-Sekunden-Echoprobe
Über das Einstellungs-Zahnrad (`⚙️`) der Karte kannst du die WebRTC-Audioverarbeitung an die Akustik deiner Wandtablets anpassen:
* **Acoustic Echo Cancellation (AEC):** Verhindert Rückkopplungen zwischen Tablet-Lautsprecher und Mikrofon.
* **Noise Suppression (NS):** Filtert Hintergrundrauschen und Lüftergeräusche heraus.
* **Auto Gain Control (AGC):** Gleicht leise Stimmen automatisch auf optimale Hörbarkeit an.
* **4-Sekunden Loopback-Test:** Nimmt 4 Sekunden deiner Stimme auf und spielt sie zur sofortigen Qualitätskontrolle ab.

---

## 📱 Dashboard-Integration & Layout-Modi

<div align="center">
  <img src="images/screenshot_tile_layout.svg" alt="WashData und Bubble Card Pro Kachelmodus" width="800">
</div>

Entsprechend den Richtlinien moderner Home Assistant Dashboards unterstützt ChatAssistant schlanke Kacheln im **Pro Card & Bubble Card Stil**:

> **Name jedes Geräts:** Ohne `station_name` benennt sich jedes Gerät selbst („iPhone“, „Windows-PC“, „iPad“ …) und hängt bei Gleichstand eine Nummer an („iPhone 2“). Antippen des Namens oben rechts (✏️) ändert ihn nur für dieses Gerät. `station_name` in der Karte gilt für alle Geräte, die dieses Dashboard zeigen.

### 1. Kompakte Pro-Kachel (`layout: tile` - Bubble Card Stil):
Ideal für Haupt-Dashboards. Belegt nur eine einzige Zeile, zeigt Live-Status, DND-Toggle, Schnellruf und lässt sich mit Klick auf `⛶` direkt vor Ort zur vollen Intercom ausklappen (bzw. expandiert bei eingehendem Anruf automatisch):

```yaml
type: custom:chatassistant-card
title: Haustür Intercom
station_name: Flur Tablet
layout: tile
door_entity: lock.haustuer_schloss
```

### 2. Vollständige Intercom-Konsole (`layout: detail`):
Standard-Ansicht für Steuerungsseiten. Seit v2.11.51 im Stil von WashData mit den Reitern **Start** (Hauskonferenz, Rundruf, letztes Protokoll, Stationen), **Protokolle**, **Anrufe**, je ein Reiter pro Messenger (**Telegram**, **WhatsApp** …) und **⚙ Einstellungen** (Gerätename, Nicht stören, Mikrofon & Ton, Raum-Code, Remote):

```yaml
type: custom:chatassistant-card
title: ChatAssistant Intercom
station_name: Wohnzimmer Wandtablet
layout: detail
door_entity: switch.haustuer_summer
```

### 3. Großflächiges Wanddisplay (`layout: panel`):
Maximierte Ansicht für Kiosk-Tablets mit permanent sichtbarem Video- und Steuerelement.

### 4. Einbindung als modales Pop-up mit `custom:bubble-card`:
```yaml
type: custom:bubble-card
card_type: pop-up
hash: '#intercom'
name: Gegensprechanlage
icon: mdi:phone-in-talk
cards:
  - type: custom:chatassistant-card
    title: ChatAssistant
    station_name: Wandstation
    layout: detail
    door_entity: lock.haustuer
```

---

## 📊 Home Assistant Referenz

### Entitäten

Die Entitäts-IDs richten sich nach der Sprache, die Home Assistant bei der Einrichtung hatte; auf Englisch heißt es zum Beispiel `sensor.chatassistant_hub_last_ai_call_summary`.

| Entität | Typ | Beschreibung |
| :--- | :--- | :--- |
| `sensor.chatassistant_hub_online_stationen` | Sensor | Anzahl online verfügbarer Stationen (Attribute enthalten Stationsliste). |
| `sensor.chatassistant_hub_aktive_gesprache` | Sensor | Anzahl aktuell laufender Gespräche im Haus. |
| `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung` | Sensor | Text der letzten KI-Gesprächszusammenfassung (Attribute: `caller`, `transcript`, `agent_used`, `timestamp`). |
| `binary_sensor.chatassistant_hub_anruf_klingelt` | Binary Sensor | Schaltet auf `on`, wenn aktuell ein Anruf im Haus eingeht (ideal für Automations-Gongs). |
| `switch.chatassistant_hub_<station>_lautlos` | Schalter | Seit v2.31.0 einer pro Station (jedes Gerät, das die Karte einmal geöffnet hat): `on` = **Lautlos**, Anrufe kommen an, aber ohne Klingelton, Echo-Ansage und Push-Ton. Einschalten gilt bis zum Ausschalten; eine Dauer setzt `chatassistant.set_quiet`. Attribute `station_id`, `until`, `connected`. Stationen, die 30 Tage nicht da waren, verlieren ihren Schalter. |
| `binary_sensor.chatassistant_hub_festnetz_verbunden` | Binary Sensor (Verbindung) | Seit v2.32.0: `on`, wenn die App „Telefon (ChatAssistant)“ antwortet und an der FRITZ!Box angemeldet ist; nicht verfügbar, solange das Festnetz in den Optionen aus ist. Attribute `app_connected`, `registered`, `error`, `calls`, seit v2.33.0 `phonebook_contacts`, `phonebook_error`. |
| `binary_sensor.chatassistant_hub_<name>_online` | Binary Sensor (Verbindung) | Seit v2.20.0 einer pro Freund mit eigenem Home Assistant: `on`, wenn er bei der letzten Prüfung (alle 5 Minuten) erreichbar war. Attribute `last_seen`, `last_talked`, `in_call`, `shared`. Sensoren persönlicher Freunde sind anfangs deaktiviert, weil Entitäten für alle Benutzer sichtbar sind; einschalten unter Einstellungen → Entitäten. Umbenennen ändert den Namen, die Entitäts-ID bleibt; Entfernen des Freundes entfernt den Sensor. Raum-Freunde haben keinen Online-Status. |

### Dienste (Services)

#### `chatassistant.call`
Startet gezielt einen Anruf an eine Station oder einen Rundumruf.
```yaml
service: chatassistant.call
data:
  caller_id: 'automations_bot'
  target_id: 'all' # oder konkrete Stations-ID z. B. 'wandtablet_flur'
```

#### `chatassistant.set_dnd`
Aktiviert oder deaktiviert den Ruhemodus („Bitte nicht stören“) für eine Station (z. B. zeitgesteuert zur Nachtruhe).
```yaml
service: chatassistant.set_dnd
data:
  station_id: 'wandtablet_schlafzimmer'
  dnd: true
```

#### `chatassistant.set_quiet`
Lautlos-Modus (seit v2.31.0): Die Station bekommt Anrufe weiter, aber ohne Klingelton, ohne Echo-Ansage und mit Push ohne Ton. Dauer `1h`, `8h`, `morning` (bis 7 Uhr), `always` (bis zum Ausschalten) oder `off`; alternativ `minutes`. Geht auch, wenn die Station gerade offline ist. In der Karte unter ⚙️ → Lautlos. „Nicht stören“ lässt sich dort jetzt ebenfalls mit Dauer einschalten.
```yaml
service: chatassistant.set_quiet
data:
  station_id: 'wandtablet_schlafzimmer'
  duration: morning
```

#### `chatassistant.send_broadcast_message`
Speist von externen Automationen oder Webhooks eine Nachricht direkt in den Chat-Drawer aller aktiven Stationen ein.
```yaml
service: chatassistant.send_broadcast_message
data:
  message: 'Paketbote steht an der Haustür!'
  sender: 'Haustür-Sensor'
  platform: 'system' # 'whatsapp', 'signal', 'telegram' oder 'system'
```

#### `chatassistant.transcribe`
Schreibt eine Audiodatei (erlaubt sind `/config/www`, `/media` und `allowlist_external_dirs`) oder eine Sprachnachricht aus einem Chat ab und gibt den Text zurück (seit v2.9.0).
```yaml
action: chatassistant.transcribe
data:
  file: /media/klingel/nachricht.ogg
  # oder: module: telegram, chat_id: '42', message_id: 1234
  language: de-DE # optional
response_variable: ergebnis # ergebnis.text, ergebnis.engine, ergebnis.language
```

#### `chatassistant.generate_summary`
Triggert manuell oder per Automation eine KI-Zusammenfassung für einen beliebigen Text.
```yaml
service: chatassistant.generate_summary
data:
  text: 'Besucher: Ich habe das Paket für Herrn Müller bei den Nachbarn abgegeben.'
  caller: 'DHL Zusteller'
```

### Native Bus-Events

* **`chatassistant_call_event`:** Wird bei Anrufstart, Rufannahme und Rufende ausgelöst (liefert `event: 'incoming_call'`, `caller_id`, `target_id`). Perfekt für `browser_mod` Popups.
* **`chatassistant_door_unlock_requested`:** Wird ausgelöst, wenn jemand den Türöffner in Telegram (`/ca_door`) betätigt (liefert `chat_id` und `user_id` zur Autorisierungsprüfung).
* **`chatassistant_phone_event`:** Seit v2.32.0 bei Festnetz-Anrufen: `action` (`incoming`, `outgoing`, `answered`, `ended`), `direction` (`in`/`out`), `number`, `name`, `station_id` und bei `ended` `status` (`answered`, `missed`, `declined`, `no_answer`). Der Recorder speichert Ereignisse samt Rufnummer; wer das nicht möchte, schließt das Ereignis im Recorder aus.
* **`chatassistant_ai_summary_ready`:** Wird ausgelöst, wenn eine neue KI-Gesprächszusammenfassung erstellt wurde, mit `summary`, `caller` und `timestamp`. Das Transkript steht nicht im Ereignis, weil der Recorder Ereignisse in der Datenbank speichert; du findest es im Attribut `transcript` von `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung`, das nicht gespeichert wird (seit v2.11.12).

---

## 🌐 Optionales Legacy-Verfahren: Direkte Nabu Casa URL Föderation

> [!NOTE]
> Dieses Verfahren aus Version 1.1 wird aus Gründen der Abwärtskompatibilität weiterhin unterstützt, ist jedoch durch den **Anonymen Raum-Code** weitgehend abgelöst worden.

Für Power-User, die zwei Home-Assistant-Instanzen dauerhaft über einen direkten HTTPS-Signaling-Endpunkt (`/api/chatassistant/remote_signal`) koppeln wollen:
1. **Nabu Casa URL ermitteln:** In Home Assistant unter *Einstellungen → Home Assistant Cloud* deine Nabu Casa Adresse notieren (`https://xxxx.ui.nabu.casa`).
2. **Pre-Shared Key vereinbaren:** Vereinbart ein gemeinsames Passwort (z. B. `mein_geheimer_schluessel_2026`).
3. **Konfiguration:** Unter *Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren* das Häkchen bei **Remote-Verbindung aktivieren** setzen, die Partner-URL eintragen und den Schlüssel hinterlegen.
4. Die Gegenstelle konfiguriert ihre Instanz spiegelbildlich mit deiner URL.

---

## 🚀 Installation & Update

### 1. Installation über den Marketplace (empfohlen)
[![Im Marketplace öffnen](https://img.shields.io/badge/Marketplace-Repository%20öffnen-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

1. Auf den Knopf oben klicken oder das Repository von Hand im **Marketplace → drei Punkte (oben rechts) → Benutzerdefinierte Repositories** hinzufügen:
   * **URL:** `https://github.com/nukleuz80/ha_chatassistant`
   * **Typ:** `Integration`
2. Nach **ChatAssistant** suchen und **Herunterladen** klicken.
3. Home Assistant neu starten und ChatAssistant unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** einrichten.
4. Die **ChatAssistant-Karte** einem Dashboard hinzufügen (Kartenauswahl → *ChatAssistant* oder `type: custom:chatassistant-card`).

Seit v2.8.1 lädt die Integration ihre Karte selbst: Es braucht keine Dashboard-Ressource und keine Dateien in `www/`, und jedes Update bringt die passende Karte gleich mit.

### 2. Manuelle Installation
1. `chatassistant.zip` aus dem [neuesten Release](https://github.com/nukleuz80/ha_chatassistant/releases/latest) herunterladen und nach `/config/custom_components/chatassistant/` entpacken (oder den Ordner `custom_components/chatassistant/` aus diesem Repository kopieren).
2. Home Assistant neu starten und die Integration wie oben einrichten.

> **Update von 2.8.0 oder älter mit manuell eingebundener Karte?** Die alte Dashboard-Ressource bzw. den `extra_module_url`-Eintrag `/local/chatassistant/chatassistant-card.js` und den Ordner `/config/www/chatassistant/` entfernen (`history/` behalten, falls noch vorhanden); die Integration liefert die Karte jetzt selbst aus.

---

## ❓ Häufige Fragen & Fehlerbehebung (FAQ)

### Muss ich Ports im Router öffnen?
**Nein, niemals!** Die Signalisierung läuft entweder über Home Assistant intern, über den sicheren Broker `0.peerjs.com` (Raum-Code) oder den Nabu-Casa-Tunnel. Die Audio- und Videodaten fließen direkt P2P über WebRTC STUN (Google & Cloudflare).

### Warum ist der Raum-Code besser als der alte Nabu-Casa-URL-Tausch?
Der Raum-Code erfordert keinerlei Offenlegung persönlicher URLs, Passwörter oder IPs. Er funktioniert auch, wenn dein Kumpel keine Nabu Casa Cloud besitzt. Zudem entfällt das mühsame Konfigurieren in den Home Assistant Einstellungen.

### Mein Mikrofon oder meine Kamera wird nicht erkannt?
Stelle sicher, dass Home Assistant über **HTTPS** (oder `localhost`) aufgerufen wird. Browser blockieren WebRTC-Kamerazugriffe auf unverschlüsselten `http://`-Verbindungen aus Sicherheitsgründen.

---

## 📄 Lizenz & Dokumentation

* **Lizenz:** MIT Lizenz
* **Versionshistorie:** Siehe [CHANGELOG_de.md](CHANGELOG_de.md)
* **Roadmap & Geplante Features:** Siehe [BACKLOG_de.md](BACKLOG_de.md)
