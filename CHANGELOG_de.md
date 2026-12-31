# Versionshistorie & Changelog: ChatAssistant

Alle nennenswerten Änderungen an diesem Projekt werden in dieser Datei dokumentiert.
Die Geschichte vor 1.0.0 (private Entwicklungsphase) steht in [docs/archive](docs/archive/README.md).

---

## [1.0.9] - 2026-12-31

**Bitte nach dem Update Home Assistant neu starten.** Lade danach offene Dashboards auf allen Geräten einmal neu.

### 🔒 Sicherheit
- **Anrufverlauf:** Angaben eines Raumpartners zur Anrufart werden jetzt geprüft und im Verlauf nur noch als Text behandelt. Bitte aktualisieren, wenn du Räume mit anderen nutzt.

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
