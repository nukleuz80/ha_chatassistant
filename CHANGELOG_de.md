# Versionshistorie & Changelog: ChatAssistant

Alle nennenswerten Änderungen an diesem Projekt werden in dieser Datei dokumentiert.
Die Geschichte vor 1.0.0 (private Entwicklungsphase) steht in [docs/archive](docs/archive/README.md).

---

## [1.1.0-rc.51] - 2027-01-02

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Hintergrundbilder für Chats:** Wähle ein Bild hinter deinen Chats, für alle oder für jeden Chat einzeln, und stelle ein, wie stark es durchscheint. Unter **Einstellungen → Chats → Hintergrund** oder in der Chat-Info. Die Bilder sind je Benutzer privat.
- **Benachrichtigungen zeigen den Messenger:** Jede Nachricht trägt ein kleines Symbol des Messengers, aus dem sie kommt. Facebook und PlayStation lassen sich jetzt auch für Benachrichtigungen auswählen.

### 🐛 Behoben
- **Messenger-Reiter verschwinden nicht mehr** nach einem Neuverbinden oder wenn die erste Messenger-Liste leer ankommt.
- **Ansagen über Reolink-Kameras:** Knacken, Stottern und Verzögerung bei gesprochenen Sätzen sollen verschwinden.
- **Autonomer Türassistent:** Ohne Türöffner fragt er nicht mehr, ob er die Tür öffnen soll.

---

## [1.1.0-rc.50] - 2027-01-01

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **Sprechen über Reolink-Kameras:** Knacken und Rauschen beim Live-Sprechen sollen verschwinden. Die Tonpakete warten nicht mehr einzeln auf die Kamera, das Handy nimmt in seiner eigenen Qualität auf, und die Stimme wird für den kleinen Lautsprecher aufbereitet.
- **Leise Kameramikrofone:** Der Türassistent erkennt bei ruhiger Umgebung auch leise Stimmen. Ein kurzes Knacken zählt nicht als Sprache.
- **Klingelformular:** Neun Felder unter „Erweitert“ haben wieder ihre Namen und Hilfetexte, darunter **Beim Klingeln ein Bild aufnehmen** (seit rc.45).

---

## [1.1.0-rc.49] - 2027-01-01

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Drei neue Bildschirmschoner fürs Babyphone:** In der **Dachshöhle** schlafen Dachs und Maus am warmen Ofen, vor dem **Tiefsee-Bullauge** ziehen Fische und Quallen vorbei, und in der **heißen Quelle** dösen zwei Äffchen. Alle ein bis zwei Minuten gibt es etwas Kleines zu entdecken.
- **Zwei neue Träume für die Traumgläser:** Roter Panda und Karussell, auch für die Traumglas-Post.
- **Livebild länger ansehen:** Unter **Einstellungen → Gerät → Livebild läuft** stellst du pro Gerät ein, ob das Livebild im Kamera-Reiter nach 2 Minuten, nach 10 Minuten oder gar nicht pausiert, solange die Ansicht offen ist. Wie bisher sind 2 Minuten voreingestellt.

### 🔧 Verbessert
- **Sprechen ohne Abbruch:** Das Livebild pausiert nicht mehr, während du über die Kamera sprichst. Ein vergessenes Mikrofon an der Türklingel schließt nach fünf Minuten.

---

## [1.1.0-rc.48] - 2026-12-31

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- 🧪 **Autonomer Türassistent für Kameras:** Der Assistent kann jetzt auch über Reolink-Kameras mit Besuchern sprechen, nicht nur über Eufy-Klingeln. Kameras mit Ton, aber ohne eigenen Lautsprecher, sprechen über einen `media_player` in der Nähe. Öffne **Konfigurieren → Türassistent**, bearbeite die Klingel und schalte unter **Erweitert** den Punkt **Kamera-Ton und Echo jetzt prüfen** ein. Dabei ist ein kurzer Testsatz an der Tür zu hören. Erst nach bestandener Prüfung lässt sich der autonome Betrieb einschalten. Ab Werk aus. Ein vollständiges Gespräch über eine echte Reolink-Kamera ist noch nicht getestet.
- **Klingeln geht vor:** Fallen Mikrofon oder Lautsprecher aus, klingelt es wie gewohnt.

---

## [1.1.0-rc.47] - 2026-12-31

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🔧 Verbessert
- **Flüssiger sprechen über Reolink-Kameras:** Vorgelesene Sätze sollen bei langsamem WLAN seltener gedehnt oder abgehackt klingen.
- **Kameraton messen:** Leise Stimmen werden auch nach einem lauten Geräusch erkannt. Die Messung zeigt zusätzlich, wie lange die Kamera zum Antworten braucht und wie lang der Satz eigentlich dauert.

---

## [1.1.0-rc.46] - 2026-12-31

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- 🧪 **Jede eingerichtete Kamera als Türklingel:** Schalte unter **Konfigurieren → Hausfunk & Karte → Kameras** bei der Kamera **Als Türklingel verwenden** ein. Danach wählst du Klingelknopf, Türöffner, Stationen und Handys. Kamera und Klingel teilen sich einen Reiter. Ab Werk aus.
- **Mehr Klingelknöpfe und Türöffner:** Auch Schalter und Schalter-Helfer können klingeln. Als Türöffner gehen jetzt zusätzlich Schalter, Tasten und Helfer-Tasten. Ein Schalter geht nach 1 bis 10 Sekunden von selbst wieder aus. Stelle den Impuls möglichst direkt im Gerät ein, denn nach einem Absturz kann Home Assistant den Schalter nicht mehr ausschalten.
- 🧪 **Anrufe zum Mitlesen:** Für Menschen mit Hörverlust zeigt die Karte große Untertitel und ein Lichtsignal beim Klingeln. Getippte Antworten werden vorgelesen. Du schaltest es unter **Einstellungen → Anrufe & Ton** je Konto und Browser ein. Andere Teilnehmer werden vorher um Zustimmung gebeten. Cloud-Sprachdienste erhalten Ton oder Text.

### 🔧 Verbessert
- **Kameraton messen:** Die Messung zeigt jetzt auch die Lautstärke des Kameramikrofons und erkennt leise Mikrofone besser.

---

## [1.1.0-rc.45] - 2026-12-31

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- 🧪 **Besuch live verfolgen:** Spricht der autonome Türassistent mit dem Besuch, zeigt das Klingelfenster Administratoren, ob er gerade spricht, zuhört oder nachdenkt. Du kannst das Gespräch dort übernehmen oder beenden. Was der Besuch sagt, erscheint nur, wenn er der Mitschrift zugestimmt hat.
- **Begrüßung ausprobieren:** Unter **Einstellungen → Türklingel** spielst du die Begrüßung an der Klingel ab, ohne zu klingeln.

### 🔧 Verbessert
- **Klingel einrichten:** Es stehen nur noch die wichtigsten Fragen vorn, alles Weitere liegt unter **Erweitert**. Deine Einstellungen bleiben erhalten.
- **Stand des Türassistenten:** Die Klingeln sind nach Betriebsart sortiert. Ist eine nicht bereit, steht dort der nächste nötige Schritt.
- **Antworten an der Tür** werden bei Eufy-Klingeln vorbereitet und sollen dadurch schneller kommen.
- **Nachricht des Besuchs:** Übernimmst du das Gespräch, bleibt eine gerade hinterlassene Nachricht erhalten.

### 🐛 Behoben
- **Nabu-Casa-Stimmen:** Mit einem Sprachassistenten über Home Assistant Cloud blieben Klingel und Kamera beim Sprechen stumm.

---

## [1.1.0-rc.44] - 2026-12-31

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- 🧪 **Mehrere Babyphone-Räume gleichzeitig:** Ein Gerät kann bis zu vier Räume zusammen ansehen und anhören. Jeder Raum hat eigenen Ton, Status und eine eigene Ausfallwarnung. Weitere Räume nimmst du in der Live-Ansicht dazu. Auf dem iPhone ist das noch nicht breit erprobt.
- **Kameraton messen:** Die neue Aktion **Kameraton für Türassistent messen** zeigt Administratoren, wie schnell eine Reolink-Kamera spricht, wie stark ihr Ton verzögert ist und wie lange das Echo nachläuft. Es wird nichts aufgenommen. Das ist die Vorbereitung für den autonomen Türassistenten an Kameras.

---

## [1.1.0-rc.43] - 2026-12-31

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Weinalarm mit Tasten und Bild:** Aus der Meldung heraus ansehen oder die Spieluhr starten und leiser stellen, auf Wunsch mit Kamerabild. Du schaltest es in der Live-Ansicht unter **Tasten und Kamerabild im Weinalarm** je Handy und Babyphone ein. Ab Werk aus.
- **Weinalarm durch Stumm und Fokus:** Jedes Konto legt selbst fest, ob erkanntes Weinen das stumme Handy übertönt. Auf dem iPhone ist auch die Lautstärke wählbar.
- **Babyphone-Meldungen nennen den Raum,** als Push und als Ansage auf Echo oder Xplora-Uhr. Sind Benachrichtigungen anonymisiert, bleibt der Name weg.

### 🔒 Sicherheit
- **Anrufverlauf:** Angaben eines Raumpartners zur Anrufart werden jetzt geprüft und im Verlauf nur noch als Text behandelt. Bitte aktualisieren, wenn du Räume mit anderen nutzt.

### 🔧 Verbessert
- **Durch die Kamera sprechen:** Getippte Sätze werden etwas langsamer gesprochen. Ein größerer Tonvorrat überbrückt kurze WLAN-Aussetzer.
- **Babyphone:** Die Einstellungen unter der Live-Ansicht stehen jetzt in einer einheitlichen Liste.

---

## [1.1.0-rc.42] - 2026-12-31

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Durch die Kamera sprechen:** Im Kamera-Reiter startet **Sprechen** das Mikrofon, erneutes Antippen beendet es. Alternativ schreibst du einen Satz, den die Kamera vorliest. Das geht mit Reolink-Kameras mit Lautsprecher, die in Home Assistant über die Integration **Reolink** eingebunden sind. Kommt das Bild aus einer anderen Integration, wählst du die Reolink-Kamera unter **Sprechen über** aus. Die Stimme für getippte Sätze ist wählbar.

---

## [1.1.0-rc.41] - 2026-12-31

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Facebook Messenger (Versuch):** Persönliche Facebook-Chats in einem eigenen Reiter lesen und beantworten, mit Fotos. Dafür ist die eigene Brücken-App nötig. Ab Werk aus.
- **Nachrichten aus Automationen:** Die Aktion `chatassistant.send_messenger_message` sendet Text, ein Kamerabild oder beides an WhatsApp, Telegram, Signal, Matrix, Discord und PlayStation. Nur an Chats, die du unter **Konfigurieren → Messenger → Kontakte für Automationen** freigibst.
- **Einmal-Text:** Passwörter und Ähnliches über **Plus → Einmal-Text** verschicken. Je nach Messenger lässt sich der Text nur einmal ansehen oder wird nach 1 bis 60 Minuten für alle gelöscht. Der Empfänger kann ihn trotzdem kopieren.
- **Türklingel:** Pro Klingel lässt sich ein Bild aufnehmen und zusammen mit einer Nachricht an ausgewählte Chats senden, höchstens eine Nachricht pro Klingeln und Chat. Die letzten 50 Bilder bleiben privat im Klingelverlauf. Alles ab Werk aus.
- **Freunde, Entitäten freigeben:** Einzelne Sensoren mit dem Home Assistant eines Freundes teilen, auf Wunsch bis zu einem Datum. Ausgewählte Lampen, Schalter, Ventilatoren und Rollos darf er auf Wunsch auch schalten. Türen und Tore sind ausgeschlossen.
- **Freunde als Kacheln:** Im Chat zwischen Liste und Kacheln wechseln. Kacheln zeigen die freigegebenen Werte.
- **Freund für alle:** Administratoren machen einen persönlichen Freund ohne neue Einladung zum gemeinsamen Kontakt.
- **Freunde im Heimnetz:** Private Adressen lassen sich einzeln erlauben. Ist ein Freund nur in einer Richtung erreichbar, steht das jetzt dabei.

### 🔧 Behoben
- **Babyphone:** Das Kindergerät zeigt „Pausiert“, solange ein Elternteil spricht.
- **Bilder im Chat:** Fotos erscheinen als begrenzte Vorschau und öffnen sich per Antippen groß.
- Alle Korrekturen aus 1.0.6, 1.0.7 und 1.0.8 sind enthalten. **Bitte beachten:** Das FRITZ!Box-Telefonbuch braucht einen eigenen Zugang unter **Konfigurieren → Telefon**, und die Nummer der Xplora-Uhr trägst du unter **Konfigurieren → Messenger → Xplora-Freigaben** ein.

---

## [1.1.0-rc.31] - 2026-12-29

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **PlayStation-Chat:** Einzelchats mit Freunden erscheinen jetzt. Vorher blieb die Liste leer, obwohl die Verbindung stand.

---

## [1.1.0-rc.30] - 2026-12-29

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **PlayStation-Chat:** Die Chatliste lädt jetzt. Vorher klappte die Anmeldung, danach kam „Verbindung fehlgeschlagen“. Du musst dich nicht neu anmelden.
- **Messenger-Fehler:** Schlägt die Verbindung zu PlayStation fehl, steht der Grund in der Karte und im Protokoll.

---

## [1.1.0-rc.29] - 2026-12-29

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **PlayStation-Chat (experimentell):** Lies und beantworte deine vorhandenen Freundes- und Gruppenchats aus dem PlayStation Network, mit Text und Bildern (JPEG oder PNG bis 1 MB). Ab Werk ist er aus, die Einrichtung liegt unter **Konfigurieren → Messenger → PlayStation**. Neue Nachrichten erscheinen verzögert: im offenen Chat nach etwa 20 Sekunden, sonst nach etwa drei Minuten.
- ⚠️ Der Zugang ist inoffiziell. Sony kann ihn sperren oder dein Konto einschränken, wir empfehlen ein separates Konto. Mit einem echten Konto ist das Modul noch nicht getestet.

---

## [1.1.0-rc.28] - 2026-12-29

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Messenger-Nachrichten in der Push beantworten:** Schreibt dir jemand über WhatsApp, Telegram, Signal, Matrix oder Discord, meldet sich dein Handy. Du antwortest direkt in der Meldung, und die Antwort geht über denselben Messenger zurück. Ein Tipp öffnet den Chat. Einzuschalten unter **Konfigurieren → Benachrichtigungen & Ansagen → Push aufs Handy → Handys für Messenger-Nachrichten**, nur für Handys von Administratoren. 🌍 Name und Text laufen über Apple oder Google.
- **Gemeinsamer Posteingang:** Auf Wunsch stehen die Chats aller Messenger in einem Reiter. Der Schalter dafür ist in den Einstellungen der Karte und gilt für deinen Benutzer auf allen Geräten.

### ⚠️ Bitte einmal einrichten, wenn du es nutzt
- **Xplora-Uhr anrufen:** Trage die Telefonnummer der Uhr unter **Konfigurieren → Messenger → Xplora-Freigaben** ein.
- **Schulzeiten und Erinnerungen der Uhr:** Sind die Sensoren der Xplora-Integration ausgeschaltet, schalten Administratoren sie im Reiter mit **Sensor einschalten** ein.

### 🔄 Geändert (wie in 1.0.6)
- **Andere Integrationen:** ChatAssistant spricht mit der Xplora-Uhr und dem Telegram-Bot von Home Assistant nur noch über deren öffentliche Schnittstellen.
- **Kein automatisches Neuladen:** Die Seite lädt sich nicht mehr von selbst neu, bei einem Benutzerwechsel erscheint ein Hinweis mit Knopf.

---

## [1.1.0-rc.27] - 2026-12-28

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Traumglas-Post:** Oma, Opa oder ein Elternteil auf Reisen spricht einen Gruß in ein Traumglas. Im Bildschirmschoner **Traumgläser (3D)** leuchtet dann ein goldenes Glas. Tippt dein Kind es an, kommen Stimme und Traum heraus. Ein Administrator schaltet die Funktion unter **Babyphone → Traumglas-Post** ein und gibt Aufnahmen anderer Benutzer vorher frei.
- **An der Tür übersetzen (experimentell):** Spricht ein Paketbote kein Deutsch, liest du seine Worte auf Deutsch und antwortest auf Deutsch. Er hört die Antwort in seiner Sprache. Fertige Sätze gibt es in sieben Sprachen, sie brauchen keine KI. Nur für Eufy-Klingeln und Administratoren, einzuschalten im Klingelprofil. 🌍 Cloud-Dienste erhalten dabei Sprache und Text.

---

## [1.1.0-rc.26] - 2026-12-28

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Babyphone-Alarme bewerten:** Offene Alarme sammeln sich auf der Startseite unter **Alarme bewerten**. Dort sagst du in Ruhe, ob es wirklich Weinen oder Bellen war, einzeln oder mit **Alle stimmen**. Mehrere Alarme kurz hintereinander zählen als einer. Sie bleiben dort bis zum nächsten Neustart von Home Assistant.
- **Hundegebell lernt mit:** Aus deinen Bewertungen lernt jetzt auch die Bellerkennung. Sie passt sich an, sobald genug richtige und falsche Alarme bewertet sind und das Ergebnis nachweislich besser ist. Weinen und Bellen lassen sich getrennt zurücksetzen.
- **Rauschfilter beim Zuhören:** Gegen das Grundrauschen am Elterngerät gibt es einen Filter mit den Stufen **Leicht** und **Stark**. Du schaltest ihn in der Live-Ansicht jederzeit an und aus. Die Geräuscherkennung bleibt davon unberührt.

### 🐛 Behoben
- **WhatsApp:** Eine Unterhaltung erscheint nicht mehr als mehrere Chats. Am Handy geschriebene Nachrichten landeten in einem Chat namens „None“, manche Antworten in einem zweiten Chat mit dem Profilnamen. Bei solchen Nachrichten klappen jetzt auch Bilder, Bearbeiten, Löschen und Weiterleiten.

---

## [1.1.0-rc.25] - 2026-12-28

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Laufendes Babyphone auf allen eigenen Geräten:** Die Kachel **Babyphone läuft** erscheint jetzt auf jedem Gerät, das mit einem der Empfänger-Konten angemeldet ist, auch auf einem neuen Handy. Von dort öffnest du Bild und Ton. Alarme kommen weiter nur auf die angehakten Geräte, andere Konten sehen nichts.
- **Umschaltbar:** Soll die Kachel nur auf den angehakten Geräten stehen, schaltest du als Administrator unter **Babyphone → Feineinstellungen** den Schalter **Laufende Babyphones auf allen Geräten der Empfänger-Konten zeigen** aus. Das gilt sofort, auch für laufende Babyphones.

---

## [1.1.0-rc.24] - 2026-12-28

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **Babyphone-Push:** Ein Tipp auf den Alarm führt auch dann direkt in die Live-Ansicht, wenn sich dein Handy inzwischen unter einer neuen Kennung meldet, zum Beispiel nach dem Leeren des Browserspeichers. Danach zeigt die Startseite auch wieder die Kachel **Babyphone läuft**. Das gilt nur für Konten, die für das Babyphone freigegeben sind und ein Handy für den Alarm gewählt haben. Am Sender getrennte Geräte bleiben draußen.

---

## [1.1.0-rc.23] - 2026-12-28

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Babyphone „Hört nicht mehr mit“:** Reißt die Live-Ansicht am Elterngerät ab und hört kein anderes Gerät mehr zu, bekommst du nach etwa einer Minute eine Mitteilung auf das Handy, das du unter **Alarm per Mobile-App** gewählt hast. Ein Tipp öffnet die Ansicht wieder. Ist kein Handy gewählt, steht der Hinweis am Gerät im Kinderzimmer. Beendest du die Ansicht selbst, kommt nichts. Abschalten kannst du das im Startdialog.

### 🐛 Behoben
- **Babyphone-Kamera:** Hängt die Kamera beim Start, gibt das Gerät nach 15 Sekunden auf, versucht es erneut und nimmt sonst eine andere Kamera, statt ohne Meldung stehen zu bleiben.
- **Kontowechsel:** Meldest du einen Messenger mit einem anderen Konto an, schließt sich der offene Chat. So geht keine Nachricht versehentlich über das falsche Konto hinaus.
- **Geplante Nachrichten:** Ist unklar, ob eine Nachricht angekommen ist, sendet ChatAssistant sie nicht noch einmal. Die Karte zeigt das an und fragt vor dem erneuten Senden nach.
- **Chatliste:** Scheitert das erste Laden, versucht es die Karte von selbst erneut.
- **WhatsApp einrichten:** Die Einrichtung erklärt den Schritt mit dem Passkey, erkennt eine falsche Adresse und sagt, warum ein QR-Code nicht erscheint.
- **Signal einrichten:** Hat die Signal-App mehrere Konten, fragt ChatAssistant nach, statt eines zu raten. Ein neues Handy koppelst du bewusst neu. Fehler bei PIN und SMS werden verständlich benannt.
- **Discord:** Große Anhänge kommen vollständig an.
- **Sendefehler:** Meldungen zu unklaren Sendungen erscheinen in deiner Sprache.

---

## [1.1.0-rc.22] - 2026-12-28

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Archivierte Chats:** In der Chat-Info legst du einen Chat mit **Archivieren** beiseite. Er steht dann über der Liste unter **Archiviert** und bleibt dort, auch wenn neue Nachrichten kommen. Das gilt für alle Messenger, nur in ChatAssistant und für jeden Benutzer getrennt. Am Handy ändert sich nichts.
- **WhatsApp-Profilbilder:** Chatliste und Chat zeigen die Profilbilder deiner Kontakte und Gruppen. Home Assistant lädt sie direkt bei WhatsApp.
- **Neue Symbole:** Die ChatAssistant-Apps haben ein einheitliches Aussehen.

### 🐛 Behoben
- **WhatsApp koppeln:** Ist der QR-Code abgelaufen, holst du mit **Neuen QR-Code anzeigen** einen frischen.
- **Signal senden:** ChatAssistant erkennt jetzt, wenn Signal eine Nachricht nicht zustellen konnte, und ordnet Bearbeitungen der richtigen Nachricht zu. Bricht beim Weiterleiten eines Fotos die Verbindung ab, kommt die Bildunterschrift nicht mehr doppelt an.
- **Matrix abmelden:** Hast du dich mit einem Zugangstoken aus einer anderen App angemeldet, bleibt diese App beim Abmelden in ChatAssistant angemeldet.
- **Matrix senden:** Ist noch unklar, ob ein Raum verschlüsselt ist, fragt ChatAssistant vor dem Senden nach, statt Nachrichten versehentlich unverschlüsselt zu schicken.
- **Matrix einrichten:** Antwortet der Server nicht wie ein Matrix-Server, sagt das Formular das. Konto oder Server wechselst du nur mit neuer Anmeldung.
- **Discord:** Direktnachrichten bleiben nach einem Neustart in der Liste. Fehlt der nötige Schalter im Discord-Entwicklerportal, nennt die Meldung ihn.
- **Telegram:** Nach einem fehlgeschlagenen Start verbindet sich ChatAssistant von selbst wieder. **Abmelden** beendet die Sitzung auch bei Telegram.

---

## [1.1.0-rc.21] - 2026-12-27

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **WhatsApp koppeln:** Der QR-Code erscheint wieder. Bisher blieb das Feld mit der aktuellen WAHA-App leer.
- **Adresse der WAHA- und Signal-App:** ChatAssistant schlägt die richtige Adresse vor, wenn du die App über unser Repository installiert hast. Eine gespeicherte Adresse bleibt unverändert.
- **WhatsApp einrichten:** Nach einer Fehlermeldung bleiben deine Eingaben im Formular stehen.

---

## [1.1.0-rc.20] - 2026-12-27

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu, auch auf dem Gerät im Kinderzimmer.

### 🐛 Behoben
- **Babyphone, Stopp geht nicht mehr verloren:** Ist die Verbindung beim Stoppen gerade weg, wird der Stopp nachgeholt, auch wenn du die Seite danach neu lädst oder schließt und später wieder öffnest. Bisher zählte das als Ausfall.
- **Babyphone, Entwarnung nach dem Stopp:** Kam schon eine Ausfallwarnung und wird das Babyphone danach gestoppt, sagt eine zweite Meldung, dass sich die Warnung erledigt hat.
- **Erlaubte Bereiche, Anrufbuch:** Festnetzanrufe sieht nur noch, wer den Bereich **Festnetz** nutzen darf, Besuche an der QR-Klingel nur mit **Kameras und Türklingel**.
- **Discord:** Der Reiter hat wieder ein Symbol.
- **Log:** Benutzer ohne freigegebene Kontakte im Kinder-Messenger erzeugen beim Öffnen der Karte keine Fehlermeldung mehr.

---

## [1.1.0-rc.19] - 2026-12-27

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu, auch auf dem Gerät im Kinderzimmer.

### ✨ Neu
- **Fünf 3D-Bildschirmschoner fürs Babyphone:** Schwebende Trauminseln, Traumgläser, Steinzeitnacht, Nachtriff und eine Schneekugel. Geräte, die dafür zu langsam sind, zeigen stattdessen ein flaches Bild.
- **Sprechlautstärke:** Unter dem Sprechknopf stellst du ein, wie laut deine Stimme im Raum ankommt. Dein Gerät merkt sich den Wert für jeden Raum.

### 🐛 Behoben
- **Türassistent:** Er gibt nicht mehr auf, wenn die Klingel länger braucht, bis ihr Livestream läuft. Kann er trotzdem nicht einspringen, zeigt die Klingelansicht das an.
- **Babyphone, stummes Mikrofon:** Ist das Mikrofon in Windows oder mit der Mikrofontaste stumm geschaltet, steht dort nach 30 Sekunden nicht mehr **Aktiv**, sondern **Pausiert** oder **Kein Ton**. Ist die Stummschaltung eindeutig, werden auch die Elterngeräte gewarnt.
- **Mikrofon in anderen Seiten:** Öffnet eine Seite innerhalb von Home Assistant das Mikrofon, gibt ChatAssistant dafür seine stille Tonausgabe frei. Klingeln und Warntöne laufen immer zu Ende.
- **Raumklima:** Die Warnungen sprechen jetzt vom Raum statt vom Kinderzimmer.

---

## [1.1.0-rc.18] - 2026-12-27

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **Mitschreiben in Konferenzen:** Sind drei oder mehr Personen im Gespräch, schreibt jedes Gerät erst mit, wenn die Person dort selbst zugestimmt hat. Bisher konnte die Zustimmung einer Person auch das Gerät einer anderen starten.
- **Auflegen beim Verbindungsaufbau:** Legst du auf, während der Browser noch nach Kamera und Mikrofon fragt, wird nicht mehr angerufen, und die Kamera geht wieder aus.
- **Abgelehnte Anrufe:** Eine verspätete Ablehnung beendet nicht mehr das nächste Gespräch.
- **Klingeln nach Verbindungsabbruch:** Hat der Anrufer inzwischen aufgelegt, hört dein Gerät auf zu klingeln, sobald es wieder verbunden ist.

---

## [1.1.0-rc.17] - 2026-12-27

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Laufendes Babyphone auf der Startseite:** Läuft ein Babyphone oder Geräuschwächter, den du ansehen darfst, steht oben die Kachel **Babyphone läuft** mit dem Gerätenamen. Ein Tipp öffnet Bild und Ton. Reißt die Verbindung zum Sender ab, siehst du es ebenfalls dort. Auch die Liste der Stationen zeigt, welches Gerät sendet.

### 🐛 Behoben
- **Babyphone:** Unter „Gemerkte Geräte“ steht jetzt auch bei schlafenden Geräten der Name statt einer internen Kennung.

---

## [1.1.0-rc.16] - 2026-12-27

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Anhang-Menü:** Fotos, Dateien und alles Weitere wählst du jetzt über große runde Symbole. Angeboten wird nur, was der Messenger kann.
- **Eingabeleiste:** Das Plus steht links, Emojis sind im Feld, und auf Handys und Tablets gibt es einen eigenen Kamera-Knopf. Auf schmalen Bildschirmen findest du **Später senden** und **Übersetzen** im Plus-Menü.
- **Lange Nachrichten** sind eingeklappt und öffnen sich mit **Mehr lesen**, auch im direkten Chat.
- **Reaktionen:** In WhatsApp, Signal, Matrix und Discord kannst du mit jedem Emoji reagieren. Telegram erlaubt nur eine feste Auswahl.
- **Weiterleiten:** Neben Fotos und Links steht jetzt ein eigener Knopf.
- **Info im Nachrichtenmenü:** Dort siehst du Absender, Zeitpunkt, ob die Nachricht bearbeitet wurde und ob sie gelesen ist.
- **Sprechblasen** haben eine kleine Spitze, und **Neueste** ist ein runder Knopf.

---

## [1.1.0-rc.15] - 2026-12-27

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu, auch auf dem Gerät im Kinderzimmer.

### 🐛 Behoben
- **Babyphone ohne Ton direkt nach dem Start (vor allem iPhone):** Kommt vom Mikrofon kein Ton an, versucht das Gerät im Kinderzimmer jetzt selbst, das zu reparieren. Bild, Verbindung und Einschlafmusik laufen dabei weiter. Hilft das nicht, nennt die Warnung den wirklichen Grund und bietet **Neu starten** an.
- **Messenger-Chats:** Eine Lesebestätigung entfernt den Stern und den Hinweis „bearbeitet“ nicht mehr.
- **Direkter Chat:** Zeilenumbrüche werden wieder angezeigt.
- **Raum-Chat:** Ein Foto oder eine Sprachnachricht, die nicht gesendet werden konnte, ist jetzt als fehlgeschlagen markiert.
- **Telefonbuch:** Nummern in der Schreibweise „+49 (0)30 …“ werden erkannt, der Name erscheint also auch bei diesen Anrufen.
- **Hinweis auf eine veraltete Seite:** Er vergleicht Vorabversionen jetzt richtig und zeigt wieder den Knopf zum Neuladen.

---

## [1.0.8] - 2026-12-30

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🔧 Behoben
- **Bilder im Chat:** Fotos erscheinen als begrenzte Vorschau statt in Originalgröße und öffnen sich per Antippen groß. Beim Nachladen bleibt die Position im Verlauf erhalten. Das gilt für Haus-, Freunde-, Anruf-, Messenger- und Xplora-Chats.

---

## [1.0.7] - 2026-12-30

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ⚠️ Bitte einmal einrichten, wenn du es nutzt
- **FRITZ!Box-Telefonbuch:** ChatAssistant übernimmt das Passwort nicht mehr aus **FRITZ!Box Tools**. Trage Adresse, Benutzer und Kennwort der FRITZ!Box einmal unter **Konfigurieren → Telefon** ein. Unter „Reparaturen“ erinnert dich ein Hinweis daran.

### 🔒 Datenschutz
- **Telefonnummern:** Der Sensor für verpasste Anrufe nennt bei Festnetzanrufen nur noch Namen aus dem Telefonbuch. Die KI-Zusammenfassung schreibt keine Nummer mehr in Sensor und Ereignis.

### 🔧 Behoben
- **Babyphone:** Kurze Verbindungslücken werden abgewartet, statt die Verbindung neu aufzubauen. Beim Zurückkehren in die App bleibt eine gesunde Verbindung bestehen.
- **Freunde einladen am Handy:** Der Dialog lässt sich scrollen. Code und PIN haben eigene Kopieren-Knöpfe, und der Dialog bleibt dabei offen.

### 📖 Doku
- Kontakt über Discord und Matrix verlinkt.

---

## [1.0.6] - 2026-12-29

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu, auch auf dem Gerät im Kinderzimmer.

### ⚠️ Bitte einmal einrichten, wenn du es nutzt
- **Xplora-Uhr anrufen:** Trage die Telefonnummer der Uhr unter **Konfigurieren → Messenger → Xplora-Freigaben** ein. ChatAssistant liest sie nicht mehr selbst aus dem Xplora-Konto.
- **Schulzeiten und Erinnerungen der Uhr:** Beide Reiter lesen jetzt die Sensoren der Xplora-Integration. Sind sie ausgeschaltet, schalten Administratoren sie im Reiter mit **Sensor einschalten** ein.

### 🔄 Geändert
- **Andere Integrationen:** ChatAssistant spricht mit der Xplora-Uhr und dem Telegram-Bot von Home Assistant nur noch über deren öffentliche Schnittstellen. Antworten auf eine Türklingel-Nachricht sind damit auch für deine Automationen als normale Telegram-Ereignisse sichtbar.
- **Kein automatisches Neuladen:** Die Seite lädt sich nicht mehr von selbst neu. Meldet sich ein anderer Benutzer an, erscheint ein Hinweis mit Knopf.
- **Apps:** Babyphone, Signal, Telefon und WAHA haben ein gemeinsames Aussehen.

### 🔧 Behoben
- **WhatsApp:** Der QR-Code erscheint zuverlässig, ein abgelaufener lässt sich neu anfordern, und fehlende Schritte beim Verbinden werden erklärt. Pro Person gibt es nur noch einen Chat, der Chat „None“ entsteht nicht mehr.
- **Signal:** Ein neues Handy lässt sich gezielt verbinden, Fehler bei PIN und SMS werden verständlich genannt. Jedes Konto hat einen eigenen Chatverlauf. Bearbeiten, Zitieren und Löschen treffen die richtige Nachricht.
- **Matrix, Discord und Telegram:** Einrichtung und Anmeldung laufen zuverlässiger. Größere Dateien aus Discord kommen vollständig an.
- **Messenger-Einrichtung:** Bei WhatsApp und Signal wird die Adresse der installierten App vorgeschlagen, und Eingaben bleiben nach einem Fehler stehen. Nach einem Kontowechsel schließt sich der offene Chat, damit nichts über das falsche Konto geht.
- **Geplante Nachrichten:** Ist unklar, ob eine Nachricht ankam, wird sie nicht mehrfach gesendet. Du wirst gefragt.
- **Babyphone:** Hängt die Kamera beim Start, wird es erneut versucht und der Grund genannt. **Stoppen** wirkt auch nach einem Verbindungsabbruch oder Neuladen, und eine Ausfallwarnung wird danach aufgehoben. Ein im System stummes Mikrofon wird nicht mehr als aktiv angezeigt.
- **Türassistent:** Er wartet länger auf ein langsames Kamerabild und zeigt an, wenn er nicht antworten konnte.
- **Mikrofon:** ChatAssistant gibt den Ton frei, wenn eine andere Seite in Home Assistant das Mikrofon braucht.

---

## [1.0.5] - 2026-12-27

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🔧 Behoben
- **Mitschreiben in Konferenzen:** Sind drei oder mehr Personen im Gespräch, schreibt jedes Gerät erst mit, wenn die Person dort selbst zugestimmt hat. Bisher konnte die Zustimmung einer Person auch das Gerät einer anderen starten.
- **Auflegen beim Verbindungsaufbau:** Legst du auf, während der Browser noch nach Kamera und Mikrofon fragt, wird nicht mehr angerufen, und die Kamera geht wieder aus.
- **Abgelehnte Anrufe:** Eine verspätete Ablehnung beendet nicht mehr das nächste Gespräch.
- **Klingeln nach Verbindungsabbruch:** Hat der Anrufer inzwischen aufgelegt, hört dein Gerät auf zu klingeln, sobald es wieder verbunden ist.
- **Babyphone:** Unter „Gemerkte Geräte“ steht jetzt auch bei schlafenden Geräten der Name statt einer internen Kennung.

---

## [1.0.4] - 2026-12-27

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu, auch auf dem Gerät im Kinderzimmer.

### 🔧 Behoben
- **Babyphone ohne Ton direkt nach dem Start (vor allem iPhone):** Kommt vom Mikrofon kein Ton an, versucht das Gerät im Kinderzimmer jetzt selbst, das zu reparieren. Bild, Verbindung und Einschlafmusik laufen dabei weiter. Hilft das nicht, nennt die Warnung den wirklichen Grund und bietet **Neu starten** an.
- **Messenger-Chats:** Eine Lesebestätigung entfernt den Stern und den Hinweis „bearbeitet“ nicht mehr.
- **Direkter Chat:** Zeilenumbrüche werden wieder angezeigt.
- **Raum-Chat:** Ein Foto oder eine Sprachnachricht, die nicht gesendet werden konnte, ist jetzt als fehlgeschlagen markiert.
- **Telefonbuch:** Nummern in der Schreibweise „+49 (0)30 …“ werden erkannt, der Name erscheint also auch bei diesen Anrufen.

---

## [1.1.0-rc.14] - 2026-12-26

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu, auch auf dem Gerät im Kinderzimmer. Prüfe dort, ob das Babyphone wieder **Aktiv** zeigt.

### 🐛 Behoben
- **Babyphone zeigt „Aktiv“ nur noch, wenn es wirklich hört:** Ist das Mikrofon stumm, das Erkennungsmodell ausgefallen oder das Gerät zu langsam, steht dort jetzt **Pausiert** mit dem Grund. Die Elterngeräte bekommen eine Ausfallwarnung. Ist das Gerät wieder schnell genug, geht es von selbst weiter. Beim Start zeigen die Elterngeräte deshalb kurz „Pausiert“.
- **Babyphone, Ausfallwarnung:** Sie geht nicht mehr verloren, wenn die Integration gerade neu lädt oder der Speicher kurz nicht lesbar ist.
- **Babyphone, Akku und Raumklima:** Scheitert eine Warnung beim Versand, wird sie wiederholt. Sie nennt immer den aktuellen Wert.
- **Babyphone, Kamera und Mikrofon:** Das Gerät im Kinderzimmer nimmt jetzt die Geräte aus den Einstellungen und merkt sich eine Kamera, die du in der Vorschau wählst. Fehlt sie später, wechselst du mit einem Knopf zurück.
- **QR-Klingel:** Beim Annehmen werden die gewählte Kamera und das gewählte Mikrofon benutzt.
- **Nachtlicht:** Neuladen während eines Lampenbefehls und beschädigte Lampendaten stören das Babyphone nicht mehr.
- **Anrufverlauf:** Nutzen mehrere Personen denselben Browser, sieht jede nur noch ihre eigenen Anrufe. Die lokale Liste im Browser beginnt dadurch einmal leer. Der Verlauf in Home Assistant bleibt erhalten.
- **Telefonbuch:** ChatAssistant schickt die Zugangsdaten für CardDAV nur noch an die eingetragene Adresse. Leitet eine Adresse mit `http://` auf `https://` um, trage bitte die `https://`-Adresse ein. Entfernst du das letzte Telefonbuch, werden auch die gespeicherten Kontakte gelöscht.
- **Verbundene Häuser:** Neue Adressen außerhalb des Heimnetzes brauchen `https://`. Bestehende Adressen und Tailscale funktionieren weiter.
- **Festnetz:** Antwortet die Telefon-App nicht, bleibt die Anmeldung nicht mehr hängen. Ausfall und Rückkehr stehen je einmal im Protokoll.
- **Neu laden der Integration:** Klingelnde Anrufe enden danach pünktlich, **Nicht stören** und die Ruhezeit laufen zur richtigen Zeit ab, und gerade markierte Nachrichten bleiben markiert.
- **Geplante Nachrichten:** Eine Nachricht, die gerade verschickt wird, lässt sich nicht mehr scheinbar ändern oder ein zweites Mal senden.
- **Konferenz mit Freunden:** Eine verspätete Einladung gilt nicht mehr für die nächste Konferenz im selben Raum.

---

## [1.1.0-rc.13] - 2026-12-26

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **Babyphone am Elterngerät, Alarm aufs Handy:** Das Feld **Alarm per Mobile-App für diesen Sender** zeigt wieder deine Handys. Bisher war es leer, und du konntest keines auswählen.
- **Babyphone am Elterngerät, Einschlafmusik:** Der Lautstärkeregler wirkt wieder.

---

## [1.1.0-rc.12] - 2026-12-26

**Bitte nach dem Update Home Assistant neu starten.** Stoppe vorher ein laufendes Babyphone und starte es danach neu, denn die alte Version übersteht den Neustart nicht zuverlässig. Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **Babyphone nach einem Neustart:** Die Wartezeit für das Gerät im Kinderzimmer beginnt erst, wenn Home Assistant fertig gestartet ist, und beträgt dann fünf Minuten.
- **Ausfallwarnung:** Kommt sie nicht an, wird sie wiederholt, auch nach einem Neustart. Bisher galt sie schon vor dem Versand als gesendet.

### ✨ Geändert
- **Babyphone nach einem Ausfall:** Meldet sich das Gerät im Kinderzimmer erst später zurück, überwacht derselbe Tab von selbst weiter und schaltet Kamera und Mikrofon wieder ein. Das geht bis zu 12 Stunden lang. Ein gestopptes Babyphone bleibt aus.

---

## [1.1.0-rc.11] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **Einmal ansehen (Signal und Telegram-Direktchats):** Die Büroklammer hat jetzt den Eintrag **Foto oder Video zum einmaligen Ansehen**. Bei einem schon ausgewählten Foto ist der Knopf mit **Einmal ansehen** beschriftet. Es klappt auch mit HEIC-Fotos vom iPhone.
- **Fotos im Chat:** Lehnt ein Server vor Home Assistant ein Foto als zu groß ab, sendet ChatAssistant es automatisch verkleinert.

---

## [1.1.0-rc.10] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **Status veröffentlichen:** Große Fotos werden vor dem Senden verkleinert, statt mit „HTTP 413“ zu scheitern. Lehnt der Server ein Foto trotzdem ab oder lässt es sich nicht öffnen, steht das verständlich im Fenster.
- **WhatsApp:** Bei Anrufen mit interner Kennung sucht ChatAssistant die Telefonnummer heraus und zeigt keine fremde Ziffernfolge mehr.

---

## [1.1.0-rc.9] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ⚠️ Das ändert sich
- **Türöffner:** Hat eine Türklingel den Klingelknopf in der Karte, öffnet die Karte die Tür nur noch bis etwa 3 Minuten nach dem Klingeln, bei laufendem Türassistenten auch länger. Von dem Gerät, auf dem geklingelt wurde, geht es gar nicht. Für Öffner-Skripte im Klingelfenster gilt die Grenze nicht. Das Schloss in Home Assistant selbst bleibt unverändert.
- **Signal:** ChatAssistant merkt sich dein Konto und wechselt nie von selbst auf ein anderes. Hat deine Signal-App mehrere Konten und ist keine Nummer eingetragen, wählst du nach dem Update einmal aus, welches gelten soll. Nach dem Trennen am Handy koppelst du neu über **Konfigurieren → Signal → Mit Handy koppeln**.
- **Erlaubte Bereiche:** Eingeschränkte Benutzer steuern mit den Aktionen `call`, `set_presence`, `set_dnd` und `set_quiet` nur noch ihre eigenen Geräte. Automationen laufen wie bisher.

### ✨ Neu
- **Babyphone, Livebild:** Vergrößere das Bild am Elterngerät mit zwei Fingern, Doppeltipp oder Lupe bis fünffach, verschiebe es und speichere den Ausschnitt als Foto. Das Foto entsteht nur auf deinem Gerät.
- **Eigene Stichworte im Gespräch:** Notiere im Protokollfenster oder beim Telefonieren Stichworte. Wertest du das Protokoll mit der KI aus, achtet sie besonders darauf. Die Stichworte siehst nur du, sie bleiben auf diesem Gerät. Beim Auswerten gehen sie an den gewählten KI-Assistenten.
- **Sensor „Nachtlicht aus um“** mit dem Ende des Nachtlicht-Timers, ab Werk ausgeschaltet.
- **Türklingel einrichten:** Meldet eine Taste mehrere Ereignisarten, wählst du aus, bei welcher es klingelt.

### 🐛 Behoben
- **Babyphone, Nachtlicht:** Ist die Lampe beim Ende des Timers nicht erreichbar, geht sie aus, sobald sie wieder da ist, bis zu 12 Stunden später und auch nach einem Neustart.
- **Türklingel:** Es klingelt nicht mehr, nur weil eine `event`-Entität nach einem Ausfall zurückkommt oder sich ein Attribut ändert.
- **QR-Klingel:** Der Ton hört nach der Klingelzeit auch dann auf, wenn die Verbindung abgerissen ist. Lädst du die Seite während des Gesprächs neu, ist die Tür gleich wieder frei.
- **Einstellungen speichern während eines Anrufs:** Automationen und Karten erfahren jetzt, dass ein Messenger-Anruf vorbei ist. Der Telefon-Türsteher schickt seine Meldung trotzdem, verpasste Festnetzanrufe werden gemeldet, und das Wandtablet kehrt zur vorherigen Seite zurück.
- **Signal einrichten:** „Neue Nummer registrieren (Code per Anruf)“ ist wieder auswählbar.
- **Dialoge:** Esc schließt nur noch das oberste Fenster, nicht auch das dahinter.

---

## [1.1.0-rc.8] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Babyphone, Nachtlicht im Bildschirmschoner:** Du siehst Helligkeit, Restzeit und einen Balken, der mit dem Timer abläuft. Dasselbe steht am Elterngerät. Lampe und Timer bedienst du jetzt auch im Kinderzimmer über die Steuerleiste.
- **Babyphone, sanft ausblenden:** Mit Timer wird eine dimmbare Lampe langsam dunkler, bis sie ausgeht. Home Assistant steuert das, auch nach einem Neustart. Verstellst du die Lampe von Hand, geht es ab der neuen Helligkeit weiter. Ausschalten kannst du es unter **Nachtlicht und Raumklima → Mit Timer sanft ausblenden**.

### 🐛 Behoben
- **Babyphone:** Raumklima und Liedtitel überdecken sich im Bildschirmschoner nicht mehr, im Hoch- und Querformat.

### ⚠️ Gut zu wissen
- Manche Lampen merken sich die letzte, sehr dunkle Stufe und gehen beim nächsten Einschalten an anderer Stelle so dunkel wieder an.

---

## [1.1.0-rc.7] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **Babyphone:** Der Bildschirmschoner schließt sich nicht mehr, wenn die Einschlafmusik startet und der Browser den Ton dabei kurz anhält. Erst wenn die Geräuscherkennung länger als 5 Sekunden pausiert, erscheint wieder die Übersicht mit **Geräuscherkennung aktivieren**.

---

## [1.1.0-rc.6] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Babyphone, Nachtlicht:** Schalte vom Elterngerät aus eine Lampe oder Steckdose im Kinderzimmer, ohne Timer oder für 15, 30 oder 60 Minuten. Den Timer führt Home Assistant, er läuft auch nach dem Stoppen und nach einem Neustart weiter. Die Lampe sehen nur Benutzer, die sie auch in Home Assistant schalten dürfen.
- **Babyphone, Raumklima:** Temperatur und Luftfeuchte stehen am Elterngerät und auf dem Bildschirmschoner im Kinderzimmer. Auf Wunsch meldet sich das Babyphone, wenn es zu warm, zu kalt oder zu trocken wird.
- Beides wählst du am Gerät im Kinderzimmer unter **Babyphone → Feineinstellungen → Nachtlicht und Raumklima**. Mit der Babyphone-App als Quelle gibt es beides nicht.

### 🔧 Verbessert
- **Babyphone:** „Bild einschalten“ und „Bildschirm anlassen“ sind jetzt Schalter.

### 🐛 Behoben
- **Einstellungen:** Die Überschrift „Deine Adressen“ hat wieder genug Abstand.

---

## [1.1.0-rc.5] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Status in WhatsApp und Telegram:** Sieh dir Statusmeldungen und Stories an, veröffentliche eigene und lösche sie wieder. Vor dem Veröffentlichen fragt die Karte nach. Telegram braucht dafür ein Foto.
- **Eingehende Messenger-Anrufe:** Die Karte zeigt Anrufe aus WhatsApp, Telegram und Signal an. In WhatsApp und Telegram kannst du sie ablehnen, annehmen kannst du sie nur am Handy. Für Automationen gibt es das Ereignis `chatassistant_messenger_call`.
- **Ablaufzeit für Nachrichten** in Telegram und Signal, einstellbar in der Chat-Info. Bei Signal lässt sie sich nur in der Signal-App wieder ausschalten.
- **Einmal ansehen** für Fotos und Videos in Signal und in Telegram-Direktchats.
- **Kanäle** haben in der Chatliste einen eigenen Filter.
- **Namen und Begriffe für die KI:** Trage unter **Konfigurieren → KI & Mitschrift → KI-Assistent** Wörter ein, die oft falsch verstanden werden. Die KI schreibt sie in Zusammenfassungen, Protokoll-Auswertungen, Brainstorm-Vorschlägen und im Wochenrückblick richtig. Die gespeicherte Mitschrift bleibt unverändert. Bei einer Cloud-KI geht die Liste bei jeder Auswertung an den Anbieter.
- **Systemcheck:** Unter **Einstellungen → Gerät** prüft ChatAssistant Kamera, Verbindung und Freigaben dieses Geräts und schlägt vor, was hilft. Die Messwerte bleiben im Browser, von selbst ändert sich nichts.
- **Sparsames Kamerabild** für schwache Geräte und langsame Leitungen: 640 × 360 mit 15 Bildern pro Sekunde. Ab Werk aus.

### 🐛 Behoben
- **WhatsApp:** Ablaufzeit und „Einmal ansehen“ werden nicht mehr angeboten, weil das WhatsApp-Gateway beides nicht kann. Den eigenen Mitglieds-Tag in Gruppen kannst du jetzt setzen.

---

## [1.1.0-rc.4] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🔧 Verbessert
- **FRITZ!Box-Telefonbuch:** ChatAssistant liest das Telefonbuch jetzt selbst und braucht dafür die Bibliothek `fritzconnection` nicht mehr. An den Einstellungen und den angezeigten Namen ändert sich nichts.
- **Quality Scale:** Damit erfüllt ChatAssistant nach eigener Prüfung auch alle Platin-Regeln von Home Assistant.

### 🔒 Sicherheit
- Der Link zum Telefonbuch enthält eine Sitzungs-ID der FRITZ!Box und erscheint nie im Protokoll. Ist die verschlüsselte Verbindung eingeschaltet, wird auch das Telefonbuch selbst nur noch verschlüsselt geladen.

---

## [1.1.0-rc.3] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🐛 Behoben
- **Xplora, Schulzeiten und Erinnerungen:** Die Knöpfe „Täglich“, „Werktags“ und „Wochenende“ standen auch in jedem Eintrag der Liste und taten dort nichts oder änderten die Tage eines anderen, gerade geöffneten Eintrags. Jetzt gibt es sie nur noch beim Anlegen und Bearbeiten.

---

## [1.1.0-rc.2] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🎨 Design
- **Direktchat im hellen Design:** Der Chat mit einem Gerät war auch im hellen Design schwarz, mit grellweißen Knöpfen. Jetzt folgt er deinem Design, hell wie dunkel.
- Der Chat neben einem laufenden Videoanruf bleibt dunkel.

---

## [1.1.0-rc.1] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Erlaubte Bereiche je Benutzer:** Lege als Administrator fest, was ein Benutzer in ChatAssistant nutzen darf, zum Beispiel nur Chat und Xplora. Alles andere verschwindet aus der Karte und wird auch von Home Assistant abgelehnt. Du findest es unter **Konfigurieren → Datenschutz & Statistik → Erlaubte Bereiche je Benutzer**. Ohne Eintrag bleibt alles wie bisher.
- **Neue Motive und Schlaflieder fürs Babyphone:** Sechs Bildschirmschoner (Igelfamilie, Kätzchen, Koalas, Segelboot, Pinguine, Einhorn), fünf Lieder und die Klänge Grillen, Katzenschnurren und Zugfahrt.

### ⚠️ Gut zu wissen
- Die Bereiche gelten nur für ChatAssistant, nicht für Entitäten, Kameras und Dashboards von Home Assistant selbst.
- Meldungen von Babyphone und Türklingel mit Kamera gehen weiter an alle Handys, die du dort ausgewählt hast.

---

## [1.1.0-beta.9] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### ✨ Neu
- **Türklingel für jede Kamera:** Als Administrator richtest du in der Karte unter **Einstellungen → Türklingel** in vier Schritten eine Türklingel ein, auch für Kameras ohne eigene Klingeltaste. Klingeln kann die Taste der Kamera, ein anderer Knopf aus Home Assistant oder ein Knopf in der Karte. Vor dem Speichern kannst du testklingeln. Bestehende Türklingeln bleiben unverändert.
- **Schloss als Türöffner:** Neben einem Skript kannst du jetzt direkt ein Schloss auswählen. Die Karte fragt vor dem Öffnen immer nach, und Home Assistant prüft, ob du das Schloss bedienen darfst. Aus der Push-Nachricht öffnet ein Schloss nie.
- **Babyphone lässt den Bildschirm an:** Das Elterngerät schläft nicht mehr ein, solange die Live-Ansicht offen ist. Mit **Bildschirm anlassen** schaltest du das ab. Die Pausetaste am Kopfhörer schaltet das Babyphone nicht mehr stumm.

### 🔧 Behoben
- **Türassistent versteht kurze Antworten besser:** Manche Spracherkennungen schreiben ein deutsches „Ja“ als „Yeah“ oder „Ya“. Das gilt jetzt als Ja, ebenso „Ja, bitte“ und „Ja, gerne“. „Ja, aber“ gilt weiter nicht als Zustimmung. Auch buchstabierte Paketdienste erkennt er besser.

### ⚠️ Gut zu wissen
- Hängt ein Tablet mit Klingelknopf draußen, gib ihm ein eigenes Benutzerkonto, das weder Schloss noch Skript bedienen darf.
- Mit echten Schlössern sowie Reolink- und Ring-Klingeln ist die neue Einrichtung noch nicht getestet. Sprechen über diese Klingeln geht noch nicht.

---

## [1.1.0-beta.8] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards einmal neu.

### ✨ Neu
- **Einschlafmusik über Music Assistant:** Wählst du beim Babyphone einen Lautsprecher aus Music Assistant, suchst du Musik einfach per Name. Gefunden werden Playlists, Radiosender, Alben und Titel. Auf Wunsch läuft danach endlos ähnliche Musik.
- **Bekannte Gesichter an der Tür (experimentell):** Der autonome Türassistent begrüßt Personen mit Namen, die deine Gesichtserkennung meldet, zum Beispiel Frigate oder Double Take. Ein erkanntes Gesicht öffnet nie die Tür. Ab Werk aus, einstellen im Klingelprofil.

### 🔧 Geändert
- **Musik-Timer am Lautsprecher:** In der letzten Minute wird die Musik langsam leiser. Bisher stoppte sie direkt.

---

## [1.1.0-beta.7] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf beiden Babyphone-Geräten einmal neu.

### ✨ Neu
- **Ins Kinderzimmer sprechen:** Halte am Elterngerät den neuen Knopf gedrückt und sprich, deine Stimme kommt im Kinderzimmer an. Laufende Einschlafmusik wird dabei leiser. Es spricht immer nur ein Gerät, höchstens 60 Sekunden am Stück.
- **Pegel im Kinderzimmer:** Ein Balken am Elterngerät zeigt, wie laut es dort ist.

### ⚠️ Gut zu wissen
- Solange jemand spricht, löst das Babyphone keinen Alarm aus. Spätestens zwei Sekunden nach dem Loslassen läuft die Erkennung weiter.
- Mit der Babyphone-App als Quelle gibt es den Knopf nicht.

---

## [1.1.0-beta.6] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards einmal neu.

### ✨ Neu
- **Telefon-Türsteher (experimentell):** Nimmt am Festnetz niemand ab, geht ein Assistent ran. Er sagt, dass er einer ist, fragt nach Name und Anliegen und schickt dir eine kurze Zusammenfassung. Sie steht auch im Anrufbuch. Nummern aus dem Telefonbuch nimmt er nie an, und Ton wird nicht gespeichert. Du brauchst dafür die Telefon-App ab Version 2026.12.10. Er ist ab Werk aus, prüfe vor dem Einschalten selbst, ob du ihn bei dir verwenden darfst. Mit echten Anrufen ist er noch nicht getestet.
- **Wandtablet aufwecken:** Mit Browser Mod geht bei Anruf, Türklingel und QR-Klingel der Bildschirm an und ChatAssistant öffnet sich. Danach erscheint wieder die vorherige Seite. Du stellst es unter **Einstellungen → Gerät** am Tablet ein.

---

## [1.1.0-beta.5] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards einmal neu.

### ✨ Neu
- **QR-Klingel (experimentell):** Besucher scannen ein Schild mit dem Handy und klingeln ohne App und Konto. Du sprichst mit ihnen, auf Wunsch mit Bild, oder sie hinterlassen eine Nachricht. Du richtest sie unter **Einstellungen → Türklingel → QR-Klingel** ein und druckst dort das Schild. Der QR-Code enthält die Adresse deines Home Assistant, deshalb ist sie ab Werk aus. Schalte vorher die Zwei-Faktor-Anmeldung für alle Konten ein. Mit echten Handys ist sie noch wenig getestet.
- **Sechs neue Bildschirmschoner fürs Babyphone:** Nachtzug, Nordlicht mit Eisbären, Schlafende Dinos, Baumhaus im Regen, Meeresschildkröten und Laternenfest.
- **Statistik neu zählen:** Im Reiter **Statistik** beginnst du die Zählung ab heute neu. Die Anrufliste bleibt erhalten, und du kannst es rückgängig machen. Es gilt nur für dich.

### 🐛 Behoben
- **Neu anmelden:** Nach einer erneuten Anmeldung bei Telefon, WhatsApp, Signal, Matrix oder Telegram trennen sich die Geräte nur noch einmal kurz statt zweimal.

---

## [1.1.0-beta.4] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards einmal neu.

### ✨ Neu
- **Protokolle durchsuchen:** Die Suche unter **Protokolle** findet jetzt auch, was gesagt wurde. Sie zeigt die Stelle und öffnet das Protokoll dort. Jeder findet nur Protokolle, die er auch öffnen darf.

### 🔧 Geändert
- **Lange Gespräche ganz auswerten:** Bisher fehlte bei langen Gesprächen die Mitte. Jetzt wertet der KI-Assistent sie in Abschnitten aus und führt die Ergebnisse zusammen. Fehlt trotzdem etwas, steht es über dem Ergebnis. Das dauert länger und braucht mehr KI-Anfragen. Bei einem Cloud-Assistenten geht der ganze Text an dessen Anbieter.
- **Texte in der Sprache von Home Assistant:** Vorgaben für Push-Antworten und Ansagen, Telegram-Knöpfe und Fehlermeldungen erscheinen auf Englisch, wenn Home Assistant nicht auf Deutsch steht. Eigene Texte bleiben unverändert.
- **Nur bei anderen Sprachen als Deutsch:** Auf Android-Handys entstehen neue Benachrichtigungskanäle, stelle Ton und Wichtigkeit dort einmal neu ein. KI-Zusammenfassungen erscheinen auf Englisch. Hast du die Sprache gewechselt, lade die Integration neu.

---

## [1.0.3] - 2026-12-26

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu, auch auf dem Gerät im Kinderzimmer. Prüfe dort, ob das Babyphone wieder **Aktiv** zeigt.

### 🔧 Behoben
- **Babyphone zeigt „Aktiv“ nur noch, wenn es wirklich hört:** Ist das Mikrofon stumm, das Erkennungsmodell ausgefallen oder das Gerät zu langsam, steht dort jetzt **Pausiert** mit dem Grund. Die Elterngeräte bekommen eine Ausfallwarnung. Ist das Gerät wieder schnell genug, geht es von selbst weiter. Beim Start zeigen die Elterngeräte deshalb kurz „Pausiert“.
- **Babyphone, Ausfallwarnung:** Sie geht nicht mehr verloren, wenn die Integration gerade neu lädt oder der Speicher kurz nicht lesbar ist.
- **Anrufverlauf:** Nutzen mehrere Personen denselben Browser, sieht jede nur noch ihre eigenen Anrufe. Die lokale Liste im Browser beginnt dadurch einmal leer. Der Verlauf in Home Assistant bleibt erhalten.
- **Telefonbuch:** ChatAssistant schickt die Zugangsdaten für CardDAV nur noch an die eingetragene Adresse. Leitet eine Adresse mit `http://` auf `https://` um, trage bitte die `https://`-Adresse ein. Entfernst du das letzte Telefonbuch, werden auch die gespeicherten Kontakte gelöscht.
- **Verbundene Häuser:** Neue Adressen außerhalb des Heimnetzes brauchen `https://`. Bestehende Adressen und Tailscale funktionieren weiter.
- **Festnetz:** Antwortet die Telefon-App nicht, bleibt die Anmeldung nicht mehr hängen. Ausfall und Rückkehr stehen je einmal im Protokoll.
- **Neu laden der Integration:** Klingelnde Anrufe enden danach pünktlich, **Nicht stören** und die Ruhezeit laufen zur richtigen Zeit ab, und gerade markierte Nachrichten bleiben markiert.
- **Geplante Nachrichten:** Eine Nachricht, die gerade verschickt wird, lässt sich nicht mehr scheinbar ändern oder ein zweites Mal senden.
- **Konferenz mit Freunden:** Eine verspätete Einladung gilt nicht mehr für die nächste Konferenz im selben Raum.

---

## [1.0.2] - 2026-12-26

**Bitte nach dem Update Home Assistant neu starten.** Stoppe vorher ein laufendes Babyphone und starte es danach neu, denn die alte Version übersteht den Neustart nicht zuverlässig. Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🔧 Behoben
- **Babyphone nach einem Neustart:** Die Wartezeit für das Gerät im Kinderzimmer beginnt erst, wenn Home Assistant fertig gestartet ist, und beträgt dann fünf Minuten.
- **Babyphone, Ausfallwarnung:** Kommt sie nicht an, wird sie wiederholt, auch nach einem Neustart. Bisher galt sie schon vor dem Versand als gesendet.
- **Babyphone, Alarm aufs Handy:** Das Feld **Alarm per Mobile-App für diesen Sender** am Elterngerät zeigt wieder deine Handys. Bisher war es leer, und du konntest keines auswählen.

### ✨ Geändert
- **Babyphone nach einem Ausfall:** Meldet sich das Gerät im Kinderzimmer erst später zurück, überwacht derselbe Tab von selbst weiter und schaltet Kamera und Mikrofon wieder ein. Das geht bis zu 12 Stunden lang. Ein gestopptes Babyphone bleibt aus.

---

## [1.0.1] - 2026-12-25

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🔧 Behoben
- **Babyphone:** Der Bildschirmschoner schließt sich nicht mehr, wenn die Einschlafmusik startet und der Browser den Ton dabei kurz unterbricht. Erst wenn die Erkennung länger als 5 Sekunden pausiert, erscheint wieder die Übersicht mit dem Knopf zum Aktivieren.
- **Türassistent versteht kurze Antworten besser:** Manche Spracherkennungen schreiben ein deutsches „Ja“ als „Yeah“ oder „Ya“. Das gilt jetzt als Ja, ebenso „Ja, bitte“ und „Ja, gerne“. „Ja, aber“ gilt weiter nicht als Zustimmung. Auch buchstabierte Paketdienste erkennt er besser.
- **WhatsApp, Mitglieds-Tag:** Deinen eigenen Tag in Gruppen kannst du jetzt setzen, auch ohne Adminrechte in der Gruppe. Für andere Mitglieder wird er nicht mehr angeboten, weil WhatsApp das nicht erlaubt.
- **WhatsApp, Einmal ansehen und Ablaufzeit:** Das WhatsApp-Gateway kann beides nicht. ChatAssistant lehnt solche Aufträge jetzt mit einer Meldung ab. Vorher konnte ein Foto, das eine eigene Anbindung mit „Einmal ansehen“ schickte, dauerhaft im Chat landen.
- **Xplora:** Die überzähligen Knöpfe für die Schnellauswahl der Tage stehen nicht mehr in den Listen, sondern nur noch beim Bearbeiten.
- **Neu anmelden:** Nach einer erneuten Anmeldung bei einem Messenger oder der Telefon-App lädt ChatAssistant nur noch einmal neu statt zweimal.

---

## [1.0.0] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards einmal neu.

### 🎉 Die erste Version für alle
- **Gegensprechanlage und Türklingel:** Rufe von Raum zu Raum an, mit Bild, Chat und Hauskonferenz. Klingelt es, erscheint das Livebild auf deinen Geräten.
- **Messenger und Festnetz:** WhatsApp, Telegram, Signal, Matrix, Discord (experimentell) und die Xplora-Uhr in einer Karte. Dazu Festnetz über FRITZ!Box oder SIP.
- **Babyphone (experimentell):** Ein Tablet, Handy oder eine Kamera hört im Kinderzimmer zu und meldet, wenn dein Kind weint. Die Erkennung läuft lokal, mit Einschlafmusik und Bildschirmschoner.
- **Türassistent, Familiengruppe und Live-Übersetzung (experimentell):** Der Assistent fragt an der Tür, wer da ist, und öffnet sie nie selbst. Chats aus verschiedenen Messengern lassen sich verbinden und fremdsprachige Nachrichten übersetzen.
- **Datenschutz:** Hinterlassene Türnachrichten und Medien aus Anrufen löschen sich nach Ablauf der 24 Stunden jetzt von selbst.
- **Von 2.x oder 3.0.0-rc umsteigen:** Die alte Nummer ist höher, deshalb wird 1.0.0 nicht angeboten. Wähle im Marketplace bei ChatAssistant **Erneut herunterladen** und dort 1.0.0. Einstellungen und Daten bleiben erhalten.

---

## [1.0.0-rc.37] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards einmal neu.

### ✨ Neu
- **Einschlafmusik mit dem Bildschirmschoner starten:** Unter **Musik automatisch starten** wählst du jetzt **Aus**, **Mit dem Babyphone** oder **Mit dem Bildschirmschoner**. Deine bisherige Einstellung bleibt erhalten.

### 🔧 Geändert
- **Nach dem Timer bleibt es still:** Ist die Musik abgelaufen oder von dir gestoppt, beginnt sie nicht mehr von selbst, wenn der Bildschirmschoner wieder erscheint. Startest du ihn selbst, spielt sie erneut.
- **Laufendes Babyphone:** Unter **Technische Details** zeigt ein farbiger Punkt, ob das Erkennungsmodell läuft. Mikrofonwerte stehen in Klartext, und was der Browser nicht verrät, fehlt. Die Vorschau im Hochformat hat keine schwarzen Ränder mehr.

---

## [1.0.0-rc.36] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards einmal neu.

### ✨ Neu
- **Übersichtlichere Ansicht am laufenden Babyphone:** Oben steht, ob es aktiv oder pausiert ist. Ein Balken zeigt, wie laut das Mikrofon den Raum hört. Vorschau und Kamera wechselst du direkt im Bild, verbundene Geräte stehen in einer Liste, und **Stoppen** ist ein roter runder Knopf. Mikrofonwerte findest du unter **Technische Details**.

### 🐛 Behoben
- **Eufy-Türklingel:** War ein hängender Videostream inzwischen von selbst beendet, versuchte ChatAssistant keinen neuen Start. Jetzt startet es das Livebild noch einmal.

---

## [1.0.0-rc.35] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards einmal neu.

### ✨ Neu
- **Babyphone mit einem Tipp starten:** Neben der Babyphone-Kachel steht jetzt **Babyphone starten**. Ein Tipp startet sofort mit den Einstellungen und Empfängern vom letzten Mal. Die Kachel erscheint auf jedem Gerät nach dem ersten normalen Start. Der Startdialog zeigt jetzt auch deine letzten Feineinstellungen.
- **Akku-Warnung für das Gerät im Kinderzimmer:** Hängt es nicht am Strom oder fällt der Akku unter 20 %, bekommt das Elterngerät einen Hinweis und das Handy eine Mitteilung. Chrome und Edge melden den Akkustand von selbst. Auf iPhone und iPad wählst du einmal den Akkusensor der Home-Assistant-App aus. In Safari und Firefox geht es nicht.
- **Babyphone in der Statistik:** Der Reiter **Statistik** zeigt Laufzeit, Alarme je Geräusch und Ausfälle.
- **Ungelesene Nachrichten für Kinder:** Im Kinder-Messenger zeigen die Chats und die Seitenleiste, wie viele Nachrichten noch ungelesen sind. Telegram erfährt nicht, wann dein Kind liest.

---

## [1.0.0-rc.34] - 2026-12-24

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards einmal neu.

### 🐛 Behoben
- **Falsche Meldungen über ungültige Anmeldungen:** War ChatAssistant während eines Neustarts von Home Assistant offen, rief es Bilder und Medien danach mit alten Adressen ab. Home Assistant meldete das als fehlgeschlagene Anmeldung. Mit eingeschalteter IP-Sperre hätte das eigene Gerät gesperrt werden können. Jetzt holt ChatAssistant nach dem Verbinden neue Adressen.
- **Sprachnachrichten und Videos im Anruf-Chat:** Die Wiedergabe bricht nicht mehr ab, wenn eine neue Nachricht ankommt.

---

## [1.0.0-rc.33] - 2026-12-23

**Bitte nach dem Update Home Assistant neu starten.** Bis dahin kommen Musikleiste und Motivwechsel am Elterngerät nicht an, sobald eigene Bilder gewählt sind.

### ✨ Neu
- **Eigene Bilder, Videos und Musik fürs Babyphone:** Im Startdialog gibt es **Dateien hochladen**. Du kannst sie auch selbst in die Medienordner `babyphone/pictures` und `babyphone/music` legen. Geeignete Formate und Größen stehen direkt am Knopf und ausführlich im Wiki.
- **Acht neue Motive für den Bildschirmschoner:** Wal und Quallen, Fuchs im Winterwald, Leuchtturm, Weltraum-Reise, Schlittenfahrt, Eulenfamilie, Heißluftballons und Seerosenteich.
- **Steuerleiste beim Bewegen der Maus:** Im Bildschirmschoner erscheint sie ohne Klick. Auf Tablet und Handy tippst du wie bisher.

### 🐛 Behoben
- **Türklingel-Einstellungen:** Speichern scheiterte, wenn ein ausgewähltes Gerät offline war. Eine leere Auswahl setzte still den alten Wert wieder ein. Dasselbe Problem beim Speichern gab es bei den Handys für Xplora-Nachrichten.
- **Mikrofon am iPhone:** Anrufe und Sprachnachrichten geben jetzt eine Tonsperre frei, die das Babyphone oder die Türklingel hinterlassen kann.

### 📄 Lizenz
- ChatAssistant steht unter der MIT-Lizenz. Die Hinweise der mitgelieferten Bibliotheken liegen bei.

---

## [1.0.0-rc.32] - 2026-12-23

**Bitte nach dem Update Home Assistant neu starten.**

### 🐛 Behoben
- **Ungelesene Nachrichten in der Seitenleiste:** Die Zahl fehlte, wenn das Plugin Custom Sidebar installiert ist. Jetzt ist sie auch dort zu sehen.
- **Zahl zu niedrig:** Hast du einen Chat erst in ChatAssistant und danach am Handy gelesen, wurden neue Nachrichten nicht vollständig gezählt. Das betraf Installationen ohne Lesebestätigungen. WhatsApp meldet das Lesen am Handy nicht, dort kann die Zahl weiterhin zu niedrig sein.
- **Chat im Raum-Code:** Nachrichten, Bilder, Videos und Sprachnachrichten kamen nicht an. Beide Seiten brauchen diese Version. Die Kopfzeile sagt jetzt richtig, dass dieser Chat nicht gespeichert wird.

---

## [1.0.0-rc.31] - 2026-12-23

**Bitte nach dem Update Home Assistant neu starten.** Bis dahin erscheint die Musiksteuerung am Elterngerät nicht.

### ✨ Neu
- **Musik und Bildschirmschoner im laufenden Babyphone wechseln:** Tippe am Kindergerät auf den Bildschirmschoner und wähle **Musik** oder **Motiv**. Am Elterngerät findest du das Motiv in der aufgeklappten Musikleiste.

### 🔒 Datenschutz-Texte berichtigt
- **Raum-Code:** Die Karte behauptete, deine IP-Adresse werde nicht weitergegeben. Das war falsch. Der öffentliche Vermittlungsserver `0.peerjs.com` sieht unter anderem IP-Adresse, Namen und Home-Assistant-Adresse, und auch dein Gegenüber kann deine IP-Adresse erfahren. Am Verhalten hat sich nichts geändert.
- **Anrufbuch:** Festnetzanrufe sehen immer alle im Haushalt, auch bei der Einstellung für eigene Anrufe. Das steht jetzt dabei.

### 🐛 Behoben
- **Englische Texte:** Vier fehlende Übersetzungen ergänzt und mehrere Formulierungen verbessert.

---

## [1.0.0-rc.30] - 2026-12-23

**Bitte nach dem Update Home Assistant neu starten.** Bis dahin erscheint die Musiksteuerung am Elterngerät nicht.

### ✨ Neu
- **Sieben Einschlaflieder:** Darunter „Guten Abend, gut’ Nacht“ und „Der Mond ist aufgegangen“, gespielt von Spieluhr, Harfe, Glockenspiel, sanftem Klavier oder Kalimba. **Alle Lieder** spielt sie nacheinander oder zufällig. Alle Melodien sind gemeinfrei, das Gerät erzeugt den Klang selbst.
- **Fünf Naturklänge:** Regen, Herzschlag, sanfter Wind, Bachplätschern und Lagerfeuer.

### 🐛 Behoben
- **Fehlalarm durch Einschlafmusik:** Hört das Babyphone bei laufendem Klang oder eigener Musik ein Weinen, blendet es die Musik für höchstens vier Sekunden aus. Ist das Weinen noch da, kommt sofort der Alarm. Sonst war es die Musik. Das gilt nicht für Musik über einen externen Lautsprecher.
- **Empfindlichkeit:** Laufende Musik macht die automatische Weinerkennung nicht mehr unempfindlicher.

---

## [1.0.0-rc.29] - 2026-12-23

### ✨ Neu
- **Einschlafmusik vom Elterngerät steuern:** In der Babyphone-Ansicht zeigt eine Leiste, was läuft und wie lange noch. Von dort startest und stoppst du die Musik, schaltest weiter und änderst Lautstärke, Timer und Quelle. Bei Musik über einen Lautsprecher gibt es kein „Weiter“.
- **Lautstärke begrenzen:** Am Kindergerät legst du die kleinste und größte Lautstärke fest. Das gilt auch für die Fernbedienung.
- **Liedtitel im Bildschirmschoner:** Er erscheint passend zum Motiv. Ist „Bewegung reduzieren“ eingeschaltet, steht er still.

### 🐛 Behoben
- **Ein Gerät, ein Eintrag:** Dasselbe Gerät erscheint nicht mehr mehrfach, wenn sich die Adresse ändert (zu Hause und unterwegs) oder der Speicher der App geleert wurde. Vorhandene Doppelte werden zusammengeführt, ein von Hand vergebener Name bleibt. Nach einer neuen Anmeldung im Browser kann trotzdem ein neuer Eintrag entstehen.
- **Alte Geräte:** Nie benannte Geräte verschwinden nach 7 statt 30 Tagen.
- **Geplante Nachrichten:** Eine während des Versands geänderte oder gelöschte Nachricht wird nicht mehr versehentlich gesendet, und Wiederholungen nach einem Fehler laufen zuverlässig.
- **Matrix:** Eine leere Antwort des Servers bringt den Abruf nicht mehr durcheinander.
- **Protokoll:** Der WhatsApp-Zugangsschlüssel und Inhalte geplanter Nachrichten stehen nicht mehr darin.

---

## [1.0.0-rc.28] - 2026-12-23

### ✨ Neu
- **Ungelesene Nachrichten in der HA-Seitenleiste:** Am ChatAssistant-Eintrag steht auf jeder HA-Seite, wie viele Nachrichten ungelesen sind. Gezählt werden Messenger, Xplora und Chats zwischen deinen Geräten, stummgeschaltete Messenger-Chats nicht. Die Messenger-Zahl sehen nur Administratoren. Abschalten: Einstellungen → Gerät.
- **Fünf neue Bildschirmschoner fürs Babyphone:** Glühwürmchen-Wiese, Schäfchen zählen, Pilzwald, Kleiner Drache und Wolkenzug der Kuscheltiere. Ist am Gerät „Bewegung reduzieren“ eingeschaltet, steht das Bild still.

### 🐛 Behoben
- **„Nur die Handys der angerufenen Person“:** Ist zu dieser Person kein Handy hinterlegt, geht der Anruf-Push nicht mehr an die Handys der anderen.
- **Anonyme Benachrichtigungen:** gelten jetzt auch für Festnetzanrufe, ohne Name, Nummer und Rückruflink.
- **Anrufliste:** Ein beschädigter Eintrag stört die übrigen nicht mehr.
- **Protokoll:** Fehler beim Senden von Anruf-Pushs enthalten keine Handynamen oder Inhalte mehr.
- **Start nach einem Speicherfehler:** Beim erneuten Versuch bleiben keine Reste des ersten zurück.
- **Gelesen in einem Tab:** senkt die Zahl auch in anderen Tabs und Geräten, selbst ohne Lesebestätigungen.

---

## [1.0.0-rc.27] - 2026-12-23

### 🎨 Verbessert
- **Babyphone zeigt nur noch passende Geräte:** Oben stehen Geräte, die online, schon ausgewählt, selbst benannt oder einem Benutzer zugeordnet sind. Gleichnamige Offline-Geräte erscheinen nur einmal. Alles Übrige liegt zugeklappt unter „Ältere Geräte“ und bleibt wählbar.

### 🐛 Behoben
- **Babyphone-Fenster auf dem iPhone:** hält Abstand zur Dynamic Island und zum unteren Rand.

---

## [1.0.0-rc.26] - 2026-12-23

### ✨ Neu
- **Babyphone meldet Ausfälle:** Fällt das Gerät im Kinderzimmer 30 Sekunden aus oder pausiert die Geräuscherkennung, geht ein Push an die Handys, die auch den Weinalarm bekommen. Bei Rückkehr folgt eine Entwarnung, beim normalen Stoppen kommt nichts. Am Elterngerät ertönt nach 20 Sekunden ohne Verbindung ein Warnton, bis du ihn quittierst.
- **Babyphone übersteht einen HA-Neustart:** Bleibt der Tab im Kinderzimmer offen, macht es danach von selbst weiter.
- **Weinen und Ausfall als dringender Push:** kommt auch bei Stummschaltung durch, wenn iOS kritische Hinweise für die HA-App erlaubt. Administratoren können das in den Feineinstellungen für alle Babyphones abschalten.
- **Empfänger merken:** Einmal angehakte Geräte sind beim nächsten Start vorausgewählt. Auch Geräte, die gerade offline sind, lassen sich wählen und verbinden sich später von selbst. Die Handywahl für den Alarm bleibt ebenfalls gespeichert.

### 🐛 Behoben
- **Ein Fehler beim Melden beendet das Babyphone nicht mehr:** Die Meldung wird wiederholt, Bild, Ton und Erkennung laufen weiter.
- **Bildschirm bleibt an:** auch nachdem am Sendegerät die App gewechselt wurde.
- **Schnellantworten für Besucher** („Paket ablegen“ …) erscheinen nur noch bei Türklingel-Anrufen, nicht mehr zwischen Stationen im Haus.
- **Optionen → Karte anzeigen:** Gibt es die Seite schon, ist „beibehalten“ vorausgewählt. Ein schnelles OK entfernt sie nicht mehr aus der Seitenleiste.
- **Optionsmenü:** Statuszeilen erscheinen in der Sprache des Benutzerkontos.

### 🧩 App „Babyphone (ChatAssistant)“ 0.2.1
- Meldet sich beim Abschalten ordentlich ab, damit kein Fehlalarm kommt.

---

## [1.0.0-rc.25] - 2026-12-22

### ✨ Neu
- **Türassistent an einer Stelle:** Alle Einstellungen für den Türassistenten stehen jetzt in den Integrationsoptionen unter „Türassistent“: Betriebsart (klassische KI an der Station oder autonomer Dialog an der Eufy-Klingel), Besuchsarten, Kurztexte, Telegram-Ziel. Eigene Dialoge lassen sich dort bearbeiten, durchspielen und zurücksetzen. Bestehende Einstellungen werden übernommen. Admins sehen im Reiter Türklingel, ob etwas fehlt, mit Link zur Einrichtung.

### 🐛 Behoben
- **Babyphone-Einschlafmusik auf dem iPhone:** Blieb die Audio-Uhr des Browsers stehen, kam kein Ton, und „Musik stoppen“ reagierte nicht mehr. Die Karte startet den Ton jetzt im Tipp, prüft, ob er wirklich läuft, versucht es einmal neu und meldet sonst „Der Browser gibt gerade keinen Ton aus“. „Musik stoppen“ wirkt immer nach einer Sekunde.
- **Einschlafmusik mit dem Bildschirmschoner:** Ist „Mit dem Babyphone starten“ an, startet die Musik auch, wenn der Bildschirmschoner erscheint – außer sie wurde von Hand gestoppt.
- **Hinweis beim Löschen des Anrufbuchs:** sagt jetzt, dass auch alle Messenger-Zähler zurückgesetzt werden.

### 📝 Doku
- Schnellstart nach einem Durchlauf auf frischem Home Assistant korrigiert (README, Wiki DE/EN).

---

## [1.0.0-rc.24] - 2026-12-22

### ✨ Neu
- **Babyphone: eigene Einschlafmusik:** Statt der eingebauten Klänge spielt das Tablet Musik aus einem Ordner der HA-Medienbibliothek (z. B. eigene MP3s), zufällig und wiederholt, oder die Musik läuft über einen HA-Lautsprecher, auch als Spotify-Playlist. Timer, Lautstärke und „bei Weinen leiser“ gelten auch hier.
- **Lautsprecher-Musik zuverlässig beendet:** Den Timer führt Home Assistant selbst. Fällt das Tablet aus, stoppt der Lautsprecher trotzdem; danach kommt die vorherige Lautstärke zurück, außer jemand hat sie inzwischen von Hand geändert.
- **Babyphone-App 0.2.0:** Kamera direkt aus HA wählen statt Stream-Adresse eintragen, Empfänger per Name, startet automatisch mit HA. Die Zugangsdaten der Kamera bleiben in HA.
- **Kinder-Messenger: Hinweis nur an die Eltern:** Erreicht ein Kind das Sendelimit, geht auf Wunsch eine Push-Nachricht an ausgewählte Eltern-Handys – mit Kind und Kontakt, ohne Nachrichtentext. Ohne Auswahl bleibt die bisherige HA-Meldung.

### 💄 Oberfläche
- **Rot nur noch bei Fehlern:** Babyphone-Status grün, „Nicht stören“ mit 🌙 und violettem Punkt, „Schließen“ im Klingel-Pop-up und weitere Knöpfe neutral, Aufnahme grün, Löschen und Tür öffnen orange. Rot bleibt für Fehler, Ablehnen und Auflegen.
- **Hauskonferenz:** Kopfzeile zeigt „(1 Station)“ bzw. „(2 Stationen)“.

### 📝 Doku
- Neue Funktionen für 1.0.0 beschrieben, README-Einstieg, Datenschutz und Bedrohungsmodell, Babyphone-App und Einschlafmusik (DE/EN), alle Screenshots im neuen Design.

---

## [1.0.0-rc.23] - 2026-12-22

### ✨ Neu
- **Babyphone: Bildschirmschoner und Einschlafmusik:** Das Tablet im Kinderzimmer zeigt nach einstellbarer Zeit einen dunklen Sternenhimmel oder Mond. Auf Wunsch spielt es Spieluhr, rosa Rauschen oder Meeresrauschen mit Timer und sanftem Ausblenden – lokal erzeugt, ohne Downloads. Die Musik geht nicht ins Eltern-Audio und löst die Weinen-Erkennung nicht aus (Echounterdrückung). Einstellungen im Startdialog unter „Bildschirmschoner“ und „Einschlafmusik“.
- **Babyphone als eigene App (Version 0.1.0):** Die neue HA-App „Babyphone (ChatAssistant)“ hört den Ton einer oder mehrerer Kameras ab, erkennt Weinen mit demselben Modell und Training wie die Karte und meldet es über die gewohnten Wege (Popup, Push, Uhr). Ein Tablet im Kinderzimmer ist dafür nicht nötig. Zuhören dürfen nur die eingetragenen Empfänger mit Leserecht auf die Kamera.

### 🔒 Sicherheit
- **Kinder-Messenger begrenzt den Versand:** Pro Kind und Kontakt höchstens 20 Nachrichten in 10 Minuten und 200 in 24 Stunden (einstellbar, 0 = aus). Danach blockiert der Versand mit einem Hinweis; in Home Assistant erscheint einmal pro Zeitraum eine Meldung ohne Nachrichtentext.

---

## [1.0.0-rc.22] - 2026-12-22

### ✨ Neu
- **Großeltern-Netz meldet sich laut:** Hilfe- und Rauchmeldungen eines Freundes kommen als kritische Handy-Benachrichtigung an (iPhone: klingelt auch bei Stummschalter und Fokus; Android: Alarm-Kanal) und werden auf Wunsch auf den Echos angesagt – auch in der Ruhezeit. Einstellbar in den Optionen beim Großeltern-Netz: „Alarmmeldungen laut zustellen“ (Standard an), dazu „Handys für kritische Meldungen“ und „Alarm auf Echo ansagen“ (beide anfangs leer bzw. aus).

### 💄 Oberfläche
- **Babyphone-Popup wie bei der Türklingel:** gleicher Kopf mit ✕, Bild ohne Player-Leiste, runde Knöpfe für Ton, Sprechen und Vollbild.
- **Babyphone-Startdialog aufgeräumt:** Geräusche als antippbare Chips, alles Weitere unter „Feineinstellungen“, „Babyphone starten“ bleibt unten sichtbar. Passt auf ein kleines Handy ohne Scrollen.

---

## [1.0.0-rc.21] - 2026-12-22

### ✨ Neu
- **Türklingel-Push zeigt, was gesagt wurde:** Die Handy-Nachricht des Türassistenten („Besuch meldet sich an der Tür.“, „Der Besuch hat ein Ziel genannt.“ …) enthält in der zweiten Zeile die Worte des Besuchs, z. B. „Besuch: Ich möchte zu Frau Muster“ (bis 160 Zeichen). Nur auf dem Handy, nicht in Echo- oder Lautsprecher-Ansagen; lehnt der Besuch das Mitschreiben ab, bleibt der Text weg.
- **Babyphone merkt sich die Elterngeräte:** Ein Elterngerät verbindet sich nach Standby, Neuladen oder App-Neustart von selbst wieder, bis der Sender gestoppt wird. Ein Alarm-Push öffnet direkt die Live-Ansicht.

### 🐛 Behoben
- **Kein Ton beim Zuhören an der Türklingel und beim Babyphone auf dem iPhone:** Ist der Stummschalter an, blieb der Ton stumm – trotz voller Lautstärke. Jetzt spielt die Karte als Medienwiedergabe und ist auch bei Stummschalter zu hören. Laufende Anrufe bleiben unberührt.
- **Türklingel-Ton zu leise (Eufy):** Der Ton der Klingel kam kaum hörbar an. Die Karte verstärkt ihn jetzt automatisch (bis 24-fach) und begrenzt Spitzen, damit nichts übersteuert.
- Gesprächsname in der Anruf-Kachel wird sicher angezeigt; Fehlertexte werden begrenzt (CodeQL).

---

## [1.0.0-rc.20] - 2026-12-22

### 🔒 Sicherheit
- **Messenger per Sprache nur für Admins, wenn getippt:** Ein HA-Benutzer ohne Admin-Rechte (z. B. ein Kinderkonto) konnte über das getippte Assist alle Messenger-Chats vorlesen lassen und an jeden Kontakt schreiben und so die Freigaben des Kinder-Messengers umgehen. Jetzt antwortet Assist dann „Messenger per Sprache dürfen nur Administratoren nutzen.“ Am Sprachsatelliten (ohne Anmeldung) bleibt es wie eingestellt. Offene Rückfragen („senden“?) gelten nur noch für denselben Benutzer am selben Gerät.

### 📝 Dokumentation
- **Bedrohungsmodell** ([docs/BEDROHUNGSMODELL.md](docs/BEDROHUNGSMODELL.md)): was ChatAssistant schützt, wem es vertraut, jede Schutzregel mit Code und Test, bewusst in Kauf genommene Risiken.
- **Datenflüsse** um Messenger per Sprache, Kinder-Messenger, Großeltern-Netz, Haus-Durchsage und Gedächtnis-Suche ergänzt; SECURITY.md nennt die laufenden Scans (CodeQL, Bandit, pip-audit).

---

## [1.0.0-rc.19] - 2026-12-22

### ✨ Neu
- **Messenger per Sprache (Assist):** „Schick eine Nachricht an Anna auf WhatsApp: Bin gleich da“, „Was hat Anna geschrieben?“, „Lies meine neuen Nachrichten vor“ und „Antworte: Ok“ – für alle verbundenen Messenger. Vor dem Senden fragt Assist nach („senden“ / „nicht senden“, abschaltbar). Standardmäßig aus, einschalten unter Optionen → Vorlesen; dann kann jeder am Assist-Gerät Nachrichten lesen und senden.
- **Kinder-Messenger:** Ein HA-Benutzer ohne Admin-Rechte (z. B. dein Kind) bekommt in der Karte nur Telegram und nur die Kontakte, die du freigibst – reiner Text, ohne Medien, Links oder Weiterleitungen. Freigaben wirken sofort, auch bei offener Karte. Das Kind schreibt über dein Telegram-Konto.
- **Großeltern-Netz:** Hilfe-Taster und Rauchmelder melden sich bei genau einem ausgewählten befreundeten Haushalt als Benachrichtigung. Senden und Empfangen gibst du getrennt frei.
- **Haus-Durchsage mit Antworten:** `chatassistant.announce_with_replies` schickt eine Durchsage an ausgewählte Handys (Companion-App), optional an Stationen und Echos. Auf dem Handy gibt es Antwortknöpfe (Standard „Komme“, „5 Minuten“, „Bin unterwegs“); ein Live-Ereignis zählt mit, Skripte bekommen das Ergebnis zurück.
- **Haus mit Gedächtnis:** `chatassistant.search_transcripts` durchsucht deine Gesprächsprotokolle lokal nach Stichworten – jeder sieht nur, was er sehen darf.

### 🐛 Behoben
- **Babyphone:** Das Video läuft beim Zuschauen zuverlässig an, und nach einem Verbindungsabbruch verbindet sich die Karte von selbst wieder – so oft wie nötig.

---

## [1.0.0-rc.18] - 2026-12-22

### ✨ Neu
- **Babyphone als Geräuschwächter:** Unter „Was soll erkannt werden?“ wählst du frei aus, worauf das Babyphone achtet: Baby, Hund, Katze, Maus, Alarm oder ein eigenes Geräusch – einzeln, zu zweit oder alle zusammen. Jedes mit eigener Schwelle, Dauer, Pause zwischen Meldungen, eigenen Empfängern und optionalem Frigate-Sensor. Standard bleibt nur Baby, die Weinerkennung ist unverändert.
- **Ein Sensor je Geräusch:** Für jedes der sechs Geräusche gibt es einen eigenen Sensor, der anzeigt, wann es erkannt wurde. Ohne laufendes Babyphone steht er auf „aus“.

### 🎨 Aufgeräumt
- **Kamera- und Klingelansicht in Gruppen:** Gegensprechen (Zuhören und Sprechen als große Kacheln, Halb-Duplex als Schalter), Kurzantworten als Raster, „Tür öffnen“ abgesetzt und die letzten Klingel-Ereignisse als eigene Liste. Vollbild sitzt als Symbol in der Bildecke. Gleiche Ordnung im Klingel-Popup. Funktionen unverändert.

---

## [1.0.0-rc.17] - 2026-12-21

### ✨ Neu
- **Babyphone lernt dazu:** Nach einem Alarm kannst du in der Karte oder im Push „Stimmt“ oder „Fehlalarm“ antippen, und „Weinen wurde übersehen“ markiert die letzten zehn Sekunden. Daraus passt sich die Weinerkennung an dein Kind und deinen Raum an. Gespeichert werden nur abstrakte Merkmale, nie Ton, lokal in Home Assistant (höchstens 2.000 Beispiele).
- **Training automatisch oder per Dienst:** Nach 40 neuen Beispielen trainiert ChatAssistant selbst, oder du rufst `chatassistant.babyphone_retrain` auf. Wird das Ergebnis bei der Prüfung schlechter, bleibt das bisherige Modell aktiv. `chatassistant.babyphone_reset` oder „Gelerntes zurücksetzen“ löscht alles Gelernte.
- **Rechte:** Das gemeinsame Modell gilt nur für Babyphones, die ein Admin gestartet hat; bewerten dürfen freigegebene Zuschauer und eingetragene Handys.

---

## [1.0.0-rc.16] - 2026-12-21

### ✨ Verbessert
- **Eigene Weinerkennung im Babyphone:** Ein mitgelieferter, speziell auf Babyweinen trainierter Zusatz (3,6 KB) ergänzt YAMNet. In der Messung stieg die Trefferquote von 90 % auf 92,5 %, Fehlalarme sanken von 3 auf 2 bei 280 anderen Geräuschen. Fällt der Zusatz aus, nutzt das Babyphone automatisch die bisherige Erkennung.
- **Mikrofon ohne Sprachfilter:** Das Babyphone schaltet Echo- und Rauschunterdrückung sowie die automatische Lautstärkeregelung des Browsers ab, damit Weinen nicht weggefiltert wird. Unterstützt ein Gerät das nicht, läuft es wie bisher weiter; das Babyphone zeigt an, welche Filter wirklich aus sind.
- **Ruhepegel automatisch einmessen:** Der Vorfilter steht jetzt standardmäßig auf „automatisch“ und misst in den ersten 25 Sekunden das Grundrauschen im Raum. Ein fester Wert (1–100) bleibt einstellbar.

---

## [1.0.0-rc.15] - 2026-12-21

### ✨ Verbessert
- **Babyphone erkennt Weinen zuverlässiger:** Kurze Atempausen unterbrechen die Erkennung nicht mehr, Wimmern zählt mit, und die Tonfenster überlappen sich. In einer Messung mit 40 Wein-Aufnahmen stieg die Trefferquote von 68 % auf 90 %, bei weiterhin 0 Fehlalarmen auf 200 anderen Geräuschen.
- **Neue Einstellungen:** Empfindlichkeit der Weinerkennung (niedrig/mittel/hoch) und eine eigene Vorfilter-Schwelle, ab der die Erkennung überhaupt anspringt, getrennt vom Lautstärke-Alarm.

---

## [1.0.0-rc.14] - 2026-12-21

### ✨ Neu
- **Babyphone (experimentell):** Ein Raum mit Kamera oder Mikrofon kann als Babyphone laufen. Eine mitgelieferte Weinerkennung (YAMNet, läuft lokal im Browser, keine Cloud) unterscheidet Weinen von anderen lauten Geräuschen; die Lautstärke bleibt als Vorfilter und Ausweichlösung. Optional bestätigt oder löst ein Frigate-Sensor den Alarm aus. Meldung und Sensor zeigen, wodurch der Alarm kam. Das Paket wird dadurch etwa 5 MB größer.

---

## [1.0.0-rc.13] - 2026-12-21

### 🐛 Fehlerbehebungen
- **Zuhören an der Eufy-Klingel:** „Zuhören“ in der Kamera-Ansicht und im Klingelfenster spielt jetzt den Ton von der Tür. ChatAssistant holt ihn selbst über eufy-security-ws, weil die Eufy-Integration nur Bild liefert. Geht auch während du sprichst. Experimentell, nur für Admins.
- **Türansagen nicht mehr abgeschnitten:** Vor jeder Ansage und beim Sprechen laufen 0,8 s Stille, damit der Klingellautsprecher bereit ist („Komme gleich“ statt nur „gleich“). Im Testdienst `door_talkback_test` mit `lead_in_ms` einstellbar.

---

## [1.0.0-rc.12] - 2026-12-21

### 🐛 Fehlerbehebungen
- Der Knopf **„Tür öffnen“** in der Kamera-Ansicht ist wieder da, auch wenn der Türassistent auf „autonom“ steht. KI und Push-Nachricht können die Tür weiterhin nicht öffnen.
- **Sprechen** und **Kurztexte** gibt es bei Eufy-Klingeln jetzt direkt in der Kamera-Ansicht und im Klingelfenster, ohne eigene Tür-Station. Wer spricht, übernimmt das Gespräch vom Türassistenten. Nur für Admins.

---

## [1.0.0-rc.11] - 2026-12-21

### 🎨 Design
- **Klingeln und eingehende Anrufe im Home-Assistant-Design:** Klingelkarte, Vollbild, Türklingel-Ansicht und Anruf-Popup sehen jetzt wie normale HA-Karten aus (Theme-Farben, HA-Knöpfe) statt im iPhone-Stil. Alle Funktionen bleiben gleich.

---

## [1.0.0-rc.10] - 2026-12-21

### ✨ Neu
- **Xplora – Ankunft zu Hause:** Neuer Schalter „Ferien und Feiertage berücksichtigen“ mit Bundesland. An gesetzlichen Feiertagen und – mit einem gewählten Schulferien-Kalender – in den Ferien wird keine Ankunft erwartet. Das Formular hat eine kurze Einleitung, Gruppen und einheitliche Felder.

### 🎨 Design
- **Xplora-Kopfzeile:** Uhrauswahl, Aktualisieren, Anrufen und Integration stehen in einer Zeile. Bei schmaler Karte zeigen die Knöpfe nur Symbole.

---

## [1.0.0-rc.9] - 2026-12-21

### ✨ Neu
- **Familiengruppe:** Eine Brücke verbindet 2–8 Chats aus verschiedenen Messengern (WhatsApp, Telegram, Signal, Discord, Matrix). Nachrichten erscheinen in den anderen Chats als „Name: Text“, jede Brücke hat einen eigenen Reiter in der Karte.
- **Beitritt nur mit Zustimmung:** Jedes Mitglied bekommt im eigenen Messenger eine Einladung mit Einladendem, Gruppe und Mitgliedern und antwortet mit JA oder NEIN. Die Einladung gilt 7 Tage, STOPP verlässt die Gruppe jederzeit. Vor der Zustimmung wird nichts gespiegelt. Bestehende Brücken fragen alle Mitglieder neu.
- **Live-Übersetzung:** Mit einer KI-Aufgabe (Optionen → Transkription & Übersetzung) übersetzt ChatAssistant fremdsprachige Nachrichten automatisch in die Haussprache und zeigt sie unter dem Original. Antworten lassen sich per Knopf in die Sprache des Chats übersetzen, Anruf-Untertitel des Gegenübers erscheinen zusätzlich in der Haussprache. Ohne KI-Aufgabe bleibt alles aus.
- **Live-Übersetzung pro Chat:** Im Chat-Infofenster lässt sich die automatische Übersetzung für einzelne Chats ausschalten. Manuelles Übersetzen bleibt möglich.
- **Experimentell gekennzeichnet:** KI-Türassistent, Familiengruppe und Live-Übersetzung tragen in Optionen, Karte und README den Hinweis „Experimentell“. Sie sind neu und können sich noch ändern.

### 🐛 Fehlerbehebung
- Türassistent: „Hallo, hier ist …“ führte zur Frage nach dem Paketdienst. „hier“ zählt nicht mehr als Paket-Stichwort.
- Türassistent (Eufy): Die Ansage wird etwas schneller gesendet (Tempo 0,8, alle 51,2 ms) – Gewinner des Hörtests an der Klingel.

---

## [1.0.0-rc.8] - 2026-12-20

### 🐛 Fehlerbehebung
- Türassistent (Eufy): Die Ansage an der Klingel klingt deutlich flüssiger. Neuer Standard nach Hörtest an der Klingel: Stereo, 16 kbit/s, Vorpuffer und etwas schnelleres Senden. Der bisherige Standard bleibt als Testvariante `rc6`.

---

## [1.0.0-rc.7] - 2026-12-20

### ✨ Neu
- Testdienst `chatassistant.door_talkback_test` mit sechs optionalen Stellschrauben: Bitrate, Mono/Stereo, Abtastrate, Vorpuffer, Stückgröße und Sendetempo. Damit lassen sich Einstellungen für die Türansage direkt an der Klingel vergleichen, ohne neue Version.
- Drei neue Hörvarianten zum Vergleichen: `fast`, `fast_buffer_4`, `mono_8000`.

---

## [1.0.0-rc.6] - 2026-12-20

### 🐛 Fehlerbehebung
- KI-Türassistent (Eufy): Sprachausgabe an der Klingel neu abgestimmt (16 kHz Stereo, niedrigere Bitrate, gleichmäßiger Takt) gegen abgehackte Ansagen.

### ✨ Neu
- Admin-Dienst `chatassistant.door_talkback_test`: spielt einen Testsatz an der Türklingel ab – ohne Klingeln, Push oder Protokoll, mit wählbaren Klangvarianten zum Vergleichen.
- Debug-Statistik pro Ansage (Sendedauer, Verspätungen, Lücken).

---

## [1.0.0-rc.5] - 2026-12-20

### 🐛 Fehlerbehebung
- KI-Türassistent (Eufy): Beendet die Klingel die Sprechverbindung gleich nach dem Start, versucht der Assistent es einmal erneut; direkt nach einem vorigen Gespräch wartet er, bis der Sprechkanal frei ist.
- Gleichmäßigere Sprachausgabe an der Tür (kleiner Vorpuffer, stabiler Takt) gegen abgehackte Ansagen.
- Der Gesprächsabschluss (Speichern, Entscheidung, Meldung nach innen) hat eigene Zeitlimits; ein Timeout dort macht ein erfolgreiches Gespräch nicht mehr zum Fehler.

---

## [1.0.0-rc.4] - 2026-12-20

### 🐛 Fehlerbehebung
- KI-Türassistent (autonom): Beim echten Klingeln an einer Eufy-Türklingel brach das Gespräch nach gut einer Sekunde ohne Begrüßung ab. Die Sprechverbindung startet jetzt erst, wenn das Livebild steht; ein abgelehntes Beenden überdeckt nicht mehr den eigentlichen Fehler.
- Ausführlichere Debug-Logs für den Türassistenten (Befehle, Antworten der Klingel, Gesprächsschritt) – ohne Audiodaten und Seriennummer.

### 🧪 Tests
- UI-Tests kennen den Admin-Reiter „Türklingel“ wieder.

---

## [1.0.0-rc.3] - 2026-12-20

### 🎨 Bedienung
- „Navigation anpassen“ in den Einstellungen ist jetzt eine kompakte Zeile mit Knopf „Anpassen“ (wie „Nicht stören“ und „Lautlos“). Die Reiterliste mit ↑/↓, Anzeigen und „Standard wiederherstellen“ öffnet sich in einem Dialog; die Zeile zeigt, wie viele Reiter sichtbar sind.

---

## [1.0.0-rc.2] - 2026-12-20

### 🛡️ Sicherheit
- Der Türöffner-Knopf in der Push-Benachrichtigung gilt nur noch für genau dieses Klingeln, nur 3 Minuten lang und nur für Empfänger der Benachrichtigung oder Admins. Gleiches gilt für „Ablehnen“ bei Festnetzanrufen.
- Strengere Rechte für Nicht-Admins: keine Übernahme fremder Stationen, gemeinsame Kontakte nur durch Admins, Rundsendung und Transkription nur als Admin-Dienst, kein SIP-Passwort und Telefonbuch nur mit eigener Station, Schnappschüsse begrenzt.
- Kontakte und Medien von Freunden: Speicherlimit für empfangene Medien, Freundschaftsanfragen nur an öffentliche HTTPS-Adressen, im Zustimmungsdialog steht immer der gespeicherte Name.
- Neue Einladungscodes nutzen eine 12-stellige PIN; ältere 6-stellige Codes funktionieren weiter.
- Die Diagnose-Datei enthält keine Zugangsdaten mehr, nur geprüfte Schalter.
- Automatische Sicherheitsscans (CodeQL, Bandit, pip-audit) in jedem Pull Request.

### 📖 Doku
- README, SECURITY.md und Wiki laden ausdrücklich dazu ein, ChatAssistant selbst zu prüfen – auch mit der eigenen KI. Datenfluss-Doku um gemeinsame Kontakte und Diagnose ergänzt.

---

## [1.0.0-rc.1] - 2026-12-20

### 🎉 Neustart der Versionsnummern
- ChatAssistant startet in der Community als **1.0.0**. Die hohen Nummern aus der privaten Entwicklungsphase sind archiviert ([docs/archive](docs/archive/README.md)). Wer bereits eine 2.x- oder 3.0.0-rc-Version installiert hat, bekommt 1.0.0 nicht automatisch angeboten (die alte Nummer ist höher): im Marketplace bei ChatAssistant „Erneut herunterladen“ wählen und die neueste Version nehmen. Einstellungen und Daten bleiben erhalten.

### 🛡️ Sicherheit & Datenschutz
- **Prüfen erwünscht:** Neue [SECURITY.md](SECURITY.md) mit privatem Meldeweg für Sicherheitslücken. ChatAssistant wird mit KI-Unterstützung entwickelt – prüft den Code gern auch mit eurer eigenen KI, jeder Fund macht es besser.
- **Welche Daten wohin gehen:** Neue Übersicht [Datenflüsse](docs/DATENFLUSS.md) – jede Verbindung nach außen mit Zweck, Daten und Abschaltweg.

### 🚪 Türassistent
- **Schnellantworten im Push:** „Komme gleich“, „Bitte abstellen“, „Morgen wiederkommen“ oder „Ich übernehme“ direkt aus der Handy-Benachrichtigung – der Satz wird sofort an der Tür gesprochen (Deutsch/Englisch, einstellbar).

---
