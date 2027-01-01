🏠 [Start](Home) · 🇬🇧 [English version](Doorbell)

Klingelt es, zeigt jede offene ChatAssistant-Station sofort das Kamerabild, auf Wunsch auf jeder Home-Assistant-Seite. Handys mit der Companion-App bekommen eine Push mit Bild, auch wenn die App zu ist. Du wählst den Türöffner aus und bestätigst vor dem Öffnen.

## Klingelbilder

**Beim Klingeln ein Bild aufnehmen** ist pro Klingel ausgeschaltet. Aktiviere es nur für den eigenen Eingang. ChatAssistant wartet bis zu 45 Sekunden auf ein seit dem Klingeln aktualisiertes Ereignisbild oder eine Änderung des Kamerabilds. Home Assistant kann ein gespeichertes Bild ohne Zeitstempel liefern. Das erste Kamerabild dient daher nur zum Vergleich. Unveränderte Bilder werden verworfen. In der Klingelhistorie können nur Administratoren Bilder öffnen und löschen sowie den Grund für ein fehlendes Bild sehen. Während der Aufnahme aktualisiert sich die Historie automatisch. Für alle Klingeln zusammen bleiben bis zu 50 Bilder im privaten Speicher. Die Aufbewahrungsdauer für Schnappschüsse gilt auch hier, das Limit für Anrufbilder bleibt getrennt.

**Klingelnachricht** bleibt ohne Empfänger aus. Gib unter **Konfigurieren → Messenger → Kontakte für Automationen** die gewünschten Chats frei. Wähle sie dann im Klingelprofil unter **Messenger-Kontakte beim Klingeln** aus. Nach einem Kontowechsel wiederholst du beide Schritte. Im Text stehen `{doorbell}` für den Namen, `{time}` für die Ortszeit, `{person}` für die erkannte Anrede und `{visitor}` für die letzte bereits bekannte Aussage aus dem Türdialog mit Zustimmung zur Abschrift. Unbekannte Werte bleiben leer. Die Pause beginnt, sobald ein Klingeln die Versandbedingungen erfüllt. Sie beträgt anfangs 60 Sekunden pro Klingel und gilt auch nach einem Neuladen der Integration oder einem fehlgeschlagenen Versand. ChatAssistant prüft jede ausgewählte Person und jedes Gruppenmitglied beim Klingeln und erneut vor jedem Versand. Anwesenheit und unbekannter Status verhindern den Versand. Gleiche Start- und Endzeiten erlauben den ganzen Tag, auch Zeitfenster über Mitternacht sind möglich.

**Anmelde-Link zur Türansicht hinzufügen** ist je Klingel ausgeschaltet. Speichere zuerst einen Türöffner und öffne das Profil erneut. Bei freigegebenen Messenger-Kontakten kannst du den Link aktivieren. Damit erhalten der Messenger und der Chat die externe Home-Assistant-Adresse sowie die Kennungen von Tür und Klingelereignis. Ohne externe URL bleibt die Nachricht ohne Link. Der Link enthält kein Token und erteilt keine Rechte. Nach der Anmeldung siehst du bei entsprechender Berechtigung das Livebild. Wenn der Eintrag noch verfügbar ist, öffnet sich die Tabelle mit dem markierten Klingeln. Auch nach Ablauf des Klingelns gelten die üblichen Regeln der Türansicht. Zum Öffnen brauchst du die Türberechtigung und musst „Tür öffnen“ bestätigen.

Pro ausgewähltem Chat gibt es einen Sendeversuch. Bei aktivierter Aufnahme wird der Text zur Bildunterschrift. Fehlt das Bild nach 15 Sekunden oder unterstützt der Dienst keine Bildunterschriften, geht nur Text raus. Ein späteres Bild kann noch in der Historie und in der ursprünglichen Handy-Benachrichtigung erscheinen. Der Chat erhält keine zweite Nachricht. Ein neues Klingeln an derselben Tür beendet das Warten auf das vorige Bild. Beim Testklingeln entfallen Aufnahme und Chatversand. Die Bedingungen für Chats ändern nichts an der Aufnahme und den Handy-Benachrichtigungen.

## Einrichten

### Kamera mit einzelnen Bausteinen als Türklingel nutzen

1. Öffne **Konfigurieren → Hausfunk & Karte → Kameras**. Füge eine Kamera hinzu oder bearbeite sie. Schalte **Als Türklingel verwenden** ein. Ab Werk ist die Option aus.
2. Wähle den Klingelknopf und bei Bedarf Türöffner, lokale Stationen und Handys. Ohne Stationsauswahl klingelt es auf allen lokalen Stationen. Ohne Handyauswahl bleibt Push aus. Nutzt bereits ein Profil die Kamera, prüfe **Vorhandenes Profil verknüpfen**. Beim Profilwechsel siehst du vor dem Speichern die Einstellungen des gewählten Profils.
3. Speichern aktiviert das Profil. Kamera und Klingel teilen sich einen Reiter. Du kannst weiterhin über die eingerichtete Kamera sprechen und die gewählte Stimme nutzen. Ereignisfilter, Messenger-Versand und weitere Einstellungen findest du unter **Türassistent**. Beide Formulare bearbeiten dasselbe Profil.

Schaltest du die Option aus, wird das Profil deaktiviert. Der Kamera-Reiter und die gespeicherten Einstellungen bleiben erhalten. Entfernst du den Reiter, wird nur ein im Kameraformular erstelltes Profil gelöscht. Ein zuvor vorhandenes Profil bleibt bestehen.

Schalter und Schalter-Helfer klingeln nur beim Wechsel von Aus auf Ein. Beim Start, beim Wiederherstellen eines Zustands und bei der Rückkehr aus „unbekannt“ oder „nicht verfügbar“ bleiben sie stumm. Tasten und Helfer-Tasten mit dem Zustand „unbekannt“ klingeln schon beim ersten Druck.

**Türöffner.** Eine Taste oder Helfer-Taste wird einmal gedrückt. Ein Schalter bleibt 1–10 Sekunden an (Standard 3). Erneutes Drücken ändert die Dauer nicht. Auch bei Verbindungsabbruch, Neuladen, Entladen, Herunterfahren oder Fehlern beim Einschalten versucht der Server abzuschalten. Prüfe nach drei fehlgeschlagenen Versuchen sofort die Tür. **Stelle nach Möglichkeit einen Hardware-Impuls direkt im Gerät ein. Nach einem Absturz kann Home Assistant den Schalter nicht mehr ausschalten.** Öffnen per Push geht nur mit einem Skript. Verwende ein Öffnerskript nie zur Stream-Vorbereitung.

### In der Karte einrichten

Jede Kamera in Home Assistant kann zur Türklingel werden, auch ohne eigene Klingeltaste. Öffne als Administrator in der Karte **Einstellungen → Türklingel → Türklingel mit Kamera → Einrichten**:

1. **Kamera.** Kameras mit erkannter Klingeltaste stehen oben.
2. **Klingel.** Nimm die erkannte Taste, einen anderen Knopf aus Home Assistant oder nur einen Knopf in der Karte. Meldet eine Taste mehrere Ereignisarten, zum Beispiel Klingeln und Bewegung, wähle unter **Klingelt bei** die passende aus.
3. **Türöffner.** Wähle ein Schloss, ein Skript oder keinen.
4. **Test.** Vergib einen Namen, wähle die Geräte und tippe auf **Testklingeln**. Erst **Fertig** speichert. Dabei lädt ChatAssistant kurz neu, laufende Gespräche enden.

Eine Fernbedienung ohne eigene Entität klingelt über eine Automation: Lege in Home Assistant eine Helfer-Taste (`input_button`) an, lass die Automation sie drücken und wähle sie in Schritt 2 aus.

### Klingelknopf in der Karte

Der Knopf **Klingeln** erscheint im Kamera-Reiter und ist ab Werk aus. Klingeln kann jeder angemeldete Benutzer, der die Kamera sehen darf und auf dessen Gerät die Türklingel erscheint, höchstens einmal in zehn Sekunden. Das Gerät, auf dem geklingelt wird, zeigt kein Klingelfenster. In der Kameraansicht dieser Türklingel gibt es keinen Türöffner, auf den anderen Geräten steht er im Klingelfenster. Öffnen lässt sich die Tür nur nach dem Klingeln, bis zu drei Minuten lang oder solange der Türassistent mit dem Besuch spricht. Das Gerät, auf dem zuletzt geklingelt wurde, kann es nie. Ist die Klingeldauer länger als drei Minuten, gilt sie.

> [!IMPORTANT]
> Hängt ein Tablet draußen, gib ihm ein eigenes Benutzerkonto, das keinen Türöffner bedienen darf, und sperre es in einen Kioskmodus.

### Schloss als Türöffner

Ein Schloss (`lock.*`) wird aufgeschlossen. Kann es die Tür auch aufziehen, stellst du das in Schritt 3 ein. Die Karte fragt vorher nach, und Home Assistant prüft, ob du das Schloss bedienen darfst. In der Push-Nachricht gibt es dafür keinen Knopf. Schlösser, die einen Code verlangen, werden nicht unterstützt.

### Alle Felder

Push, Klingeldauer, Eufy und Türassistent stellst du im Profil ein. Unter **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → 🚪 Türassistent → 🔔 Klingeln und Betriebsart** legst du pro Türklingel ein Profil an. Prüfe die vorgeschlagene Kamera, den Klingelknopf und das Ereignisbild unter **Erweitert**. Alle Felder stehen unter [Einstellungen → Türassistent](Einstellungen#7--klingeln-und-betriebsart-doorbell).

## Overlay in der Karte und auf allen Seiten

* Als Klingelsignal sind `event.*`, `binary_sensor.*`, `button.*`, `input_button.*`, `switch.*` und `input_boolean.*` möglich. Beim Signal öffnen die ausgewählten verbundenen lokalen
  ChatAssistant-Stationen sofort das Overlay.
* Das letzte Ereignisbild bzw. der Kamera-Proxy erscheint zuerst; danach schaltet
  der go2rtc-WebRTC/MSE-Player nach dem ersten wirklich decodierten Frame auf
  Livevideo um.
* Bei Eufy nutzt ChatAssistant einen laufenden Stream mit. Ist die Kamera inaktiv, startet beim Klingeln der P2P-Stream. Hängt ein Stream, startet ChatAssistant ihn einmal neu. Bricht die Verbindung zur Eufy-App ab, versucht ChatAssistant, die Integration neu zu laden, höchstens einmal in zehn Minuten.
* Die Livequelle ist standardmäßig die Home-Assistant-`camera.*`; go2rtc bleibt
  als optionaler Advanced-Schnellpfad verfügbar.
* **Tür öffnen** verlangt genau eine Bestätigung und ruft anschließend nur den
  gewählten Türöffner auf. Das rohe Relais bzw. `switch.*` wird an die Karte
  nicht weitergegeben.
* Läuft bereits eine Hauskonferenz oder ein Festnetzgespräch, erscheint die
  Türklingel kompakt im persistenten Dock; der laufende Anruf bleibt bestehen.
* Mehrere gleichzeitige Klingeln bleiben getrennt und erscheinen als Profil-Tabs;
  das Öffnen bleibt immer an die gewählte Türklingel gebunden.
* **🧪 Experimentell** · Öffne in der Karte **Einstellungen → Anrufe & Ton → Auf allen HA-Seiten**. Aktiviere **Auf diesem Gerät einschalten** und **Türklingel**. Dann siehst du die Einblendung auch auf HA-Seiten ohne Karte, sofern die Integration das erlaubt. Die Einstellung gilt pro Gerät und ist ab Werk aus.
* Wenn ein optionaler go2rtc-Stream fehlschlägt, versucht der Player nach kurzer
  Posterphase automatisch die direkte `camera.*`-Entität.
* Bei vollständig geschlossener Companion App gibt es kein Live-Overlay. Dafür
  gibt es [Push aufs Handy](#push-aufs-handy-companion-app) im Profil.
* Keine zusätzliche Aufnahme: Poster und Video bleiben auf dem
  Home-Assistant-/go2rtc-Pfad.

**Standbild · aktualisiert alle 2 s** bedeutet, dass die Karte Einzelbilder nachlädt. Erst **Live** steht für laufendes Video. Tippe auf die Anzeige für eine kurze Diagnose.

## KI-Türassistent

**🧪 Experimentell** · Ab Werk aus. Im Klingelprofil wählst du unter **Wer antwortet beim Klingeln?**, wer mit dem Besuch spricht:

* **Klassische KI (Station).** Eine Station an der Tür spricht mit ihrem Mikrofon und Lautsprecher. Assist-Pipeline, öffentliche Antworten und Besuchsarten stehen unter **Konfigurieren → 🚪 Türassistent → 🤖 Klassische KI (Station)**. [Einrichtung und Besuchsarten](Einstellungen#besuchsarten)
* **Die Klingel antwortet selbst.** Eine Eufy-Klingel fragt selbst nach dem Anliegen. [Autonomer Türassistent](Autonomer-Türassistent)

Bei der klassischen KI tippst du beim Klingeln an der Station an der Tür auf **KI übernimmt**. Oder du wählst in den Optionen eine Station, die nach 15 Sekunden von selbst übernimmt. Dort muss die Karte geöffnet bleiben und Mikrofon und Lautsprecher nutzen dürfen. Der Assistent stellt sich vor und öffnet nie die Tür. Du kannst die Besuchsart über der Mitschrift korrigieren.

Freigegebene Bewohner können per Telegram mit Kurztexten oder einer eigenen Antwort eingreifen. Ein Foto ist optional. Zum Gegensprechen tippe während des KI-Gesprächs an einer zweiten berechtigten Admin-Station auf **Annehmen**. Damit enden KI und Mitschrift. Wechsle zwischen **Sprechen** und **Zuhören**.

## Kamera-Reiter

1. Öffne als Administrator **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → 🏠 Hausfunk & Karte → Kameras**. Füge eine `camera.*`-Entität hinzu und gib dem Reiter einen Namen. Wenn du go2rtc verwendest, kannst du dessen Stream-Namen eintragen. Im selben Menü bearbeitest oder entfernst du eine Kamera.
2. Tippe in der Karte auf das Kamerasymbol. Türklingelprofile mit Kamera erscheinen ebenfalls als Reiter. Ein Türklingel-Reiter zeigt die letzten Klingelereignisse und den Push-Status. Ist ein Türöffner eingerichtet, fragt die Karte vor dem Öffnen nach.
3. Nutze **Live**, **Zuhören** oder Vollbild im Player. Das Livebild pausiert nach der unter **Einstellungen → Gerät → Livebild läuft** gewählten Dauer (Standard zwei Minuten, zehn Minuten oder solange die Ansicht offen ist) oder wenn du die Ansicht verlässt. Starte es mit der Wiedergabetaste erneut.
4. Um den Reiter nur an einem Gerät auszublenden, wähle in der Karte **Einstellungen → Gerät → Kameras** und tippe bei der Kamera auf **Ausblenden**.

**Zuhören** schaltet den Kameraton ein. Mit **Sprechen** kannst du auch ohne vorheriges Klingeln zur Tür sprechen. Tippe auf **Stoppen**, um dein Mikrofon auszuschalten. Beim Verlassen oder Pausieren der Ansicht endet die Übertragung ebenfalls.

Wo deine Stimme herauskommt, hängt von der Klingel ab. **Sprechen** erscheint nur für Administratoren mit Mikrofonzugriff.

* **Eufy-Klingel.** Trage im Klingelprofil das Herstellerprofil Eufy, die **Eufy-WS-URL** und die Seriennummer ein. Dann sprichst und hörst du direkt über die Klingel, in der Kameraansicht und beim Klingeln. Eine Station an der Tür brauchst du nicht. Schalte **Halb-Duplex** ein, wenn es hallt. Mit einer Assist-Pipeline im Profil gibt es zusätzlich **Kurzantworten**, die die Klingel vorliest.
* **Andere Klingeln.** Der klassische KI-Assistent muss eingeschaltet und die Admin-Station für die automatische Übernahme verbunden sein. Du sprichst von einer zweiten Admin-Station aus. Beide müssen für das Klingelprofil freigegeben sein. Die Türstation braucht eine offene Karte mit erlaubter Tonwiedergabe. Die Sprache kommt aus ihrem Lautsprecher, ihr Mikrofon bleibt aus. Ein laufendes Türgespräch hat Vorrang.

**Letzte Klingel-Ereignisse** zeigt zunächst nur die Anzahl. Tippe auf die Überschrift, um die Tabelle zu öffnen. Die Karte merkt sich die Auswahl pro Gerät und Klingel. Die neuesten Einträge stehen oben, gruppiert nach Tag. Jede Zeile enthält ein Klingeln und die zugehörigen Push-Ergebnisse.

* **Stationen** zählt die offenen ChatAssistant-Stationen, an die das Ereignis gesendet wurde. Passive Einträge im Geräteverzeichnis und Push-Ziele zählen nicht mit.
* **Push** zeigt je Ziel die Übergabe an Home Assistant. Auch bei **0** Stationen kann dort **Übergeben** stehen. Ob das Handy die Nachricht angezeigt hat, erfährt die Karte nicht. Ein Strich bedeutet, dass kein zugehöriges Push-Ergebnis vorliegt.
* **Push und Chats** zeigt zusätzlich das Ergebnis je Chat in der Reihenfolge im Profil. Tippe als Administrator auf das Vorschaubild, um es zu vergrößern oder zu löschen. Bereits versandte Kopien bleiben erhalten.

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_doorbell_popup_desktop.png" alt="Pop-up beim Klingeln mit Livebild der Haustür und Knopf zum Öffnen der Tür" width="640">
<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_doorbell_popup_mobile.png" alt="Pop-up beim Klingeln auf einem Handy" width="300">

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_camera_desktop.png" alt="Türklingel-Reiter mit Kamera und letzten Klingelereignissen am Desktop" width="640">
<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/doc_camera_mobile.png" alt="Türklingelkamera und Bedienelemente auf einem Handy" width="300">

## An der Tür übersetzen

**🧪 Experimentell** · Ab Werk aus, nur für Eufy-Klingeln und Administratoren. Spricht zum Beispiel ein Paketbote kein Deutsch, liest du auf Deutsch, was er sagt, und antwortest auf Deutsch. Er hört die Antwort in seiner Sprache.

**Einschalten:** Setze im Klingelprofil den Haken bei **An der Tür übersetzen**. Herstellerprofil Eufy, **Eufy-WS-URL**, Seriennummer und eine Assist-Pipeline müssen eingetragen sein.

**Benutzen:** Tippe im Klingelfenster oder in der Kameraansicht auf **Übersetzen** und wähle die Sprache.

1. Die Tür sagt dem Besuch in seiner Sprache, dass automatisch übersetzt wird. Erst danach hört sie zu.
2. Was er sagt, steht groß auf Deutsch da, das Original klein darunter.
3. Antworte mit einem fertigen Satz, tippe eine Antwort oder tippe auf **Deutsch sprechen** und danach auf **Fertig, übersetzen**. Eine Aufnahme ist höchstens 15 Sekunden lang.

Es spricht immer nur eine Seite. Während die Tür spricht, hört sie nicht zu. Sagt der Besuch etwa eine Minute nichts, pausiert das Zuhören, bis du auf **Weiter zuhören** tippst. Nach fünf Minuten endet das Gespräch. Übersetzen kann immer nur ein Gerät.

| Was du brauchst | Fertige Sätze | Frei antworten | Besuch verstehen |
|---|---|---|---|
| Stimme der Assist-Pipeline in dieser Sprache | ja | ja | ja |
| KI unter **Übersetzung** | nein | ja | ja |
| Spracherkennung der Pipeline in dieser Sprache | nein | nein | ja |

Fertige Sätze liegen auf Deutsch, Englisch, Polnisch, Türkisch, Rumänisch, Ukrainisch und Russisch bei. Mit einer KI kommen weitere Sprachen dazu. Steht **(nur Ansagen)** neben einer Sprache, kann die Tür sie sprechen, aber nicht verstehen. Die Sprache wird nicht automatisch erkannt.

> [!NOTE]
> 🌍 Bei Cloud-Diensten verlassen Ton und Text das Haus: Spracherkennung und Stimme kommen aus der Assist-Pipeline, die Übersetzung von der gewählten KI. ChatAssistant speichert davon nichts. Automatische Übersetzungen können falsch sein. Der Besuch kann damit nichts auslösen, die Tür öffnest nur du.

## Push aufs Handy (Companion-App)

Ein Profil kann Handys mit der Home-Assistant-App benachrichtigen. Die Push kommt auch an, wenn die App geschlossen oder keine Home-Assistant-Seite offen ist, also genau dann, wenn kein Overlay erscheinen kann.

* Mit **Beim Klingeln ein Bild aufnehmen** geht die Meldung sofort ohne Bild direkt an die registrierte Companion-App. Jedes Handy braucht dafür einen eindeutigen Gerätenamen. Sobald das Bild bereit ist, fordert ChatAssistant eine lautlose Aktualisierung derselben Meldung an. Die App braucht zum Laden des Bildes Administratorrechte.
* Ohne diese Option zeigt die Meldung das Ereignisbild, beim langen Drücken die Live-Kamera, und kommt auf dem iPhone als zeitkritisch auch im Fokus-Modus durch.
* **Ansehen** öffnet Home Assistant, wo das Overlay noch läuft.
* Optional gibt es einen Knopf **Tür öffnen**. Er braucht ein Türöffner-Skript im Profil, das Handy verlangt vorher Entsperren, und er wirkt nur, solange es klingelt (höchstens 3 Minuten). Ab Werk aus.
* Einstellen im Profil: **Push aufs Handy (Companion-App)** und **Knopf „Tür öffnen“ in der Push-Nachricht**.

> [!NOTE]
> 🌍 Verlässt das Haus: Die Push läuft über Apple bzw. Google. Ohne Namen in der Nachricht: *Datenschutz → Echo-Ansagen & Push-Nachrichten anonymisieren*.

## QR-Klingel: klingeln ohne Klingel

Du hängst ein Schild mit QR-Code auf. Besucher scannen es mit der Handykamera und klingeln ohne App und Konto, mit oder ohne Bild. Antwortet niemand, können sie eine kurze Nachricht schreiben oder aufsprechen. Ab Werk ist die Funktion aus, eine Türklingel brauchst du dafür nicht.

> [!IMPORTANT]
> 🌍 Der QR-Code enthält die Internetadresse deines Home Assistant. Wer ihn scannt, findet damit auch die Anmeldeseite. Schalte vorher für alle Konten die **Zwei-Faktor-Anmeldung** ein (*Profil → Sicherheit*). Ein Foto des Schilds reicht, um von überall zu klingeln.

**Schild erstellen** (nur Administratoren):

1. Home Assistant muss aus dem Internet erreichbar sein, am besten über `https`. Ohne `https` geben Handys Mikrofon und Kamera nicht frei.
2. Öffne in der Karte **Einstellungen → Türklingel → QR-Klingel → Einrichten**.
3. Gib einen Namen ein, den Fremde sehen dürfen, und wähle, welche Geräte klingeln.
4. Lies die Hinweise, bestätige sie und tippe auf **Schild erstellen**. Danach kannst du es drucken oder als Bild speichern.

**Wenn es klingelt:** Die Karte zeigt den Namen des Schilds mit **Annehmen**, **Mit Bild annehmen** und **Ablehnen**. Handys bekommen eine Push, wenn du [Push für Anrufe](Anrufbuch-Statistik-und-Push) eingerichtet hast. Es gilt die Freigabe „Türklingel“ des Geräts. „Nicht stören“ und Lautlos wirken wie sonst auch. Einen Knopf zum Türöffnen gibt es hier bewusst nicht, denn der Besucher kann überall sein.

**Was Besucher erfahren:** nur den Namen auf dem Schild. Ob niemand da ist, jemand ablehnt oder „Nicht stören“ an ist, sieht für sie gleich aus. Nimmst du an, können sie deine öffentliche IP-Adresse sehen. Mit einem eigenen TURN-Server sehen sie nur dessen Adresse.

**Nachrichten** findest du im Reiter *Anrufe* unter **Nachrichten an der Tür**, sobald dort ein Besuch steht, und für Administratoren immer im Fenster der QR-Klingel. Sie werden so lange aufbewahrt wie das Anrufbuch.

**Wenn jemand stört:** **Pausieren** schaltet das Schild vorübergehend ab. **Neuer Code** macht alle gedruckten Schilder sofort ungültig, danach druckst du neu. Pro Schild sind 10 Klingelversuche in der Stunde möglich. Ist die Grenze erreicht, bekommst du einen Hinweis in Home Assistant.

## Ereignis für Automationen

Jedes angenommene Klingeln löst `chatassistant_doorbell_event` aus (`profile_id`, `profile_name`, `ring_entity`, `camera_entity` …), siehe [Dienste & Ereignisse](Dienste-und-Ereignisse#chatassistant_doorbell_event).

## Türklingel-Schnappschuss-Bridges (`telegram_bot` & `notify.*`)

Unabhängig von den Chat-Reitern lassen sich unter **Konfigurieren → 🌍 Freunde & Fernzugriff → Anruf-Meldungen über Home-Assistant-Dienste** automatische Besucherbenachrichtigungen einrichten:

* **Telegram Bridge (`telegram_bot`):** Sendet bei Klingelereignissen ein Foto aus `/config/chatassistant/snapshots/` (erfordert `allowlist_external_dirs: [/config/chatassistant]` in `configuration.yaml`) mit Inline-Buttons:
  * `[📦 Paket ablegen]` → Sendet Schnellantwort in den Stations-Chat
  * `[⏳ Gleich da]` → Sendet Schnellantwort in den Stations-Chat
  * `[🔓 Haustür öffnen]` → Löst `chatassistant_door_unlock_requested` aus *(funktioniert aus Sicherheitsgründen nur, wenn `telegram_chat_id` gesetzt ist!)*
  * `[🚫 Beenden]` → Beendet den Rufvorgang
  * Textantworten in Telegram erscheinen direkt im Anruf-Chat der Stationen mit blauem `✈️ Telegram`-Badge.
* **WhatsApp & Signal Bridges (`notify.whatsapp` / `notify.signal`):** Versenden Besucher-Schnappschüsse und Benachrichtigungen an hinterlegte Rufnummern.

## Fehlerbehebung

Bleibt ein Standbild stehen, starte **Live** und prüfe dieselbe Kamera in Home Assistant. Nutzt du go2rtc, prüfe den Stream-Namen und ob das Bild direkt in go2rtc läuft. Die Karte kann auf die Home-Assistant-Kamera zurückfallen.

Wenn das Overlay beim Klingeln ausbleibt, prüfe ein aktives Profil mit [`chatassistant.test_doorbell`](Dienste-und-Ereignisse#chatassistanttest_doorbell). Öffnet der Test das Overlay, prüfe die Auslöser-Entität und Klingelbedingungen des Profils.
