🏠 [Start](Home) · 🇬🇧 [English version](Landline-via-FRITZBox)

Deine ChatAssistant-Karte wird zum vollwertigen Festnetztelefon an der FRITZ!Box – inklusive **Telefonbuch** und **eigenen Klingeltönen**.

## Architektur & Vorteile

```
[ Browser / HA-App ] <--- WebSocket (/api/chatassistant/phone/ws) ---> [ Home Assistant ]
                                                                               |
                                                                    AMI (5038) + WS (8188)
                                                                               |
[ FRITZ!Box ] <---------- SIP (5070/UDP) + RTP (10000-10200) --------> [ addon/telefon (Asterisk) ]
```

* Das schlanke Add-on **Telefon (ChatAssistant)** (`addon/telefon`) meldet sich als IP-Telefon an der FRITZ!Box an.
* Die ChatAssistant-Karten registrieren sich über Home Assistant (JsSIP über `/api/chatassistant/phone/ws`) an der App. Dadurch klappt die Anmeldung auch über **HTTPS** und **Nabu Casa**, ohne dass Router-Ports geöffnet werden müssen.

> [!TIP]
> **Unterwegs & SIP-Anbieter:** Die Telefon-App unterstützt neben der FRITZ!Box auch direkte SIP-Anbieter (`sipgate`, `telekom`, `easybell`, `1und1`, `custom`) und übergibt konfigurierte TURN-/ICE-Server an die Karten, sodass Festnetz-Anrufe auch unterwegs funktionieren.

## Schritt-für-Schritt-Einrichtung

### 1. IP-Telefon in der FRITZ!Box anlegen

1. Öffne die FRITZ!Box-Oberfläche: **Telefonie → Telefoniegeräte → Neues Gerät einrichten**.
2. Wähle **Telefon (mit und ohne Anrufbeantworter) → LAN/WLAN (IP-Telefon)**.
3. Vergib einen Namen (z. B. `ChatAssistant`), lege **Benutzername** und **Kennwort** fest und wähle die Rufnummern, auf die reagiert und über die gewählt werden soll.

### 2. Add-on `Telefon (ChatAssistant)` installieren

1. Füge das ChatAssistant-App-Repository in Home Assistant hinzu ([1-Klick-Link](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant) oder **Einstellungen → Apps → App-Store → ⋮ → Repositories** → `https://github.com/nukleuz80/ha_chatassistant`).
2. Installiere dort **Telefon (ChatAssistant)** (alternativ lokal via `addon/telefon`).
3. Trage in den **App-Optionen** ein:
   * `fritzbox_host`: **empfohlen direkt die IP-Adresse** statt `fritz.box`, da Docker-Container `fritz.box` oft nicht per DNS auflösen. (Antwortet die FRITZ!Box nicht, weist dich der Telefon-Tab und der Sensor direkt darauf hin.)
   * `sip_username` / `sip_password`: die Zugangsdaten aus Schritt 1
   * `secret`: ein zufälliges Geheimnis mit **mindestens 16 Zeichen** (keine Leerzeichen oder Anführungszeichen)
   * `listen_lan`: standardmäßig `false` (nur einschalten, wenn ChatAssistant auf einem anderen Rechner läuft)
   * `debug`: `false` (`true` schreibt ausführliche SIP-Logs ins App-Log)
4. Starte die App.

### 3. In ChatAssistant aktivieren

1. Öffne **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → 📞 Telefon**.
2. Aktiviere **Festnetz verwenden**.
3. Trage als **Adresse der App** bei gemeinsamem Host die vorbelegte lokale Adresse ein (sonst die Adresse im Heimnetz) und exakt dasselbe **Geheimnis** (`secret`). Standardports: AMI `5038`, WebSocket `8188`.
4. Beim Speichern prüft der Dialog sofort die Verbindung zur App.

### 4. FRITZ!Box-Telefonbuch einbinden (optional)

Im selben Einstellungsdialog unter **Telefonbuch aus**:
* **Empfohlen:** Wähle einen bereits eingerichteten **FRITZ!Box Tools**-Eintrag – es sind keine neuen Zugangsdaten nötig.
* **Oder `✏️` (eigener Zugang):** Trage `FRITZ!Box-Adresse`, `FRITZ!Box-Benutzer` und `FRITZ!Box-Kennwort` ein.
  * Benötigtes FRITZ!Box-Recht: *FRITZ!Box Einstellungen* oder *Sprachnachrichten, Faxnachrichten, FRITZ!App Fon und Anrufliste*.
  * Stelle sicher, dass TR-064 in der FRITZ!Box aktiv ist (*Heimnetz → Netzwerk → Netzwerkeinstellungen → Zugriff für Anwendungen zulassen*).
* Das Telefonbuch wird alle **6 Stunden** synchronisiert und lokal in `.storage/chatassistant.phonebook` zwischengespeichert, sodass Namen auch bei einem Neustart oder ohne FRITZ!Box-Antwort erhalten bleiben.
* Gleicht die FRITZ!Box Google- oder iCloud-Kontakte ab, stehen diese automatisch mit zur Verfügung.
* **Ohne FRITZ!Box-Telefonbuch:** Trage eine **CardDAV-URL** mit Benutzer und Passwort ein, z. B. `https://contacts.icloud.com` (iCloud mit App-Passwort) oder einen Nextcloud- bzw. Synology-CardDAV-Link. Nimm die Adresse mit `https://`: Die Zugangsdaten gehen nur an den eingetragenen Server, eine Umleitung von `http://` auf `https://` wird deshalb abgelehnt. Bei iCloud darf der Abruf auf andere iCloud-Server wechseln.

FRITZ!Box und CardDAV teilen sich die Grenze von 5.000 Kontakten.

## Bedienung im Alltag

* **Eingehende Anrufe:** Alle geöffneten Karten zeigen Name und Rufnummer. Pro Browser-Tab meldet sich eine Karte an. Du kannst den Anruf in jeder Karte bedienen. *Nicht stören* lehnt ab, *Lautlos* klingelt stumm. Dazu erfolgen Handy-Push (**Öffnen** / **Ablehnen**), optionale Echo-Ansage und ein Eintrag im Anrufbuch. Bleibt ein Anruf unbeantwortet, erscheint ein Push mit **Zurückrufen**.
* **Ausgehende Anrufe (Reiter „Telefon“):** Klassisches Wählfeld, Suche nach Name oder Ziffern im Telefonbuch (Enter / *Anrufen* wählt den ersten Treffer), Liste der letzten Festnetz-Anrufe zum direkten Rückruf sowie der **Echo-Test (`*43`)** zum Testen von Mikrofon und Ton ohne FRITZ!Box.
* **Im Gespräch:** Stummschalten, **DTMF-Tastatur** für Tonwahl (z. B. bei Sprachmenüs), Auflegen und auf Wunsch **Protokoll**. Die Festnetz-Mitschrift schreibt nur Text mit `Ich`/`Gegenstelle`; der verpflichtende Hinweis fragt nach vorheriger Zustimmung der Gegenseite. Kein Gesprächsaudio wird gespeichert.
* **Eigener Klingelton:** Unter **⚙️ Einstellungen → Anrufe & Ton → Mikrofon & Ton** wählst du für das **Festnetz** einen eigenen Klingelton (getrennt von Hausanrufen), inklusive selbst hochgeladener Audiodateien.
* **Auto-Reconnect:** Kehrt die Companion-App aus dem Hintergrund zurück, holt sich die Karte automatisch frische Anmeldedaten.
- **Anruf halten oder weiterleiten.** Über **Halten** pausierst du den Anruf. Über **Weiterleiten** gibst du ihn an eine andere erreichbare lokale Station mit Zugang zur Telefon-App weiter.
- **Zwei Leitungen.** Richte einen optionalen zweiten SIP-Anbieter über die App-Optionen `sip2_*` ein. Im Reiter **Telefon** wählst du über **Leitung**, über welche Leitung du anrufst.

- **Verpasste Anrufe.** Der Reiter **Telefon** zählt verpasste Anrufe aus höchstens sieben Tagen. Öffnen setzt die Zahl für dein Profil auf allen Geräten zurück.

## Telefon-Türsteher

Nimmt niemand ab, kann ein Assistent rangehen. Er fragt den Anrufer nach Name und Anliegen und schickt dir eine kurze Zusammenfassung. Ab Werk ist das aus.

> ⚖️ **Prüfe vor dem Einschalten selbst, ob du das bei dir verwenden darfst.** In Deutschland ist das heimliche Aufnehmen von Gesprächen strafbar (§ 201 StGB). Der Türsteher sagt deshalb immer zuerst, was passiert, und ChatAssistant speichert keinen Ton. Ob das in deinem Fall reicht, können wir nicht beurteilen. Diese Seite ist keine Rechtsberatung.

**So läuft ein Anruf ab**

1. Zuerst klingeln alle Karten und Telefone wie immer.
2. Nach 25 Sekunden ohne Annahme geht der Assistent ran. Er sagt, dass er ein automatischer Assistent ist, dass das Gesagte in Text umgewandelt und weitergegeben wird und dass man einfach auflegen kann.
3. Erst nach dem Ton hört er zu. Was vorher gesagt wird, wird nicht ausgewertet.
4. Fehlen Name oder Anliegen, fragt er einmal nach. Nach gut zwei Minuten ist in jedem Fall Schluss.
5. Du bekommst einen Push mit der Zusammenfassung und **Zurückrufen**. Im Anrufbuch steht der Anruf als verpasst, mit der Zusammenfassung dazu. Wird ChatAssistant mitten im Gespräch neu geladen, zum Beispiel weil du Einstellungen speicherst, kann dort stattdessen der bis dahin erkannte Text stehen, höchstens 200 Zeichen.

Eindeutige Werbung beendet er höflich. Sie steht nur im Anrufbuch, ohne Push. Im Zweifel bekommst du die Nachricht. Die KI kann sich irren, verlass dich bei wichtigen Anrufen also nicht allein auf die Zusammenfassung.

**Einrichten**

1. Installiere die aktuelle Version der App **Telefon (ChatAssistant)**. Sie muss auf demselben Home Assistant laufen (Adresse `127.0.0.1`).
2. Lege unter **Einstellungen → Sprachassistenten** einen Assistenten auf Deutsch oder Englisch an, mit Spracherkennung, Stimme und einer KI. Die KI darf **keine Geräte steuern**.
3. Öffne die Optionen von ChatAssistant, dann **🤵 Telefon-Türsteher**. Wähle den Assistenten, lies die Hinweise und bestätige sie.
4. Ruf dich einmal von einer Nummer an, die nicht im Telefonbuch steht, und hör dir die Ansage an.

**Gut zu wissen**

- Nummern aus dem Telefonbuch klingeln immer nur. Kommt der Name von einem SIP-Anbieter, zählt er nicht, denn den kann jeder frei wählen.
- Läuft Spracherkennung, Stimme oder KI nicht nachweislich bei dir zu Hause, geht das Gesprochene an diesen Dienst. Die Ansage sagt das dann dazu.
- Geht der Assistent ran, hören alle anderen Telefone auf zu klingeln. Der Anrufer zahlt wie bei einem Anrufbeantworter.
- Hat die FRITZ!Box einen eigenen Anrufbeantworter, stell ihn auf eine längere Zeit ein. Sonst ist er schneller.
- Er nimmt einen Anruf zur Zeit an und höchstens 20 in 24 Stunden. Steht keine Stimme bereit, klingelt es einfach weiter.
- Den Push bekommst du nur, wenn unter **📱 Push aufs Handy** Handys gewählt und verpasste Anrufe eingeschaltet sind. Mit anonymen Benachrichtigungen stehen Nummer und Anliegen nicht darin.

## Interne Assist-Nebenstelle (`*44`)

[Schritt für Schritt einrichten und testen](Assist-Nebenstelle) – mit SIP-Kontodaten, Fehlersuche und Checkliste.

Die Nebenstelle ist ab Werk aus und funktioniert ohne offene Karte. Nach dem Einschalten hörst du zunächst ein Echo. Mit einer eigenen Assist-Pipeline kannst du stattdessen kurze Fragen stellen. Jeder Anruf dauert höchstens 30 Sekunden.

**Über die FRITZ!Box und beide Amtsleitungen bleibt Assist gesperrt.** Interne und externe Rufe können dort gleich aussehen. Auch die angezeigte Nummer ist kein Nachweis. Beide Leitungen klingeln wie gewohnt.

1. Nutze die Telefon-App auf demselben HA-System mit der App-Adresse `127.0.0.1` in ChatAssistant. Lass `listen_lan` und `debug` aus.
2. Aktiviere in der App `assist_enabled` und setze für `assist_password` ein eigenes zufälliges Passwort mit mindestens 20 Zeichen aus `A–Z a–z 0–9 _ -`. Bei ungültigem Passwort, aktiviertem LAN-Zugriff auf AMI oder Debug bleibt der Zugang gesperrt. Übernimm die Optionen durch Neustart der App.
3. Melde ein internes SIP-Telefon direkt mit dem Konto `caassist` und diesem Passwort an der lokalen Adresse der App an (UDP 5070, G.711). Nutze dafür ein vertrauenswürdiges privates IPv4-Netz ohne Portfreigabe. SIP und RTP sind hier unverschlüsselt. Richte keine Rufumleitung von außen auf dieses Konto ein.
4. Wähle auf diesem Konto `*44` und spiele einen Testton ein. Beim Auflegen oder Neuladen endet die Verbindung. Für jeden Ruf öffnet ChatAssistant kurz einen eigenen Loopback-Port und übergibt Asterisk über die angemeldete AMI-Verbindung eine einmalige AudioSocket-Kennung.

### Lokale Fragen am Hörer

1. Richte unter **Einstellungen → Sprachassistenten** genau einen Assistenten mit dem Namen `*44` ein. Der Name schaltet den Dialog ab dem nächsten Anruf ein. Zum Echotest zurückkehren kannst du durch Umbenennen.
2. Wähle für Spracherkennung und Ausgabe lokale Wyoming-Dienste (z. B. Whisper und Piper) und für die Unterhaltung einen lokalen Ollama-Agenten ohne Werkzeuge oder HA-Steuerung. Verwende ein heruntergeladenes Modell und deaktiviere Cloud-Funktionen auf dem Server. Verwende private IP-Adressen, Loopback oder für die Wyoming-Apps `core-whisper`, `core-speech-to-phrase` und `core-piper`. Nutze nur vertrauenswürdige lokale Dienste, die selbst keine Inhalte weiterleiten oder protokollieren.
3. Wähle `*44` und warte den gesprochenen Hinweis ab. Stelle eine Frage (maximal acht Sekunden) und mache eine kurze Pause. Nur am Hörer hörst du die Antwort. Du kannst direkt die nächste Frage stellen und damit die Antwort unterbrechen. Jede Frage wird ohne den bisherigen Gesprächsverlauf bearbeitet.

Bei mehrdeutiger Zuordnung, fehlender lokaler Engine oder ungeeignetem Modell endet der Anruf ohne Cloud-Ausweichweg. ChatAssistant speichert das Gespräch nicht und gibt weder Fragen noch Antworten über Telefonereignisse oder Logs aus. Auflegen beendet die Verarbeitung.

### Sonnenstand per Telefontaste

Der Kurzbefehl ist ab Werk aus. Er liest ausschließlich den Zustand von `sun.sun` und sagt am Hörer an, ob die Sonne über oder unter dem Horizont steht oder der Zustand unbekannt ist. Türöffnen, andere Entitäten und Dienstaufrufe sind gesperrt.

1. Nutze die oben beschriebene lokale `*44`-Pipeline und die Telefon-App mit DTMF-Unterstützung. Stelle am SIP-Telefon DTMF nach RFC 4733 ein.
2. Lege in der `secrets.yaml` von Home Assistant den Schlüssel `chatassistant_sun_pin` mit einer eigenen zufälligen sechsstelligen PIN in Anführungszeichen an. Verwende diese PIN nirgendwo sonst. Wer den unverschlüsselten RTP-Verkehr im Netz mitlesen kann, kann auch die Tasten erkennen. Entferne den Schlüssel zum Abschalten. Änderungen gelten ab dem nächsten Anruf.
3. Wähle `*44` und warte den Hinweis ab. Gib vor der ersten Sprachfrage die sechs Ziffern und direkt danach `*1#` ein. Ab der ersten Taste hast du zehn Sekunden. Pro Anruf gibt es einen Versuch. Lege nach der Ansage auf.

Unvollständige, ungültige oder verspätete Eingaben bleiben ohne Antwort. Nach drei falschen PINs ist die Abfrage fünf Minuten für die gesamte Nebenstelle gesperrt, auch bei parallelen und neuen Anrufen. Die Sperre gilt bis zum Ablauf oder bis die Integration neu geladen wird. Sprachfragen bleiben bei einem neuen Anruf möglich.

## Sensoren & Automationen

* **`binary_sensor.chatassistant_hub_festnetz_verbunden`** (`phone_connected`): `on`, wenn die App verbunden und mindestens eine SIP-Leitung (FRITZ!Box oder Anbieter) registriert ist. Attribute: `app_connected`, `registered`, `error`, `calls`, `phonebook_contacts`, `phonebook_error`.
* **`chatassistant_phone_event`:** Bus-Ereignis für eigene Automationen (z. B. Fernseher stumm bei Anruf) – Details unter [Dienste & Ereignisse](Dienste-und-Ereignisse#chatassistant_phone_event).

## Sicherheit & Ports

Die App nutzt `host_network: true`, bindet aber SIP (`5070/UDP`), WebSocket (`8188`), AMI (`5038`) und RTP (`10000–10200`) nur an das lokale Loopback-Interface, solange `listen_lan` ausgeschaltet ist. Gib diese Ports niemals ins Internet frei. Die Karten erhalten nur ein aus `secret` abgeleitetes temporäres Passwort; das eigentliche Geheimnis verlässt Home Assistant nicht.

## Fehlerbehebung

Mit **↻** im Reiter **Telefon** startest du die Anmeldung sofort neu. Lehnt die App das Geheimnis ab, folge in Home Assistant der Aufforderung zur erneuten Anmeldung.

Bleibt **Telefon** bei **Verbindet …**, prüfe App-Status, Adresse, Ports und das gemeinsame Geheimnis. Ist die App verbunden, aber eine Leitung registriert sich nicht, prüfe die Anbieter-Einstellungen und Zugangsdaten. Wenn unterwegs nach dem Verbindungsaufbau der Ton fehlt, prüfe TURN wie in der [Fehlerbehebung](Fehlerbehebung-und-FAQ) beschrieben.
