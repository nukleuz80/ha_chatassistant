🏠 [Start](Home) · 🇬🇧 [English version](Dashboard-Card-and-Usage)

Alle Layout-Modi, YAML-Optionen, Reiter, Audio-/Video-Einstellungen und Bedienelemente der `custom:chatassistant-card`.

## YAML-Optionen der Karte

| Option | Typ | Standard | Beschreibung |
| :--- | :--- | :--- | :--- |
| `type` | String | *(Pflicht)* | `custom:chatassistant-card` |
| `title` | String | `ChatAssistant` | Überschrift im Kartenkopf (neben dem Versions-Badge) |
| `layout` | String | `detail` | `tile`, `detail`, `panel` oder `kids` |
| `contacts` | Liste | leer | Bis zu 24 Einträge für das Kindertelefon, in der angegebenen Reihenfolge |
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

### 4. Kindertelefon (`layout: kids`)

Ein Tipp auf ein Foto startet den Anruf. Die Karte zeigt nur die eingetragenen Kontakte. Reiter, Einstellungen, Chat, Bildschirmfreigabe und Türöffner bleiben ausgeblendet. Im Festnetzgespräch kann dein Kind das Mikrofon stummschalten und auflegen.

Das Kindertelefon blendet Klingelfenster aus und lehnt Anfragen zur Mitschrift auch bei aktiviertem automatischem Mitlesen ab. Diese Einschränkungen gelten weiter, wenn du während des Gesprächs die Dashboard-Ansicht verlässt und das schwebende Fenster vergrößerst.

**Prüfe vor der Übergabe des Tablets**, ob die Fotos oder die leere Kontaktliste erscheinen. Ältere Karten ignorieren `kids` und zeigen die normalen Reiter und weitere Kontakte. Sind Reiter sichtbar, aktualisiere die Karte, leere den Browsercache und lade das Dashboard neu.

1. Wähle im YAML-Editor der Karte `layout: kids`. Ohne diese Angabe bleibt die Standardansicht aktiv.
2. Speichere die Karte zunächst ohne `contacts`. Als Administrator kannst du jetzt die Vorlage mit den bekannten Stationen und Freunden kopieren. Andere Benutzer sehen nur den Hinweis, einen Erwachsenen zu fragen.
3. Übernimm die gewünschten Einträge in die Kartenkonfiguration. Gib pro Person entweder `station` oder `number` an. Prüfe die Auswahl mit dem Konto des Tablets.

```yaml
type: custom:chatassistant-card
layout: kids
station_name: Kinderzimmer
contacts:
  - station: station_ab12cd
    name: Mama
    photo: person.mama
  - station: station_ef34gh
    name: Papa
    photo: /local/fotos/papa.jpg
    mode: audio
  - number: "+1 202 555 0101"
    name: Oma
```

| Angabe | Bedeutung |
| :--- | :--- |
| `station` | Stationskennung aus der Vorlage. Bei Freunden gehört das Präfix `remote_f_` dazu. |
| `number` | Rufnummer in Anführungszeichen. Das [Festnetz](Festnetz-ueber-die-FRITZBox) muss eingerichtet und verbunden sein. |
| `name` | Beschriftung unter dem Foto. Ohne Angabe erscheint der Stationsname, die Kennung oder die Rufnummer. |
| `photo` | Entität mit lokalem `entity_picture` oder Bildpfad auf demselben Home Assistant. Bei fehlenden, externen oder nicht ladbaren Fotos erscheinen die Anfangsbuchstaben. |
| `mode` | Für Stationen und Freunde `video` (Standard) oder `audio`. Festnetzgespräche sind immer Audioanrufe. |

Graue Fotos zeigen an, dass ein Anruf gerade nicht möglich ist. Ein Tipp darauf startet keinen Anruf. Bei Abwesenheit, besetzter Leitung oder ausbleibender Antwort erscheint **… ist gerade nicht da**. Nach zehn Sekunden oder mit **Zurück** erscheinen wieder die Fotos.

> **Grenzen der Ansicht**
> Die Liste schränkt nur die Anzeige dieser Karte ein. Auch andere Personen können weiterhin anrufen. Verwende ein eigenes Konto ohne Administratorrechte und einen Kiosk-Modus. Gib unter [Erlaubte Bereiche je Benutzer](Einstellungen#22--erlaubte-bereiche-je-benutzer-user_access) nur die benötigten Bereiche frei, etwa **Anrufe, Video, Konferenz, Rundruf und Freunde** oder **Festnetz**. Das Kindertelefon ist für Notrufe ungeeignet.

### 5. Modales Pop-up mit `custom:bubble-card`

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
* **Gemeinsamer Posteingang:** Lieber alle Chats an einem Ort? Schalte unter *⚙️ Einstellungen → Gemeinsamer Posteingang* um. Aus den einzelnen Messenger-Reitern wird ein Reiter **Posteingang**, das Zeichen am Bild zeigt den Messenger. Deine Antwort geht immer über den Messenger des Chats. Die Wahl gilt für deinen Benutzer auf allen Geräten und erscheint ab zwei aktiven Messengern.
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
* **Freund einladen (`👤+`):** In einer Hauskonferenz einen Home-Assistant-Freund als Gast einladen.

### Chat-Schlüssel sichern und übertragen

Bei strikter Verschlüsselung brauchst du auf einem neuen Handy oder nach dem Löschen der Browserdaten den bisherigen Geräteschlüssel, um den Verlauf zu lesen. Ein Home-Assistant-Backup enthält keine Browserschlüssel. Erstelle die Schlüsseldatei selbst, solange du noch Zugriff auf das Gerät hast. Du brauchst dafür HTTPS und einen Browser mit Web Crypto.

1. Öffne auf dem bisherigen Gerät **Einstellungen → Datenschutz → Schlüssel sichern**. Gib zweimal ein starkes Passwort mit mindestens 12 Zeichen ein. Wähle **Datei speichern** und prüfe, ob die JSON-Datei in deinen Downloads liegt.
2. Melde dich auf dem neuen Gerät mit demselben Home-Assistant-Konto an. Öffne **Einstellungen → Datenschutz → Sicherung einlesen**, wähle die Datei und gib das Passwort ein. Bei einem Tippfehler kannst du es im selben Dialog erneut versuchen.
3. Öffne den Chat erneut. Die Karte liest mit den eingelesenen Schlüsseln den Verlauf, der in Home Assistant noch verfügbar ist. Für neue Nachrichten behält das neue Gerät seinen eigenen Schlüssel.

> **Bewahre Datei und Passwort getrennt auf.** Ein vergessenes Passwort lässt sich nicht zurücksetzen. Wer beides hat, kann auch spätere Nachrichten lesen, die für die gesicherten Schlüssel verschlüsselt wurden. Kopien lassen sich nicht widerrufen.

Die Datei enthält den aktuellen und alle zuvor eingelesenen Schlüssel für dieses Konto und diese Station. Sie enthält keine Nachrichten. Pro Gerät sind einschließlich des eigenen Schlüssels 20 Schlüssel möglich. Würde das Einlesen diese Grenze überschreiten, kommt kein Schlüssel hinzu. Erneutes Einlesen desselben Schlüssels belegt keinen weiteren Platz.

Jedes Konto hat im Browser einen eigenen Schlüssel. Nach dem Update übernimmt das erste Konto, das die Station nutzt, den bisher gemeinsamen Schlüssel. Andere Konten können damit weiter ihre eigenen älteren Nachrichten lesen, ihn aber nicht mitsichern. Nutzt auf gemeinsam verwendeten Geräten getrennte Browserprofile.

Gerät eine Sicherung in fremde Hände, kannst du den aktiven Schlüssel am ursprünglichen Gerät unter **Einstellungen → Datenschutz → Datenschutz & Transparenz → Lokale Gerätedaten (Browser) löschen** ersetzen. Dabei werden die ChatAssistant-Daten **aller Konten in diesem Browser** einschließlich der eingelesenen Schlüssel gelöscht. Prüfe deshalb zuerst deine Sicherungen. Bereits für den alten Schlüssel verschlüsselte Nachrichten bleiben mit diesem lesbar.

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
