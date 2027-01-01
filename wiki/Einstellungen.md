🏠 [Start](Home) · 🇬🇧 [English version](Settings)

Alle Einstellungsseiten findest du unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren**. Die Tabellen zeigen die Voreinstellungen ohne gespeicherte Auswahl. Beim erneuten Öffnen können gespeicherte Werte oder erkannte Geräte vorausgewählt sein.

**🌍 Verlässt das Haus** kennzeichnet Einstellungen, bei denen Daten nach außen gehen können. [Datenschutz & DSGVO](Datenschutz-und-DSGVO)

## Hauptmenü

Wähle einen der acht Bereiche anhand seines Symbols und dann eine Seite. **Telefon**, **Telefon-Türsteher** und **Freunde & Fernzugriff** öffnen direkt ein Formular. ✅ bedeutet aktiv oder eingerichtet, – bedeutet aus oder nicht eingerichtet.

**↩ Zurück** im Untermenü führt zum Hauptmenü. Im Formular ist der Schalter standardmäßig aus. Schalte ihn ein, um nach dem Speichern im Menü zu bleiben. Ohne den Schalter endet der Dialog nach dem Speichern. Schließe mehrstufige Eingaben wie die Telegram-Anmeldung zuerst ab. **🏁 Fertig** beendet den Dialog. Bereits gespeicherte Änderungen bleiben erhalten.

Unter **Erweitert** findest du die Mitschrift des klassischen KI-Assistenten, den Ansagetext für Konferenzen, die Telefon-Ports und die Telegram-Abmeldung.

| Hauptmenü | Seiten und Schritt-IDs |
| --- | --- |
| 🏠 Hausfunk & Karte | 🧩 Karte anzeigen (Seite in der Seitenleiste oder Dashboard) (`card`) · 🌐 Erreichbarkeit auf allen HA-Seiten (`reachability`) · 🖥️ Bildschirmfreigabe (`screen_share`) · 👶 Babyphone (experimentell) (`babyphone`) · 🛟 Großeltern-Netz (Beta) (`family_alerts`) · 📡 Entitäten teilen (`shared_entities`) · 📷 Kameras (`cameras`) · 🖼️ Wandtablets aufwecken (Browser Mod) (`tablet_wake`, nur mit Browser Mod) |
| 🔔 Benachrichtigungen & Ansagen | 📱 Push aufs Handy (mit Antwort-Knöpfen) (`push`) · 📢 Ansagen auf Echo & Benutzernamen (`announce`) · 🔊 Vorlesen (Stimme & Lautsprecher) (`read_aloud`) |
| 🚪 Türassistent | 🔔 Klingeln und Betriebsart (`doorbell`) · 💬 Autonom (Klingel): Gesprächsablauf (`door_dialog`) · 🤖 Klassische KI (Station) (`door_assistant`) |
| 💬 Messenger | ✈️ Telegram (eigenes Konto) (`telegram`) · 🟢 WhatsApp (gekoppeltes Gerät) (`whatsapp`) · 💬 Signal (neue Nummer oder gekoppeltes Gerät) (`signal`) · 🟩 Matrix (beliebiger Homeserver, auch Bridges) (`matrix`) · 🎮 Discord (eigener Bot) (`discord`) · 🧒 Kinder-Messenger (`child_messenger`) · ⌚ Xplora-Freigaben (`xplora_access`) · 🤖 Kontakte für Automationen (`action_contacts`, siehe [Dienste und Ereignisse](Dienste-und-Ereignisse#chatassistantsend_messenger_message)) |
| 📞 Telefon | ☎️ Festnetz (FRITZ!Box über die App Telefon) (`phone`) · 🤵 Telefon-Türsteher (`phone_guard`, nur mit Festnetz) |
| 🌍 Freunde & Fernzugriff | 🌐 Fernverbindung & Raum-Code (für Fortgeschrittene) (`remote`) |
| 🤖 KI & Mitschrift | 📝 Transkription (Untertitel & Sprachnachrichten) (`transcription`) · 🤖 KI-Assistent (Zusammenfassung & Protokolle) (`ai`) · 📅 Wochenrückblick (`weekly_review`) |
| 🔒 Datenschutz & Statistik | 👤 Erlaubte Bereiche je Benutzer (`user_access`) · 🛡️ Datenschutz & Speicherdauer (`privacy`) · 📊 Anrufbuch & Statistik (`statistics`) |
| 🏁 Fertig | — |

## 1. 🧩 Karte anzeigen (Seite in der Seitenleiste oder Dashboard) (`card`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Ort** (`place`) | Eigene Seite in der Seitenleiste. Ist sie bereits aktiv, ist ihre Entfernung vorausgewählt. | Richtet die Seitenleistenseite ein, entfernt sie oder fügt die Karte in ein in der Oberfläche bearbeitbares Dashboard ein. Mit **Nein, die Karte füge ich selbst ein** bleibt die Platzierung wie bisher. |

### Ansicht wählen (`card_view`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Ansicht** (`view`) | Erste verfügbare Ansicht | Erscheint nach Auswahl eines Dashboards. Fügt die Karte oben in der gewählten Ansicht ein, bei einer Abschnittsansicht als eigenen Abschnitt. |

<a name="2-erreichbarkeit-auf-allen-ha-seiten-reachability"></a>

## 2. 🌐 Erreichbarkeit auf allen HA-Seiten (`reachability`)

**🧪 Experimentell** · Passive Stationen und Erreichbarkeit auf allen HA-Seiten

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Geräte automatisch als Station anmelden, sobald Home Assistant geöffnet wird** (`auto_register`) | Aus | Zeigt das Gerät im Reiter **Chat**, sobald eine HA-Seite offen ist. Mehrere Tabs ergeben nur eine Station. Die Anmeldung allein aktiviert weder Anrufe noch das Mikrofon. |
| **ChatAssistant auf Seiten ohne Karte erlauben** (`global_reachability`) | An | Damit es auch dort klingelt, aktiviere auf dem gewünschten Gerät in den Karteneinstellungen zusätzlich **Auf allen HA-Seiten**. |

Gehe in der Karte zu **Einstellungen → Anrufe & Ton**. Tippe neben **Auf allen HA-Seiten** auf **Öffnen**. Die Zeile zeigt **Aus** oder **An** mit den ausgewählten Benachrichtigungen.

Aktiviere **Auf diesem Gerät einschalten** und wähle, was auf Seiten ohne Karte erscheinen soll. **Festnetz** ist nur bei eingerichtetem Festnetz verfügbar. Unter **Anruf auf anderen Seiten** wechselst du zwischen der kleinen Karte oben rechts und Vollbild. Änderungen gelten sofort. Schließe den Dialog mit **×** oder **Esc**.

| Anrufe & Ton | Auf allen HA-Seiten |
| --- | --- |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_calls_settings_mobile.png" alt="Die Zeile zeigt die aktive Auswahl und den Knopf Öffnen" width="300"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_reachability_mobile.png" alt="Geräteeinstellungen für Türklingel, Anrufe, Konferenzen und Nachrichten" width="300"> |

Unter **Auf allen HA-Seiten** kannst du pro Gerät auch **Neue Nachrichten** einschalten. Dann erscheinen auf Seiten ohne Karte der Absender und die erste Zeile. Tippe auf den Hinweis, um den Chat zu öffnen. Die Vorschau ist standardmäßig aus.

Eine passive Station nimmt auch am Rundruf nicht teil. Änderungen am Gerätenamen erscheinen in der Stationsliste.

### 🩺 Systemcheck

Der Systemcheck zeigt, was sich auf diesem Gerät verbessern lässt. Öffne in der Karte **Einstellungen → Gerät → Systemcheck**. Ein Punkt neben dem Namen heißt, dass es Vorschläge gibt. Eine Nachricht bekommst du dazu nie, und von selbst ändert sich nichts.

| Prüfung | Vorschlag ab |
| --- | --- |
| Kamerabild zu groß für das Gerät oder die Leitung | 30 % der Zeit gedrosselt |
| Empfangenes Video ruckelt | mehr als 5 % der Bilder verworfen |
| Verbindung unzuverlässig | mehr als 3 % Paketverlust |
| Verzögerung | mehr als 300 ms hin und zurück |
| Akku, wenn das Gerät als Babyphone gestartet wurde | unter 30 % und lädt nicht |
| HTTPS, Mikrofon, Kamera, Mitteilungen | fehlt oder ist gesperrt |

* **Messung:** Gemessen wird während Videoanrufen mit sichtbarer Seite. Ein Anruf zählt ab einer Minute Video. Erst wenn zwei der letzten drei Anrufe auffällig waren, erscheint ein Vorschlag.
* **Übernehmen** schaltet **Sparsames Kamerabild** ein. Das Gerät fragt seine Kamera dann ab dem nächsten Videoanruf nach 640 × 360 und 15 Bildern pro Sekunde statt 1280 × 720. Mit **Rückgängig** oder dem Schalter unter **Gerät** nimmst du das zurück. Manche Kameras liefern andere Größen. Der Systemcheck zeigt nach dem nächsten Anruf den echten Wert.
* **Livebild läuft** (**Einstellungen → Gerät**): Legt pro Gerät fest, wie lange das Livebild im Kamera-Reiter (einschließlich Türklingeln) läuft: **2 Minuten** (Standard), **10 Minuten** oder **Solange die Ansicht offen ist**. Im Hintergrund der App oder beim Verlassen der Ansicht pausiert es immer.
* **Ausblenden** verbirgt einen Vorschlag, bis der Wert deutlich schlechter wird. Unter **Ausgeblendet** holst du ihn zurück.
* **Nicht messbar** heißt weder gut noch schlecht. Die WLAN-Stärke nennt kein Browser. Safari und Firefox nennen nicht alle Werte.
* **Datenschutz:** Die Messwerte bleiben in diesem Browser, höchstens zehn Anrufe und 30 Tage, ohne Namen und Adressen. **Messwerte löschen** entfernt sie sofort.

### 🖼️ Wandtablets aufwecken (`tablet_wake`)

Diese Seite erscheint nur, wenn [Browser Mod](https://github.com/thomasloven/hass-browser_mod) installiert ist. Ordne einer Station den Browser des Tablets zu. Bei einem Anruf, beim Klingeln an der Tür oder per QR-Code und bei einer Rückfrage des Türassistenten geht der Bildschirm an und ChatAssistant öffnet sich, bei der Türklingel mit dem Kamera-Reiter.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Station** (`station`) | Leer | Pro Speichern eine Station. |
| **Browser aus Browser Mod** (`browser`) | Leer | Das Tablet muss in Browser Mod registriert sein. Leer lassen entfernt die Zuordnung. |
| **Danach zur vorherigen Seite zurück** (`return_page`) | An | Öffnet nach dem Anruf oder Klingeln wieder die Seite von vorher, außer jemand hat inzwischen eine andere geöffnet. |

- Am schnellsten geht es direkt am Tablet: in der Karte **Einstellungen → Gerät → Wandtablet aufwecken**. Der Browser des Geräts ist dort schon ausgewählt (nur Administratoren).
- Das Tablet muss mit Home Assistant verbunden sein. Damit Anrufe dort klingeln, muss die Station erreichbar sein, zum Beispiel über **Auf allen HA-Seiten**.
- Lautlos und „Nicht stören“ gelten weiter. Während eines Gesprächs oder Babyphones bleibt die Seite stehen.
- Festnetzanrufe wecken das Tablet nicht.

<a name="3-bildschirmfreigabe-screen_share"></a>

## 3. 🖥️ Bildschirmfreigabe (`screen_share`)

**🧪 Experimentell** · Für Hausanrufe und Videoanrufe mit Freunden gelten dieselben Voraussetzungen.

| Gerät oder App | Bildschirm teilen | Ton mitschicken |
| --- | --- | --- |
| Chrome am PC über HTTPS | Ja | Optional, ab Werk aus |
| Edge, Firefox oder Safari am Desktop über HTTPS | Ja | Nein |
| HA-App für iOS oder Android, Handy-Browser | Nur zuschauen | Nein |
| HA-App am Mac | Ungetestet | Ungetestet |

Ist die Freigabe eingeschaltet, bleibt der Knopf bei fehlender Berechtigung, unsicherer Verbindung oder ungeeignetem Gerät ausgegraut. Tippe darauf, um den Grund und Hinweise zur Abhilfe zu sehen. Bei vollständig ausgeschalteter Freigabe ist der Knopf ausgeblendet.

Home Assistant prüft vor jeder Freigabe die Berechtigung. Was du zeigst, wählst du beim [Teilen in der Anrufleiste](Dashboard-Karten-und-Bedienung#bildschirm-teilen) im Browser aus.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Hausanrufe** (`local`) | An | Erlaubt die Freigabe im eigenen Haus. |
| **Gespräche mit externen Freunden und Gästen** (`external`) | An | 🌍 Erlaubt die Freigabe an Teilnehmer außerhalb des Hauses. |
| **Wer darf teilen?** (`access`) | Alle | Beschränke die Freigabe auf **Nur Admins** oder **Ausgewählte HA-Benutzer**. |
| **Ausgewählte HA-Benutzer** (`users`) | Keine | Wähle hier die Konten aus, die bei dieser Einschränkung teilen dürfen. |
| **Qualität** (`quality`) | Scharf (1080p, 15 fps) | **Scharf (1080p, 15 fps)** eignet sich für Text, **Flüssig (720p, 30 fps)** für Bewegung. |
| **Ton mitschicken** (`audio`) | Aus | Erlaubt Ton nur in Chrome am PC. Teile einen anderen Tab als den Anruf, um Rückkopplungen zu vermeiden. |

### 👶 Babyphone (experimentell) (`babyphone`)

[Babyphone einrichten und bedienen](Babyphone)

Die Kamerastation prüft alle 0,5 Sekunden die letzte Sekunde Ton. Der Vorfilter (Standard 80 von 100) lässt bei höheren Werten auch leisere Geräusche durch. YAMNet wertet lokal den höchsten Wert für Babyweinen, Schluchzen oder Wimmern aus. Für die Empfindlichkeit gelten die Schwellen 0,30 (niedrig), 0,20 (mittel, Standard) und 0,15 (hoch).

Für einen Alarm müssen standardmäßig zwei getrennte Sekunden innerhalb der letzten drei Sekunden die Schwelle erreichen. Überlappende Treffer zählen nur einmal. Die Mindestdauer beträgt mindestens zwei Sekunden und lässt jeweils eine weitere Sekunde für Atempausen zu. Nur wenn das Laden oder die Auswertung scheitert, greift der reine Lautstärkealarm. Modell und Laufzeit kommen beim Start von der eigenen HA-Instanz. Die Erkennung kann Geräusche verwechseln oder Weinen überhören.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Frigate-Modus** (`mode`) | Aus | **Browseralarme bestätigen** erfordert beim Browseralarm einen eingeschalteten Sensor. **Zusätzlich eigenständig auslösen** meldet auch jeden Wechsel von aus auf an außerhalb der gemeinsamen Alarmpause. |
| **Audio-Binärsensor** (`sensor`) | Keiner | Wähle für beide Modi einen `binary_sensor` für das gewünschte Geräusch. Die Auswahl gilt für alle Babyphones. |

Im eigenständigen Modus bleiben bei Verbindungsabbruch nur die Alarmwege aktiv. Es gibt dann keinen Videostream. Die erneute Anmeldung der Kamerastation, ein [Dienststopp](Dienste-und-Ereignisse#chatassistantbabyphone) oder das Neuladen beendet diese Alarmbereitschaft. Meldungen und das Attribut `source` des optionalen Geräuschsensors zeigen den Auslöser während des Alarms an (`yamnet`, `level` oder `frigate`).

### 🛟 Großeltern-Netz (Beta) (`family_alerts`)

[Einrichtung Schritt für Schritt](Freunde-und-Remote-Verbindungen#großeltern-netz-beta)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Gemeinsamer HA-Freund** (`friend`) | Keiner | Der Haushalt am anderen Ende. Er muss als gemeinsamer Freund verbunden sein. |
| **Von diesem Freund empfangen** (`receive`) | Aus | Nimmt Hilfe- und Rauchmeldungen an. |
| **Alarmmeldungen laut zustellen** (`loud`) | An | Umgeht die Ruhezeit. Braucht ausgewählte Handys oder die Echo-Ansage. |
| **Handys für kritische Meldungen** (`phones`) | Keine | 🌍 Meldung über Apple oder Google. |
| **Alarm auf Echo ansagen** (`announce`) | Aus | 🌍 Alexa nennt die Alarmart ohne Namen. |
| **An diesen Freund senden** (`send`) | Aus | Meldet den Wechsel der folgenden Sensoren von aus auf an. |
| **Hilfe-Knopf (Binärsensor)** (`help`), **Rauchmelder (Binärsensor)** (`smoke`) | Keiner | Je ein `binary_sensor`. |

### 📡 Entitäten teilen (`shared_entities`)

[Freigabe einrichten und widerrufen](Freunde-und-Remote-Verbindungen#entitäten-teilen)

| Feld | Standard | Wirkung |
| --- | --- | --- |
| Haushalt (`friend`) | Keiner | Nur Admins können einen gemeinsamen HA-Freund wählen. |
| Zustände teilen (`entities`) | Keine | Bis zu 50 Zahlenwerte, Melder oder unterstützte Geräte pro Freund. Alle im anderen Haushalt können die Zustände sehen. |
| Zusätzlich hier schalten lassen (`controls`) | Keine | Wähle einzelne Geräte erneut aus, damit dieser Haushalt sie bedienen kann. Leere das Feld, um nur noch die Zustände zu teilen. |
| Empfangene Geräte für HA-Aktionen und Automationen freigeben (`expose`) | Keine | Wähle im empfangenden Haus die Geräte für die Nutzung außerhalb des Chats. Sprachassistenten brauchen zusätzlich eine Freigabe in Home Assistant. |
| Freigeben bis (`until`) | Leer | Optionaler letzter Tag in deiner Zeitzone. Eine leere Auswahl beendet die Freigabe. |

## 4. 📱 Push aufs Handy (mit Antwort-Knöpfen) (`push`)

Ein Tipp auf eine Anrufmeldung öffnet ChatAssistant. Eine Schnellantwort sendet Text und lehnt den Anruf ab. Für verpasste Anrufe gibt es **Zurückrufen**. Android zeigt höchstens drei Knöpfe. Unter iOS die Meldung gedrückt halten, um alle Knöpfe zu sehen.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Handys** (`push_targets`) | Keine | Wählt Geräte mit der Home-Assistant-Companion-App. Ohne Auswahl gibt es keine Push-Meldungen für Anrufe. 🌍 Anrufer- und Gerätenamen können über Apple oder Google übertragen werden. Anonymisierung ist unter Datenschutz verfügbar. |
| **Nur die Handys der angerufenen Person** (`push_own_user_only`) | An | Bei persönlichen Stationen geht die Meldung nur an ausgewählte Handys des angerufenen Benutzers. Rundumrufe und Stationen ohne angemeldeten Benutzer melden an alle ausgewählten Handys. |
| **Push bei** (`push_events`) | **Eingehendem Anruf** und **Verpasstem Anruf** | Bestimmt, wann eine Meldung verschickt wird. Meldungen bei verpassten Anrufen benötigen das Anrufbuch. |
| **Antwort-Knöpfe (eine pro Zeile)** (`push_replies`) | „Geht gerade nicht“, „Bin einkaufen“, „Bin unterwegs“, „Rufe gleich zurück“ | Legt die Schnellantworten fest. Bis zu 10 Zeilen mit je höchstens 60 Zeichen. |
| **Xplora-Nachrichten melden** (`xplora_notify`) | Aus | Meldet neue Nachrichten von Xplora-Uhren außerhalb der Ruhezeit für Echo-Ansagen. Der Benutzer des Handys muss den Uhrenchat lesen dürfen und erhält keine Meldung, solange er ihn geöffnet hat. |
| **Handys für Xplora-Nachrichten** (`xplora_notify_targets`) | Keine | Wähle die Handys mit Companion-App unabhängig von den Anrufmeldungen aus. Ohne Auswahl erhält kein Handy Xplora-Meldungen. 🌍 Uhrenname und Nachrichtentext können über Apple oder Google laufen. Unter **Datenschutz** kannst du beides ausblenden. |
| **Handys für Messenger-Nachrichten** (`messenger_push_targets`) | Keine | Meldet neue Messenger-Nachrichten. Du antwortest direkt in der Meldung, die Antwort geht über denselben Messenger zurück. Nur für Handys von Administratoren. 🌍 Name und Nachrichtentext laufen über Apple oder Google. Unter **Datenschutz** kannst du beides ausblenden, dann fehlt das Antwortfeld. |
| **Nachrichten aus** (`messenger_push_modules`) | Alle | Wählt die Messenger. Lass weg, was sich auf dem Handy schon mit der eigenen App meldet. |
| **Auch Gruppen und Kanäle** (`messenger_push_groups`) | Aus | Aus: Gruppen melden sich nur, wenn dich jemand erwähnt. |

## 5. 📢 Ansagen auf Echo & Benutzernamen (`announce`)

Die vorgegebenen Texte sind deutsch, wenn Home Assistant auf Deutsch steht, sonst englisch. Unveränderte Vorgaben folgen der Sprache, eigene Texte bleiben, wie sie sind.

Für beide Ansagetexte stehen `{anrufer}` (Anrufer), `{ziel}` (Zielgerät oder alle) und `{art}` (Anrufart) als Platzhalter zur Verfügung.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Benutzernamen neben dem Gerätenamen zeigen** (`show_user_name`) | An | Ergänzt den Gerätenamen in Stationsliste, Anrufen, Chats und Protokollen um den Namen des angemeldeten Home-Assistant-Benutzers. |
| **Echo-Geräte für Ansagen** (`announce_echos`) | Keine | Wählt Echo-Geräte über Alexa Media Player für Ansagen während des Klingelns. 🌍 Der Ansagetext geht an Amazon. |
| **Text bei Anrufen** (`announce_text`) | `{art} von {anrufer} für {ziel}` | Legt die Echo-Ansage bei Anrufen fest. Ein leerer Text stellt die Vorlage wieder her. |
| **Text bei Hauskonferenz** (`announce_conference_text`) | `{anrufer} startet eine Hauskonferenz` | Legt die Echo-Ansage beim Start der Hauskonferenz fest. Ein leerer Text stellt die Vorlage wieder her. |
| **Ruhezeit von** (`announce_quiet_from`) | Leer | Legt den Beginn des Zeitraums fest, in dem Ansagen und das Vorlesen auf Echo-Geräten und Lautsprechern pausieren. Die Ruhezeit braucht eine Start- und eine Endzeit. |
| **Ruhezeit bis** (`announce_quiet_to`) | Leer | Legt das Ende der Ruhezeit fest. Der Zeitraum kann über Mitternacht reichen. |
| **Xplora-Textnachrichten ansagen** (`xplora_announce`) | Aus | Liest neue Textnachrichten von Xplora-Uhren außerhalb der Ruhezeit auf den ausgewählten Echos vor. 🌍 Uhrenname und Nachrichtentext können an Amazon gehen. Unter **Datenschutz** kannst du beides durch einen allgemeinen Hinweis ersetzen. |
| **Lautstärke nach Uhrzeit** (`announce_volume_enabled`) | Aus | Passt die Lautstärke für Ansagen auf den ausgewählten Echos vorübergehend an. 🌍 Amazon erhält die Lautstärkebefehle. |

### 📢 Ansagen & Namen → Lautstärke nach Uhrzeit

**🧪 Experimentell** · Aktiviere die Option und gehe auf **Weiter**. In der Vorschau kannst du den Zeitplan und die Ausnahmen bearbeiten. Bestätige deine Änderungen am Ende mit **💾 Speichern**.

#### 🕒 Zeitplan ändern (`announce_schedule`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Lautstärke am Tag** (`announce_volume_day`) | 6 | Tageswert auf der Echo-Skala bis 10. |
| **Niedrigste Lautstärke** (`announce_volume_min`) | 3 | Untergrenze für Ansagen, höchstens so hoch wie der Tageswert. |
| **Erstmals leiser um** (`announce_volume_start`) | 18:00 | Erste Absenkung außerhalb der Ruhezeit, danach stündlich eine Stufe bis zur Untergrenze. |

Mit diesen Werten hörst du Ansagen ab 18 Uhr auf Stufe 5, ab 19 Uhr auf 4 und ab 20 Uhr auf 3. Während der Ruhezeit pausieren Ansagen. Ohne Ruhezeit gilt ab Mitternacht wieder der Tageswert.

Mit Zeitplan erhalten nur inaktive, nicht stummgeschaltete Einzelgeräte mit regelbarer Lautstärke über null Ansagen. Danach stellt ChatAssistant die vorherige Lautstärke wieder her. Bei Verbindungsabbruch kann der geänderte Pegel bestehen bleiben.

#### 🔕 Ausnahmen & Echo-Lautstärke (`announce_exceptions`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Immer mit Tageslautstärke** (`announce_volume_exceptions`) | Keine | Wähle Audioanrufe, Videoanrufe, Hauskonferenzen oder Xplora-Nachrichten aus. Für diese Ansagen gilt auch abends die Tageslautstärke des jeweiligen Echos. Die Ruhezeit bleibt bestehen. |
| **Echo bearbeiten** (`echo`) | Keine Vorauswahl | Wähle eines der für Ansagen eingerichteten Echos, um seine Lautstärke anzupassen. Ohne Auswahl kehrst du zur Vorschau zurück. |

#### Echo-Lautstärke (`announce_echo`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Eigene Werte verwenden** (`custom`) | Aus | Aktiviert eigene Werte für dieses Echo. Schalte die Option aus, um die eigenen Werte zu löschen und wieder die gemeinsamen zu verwenden. Die Startzeit bleibt für alle Echos gleich. |
| **Lautstärke am Tag** (`announce_volume_day`) | Gemeinsamer Tageswert (ab Werk 6) | Legt die Tageslautstärke dieses Echos auf einer Skala von 1 bis 10 fest. |
| **Niedrigste Lautstärke** (`announce_volume_min`) | Gemeinsame Untergrenze (ab Werk 3) | Begrenzt die abendliche Absenkung für dieses Echo. Wähle eine Stufe zwischen 1 und dem Tageswert des Geräts. |

## 6. 🔊 Vorlesen (Stimme & Lautsprecher) (`read_aloud`)

Ungelesene Chats und einzelne Nachrichten lassen sich auch direkt auf dem Gerät vorlesen, auf dem die Karte geöffnet ist.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Stimme (Sprachausgabe)** (`read_tts_engine`) | Leer | Wählt eine TTS-Stimme für gewöhnliche Lautsprecher. Ohne Auswahl verwendet ChatAssistant Home Assistant Cloud, falls eingerichtet, sonst die erste verfügbare TTS-Stimme. Echos verwenden Alexa. 🌍 Bei Cloud-TTS geht der Text an den Anbieter. Mit lokalem Piper bleibt er im Heimnetz. |
| **Echos und Lautsprecher zum Vorlesen** (`read_targets`) | Keine | Fügt Echo-Geräte über Alexa Media Player und andere Media-Player zur Auswahl der Vorlese-Ausgaben hinzu. Für diese Geräte gilt die Ruhezeit aus **Ansagen auf Echo & Benutzernamen**. |
| **Lange Nachricht ab** (`read_long_chars`) | 300 Zeichen | Kürzt lange Nachrichten beim Sammel-Vorlesen. Einzelne Nachrichten werden vollständig vorgelesen. Einstellbar von 80 bis 2.000 Zeichen. |
| **In Gruppen den Absender nennen** (`read_sender`) | An | Liest in Gruppenchats den Absender mit vor. |
| **Stummgeschaltete Chats überspringen** (`read_skip_muted`) | An | Lässt stummgeschaltete Chats beim Sammel-Vorlesen aus. |
| **Messenger per Sprache (Assist)** (`voice_messages`) | Aus | Nachrichten [per Assist](Messenger-Module#messenger-per-sprache-experimentell) senden und vorlesen lassen. ⚠️ Gilt für alle, die mit einem Assist-Gerät sprechen. |
| **Vor dem Senden nachfragen** (`voice_confirm`) | An | Assist liest die Nachricht vor und wartet auf „senden“ oder „nicht senden“. |

<a name="5--türklingel-bild--liveansicht-doorbell"></a>
<a name="7--türklingel-bild--liveansicht-doorbell"></a>

## 7. 🔔 Klingeln und Betriebsart (`doorbell`)

Richte für jede Türklingel ein Profil ein. Der Assistent kann das Klingelsignal, ein Ereignisbild und das Herstellerprofil anhand der Kamera vorschlagen.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Türklingel zum Einrichten** (`profile_action`) | **➕ Türklingel hinzufügen** | Öffnet die Kameraauswahl für ein neues Profil oder direkt das Formular eines vorhandenen Profils. |

### 🤖 Klassische KI (Station) (`door_assistant`)

**🧪 Experimentell** · Eine Station an der Tür spricht mit dem Besuch. Alle Texte und Schalter stehen auf dieser Seite und gelten für alle Klingelprofile.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Klassische KI aktivieren** (`door_ai`) | Aus | Erlaubt den Assistenten. Wähle zusätzlich im Klingelprofil **Klassische KI (Station)**. |
| **Assist-Pipeline** (`door_pipeline`) | Keine | Wählt die lokale Sprachverarbeitung. Ohne passende Pipeline kann kein Gespräch starten. |
| **Nach 15 Sekunden automatisch übernehmen (Mikrofon und Lautsprecher)** (`auto_station`) | **Manuell starten** | Wählt die Station, die das Gespräch von selbst beginnt. |
| **Kamerafoto in die Zusammenfassung aufnehmen (auch für Telegram)** (`snapshot`) | Aus | Fügt ein Bild der Klingelkamera hinzu. |
| **Telegram-Zielchat** (`telegram`) | **Kein Ziel** | Alle im Chat sehen Mitschrift und Kurztexte. Für Benutzerkonten muss das Messenger-Archiv aus sein. 🌍 |
| **Beim Bestätigen zuerst Telegram-Chats laden, noch nicht speichern** (`load_chats`) | Aus | Holt die Chats des verbundenen Telegram-Kontos in die Auswahl und zeigt das Formular erneut. |
| **Erlaubte Telegram-Nutzer-IDs für Gruppen** (`senders`) | Leer | Nur diese Personen dürfen aus einer Gruppe an der Tür sprechen. |
| **Erweitert → Mitschrift als HA-Benachrichtigung für bis zu 24 Stunden anzeigen** (`door_keep`) | Aus | Gilt, wenn kein Telegram-Chat gewählt ist. |

Darunter folgen aufklappbare Abschnitte für die [Besuchsarten](#besuchsarten).

1. Wähle eine eigene lokale Assist-Pipeline. Sie braucht Wyoming für Erkennung und Ausgabe sowie Ollama ohne Gerätezugriff oder Werkzeuge. Prüfe, dass alle drei Dienste lokal laufen. Schalte **Klassische KI aktivieren** ein.
2. Öffne **Unbekannter Besuch und Standardtexte**. Trage unter **Infos für die Tür** pro Zeile eine vollständige öffentliche Antwort ein. Lege ebenso die **Kurztexte** fest. Beide Listen erlauben je zwölf Zeilen mit höchstens 200 Zeichen. Speichere.
3. Öffne **🔔 Klingeln und Betriebsart** und stelle im Klingelprofil **Türassistent (experimentell)** auf **Klassische KI (Station)**.
4. Tippe bei echtem Klingeln an der Station **direkt an der Tür** auf **KI übernimmt** und erlaube den Mikrofonzugriff. Die Karte verwendet das Mikrofon und den Lautsprecher dieses Browsers. Halte die Karte offen. Eine Kamera allein stellt keinen Rückkanal bereit.

Beispiele für **Infos für die Tür**

```text
Pakete bitte vor die Garage stellen.
Bitte keine Werbung einwerfen.
Handwerker bitte anrufen unter …
```

Der Assistent nennt sich zuerst, hört dann jeweils sechs Sekunden lang zu und wählt eine passende Zeile. Bei unbekannten Anliegen sagt er zu, sie auszurichten. Gib nur Inhalte ein, die jeder Besucher hören darf. Der Wortfilter kann indirekte Hinweise auf Anwesenheit übersehen. Ein Kurztext ersetzt eine ausstehende KI-Antwort. **Stoppen** beendet den Besuch auf allen Stationen. Die Höchstdauer ab KI-Start beträgt drei Minuten.

**Automatisch übernehmen.** Die gewählte Station startet 15 Sekunden nach echtem Klingeln. Halte dort die Karte offen und erlaube Mikrofon und Tonwiedergabe im Browser. Wähle im Klingelprofil eine Einblenddauer über 15 Sekunden. Wer vorher annimmt oder stoppt, verhindert den Start. Testklingeln, Push und das Öffnen des Fensters starten keinen Timer.

**Gegensprechen.** Tippe während der KI-Unterhaltung an einer zweiten angemeldeten Admin-Station im Zielkreis auf **Annehmen**. KI und Mitschrift enden sofort. Erlaube das Mikrofon. Zuerst hörst du den Besucher. Mit **Sprechen** und **Zuhören** wechselst du die Richtung. Schließen oder Verbindungsverlust an einer der beiden Stationen beendet das Gespräch. Ohne zweite Station oder vor KI-Start bleibt bei Annahme nur das Kamerabild.

**Foto und Mitschrift.** Mit Kamerafoto ruft der Assistent nach dem Hinweis und der ersten gesprochenen Antwort ein JPEG der Klingelkamera ab. Bei Stopp, fehlendem Bild oder ohne Ziel für die Zusammenfassung entfällt das Foto. Ohne Telegram-Chat erscheint die Mitschrift, falls eingeschaltet, als HA-Benachrichtigung für alle Nutzer mit Benachrichtigungszugriff. Sie verschwindet nach spätestens 24 Stunden, beim Neuladen oder Neustart. Für den Versand per Telegram-Bot legt ChatAssistant das Bild vorübergehend in einem zugelassenen Medienordner ab und löscht es nach dem Sendeversuch. Ohne geeigneten Ordner sendet der Bot nur Text. ChatAssistant speichert keinen Ton.

**Telegram optional freigeben.** Wähle unter **Telegram-Zielchat** einen in Home Assistant zugelassenen Chat eines Telegram-Bots mit Polling oder Webhook (angezeigt mit dem Namen des Integrationseintrags und der Chat-ID) oder lade die Chats des verbundenen Telegram-Benutzerkontos. Dafür muss das lokale Messenger-Archiv aus sein. Prüfe den gewählten Chat und wähle für jede gewünschte Besuchsart unter **Benachrichtigung** den Eintrag **Telegram-Zielchat**. Bei **Aus** wird für diese Besuchsart nichts verschickt.

Alle Chatmitglieder sehen die laufend aktualisierte Nachricht mit Mitschrift, Kurztexten und gegebenenfalls Foto. Im Einzelchat darf der Kontakt antworten. Trage für Gruppen die numerischen Telegram-Nutzer-IDs der freigegebenen Bewohner kommagetrennt ein. Nur diese Personen dürfen an der Tür sprechen. Ein Bot zeigt die Kurztexte der aktuellen Besuchsart als Schaltflächen, ein Benutzerkonto als nummerierte Liste. Nutze **Antworten** auf genau diese Nachricht für eine Nummer wie **1** oder einen kurzen Satz. Nach einer Korrektur gelten die neuen Kurztexte. Telegram verwaltet seine eigene Aufbewahrung. Die lokale Löschung entfernt keine Telegram-Kopien.

#### Besuchsarten

Jede Besuchsart hat einen eigenen Abschnitt mit **Infos für die Tür**, **Kurztexte**, **Benachrichtigung** und **Ziel für Push oder Echo**. **Unbekannter Besuch und Standardtexte** gilt immer. Alle anderen schaltest du mit **Besuchsart aktivieren** einzeln ein. Unter **Benachrichtigung** wählst du **Aus**, **Stationen klingeln lassen**, **Telegram-Zielchat**, **Echo-Ansage** oder **Push ans Mobilgerät**.

Bei der ersten passenden Aussage wählt der Assistent eine Besuchsart. Im laufenden Gespräch steht sie über der Mitschrift. Tippe auf eine andere aktive Besuchsart, um die Wahl für diesen Besuch festzulegen. Bereits verschickte Meldungen bleiben bestehen.

| Besuchsart | Erkennung und Reaktion |
| --- | --- |
| **Termin oder Physio** | Wähle einen Kalender und trage Stichwörter durch Kommas getrennt ein. Dasselbe Stichwort muss im Gespräch und im Titel eines Termins mit Beginn innerhalb von ±30 Minuten vorkommen. Ganztägige Termine zählen nicht. Nach „Einen Moment, ich sage Bescheid“ kann eine Echo-Ansage folgen. |
| **Paket** | Nenne Paketdienste als Stichwörter. Ein gesprochenes Paketstichwort hat Vorrang vor einem passenden Termin. Optional genügt ein passendes Label im **Frigate-Label-Sensor** oder unter **Sendung heute erwartet** ein Sensor mit `on`, `heute`, `today` oder dem heutigen ISO-Datum. Trage unter **Öffentliche Ansage zum Ablageort** einen Satz ein und wähle für eine kurze Meldung Push. |
| **Einkaufsdienst** | Ein Stichwort oder das tägliche Lieferfenster in HA-Ortszeit genügt. Gib beide Uhrzeiten an, auch über Mitternacht. |
| **Privatbesuch** | Bei einer Vorstellung wie „Ich bin …“ vergleicht der Assistent den Namen mit HA-Personen und Telefonbuchkontakten. Er begrüßt passende Gäste mit Namen und lässt standardmäßig die Zielstationen erneut klingeln. |
| **Unbekannter Besuch** | Ohne Treffer gelten die allgemeinen öffentlichen Antworten. Verwende keine Angaben zur Anwesenheit. |

Gesprochene Hinweise haben Vorrang vor Sensoren und Zeitfenstern. Für Frigate wähle einen HA-Sensor, dessen Zustand das aktuelle Label bzw. den angelernten Namen enthält. Nur die letzten 90 Sekunden zählen. Für Gesichter zusätzlich **Frigate-Gesicht als Hinweis verwenden** aktivieren und die erlaubten angelernten Namen durch Kommas getrennt eintragen. Das ist ab Werk aus. Bei einem Gesichtshinweis bleibt die Begrüßung namenlos. Es gibt keine Stimmerkennung. Keine Zuordnung öffnet die Tür.

Externe Wege sind ab Werk aus. Push über die Companion App und Echo über Alexa Media Player senden nur die Besuchsart mit einem festen Titel. Wähle jeweils ein Ziel. Bei Wechsel zum Telegram-Chat beginnt die Weitergabe mit der auslösenden Aussage, bei manueller Wahl mit dem nächsten Gesprächsteil. Ein Wechsel weg vom Chat beendet die Weitergabe. Die Besuchsart steht auch im Titel der jeweiligen Zusammenfassung.

### 💬 Autonom (Klingel): Gesprächsablauf (`door_dialog`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Klingel** (`profile`) | Keine Vorauswahl | Öffnet den Ablauf dieser Klingel. Lege zuerst ein Klingelprofil an, wenn die Liste leer ist. |

### Gesprächsablauf bearbeiten (`door_dialog_edit`)

[Anleitung mit Beispielen](Autonomer-Türassistent#ablauf-bearbeiten-und-testen)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Erste Schritt-ID** (`start`) | Aus dem Standardablauf | Legt fest, womit das Gespräch beginnt. |
| **Automatisch wiederholen und Englisch erkennen** (`auto_repeat`) | An | Wiederholt die Frage bei „Wie bitte?“ und wechselt bei „English please“ auf Englisch. |
| **Gesprächsschritte** (`steps`) | Standardablauf | Liste aller Schritte mit Ansage, Antworttyp und Zielen. |
| **Aktion beim Bestätigen** (`action`) | **Speichern** | **Ablauf ohne Geräte testen** prüft den Ablauf, ohne zu speichern. **Eigenen Ablauf löschen und Standard wiederherstellen** verwirft ihn. |
| **Test ab Schritt-ID (leer für Start)** (`current`) | Leer | Beginnt den Test mitten im Ablauf. |
| **Testantworten** (`answer`) | Leer | Eine Antwort pro Zeile. Eine Leerzeile steht für Stille. |
| **Beim Test ist jemand zu Hause** (`presence`) | An | Prüft den Weg mit oder ohne Anwesenheit. |

### Kamera auswählen (`doorbell_camera`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Kamera** (`doorbell_camera_entity`) | Keine Vorauswahl | Wählt die Home-Assistant-Kamera für das neue Profil. Erkannte passende Kameras stehen zuerst. Die Auswahl füllt das nächste Formular vor. |

### Türklingel-Profil (`doorbell_edit`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Profil aktiv** (`enabled`) | An für neue Profile | Aktiviert das Profil. Ein aktives Profil benötigt eine Kamera und ein gültiges Klingelsignal. |
| **Name der Türklingel** (`name`) | Name der gewählten Kamera, ersatzweise Entitäts-ID | Benennt das Profil in der Karte und in Meldungen. |
| **Herstellerprofil** (`adapter`) | Erkannter Hersteller, sonst `generic` | Wählt die allgemeine Home-Assistant-Anbindung oder die herstellerspezifische Vorbereitung für Eufy. |
| **Klingelknopf** (`trigger_entity`) | Erkannte Entität oder leer | Wähle eine Event-Entität, einen Binärsensor, eine Taste, einen Schalter oder einen Schalter-Helfer. Bleibt leer, wenn nur der Knopf in der Karte klingelt. |
| **Klingel-Typ** (`trigger_kind`) | Erkannter Typ, sonst `binary_sensor` | Bestimmt, was klingelt: ein Ereignis (`event`), ein Zustand (`binary_sensor`), ein Wechsel von Aus auf Ein (`switch`, `input_boolean`), ein Tastendruck (`button`, `input_button`) oder nur der Knopf in der Karte (`card`). |
| **Klingelknopf in der Karte** (`card_button`) | Aus | Zeigt im Kamera-Reiter den Knopf **Klingeln**. Klingeln kann jeder angemeldete Benutzer, der die Kamera sehen darf. In dieser Kameraansicht gibt es dann keinen Türöffner. |
| **Klingel-Zustand** (`trigger_state`) | `on` | Legt den auslösenden Zustand eines Binärsensors fest. |
| **Event-Typ** (`trigger_event_type`) | Erkannter Ereignistyp oder leer | Filtert Ereignisse nach einem exakten Typ aus `event_types` der Event-Entität. Leer erlaubt jeden Ereignistyp dieser Entität. |
| **Kamera-Entität** (`camera_entity`) | Zuvor gewählte Kamera | Legt die Home-Assistant-Kamera für Livebild und Ersatz-Standbild fest. |
| **Ereignisbild** (`image_entity`) | Erkannte Bild-Entität oder leer | Legt das Standbild zum Klingelereignis fest. Ohne Bild-Entität dient die Kamera als Quelle. |
| **go2rtc-Streamname (optional)** (`stream`) | Leer | Verwendet einen vorhandenen go2rtc-Stream. Leer nutzt direkt die Home-Assistant-Kamera. |
| **Stream vorbereiten per Skript (optional)** (`prepare_script`) | Leer | Wählt optional ein Home-Assistant-Skript zum Wecken des Streams. Das Skript darf keinen Türöffner auslösen. |
| **Türöffner (optional)** (`unlock_script`) | Leer | Wählt ein für Dashboards geeignetes Skript, einen Schalter, eine Taste, eine Helfer-Taste oder ein Schloss (`lock.*`). Das Skript muss Impulsdauer, Absicherung und Protokollierung selbst enthalten. Ein Schloss öffnet nur aus der Karte nach einer Rückfrage, nie aus der Push-Nachricht. Schlösser, die einen Code verlangen, werden nicht unterstützt. |
| **Impulsdauer für Schalter** (`pulse_s`) | 3 Sekunden | Nur für Schalter, 1–10 Sekunden. Ein Hardware-Impuls im Gerät ist bei einem Absturz sicherer. |
| **Tür aufziehen statt nur aufschließen** (`lock_open`) | Aus | Zieht die Tür bei Schlössern auf, die das können. Sonst wird nur aufgeschlossen. |
| **Overlay schließen nach** (`timeout_s`) | 45 Sekunden | Schließt die Klingelansicht nach 10 bis 180 Sekunden. |
| **Nur diese Stationen (leer = alle offenen Stationen)** (`target_stations`) | Keine Auswahl, alle offenen lokalen Stationen | Beschränkt die Klingelansicht auf ausgewählte Stationen. Das Feld erscheint, wenn lokale Stationen zur Auswahl stehen. |
| **Beim Klingeln ein Bild aufnehmen** (`ring_picture`) | Aus | Speichert pro echtem Klingeln höchstens ein Bild, bis zu 50 für alle Klingeln zusammen. Nur den eigenen Eingang aufnehmen. [Klingelbilder und Versand](Türklingel#klingelbilder) |
| **Messenger-Kontakte beim Klingeln** (`ring_targets`) | Keine | Wähle zuvor unter [Kontakte für Automationen](#-kontakte-für-automationen-action_contacts) freigegebene Chats. Nach einem Kontowechsel erneut freigeben und im Profil auswählen. 🌍 Der Messenger erhält Text und ggf. Bild. |
| **Klingelnachricht** (`ring_text`) | Klingelname und Uhrzeit | Bis zu 500 Zeichen. `{doorbell}` ist der Name, `{time}` die Ortszeit, `{person}` die freigegebene Anrede und `{visitor}` die letzte bekannte Aussage mit Zustimmung zur Abschrift. Fehlende Werte bleiben leer. |
| **Anmelde-Link zur Türansicht hinzufügen** (`ring_link`) | Aus | Erst den Türöffner speichern, dann das Profil erneut öffnen. Der Link zur Türansicht enthält kein Token. Ohne externe URL entfällt er. 🌍 Der Messenger erhält die externe Adresse und die Kennungen von Tür und Klingeln. |
| **Pause zwischen Nachrichten in Sekunden** (`ring_cooldown`) | 60 | Gilt pro Klingel nur für Chats. 0 schaltet die Pause aus. Das gemeinsame Sendelimit für Automationen gilt weiterhin. |
| **Nur bei Abwesenheit aller ausgewählten Personen oder Gruppen** (`ring_away`) | Keine | Bei Anwesenheit oder unbekanntem Status eines ausgewählten Ziels entfällt der Chatversand. |
| **Nachrichten ab** (`ring_start`) | 00:00 | Beginn des lokalen Zeitfensters für Chats. Auch über Mitternacht möglich. |
| **Nachrichten bis** (`ring_end`) | 00:00 | Ab dieser Uhrzeit endet der Versand. Gleiche Zeiten erlauben den ganzen Tag. |
| **Push aufs Handy (Companion-App)** (`notify_targets`) | Keine | Sendet Klingelmeldungen mit Bild an Geräte mit Companion-App, auch wenn keine HA-Seite geöffnet ist. Das Feld erscheint bei verfügbaren oder bereits gespeicherten Push-Zielen. 🌍 Die Meldung kann über einen Push-Dienst zugestellt werden. |
| **Knopf „Tür öffnen“ in der Push-Nachricht** (`notify_unlock`) | Aus | Fügt der Push-Meldung einen Türöffner-Knopf hinzu. Benötigt ein Push-Ziel und ein Türöffner-Skript. Die Aktion gilt nur während des Klingelns, höchstens drei Minuten. iOS verlangt vorher das Entsperren. |
| **Türassistent (experimentell)** (`dialog_mode`) | **Aus** | **Klassische KI (Station)** nutzt Mikrofon und Lautsprecher einer Station. **Autonom (Klingel)** spricht direkt über eine Eufy-Klingel. [Autonomer Türassistent](Autonomer-Türassistent) |
| **Direkt auf Eufy-Klingeln hören** (`dialog_rings`) | Aus | Ersetzt im autonomen Betrieb die Klingel-Entität durch das Signal des Eufy-WebSockets. |
| **Eufy-WS-URL** (`dialog_url`) | Leer | Adresse von `eufy-security-ws` mit `ws://` oder `wss://`, ohne Zugangsdaten. |
| **Eufy-Klingel (Seriennummer)** (`dialog_serial`) | Leer | Legt die Klingel fest, über die gesprochen wird. |
| **Assist-Pipeline für autonomen Betrieb** (`dialog_pipeline`) | Leer oder gespeicherte Pipeline | Liefert Spracherkennung und Sprachausgabe. 🌍 Cloud-Dienste erhalten je nach Schritt Audio oder Text. |
| **Gesprächsablauf (experimentell)** (`dialog_flow`) | **Standard** | **Eigener Ablauf** nutzt die Schritte aus **💬 Autonom (Klingel): Gesprächsablauf**. Ohne gespeicherten Ablauf gilt der Standard. |
| **Innenmeldungen nach jeder Antwort** (`dialog_targets`) | Keine | Wählt Handy-Push, Echo oder Mediaplayer im Haus. Lautsprecher melden sich nur bei Anwesenheit. Ruhezeiten gelten. 🌍 Push und Echo laufen über externe Dienste. |
| **Anwesenheitsentitäten** (`dialog_presence`) | Keine | Ist niemand da, kann der Besuch eine Nachricht hinterlassen. [Nachricht bei Abwesenheit](Autonomer-Türassistent#nachricht-bei-abwesenheit) |
| **Bekannte Gesichter** (`dialog_faces`, `dialog_face_names`, `dialog_face_seconds`) | Keine, 20 Sekunden | Begrüßt Personen mit Namen, die eine vorhandene Gesichtserkennung meldet. Erscheint nur, wenn es eine passende Entität gibt. Öffnet nie die Tür. [Bekannte Gesichter begrüßen](Autonomer-Türassistent#bekannte-gesichter-begrüßen) |
| **Freigabesensor für Paketablage** (`dialog_delivery`) | Leer | Erlaubt die Ansage des Ablageorts nur für eine heute erwartete Sendung. [Paketablage freigeben](Autonomer-Türassistent#paketablage-freigeben) |
| **Um Zustimmung zum Protokoll bitten** (`dialog_transcript`) | Aus | Speichert den Text nur bei eingeschalteten Protokollen und ausdrücklichem Ja des Besuchs. Nur Administratoren sehen ihn. |
| **Schnellantworten (Deutsch)** (`dialog_replies_de`), **Schnellantworten (Englisch)** (`dialog_replies_en`) | Standardtexte | Eine Zeile je Aktion mit höchstens 100 Zeichen, in dieser Reihenfolge: **Komme gleich**, **Bitte abstellen** (nur bei freigegebener Ablage), **Bitte morgen wiederkommen**, **Ich übernehme** (ohne Ansage). Fehlende Zeilen übernehmen den Standard. |
| **Dieses Profil löschen** (`delete`) | Aus | Erscheint bei einem gespeicherten Profil und entfernt es beim Speichern. |

## 8. 📷 Kameras (`cameras`)

Fügt vorhandene Home-Assistant-Kameras als Reiter in der Karte hinzu. **✏️ Kamera bearbeiten oder entfernen** erscheint erst, wenn ein Reiter eingerichtet ist. [Kamera-Reiter](Türklingel#kamera-reiter)

### ➕ Kamera hinzufügen (`camera_add`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Kamera** (`camera_entity`) | Keine Vorauswahl | Wählt die Home-Assistant-Kamera für den neuen Reiter. |
| **Name des Reiters (optional)** (`name`) | Leer | Vergibt einen eigenen Reiternamen. Leer übernimmt den Namen der Kamera. |
| **go2rtc-Streamname (optional)** (`stream`) | Leer | Verwendet einen vorhandenen go2rtc-Stream. Leer nutzt direkt die Home-Assistant-Kamera. |
| **Als Türklingel verwenden** (`use_doorbell`) | Aus | Öffnet die zweite Seite für Klingelknopf, Türöffner, Stationen und Push-Handys. Ausschalten deaktiviert das Profil und behält die Einstellungen. |

### ✏️ Kamera bearbeiten oder entfernen (`camera_choose`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Kamera-Reiter** (`camera_id`) | Keine Vorauswahl | Öffnet den gewählten Reiter zum Bearbeiten oder Entfernen. |

### Kamera-Reiter bearbeiten (`camera_choose_edit`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Kamera** (`camera_entity`) | Gespeicherte Kamera | Wechselt die Home-Assistant-Kamera für diesen Reiter. |
| **Name des Reiters (optional)** (`name`) | Gespeicherter Name oder leer | Ändert den Reiternamen. Leer übernimmt den Namen der Kamera. |
| **go2rtc-Streamname (optional)** (`stream`) | Gespeicherter Streamname oder leer | Ändert den go2rtc-Stream für diesen Reiter. Leer nutzt direkt die Home-Assistant-Kamera. |
| **Als Türklingel verwenden** (`use_doorbell`) | Aus | Öffnet die zweite Seite für Klingelknopf, Türöffner, Stationen und Push-Handys. Ausschalten deaktiviert das Profil und behält die Einstellungen. |
| **Diesen Reiter entfernen** (`delete`) | Aus | Entfernt beim Speichern den Reiter. Die Kamera bleibt in Home Assistant verfügbar. |

### Kamera als Türklingel verwenden (`camera_doorbell`)

Unter **Vorhandenes Profil verknüpfen** (`link_profile`) wählst du ein passendes Profil. Die weiteren Felder entsprechen dem Klingelprofil. Der Klingeltyp ergibt sich aus der Entität. Erkennt ChatAssistant bei einer neu gewählten Event-Entität ein Klingelereignis, setzt es den passenden Filter. Prüfe den Ereignistyp im Profil, wenn dieselbe Entität auch Bewegung meldet. Ändere die Kamera eines verknüpften Profils unter **Türassistent**. Beim Entfernen des Reiters wird nur ein hier neu angelegtes Profil gelöscht.

## 9. 📝 Transkription (Untertitel & Sprachnachrichten) (`transcription`)

In der Karte unter **Einstellungen → Anrufe & Ton** kannst du [Anrufe zum Mitlesen](Transkription-Protokolle-und-KI#anrufe-zum-mitlesen-bei-hörverlust) einschalten. Große Untertitel, Lichtsignal und vorgelesene Antworten sind pro Konto und Browser ab Werk aus.

Das Formular zeigt die verfügbare Spracherkennung und ihre Sprache. Gespeicherte Mitschriften lassen sich über **Protokoll** im Anrufverlauf öffnen. Das gilt auch für Festnetzgespräche, bei denen die Mitschrift eingeschaltet wurde.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Untertitel in Anrufen** (`call_transcription`) | **Nur Home Assistant (empfohlen)** | Wählt die Quelle der Live-Untertitel oder schaltet sie aus. **Automatisch** bevorzugt Home Assistant und weicht bei Bedarf auf den Browser aus. **Spracherkennung des Browsers** nutzt den Browser. 🌍 Browser können Mikrofon-Audio an ihren Anbieter senden. |
| **Spracherkennung** (`stt_engine`) | Leer | Wählt die Home-Assistant-Spracherkennung. Leer verwendet die bevorzugte Assist-Pipeline oder die Standard-Spracherkennung von Home Assistant. 🌍 Bei Cloud-Spracherkennung geht Audio an den Anbieter. Lokal eingerichtetes Whisper verarbeitet es im Heimnetz. |
| **Sprache** (`stt_language`) | Leer | Gibt die Sprache vor, etwa `de-DE`. Ohne Angabe verwendet ChatAssistant eine passende Sprache aus der Assist-Pipeline oder der Home-Assistant-Konfiguration, soweit die Spracherkennung sie unterstützt. |
| **Eingehende Sprachnachrichten automatisch abschreiben** (`voice_auto_transcribe`) | An | Schreibt eingehende Sprachnachrichten mit der eingerichteten Spracherkennung ab. Bei ausgeschalteter Automatik kannst du die Abschrift an der Nachricht starten. |
| **Gesprächsprotokolle speichern** (`save_transcripts`) | An | Speichert verfügbare Gesprächsmitschriften als Text unter `/config/chatassistant/transcripts` (höchstens 200 Dateien und gemäß Aufbewahrungsfrist). Audio gehört nicht zum Protokoll. Bei aktivierten automatischen KI-Zusammenfassungen kann der Text auch ohne Speicherung ausgewertet werden. |
| **KI-Aufgabe für Übersetzungen (experimentell)** (`translation_agent`) | Leer | Übersetzt Messenger-Nachrichten und Untertitel im Anruf. Leer schaltet die [Live-Übersetzung](Messenger-Module#live-übersetzung-experimentell) aus. 🌍 Bei einer Cloud-KI gehen die Texte an den Anbieter. |
| **Haussprache** (`translation_language`) | Leer | Zielsprache, etwa `de`. Leer verwendet die Sprache von Home Assistant. |
| **Fremdsprachige Nachrichten automatisch übersetzen** (`translation_auto`) | An | Wirkt nur mit ausgewählter KI-Aufgabe. Aus: einzeln über das Nachrichtenmenü. |

## 10. 🤖 KI-Assistent (Zusammenfassung & Protokolle) (`ai`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **KI-Assistent** (`conversation_agent`) | Keine Auswahl | Legt den Assistenten für die Protokollauswertung und Anrufzusammenfassungen fest. Die Liste zeigt unterstützte Assistenten ohne Gerätesteuerung. 🌍 Bei einem Cloud-Assistenten geht der ausgewertete Text an dessen Anbieter. |
| **Anrufe automatisch zusammenfassen** (`ai_summary_enabled`) | Aus | Fasst verfügbare Mitschriften nach Anrufen mit dem gewählten Assistenten automatisch zusammen. 🌍 Sind Telegram-, WhatsApp- oder Signal-Meldedienste unter **Fernverbindung & Raum-Code** aktiv, wird die Zusammenfassung auch dorthin gesendet. |
| **Nach dem Speichern von Gesprächen automatisch Brainstorm-Vorschläge suchen** (`brainstorm_auto_suggestions`) | Aus | Sucht nach dem Speichern automatisch nach Brainstorm-Vorschlägen. Das Feld erscheint bei verfügbarer Brainstorm-Integration und unterstütztem Assistenten. Benötigt den Brainstorm-Datenschutzmodus und die Zustimmung zur automatischen Auswertung. Für die Übernahme wird eine private, unsynchronisierte Kategorie benötigt. Raum-Anrufe sind ausgeschlossen. 🌍 Bei Cloud-KI gehen Gesprächsdaten und Brainstorm-Kategorien an den Anbieter. |
| **Anweisung für die Zusammenfassung** (`ai_prompt`) | Deutsche Zusammenfassung in 1–3 Sätzen, bei Türbesuch mit Anliegen | Legt die Anweisung für automatische Anrufzusammenfassungen fest. `{transcript}` steht für die Mitschrift. Ein leeres Feld stellt die Standardanweisung wieder her. |
| **Namen und Begriffe** (`ai_vocabulary`) | Leer | Wörter, die die KI in Zusammenfassung, Protokoll-Auswertung, Brainstorm-Vorschlägen und Wochenrückblick richtig schreiben soll, etwa Familiennamen oder Firmen. Höchstens 100 Einträge mit je 60 Zeichen. Die gespeicherte Mitschrift bleibt unverändert. 🌍 Bei Cloud-KI geht die ganze Liste bei jeder Auswertung an den Anbieter. [Mehr dazu](Transkription-Protokolle-und-KI#namen-und-begriffe-richtig-schreiben) |

## 11. 📅 Wochenrückblick (`weekly_review`)

Der Rückblick fasst gespeicherte Gesprächsprotokolle der letzten sieben Tage auf Abruf oder nach Zeitplan zusammen. 🌍 Bei einem Cloud-Assistenten gehen die ausgewählten Protokolle an den Anbieter. [Wochenrückblick](Transkription-Protokolle-und-KI#wochenrückblick)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Wochenrückblick aktivieren** (`weekly_review_enabled`) | Aus | Schaltet den Wochenrückblick ein. Benötigt gespeicherte Protokolle und einen unterstützten Assistenten. |
| **Wochentag** (`weekly_review_day`) | Sonntag | Legt den Wochentag für die automatische Auswertung fest. |
| **Uhrzeit** (`weekly_review_time`) | 18:00 Uhr | Legt die Uhrzeit für die automatische Auswertung in der Home-Assistant-Zeitzone fest. |
| **KI-Assistent** (`weekly_review_agent`) | Keine Auswahl | Wählt den Assistenten für diesen Rückblick. Die Liste bietet unterstützte Assistenten ohne Gerätesteuerung an. |

## 12. 📊 Anrufbuch & Statistik (`statistics`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Anrufbuch führen** (`call_log_enabled`) | An | Speichert Anrufe mit Beteiligten, Zeitpunkt, Dauer und Ergebnis in Home Assistant. Benötigt für den Statistik-Reiter und Push bei verpassten Anrufen. |
| **Einträge aufbewahren** (`call_log_days`) | 90 Tage | Löscht ältere Einträge automatisch. Bei 0 gibt es keine zeitbasierte Löschung. |
| **Wer sieht welche Anrufe** (`call_log_visibility`) | **Nur eigene Anrufe, dazu alle Festnetzanrufe** | Bestimmt, ob Benutzer nur ihre eigenen oder alle Anrufe sehen. Festnetzanrufe sehen immer alle im Haushalt. Administratoren sehen immer alle Anrufe. |
| **Messenger-Nachrichten zählen** (`message_stats_enabled`) | Aus | Zählt gesendete und empfangene Nachrichten je Chat und Tag für Telegram, WhatsApp, Signal, Matrix und Discord. Speichert Zähler und Chatnamen. Die Statistik ist für Administratoren sichtbar. |
| **Statistik-Sensoren** (`stats_sensors`) | Aus | Legt Sensoren für Anrufzeiten und verpasste Anrufe an. Bei aktivierter Nachrichtenzählung gibt es auch einen Sensor für heutige Nachrichten. |
| **Alle gespeicherten Einträge jetzt löschen** (`call_log_clear`) | Aus | Löscht beim Speichern einmalig das Anrufbuch, die Messenger-Nachrichtenstatistik und die Babyphone-Zähler. |

## 13. ✈️ Telegram (eigenes Konto) (`telegram`)

Das Modul zeigt Chats des eigenen Telegram-Kontos in der Karte. API-ID und API-Hash erhältst du im Telegram-Portal unter **API development tools**. [Telegram-Portal](https://my.telegram.org)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Telegram-Modul aktiv** (`messenger_telegram_enabled`) | Aus | Aktiviert das Modul. Für eine neue Anmeldung werden API-ID, API-Hash und Telefonnummer benötigt. Bei einer gültigen Sitzung mit denselben Kontodaten entfällt die erneute Anmeldung. |
| **API-ID** (`tg_api_id`) | Leer | Identifiziert die Telegram-API-Anwendung. Beim Einschalten sind nur Ziffern zulässig. |
| **API-Hash** (`tg_api_hash`) | Leer | Hinterlegt den API-Hash derselben Anwendung für die Telegram-Anmeldung. |
| **Telefonnummer (mit Ländervorwahl, z. B. +49…)** (`tg_phone`) | Leer | Wählt das anzumeldende Konto. Die Nummer muss mit einem Pluszeichen und der Ländervorwahl beginnen. |
| **Abmelden und Sitzung löschen** (`tg_logout`) | Aus | Beendet die Sitzung bei Telegram, löscht sie lokal und schaltet das Modul aus. Bei einem Verbindungsfehler bleibt die Sitzung für einen weiteren Versuch gespeichert. |

### Telegram-Login-Code (`telegram_code`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Login-Code** (`code`) | Leer | Bestätigt die neue Anmeldung mit dem von Telegram zugestellten Code. |

### Zweistufige Bestätigung (`telegram_password`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Passwort** (`password`) | Leer | Bestätigt die Anmeldung mit dem Telegram-Cloud-Passwort, wenn das Konto zweistufige Bestätigung verlangt. |

## 14. 🟢 WhatsApp (gekoppeltes Gerät) (`whatsapp`)

Die lokale App **WAHA WhatsApp (ChatAssistant)** stellt die Verbindung her. Nach dem Speichern zeigt der Messenger-Reiter den Kopplungs-QR-Code. Öffne in WhatsApp **Einstellungen → Verknüpfte Geräte → Gerät hinzufügen**. WAHA nutzt das inoffizielle WhatsApp-Web-Protokoll.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **WhatsApp-Modul aktiv** (`messenger_whatsapp_enabled`) | Aus | Aktiviert das Modul. Beim Einschalten prüft ChatAssistant die Verbindung zur WAHA-App. |
| **Adresse der WAHA-App** (`waha_url`) | erkannte App, sonst `http://local-waha:3000` | Legt die von Home Assistant erreichbare HTTP- oder HTTPS-Adresse der WAHA-App fest. Ist noch keine Adresse gespeichert, schlägt das Formular unter HA OS die installierte App vor (aus einem Repository z. B. `http://1a2b3c4d-waha:3000`). Gespeicherte Adressen bleiben unverändert. |
| **API-Key der WAHA-App** (`waha_api_key`) | Leer | Authentifiziert ChatAssistant bei WAHA, wenn dort ein API-Schlüssel eingerichtet ist. |
| **Tipp-Anzeige und Präsenz von Kontakten abonnieren** (`waha_subscribe_presence`) | Aus | Fragt Tippstatus und Präsenz an. 🌍 Dabei kann dein eigenes Konto in WhatsApp als online erscheinen. |
| **WhatsApp abmelden (Kopplung aufheben)** (`wa_logout`) | Aus | Hebt die Kopplung über die erreichbare WAHA-App auf und schaltet das Modul aus. |

## 15. 💬 Signal (neue Nummer oder gekoppeltes Gerät) (`signal`)

Die lokale App **Signal (ChatAssistant)** stellt die Verbindung her. Registrierst du eine Nummer neu, wird eine Signal-App, die dieselbe Nummer bereits nutzt, abgemeldet. Beim Koppeln zeigt der Messenger-Reiter nach dem Speichern einen QR-Code. Öffne in Signal **Einstellungen → Gekoppelte Geräte**. Der Chatverlauf beginnt mit der Verbindung.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Signal-Modul aktiv** (`messenger_signal_enabled`) | Aus | Aktiviert das Modul. Beim Einschalten muss die Signal-App über ihre JSON-RPC-Schnittstelle erreichbar sein. |
| **Adresse der Signal-App** (`signal_url`) | erkannte App, sonst `http://local-signal:8080` | Legt die von Home Assistant erreichbare HTTP- oder HTTPS-Adresse der Signal-App fest. Ist noch keine Adresse gespeichert, schlägt das Formular unter HA OS die installierte App vor (aus einem Repository z. B. `http://1a2b3c4d-signal:8080`). Gespeicherte Adressen bleiben unverändert. |
| **Telefonnummer (+49…)** (`signal_number`) | Leer | Wählt die Nummer mit Ländervorwahl. Für eine neue Registrierung erforderlich, beim Koppeln leer lassen. |
| **Aktion** (`signal_action`) | **Nur speichern (Nummer ist schon registriert)** | Übernimmt die Einstellungen, registriert eine Nummer per SMS oder Anruf oder startet die Kopplung per QR-Code. Eine neue Registrierung führt zum Captcha. |

### Signal: Captcha (`signal_captcha`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Captcha-Link** (`captcha`) | Leer | Löse das Captcha über den Link im Formular und kopiere **Open Signal** als `signalcaptcha://`-Link in das Feld. Danach fordert die App den Bestätigungscode per SMS oder Anruf an. |

### Signal: Bestätigungscode (`signal_verify`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Bestätigungscode** (`code`) | Leer | Bestätigt die Registrierung mit dem Zahlencode aus der SMS oder dem Anruf. |
| **Profilname (für deine Kontakte sichtbar)** (`profile_name`) | Home Assistant | Legt den Profilnamen des registrierten Kontos fest, den Kontakte sehen. |
| **Signal-PIN (optional, 4–20 Zeichen)** (`pin`) | Leer | Hinterlegt optional eine Signal-PIN mit 4–20 Zeichen, um die Nummer vor einer erneuten Registrierung durch Dritte zu schützen. |

Nach dem Code setzt ChatAssistant Profilname und PIN getrennt. Klappt beides, bist du fertig. Sonst folgt der nächste Schritt.

### Signal: Name und PIN (`signal_finish`)

Dieser Schritt erscheint nur, wenn sich Profilname oder PIN nicht setzen ließ. Die Nummer ist da schon registriert und gespeichert, auch wenn du das Fenster schließt. Am Feld steht, was nicht geklappt hat.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Profilname (für deine Kontakte sichtbar)** (`profile_name`) | Vorschlag: der Name, der sich nicht setzen ließ | Versucht es erneut. Leerst du das Feld, wird der Name übersprungen. |
| **Signal-PIN (optional, 4–20 Zeichen)** (`pin`) | Leer | Gib die PIN erneut ein. Ein leeres Feld überspringt sie. Ohne PIN kann jeder die Nummer übernehmen, der eine SMS für sie empfängt. Kam von der Signal-App keine Antwort, ist unklar, ob die PIN schon gesetzt ist. Das Feld sagt es dann so. Setze dieselbe PIN erneut oder prüfe es in einer Signal-App. |

## 16. 🟩 Matrix (beliebiger Homeserver, auch Bridges) (`matrix`)

Das Modul zeigt Räume des eigenen Kontos an, auch Räume von Bridges. Ende-zu-Ende-verschlüsselte Räume lassen sich in der Karte weder lesen noch beschreiben.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Matrix-Modul eingeschaltet** (`messenger_matrix_enabled`) | Aus | Aktiviert das Modul mit einer vorhandenen Sitzung oder einer Anmeldung per Passwort oder Zugangstoken. |
| **Homeserver** (`matrix_homeserver`) | Leer | Legt den Matrix-Server fest. Eine vollständige Matrix-ID kann den Server liefern, wenn das Feld leer ist. |
| **Matrix-ID oder Benutzername** (`matrix_user`) | Leer | Identifiziert das Konto für die Anmeldung mit Passwort. Eine vollständige Matrix-ID enthält zusätzlich die Server-Domain. |
| **Passwort (nur zum Anmelden)** (`matrix_password`) | Leer | Meldet dich zusammen mit der Matrix-ID oder dem Benutzernamen an. Das Passwort wird nicht gespeichert. Lässt du Passwort und Token leer, bleibt eine bestehende Sitzung erhalten. Bei einem Wechsel des Kontos oder Homeservers musst du dich erneut anmelden. |
| **Zugangstoken (statt Passwort)** (`matrix_token`) | Leer | Meldet dich mit einem bestehenden Zugangstoken an, etwa bei Single Sign-on. Home Assistant speichert das Token im privaten Speicher. |
| **Matrix in ChatAssistant abmelden** (`mx_logout`) | Aus | Schaltet das Modul aus. ChatAssistant meldet eigene Passwortsitzungen beim Server ab. Importierte Tokens und ältere Tokens unbekannter Herkunft löscht es nur lokal. |

## 17. 🎮 Discord (eigener Bot) (`discord`)

**🧪 Experimentell** · Discord

Erstelle im Discord Developer Portal einen Bot und lade ihn auf deinen Server ein. Aktiviere **Message Content Intent** und gib dem Bot Zugriff auf die gewünschten Kanäle. Für den vollen Funktionsumfang braucht er Rechte zum Anzeigen von Kanälen, Senden von Nachrichten, Lesen des Verlaufs und Anhängen von Dateien. [Discord Developer Portal](https://discord.com/developers)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Discord-Modul aktiv** (`messenger_discord_enabled`) | Aus | Aktiviert das Modul für erreichbare Textkanäle und Direktnachrichten an den Bot. Benötigt ein gültiges Bot-Token. |
| **Bot-Token** (`discord_token`) | Leer | Hinterlegt das Token aus dem Discord Developer Portal. Leer behält das vorhandene Token und den bisherigen Bot. Home Assistant speichert das Token im privaten Speicher. |
| **Bot-Token vergessen** (`discord_forget`) | Aus | Löscht das gespeicherte Bot-Token aus Home Assistant und schaltet das Modul aus. |

### 🧒 Kinder-Messenger (`child_messenger`)

[Einrichtung Schritt für Schritt](Messenger-Module#kinder-messenger)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **HA-Benutzer des Kindes** (`user`) | Keiner | Ein Konto ohne Administratorrechte. |
| **Freigegebene Telegram-Kontakte** (`contacts`) | Keine | Gespeicherte Kontakte aus den letzten 200 Chats. Ohne Auswahl endet die Freigabe. |
| **Nachrichten pro Kontakt in 10 Minuten** (`limit_10min`) | 20 | 0 schaltet die Grenze aus. |
| **Nachrichten pro Kontakt in 24 Stunden** (`limit_24h`) | 200 | 0 schaltet die Grenze aus. |
| **Eltern-Handys (optional)** (`parent_phones`) | Keine | Nur diese Handys erhalten den Hinweis, wenn eine Grenze erreicht ist. Ohne Auswahl erscheint er für alle Benutzer in Home Assistant. |
| **Alle Freigaben für das Kind aufheben** (`revoke`) | Aus | Beendet den Zugriff beim Speichern. |

## 18. ⌚ Xplora-Freigaben (`xplora_access`)

Die Freigabe setzt eine in Home Assistant eingerichtete Xplora-Integration mit aktivem Nachrichtensensor voraus. Entitätsrechte gelten weiterhin. [Xplora-Uhr](Xplora-Uhr)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Uhr und Xplora-Konto** (`watch`) | Keine Vorauswahl | Wählt den Chat einer Uhr unter dem richtigen Xplora-Konto. |

### Benutzer und Telefonnummer für die ausgewählte Uhr (`xplora_users`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Home-Assistant-Benutzer** (`users`) | Keine zusätzliche Freigabe | Gibt den Chat der gewählten Uhr für ausgewählte aktive, nicht systemgenerierte Benutzer ohne Administratorrechte frei. Eine leere Auswahl hebt zusätzliche Freigaben für diese Uhr auf. |
| **Telefonnummer der Uhr** (`phone`) | Leer | Unter **Anrufen** im Uhrenchat erscheint diese Nummer. Lass das Feld leer, wenn du die Uhr nicht anrufen möchtest. |

### 🤖 Kontakte für Automationen (`action_contacts`)

Ab Werk kann die [Messenger-Aktion](Dienste-und-Ereignisse#chatassistantsend_messenger_message) niemandem schreiben. Öffne als Administrator **Konfigurieren → 💬 Messenger → 🤖 Kontakte für Automationen**, wähle Chats aus und speichere. Prüfe vor der Freigabe den Messenger und die Chat-ID. Alle angemeldeten Benutzer sehen freigegebene Namen und IDs im Aktionseditor.

Jede Freigabe ist über einen lokalen Fingerabdruck an das verbundene Konto gebunden. Wähle die Chats nach einem Kontowechsel oder bei älteren Freigaben ohne Fingerabdruck erneut aus, während der Messenger verbunden ist. Bis das Konto zur Freigabe passt, bleibt der Versand gesperrt.

Die Liste bietet bis zu 200 aktuelle Chats je verbundenem Messenger an. Gespeicherte Einträge bleiben auch offline verfügbar. Entferne die Auswahl eines Chats und speichere, um die Freigabe zu widerrufen. Eine leere Auswahl sperrt den gesamten Versand über diese Aktion. Für Sprachbefehle gelten eigene Einstellungen.

## 19. ☎️ Festnetz (FRITZ!Box über die App Telefon) (`phone`)

Die App **Telefon (ChatAssistant)** meldet sich als IP-Telefon an der FRITZ!Box an. Richte zuerst die App mit der FRITZ!Box-Anmeldung ein. [Festnetz über die FRITZ!Box](Festnetz-ueber-die-FRITZBox)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Festnetz verwenden** (`phone_enabled`) | Aus | Aktiviert Festnetzanrufe in der Karte. Benötigt eine erreichbare Telefon-App und dasselbe Geheimnis wie dort. |
| **Adresse der App** (`phone_host`) | IPv4-Loopback der Home-Assistant-Instanz | Legt die Adresse der Telefon-App fest. Läuft die App auf einem anderen Gerät, verwende dessen Adresse und aktiviere in der App `listen_lan`. |
| **Geheimnis (wie in der App)** (`phone_secret`) | Leer | Hinterlegt das gemeinsame Geheimnis mit mindestens 16 Zeichen. Leer behält das gespeicherte Geheimnis. |
| **Manager-Port (AMI)** (`phone_ami_port`) | 5038 | Port für den Asterisk Manager der Telefon-App. Muss zur App-Konfiguration passen. |
| **WebSocket-Port** (`phone_ws_port`) | 8188 | Port für den WebSocket der Telefon-App. Muss zur App-Konfiguration passen. |
| **FRITZ!Box-Adresse (Telefonbuch)** (`phonebook_host`) | Leer | Adresse der FRITZ!Box für das Telefonbuch; leer = keines. Es liefert Anrufernamen und Treffer beim Wählen, wird alle sechs Stunden aktualisiert und bei Verbindungsproblemen aus dem letzten Abruf bereitgestellt. |
| **FRITZ!Box-Benutzer** (`phonebook_user`) | Leer | Benutzer für das manuelle FRITZ!Box-Telefonbuch. Er braucht in der FRITZ!Box das Recht für Einstellungen oder für Sprachnachrichten, Faxnachrichten, FRITZ!App Fon und Anrufliste. |
| **FRITZ!Box-Kennwort** (`phonebook_password`) | Leer | Kennwort für den manuellen FRITZ!Box-Zugang. Leer behält das gespeicherte Kennwort. |
| **CardDAV-URL (ohne FRITZ!Box)** (`carddav_url`) | Leer | Legt die Adresse eines CardDAV-Adressbuchs für die Kontaktsuche fest, auch ohne FRITZ!Box-Telefonbuch. Nimm eine Adresse mit `https://`, bei `http://` gehen Benutzer und Kennwort unverschlüsselt durchs Netz. ChatAssistant schickt sie nur an diesen Server (bei iCloud auch an andere iCloud-Server). Leitet die Adresse woandershin um, auch nur von `http://` auf `https://`, trage gleich die Zieladresse ein. |
| **CardDAV-Benutzer / E-Mail** (`carddav_user`) | Leer | Benutzername oder E-Mail für das CardDAV-Konto. |
| **CardDAV-Passwort / App-Passwort** (`carddav_password`) | Leer | Kennwort oder vom CardDAV-Anbieter verlangtes App-Passwort. Leer behält das gespeicherte Kennwort. |

### 🤵 Telefon-Türsteher (`phone_guard`)

Erscheint, sobald das Festnetz eingeschaltet ist. Nimmt Anrufe an, die niemand annimmt, und schickt dir eine Zusammenfassung. **Prüfe vorher selbst, ob du das rechtlich verwenden darfst.** [Ablauf und Hinweise](Festnetz-ueber-die-FRITZBox#telefon-türsteher)

| Option | Standard | Wirkung |
|---|---|---|
| **Telefon-Türsteher verwenden** (`enabled`) | Aus | Lässt sich erst nach der Bestätigung einschalten. Die Telefon-App muss auf demselben Home Assistant laufen. |
| **Assistent** (`pipeline`) | Leer | Assist-Pipeline auf Deutsch oder Englisch mit Spracherkennung, Stimme und einer KI ohne Gerätesteuerung. 🌍 Bei Cloud-Diensten geht das Gesprochene an deren Anbieter. |
| **Nimmt an nach (Sekunden)** (`delay`) | 25 | 10 bis 60 Sekunden. |
| **Ich habe die Hinweise gelesen …** (`confirmed`) | Aus | Zum ersten Einschalten nötig. |

## 20. 🌐 Fernverbindung & Raum-Code (für Fortgeschrittene) (`remote`)

Für feste Partnerverbindungen, feste Raum-Codes und einen eigenen TURN-Server. Einladungen für Freunde kannst du direkt in der Karte erstellen. [Freunde und Fernverbindungen](Freunde-und-Remote-Verbindungen)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Freunde im Heimnetz erlauben** (`friend_origins`) | Leer (aus) | Nur für Administratoren. Pro Eintrag ein HTTPS-Host mit Port (Standard 443). Beide Seiten müssen einander freigeben. Pfade, HTTP, Platzhalter und Netze sind unzulässig. Nur Freundesanfragen und Signale zwischen Freunden nutzen diese Freigaben. |
| **Feste Partner-Verbindung einschalten** (`remote_enabled`) | Aus | Aktiviert eine fest eingetragene Verbindung zu einem anderen Home Assistant ohne Einladungscode. |
| **Verbindungsweg** (`remote_provider`) | Nabu Casa oder aus der eigenen externen URL erkannt | Legt den Verbindungsweg zum Partner fest. Verfügbar sind Nabu Casa, Cloudflare Tunnel, Tailscale und eine eigene URL. |
| **Name des Partners** (`remote_name`) | `Kumpel (Remote)` | Benennt den festen Partner in der Stationsliste. |
| **Adresse des Partners** (`remote_url`) | Leer | Adresse, unter der das Home Assistant des Partners erreichbar ist, mit `https://`. `http://` geht bei einer neuen Adresse nur mit einer IP-Adresse aus dem Heimnetz oder von Tailscale, nicht mit einem Namen. Eine schon gespeicherte Adresse mit `http://` funktioniert weiter. |
| **Gemeinsamer Schlüssel** (`shared_secret`) | Leer | Schützt die feste Verbindung. Beide Seiten tragen denselben Schlüssel ein. |

### Eigene Adressen

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Eigene Nabu-Casa- oder Fernzugriffs-Adresse** (`my_nabu_url`) | Erkannte Nabu-Casa-Adresse, sonst leer | Legt deine von außen erreichbare Adresse fest, damit Freunde dich verbinden können. |
| **Weitere eigene Adressen (eine pro Zeile)** (`my_extra_urls`) | Leer | Ergänzt weitere erreichbare Adressen, etwa eine Tailscale-Adresse oder eine eigene Domain, jeweils eine pro Zeile. |

### Fester Raum-Code

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Raum-Code** (`room_id`) | Leer | Verbindet Teilnehmer mit demselben festen Code, auch ohne eigenes Home Assistant. 🌍 Der Signalisierungsdienst von PeerJS erhält den Code und Verbindungsdaten. |
| **Name des Raum-Partners** (`room_name`) | `Kumpel (Raum)` | Benennt den Raum-Partner in der Stationsliste. |

### Cloudflare Access

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Client-ID (Service-Token)** (`cf_client_id`) | Leer | Client-ID des Cloudflare-Access-Service-Tokens, wenn der Partner hinter Cloudflare Access liegt. |
| **Client-Secret (Service-Token)** (`cf_client_secret`) | Leer | Client-Secret desselben Service-Tokens für die Verbindung zum Partner. |

### TURN-Server & schwierige Netze

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **TURN-Server** (`turn_server`) | Leer | Legt einen eigenen TURN-Relay für Bild und Ton fest. Die Adresse beginnt mit `turn:` oder `turns:`. |
| **Benutzername** (`turn_username`) | Leer | Benutzername für feste TURN-Zugangsdaten. Wird bei einem eingetragenen TURN-Secret nicht verwendet. |
| **Passwort** (`turn_password`) | Leer | Passwort für feste TURN-Zugangsdaten. Wird bei einem eingetragenen TURN-Secret nicht verwendet. |
| **TURN-Secret (empfohlen)** (`turn_secret`) | Leer | Erzeugt temporäre TURN-Zugangsdaten für 12 Stunden. Muss zum Secret des TURN-Servers passen, bei coturn zu `static-auth-secret` mit aktiviertem `use-auth-secret`. |
| **Abfrage-Modus bei Anschluss ohne Portfreigabe** (`asymmetric_reverse`) | Aus | Lässt deinen Home Assistant den erreichbaren Partner regelmäßig abfragen, wenn dein Anschluss eingehende Verbindungen nicht annehmen kann. |

### Anruf-Meldungen über Home-Assistant-Dienste

Diese Felder nutzen vorhandene Home-Assistant-Dienste für Anrufmeldungen und Besucherfotos. Die Chat-Module werden über ihre eigenen Menüpunkte eingerichtet.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Push-Dienst für Anrufe** (`notify_service`) | Leer | Wählt einen vorhandenen Notify-Dienst für Anrufe. |
| **Über Telegram-Bot melden** (`telegram_enabled`) | Aus | Sendet Anrufmeldungen über die eingerichtete Telegram-Bot-Integration. |
| **Telegram-Chat-ID** (`telegram_chat_id`) | Leer | Beschränkt die Meldungen auf eine Chat-ID. Leer nutzt alle in der Telegram-Bot-Integration berechtigten Chats. |
| **Besucherfoto an Telegram senden** (`telegram_send_snapshot`) | An | 🌍 Sendet ein verfügbares Besucherfoto, wenn Meldungen über den Telegram-Bot aktiviert sind. |
| **Über WhatsApp-notify melden** (`whatsapp_enabled`) | Aus | Sendet Anrufmeldungen über einen eingerichteten WhatsApp-Notify-Dienst. |
| **WhatsApp-Dienst** (`whatsapp_notify_service`) | `notify.whatsapp` | Legt den Home-Assistant-Dienst für die WhatsApp-Meldungen fest. |
| **WhatsApp-Empfänger** (`whatsapp_recipient`) | Leer | Legt bei Bedarf das Ziel im Format des WhatsApp-Notify-Dienstes fest. |
| **Besucherfoto an WhatsApp senden** (`whatsapp_send_snapshot`) | An | 🌍 Sendet ein verfügbares Besucherfoto, wenn WhatsApp-Meldungen aktiviert sind. |
| **Über Signal-notify melden** (`signal_enabled`) | Aus | Sendet Anrufmeldungen über einen eingerichteten Signal-Notify-Dienst. |
| **Signal-Dienst** (`signal_notify_service`) | `notify.signal` | Legt den Home-Assistant-Dienst für die Signal-Meldungen fest. |
| **Signal-Empfänger oder Gruppe** (`signal_recipient`) | Leer | Legt bei Bedarf Empfänger oder Gruppe im Format des Signal-Notify-Dienstes fest. |
| **Besucherfoto an Signal senden** (`signal_send_snapshot`) | An | 🌍 Sendet ein verfügbares Besucherfoto, wenn Signal-Meldungen aktiviert sind. |

## 21. 🛡️ Datenschutz & Speicherdauer (`privacy`)

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Server für den Verbindungsaufbau (STUN/TURN)** (`ice_privacy_mode`) | **Ohne Google STUN (nur Cloudflare & HA-TURN — empfohlen)** | Wählt die Server für den Verbindungsaufbau. 🌍 Öffentliche STUN-Server erfahren deine öffentliche IP-Adresse. Der lokale Modus verwendet bei Bedarf einen eigenen TURN-Server. Der Modus für alle Server schließt Google STUN ein. |
| **Verhalten bei Status Abwesend** (`away_behavior`) | **Still klingeln (ohne Klingelton auf dem Bildschirm anzeigen)** | Zeigt Anrufe bei Status **Abwesend** ohne Klingelton an oder weist sie automatisch ab. |
| **Automatischer Schnappschuss beim Annehmen von Videoanrufen** (`auto_snapshot_on_call`) | Aus | Erstellt beim Annehmen eines Videoanrufs automatisch einen Besucher-Schnappschuss. Der manuelle Schnappschuss bleibt verfügbar. |
| **Besucher-Schnappschüsse aufbewahren** (`snapshot_retention_days`) | 14 Tage | Löscht ältere Besucher-Schnappschüsse. Bei 0 gibt es keine zeitbasierte Löschung. |
| **Gesprächsprotokolle aufbewahren** (`transcript_retention_days`) | 30 Tage | Löscht ältere gespeicherte Gesprächsprotokolle. Bei 0 gibt es keine zeitbasierte Löschung. |
| **Zusammenfassung im HA-Sensor verbergen** (`summary_sensor_privacy`) | Aus | Blendet Anrufernamen und KI-Zusammenfassungen im Home-Assistant-Sensor und dessen Attributen aus. |
| **Echo-Ansagen & Push-Nachrichten anonymisieren** (`anonymize_notifications`) | Aus | Entfernt Anrufer- und Zielnamen aus Echo-Ansagen und Push-Mitteilungen. Bei eingehenden Xplora-Nachrichten ersetzt ein allgemeiner Hinweis den Namen der Uhr und den Nachrichtentext. Babyphone-Meldungen auf Handys, Echo und Xplora enthalten keine Gerätenamen. |
| **Messenger-Lesebestätigungen senden** (`messenger_send_read_receipts`) | Aus | 🌍 Meldet bei unterstützten Messenger-Modulen, dass du den Chat gelesen hast. |
| **Messenger-Tipp-Anzeige senden** (`messenger_send_typing`) | Aus | 🌍 Zeigt Chatpartnern in unterstützten Messenger-Modulen an, dass du tippst. Der Entwurf bleibt lokal. |
| **Messenger-Chats in eigener SQLite-Datenbank archivieren** (`messenger_archive_enabled`) | Aus | Speichert eingehende, ausgehende und angesehene Messenger-Nachrichten lokal in `.storage/chatassistant_archive.sqlite3` für Verlauf und Suche. |
| **Nachrichtenarchiv aufbewahren** (`archive_retention_days`) | 0 Tage | Löscht ältere Nachrichten aus dem SQLite-Archiv. Bei 0 gibt es keine zeitbasierte Löschung. |
| **Alle gespeicherten Schnappschüsse jetzt löschen** (`clear_snapshots_now`) | Aus | Löscht beim Speichern einmalig alle Besucher-Schnappschüsse. |
| **Alle gespeicherten Protokolle jetzt löschen** (`clear_transcripts_now`) | Aus | Löscht beim Speichern einmalig alle gespeicherten Gesprächsprotokolle. |
| **SQLite-Nachrichtenarchiv jetzt leeren** (`clear_archive_now`) | Aus | Leert beim Speichern einmalig das lokale SQLite-Nachrichtenarchiv. |
| **Direkt-Chat-Verlauf auf Home Assistant speichern** (`direct_chat_history`) | An | Speichert den Verlauf von Direkt-Chats auf Home Assistant. Der Verlauf übersteht Neustarts und ist deinem Benutzer zugeordnet. |
| **Strikte Ende-zu-Ende-Verschlüsselung standardmäßig anfragen** (`direct_chat_e2ee_default`) | Aus | Fragt beim Direkt-Chat standardmäßig strikte Ende-zu-Ende-Verschlüsselung an. Nach Zustimmung beider Seiten wird der Verlauf nur als im Browser verschlüsselter Text gespeichert. |
| **Lokale Linkvorschau abrufen** (`link_preview`) | An | Ruft Titel, Beschreibung und gegebenenfalls ein Vorschaubild für öffentliche Links in Messenger-Chats ab. 🌍 Home Assistant ruft dafür die öffentliche Zielseite auf und überspringt Adressen im Heimnetz. [Lokale Linkvorschau](Messenger-Module#lokale-linkvorschau) |
| **Alle gespeicherten Direkt-Chat-Verläufe jetzt löschen** (`clear_direct_chats_now`) | Aus | Löscht beim Speichern einmalig alle Direkt-Chat-Verläufe auf dieser Home-Assistant-Instanz. |

## 22. 👤 Erlaubte Bereiche je Benutzer (`user_access`)

Lege fest, was ein Benutzer in ChatAssistant nutzen darf, zum Beispiel ein Kind nur **Chat** und **Xplora-Uhren**. Alles andere verschwindet aus der Karte und wird auch von Home Assistant abgelehnt. Der Benutzer kann das nicht selbst ändern.

Wähle zuerst den Benutzer. 🔒 kennzeichnet Benutzer, die schon eingeschränkt sind. Administratoren dürfen immer alles und stehen nicht in der Liste.

| Feld | Standard | Wirkung und Voraussetzungen |
| --- | --- | --- |
| **Diesen Benutzer einschränken** (`restricted`) | Aus | Aus: Der Benutzer kann alles nutzen. An: Nur die ausgewählten Bereiche sind erlaubt. |
| **Erlaubte Bereiche** (`areas`) | Alle | Ohne Auswahl bleiben nur die Einstellungen des eigenen Geräts. |

| Bereich | Umfasst |
| --- | --- |
| **Chat** | Direktchats mit anderen Stationen und mit Freunden |
| **Anrufe, Video, Konferenz, Rundruf und Freunde** | Anrufen und angerufen werden, Hauskonferenz, Raum-Code, Bildschirmfreigabe und der Chat während eines Gesprächs |
| **Festnetz** | Telefonieren, Telefonbuch und verpasste Festnetzanrufe |
| **Xplora-Uhren** | Chat und Übersicht der Uhr. Zusätzlich braucht es die Freigabe unter [Xplora-Freigaben](#18--xplora-freigaben-xplora_access). |
| **Babyphone und Geräuschwächter** | Senden und zusehen |
| **Kameras und Türklingel** | Kamera-Reiter, Klingeln an der Tür, QR-Klingel und Türöffner |
| **Anrufbuch, Protokolle und Statistik** | Die Reiter **Anrufe**, **Protokolle** und **Statistik** |
| **Kinder-Messenger** | Die unter **Kinder-Messenger** freigegebenen Telegram-Kontakte |

**Gut zu wissen**

- **Sofort wirksam.** Eine Änderung gilt auch auf offenen Karten. Ein laufendes Gespräch endet, wenn Anrufe nicht mehr erlaubt sind.
- **Anrufe an diesen Benutzer.** Sind Anrufe gesperrt, klingelt es bei ihm nicht. Andere sehen bei seiner Station keinen Anrufknopf, ein Rundruf überspringt sie.
- **Immer erreichbar.** Gerätename, **Nicht stören**, **Lautlos**, Klingeltöne und der Export der eigenen Daten bleiben erlaubt.
- **Es zählt die Anmeldung.** Ein Wandtablet hat die Rechte des Benutzers, der dort angemeldet ist.
- **Aktionen und Skripte.** Die Grenzen gelten auch für die [Aktionen](Dienste-und-Ereignisse#aktionen-und-eingeschränkte-benutzer) von ChatAssistant.

> [!IMPORTANT]
> Das schränkt nur ChatAssistant ein, nicht die Entitäten, Kameras und Dashboards von Home Assistant selbst. Push-Meldungen zu Anrufen, Festnetz und QR-Klingel lassen Handys aus, deren Benutzer den Bereich nicht nutzen darf. Andere Meldungen, zum Beispiel Babyphone, Türklingel mit Kamera, eigene Automationen und Echo-Ansagen, gehen weiter an die dort gewählten Geräte.
