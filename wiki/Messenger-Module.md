🏠 [Start](Home) · 🇬🇧 [English version](Messenger-Modules)

ChatAssistant bringt sieben Messenger als **eigene Reiter** in die Karte (**Telegram**, **WhatsApp**, **Signal**, **Matrix**, 🧪 **Discord**, 🧪 **Facebook**, 🧪 **PlayStation**) sowie klassische **Türklingel-Schnappschuss-Bridges**.

> [!NOTE]
> **Datenschutz & Berechtigungen:** Messenger-Reiter sind ausschließlich für **Administratoren** sichtbar (und lassen sich pro Karte mit `show_chats: false` ausblenden). Die Karte lädt Telegram- und WhatsApp-Chats live. Den Signal-Verlauf speichert ChatAssistant [lokal](#signal-einrichten). Schaltest du das lokale Archiv ein, speichert Home Assistant Nachrichten zusätzlich auf dem Datenträger. Es ist ab Werk aus.

---

<a name="die-fünf-messenger-module"></a>

## Messenger-Module

| Modul | Technik / Anbindung | Zusatz-Add-on nötig? | Besonderheiten |
| :--- | :--- | :--- | :--- |
| ✈️ **Telegram** | MTProto-API (Telethon), eigenes Konto | Nein | Login-Code (+ optional 2FA), Serversuche & Medienfilter |
| 🟢 **WhatsApp** | Gekoppeltes Gerät via WAHA (GOWS) | Ja (`addon/waha`) | QR-Code in der Karte; am besten Zweitnummer |
| 💬 **Signal** | `signal-cli-rest-api` (json-rpc) | Ja (`addon/signal`) | Neue Nummer registrieren oder mit Handy koppeln; lokaler Verlauf (max. 500/Chat) |
| 🟩 **Matrix** | Beliebiger Homeserver (`matrix.org` o. a.) | Nein | Passwort oder Access-Token; auch Bridges (nur unverschlüsselte Räume) |
| 🎮 **Discord** **🧪 Experimentell** | Eigener Discord-Bot | Nein | Server-Textkanäle & DMs; Message Content Intent nötig |
| 💬 **Facebook** 🧪 | Private Matrix-Brücke | Messenger-Brücke | Einzel- und Gruppenchats, Text und Bilder |
| 🕹️ **PlayStation** **🧪 Experimentell** | Inoffizieller Zugang über NPSSO | Nein | Bestehende Einzel- und Gruppenchats, Text und Bilder |

---

## Telegram einrichten

1. Melde dich auf [my.telegram.org](https://my.telegram.org) an → **API development tools** → App anlegen (Name beliebig). Notiere **API-ID** und **API-Hash**.
2. Öffne **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → 💬 Messenger → ✈️ Telegram**.
3. Modul aktivieren, **API-ID**, **API-Hash** und **Telefonnummer** (mit Ländervorwahl) eintragen.
4. Gib im folgenden Dialog den **Login-Code** ein (kommt als Nachricht von *Telegram* in die App) sowie ggf. dein **Telegram-Cloud-Passwort**.
5. Der Reiter **Telegram** erscheint in der Karte. Die Sitzung liegt geschützt in `.storage/chatassistant.telegram_session` und erscheint in Telegram unter *Einstellungen → Geräte* als *Home Assistant*.

Wenn Telegram beim Start von Home Assistant nicht erreichbar ist, versucht ChatAssistant es automatisch erneut. Der Abstand wächst von fünf Sekunden auf höchstens fünf Minuten. Bei einer abgelaufenen Sitzung fordert Home Assistant dich zur erneuten Anmeldung auf.

**Erweitert → Abmelden und Sitzung löschen** beendet die Sitzung bei Telegram und entfernt sie aus Home Assistant. Wenn Telegram die Abmeldung nicht bestätigt, bleibt die Sitzung für einen weiteren Versuch gespeichert. Du kannst sie auch in Telegram unter **Einstellungen → Geräte** beenden. Das Ausschalten des Moduls allein behält die Sitzung.

---

Gemeinsam gesendete Telegram-Fotos erscheinen im Chat als Album.

## WhatsApp einrichten

> [!WARNING]
> WAHA verbindet sich über einen inoffiziellen WhatsApp-Web-Client als gekoppeltes Gerät. Die Verbindung hängt von der Kompatibilität mit WhatsApp ab.

> [!CAUTION]
> **Risiko für dein WhatsApp-Konto:** Ein inoffizieller Client verstößt gegen die Nutzungsbedingungen von WhatsApp. WhatsApp kann das Konto deshalb sperren, oft zunächst zeitweise; gegen eine Sperre kannst du in der App Einspruch einlegen. Die Rufnummer selbst bleibt dabei nutzbar, nur der WhatsApp-Zugang ist betroffen. Bei normaler privater Nutzung ist das selten. Typische Auslöser sind Massenversand, viele Nachrichten an Unbekannte, Server im Rechenzentrum statt Heimanschluss und frisch aktivierte SIM-Karten.
>
> **Sicher testen:** Teste zuerst mit einer Zweitnummer, zum Beispiel einer Prepaid-SIM, die schon ein paar Tage normal genutzt wurde. Dein Handy bleibt immer das Hauptgerät. Unter *WhatsApp → Einstellungen → Verknüpfte Geräte* trennst du Home Assistant jederzeit wieder.

1. Füge in Home Assistant das App-Repository `https://github.com/nukleuz80/ha_chatassistant` hinzu ([direkt öffnen](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)) und installiere **WAHA WhatsApp (ChatAssistant)**.
2. Setze in den App-Optionen einen zufälligen `api_key` (mindestens 16 Zeichen) und starte die App. Port 3000 bleibt geschlossen.
3. Unter **ChatAssistant → Konfigurieren → 💬 Messenger → 🟢 WhatsApp**: Modul aktivieren, die vorgeschlagene Adresse prüfen und denselben API-Key eintragen. Maßgeblich ist der Hostname auf der Infoseite der App: lokal abgelegt `http://local-waha:3000`, aus einem Repository installiert beginnt er mit dessen Kennung, z. B. `http://1a2b3c4d-waha:3000`. Unter HA OS schlägt ChatAssistant die installierte App selbst vor.
4. Im Reiter **WhatsApp** erscheint ein **QR-Code** – am Handy unter *WhatsApp → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen* scannen.

### WAHA-Engines (Empfehlung)

Die App `addon/waha` nutzt standardmäßig die **GOWS**-Engine (`WHATSAPP_DEFAULT_ENGINE=GOWS`, ohne Chromium). Für Home Assistant (1–2 Sessions, oft auf Raspberry Pi / ARM64) ist **GOWS** empfohlen: geringer Ressourcenbedarf (~200 MB RAM, ~0,1 CPU statt ~400+ MB mit Chromium) bei voller Unterstützung aller ChatAssistant-Kernfunktionen. **WEBJS** (mit Chromium) lohnt sich nur als Ausweich-Engine auf x86_64-Systemen bei vorübergehenden Protokolländerungen, **NOWEB** als browserloser Node.js-Fallback. Verwende nach Möglichkeit eine Zweitnummer; Details zur Engine-Matrix und zum Testplan stehen in [`docs/MESSENGER_FEATURES.md`](https://github.com/nukleuz80/ha_chatassistant/blob/main/docs/MESSENGER_FEATURES.md#waha-engines-empfehlung).

---

## Signal einrichten

Die Signal-App nutzt den Open-Source-Client `signal-cli`.

1. Installiere über dasselbe App-Repository (`https://github.com/nukleuz80/ha_chatassistant`) die App **Signal (ChatAssistant)** und starte sie (keine Optionen nötig, Port 8080 bleibt geschlossen).
2. Unter **ChatAssistant → Konfigurieren → 💬 Messenger → 💬 Signal**: Modul aktivieren, Adresse prüfen (lokal abgelegt `http://local-signal:8080`, aus einem Repository z. B. `http://1a2b3c4d-signal:8080`; unter HA OS wird die installierte App vorgeschlagen), Aktion wählen:
   * **Neue Nummer registrieren (SMS oder Anruf):** Nummer mit Ländervorwahl eingeben, Captcha auf [signalcaptchas.org](https://signalcaptchas.org/registration/generate.html) lösen, `signalcaptcha://…`-Link von *Open Signal* kopieren/einfügen, Bestätigungscode eingeben, Profilnamen und empfohlene **Signal-PIN** (4–20 Zeichen) setzen. Klappt der Name oder die PIN nicht, fragt ein eigener Schritt noch einmal danach. Was du leer lässt, wird übersprungen.
   * **Mit Handy koppeln:** Im Reiter **Signal** erscheint ein QR-Code – am Handy unter *Signal → Einstellungen → Gekoppelte Geräte → ➕* scannen.
3. Über **✏️** in der Chatliste startest du neue Chats mit jeder Signal-Nummer.

**Mehrere Konten in der Signal-App.** ChatAssistant nutzt genau eines davon:

* Hat die App nur ein Konto, wird es verwendet und dauerhaft gemerkt. Kommt später ein zweites dazu, ändert sich nichts.
* Hat die App mehrere Konten und es ist noch keines gemerkt, öffnet ChatAssistant keines. Der Reiter und Home Assistant weisen darauf hin. Wähle das Konto über den Hinweis oder unter **ChatAssistant → Konfigurieren → 💬 Messenger → 💬 Signal** bei **Telefonnummer** aus. Lass das Feld leer und speichere, dann erscheint die Auswahl.
* Verschwindet das gemerkte Konto aus der App, wechselt ChatAssistant nicht auf ein anderes. Du wirst gebeten, das Konto neu zu verbinden oder ein anderes auszuwählen.

> [!CAUTION]
> **Deine eigene Nummer nicht registrieren:** Signal erlaubt pro Nummer nur ein Hauptgerät. Registrierst du eine Nummer, die schon in der Signal-App auf deinem Handy läuft, wird das Handy abgemeldet. Für deine eigene Nummer wählst du deshalb immer **Mit Handy koppeln**. Home Assistant ist dann ein gekoppeltes Gerät wie Signal Desktop, dein Handy bleibt das Hauptgerät. Unter *Signal → Einstellungen → Gekoppelte Geräte* trennst du es jederzeit wieder. **Neue Nummer registrieren** ist nur für eine eigene Nummer von Home Assistant gedacht, zum Beispiel eine Zweitnummer.

> [!NOTE]
> Signal speichert keinen Verlauf auf dem Server. ChatAssistant speichert Chats ab der Einrichtung lokal in `.storage/chatassistant.signal_history` (max. **500 Nachrichten** pro Chat, max. **300 Chats**). Selbstlöschende Nachrichten werden ebenfalls entfernt; Einmal-Ansicht-Medien bleiben auf dem Handy.

---

## Matrix einrichten

Matrix ist mit unverschlüsselten Räumen getestet.

1. Öffne **ChatAssistant → Konfigurieren → 💬 Messenger → 🟩 Matrix** und schalte das Modul ein.
2. Trage **Homeserver** (z. B. `matrix.org`) und **Matrix-ID** (`@name:matrix.org`) ein. Bei vollständiger Matrix-ID wird der Homeserver automatisch erkannt.
3. Melde dich mit **Passwort** an (wird nicht gespeichert) oder – bei SSO-Servern – mit einem **Zugangstoken** (in Element unter *Einstellungen → Hilfe & Info → Zugriffstoken*). Das Token liegt in `.storage/chatassistant.matrix_session`.
4. Einladungen stehen oben in der Chatliste und werden beim Öffnen angenommen. Über **✏️** startest du neue Direktchats.

Wenn du das Konto oder den Homeserver wechselst, melde dich erneut an. Beim Abmelden oder Ersetzen einer Sitzung entfernt ChatAssistant importierte Tokens und ältere Tokens unbekannter Herkunft nur lokal. Bei einer Anmeldung per Passwort erstellt ChatAssistant eine eigene Sitzung und meldet sie beim Server ab.

> [!NOTE]
> **Verschlüsselte Räume (E2EE)** tragen ein Schloss. Lies und sende Nachrichten dort mit deinem Matrix-Client. Der Homeserver kann die Verschlüsselung auch für neue Direktchats und Gruppen einschalten. Nach einem Beitritt oder dem Erstellen eines Raums kannst du erst senden, wenn Matrix den Raumzustand bestätigt hat und der Raum unverschlüsselt ist. Das gilt auch für Bridge-Räume.

---

## Discord einrichten

Discord läuft über einen **eigenen Bot** (Discord verbietet die Automatisierung von Benutzerkonten).

1. Im [Discord Developer Portal](https://discord.com/developers/applications) eine **Application** anlegen → **Bot** → **Reset Token** und Token kopieren.
2. Aktiviere unter **Bot → Privileged Gateway Intents** den Schalter **Message Content Intent** und speichere die Änderung. Ohne diese Freigabe lehnt Discord die Verbindung ab.
3. Unter **OAuth2 → URL Generator**: Scope `bot`, Rechte *View Channels*, *Send Messages*, *Read Message History*, *Attach Files*, *Add Reactions*. Bot über den Link auf deinen Server einladen.
4. Unter **ChatAssistant → Konfigurieren → 💬 Messenger → 🎮 Discord**: Modul einschalten und Bot-Token speichern (liegt in `.storage/chatassistant.discord_session`).

* Kanäle erscheinen als `#kanal · Server`. Über **✏️** öffnest du eine Direktnachricht anhand der Discord-Benutzer-ID (Entwicklermodus in Discord → Rechtsklick → *ID kopieren*). ChatAssistant speichert für jeden Bot die bekannten Direktchats mit Kanal-ID, Nutzer-ID, Anzeigename und letzter Nachrichten-ID lokal, damit sie nach einem Neustart wieder erscheinen.
* Texte über **2000 Zeichen** werden aufgeteilt; Dateien bis **10 MB** gesendet. `@everyone` und Rollen-Pings sind blockiert. Discord führt für Bots keinen Lesestatus; die Suche scannt die letzten 1.000 Nachrichten. Der Bot sendet Sprachaufnahmen als Audioanhang.

---

## Facebook Messenger einrichten

**Inoffiziell und ab Werk aus.** Meta kann das Konto sperren oder einschränken.
Für den ersten Test ist ein Zweitkonto am sichersten. Zwei-Faktor-Anmeldung senkt das Risiko.

1. Installiere und starte die App **Messenger-Brücke (ChatAssistant)** in Home Assistant. Sie benötigt Supervisor und keine Portfreigabe. Verwende nur ein vertrauenswürdiges App-Netz. Dein Matrix-Konto bleibt getrennt.
2. Melde dich mit deinem eigenen Konto im Browser auf Facebook an. Öffne in den Entwicklerwerkzeugen unter **Anwendung** (Firefox **Web-Speicher**) die Cookies für Facebook. Kopiere einzeln nur die Werte von **c_user**, **xs** und **datr**. Sie ermöglichen Zugriff auf deine Sitzung. Gib sie nie weiter und lösche danach die Zwischenablage.
3. Aktiviere **ChatAssistant → Konfigurieren → Messenger → Facebook** und füge die drei Werte ein. Kein Facebook-Passwort eingeben. Die lokale Brücke speichert die Anmeldung und den Verlauf. Schütze deine Backups.
4. Bei einer Sicherheitsprüfung öffne Facebook und bestätige die Anmeldung. Bei abgelaufener Sitzung nutze die Reparatur in Home Assistant mit frischen Werten. Ist die App nicht erreichbar, prüfe zuerst, ob sie läuft.

Im Reiter **Facebook** siehst du die Verbindung, vorhandene Einzel- und Gruppenchats und die Zahl ungelesener Nachrichten. Öffne einen Chat und tippe deine Antwort ein. Über **+ → Fotos** kannst du ein Bild mit optionaler Bildunterschrift senden. Auf dem Handy steht auch **Kamera** zur Verfügung. Ältere verschlüsselte Nachrichten können fehlen. Anrufe, Stories und Reels werden nicht unterstützt.

**Ausschalten und Abmelden** sind getrennt. Beim Ausschalten bleibt die Brücke angemeldet. Lass beim erneuten Einschalten alle drei Felder leer, um die gespeicherte Sitzung zu verwenden. Zum Abmelden wähle bei laufender App **Von der Brücke abmelden und Facebook ausschalten**. Lokale Nachrichten und Bilder bleiben in den App-Daten. Lösche diese vor einem Kontowechsel durch Deinstallation mit Datenlöschung. Ein separat aktiviertes ChatAssistant-Archiv bleibt davon unberührt.

## PlayStation einrichten

> [!WARNING]
> Sony kann diesen inoffiziellen Zugang sperren oder dein Konto einschränken. Wir empfehlen ein separates Konto. Das Modul ist ab Werk aus und wurde bisher nur mit simulierten Antworten getestet.

1. Melde dich im Browser mit deinem eigenen PlayStation-Konto an. Öffne im selben Browser die [NPSSO-Seite von Sony](https://ca.account.sony.com/api/v1/ssocookie). Kopiere nur den Wert von `npsso` ohne Anführungszeichen. Behandle ihn wie ein Passwort und teile ihn mit niemandem.
2. Öffne **ChatAssistant → Konfigurieren → Messenger → PlayStation**. Aktiviere den Chat und füge das NPSSO-Token ein. Gib in ChatAssistant niemals dein PlayStation-Passwort ein.
3. Öffne in der Karte einen vorhandenen Chat. Schreibe Text oder sende ein JPEG oder PNG bis 1 MiB. Sende die Bildunterschrift separat. Reaktionen, Zitate, Bearbeiten, Löschen und Sprachpartys sind nicht verfügbar. Lesemarkierungen bleiben lokal.

ChatAssistant fragt die letzten 200 Chats alle drei Minuten ab. Einen sichtbaren Chat prüft die Karte etwa alle 20 Sekunden. Bei Serverfehlern oder zu vielen Anfragen wartet das Modul länger. Ist der Versand unklar, prüfe erst den Verlauf, bevor du erneut sendest.

ChatAssistant tauscht das NPSSO-Token gegen eine Sitzung ein. Nur die Konto-ID und die Sitzungsdaten liegen im privaten Speicher `.storage/chatassistant.playstation_session`. Bei abgelehnter Anmeldung stoppt das Modul. Öffne die Reparatur in Home Assistant und verwende ein frisches NPSSO-Token desselben Kontos. Ausschalten behält die Sitzung. **Gespeicherte Anmeldung löschen und Chat deaktivieren** entfernt sie lokal.

---

## Chat-Funktionen in allen Messengern

* **➕ Anhänge:** Tippe auf das Plus neben dem Textfeld. Dort findest du alles, was der Dienst kann, zum Beispiel Fotos, Datei, Standort, Kontakt und Umfrage. Am Handy öffnet der Kameraknopf direkt die Kamera. Auf schmalen Bildschirmen stehen auch **Später senden** und **Übersetzen** im Plus-Menü, sobald du Text eingegeben hast.
* **📎 Dateianhänge:** Fotos, Videos oder Dateien bis **15 MB** (Discord **10 MB**) auswählen oder Bilder direkt per **Strg+V** einfügen (Eingabetext wird Bildunterschrift). Ausführbare Dateien werden aus Sicherheitsgründen nur als Download angeboten.
* **🎤 Sprachnachrichten:** Bei leerem Eingabefeld wird der Senden-Knopf zum Mikrofon. Aufnahme starten, mit **➤** senden oder **🗑️** verwerfen (max. **5 Minuten**, erfordert HTTPS/Companion-App). `ffmpeg` wandelt passend in Opus (Telegram/WhatsApp) bzw. AAC (Signal) um. Mit **⋯ → Transkript anzeigen** lässt sich die Abschrift in der Blase einblenden. Die automatische Transkription eingehender Nachrichten bleibt optional.
* **Nachrichtenmenü** – Tippe auf **⋯** neben der Nachricht, halte die Blase gedrückt oder klicke mit der rechten Maustaste. Je nach Nachricht kannst du antworten, vorlesen, weiterleiten, mehrere Nachrichten auswählen oder löschen. Mit **Umschalt+F10** öffnest du das Menü, mit den Pfeiltasten wählst du eine Aktion und mit **Esc** schließt du es. Ein Doppelklick antwortet direkt.
* **⋯ → Kopieren** kopiert den vollständigen Text mit allen Zeilenumbrüchen. Bei Sprachnachrichten wird das vorhandene Transkript auch im eingeklappten Zustand kopiert, bei Medien die Beschriftung oder der Link. Nach erfolgreichem Kopieren erscheint kurz **Kopiert**.
* **🖼️ Medien, Dokumente & Links:** Der Bilder-Knopf im Chat-Kopf öffnet eine Monatsübersicht mit Vollbild-Viewer (Wischen, Pfeiltasten, Download, *„Im Chat zeigen“*).
* **⏰ Geplante Nachrichten:** Text tippen, auf das **Uhr-Symbol** neben Senden klicken und Schnellwahl (*In 1 Std.*, *Heute 18:00*, *Morgen 07:00* …) oder beliebigen Zeitpunkt wählen. Eine Leiste über dem Eingabefeld erlaubt *Jetzt senden* und *Löschen*.
  * Übersteht Home-Assistant-Neustarts (`.storage/chatassistant.scheduled`).
  * War HA zur Sendezeit aus, wird bis zu **12 Stunden** später nachgeholt (danach Status *„Nicht gesendet“*).
  * Bei Verbindungsfehler versucht HA es **10 Minuten** lang jede Minute erneut und informiert danach per Benachrichtigung.
  * Bricht die Verbindung mitten im Senden ab, steht dort *„Unklar, ob angekommen“*. Sieh dann am besten im Chat nach. HA sendet nicht von selbst noch einmal, *Jetzt senden* fragt vorher nach.
* **🔍 Suche:** Im Chat-Kopf; Telegram durchsucht den gesamten Serververlauf, Matrix durchsucht unverschlüsselte Räume auf dem Server. WhatsApp und Discord durchsuchen bis zu 1.000 aktuelle Nachrichten, Signal den lokalen Verlauf.

---

## Entwürfe, Filter, Emojis, Erwähnungen und Standorte

Über **Alle Messenger durchsuchen** suchst du über Chatgrenzen hinweg. **Chats durchsuchen** filtert dagegen die Chatliste. In Signal findest du unter **Neuer Chat** die Signal-Kontakte des gekoppelten Handys.

- **Entwürfe.** Ungesendeter Text bleibt pro Chat im aktuellen Browser und ist in der Liste als **Entwurf** erkennbar. Beim erneuten Öffnen steht er wieder im Eingabefeld. Beim Öffnen zeigt die Karte Entwürfe der letzten 30 Tage für den angemeldeten Benutzer. Beim nächsten Speichern werden ältere Entwürfe aus dem Browser-Speicher entfernt. Gespeichert wird der Text. Verbindest du den Messenger mit einem anderen Konto, schließt die Karte den offenen Chat und verwirft seinen Entwurf. So geht nichts über das falsche Konto raus. Bricht nur die Verbindung ab, bleibt beides stehen.
- **Profilbilder in WhatsApp.** Chatliste und Chatkopf zeigen die Bilder von Personen und Gruppen. Nach einem Neustart erscheinen sie nach und nach. Hat jemand kein Bild oder zeigt es dir nicht, siehst du die Initialen. Ein geändertes Bild kann bis zu einem Tag später erscheinen.
- **Chatfilter.** Wähle **Alle**, **Ungelesen**, **Gruppen** oder **Angeheftet**. Mit der Namenssuche kannst du die Auswahl weiter eingrenzen. Unter **Angeheftet** erscheinen die angehefteten Chats aus Telegram und WhatsApp, sofern der Dienst diesen Status liefert.
- **Chats archivieren.** Tippe im Chat auf den Namen und wähle **Archivieren**. Der Chat verschwindet aus der Liste und steht darüber unter **Archiviert**, auch wenn neue Nachrichten kommen. Die Zahl an dieser Zeile zeigt ungelesene Nachrichten, im Gesamtzähler fehlen sie. Benachrichtigungen kommen weiter, dafür gibt es **Chat stummschalten**. Mit **Aus Archiv holen** kommt der Chat zurück. Das gilt für dein Home-Assistant-Benutzerkonto auf allen Geräten, aber nur in ChatAssistant: Am Handy ändert sich nichts. Das **Nachrichtenarchiv** ist etwas anderes, es speichert Nachrichten.
- **Emojis.** Öffne den Smiley neben dem Eingabefeld und wähle eine Kategorie oder die zuletzt verwendeten Emojis. Beim Antippen erscheint das Emoji an der Schreibmarke.
- **Erwähnungen.** Tippe in einem unterstützten Gruppenchat `@` am Anfang oder nach einem Leerzeichen und danach einen Teil des Namens. Wähle einen Vorschlag per Tipp oder mit den Pfeiltasten und Enter oder Tab aus. Welche Personen erscheinen, hängt von den Teilnehmerdaten des verbundenen Kontos ab. Die Karte hebt erwähnte Namen und Nachrichten hervor, in denen du erwähnt wirst. In der Chatliste erscheint ein `@` am Chat.
- **Standort.** Empfangene Standorte erscheinen als kleine Karte mit Koordinaten und, falls vorhanden, Name, Home-Assistant-Zone oder Adresse. Ein Tipp darauf öffnet OpenStreetMap in einem neuen Tab. Um als Administrator einen Standort in Telegram, WhatsApp oder einem unverschlüsselten Matrix-Chat zu senden, tippe auf das Plus. Wähle **Standort**, bestätige und erlaube dem Browser die Standortabfrage, oder wähle eine Home-Assistant-Zone. Gesendet wird eine einzelne Position.

## Messenger-Nachrichten in der Push beantworten

Schreibt dir jemand über Telegram, WhatsApp, Signal, Matrix oder Discord, meldet sich dein Handy über die Home-Assistant-App. Du antwortest direkt in der Meldung. Dein Gegenüber bekommt eine normale Nachricht im selben Messenger.

Wähle dein Handy unter *Konfigurieren → 🔔 Benachrichtigungen & Ansagen → 📱 Push aufs Handy → Handys für Messenger-Nachrichten*. Unter **Nachrichten aus** lässt du die Messenger weg, deren App du schon auf dem Handy hast. Sonst meldet sich jede Nachricht doppelt.

* **Antworten:** Auf dem iPhone die Meldung gedrückt halten, unter Android auf **Antworten …** tippen. Der Chat gilt danach als gelesen.
* **Symbol:** Jeder Messenger (Telegram, WhatsApp, Signal, Matrix, Discord, Facebook, PlayStation) zeigt ein eigenes Symbol in seiner Farbe (`icon_url`). Bei anonymisierten Benachrichtigungen wird kein Messenger-Symbol mitgesendet, damit der Sperrbildschirm nichts verrät.
* **Öffnen:** Ein Tipp auf die Meldung öffnet den Chat in ChatAssistant.
* **Still:** Stummgeschaltete und archivierte Chats melden sich nicht. Ist dein Gerät auf **Lautlos** gestellt, kommt die Meldung ohne Ton.
* **Weg:** Sobald du den Chat liest oder anderswo antwortest, verschwindet die Meldung.
* **Nicht gesendet:** War der Messenger gerade getrennt oder wurde Home Assistant inzwischen neu gestartet, bekommst du dazu eine Meldung.

## Nachrichtenaktionen

Halte eine Nachricht gedrückt oder öffne das Menü per Rechtsklick bzw. **Umschalt+F10**. Welche Aktionen erscheinen, hängt von Dienst, Chat und Nachricht ab. Tippe auf die Reaktion unter einer Nachricht, um Details zu sehen, soweit der Dienst sie liefert.

- **Andere Emojis.** In WhatsApp, Signal, Matrix und Discord öffnet das Plus neben den Reaktionen eine größere Auswahl. Fehlt dein Emoji, gib es über die Tastatur ins Suchfeld ein. Telegram erlaubt nur bestimmte Emojis, deshalb fehlt das Plus dort.
- **Info.** Zeigt, wann eine Nachricht gesendet, empfangen oder bearbeitet wurde und ob eine eigene Nachricht als gelesen gemeldet ist. **Noch nicht gemeldet** heißt nicht, dass sie ungelesen ist: Die andere Person kann Lesebestätigungen ausgeschaltet haben.
- **Weiterleiten.** Neben Fotos und Links gibt es dafür einen eigenen Knopf.
- **Lange Nachrichten** sind eingeklappt. **Mehr lesen** zeigt den ganzen Text.

Tippe auf den Chatnamen, um die **Chat-Info** zu öffnen. Je nach Rechten kannst du dort Mitglieder und Gruppenbeschreibung bearbeiten. **Neue Gruppe** findest du in der Chatliste. Über das Plus neben dem Textfeld kannst du Kontakte aus dem Telefonbuch teilen, Sticker oder GIFs senden und Umfragen erstellen. Zum Abstimmen tippst du im Chat auf eine Antwort.

**Mehrfachauswahl.** Öffne als Home-Assistant-Admin das Nachrichtenmenü und tippe auf **Nachrichten auswählen**. Tippe auf weitere Nachrichten oder nutze die Leertaste auf einer fokussierten Nachricht. Bis zu 50 Nachrichten pro Chat sind möglich. Mit **Abbrechen** oder **Esc** beendest du die Auswahl.

- **Weiterleiten** zeigt nur Ziele, die für die gesamte Auswahl infrage kommen. Prüfe Ziel und Versandart vor der Bestätigung. Die Reihenfolge im Chat bleibt erhalten.
- **Für alle löschen** ist nur verfügbar, wenn du jede ausgewählte Nachricht noch löschen darfst. Bestätige die Rückfrage.

Die Karte zeigt an, wie viele Nachrichten gelöscht oder weitergeleitet wurden. Bei Teilerfolg bleiben nur die Nachrichten ausgewählt, bei denen die Aktion fehlgeschlagen ist.

**Mitglieds-Tags.** Öffne über den Chatnamen die **Chat-Info → Mitglieder**. Wenn du als Home-Assistant-Admin die Gruppe verwalten darfst und der Dienst Tags unterstützt, wähle **Mitglieds-Tag bearbeiten**. Gib bis zu 32 Zeichen ein und tippe auf **Speichern**. Zum Entfernen speichere das leere Feld. Bei Telegram sind diese Titel Admins in Supergruppen und Kanälen vorbehalten. In WhatsApp setzt jedes Mitglied nur seinen eigenen Tag (2 bis 30 Zeichen), dafür brauchst du keine Adminrechte in der Gruppe.

**Selbstlöschende Nachrichten.** Tippe in der **Chat-Info** auf **Ablaufzeit** und wähle 24 Stunden, 7 oder 90 Tage. Die Zeit gilt für neue Nachrichten und für alle im Chat. Bei Signal lässt sie sich nur in der Signal-App ausschalten.

**Einmal ansehen.** Tippe auf das Plus und wähle **Einmal ansehen**. Hast du schon ein Foto ausgewählt, tippe vor dem Senden auf **Einmal ansehen** neben dem Dateinamen. Empfangene Einmal-Fotos öffnest du am Handy, die Karte zeigt nur einen Hinweis.

**Einmal-Text.** Als Administrator kannst du im verbundenen Chat über **Plus → Einmal-Text** bis zu 500 Zeichen senden. Du wählst die Funktion für jede Nachricht einzeln. Sie ändert den normalen Versand und die Ablaufzeit des Chats nicht. Der Menüpunkt erscheint nur in unterstützten Chats.

* **Bild zum einmaligen Ansehen.** Bei Signal ab Gateway 0.94 und in Telegram-Einzelchats erstellt die Karte auf deinem Gerät ein Bild in Festbreitenschrift. Nach dem Umbruch sind höchstens 30 Zeilen möglich. Der Empfänger kann das Bild abfotografieren.
* **Normale Nachricht mit Löschfrist.** Bei WhatsApp, Matrix, Discord und in Telegram-Gruppen wählst du 1, 5, 15 oder 60 Minuten. Bis zur Löschung kann der Empfänger den Text kopieren. Auch Mitteilungen können ihn enthalten. WhatsApp, Telegram und Discord verwenden einen Codeblock, damit Sternchen und Unterstriche erhalten bleiben. Das Backtick-Zeichen ist dort nicht möglich.

ChatAssistant lässt bestätigte Einmal-Texte im Archiv und in der Familiengruppe aus und sperrt die Weiterleitung. Das gilt auch nach einem endgültigen Löschfehler. In Matrix-Räumen ohne Berechtigung zum Löschen eigener Nachrichten lehnt ChatAssistant den Versand ab. Für die Löschung speichert es nur [Verwaltungsdaten](Entitäten-und-Speicher), keinen Text. Bestätigte Löschaufträge bleiben nach einem Neustart erhalten. Fehlt die Bestätigung, prüfe den Chat und lösche die Nachricht bei Bedarf selbst. Im laufenden Betrieb berücksichtigt ChatAssistant eine verspätete Bestätigung bis zu zehn Minuten lang. Bei einem Löschfehler versucht es die Löschung jede Minute erneut. Nach zehn Fehlversuchen mit Verbindung oder einem Tag ohne Erfolg zeigt Home Assistant einen Hinweis an.

**Status und Stories.** Der Kreis-Knopf über der Chatliste zeigt die Status der letzten 24 Stunden, ohne eine Lesebestätigung zu senden. Über **Neuer Status** veröffentlichst du ein Foto, bei WhatsApp auch reinen Text. Deine Kontakte beim gewählten Dienst können ihn sehen. Eigene Status löschst du über den Papierkorb. Kanäle, denen du in der App folgst, stehen in der Chatliste unter **Kanäle**.

**Anrufe.** Klingelt ein Messenger-Anruf, erscheint er über der Chatliste und als Meldung, sofern du Nachrichten auf allen Seiten eingeschaltet hast. Bei WhatsApp und Telegram kannst du ihn dort ablehnen. Annehmen geht nur am Handy, weil keiner der Dienste das Gespräch an Home Assistant weitergibt. Für Automationen gibt es das Ereignis [`chatassistant_messenger_call`](Dienste-und-Ereignisse#chatassistant_messenger_call).

| Modul | Ablaufzeit | Einmal ansehen | Status | Anrufe |
| --- | --- | --- | --- | --- |
| Telegram | Setzen und ausschalten | Fotos und Videos in Direktchats | Ansehen, Foto, Löschen | Anzeigen, ablehnen |
| WhatsApp | Nur am Handy | Nur am Handy | Ansehen, Text, Foto, Löschen | Anzeigen, ablehnen |
| Signal | Setzen ab Gateway 0.90 | Fotos und Videos ab Gateway 0.94 | Nicht unterstützt | Anzeigen |
| Matrix, Discord, PlayStation | Nicht unterstützt | Nicht unterstützt | Nicht unterstützt | Nicht unterstützt |

| Modul | Reaktionen | Eigene Nachricht bearbeiten / für alle löschen | Weiterleiten | Gruppenverwaltung | Umfragen |
| --- | --- | --- | --- | --- | --- |
| Telegram | Ja | Wenn Telegram es zulässt | Nativ in Telegram, sonst als Kopie | Name, Beschreibung, Bild, Mitglieder, Adminrechte, Verlassen | Erstellen & abstimmen |
| WhatsApp | Ja | Bearbeiten bis 15 Minuten. Löschen bis zwei Tage. | Nativ in WhatsApp, sonst als Kopie | Name, Beschreibung, Bild, Mitglieder, Adminrechte, Verlassen | Erstellen & abstimmen |
| Signal | Ja | Wenn das Gateway die Aktion unterstützt. Bis zu 24 Stunden, höchstens zehn Änderungen. | Als Kopie | Nicht unterstützt | Nicht unterstützt |
| Matrix | In unverschlüsselten Räumen | In unverschlüsselten Räumen nach Raumrechten | Als Kopie | In unverschlüsselten Räumen (Name, Thema, Bild, Einladen/Kicken, Moderator-Level, Verlassen) | In unverschlüsselten Räumen (`m.poll`) |
| Discord | Mit Bot-Rechten | Eigene Bot-Nachrichten | Nativ in Discord, sonst als Kopie | Nicht unterstützt | Erstellen & anzeigen (Bots dürfen nicht abstimmen) |
| PlayStation | Nicht unterstützt | Nicht unterstützt | Nicht unterstützt | Nicht unterstützt | Nicht unterstützt |

Beim Weiterleiten als Kopie wird eine neue Nachricht im ausgewählten Chat gesendet, gegebenenfalls auch an einen anderen Dienst. Die Zielauswahl zeigt den Modus an. Die Kopie braucht Zugriff auf den Text oder die Datei. Überprüfe vor dem Bestätigen den Empfänger. Importierte, gelöschte oder nur im Archiv verfügbare Nachrichten können von Aktionen ausgeschlossen sein.

Unter **Datenschutz & Speicherdauer** kannst du Lesebestätigungen, Tippstatus und das lokale Nachrichtenarchiv einzeln einschalten. WhatsApp-Präsenz hat zusätzlich einen Schalter in den WhatsApp-Optionen. Über **Nachrichtenarchiv** in der Chatliste durchsuchst du gespeicherte Nachrichten oder importierst WhatsApp-Exporte ohne Medien als TXT oder ZIP. Aktiviere das Archiv in den Datenschutzoptionen, damit künftig Nachrichtenkopien gespeichert werden. Das Archiv ist ab Werk aus und kann in den Datenschutzoptionen geleert werden.

Tippe auf einen Archivtreffer, um ihn mit bis zu 20 Nachrichten davor und 20 danach aus demselben Chat zu lesen. Einmalansichten werden nicht archiviert. Abgelaufene Nachrichten verschwinden aus dem Archiv.

### Markierte Nachrichten

Du setzt im Nachrichtenmenü mit **Markieren** einen Stern. Mit **Markierung entfernen** nimmst du ihn zurück. Wähle **Markiert** über der Chatliste, um deine markierten Nachrichten für diesen Messenger zu sehen. Wenn die Nachricht geladen ist, springt ein Tipp auf den Eintrag dorthin. Ist das Original nicht verfügbar, zeigt die Karte die gespeicherte Vorschau.

Sternmarkierungen gehören zu deinem Home-Assistant-Benutzer und folgen der eingestellten Aufbewahrungsdauer des Nachrichtenarchivs. Die [Speicherreferenz](Entitäten-und-Speicher) nennt die Grenzen.

## Familiengruppe (experimentell)

Eine Brücke verbindet zwei bis acht Chats aus verschiedenen Messengern. So kann Oma bei Signal bleiben und trotzdem mit der WhatsApp-Gruppe schreiben. Nachrichten erscheinen in den anderen Chats als „Name: Text“.

1. Richte die beteiligten Messenger ein.
2. Wähle als Administrator in der Karte **Brücke anlegen**, vergib einen Namen und wähle die Chats aus.
3. Jeder Chat bekommt eine Einladung und antwortet mit **JA** oder **NEIN**. Die Einladung gilt sieben Tage.

Vor der Zustimmung wird nichts weitergeleitet. Mit **STOPP** steigt ein Chat jederzeit aus. Die Brücke hat in der Karte einen eigenen Reiter, dort schreibst du an alle.

Selbstlöschende und einmalig sichtbare Nachrichten bleiben im ursprünglichen Chat. Pro Brücke leitet ChatAssistant höchstens 20 Nachrichten pro Minute weiter. Beachte, dass die Texte bei allen beteiligten Diensten landen, auch wenn ein Chat verschlüsselt ist.

## Live-Übersetzung (experimentell)

ChatAssistant kann fremdsprachige Nachrichten in deine Haussprache übersetzen und unter dem Original anzeigen.

1. Öffne **Konfigurieren → 🤖 KI & Mitschrift → 📝 Transkription**.
2. Wähle eine **KI-Aufgabe für Übersetzungen** und trage die **Haussprache** ein, zum Beispiel `de`.
3. **Fremdsprachige Nachrichten automatisch übersetzen** ist ab Werk an. Schaltest du es aus, übersetzt du einzelne Nachrichten über das Nachrichtenmenü.

Deine Antwort kannst du vor dem Senden in die Sprache des Chats übersetzen lassen. In der Chat-Info schaltest du die Automatik für einzelne Chats aus. In Anrufen erscheint die Übersetzung unter den Untertiteln, sobald alle dem Mitschreiben zugestimmt haben. Bei einer Cloud-KI gehen die Texte an deren Anbieter.

## Kinder-Messenger

Dein Kind bekommt in der Karte nur Telegram und nur die Kontakte, die du freigibst. Es sieht und schreibt reinen Text, ohne Medien, Links oder Weiterleitungen.

1. Lege in Home Assistant einen Benutzer ohne Administratorrechte für dein Kind an.
2. Richte Telegram am besten mit einem eigenen Konto für das Kind ein. Das Kind schreibt unter dem hier angemeldeten Konto.
3. Wähle unter **Konfigurieren → 💬 Messenger → 🧒 Kinder-Messenger** den Benutzer und die Kontakte.

Freigaben wirken sofort, auch bei geöffneter Karte. Pro Kontakt sind 20 Nachrichten in 10 Minuten und 200 in 24 Stunden erlaubt. Beide Grenzen kannst du ändern, 0 schaltet sie aus. Wird eine Grenze erreicht, erscheint in Home Assistant ein Hinweis ohne Nachrichtentext. Wählst du unter **Eltern-Handys (optional)** eigene Handys, geht der Hinweis nur dorthin, höchstens einmal je Kontakt und Zeitraum. Administratoren sehen alle Unterhaltungen des Kontos.

Wie viele Nachrichten dein Kind noch nicht gelesen hat, steht an den Chats und in der Seitenleiste. Gezählt wird nur für dein Kind, solange Home Assistant läuft. Telegram und die Absender erfahren nicht, wann dein Kind liest.

## Messenger per Sprache (experimentell)

Mit Assist kannst du Nachrichten senden und dir vorlesen lassen, in allen verbundenen Messengern.

- „Schick eine Nachricht an Anna auf WhatsApp: Bin gleich da“
- „Was hat Anna geschrieben?“
- „Lies meine neuen Nachrichten vor“
- „Antworte: Ok“

Schalte die Funktion unter **Konfigurieren → 🔔 Benachrichtigungen & Ansagen → 🔊 Vorlesen → Messenger per Sprache (Assist)** ein. Ab Werk liest Assist die Nachricht vor dem Senden vor und wartet auf „senden“ oder „nicht senden“. Das schaltest du mit **Vor dem Senden nachfragen** ab.

> ⚠️ Danach kann jeder, der mit einem Assist-Gerät im Raum spricht, Nachrichten hören und senden. Getippte Befehle sind Administratoren vorbehalten.

## Lokale Linkvorschau

**Lokale Linkvorschau abrufen** ist unter **Konfigurieren → 🔒 Datenschutz & Statistik → Datenschutz & Speicherdauer** ab Werk an. Die Karte zeigt beim Schreiben unter dem Eingabefeld eine Vorschau zur ersten Webadresse. Mit **✕** blendest du sie im Entwurf aus.

Beim Lesen lädt die Karte die Vorschau, sobald die Nachricht sichtbar wird. Tippe auf die Vorschau, um die Seite in einem neuen Tab zu öffnen. Home Assistant holt Titel, Seitenname, Beschreibung und Bild, soweit verfügbar, direkt von der öffentlichen Seite. Interne Adressen werden übersprungen.

## 🔊 Vorlesen

* **Ungelesene vorlesen:** Der Knopf oben in jedem Messenger-Reiter liest alle ungelesenen Chats nacheinander vor. Stummgeschaltete Chats werden übersprungen. Jeder Chat mit ungelesenen Nachrichten hat zusätzlich einen eigenen 🔊 in der Chatliste.
* **Einzelne Nachricht:** **⋯ → Vorlesen** bei einer empfangenen Nachricht liest sie komplett vor, lange Texte abschnittsweise. Sprachnachrichten werden über ihre Abschrift gelesen, Fotos, Dokumente und Links kurz genannt. In der Sammel-Ansage werden lange Nachrichten nur angelesen.
* **Leiste beim Vorlesen** mit Pause, nächster Chat und Stopp. Ein fertig vorgelesener Chat gilt als gelesen.
* **Echo und Lautsprecher:** Unter *Konfigurieren → 🔔 Benachrichtigungen & Ansagen → 🔊 Vorlesen* wählst du Stimme und Lautsprecher. Dann fragt „Ungelesene vorlesen“ nach dem Ziel (dieses Gerät oder ein Echo/Lautsprecher), gemerkt pro Gerät. Für Echos und Lautsprecher gilt die Ruhezeit aus „Ansagen“.
* **Für Automationen:** Dienst [`chatassistant.read_unread`](Dienste-und-Ereignisse#chatassistantread_unread), z. B. beim Heimkommen in der Küche.

> [!NOTE]
> 🌍 Verlässt das Haus: Mit Home Assistant Cloud als Stimme gehen die Texte an Nabu Casa, auf Echos an Amazon. Mit Piper bleibt alles lokal.

## Gelesen, Lesebestätigungen und langer Druck

* **Lesebestätigungen sind ab Werk aus** (*Datenschutz → Messenger-Lesebestätigungen senden*). ChatAssistant merkt sich trotzdem, was du gelesen hast, und zählt nur neue Nachrichten. Liest du auf dem Handy, setzt das die Zahl wie gewohnt zurück.
* Ein Messenger-Reiter öffnet immer bei der neuesten Nachricht. Neue Nachrichten werden unten angehängt; eine laufende Sprachnachricht oder ein Video spielt dabei weiter.
* Chats lassen sich mit der Tastatur öffnen: Tab bis zur Zeile, dann Enter oder Leertaste.

---

## Automatische Antwort bei Abwesenheit

Die Funktion ist ab Werk aus. Öffne in der Karte **Einstellungen → Gerät → Automatische Antwort → Einrichten**.

1. Wähle **Eigener Chat** für deine Direktchats zwischen Stationen dieses Hauses. Dafür brauchst du Zugriff auf den Chat. Als Administrator kannst du auch für jedes Hauskonto von WhatsApp, Telegram, Signal, Matrix und Discord eine eigene Antwort einrichten. Nach einem Kontowechsel musst du die Antwort für das neue Konto separat einrichten.
2. Aktiviere **Eingeschaltet** und gib deinen Text mit 1 bis 500 Zeichen ein.
3. Wähle den Präsenzstatus oder einen **Zeitraum** mit Beginn und Ende in der Ortszeit des Geräts. Für Messenger zählt „Abwesend“ am Hub. Im eigenen Chat zählt der wirksame Status der angeschriebenen Station. „Nicht stören“ und „Unsichtbar“ haben dort Vorrang vor „Abwesend“.
4. Wähle die Kontakte und tippe auf **Speichern**. Ohne Auswahl erhält zunächst niemand eine Antwort. Im eigenen Chat siehst du Personen mit einer für dich sichtbaren Chatstation. Vorübergehend nicht verfügbare Kontakte bleiben ausgewählt, bis du sie abwählst.

**Allen antworten** ist ab Werk aus. Wenn du es einschaltest, können auch Fremde deine Abwesenheit erfahren. Für Messenger-Gruppen musst du zusätzlich **Auch in Gruppen antworten** einschalten und jede Gruppe einzeln auswählen. Kanäle und erkannte Bots erhalten keine Antwort. Matrix antwortet nur in beigetretenen Räumen, für die feststeht, dass sie unverschlüsselt sind. Wird ein Matrix-Einzelchat zur Gruppe, wähle ihn unter **Gruppen** erneut aus. Das gilt auch für ältere Auswahlen ohne gespeicherte Gruppenfreigabe.

Das Symbol 🤖 in der Kopfzeile bedeutet, dass mindestens eine Antwort eingeschaltet ist, auch außerhalb des gewählten Zeitraums. Tippe darauf und bestätige, um alle angezeigten Antworten auszuschalten. Eine einzelne Antwort schaltest du in ihren Einstellungen aus.

Pro Kontakt und Abwesenheit gibt es höchstens eine Antwort, auch nach einem Neustart, einer Textänderung oder kurzem Aus- und Einschalten. Pro Konto und im eigenen Chat sind jeweils höchstens 20 Versuche pro Stunde möglich. ChatAssistant merkt sich den Versuch vor dem Versand und wiederholt ihn bei einem Fehler nicht. Im Protokoll stehen weder Texte noch Kontakte.

Die Antwort beginnt mit „🤖 Automatische Antwort:“ und ist im Chat als automatisch gekennzeichnet. Eigene Nachrichten, Nachrichten mit 🤖 am Anfang, Gruppenereignisse sowie Nachrichten von vor Beginn der Abwesenheit oder älter als zehn Minuten lösen keine Antwort aus.

> **Eigener Chat** · Home Assistant sendet den gewählten Text als separaten Hinweis ohne Ende-zu-Ende-Verschlüsselung. Nur die schreibende Station sieht ihn live. Er wird nicht im Chatverlauf gespeichert. Ältere Karten und Freunde aus anderen Häusern erhalten keinen Hinweis.

## Grenzen und Fehlerbehebung

- **Zugang abgelaufen.** Folge in Home Assistant der Aufforderung zur erneuten Anmeldung für das betroffene Modul.
- **Anmeldung oder QR-Code fehlt.** Prüfe zuerst, ob das Modul aktiviert ist. Bei Signal und WhatsApp prüfe, ob die App läuft und ChatAssistant sie unter der eingetragenen Adresse erreicht. Bei WhatsApp muss der API-Schlüssel übereinstimmen.
- **Discord verbindet sich nicht.** Prüfe in deiner Anwendung im Discord Developer Portal unter **Bot → Privileged Gateway Intents** den Schalter **Message Content Intent**. Speichere die Änderung und lade den ChatAssistant-Eintrag unter **Einstellungen → Geräte & Dienste** neu. Prüfe bei fehlenden Kanälen oder Reaktionen die Kanalrechte des Bots.
- **Matrix zeigt ein Schloss.** Öffne verschlüsselte Räume zum Lesen im Matrix-Client. ChatAssistant unterstützt die Nachrichten in unverschlüsselten Räumen.
- **Standorte, Erwähnungen oder Sterne fehlen.** Prüfe, ob der Chat Standorte und Erwähnungen unterstützt. Deine Sterne findest du im jeweiligen Messenger unter **Markiert**.
- **Du möchtest mit einer Uhr chatten?** Siehe [Xplora-Uhr](Xplora-Uhr).

## Türklingel

Kamera-Overlay, Push aufs Handy und Schnappschuss-Bridges haben eine eigene Seite: [Türklingel](Türklingel).
