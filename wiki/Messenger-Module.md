🏠 [Start](Home) · 🇬🇧 [English version](Messenger-Modules)

ChatAssistant bringt fünf vollwertige Messenger als **eigene Reiter** in die Karte (**Telegram**, **WhatsApp**, **Signal**, **Matrix**, **Discord**) sowie klassische **Türklingel-Schnappschuss-Bridges**.

> [!NOTE]
> **Datenschutz & Berechtigungen:** Messenger-Reiter sind ausschließlich für **Administratoren** sichtbar (und lassen sich pro Karte mit `show_chats: false` ausblenden). Chats von Telegram und WhatsApp werden nicht dauerhaft gespeichert, sondern live geladen.

---

## Übersicht der fünf Messenger-Module

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/ha_messenger_telegram.png" alt="Telegram Messenger-Reiter in Home Assistant" width="760">
</div>

| Modul | Technik / Anbindung | Zusatz-Add-on nötig? | Besonderheiten |
| :--- | :--- | :--- | :--- |
| ✈️ **Telegram** | MTProto-API (Telethon), eigenes Konto | Nein | Login-Code (+ optional 2FA), Serversuche & Medienfilter |
| 🟢 **WhatsApp** | Gekoppeltes Gerät via WAHA (GOWS) | Ja (`addon/waha`) | QR-Code in der Karte; am besten Zweitnummer |
| 💬 **Signal** | `signal-cli-rest-api` (json-rpc) | Ja (`addon/signal`) | Neue Nummer registrieren oder mit Handy koppeln; lokaler Verlauf (max. 500/Chat) |
| 🟩 **Matrix** | Beliebiger Homeserver (`matrix.org` o. a.) | Nein | Passwort oder Access-Token; auch Bridges (nur unverschlüsselte Räume) |
| 🎮 **Discord** | Eigener Discord-Bot | Nein | Server-Textkanäle & DMs; Message Content Intent nötig |

---

## Telegram einrichten

1. Melde dich auf [my.telegram.org](https://my.telegram.org) an → **API development tools** → App anlegen (Name beliebig). Notiere **API-ID** und **API-Hash**.
2. Öffne **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → ✈️ Messenger: Telegram**.
3. Modul aktivieren, **API-ID**, **API-Hash** und **Telefonnummer** (mit Ländervorwahl `+49…`) eintragen.
4. Gib im folgenden Dialog den **Login-Code** ein (kommt als Nachricht von *Telegram* in die App) sowie ggf. dein **Telegram-Cloud-Passwort**.
5. Der Reiter **Telegram** erscheint in der Karte. Die Sitzung liegt geschützt in `.storage/chatassistant.telegram_session` und erscheint in Telegram unter *Einstellungen → Geräte* als *Home Assistant*.

---

## WhatsApp einrichten

> [!WARNING]
> WAHA nutzt das inoffizielle WhatsApp-Web-Protokoll. Dies verstößt gegen die Nutzungsbedingungen von WhatsApp; eine Sperre ist selten, aber möglich. Am sichersten mit einer Zweitnummer.

1. Füge in Home Assistant das App-Repository `https://github.com/nukleuz80/ha_chatassistant` hinzu ([direkt öffnen](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant)) und installiere **WAHA WhatsApp (ChatAssistant)**.
2. Setze in den App-Optionen einen zufälligen `api_key` (mindestens 16 Zeichen) und starte die App. Port 3000 bleibt geschlossen.
3. Unter **ChatAssistant → Konfigurieren → 🟢 Messenger: WhatsApp**: Modul aktivieren, Adresse `http://local-waha:3000` und denselben API-Key eintragen.
4. Im Reiter **WhatsApp** erscheint ein **QR-Code** – am Handy unter *WhatsApp → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen* scannen.

---

## Signal einrichten

Signal duldet den Open-Source-Client `signal-cli` (den auch Home Assistants offizielle Signal-Integration nutzt).

1. Installiere über dasselbe App-Repository (`https://github.com/nukleuz80/ha_chatassistant`) die App **Signal (ChatAssistant)** und starte sie (keine Optionen nötig, Port 8080 bleibt geschlossen).
2. Unter **ChatAssistant → Konfigurieren → 💬 Messenger: Signal**: Modul aktivieren, Adresse `http://local-signal:8080`, Aktion wählen:
   * **Neue Nummer registrieren (SMS oder Anruf):** Nummer (`+49…`) eingeben, Captcha auf [signalcaptchas.org](https://signalcaptchas.org/registration/generate.html) lösen, `signalcaptcha://…`-Link von *Open Signal* kopieren/einfügen, Bestätigungscode eingeben, Profilnamen und empfohlene **Signal-PIN** (4–20 Zeichen) setzen.
   * **Mit Handy koppeln:** Im Reiter **Signal** erscheint ein QR-Code – am Handy unter *Signal → Einstellungen → Gekoppelte Geräte → ➕* scannen.
3. Über **✏️** in der Chatliste startest du neue Chats mit jeder Signal-Nummer.

> [!NOTE]
> Signal speichert keinen Verlauf auf dem Server. ChatAssistant speichert Chats ab der Einrichtung lokal in `.storage/chatassistant.signal_history` (max. **500 Nachrichten** pro Chat, max. **300 Chats**). Selbstlöschende Nachrichten werden ebenfalls entfernt; Einmal-Ansicht-Medien bleiben auf dem Handy.

---

## Matrix einrichten

1. Öffne **ChatAssistant → Konfigurieren → 🟩 Messenger: Matrix** und schalte das Modul ein.
2. Trage **Homeserver** (z. B. `matrix.org`) und **Matrix-ID** (`@name:matrix.org`) ein. Bei vollständiger Matrix-ID wird der Homeserver automatisch erkannt.
3. Melde dich mit **Passwort** an (wird nicht gespeichert) oder – bei SSO-Servern – mit einem **Zugangstoken** (in Element unter *Einstellungen → Hilfe & Info → Zugriffstoken*). Das Token liegt in `.storage/chatassistant.matrix_session`.
4. Einladungen stehen oben in der Chatliste und werden beim Öffnen angenommen. Über **✏️** startest du neue Direktchats.

> [!NOTE]
> **Verschlüsselte Räume (E2EE):** Ende-zu-Ende-verschlüsselte Matrix-Räume kann ChatAssistant nicht lesen. Sie tragen ein Schloss-Symbol, zeigen „Verschlüsselte Nachricht“ und das Senden ist gesperrt. Da Element neue Direktchats standardmäßig verschlüsselt, empfiehlt es sich, neue Chats aus ChatAssistant heraus zu starten. Räume von Matrix-Bridges (Discord, Slack, IRC …) funktionieren unverschlüsselt wie normale Chats.

---

## Discord einrichten

Discord läuft über einen **eigenen Bot** (Discord verbietet die Automatisierung von Benutzerkonten).

1. Im [Discord Developer Portal](https://discord.com/developers/applications) eine **Application** anlegen → **Bot** → **Reset Token** und Token kopieren.
2. Unter **Bot → Privileged Gateway Intents** zwingend **Message Content Intent** einschalten (sonst kommen Nachrichten ohne Text an).
3. Unter **OAuth2 → URL Generator**: Scope `bot`, Rechte *View Channels*, *Send Messages*, *Read Message History*, *Attach Files*. Bot über den Link auf deinen Server einladen.
4. Unter **ChatAssistant → Konfigurieren → 🎮 Messenger: Discord**: Modul einschalten und Bot-Token speichern (liegt in `.storage/chatassistant.discord_session`).

* Kanäle erscheinen als `#kanal · Server`. Über **✏️** öffnest du eine Direktnachricht anhand der Discord-Benutzer-ID (Entwicklermodus in Discord → Rechtsklick → *ID kopieren*).
* Texte über **2000 Zeichen** werden aufgeteilt; Dateien bis **10 MB** gesendet. `@everyone` und Rollen-Pings sind blockiert. Discord führt für Bots keinen Lesestatus; die Suche scannt die letzten 1000 Nachrichten.

---

## Chat-Funktionen in allen Messengern

* **📎 Dateianhänge:** Fotos, Videos oder Dateien bis **15 MB** auswählen oder Bilder direkt per **Strg+V** einfügen (Eingabetext wird Bildunterschrift). Ausführbare Dateien werden aus Sicherheitsgründen nur als Download angeboten.
* **🎤 Sprachnachrichten:** Bei leerem Eingabefeld wird der Senden-Knopf zum Mikrofon. Aufnahme starten, mit **➤** senden oder **🗑️** verwerfen (max. **5 Minuten**, erfordert HTTPS/Companion-App). `ffmpeg` wandelt passend in Opus (Telegram/WhatsApp) bzw. AAC (Signal) um. Eingehende Sprachnachrichten werden automatisch oder per **`📝 Text`** transkribiert.
* **↩ Antworten:** Auf `↩` klicken (am Desktop auch Doppelklick auf die Nachricht). Zitate springen beim Anklicken zum Original.
* **🖼️ Medien, Dokumente & Links (seit v2.21.0):** Der Bilder-Knopf im Chat-Kopf öffnet eine Monatsübersicht mit Vollbild-Viewer (Wischen, Pfeiltasten, Download, *„Im Chat zeigen“*).
* **⏰ Geplante Nachrichten (seit v2.24.0):** Text tippen, auf das **Uhr-Symbol** neben Senden klicken und Schnellwahl (*In 1 Std.*, *Heute 18:00*, *Morgen 07:00* …) oder beliebigen Zeitpunkt wählen. Eine Leiste über dem Eingabefeld erlaubt *Jetzt senden* und *Löschen*.
  * Übersteht Home-Assistant-Neustarts (`.storage/chatassistant.scheduled`).
  * War HA zur Sendezeit aus, wird bis zu **12 Stunden** später nachgeholt (danach Status *„Nicht gesendet“*).
  * Bei Verbindungsfehler versucht HA es **10 Minuten** lang jede Minute erneut und informiert danach per Benachrichtigung.
* **🔍 Suche:** Im Chat-Kopf; Telegram durchsucht den gesamten Serververlauf, WhatsApp/Discord/Matrix bis zu 1000 Nachrichten je Schritt, Signal den lokalen Verlauf.

---

## Türklingel direkt in ChatAssistant (v2.45.0, Mehrfachprofile seit v2.46.0)

Unter **Konfigurieren → 🔔 Türklingel-Bild & Liveansicht** wird je Kamera ein
eigenes Profil angelegt. Der Assistent schlägt Kameras, passende
Klingel-Entitäten und Ereignisbilder aus Device-/Entity-Registry mit
verständlichem Erkennungsgrund vor.

* Als Klingelsignal sind `event.*` oder `binary_sensor.*` möglich; `event.*`
  wird bevorzugt. Beim Signal öffnen die ausgewählten verbundenen lokalen
  ChatAssistant-Stationen sofort das Overlay.
* Das letzte Ereignisbild bzw. der Kamera-Proxy erscheint zuerst; danach schaltet
  der go2rtc-WebRTC/MSE-Player nach dem ersten wirklich decodierten Frame auf
  Livevideo um.
* Bei Eufy-Kameras wird der P2P-Stream beim Klingeln parallel gestartet, wenn
  die Kamera gerade nicht streamt. So bleibt das Poster sofort sichtbar, während
  die T8200 durch den Klingelimpuls aufwacht und ihre ersten Liveframes liefert.
* Die Livequelle ist standardmäßig die Home-Assistant-`camera.*`; go2rtc bleibt
  als optionaler Advanced-Schnellpfad verfügbar.
* **Tür öffnen** verlangt genau eine Bestätigung und ruft anschließend nur das
  konfigurierte `script.*` auf. Das rohe Relais bzw. `switch.*` wird an die Karte
  nicht weitergegeben.
* Läuft bereits eine Hauskonferenz oder ein Festnetzgespräch, erscheint die
  Türklingel kompakt im persistenten Dock; der laufende Anruf bleibt bestehen.
* Mehrere gleichzeitige Klingeln bleiben getrennt und erscheinen als Profil-Tabs;
  das Öffnen bleibt immer an die gewählte Türklingel gebunden.
* Optional kann eine bereits eingerichtete Station unter **ChatAssistant →
  Einstellungen → Dieses Gerät → Türklingel auf allen HA-Seiten** den globalen
  Empfang aktivieren. Dann startet dieselbe ChatAssistant-Runtime direkt nach
  einem Seiten-Reload auch auf `/history`, `/energy`, Einstellungen oder jeder
  anderen Home-Assistant-Seite und zeigt dort das Vollbild-Overlay.
* Das ist bewusst pro Gerät und standardmäßig aus. Andere eingeloggte
  HA-Benutzer oder neue Browser werden nicht automatisch zu Klingel-Stationen.
* Wenn ein optionaler go2rtc-Stream fehlschlägt, versucht der Player nach kurzer
  Posterphase automatisch die direkte `camera.*`-Entität.
* Bei vollständig geschlossener Companion App gibt es kein Live-Overlay. Dafür
  eine Push-Automation auf `chatassistant_doorbell_event` verwenden.
* Keine zusätzliche Aufnahme und kein externer Push: Poster und Video bleiben
  auf dem Home-Assistant-/go2rtc-Pfad.

## Türklingel-Schnappschuss-Bridges (`telegram_bot` & `notify.*`)

Unabhängig von den Chat-Reitern lassen sich unter **Konfigurieren → 📞 Anrufe, Fernzugriff & Benachrichtigungen** automatische Besucherbenachrichtigungen einrichten:

* **Telegram Bridge (`telegram_bot`):** Sendet bei Klingelereignissen ein Foto aus `/config/chatassistant/snapshots/` (erfordert `allowlist_external_dirs: [/config/chatassistant]` in `configuration.yaml`) mit Inline-Buttons:
  * `[📦 Paket ablegen]` → Sendet Schnellantwort in den Stations-Chat
  * `[⏳ Gleich da]` → Sendet Schnellantwort in den Stations-Chat
  * `[🔓 Haustür öffnen]` → Löst `chatassistant_door_unlock_requested` aus *(funktioniert aus Sicherheitsgründen nur, wenn `telegram_chat_id` gesetzt ist!)*
  * `[🚫 Beenden]` → Beendet den Rufvorgang
  * Textantworten in Telegram erscheinen direkt im Anruf-Chat der Stationen mit blauem `✈️ Telegram`-Badge.
* **WhatsApp & Signal Bridges (`notify.whatsapp` / `notify.signal`):** Versenden Besucher-Schnappschüsse und Benachrichtigungen an hinterlegte Rufnummern.
