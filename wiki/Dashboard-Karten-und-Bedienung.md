🏠 [Start](Home) · 🇬🇧 [English version](Dashboard-Card-and-Usage)

Alle Layout-Modi, YAML-Optionen, Reiter, Audio-/Video-Einstellungen und Bedienelemente der `custom:chatassistant-card`.

## YAML-Optionen der Karte

| Option | Typ | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `type` | String | *(Pflicht)* | `custom:chatassistant-card` |
| `title` | String | `ChatAssistant` | Überschrift im Kartenkopf (neben dem Versions-Badge) |
| `layout` | String | `detail` | `tile`, `detail` oder `panel` |
| `station_name` | String | Gerätename | Vorgabename für alle Geräte ohne manuell gesetzten Stationsnamen (`✏️`) |
| `station_id` | String | automatisch | Feste Stations-ID für diese Karte |
| `door_entity` | String | – | Entität für den Türöffner (`lock.*`, `button.*`, `switch.*`) |
| `room_id` | String | – | Fester Raum-Code für diese Karte |
| `room_name` | String | – | Anzeigename des Raum-Partners |
| `transcription` | String | `auto` | Überschreibt den Untertitel-Modus für diese Karte (`auto`, `ha`, `browser`, `off`) |
| `show_chats` | Boolean | `true` | `false` blendet alle Messenger-Reiter auf dieser Karte aus |

## Layout-Modi

### 1. Kompakte Kachel (`layout: tile`)

Ideal für Haupt-Dashboards. Zeigt Status, Lautlos/DND-Anzeige, Schnellruf und öffnet per `⛶` (oder automatisch bei eingehendem Anruf) die vollständige Gegensprechanlage.

```yaml
type: custom:chatassistant-card
title: Haustür Intercom
station_name: Flur Tablet
layout: tile
door_entity: lock.haustuer_schloss
```

### 2. Vollständige Konsole (`layout: detail`)

Standardansicht mit allen verfügbaren Reitern.

```yaml
type: custom:chatassistant-card
title: ChatAssistant Intercom
station_name: Wohnzimmer Tablet
layout: detail
door_entity: switch.haustuer_summer
```

### 3. Großes Wanddisplay (`layout: panel`)

Maximierte Ansicht für Kiosk-Tablets mit dauerhaft präsentem Video- und Steuerbereich.

### 4. Modales Pop-up mit `custom:bubble-card`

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

## Reiter der Karte (`layout: detail`)

* **Chat:** Kacheln für [Babyphone](Babyphone), **Hauskonferenz** und **Rundruf** (ab zwei weiteren Stationen), nach dem ersten Babyphone-Start auch **Babyphone starten**, dazu letztes Gesprächsprotokoll, verbundene Stationen (inkl. Benutzername und Status wie *Bereit*, *Bereit · lautlos*, *Klingelt*, *Im Gespräch*), **Freunde** und aktiver **Raum-Code**.
* **Protokolle:** Gespeicherte Gesprächsmitschriften (ab fünf Protokollen mit Suchfeld), Vorschau und Export als Text (`.txt`), Markdown (`.md`) oder Untertitel (`.vtt`) sowie KI-Assistent (siehe [Transkription, Protokolle & KI](Transkription-Protokolle-und-KI)). Die Zahl zeigt neue Protokolle seit dem letzten Öffnen. Öffnen setzt sie für dein HA-Profil auf allen Geräten zurück.
* **Anrufe:** Haushaltsweites Anrufbuch mit Status (*Angenommen*, *Verpasst*, *Abgelehnt*), Schnappschuss-Lightbox und KI-Zusammenfassung.
* **Statistik:** Auswertung von Gesprächszeiten, Annahmequote, Top-Kontakten, Wochentag × Uhrzeit Babyphone und Geräuschwächter sowie (für Admins mit aktiviertem Zähler) Messenger-Nachrichten. Pro Gerät unter **⚙️ Einstellungen** ausblendbar.
* **Telefon:** Erscheint, sobald [Festnetz über die FRITZ!Box](Festnetz-ueber-die-FRITZBox) aktiviert ist (Wählfeld, Kontakt-Suche, letzte Festnetz-Anrufe, `*43` Echo-Test).
* **Messenger-Reiter:** Eigene Reiter für jedes aktive Modul (**Telegram**, **WhatsApp**, **Signal**, **Matrix**, 🧪 **Discord**), nur für Administratoren sichtbar (und über `show_chats: false` pro Karte ausblendbar). Ausnahme ist der [Kinder-Messenger](Messenger-Module#kinder-messenger).
* **⚙️ Einstellungen:** Aufgeteilt in **Gerät**, **Anrufe & Ton**, **Freunde & Remote**, **Datenschutz**, **Türklingel** (nur Administratoren) und **Hilfe & Kontakt**. Dort findest du unter anderem Gerätename, Nicht stören, Lautlos, Mikrofon & Ton, [🧪 Auf allen HA-Seiten → Türklingel](Türklingel), Transkription testen, Raum-Code und *Deine Adressen*.

* **Kameras:** Eine eigene Ansicht je eingerichteter Kamera oder Türklingel. Siehe [Kamera-Reiter](Türklingel#kamera-reiter).
* **Xplora:** Chat und weitere Ansichten je freigegebener Uhr. Siehe [Xplora-Uhr](Xplora-Uhr).
* **Automationen:** Für Administratoren mit Links zum Home-Assistant-Editor. Siehe [Automationsbeispiele](Automationen-und-Beispiele).

## Sprache, Tastatur und Kontraste

* **Sprache:** Die Karte folgt der Sprache deines Home-Assistant-Profils. Deutsch bleibt Deutsch, alle anderen Sprachen bekommen Englisch; Datum, Uhrzeit und Gesprächsdauer folgen mit.
* **Tastatur:** Alle Zeilen und Kacheln (Chats, Stationen, Freunde, Protokolle) lassen sich mit Tab erreichen und mit Enter oder Leertaste öffnen. Der Fokus ist sichtbar umrandet.
* **Kontraste nach WCAG AA** in hellem und dunklem Theme; Farben kommen aus deinem Theme (`--primary-color` usw.).

## Anrufliste und eigene Seite

* Der Reiter **Anrufe** zeigt zuerst die letzten 50 Anrufe; **„Ältere Anrufe anzeigen“** lädt weitere dazu.
* Unter *Konfigurieren → 🏠 Hausfunk & Karte → 🧩 Karte anzeigen* legt ChatAssistant eine eigene Seite in der Seitenleiste an (Adresse `/chatassistant-app`) oder fügt die Karte oben in eine Ansicht eines deiner Dashboards ein. Ein selbst angelegtes Dashboard `/chatassistant` bleibt unberührt.

### Ungelesene Nachrichten in der Seitenleiste

Die Seite **ChatAssistant** zeigt in der Seitenleiste, wie viele Nachrichten noch ungelesen sind. Du schaltest die Zahl pro Gerät unter **⚙️ Einstellungen → Gerät → Ungelesene Nachrichten in der Seitenleiste** ein oder aus.

* Gezählt werden Messenger (nur für Administratoren), Xplora und Chats zwischen deinen Geräten. Stummgeschaltete Chats zählen nicht mit.
* Kinder sehen nur die Zahl für ihre eigenen Chats.
* WhatsApp meldet nicht, was du auf dem Handy liest. Die Zahl kann deshalb abweichen.

## Gerätename & Benutzernamen

* Ohne `station_name` vergibt die Karte einen Gerätenamen (`iPhone`, `iPad`, `Windows-PC`, `Android-Tablet` …) und nummeriert bei Gleichstand automatisch hoch (`iPhone 2`).
* Ein Tipp auf **✏️** oben rechts ändert den Namen **nur für dieses eine Gerät** und hat Vorrang vor `station_name`.
* Ist unter *Konfigurieren → 🔔 Benachrichtigungen & Ansagen → 📢 Ansagen auf Echo & Benutzernamen* **Benutzernamen neben dem Gerätenamen zeigen** aktiv, steht der angemeldete HA-Benutzer in Klammern dahinter, z. B. `Windows-PC (Demo)`.

## Aufgeräumte Anrufleiste (`⋯`) & Stumm-Erkennung

Die Hauptleiste im Gespräch enthält **Stumm**, **Kamera an/aus**, **Kamera drehen** (Front-/Rückkamera auf Mobilgeräten bzw. nächste Kamera am PC, ausgeblendet bei nur einer Kamera), **Tür** (`🔓`, nur mit `door_entity`), **Chat** und **Auflegen**.

### Chat ohne Sprache oder Video

Bei erreichbaren Stationen, Freunden und verbundenen Raum-Partnern steht direkt neben **Sprachanruf** und **Videoanruf** ein dritter Aktionsknopf bereit. Er öffnet denselben gemeinsamen Chat-Drawer mit Text, Fotos, Videos und Sprachnotizen, startet aber kein WebRTC und fragt weder Kamera noch Mikrofon an. Eingehende Direktnachrichten werden pro Kontakt gruppiert, mit Unread-Badge angezeigt und bleiben beim Wechsel der Home-Assistant-Ansicht oder im Floating Dock verfügbar.

Standalone- und 1:1-Chatinhalte werden im Browser mit P-256-ECDH und AES-GCM verschlüsselt. Jedes Gerät behält seinen privaten Schlüssel im lokalen Browserspeicher; Home Assistant und der öffentliche Raum-Signaling-Broker sehen nur öffentliche Schlüssel, verschlüsselte Envelopes und verschlüsselte Mediendateien. Unverschlüsselte Standalone-Nachrichten werden abgewiesen. Hochgeladene Chatdateien sind 24 Stunden abrufbar. Danach löscht sie die nächste Bereinigung (alle 6 Stunden und beim Start).

Ein Tipp auf **`⋯`** klappt eine zweite Zeile darüber auf (bleibt offen, bis du sie schließt):
* **Geräte:** Mikrofon, Kamera und Lautsprecher direkt im Gespräch wechseln, ohne aufzulegen. Wird ein neues Headset angesteckt, erscheint ein Hinweis zum schnellen Wechsel.
* **Untertitel (`CC`):** Live-Transkription nach gegenseitiger Zustimmung anfordern/beenden.
* **Schnappschuss (`📸`):** Manuellen Besucher-Schnappschuss speichern.
* **Sicherheitsnummer (Schild mit Schlüssel):** Prüfen, ob die Verbindung wirklich direkt zu deinem Gesprächspartner führt, siehe [Sicherheitsnummer vergleichen](#sicherheitsnummer-vergleichen).
* **Freund einladen (`👤+`):** In einer Hauskonferenz einen Home-Assistant-Freund als Gast einladen.

### Sicherheitsnummer vergleichen

Mit der Sicherheitsnummer prüfst du, ob dein Direktchat oder Anruf wirklich mit dem Gerät deines Gegenübers verschlüsselt ist und niemand dazwischen einen Schlüssel ausgetauscht hat. Sie besteht aus zwölf Gruppen mit je fünf Ziffern.

**Im Chat**

1. Öffne den Chat und tippe oben auf das Schild mit dem Schlüssel. Dein Gegenüber macht dasselbe.
2. Vergleicht die Nummern nebeneinander oder am Telefon, nicht in diesem Chat.
3. Setze bei gleicher Nummer den Haken **Verglichen, die Nummer stimmt überein**.

Nutzt dein Gegenüber mehrere Geräte, siehst du je Gerät eine Nummer. Eine davon muss auf dem Gerät stehen, das ihr gerade vergleicht. Darunter stehen deine eigenen Geräte, die den Chat ebenfalls lesen können.

**Wenn sich ein Schlüssel ändert,** erscheint im Chat ein Hinweis. Das passiert zum Beispiel bei einem neuen Handy, einem anderen Browser oder gelöschten Browserdaten. Hast du die Nummer mit diesem Kontakt schon verglichen, sendet die Karte erst wieder, wenn du den neuen Schlüssel annimmst. **Später** ändert nichts, das Senden bleibt angehalten. Frag im Zweifel auf einem anderen Weg nach.

Der Haken gilt genau für die Geräte auf beiden Seiten, die du beim Vergleich gesehen hast, und nur für dein Home-Assistant-Konto in diesem Browser. Kommt auf einer der beiden Seiten ein Gerät dazu oder ändert sich ein Schlüssel, verschwindet er. Vergleicht dann neu. Angenommene Geräte bleiben angenommen, auch wenn sie abwechselnd online sind. Sind die aktuellen Schlüssel nicht abrufbar, zeigt die Karte keine Nummer.

**Im Anruf**

Tippe auf **`⋯`** und dann auf das Schild. Lest euch die Nummer gegenseitig vor. Sie gilt nur für dieses Gespräch. In der Hauskonferenz steht eine Nummer je Teilnehmer, und die Liste wird ergänzt, wenn jemand dazukommt.

**Was die Nummer nicht leistet:** Beim ersten Kontakt vertraut die Karte dem angebotenen Schlüssel, bis ihr vergleicht. Die Karte selbst kommt von deinem Home Assistant. Wer ihn oder eines eurer Geräte vollständig kontrolliert, kann auch die Anzeige verändern. Für Festnetzanrufe und Messenger wie Telegram gibt es hier keine Nummer.

### Bildschirm teilen

Tippe in einem laufenden Videoanruf oder einer Hauskonferenz in der Anrufleiste auf **Bildschirm teilen** (Monitor mit Pfeil). Wähle im Browser einen Bildschirm, ein Fenster oder einen Tab. Das geteilte Bild ersetzt dein Kamerabild, dein Mikrofon läuft wie eingestellt weiter. Zum Beenden nutze denselben Knopf oder die Schaltfläche des Browsers. Das Kamerabild kehrt zurück, sofern es eingeschaltet war.

**🧪 Experimentell** · Du brauchst eine aktive Videoverbindung und einen Desktop-Browser über HTTPS. Handys und Tablets können zuschauen. **Ton mitschicken** ist ab Werk aus und nur in Chrome am PC möglich. Bei reinen Sprachanrufen ist der Knopf ausgeblendet. Prüfe bei Videoanrufen die [Geräte und Berechtigungen](Einstellungen#3-bildschirmfreigabe-screen_share) für dein Konto und die Anrufart.

| Du teilst deinen Bildschirm | So sieht es die Gegenseite |
|---|---|
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_screen_share_desktop.png" alt="Eigene Ansicht beim Teilen: Knopf hervorgehoben, geteiltes Bild in der kleinen Vorschau" width="400"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_screen_share_view_desktop.png" alt="Gegenseite sieht den geteilten Bildschirm groß im Anruf" width="400"> |

Während du teilst, ist der Knopf farbig hervorgehoben und deine kleine Vorschau zeigt das geteilte Bild.

### Live-Gesichtseffekte

Öffne im Videoanruf oder in der Hauskonferenz **⋯ → Effekte**, um dein Kamerabild um eine Maske, einen Hut oder eine Brille zu ergänzen. Die Effekte laufen lokal in deinem Browser.

### Stummschaltung & Taste `M`

* Am PC schaltet die Taste **M** im Gespräch stumm und wieder laut (außer während du im Chat tippst).
* Auf deiner eigenen Ansicht steht **„Du bist stumm“**; andere sehen **„… ist stumm“** bzw. ein rotes Mikrofon-Symbol an deiner Konferenz-Kachel.
* Sprichst du stummgeschaltet, erinnert dich lokal im Browser der Hinweis **„Du sprichst, bist aber stumm – tippen zum Einschalten“** (ohne Audio zu übertragen).

## Geräteauswahl, Audio-DSP & Klingeltöne

Unter **⚙️ Einstellungen → Anrufe & Ton → Mikrofon & Ton**:

* **Geräteauswahl (pro Gerät/Browser):** Standard-Mikrofon, Kamera und Lautsprecher wählen, inklusive Live-Vorschau, Pegelbalken und Testton. *(Hinweis: Die Lautsprecher-Auswahl wird in Chrome, Edge und Firefox unterstützt; Safari unter iOS/macOS steuert das Ausgabegerät systemseitig.)*
* **Audio-DSP:** Acoustic Echo Cancellation (**AEC**), Noise Suppression (**NS**) und Auto Gain Control (**AGC**) sowie ein **4-Sekunden-Echoprobentest** (Loopback).
* **Klingeltöne:** Getrennt für **Anrufe** und **Festnetz** pro Gerät wählbar, mit Vorhör-Knopf (`▶`):
  * **8 eingebaute Töne:** *Klassisch*, *Telefonklingel*, *Ding-Dong*, *Marimba*, *Digital*, *Harfe*, *Sanft*, *Retro*.
  * **Eigene Töne hochladen:** MP3, M4A, WAV, OGG, FLAC, AAC oder WebM bis **3 MB** (maximal **40** Dateien in Home Assistant gespeichert, auf allen Geräten wählbar; löschen dürfen nur Uploader und Administratoren).

### Sprachqualität für Sprachnachrichten

Unter **Einstellungen → Anrufe & Ton → Mikrofon & Ton** wählst du die Qualität und tippst auf **Einstellungen speichern & Schließen**. Die Auswahl gilt für neue Aufnahmen in Signal, Telegram, WhatsApp, Matrix, Discord und im Anruf-Chat. Die Tonqualität laufender Anrufe bleibt gleich. Die Karte speichert die Wahl pro HA-Benutzer in diesem Browser, damit du zum Beispiel unterwegs kleinere Dateien aufnehmen kannst.

| Stufe | Zielbitrate | Ungefähre Größe pro Minute |
| --- | ---: | ---: |
| Sparsam | 24 kbit/s | 180 kB |
| Standard (Voreinstellung) | 32 kbit/s | 240 kB |
| Hoch | 64 kbit/s | 480 kB |
| HD | 128 kbit/s | 960 kB |

Standard entspricht der bisherigen Signal-Einstellung. Sparsam senkt die Datenmenge um ein Viertel. Hoch verdoppelt die Bitrate für mehr Klangdetails.

### Restzeit und Dateigröße

Der Balken zeigt, wie viel der verfügbaren Aufnahme bereits verbraucht ist. Bei **75 %** wird er orange, bei **88 %** rot. Die Aufnahme endet automatisch, sobald die Zeit oder der Platz knapp wird. Im Messenger sind höchstens fünf Minuten möglich, im Anruf-, Direkt- und Raum-Chat drei Minuten. Bei Bildern und Dateien siehst du vor dem Senden die Größe im Verhältnis zur Grenze. Zu große Anhänge kannst du entfernen und durch kleinere ersetzen.

Die Tabelle enthält Schätzwerte ohne Containerdaten. Anfangs rechnet die Karte mit der gewählten Bitrate plus 5 % für den Container. Safari, insbesondere unter iOS, kann `audioBitsPerSecond` ignorieren oder ablehnen. Dann gilt die Browser-Voreinstellung. Die Karte fordert jede Sekunde einen Datenblock an und berechnet die Rate aus allen empfangenen Bytes einschließlich Container und der verstrichenen Zeit. Sie hält Platz für einen weiteren Block und 1 KiB Abschlussdaten frei. Bei verspäteten Blöcken kann die Restzeit springen. Vor dem Upload prüft die Karte die fertige Datei erneut. Die Messenger können Audio beim Versand umwandeln.

| Versandweg | Grenze und Quelle |
| --- | --- |
| Signal, Telegram, WhatsApp | 15 MiB pro Datei (`MESSENGER_UPLOAD_MAX_BYTES` in `const.py`, geprüft in `views.py`). |
| Discord | 10 MiB pro Datei (`UPLOAD_MAX` in `messenger/discord.py`), passend zum [Standardlimit von Discord](https://docs.discord.com/developers/reference#uploading-files). |
| Matrix | Der kleinere Wert aus 15 MiB und [`m.upload.size`](https://spec.matrix.org/latest/client-server-api/#get_matrixclientv1mediaconfig). `messenger/matrix.py` fragt zuerst `/_matrix/client/v1/media/config`, dann bei Bedarf `/_matrix/media/v3/config` ab. Das Ergebnis gilt eine Stunde. Ohne Antwort gilt der letzte Wert oder zunächst 15 MiB. Nach fünf Minuten ist eine neue Abfrage möglich. |
| Anruf und Direktchat | Audio und Video lokal 20 MiB, remote 8 MiB (`CALL_MEDIA_MAX_BYTES` und `CALL_MEDIA_REMOTE_MAX_BYTES` in `call_media.py`). |
| Raum-Chat über das Relay | Audio und Video 1,5 MiB (`CA_CALL_MEDIA_MAX.room` in `chatassistant-card.js`). Bei verschlüsseltem Audio und Video zieht die Karte auf allen Wegen 16 Byte für den AES-GCM-Tag ab. |
| Fotos im eigenen Chat | Die Vorschau zählt die Zeichen des verkleinerten JPEG als Base64-Daten-URL. Die Karte verwendet die Grenze von 3 MiB aus `remote_payload.py` (`_MAX_IMAGE_LENGTH`). |

Ein vorgeschalteter Proxy oder Dienst kann kleinere Grenzen setzen, die der Karte unbekannt sind.

## Nicht stören, Lautlos & Deine Adressen

* **Lautlos-Modus (⚙️ → Lautlos):** Anrufe erscheinen auf dem Bildschirm, klingeln aber ohne Ton, ohne Echo-Ansage und mit stiller Push (`1 Stunde`, `8 Stunden`, `Bis 7 Uhr`, `Bis zum Ausschalten`). Siehe auch [Anrufbuch, Statistik & Push](Anrufbuch-Statistik-und-Push).
* **Nicht stören (DND):** Lehnt Anrufe ab und schließt die Station aus Rundrufen aus – ebenfalls mit Laufzeit (`1 Stunde`, `8 Stunden`, `Bis 7 Uhr`, `Bis zum Ausschalten`).
* **Deine Adressen (⚙️):** Zeigt alle erkannten URLs deines Home Assistant zum Kopieren (Nabu Casa, Tailscale MagicDNS/100er-IP/Serve/Funnel, Cloudflare Tunnel, DuckDNS, interne/externe HA-Netzwerkadressen sowie eigene Einträge aus *Konfigurieren → 🌍 Freunde & Fernzugriff*). Die Übersicht ist Administratoren vorbehalten.

## Fehlerbehebung

- **Karte fehlt.** Prüfe den unter **Konfigurieren → 🏠 Hausfunk & Karte → Karte anzeigen** ausgewählten Ort. Bei einem YAML-Dashboard prüfe Kartentyp und Ansicht. Siehe [Installation und Einrichtung](Installation-und-Einrichtung).
- **Reiter fehlt.** Prüfe, ob die Funktion eingeschaltet ist und dein Home-Assistant-Benutzer Zugriff hat. Ein Administrator kann [Bereiche je Benutzer](Einstellungen#22--erlaubte-bereiche-je-benutzer-user_access) sperren. Kamera-Reiter und Statistik lassen sich je Gerät ausblenden.
- **Anrufsteuerung fehlt.** Prüfe, ob dein Browser Mikrofon und Kamera freigibt. Siehe [Fehlerbehebung](Fehlerbehebung-und-FAQ).
