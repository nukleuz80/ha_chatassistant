# Versionshistorie & Changelog: ChatAssistant

Alle nennenswerten Änderungen an diesem Projekt werden in dieser Datei dokumentiert.

---

## [3.0.0-rc.7] - 2026-12-20

### 🚪 Türassistent
- **Nachfragen verstanden:** Sagt der Besucher „wie bitte“, „nicht verstanden“ oder spricht Englisch, wiederholt der Assistent sofort den letzten Satz – auf Englisch, wenn Englisch gesprochen wurde (höchstens dreimal).
- **Niemand zu Hause?** Optional kann der Besuch eine Nachricht hinterlassen (bis 20 s). Ausgewählte Handys bekommen Text und einen geschützten Audiolink (24 Stunden); Ruhezeiten gelten.
- Stabiler: Stream wird sauber beendet, verspätetes Audio und hängende Abläufe werden abgefangen.
- Neue Doku im README und Wiki.

### 🧭 Navigation selbst sortieren
- Reiter der Karte per Ziehen (PC) oder langem Drücken (Handy) verschieben, unter **Einstellungen › Navigation anpassen** auch ausblenden. Gespeichert pro HA-Benutzer.

### ⚙️ Optionen
- Das Optionsmenü zeigt pro Bereich nur noch, was eingeschaltet ist, als ruhiger Text statt vieler Häkchen.
- Fix: Einstellungen unter **„Erweitert“** (z. B. „Mitschrift als HA-Benachrichtigung“) werden jetzt gespeichert.
- Spracherkennung wird als **lokal** oder **Cloud** gekennzeichnet; neue Anleitung „Transkription komplett lokal“ (Whisper über Wyoming).

### 🧹 Aufgeräumt
- Lautlos-Schalter von Geräten, die 30 Tage nicht online waren, verschwinden automatisch; gleich heißende Geräte bekommen eine Kurz-ID.
- Der geänderte Name oben rechts bleibt nach einem Neustart erhalten.
- Matrix-Raum **#chatassistant:matrix.org** unter Hilfe & Kontakt.

---

## [3.0.0-rc.6] - 2026-12-19

### 🚪 Autonomer Türassistent (neu, Vorschau)
- Neuer **Modus pro Türstation**: aus / assistiert / **autonom**. Im autonomen Modus begrüßt die Klingel Besucher selbst, fragt, wer da ist und zu wem er möchte, und meldet jede Antwort sofort an Echos, Lautsprecher und Handys. Standard ist „aus“ – für bestehende Installationen ändert sich nichts.
- **Gesprächsablauf frei gestaltbar**: Im neuen Flow-Editor (Einstellungen der Türstation) jeden Satz und jede Frage selbst formulieren, Regeln mit Stichwörtern (z. B. Paketdienste, Nachnahme, Unterschrift), Zeitlimits und Wiederholungen festlegen. Mit dem **Probelauf** eine Besucherantwort eintippen und sehen, welcher Schritt greift.
- Mitgelieferte Vorlage: Begrüßung, Paketdienste mit Ablagehinweis (nur wenn freigegeben), Haftungshinweis bei Ablage vor der Tür, sonst „Bitte warten Sie, ich hole jemanden.“
- **Die Tür wird nie automatisch geöffnet.** Die Entscheidung bleibt bei den Bewohnern.
- Erste Unterstützung für **Eufy-Klingeln** (über eufy-security-ws, getestet mit T8200). Sprache über die eigene Assist-Pipeline.
- Hinweis: Noch nicht im Alltag erprobt – Rückmeldungen willkommen.

---

## [3.0.0-rc.5] - 2026-12-19

### 🆘 Hilfe & Kontakt
- Neuer Bereich **Einstellungen › Hilfe & Kontakt**: Link „Neues Issue auf GitHub“ für alle, **„Fehler melden“** (Vorschau mit Schwärzung) für Admins. Matrix- und Discord-Zeilen erscheinen, sobald die Community-Links eingetragen sind.
- Die „Fehler melden“-Links in Protokollen, Anruflisten und Klingel-Ereignissen sind wieder entfernt.

### 🎙️ Restzeit-Balken rechnet richtig
- Der Balken bei Sprachaufnahmen richtet sich jetzt nach der **tatsächlich gemessenen Datenrate** und zeigt die kbit/s an. Vorher dominierte bei Signal die 5-Minuten-Grenze, sodass Standard und HD gleich aussahen.

### 🎨 Feinschliff
- Schließen-Knöpfe in allen Dialogen sind jetzt exakt rund (mind. 44 × 44 px); der Fokusring erscheint nur noch bei Tastaturbedienung.

---

## [3.0.0-rc.4] - 2026-12-18

### 🐞 Fehler melden
- Neuer Knopf **„Fehler melden“** (nur Admins): Bericht mit bearbeitbarer Vorschau, persönliche Daten werden geschwärzt, Übergabe als vorausgefülltes GitHub-Issue nur auf eigenen Klick – keine Telemetrie.
- In den Protokollen (Anrufe, Festnetz, Gesprächsprotokolle, Klingel-Ereignisse) pro Eintrag **„Diesen Fehler melden“** mit bis zu zwei Kontextzeilen davor und danach.

### ⚙️ Einstellungen übersichtlicher
- **Anrufe & Ton › „Auf allen HA-Seiten“** ist jetzt eine Zeile mit Kurzstand und Knopf **„Öffnen“**; die Einzel-Optionen (Türklingel, Anrufe, Festnetz, Rundruf, Nachrichten, Anruf auf anderen Seiten) stehen im Dialog. Gespeicherte Einstellungen bleiben erhalten.

---

## [3.0.0-rc.3] - 2026-12-18

### ✨ Neu
- **Nachrichten-Menü:** Ein ⋯-Knopf neben jeder Nachricht bündelt alle Aktionen – Antworten, Weiterleiten, **Kopieren**, Transkript, Für Ankunft übernehmen, Löschen. Die Blase zeigt nur noch den Inhalt.
- **Kopieren:** Übernimmt die komplette Nachricht (bei Sprachnachrichten das Transkript) in die Zwischenablage, mit Bestätigung „Kopiert“.
- **Restzeit beim Aufnehmen:** Ein Balken zeigt während der Sprachaufnahme, wie lange du noch sprechen kannst – berechnet aus Upload-Limit und Qualitätsstufe, orange ab ~75 %, rot kurz vor Schluss; am Limit endet die Aufnahme sauber.
- **Größe vor dem Senden:** Bilder und Dateien zeigen ihre Größe im Verhältnis zum Limit.
- **Matrix:** Das Upload-Limit des eigenen Servers wird abgefragt und berücksichtigt.

### 🔧 Intern
- Wiki-Tests aktualisiert und in die CI aufgenommen; zwei fehlende Links auf der Wiki-Startseite ergänzt.

---

## [3.0.0-rc.2] - 2026-12-18

### ✨ Neu
- **Sprachqualität wählbar:** In den Einstellungen gibt es für Sprachnachrichten vier Stufen – Sparsam (24 kbit/s), Standard (32 kbit/s), Hoch (64 kbit/s) und HD (128 kbit/s). Gilt für alle Messenger und den Anruf-Chat; die Einstellung zeigt die ungefähre Größe pro Minute.
- **Klingel-Live:** Aus der Live-Ansicht direkt über die Türstation sprechen („Sprechen“), Kameraton heißt jetzt „Zuhören“. Das Ereignis-Log ist eine einklappbare Tabelle und merkt sich, ob es offen ist.

### 🔧 Intern
- Kameraverlauf-Test läuft jetzt zuverlässig (wartete nicht auf den Recorder).

---

## [3.0.0-rc.1] - 2026-12-18

### 🐛 Behoben
- **Lange Signal-Sprachnachrichten:** Sprachnachrichten an Signal werden jetzt platzsparend aufgenommen (32 kbit/s, 3 Minuten ≈ 0,8 MB statt über 4 MB). Ist eine Datei trotzdem zu groß, erscheint eine verständliche Meldung statt eines rohen Fehlercodes; HA protokolliert die Ablehnung mit Größe und Typ.

### 🔧 Intern
- Release-Kandidaten (`-rc.N`) werden wie Betas immer als Pre-release veröffentlicht.

---

## [3.0.0-beta.9] - 2026-12-18

### ✨ Neu
- **Mehrfachauswahl im Chat:** Mehrere Nachrichten auf einmal auswählen und löschen oder weiterleiten.
- **Mitglieder markieren:** In der Gruppenverwaltung lassen sich Mitglieder mit Tags versehen.

### 🐛 Behoben
- Eine abgelaufene persönliche Stummschaltung wirkte im Chat weiter. Jetzt meldet der Chat wieder wie gewohnt.

### 📚 Doku
- Neue Wiki-Seite „Assist-Nebenstelle“ mit Schritt-für-Schritt-Test für `*44`.
- Wiki auf den aktuellen Stand gebracht: veraltete Hinweise korrigiert, neue Funktionen bis beta.8 ergänzt.

---

## [3.0.0-beta.8] - 2026-12-18

### ✨ Neu
- **HA anrufen und fragen:** Über die interne Nebenstelle `*44` stellst du eine kurze Frage an einen lokalen Assist (Ollama, eigene Pipeline namens `*44`). Die Antwort hörst du nur am Hörer, Gesprächsinhalte landen nicht im Log. Ohne passende Pipeline bleibt es beim Echo-Test.
- **Kurzbefehle per Telefontasten:** `PIN*1#` sagt den Sonnenstand an (PIN in `secrets.yaml` als `chatassistant_sun_pin`). Nach mehreren falschen Eingaben ist die Nebenstelle 5 Minuten gesperrt, auch für den nächsten Anruf. Türöffnen und andere Dienste gehen darüber nicht.

---

## [3.0.0-beta.7] - 2026-12-18

### ✨ Neu
- **Türassistent komplett:** optionaler 15-Sekunden-Timer, bevor die KI übernimmt, Kamerabild zum Besuch, Kurztexte als Telegram-Knöpfe je Besuchsart, Gruppen als Absender und Gegensprechen für Bewohner.
- **Kinderuhr „Bin unterwegs“:** Meldet die Uhr „Bin unterwegs“, merkt sich ChatAssistant die Wegzeit. Ist das Kind nicht rechtzeitig zu Hause, kommt eine sanfte Rückfrage an die Uhr und ein Hinweis an beide Eltern.
- **Archivsuche mit Verlauf:** Ein Treffer öffnet den Chat mit bis zu 20 Nachrichten davor und danach.
- **Telegram-Alben:** Zusammen gesendete Fotos erscheinen als ein Album.
- **Interne Assist-Nebenstelle `*44`** (Telefon-App, ab Werk aus): eigenes, gesichertes SIP-Konto nur im Heimnetz, Amtsleitungen bleiben gesperrt. Erster Schritt mit Echo-Test, Sprachdialog folgt.

### 🎨 Verbessert
- **Einstellungen neu geordnet** in 8 Bereiche wie bei Brainstorm: jede Seite mit „Zurück“, das speichert, Statuszeilen und aufklappbare „Erweitert“-Abschnitte. Jeder Menüeintrag hat jetzt ein Symbol.

### 🧪 Tests & Doku
- Neue Tests für Konferenzaustritt mit zwei Gästen und Stummschaltung je Nachrichtentyp.
- Analysen zu HA_SIP_Service und chat-server-addon im Ordner `docs/`.

---

## [3.0.0-beta.6] - 2026-12-17

### ✨ Neu
- **KI-Türassistent** (ab Werk aus), neuer Reiter „Türklingel“ in der Karte: Nimmt niemand an der Tür ab, tippst du auf „KI übernimmt“. Ein lokaler Assist-Agent sagt an, dass er ein digitaler Assistent ist, beantwortet Fragen aus euren „Infos für die Tür“ und nimmt alles andere auf. Er öffnet nie die Tür und sagt nichts darüber, wer zu Hause ist. Mitschrift und Kurztexte laufen live mit. Freigegebene Telegram-Kontakte können antworten, ihre Antwort hat Vorrang.
- **Besuchsarten** für den Türassistenten: Termin bzw. Physio (Kalender), Paket, Einkaufsdienst, Privatbesuch und Unbekannt. Jede hat eigene Antworten, Kurztexte und Benachrichtigungswege. Die Zuordnung erfolgt automatisch und lässt sich mit einem Klick korrigieren. Frigate-Hinweise sind optional und ab Werk aus.
- **Kinderuhr-Ankunft:** Meldet die Xplora-Uhr „Bin da“, begrüßt der Echo das Kind. Dazu spielt er hinterlegte Texte oder aufgenommene Sprachnachrichten der Eltern ab, je nach Bedingung (wer zu Hause ist, Uhrzeit, Wochentag), einmalig oder wiederkehrend. Danach geht eine Rückmeldung an die Eltern. Ab Werk aus.

### 🛠 Verbessert
- Integration Quality Scale Platin: HTTP nur über HAs eigene Sitzung, strenge Typprüfung (mypy --strict) für die ganze Integration, Testabdeckung über 97 %. Dabei wurden zwei kleine Fehler bei Freunden und Kalenderantworten behoben.

---

## [3.0.0-beta.5] - 2026-12-17

### 🛠 Verbessert
- Fehlt die eigene Adresse, über die Freunde deinen Home Assistant erreichen, zeigt HA unter Reparaturen einen Hinweis mit Lösungsweg. Er verschwindet von selbst, sobald die Adresse stimmt.
- Deutlich mehr automatische Tests (Abdeckung jetzt über 95 %).

### 📝 Doku
- Wiki „Einstellungen“ beschreibt jetzt alle Optionen, auch Xplora-Benachrichtigungen und Echo-Ansage-Lautstärken.
- Integration Quality Scale: Silber vollständig erfüllt, Gold bis auf Typisierungsthemen.

---

## [3.0.0-beta.4] - 2026-12-17

### ✨ Neu
- Freunde einladen per QR-Code funktioniert jetzt in jedem Browser: mit der Kamera scannen oder ein Foto des Codes hochladen. Der QR-Code enthält einen Link, der direkt zur Einladung führt.

### 🛠 Verbessert
- Diagnose- und Einstellungs-Entitäten sind jetzt richtig eingeordnet, selten genutzte sind ab Werk ausgeblendet. Bestehende Entitäts-IDs bleiben gleich.
- Fehlermeldungen der Integration erscheinen übersetzt auf Deutsch und Englisch.
- Backup: Ein abgeschaltetes Nachrichtenarchiv wird übersprungen. Nach einem Fehler beim Backup schreibt das Archiv sofort weiter.
- WAHA-App: Anleitung zum Aktualisieren ergänzt.

### 📝 Doku
- README und Wiki beschreiben alle Optionen, Entitäten, Beispiele und bekannte Grenzen vollständig (Integration Quality Scale: Silber-Belege, Gold-Doku).

---

## [3.0.0-beta.3] - 2026-12-17

### ✨ Geändert
- Kann ein Gerät den Bildschirm nicht teilen (HA-App, Handy, ohne HTTPS) oder fehlt dir die Berechtigung, bleibt der Knopf ausgegraut sichtbar. Ein Hinweis beim Drüberfahren und ein kleines Fenster beim Antippen nennen den Grund, sagen, was du tun kannst, und verlinken das Wiki. Ist die Bildschirmfreigabe in den Optionen ganz aus, bleibt der Knopf weiter unsichtbar.

### 📝 Doku
- Neue Übersicht, welche Geräte und Browser den Bildschirm teilen oder nur zuschauen können.
- Funktionen, die bisher nur in Tests liefen, sind als 🧪 Experimentell gekennzeichnet: Bildschirmfreigabe, Echo-Lautstärke nach Uhrzeit samt Ausnahmen, passive Stationen und Discord.
- Aufruf, Erfahrungen mit Gerät, Browser und App zu melden.

---

## [3.0.0-beta.2] - 2026-12-17

### ✨ Neu
- Echo-Lautstärke mit Ausnahmen (Optionen → „Ansagen & Namen“ → „Ausnahmen & Echo-Lautstärke“): Ausgewählte Ansagearten (Audio- und Videoanrufe, Hauskonferenzen, Xplora-Nachrichten) bleiben abends auf der Tageslautstärke. Jedes Echo kann eigene Werte für Tag und Minimum bekommen. Die Ruhezeit gilt weiterhin.

### 🐛 Behoben
- Eine entzogene Bildschirmfreigabe gilt sofort auch in bereits offenen Karten.
- Echo-Ansagen halten die Sprechpause auch ein, wenn sich die Lautstärke nicht ändert.
- Passive Stationen übernehmen einen geänderten Gerätenamen; beim Rundruf zählen sie nicht als erreichbare Gegenstelle.
- Wer die Erreichbarkeit auf einer Seite ohne ChatAssistant-Karte ausschaltet, beendet die Station dort wirklich.
- WhatsApp-Umfragen erscheinen auch nach einem Neustart wieder aus dem Archiv.
- Messenger-Archiv: Gelöschte Umfragen verschwinden, abgelaufene Nachrichten werden nicht mehr kopiert oder angezeigt, Stimmen während einer Sicherung gehen nicht verloren.
- Signal: Einmalansicht und Ablaufzeit bleiben erhalten, Kontakte und Profilbilder werden aufgefrischt.

### 📝 Doku
- README, Wiki und Entwurf der Release-Notes für 3.0.0 aktualisiert; Konzept für Fernsteuerung im Hausanruf (docs/KONZEPT_fernsteuerung.md).

---

## [3.0.0-beta.1] - 2026-12-16

### ✨ Neu
- Echo-Ansagen nach Uhrzeit leiser (Optionen → „Ansagen & Namen“ → „Lautstärke nach Uhrzeit“): tagsüber eine feste Lautstärke (Standard 6), ab einer Startzeit (Standard 18 Uhr) jede Stunde eine Stufe leiser bis zum Minimum (Standard 3). Danach stellt ChatAssistant die vorherige Lautstärke wieder her. Standardmäßig aus.
- Geräte können als Station erscheinen, sobald irgendeine Home-Assistant-Seite offen ist (Optionen → „Erreichbarkeit auf allen HA-Seiten“, einstellbar). Solche Stationen werden nur angezeigt: Sie sind dadurch nicht automatisch erreichbar und greifen nicht aufs Mikrofon zu. Mehrere Tabs ergeben keine doppelten Stationen.

### 🧪 Tests
- Neue Prüfungen für Fehler im Messenger-Archiv und bei Signal (aus dem Review), die in den nächsten Betas behoben werden.

---

## [2.78.0-beta.3] - 2026-12-16

### ✨ Neu
- Bildschirmfreigabe einstellbar (Optionen → „Bildschirmfreigabe“): getrennt für Hausanrufe und Gespräche mit Freunden erlauben, festlegen wer teilen darf (alle, nur Admins, ausgewählte Benutzer), Qualität „Scharf“ (bis 1080p, 15 fps) oder „Flüssig“ (bis 720p, 30 fps) und optional Ton mitschicken (Chrome am PC). Home Assistant prüft die Berechtigung vor jeder Freigabe.
- Ohne Ton-Freigabe bleiben Anrufe technisch unverändert; die zusätzliche Tonleitung entsteht erst beim Teilen mit Ton.

---

## [2.78.0-beta.2] - 2026-12-16

### ✨ Geändert
- Der erste Reiter mit den Stationen heißt jetzt „Chat“ statt „Start“.

---

## [2.78.0-beta.1] - 2026-12-16

### 🐛 Behoben
- Enthält 2.75.12: Signal-Chats zeigen das Profilbild des Kontakts.

---

## [2.77.0-beta.9] - 2026-12-16

### 🐛 Behoben
- Enthält 2.75.11: „Neuer Chat“ bei Signal zeigt wieder alle Kontakte.

---

## [2.77.0-beta.8] - 2026-12-16

### 🐛 Behoben
- Enthält 2.75.10: „Neuer Chat“ bei Signal zeigt nur noch Kontakte mit Signal-Konto.

---

## [2.77.0-beta.7] - 2026-12-16

### 🐛 Behoben
- Enthält 2.75.9: „Neuer Chat“ zeigt bei Signal die Kontakte des gekoppelten Handys mit Suche, statt nur nach einer Nummer zu fragen.

---

## [2.77.0-beta.6] - 2026-12-16

### ✨ Neu
- Reiter „Telefon“: Verpasste Festnetz-Anrufe stehen jetzt als Zahl am Hörersymbol, der Reiter ist hervorgehoben und pulsiert kurz bei einem neuen verpassten Anruf – wie beim Xplora-Reiter. Öffnen des Reiters setzt die Zahl zurück; der Stand gilt auf allen Geräten des Benutzers. Gezählt werden höchstens die letzten 7 Tage.

---

## [2.77.0-beta.5] - 2026-12-16

### 🐛 Behoben
- Enthält den Fix aus 2.75.8: In „Mikrofon & Ton einstellen“ bewegt sich der Pegelbalken jetzt auch am iPhone.

---

## [2.77.0-beta.4] - 2026-12-16

### 🐛 Behoben
- Enthält den Fix aus 2.75.7: Im Klingel-Pop-up erscheint die Abfrage „Tür öffnen?“ wieder darüber statt unsichtbar dahinter, und eine Bestätigung öffnet die Tür auch nach „Schließen“.

---

## [2.77.0-beta.3] - 2026-12-16

### 🐛 Behoben
- Enthält den Fix aus 2.75.6: „Anrufen“ → „Telefon-App auf diesem Gerät“ öffnet bei Xplora-Uhren jetzt die Telefon-App, danach steht die Nummer im Dialog.

---

## [2.77.0-beta.2] - 2026-12-15

### 🐛 Behoben
- Der Reiter „Protokolle“ zeigte in Klammern die Zahl aller gespeicherten Protokolle, sodass sie nie verschwand. Jetzt zählt er nur Protokolle, die seit deinem letzten Öffnen des Reiters dazugekommen sind; beim Öffnen verschwindet die Zahl. Der Lesestand liegt in deinem HA-Profil und gilt auf allen deinen Geräten.

---

## [2.77.0-beta.1] - 2026-12-15

### 🐛 Behoben
- Gleicher Inhalt wie 2.76.0-beta.10, nur neu nummeriert: GitHub und der Marketplace sortieren „beta.10“ hinter „beta.9“. Wer Beta-Versionen nutzt, bekam deshalb beta.9 statt beta.10 angeboten oder sogar zurückinstalliert.

---

## [2.76.0-beta.10] - 2026-12-15

### ✨ Neu
- Xplora: Kommt eine neue Nachricht von einer Uhr an, erscheint oben in der Karte ein Banner wie „Neue Sprachnachricht von Jonathan“. Ein Tipp darauf öffnet direkt den Chat mit dieser Uhr. Das Banner verschwindet nach 10 Sekunden, beim Schließen oder sobald der Chat offen ist.
- Xplora: Solange Nachrichten ungelesen sind, ist der Xplora-Reiter hervorgehoben und pulsiert beim Eingang kurz. Im Kartenkopf zeigt ein Punkt ungelesene Nachrichten an. Bei reduzierter Bewegung bleibt es bei der Farbe.

---

## [2.76.0-beta.9] - 2026-12-15

### ✨ Neu
- Xplora: Die Kurztexte stehen nicht mehr fest unter dem Chat. Ein Knopf neben dem Nachrichtenfeld öffnet sie als Pop-up. Ein Tipp auf einen Kurztext sendet ihn und schließt das Pop-up; ein angefangener Text im Eingabefeld bleibt stehen. Eigene Kurztexte legst du direkt im Pop-up an oder löschst sie dort. Escape oder ein Tipp daneben schließt es.

---

## [2.76.0-beta.8] - 2026-12-15

### ✨ Neu
- Xplora: Ungelesene Nachrichten sind jetzt sichtbar. Der Reiter zeigt „Xplora (n)“, jede Uhr ihre eigene Zahl. Neue Nachrichten erscheinen sofort, ohne Neuladen. Der Lesestand gilt pro Home-Assistant-Benutzer.
- Xplora: Optional gibt es eine Push-Nachricht aufs Handy mit Direktlink zum Chat, einem Antworten-Knopf und bei Bildern einer geschützten Vorschau. Ebenfalls optional sagen Echos neue Textnachrichten an. Beides ist ab Werk aus und hält die Ruhezeit ein (Einstellungen → Ansagen).

### 🐛 Fehlerbehebung
- Xplora: Sprachnachrichten aus der Karte kommen jetzt auf der Uhr an. Die Karte wandelt die Aufnahme vor dem Senden selbst in AMR um, das Format, das die Uhren abspielen. Bisher ging sie als MP3 raus, weil FFmpeg in Home Assistant kein AMR erzeugen kann, und die Uhr zeigte „Dieser Nachrichtentyp wird zur Zeit nicht unterstützt“.

---

## [2.76.0-beta.7] - 2026-12-15

### 🐛 Fehlerbehebung
- Anrufe zu Freunden und Partner-Häusern: Lehnt die Gegenseite ab oder legt sie auf, wird der Anruf jetzt auch intern vollständig beendet. Bisher blieb er in der Diagnose als laufend stehen.
- Spracheingabe: Die Aufnahme endet jetzt genau an der Zeitgrenze. Bisher ging der letzte Block noch ein Stück darüber hinaus.
- Sprachnachrichten-Abschrift: Wird sie abgebrochen (z. B. Ansicht geschlossen), läuft FFmpeg nicht mehr im Hintergrund weiter.
- Telefonbuch: Die Höchstzahl von 5000 Kontakten gilt jetzt für FRITZ!Box und CardDAV zusammen. Bisher konnte CardDAV noch Kontakte über die Grenze hinaus hinzufügen.
- Telefonie: Lehnt die Telefon-App das Passwort gleich beim Start von Home Assistant ab, erscheint jetzt der Dialog zum erneuten Anmelden. Bisher fehlte er in diesem Fall.
- Signal: Eine gesendete Kontaktkarte lässt sich auch über die Aktion nicht mehr bearbeiten. In der Karte war das Bearbeiten schon gesperrt.

---

## [2.76.0-beta.6] - 2026-12-15

### ✨ Verbesserung
- Xplora: Lädt die Uhr, steht das jetzt direkt in der Kopfzeile: Ladesymbol und „83 % · Lädt“. In der Statistik zeigt die Kachel „Laden“ ein Ladesymbol, „Lädt nicht“ erscheint grau. Die Xplora-Cloud meldet den Ladestatus bei manchen Uhren (z. B. X6S) nie; die Xplora-Integration ab v1.6.1-beta.5 erkennt ihn deshalb am Akkuverlauf (steigt = lädt; bleibt ab 80 % stehen, z. B. Akkuschonung = lädt nicht).

---

## [2.76.0-beta.5] - 2026-12-15

### 🐛 Fehlerbehebung
- Xplora: Eine ausgeschaltete Uhr wird jetzt als offline angezeigt, wenn sie nicht mehr antwortet. Bisher stand dort weiter „online“.
- Xplora: Ein Akkustand, der älter als zwei Stunden ist, erscheint grau und mit Alter, z. B. „3 % · vor 2 Tagen“. „Aktualisiert vor …“ zeigt die Zeit des letzten echten Standorts statt der letzten Abfrage. Am genauesten mit Xplora-Integration ab v1.6.1-beta.3 (Attribut `battery_time`).

---

## [2.76.0-beta.4] - 2026-12-15

### 🐛 Fehlerbehebung
- Dialoge liegen jetzt über dem ganzen Bildschirm statt nur über der Karte. Auf dem Handy war die Karte kürzer als der Bildschirm, dadurch blieb „Datenschutz & Transparenz“ auch mit beta.3 abgeschnitten.

---

## [2.76.0-beta.3] - 2026-12-14

### 🐛 Fehlerbehebung
- Lange Dialoge (z. B. „Datenschutz & Transparenz“) wurden auf dem Handy unten abgeschnitten; die Knöpfe darunter waren nicht erreichbar. Dialoge lassen sich jetzt in sich scrollen.

---

## [2.76.0-beta.2] - 2026-12-14

### 💬 Messenger-Karte
- Globale Suche über alle Chats und eine Chat-Info mit Mitgliedern, Beschreibung und Gruppenverwaltung (Mitglieder hinzufügen/entfernen, Admin vergeben, Beschreibung ändern, neue Gruppe anlegen).
- Kontakte aus dem Telefonbuch teilen, Umfragen anlegen und abstimmen, Sticker und GIFs senden.

### 🧩 Weitere Grundlagen (Bedienung in der Karte folgt)
- Mehrere Nachrichten auf einmal löschen oder weiterleiten.
- Selbstlöschende Nachrichten und „einmal ansehen“, wo das Netz es kann.
- Member-Tags und Gruppen-Ereignisse (Beitritt, Austritt, Umbenennung).

### 🛡️ Zuverlässiger (Home-Assistant-Qualitätsstufe Silber)
- Läuft ein Messenger-Zugang ab (WhatsApp/WAHA, Signal, Matrix, Discord, Telefon-App), meldet Home Assistant „Neu anmelden“ statt still zu scheitern.
- Verbindungssensoren werden „nicht verfügbar“, wenn der Dienst weg ist; im Log steht einmal der Ausfall und einmal die Wiederkehr statt Fehlerflut.
- Entladen und Neuladen der Integration beendet alle Hintergrundarbeiten sauber.
- Fehler in ChatAssistant-Aktionen (Skripte, Automationen) kommen als verständliche Home-Assistant-Meldung zurück.
- Einstellungen im Wiki vollständig beschrieben.

---

## [2.76.0-beta.1] - 2026-12-14

### 📞 Erreichbar in mehreren Tabs
- Ist Home Assistant in mehreren Tabs offen, übernimmt pro Gerät genau ein Tab die Verbindung und klingelt. Alle anderen Tabs zeigen den Anruf trotzdem an und können annehmen, ablehnen oder antworten.
- Klingelt es in einem Tab im Hintergrund, blinkt der Tab-Titel („📞 Anruf von …“). Auf Wunsch kommt zusätzlich eine Browser-Benachrichtigung (Knopf „Browser-Benachrichtigungen erlauben“).

### 💬 Neue Nachrichten auf allen HA-Seiten
- Neues Häkchen „Neue Nachrichten“ unter „Auf allen HA-Seiten“, pro Gerät, Standard aus. Eingeschaltet erscheint auf Seiten ohne Karte ein kleiner Hinweis mit Absender und erster Zeile; Tippen öffnet den Chat.
- Neuer Schalter in den Integrationsoptionen („Erreichbarkeit“): schaltet ChatAssistant auf Seiten ohne Karte ganz ab.
- Auf Seiten ohne Karte startet ChatAssistant schlanker: Messenger, Transkription und Videotechnik laden erst, wenn sie gebraucht werden.

### 🧩 Grundlagen für Umfragen und Gruppen
- Backend für Umfragen (anlegen, abstimmen, Archiv) und für Gruppenverwaltung mit Rechten in der Chat-Info. Die Bedienung in der Karte folgt.
- Intern: die WebSocket-Befehle sind nach Bereichen aufgeteilt. Für Nutzer ändert sich nichts.
## [2.75.8] - 2026-12-16

### 🎙️ Mikrofon & Ton: Pegel bewegt sich auch am iPhone
- In „Mikrofon & Ton einstellen“ lief am iPhone das Kamerabild, der Pegelbalken blieb beim Sprechen aber leer. Safari hatte die Audiomessung angehalten, weil sie erst nach der Mikrofon-Freigabe startete. Sie startet jetzt direkt beim Tipp auf „Vorschau“.

---

## [2.75.7] - 2026-12-16

### 🔔 Türklingel: „Tür öffnen“ funktioniert wieder im Klingel-Pop-up
- Die Abfrage „Tür öffnen?“ lag unsichtbar hinter dem Klingel-Pop-up. Ein Tipp auf „Tür öffnen“ schien nichts zu tun, die Abfrage tauchte erst nach „Schließen“ auf. Jetzt erscheint sie sofort darüber.
- Bestätigst du die Abfrage, öffnet die Tür auch dann, wenn das Pop-up inzwischen geschlossen ist. Vorher wurde sie dann stillschweigend verworfen.
- Hinweise wie „Türsummer ausgelöst“ sind über dem Pop-up jetzt ebenfalls sichtbar.

---

## [2.75.6] - 2026-12-16

### ⌚ Xplora: Uhr über die Telefon-App anrufen
- „Anrufen“ → „Telefon-App auf diesem Gerät“ öffnet jetzt die Telefon-App mit der Nummer der Uhr. In der Home-Assistant-App am Handy passierte vorher nichts.
- Im Dialog steht danach die Nummer. Öffnet sich keine Telefon-App (z. B. am PC), kannst du sie von dort abtippen.

---

## [2.75.5] - 2026-12-14

### 🔔 Türklingel: Standbild und Live klar unterscheidbar
- Solange kein Video läuft, steht „Standbild · aktualisiert alle 2 s“ statt nur „Standbild“. Das alle zwei Sekunden neu geladene Kamerabild ist so nicht mehr mit Live-Video zu verwechseln.
- Die Karte findet das Video jetzt auch, wenn es tiefer im Player steckt, und startet es selbst (stumm), damit öfter „Live“ erscheint.
- Ein Tipp auf die Statusanzeige blendet eine kurze Diagnose ein (welcher Player, Videozustand, Verbindung). Startet das Video nicht, steht dieselbe Diagnose einmal in der Browser-Konsole.

---

## [2.75.4] - 2026-12-14

### 🔔 Eufy-Türklingel zeigt wieder zuverlässig Bild
- Läuft der Stream der Eufy-Türklingel schon (z. B. für Frigate), nutzt ChatAssistant ihn mit, statt einen zweiten zu starten.
- Hängt ein Stream, der keine Bilder liefert, wird er einmal beendet und neu gestartet.
- Reißt die Verbindung zur Eufy-App ab, lädt ChatAssistant die Eufy-Integration einmal neu und versucht es erneut, höchstens alle 10 Minuten.

---

## [2.75.3] - 2026-12-14

### 📞 Wählen aus jeder Karte
- Behebt einen Fehler aus 2.75.2: Waren mehrere ChatAssistant-Karten im selben Fenster geladen, schlug Wählen in der Karte fehl, die nicht selbst angemeldet war, obwohl sie „Bereit“ zeigte. Jetzt reicht jede Karte Wählen, Annehmen, Auflegen, Stummschalten, Halten und Tonwahl an die angemeldete Karte weiter.
- Eingehende Anrufe und der Gesprächsstand erscheinen in allen geöffneten Karten.

---

## [2.75.2] - 2026-12-13

### 📞 Festnetz meldet sich wieder zuverlässig an
- Pro Browser-Tab meldet sich nur noch eine Karte am Telefon an. Bisher konnten mehrere Instanzen (Popup, Editor-Vorschau, zweite Karte) gleichzeitig Anmeldungen erzeugen, bis die Telefon-App neue Anmeldungen ablehnte und die Karte bei „Verbindet …“ hängen blieb. Wird die angemeldete Karte geschlossen, übernimmt eine andere offene Karte.
- Nach einer abgelehnten Anmeldung versucht die Karte es mit Wartezeit erneut; ↻ im Telefon-Reiter baut die Anmeldung sofort neu auf.
- Ist die Telefon-App länger als 2 Minuten nicht erreichbar, erscheint ein Reparaturhinweis. Er verschwindet von selbst, sobald sie wieder läuft.
- Hinweis für Automationen: Der Fehlercode für die nicht erreichbare Telefon-App heißt jetzt `ami_unreachable` statt `unreachable`. Neu sind die Telefon-Ereignisse `ami_unreachable` und `ami_recovered`.
- Telefon-App 2026.12.7: alte Anmeldungen werden verdrängt statt neue abgelehnt (`max_contacts = 5`, `remove_existing`); Asterisk-Paketversionen sind fest vorgegeben.

---

## [2.75.1] - 2026-12-13

### 🛠️ Qualität: Bronze-Stufe komplett
- Alle Regeln der Bronze-Stufe der Home-Assistant-Qualitätsskala sind erfüllt.
- Dienste, WebSocket-Befehle und Ansichten antworten ohne geladene Integration jetzt geordnet mit „nicht geladen“, statt mit einem Fehler abzubrechen.
- Beim Neuladen der Integration bleibt nichts Altes im Speicher zurück; Stern-Markierungen werden nicht mehr von einer veralteten Kopie überschrieben.
- Alle Entitäten nutzen eine gemeinsame Basis. Namen und IDs deiner Entitäten bleiben unverändert.
- Im Wiki gibt es eine Anleitung zum vollständigen Entfernen und die fehlenden Dienste `weekly_review` und `doorbell_test`.

---

## [2.75.0] - 2026-12-13

### 🔗 Linkvorschau in Messenger-Chats
- Unter der ersten Adresse einer Nachricht erscheint eine kleine Vorschau mit Bild, Titel, Seitenname und kurzer Beschreibung. Tippen öffnet den Link in einem neuen Tab.
- Beim Schreiben zeigt die Karte die Vorschau unter dem Eingabefeld; mit ✕ lässt sie sich für diese Nachricht ausblenden.
- Vorschauen werden erst geladen, wenn die Nachricht sichtbar wird. Bilder kommen nur über Home Assistant, der Browser ruft keine fremden Seiten auf. Ist die Option **Lokale Linkvorschau abrufen** aus, erscheint nichts.

### 🛠️ Qualität (Quality Scale Bronze, Schritte 2–4)
- Der Dienst **Wochenrückblick** ist immer vorhanden und meldet verständlich, wenn ChatAssistant nicht geladen ist.
- Lässt sich der eigene Speicher beim Start nicht laden, versucht Home Assistant die Einrichtung später erneut. Ein nicht erreichbarer Messenger hält den Start nicht mehr auf.
- Fernzugriff: Adresse und TURN-Server werden beim Speichern geprüft (http(s)-Adresse, `turn:`/`turns:`).
- Aufgeräumte Markendateien, Übersicht der Abhängigkeiten. Kürzeres README, ausführliche Anleitung im Wiki.

---

## [2.74.2] - 2026-12-13

### 🔗 Linkvorschau (Vorbereitung)
- Neue Einstellung **Lokale Linkvorschau abrufen** (Standard: an). Home Assistant holt Titel, Beschreibung und ein kleines Vorschaubild zu Links selbst ab, ohne fremden Vorschaudienst. Interne Adressen im Heimnetz werden nie abgerufen. Die Anzeige in der Karte folgt in einer der nächsten Versionen.

### 🛠️ Qualität
- Einrichtung: Hilfetexte zur Auswahl von Seitenleiste und Dashboard-Ansicht.
- Vollständige Tests für Einrichtung und alle Einstellungsschritte (Quality Scale Bronze, Schritt 1).

---

## [2.74.1] - 2026-12-13

### 🛠️ Behoben
- **Xplora: eigene Kurztexte** werden jetzt in deinem Home-Assistant-Profil gespeichert statt nur im Browser. Sie bleiben erhalten, wenn die App ihren Speicher leert, und erscheinen auf allen Geräten, auf denen du angemeldet bist. Bisher gespeicherte Kurztexte werden beim ersten Öffnen übernommen.

---

## [2.74.0] - 2026-12-13

### ⭐ Markierte Nachrichten
- Im Nachrichtenmenü gibt es **Markieren** und **Markierung entfernen**. Markierte Nachrichten tragen einen kleinen Stern.
- Der neue Filter **Markiert** in der Chatliste zeigt alle markierten Nachrichten. Ein Tipp öffnet den Chat an der richtigen Stelle.
- Markierungen folgen der eingestellten Aufbewahrungsdauer der Nachrichten. Wird ein HA-Benutzer gelöscht, verschwinden auch seine Markierungen.

### 🛠️ Qualität
- Hassfest-Prüfung wieder sauber: fehlende Abhängigkeiten ergänzt, Adressen in den Einrichtungstexten werden als Platzhalter eingesetzt.
- Neu: `quality_scale.yaml` mit dem Stand für die Integration Quality Scale von Home Assistant (Ziel Bronze).

---

## [2.73.0] - 2026-12-13

### 💬 Messenger: Erwähnen, Standort, Entwürfe, Filter und Emojis
- **@Erwähnungen:** Tippst du in einem Gruppenchat `@`, schlägt die Karte Mitglieder vor (Pfeiltasten, Enter, Tab oder Tippen). Erwähnte Namen werden hervorgehoben; Nachrichten, in denen du erwähnt wirst, sind farbig markiert und der Chat zeigt in der Liste ein `@`.
- **Standort:** Empfangene Standorte erscheinen als schlichte Karte mit Name, HA-Zone, Adresse und Koordinaten, ohne externe Kartenbilder; ein Tipp öffnet OpenStreetMap. Administratoren können über das Anhang-Menü den eigenen Standort (erst nach Bestätigung) oder eine HA-Zone senden.
- **Entwürfe:** Angefangener Text bleibt pro Chat erhalten, auch nach dem Wechseln oder Neuladen, und steht als „Entwurf: …“ in der Chatliste. Alte Entwürfe verschwinden nach 30 Tagen.
- **Chatliste filtern:** Chips für Alle, Ungelesen, Gruppen und Angeheftet.
- **Emoji-Auswahl** im Eingabefeld, mit zuletzt verwendeten Emojis.

### ⭐ Markierte Nachrichten (Vorbereitung)
- Das Backend speichert Stern-Markierungen getrennt pro HA-Benutzer (bis 2000 je Benutzer); gelöschte Nachrichten verlieren ihren Stern. Die Bedienung in der Karte folgt.

---

## [2.72.0] - 2026-12-13

### 💡 Brainstorm-Vorschläge aus Gesprächsprotokollen
- Neue Option (ab Werk aus): Nach jedem gespeicherten Gespräch sucht der KI-Assistent im Hintergrund nach Aufgaben, Ideen, Einkäufen und Terminen.
- Du bekommst eine Push-Nachricht wie „3 Vorschläge gefunden“ mit Direktlink. Im Reiter **Protokolle** wählst du aus, was nach Brainstorm übernommen wird, oder verwirfst alles. Ohne Bestätigung entsteht nichts.
- Vorschläge sehen nur Gesprächsbeteiligte und Administratoren. Cloud-KI nur mit Zustimmung; Raum-Gespräche mit externen Partnern sind ausgenommen.
- Bereits vorhandene Einträge (gleicher Text und gleicher Termin) werden nicht doppelt angelegt.

### 📍 Standort und @Erwähnungen (Vorbereitung)
- Messenger melden jetzt Standorte und @Erwähnungen und können sie senden, wo der Dienst das erlaubt. Die Anzeige in der Karte folgt in einer der nächsten Versionen.

### 🩺 Diagnose-Download
- Unter Geräte & Dienste → ChatAssistant → **Diagnose herunterladen** gibt es jetzt eine Diagnosedatei für Fehlermeldungen. Zugangsdaten, Telefonnummern und Tokens werden geschwärzt.

### 🧩 Lokale Apps Signal, WhatsApp (WAHA) und Telefon
- Watchdog: Hängt eine App, startet HA sie neu. Einstellungen mit deutschen und englischen Beschriftungen, eigene Änderungsprotokolle.

### 🛠️ Stabilität
- Beschädigte Zeitstempel im Chatarchiv und kaputte Einträge bei geplanten Nachrichten bringen den Start nicht mehr durcheinander.
- Viele neue automatische Tests (Telefonie, Freunde, Konferenz, Benachrichtigungen, Xplora, Hilfsmodule) und eine Prüfung jedes Pull-Requests auf GitHub.
- Plan für einen KI-Türassistenten (docs/PLAN_tuerassistent.md).

---

## [2.71.0] - 2026-12-13

### 🖥️ Bildschirm im Anruf teilen
- Neuer Knopf **Bildschirm teilen** in der Anrufleiste. Er ersetzt das Kamerabild durch deinen Bildschirm oder ein Fenster. Endet die Freigabe (Knopf oder Browser-Leiste), wechselt der Anruf zurück zur Kamera.
- Funktioniert bei Direktanrufen, in der Hauskonferenz, im Raum und mit Freunden als Gästen.
- Teilen geht im Desktop-Browser über HTTPS. Auf Handy und Tablet ist der Knopf ausgeblendet, geteilte Bildschirme lassen sich dort aber ansehen.
- Bei reinen Audioanrufen ist der Knopf ausgeblendet.

---

## [2.70.0] - 2026-12-13

### ↪️ Nachrichten weiterleiten
- Im Nachrichtenmenü gibt es jetzt **Weiterleiten**. Du wählst einen Chat aus allen Messengern, mit Suche.
- WhatsApp, Telegram und Discord leiten innerhalb des eigenen Netzes direkt weiter, so wie in der App.
- Bei Signal, Matrix und zwischen verschiedenen Messengern wird die Nachricht als **neue Nachricht** gesendet (Text und ein Anhang). Vor dem Senden steht dabei, welcher Weg genommen wird.
- Weitergeleitete Nachrichten, die bei dir ankommen, sind mit „Weitergeleitet“ gekennzeichnet, soweit der Messenger das meldet.
- Nur für Administratoren, wie Bearbeiten und Löschen.

---

## [2.69.0] - 2026-12-13

### ⌚ Neue Xplora-Auslöser für Automationen
- Vier neue Vorlagen in der Automationen-Ansicht: neue Chat-Nachricht von der Uhr, Akkustand unter einer frei wählbaren Schwelle, Laden beginnt, Laden endet.
- Neue Nachrichten lösen das Ereignis `chatassistant_xplora_message` aus, wenn der Verlauf aktualisiert wird. Es enthält nur Uhr, Richtung, Medientyp und Zeit, nie den Nachrichtentext, und kommt nach einem Neustart nicht doppelt.
- Das Wiki zeigt alle zehn Xplora-Auslöser mit YAML-Beispielen.

### 🔒 KI-Auswertung ohne Werkzeuge
- Zusammenfassungen, Gesprächsauswertung und Wochenrückblick laufen nur noch mit einem KI-Assistenten, bei dem die Home-Assistant-Steuerung und Anbieterwerkzeuge (z. B. Websuche) ausgeschaltet sind. So kann ein Gesprächsinhalt nie Geräte schalten.
- Der Gesprächstext landet nicht mehr in Debug-Logs oder im Assist-Verlauf.
- **Umstellung:** Meldet ChatAssistant „Dieser KI-Assistent kann Protokolle nicht ohne Werkzeuge auswerten“, in den ChatAssistant-Optionen einen Assistenten ohne HA-Steuerung wählen (oder beim bisherigen die Steuerung ausschalten).

---

## [2.68.0] - 2026-12-12

### 💬 Messenger wie in der App
- **Reaktionen:** Emojis unter Nachrichten sehen und selbst setzen (langes Drücken, Rechtsklick oder Tastatur); erneutes Antippen nimmt die eigene Reaktion zurück. WhatsApp (WAHA), Telegram, Signal, Discord und Matrix.
- **„schreibt …“ & online:** Tipp-Anzeige im Chatkopf und in der Chatliste, bei Einzelchats Online-Status bzw. „zuletzt online“, soweit der Messenger es liefert. Eigene Tipp-Signale senden ist eine Option und ab Werk aus; es wird nie Entwurfstext übertragen.
- **Bearbeiten:** Geänderte Nachrichten zeigen „bearbeitet“, eigene Nachrichten lassen sich über das Menü bearbeiten. Verlauf und Suche zeigen den neuen Text.
- **Für alle löschen:** Eigene Nachrichten mit Bestätigung für alle löschen; gelöschte Nachrichten erscheinen als „Nachricht gelöscht“, Text und Anhänge verschwinden auch aus Archiv, Suche und Medienansicht.
- Bedienen, bearbeiten und löschen dürfen nur HA-Administratoren.
- Unter der Haube: ein gemeinsames Nachrichtenformat für alle Messenger und Fähigkeitsangaben je Messenger. Die Karte bietet nur an, was der jeweilige Messenger wirklich kann.

---

## [2.67.0] - 2026-12-12

### 🔴 Verpasstes fällt sofort auf
- Chat-, Sprach- und Videoknopf eines Kontakts pulsieren dezent, solange ungelesene Nachrichten oder verpasste Anrufe offen sind; eine Zahl zeigt, wie viele.
- Ein Anruf an den Kontakt (oder ein angenommenes Gespräch) setzt die Markierung zurück.
- Der Videoknopf ist nicht mehr farbig hervorgehoben: alle drei Knöpfe sehen gleich ruhig aus.
- Mit „Bewegung reduzieren“ im System gibt es statt des Pulsierens einen festen roten Ring.

---

## [2.66.0] - 2026-12-12

### ⌚ Xplora-Uhr steuern und mehr im Chat
- Uhr-Aktionen im Xplora-Chat: orten, aktualisieren, Meldungen abrufen. Neustart und Ausschalten der Uhr nur für Administratoren.
- Nachrichten lassen sich löschen; Emojis und kurze Videos werden im Chat angezeigt, Medien haben einen Download-Knopf.
- Die Übersicht zeigt Sicherheitszone, Entfernung, XCoins und den letzten Anruf.
- Schulzeiten und Erinnerungen: Einträge löschen, alle an- oder ausschalten, Vorlagen für Wochentage.
- Automationen können auf „Uhr eingeschaltet“ und „Anruf“ der Xplora-Uhr reagieren.
- Die Bewegungskarte zeigt die Tagesspur auch dann, wenn der Xplora-Sensor „Standortverlauf“ deaktiviert ist (Standard).

---

## [2.65.13] - 2026-12-12

- Beim Wiederverbinden mit Home Assistant bleiben ungesendete Direktchat-Entwürfe, Fokus und Textauswahl erhalten.

---

## [2.65.12] - 2026-12-12

- Im Xplora-Reiter „Schulzeiten“ lassen sich Zeitfenster mit Beginn, Ende und Wochentagen anlegen, auch bei leerer Liste.

---

## [2.65.11] - 2026-12-12

- Der Button „Erinnerung hinzufügen“ ist wieder für die ausgewählte Xplora-Uhr verfügbar, auch bei leerer Liste. Der Direktchat-Verlauf auf Home Assistant und die Verschlüsselungsoption nach Zustimmung bleiben verfügbar.

---

## [2.65.9-beta.10] - 2026-12-12

- Im Xplora-Reiter „Erinnerungen“ lassen sich Erinnerungen für die ausgewählte Uhr anlegen, auch bei leerer Liste.

---

## [2.65.9-beta.9] - 2026-12-12

- Der Xplora-Chat zeigt beim Öffnen, Aktualisieren und bei neuen Nachrichten den neuesten Eintrag. Der grüne Erreichbarkeitspunkt ist größer.
- Neuer Reiter „Erinnerungen“ für gespeicherte Xplora-Alarme. Auch bestehende Schulzeiten lassen sich bearbeiten.

---

## [2.65.9-beta.8] - 2026-12-12

- Akku in Prozent, Erreichbarkeit und Zeit seit der letzten Aktualisierung direkt an der Xplora-Uhrauswahl anzeigen.

---

## [2.65.9-beta.7] - 2026-12-12

- Kompaktere Xplora-Statistikkarten auf schmalen Bildschirmen mit weiterhin antippbaren Entitätsdetails.

---

## [2.65.9-beta.6] - 2026-12-12

- Eigener Reiter „Schulzeiten“ zum Anzeigen und Umschalten der gespeicherten Xplora-Zeitpläne.
- Anruf zur Uhr wahlweise über die Telefon-App des Geräts oder eine konfigurierte ChatAssistant-Telefonleitung.

---

## [2.65.9-beta.5] - 2026-12-12

- Eigene Xplora-Kurztexte oberhalb der Vorschläge anzeigen und direkt hinzufügen oder bearbeiten.
- Eingabebereich mit Anhängen, Mikrofon und Senden neu gestalten. Die Integration für Administratoren direkt verlinken.

---

## [2.65.9-beta.4] - 2026-12-12

- Unterreiter „Map“ mit Tagesauswahl, aufgezeichneter Strecke und pulsierendem Marker für den zuletzt gemeldeten Standort.

---

## [2.65.9-beta.3] - 2026-12-12

- Unterreiter „Chat“ und „Statistik“ unter der Xplora-Uhrauswahl.
- Akku, Ladestatus, Erreichbarkeit und Schritte hervorheben und alle aktiven, für den Benutzer lesbaren Entitäten dieser Uhr anzeigen.

---

## [2.65.9-beta.2] - 2026-12-12

- Bilder und abspielbare Sprachnachrichten im Xplora-Verlauf anzeigen.
- Mikrofon sichtbar lassen und bei blockierter Aufnahme eine Audiodatei anbieten.

---

## [2.65.9-beta.1] - 2026-12-12

### Xplora-Chat
- Bilder und Sprachaufnahmen senden und gespeicherte oder eigene Kurztexte per Tipp verschicken.
- Uhrenmodell anzeigen und Vorlagen für Xplora-Automationen anbieten.

---

## [2.65.8] - 2026-12-11

### Matrix-Bilder in Chats
- Die Chatliste und der Chatkopf zeigen das Matrix-Raumbild oder bei Einzelchats das Profilbild des Gegenübers.
- ChatAssistant lädt Bilder über den authentifizierten Medienzugang. Wenn ein Bild fehlt oder nicht geladen werden kann, bleiben die Initialen sichtbar.

---

## [2.65.7] - 2026-12-11

### Xplora-Chat direkt öffnen
- Für Administratoren öffnet der Xplora-Reiter direkt den Chat, wenn genau eine Uhr mit aktivem Nachrichtensensor verbunden ist.
- Eine gespeicherte Auswahl hat Vorrang. Bei mehreren Uhren gibt es weiterhin eine Auswahl, und deaktivierte Sensoren müssen ausdrücklich aktiviert werden.

---

## [2.65.6] - 2026-12-11

### Xplora-Chat freigeben
- Administratoren können einzelne Xplora-Chats in den Integrationsoptionen für ausgewählte Home-Assistant-Benutzer freigeben.
- Eingeladene Benutzer sehen in Chat Assistant ihre zugewiesenen Chats. Die Lese- und Steuerungsrechte von Home Assistant gelten auch für Chat-Aktionen.
- Freigaben lassen sich durch Entfernen des Benutzers aus der Auswahl widerrufen.

---

## [2.65.5] - 2026-12-11

### Xplora-Uhr im Chat
- Schlägt Uhren aus der optionalen Integration HA Xplora Watch automatisch vor.
- Der Xplora-Reiter für Home-Assistant-Administratoren lädt den Textverlauf und sendet Antworten über das ausgewählte Xplora-Konto.
- Beim Hinzufügen lässt sich der standardmäßig deaktivierte Nachrichtensensor aktivieren. Mehrere Konten behalten getrennte Verläufe.

---

## [2.65.4] - 2026-12-11

### 🌐 Übersetzungen vervollständigt
- Restliche deutsche Texte im Backend und in der Karte haben jetzt eine englische Fassung.
- Schnellantworten und Zitate erscheinen beim Empfänger in seiner Sprache und mit dem richtigen Absender statt „You“.
- Englische Hilfe zur Echo-Ansage und Mitschrift-Status korrigiert.

---

## [2.65.3] - 2026-12-11

### 🧹 Ruhigeres Log
- Harmlose, häufige Meldungen der Integration erscheinen nicht mehr als Warnung im Log.
- Fehler der KI-Anbieter werden gefiltert protokolliert – ohne Gesprächstext und ohne interne Details in der Antwort an die Karte.

---

## [2.65.2] - 2026-12-11

### 🐛 Kamera-Reiter zuverlässiger
- Livebild, Verbindungen und Zeitgeber werden beim Reiterwechsel, Verlassen der Ansicht und Auto-Stopp sauber beendet – keine doppelten Streams mehr.
- Strengere Rechteprüfung für Kameraliste, Kamera-Wecken und Tür öffnen.
- Optionsschritt „Kameras“: Bearbeiten und Entfernen korrigiert.
- Reiterleiste besser bedienbar mit Tastatur und Screenreader.

---

## [2.65.1] - 2026-12-10

### 🐛 Kamera-Reiter: Livebild nach Vollbild
- Nach dem Verlassen des Vollbilds (iPhone) läuft das Livebild von selbst weiter; geht das nicht, steht klar „Pausiert – tippen zum Fortsetzen“ da.
- Nur noch eine Statusanzeige (Verbinde… / Live / Pausiert / Standbild) – „Live“ erscheint nur, wenn das Bild wirklich läuft. Gilt auch im Klingel-Overlay.
- Keine überlappenden Beschriftungen und doppelten Symbole mehr im Bild.
- Klingel-Ereignisse von früheren Tagen zeigen das Datum.

---

## [2.65.0] - 2026-12-09

### 📹 Kamera-Reiter mit Livebild
- Jede Türklingel und jede Kamera bekommt oben einen eigenen Reiter mit Kamerasymbol. Beim Öffnen erscheint sofort das letzte Bild, danach das Livebild wie im Klingel-Overlay.
- Neuer Optionsschritt **„Kameras“**: weitere Kameras (mit optionalem go2rtc-Stream und Namen) hinzufügen – der Reiter erscheint sofort.
- Bei Klingeln: **Tür öffnen** und die letzten Klingel-Ereignisse direkt im Reiter; Vollbild und Ton an/aus für alle Kameras.
- Akku-Schutz: Livebild stoppt nach 2 Minuten („Weiter ansehen“) und sofort beim Reiterwechsel; die Kamera wird höchstens alle 30 s geweckt.
- Kamera-Reiter lassen sich pro Gerät in den Karten-Einstellungen ausblenden.

---

## [2.64.1] - 2026-12-09

### 🔔 Klingeln nachvollziehbar
* Jedes Klingeln steht jetzt im Logbuch: auf wie vielen offenen ChatAssistant-Seiten die Klingel erschien und an welche Handys der Push ging. Für jedes Handy folgt ein eigener Eintrag, ob Home Assistant den Push angenommen hat, ob er fehlgeschlagen ist (mit Grund) oder ob der Notify-Dienst fehlt. So lässt sich später klären, warum ein Klingeln nirgends zu sehen war, z. B. wenn gerade keine Seite offen war.
* Neue Aktion `chatassistant.test_doorbell` (nur Administratoren): klingelt einmal ohne den echten Taster, zeigt die Klingel auf allen offenen Seiten und schickt den Push mit „(Test)“ im Titel. Die Antwort nennt die erreichten Seiten und das Push-Ergebnis. Automationen auf das Klingeln lösen dabei nicht aus, die Eufy-Kamera wird aber wie beim echten Klingeln geweckt.
* Hinweis für eigene Automationen: Das Ereignis `chatassistant_doorbell_event` kommt jetzt auch mit `action: push` und `action: test_ring`. Wer nur auf echtes Klingeln reagieren will, filtert auf `action: ring` (die vorbereitete ChatAssistant-Automation tut das schon).

---

## [2.64.0] - 2026-12-08

### 🗓️ Wochenrückblick aus Gesprächsprotokollen
* Neu und ab Werk aus: Einmal pro Woche (Tag und Uhrzeit wählbar) fasst ein KI-Agent deiner Wahl die gespeicherten Gesprächsprotokolle der letzten sieben Tage zusammen und listet, was noch offen ist. Offene Punkte werden mit Brainstorm abgeglichen, damit du siehst, was dort schon steht.
* Einschalten unter *Integration → Optionen → Wochenrückblick*. Wähle einen eigenen Agenten ohne Gerätesteuerung, denn die Protokolltexte stammen von deinen Gesprächspartnern.
* Auf Wunsch sofort per Aktion `chatassistant.weekly_review` (nur Administratoren); das Ergebnis kommt als Antwort zurück und wird gespeichert.
* Lange Wochen werden in Teilen ausgewertet und danach zusammengeführt, damit später Erledigtes nicht als offen stehen bleibt. Die Zeitumstellung verschiebt das Wochenfenster nicht. Protokollinhalte landen nicht im Log. (Beitrag von Codex, #14)

---

## [2.63.7] - 2026-12-08

### 🎨 Chat im hellen Theme lesbar
* Im hellen Theme waren der Name des Gesprächspartners und eingehende Nachrichten im Chatfenster kaum zu lesen (dunkle Schrift auf dunklem Grund). Das Chatfenster bringt jetzt seine eigene helle Schrift mit. Gefunden hat das der neue Bildvergleichstest.

### 🧪 Tests
* Neue UI-Tests mit Bildvergleich (`tests/ui`): Start, Einstellungen, Klingelkarte und Chat, jeweils hell und dunkel, für Desktop und Handy – 16 Tests, 28 Bildvergleiche (Beitrag von Codex, #13).

---

## [2.63.6] - 2026-12-08

### 🔒 Adressen von Freunden bleiben privat
* Die Home-Assistant-Adresse eines Freundes (z. B. die Nabu-Casa-URL) erscheint nicht mehr in Namen, Freundeslisten, Diagnosedaten oder Log-Meldungen, auch nicht bei Zertifikats- und Verbindungsfehlern oder anders geschriebenen Adressen (Punycode, IPv6). Schon gespeicherte Freundesnamen, die eine Adresse enthielten, werden beim Start bereinigt (Beitrag von Codex, #12).
* Grenze: Wer in Home Assistant selbst das Debug-Logging für WebSocket einschaltet, sieht dort weiterhin alle Eingaben.

### 📚 Doku
* Neue Übersicht `docs/MESSENGER_FEATURES.md`: welche Funktionen WhatsApp, Telegram, Signal und die Gateways tatsächlich bieten, mit Quellen (Beitrag von Codex, #11).

---

## [2.63.5] - 2026-12-08

### 🔒 Profilbilder nur für Berechtigte
* Das Profilbild eines Anrufers erscheint im Klingelfenster nur noch, wenn das angerufene Konto die Person in Home Assistant sehen darf. In der Stationsliste und in den Attributen der Stations- und Klingelsensoren stehen keine Bildpfade mehr (Beitrag von Codex, #9).
* Fehlermeldungen beim Vorbereiten des Klingel-Streams werden im Log geschwärzt, falls ein Anbieter eine signierte Stream-Adresse mitschickt (#9).

### 🧪 Tests
* Die Vorlesetests laufen jetzt zuverlässig durch (20 von 20 Läufen grün, Beitrag von Codex, #10).

---

## [2.63.4] - 2026-12-08

### 🔔 Klingeln und Anrufe: Befunde aus dem ersten Codex-Review
* Kurze Klingeldauer (z. B. 12 s): Die HA-Kamera verbindet sich jetzt rechtzeitig dazu (nach 60 % der Anzeigedauer, mindestens 6 s, höchstens 15 s), statt erst nach dem Schließen des Fensters.
* Konferenz-Einladungen auf Seiten ohne Karte schließen sich wieder, wenn sie ablaufen oder ein anderes Gerät antwortet. Danach kommen auch neue Einladungen wieder an.
* Vollbild-Klingeln: Wer mit Tab auf „Ablehnen“ gewechselt hat, bleibt dort, auch wenn sich zwischendurch der Status einer Station ändert. Ein Enter nimmt nicht mehr versehentlich mit Kamera an.
* Profilbilder im Klingelfenster werden nur noch von der eigenen HA-Instanz geladen, nie von fremden Adressen.
* Das Klingelfenster folgt jetzt dem hellen und dunklen Theme; „Verkleinern“, Schnellantworten und Einstellungsreiter sind mindestens 44 px groß.

---

## [2.63.3] - 2026-12-08

### 🔔 Türklingel-Livebild bricht nicht mehr ab
* Langsame go2rtc-Kameras (z. B. Eufy, 6–10 s) bekommen jetzt Zeit: Das Livebild wird nicht mehr nach 8 Sekunden abgebrochen.
* Nach 15 Sekunden verbindet sich zusätzlich die HA-Kamera. Was zuerst ein Bild zeigt, wird angezeigt; die andere Verbindung wird beendet.
* Auch nach dem Hinweis „Standbild bleibt aktiv“ schaltet ein spät kommendes Bild noch auf Live um.

---

## [2.63.2] - 2026-12-07

* Vorläufige Messenger-Recherche mit Gateway-Grenzen und offenen Nachweisen dokumentiert; Backlog-Aussagen zu Weiterleitung, Reaktionen und Umfragen korrigiert.

---

## [2.63.1] - 2026-12-07

* Telefon, Signal und WAHA haben eigene Icons und Logos für die Home-Assistant-App-Übersicht.

---

## [2.63.0] - 2026-12-07

### 📞 Anrufe auf jeder HA-Seite (G3)
* **Klingelkarte:** Ist „Türklingel auf allen HA-Seiten“ an, erscheint ein Anruf auf jeder Home-Assistant-Seite als kleine Karte oben rechts, die Seite bleibt dabei bedienbar. Die Karte zeigt, wer anruft und wie (Video-Anruf, Sprachanruf, Festnetz mit Nummer, Raum), mit großen Knöpfen für Video, Annehmen und Ablehnen sowie drei Schnellantworten.
* **Profilbild:** Als Avatar dient das Bild der HA-Person, die zum Anrufer gehört. Ohne Bild erscheinen die Initialen. Abschaltbar pro Gerät unter Einstellungen → Anrufe & Ton → „Profilbild beim Anruf“.
* **Vollbild oder Karte:** Pro Gerät wählbar unter „Anruf auf anderen Seiten“, z. B. Vollbild fürs Wandtablet.
* **Verkleinern:** Esc oder „−“ macht aus der Karte das kleine Fenster, ohne den Anruf abzulehnen.
* Initialen lassen den Benutzer in Klammern weg („Küche (Jan)“ → KÜ).

### ⚙️ Einstellungen in Reitern
* Die Einstellungen sind jetzt in die Reiter **Gerät**, **Anrufe & Ton**, **Freunde & Remote** und **Datenschutz** aufgeteilt. Der zuletzt gewählte Reiter bleibt pro Gerät gespeichert, mit den Pfeiltasten lässt sich wechseln.
* Neu für Admins: Der Knopf **Einstellungen der Integration** führt direkt zu den Optionen für alle Geräte.

---

## [2.62.2] - 2026-12-07

### 🐛 Fehlerbehebung
* **Konferenz-Einladung auf allen HA-Seiten:** Mit „Türklingel auf allen HA-Seiten“ klingelte eine Einladung zur Hauskonferenz auch auf Seiten ohne ChatAssistant-Karte, der Dialog zum Beitreten blieb aber unsichtbar. Dasselbe galt für Hinweise wie „Schnellantwort gesendet“. Beides erscheint jetzt auf jeder Seite.

---

## [2.62.1] - 2026-12-07

### 🐛 Fehlerbehebungen aus der Log-Durchsicht (D4)
* **Türklingel mit Eufy:** Lief der Livestream schon, weil eine eigene Automation ihn gestartet hatte, stand bei jedem Klingeln ein Fehler „Task exception was never retrieved“ im Log. Das Klingeln selbst ging weiter; jetzt bleibt auch das Log sauber.
* **Hauskonferenz mit Stationen ohne Kamera:** Die Karte meldete „Kein Bild von dieser Station empfangen“ samt Warnung im Log, obwohl die Gegenstelle gar kein Bild sendet (z. B. ein PC ohne Kamera). Diese Meldung entfällt jetzt.

---

## [2.62.0] - 2026-12-07

### 🧪 Release-Kandidat
* Dieser Stand ist der Release-Kandidat für die Marktreife. Er läuft jetzt eine Woche in einem echten Home Assistant; tauchen keine Fehler auf, wird er ohne weitere Änderungen zur stabilen Version.
* Bis dahin erscheint er als Beta (Pre-release) im Marketplace. Neue Funktionen kommen in dieser Woche nicht dazu, nur Fehlerbehebungen.

---

## [2.61.19] - 2026-12-07

### 🗺️ Plan für den Umbau im Januar
* Neues Dokument `docs/PLAN_A0_modulzuschnitt.md`: wie die große Kartendatei und das Backend ab Januar in kleine Teile zerlegt werden, in welcher Reihenfolge und wie jeder Schritt abgesichert wird. Für Nutzer ändert sich nichts.

---

## [2.61.18] - 2026-12-07

### 🔔 Weniger Update-Meldungen
* Kleine Zwischenversionen erscheinen ab jetzt als Beta (Pre-release). Der Marketplace bietet sie nur an, wenn du bei ChatAssistant **Beta-Versionen anzeigen** eingeschaltet hast. Alle anderen bekommen gebündelte stabile Versionen statt fast täglich eine Meldung.
* Ein Update holt immer die neueste Version, Zwischenstände musst du nie einzeln installieren.

---

## [2.61.17] - 2026-12-07

### 🖼️ Neue Bilder
* Alle Bilder in README und Wiki sind neu und zeigen nur Beispieldaten. Es gibt sie auf Deutsch und Englisch, dazu neu: die Handy-Ansicht und die Anrufliste im hellen Design.

### 🐞 Behoben
* Einige Texte der Karte kamen in der Sprache des Browsers statt in der Sprache von Home Assistant, zum Beispiel Woche/Monat/Jahr in der Statistik, die Namen der Klingeltöne, die Dauer bei „Nicht stören“ und die Startvorlagen bei den Automationen. Jetzt folgen sie der Sprache aus deinem HA-Profil, auch wenn du sie wechselst.

---

## [2.61.16] - 2026-12-07

### 📖 Wiki auf aktuellem Stand
* **Einstellungen** zeigt jetzt alle 16 Bereiche der Optionen in der Reihenfolge des Menüs, mit denselben Texten wie in Home Assistant. Bisher fehlten Karte, Türklingel, KI-Assistent, Vorlesen und Datenschutz.
* Neue Seite **Türklingel**: Overlay auf allen Seiten, Push aufs Handy mit „Tür öffnen“, Schnappschuss-Bridges.
* **Messenger:** Vorlesen (auch auf Echo), gelesene Chats ohne Lesebestätigung, langer Druck mit Kopieren und Merken.
* **Protokolle & KI:** neue Standards (Untertitel nur über Home Assistant, Zusammenfassung ab Werk aus), Protokoll → Brainstorm, Transkription testen.
* **Karte:** Sprache, Tastatur und Kontraste, Anrufliste in Schritten, eigene Seite `/chatassistant-app`. **Gegensprechanlage:** Wechsel zwischen WLAN und Mobilnetz. **Festnetz:** CardDAV-Telefonbuch.
* **Dienste:** `set_presence`, `read_unread` und das Ereignis `chatassistant_incoming_message` sind beschrieben. **Datenschutz:** Tabelle „Was verlässt das Haus?“.
* Veraltete Menünamen (z. B. „Anrufe, Fernzugriff & Benachrichtigungen“) sind überall ersetzt.

### 🐛 Texte
* Die Einrichtung von Telegram, WhatsApp und Signal sprach noch vom Reiter „Chats“. Jeder Messenger hat seit v2.13.3 einen eigenen Reiter; die Texte sagen das jetzt.

---

## [2.61.15] - 2026-12-07

### 📖 README neu gegliedert
* Das README beginnt jetzt mit dem, was Neue wissen wollen: **Was ist ChatAssistant?**, **Für wen?**, **Drei Gründe** (alles in einer Karte, lokal statt Cloud, in Minuten eingerichtet), **Bilder**, **Installation** und **Was verlässt das Haus?**. Die ausführliche Funktionsbeschreibung und die Referenz folgen danach.
* Alle Bilder stehen gesammelt in einer Galerie; Versionsnummern sind aus den Funktionstexten verschwunden.
* Zwei Sprungmarken im Inhaltsverzeichnis führten ins Leere und funktionieren wieder. Deutsch und Englisch sind gleich aufgebaut.

---

## [2.61.14] - 2026-12-07

### ♿ Barrierefreiheit
* **Chats per Tastatur öffnen:** Ein Chat in der Liste ließ sich mit Enter nicht öffnen. Das geht jetzt, ebenso mit der Leertaste. Das gilt für alle Zeilen und Kacheln, die wie Knöpfe funktionieren (Suchtreffer, Archiv, Zitate, Telefonvorschläge).
* **Sichtbarer Tastaturfokus** auf diesen Zeilen; in der Chatliste leuchtet die ganze Zeile auf.
* **Kontraste nach WCAG AA, hell und dunkel:** Akzentfarbe als Text (aktiver Reiter, Links, „Freund hinzufügen“) und gefüllte Knöpfe sind kräftiger, Nebentexte (Uhrzeiten, Untertitel, Hinweise) etwas dunkler bzw. heller. Die Status-Etiketten der Anrufliste („Angenommen“, „Verpasst“ …) sind gut lesbar. Die Farben richten sich weiter nach deinem Theme.
* **Avatarfarben** sind für jeden Namen gleich dunkel, damit die weißen Initialen lesbar bleiben. Gelbgrüne Avatare waren bisher kaum lesbar.
* Chatzeilen enthalten keine verschachtelten Knöpfe mehr, Screenreader lesen sie sauber vor.
* Geprüft mit axe-core in allen Reitern, im Messenger, im offenen Chat und in der Galerie, jeweils hell und dunkel: keine Befunde mehr. Übrig bleibt nur die Kopfleiste der eigenen Seitenleisten-Seite, die bewusst die Header-Farben von Home Assistant nutzt.

---

## [2.61.13] - 2026-12-07

### ⚡ Chatliste schneller
* Bei einer neuen Nachricht baut die Chatliste nicht mehr alle Einträge neu auf. Nur der betroffene Chat wird erneuert und nach oben geschoben. Mit 80 Chats sinkt die Zeit pro Nachricht auf einem langsamen Handy von rund 180 ms auf rund 45 ms.
* Zeitangaben in der Liste werden zwischengespeichert und nur beim Tageswechsel neu berechnet.

---

## [2.61.12] - 2026-12-07

### ⚡ Karte schneller auf Handy und Tablet
* **Anrufliste:** Sie zeigt zuerst die letzten 50 Anrufe, ältere kommen mit „Ältere Anrufe anzeigen“ dazu. Bei 2.000 Einträgen öffnet der Reiter auf einem langsamen Handy in unter 2 s statt in fast 10 s.
* **Weniger Neuzeichnen:** Wenn eine andere Station online geht oder ein Anruf endet, zeichnet die Karte nur noch neu, wenn sich in der Ansicht etwas ändert. Auf der Anrufliste kostete das bisher jedes Mal mehrere Sekunden. Daten, die beim Öffnen gleichzeitig ankommen, landen in einem einzigen Neuzeichnen.
* Datumsangaben werden schneller formatiert.
* **Chats:** Neue Nachrichten werden unten angehängt, statt den ganzen Verlauf neu aufzubauen. Eine Sprachnachricht oder ein Video spielt jetzt weiter, wenn eine neue Nachricht oder eine Lesebestätigung eintrifft. Bisher brach die Wiedergabe dann ab.
* Restliche deutsche Wörter in der englischen Karte übersetzt („um“ in der Anrufliste, „Du:“ in der Chatliste, Archiv-Angaben, Knopf „Text“).

---

## [2.61.11] - 2026-12-07

### 🌍 Was verlässt das Haus?
* **Neue Installationen geben ab Werk nichts nach außen**, außer STUN für Anrufe übers Internet: Die KI-Zusammenfassung ist aus, und Untertitel nutzen nur die Spracherkennung von Home Assistant.
* **Bestehende Installationen bleiben, wie sie sind.** Wer bisher nichts eingestellt hatte, behält KI-Zusammenfassung an und Untertitel „Automatisch“. Beides lässt sich in den Optionen umstellen.
* **„Nur Home Assistant“ heißt jetzt wirklich nur Home Assistant:** Fehlte die Spracherkennung oder fiel sie im Gespräch aus, schaltete die Karte bisher still auf die Spracherkennung des Browsers um. Chrome und Edge schicken das Mikrofon-Audio dafür an Google bzw. Microsoft. Das passiert nur noch bei „Automatisch“ oder „Browser“.
* Jede Einstellung, die Daten nach außen gibt, sagt jetzt in einem Satz **🌍 Verlässt das Haus**, was genau wohin geht: KI-Assistent, Spracherkennung, Untertitel, Push, Echo-Ansagen, Vorlesen, STUN, Lesebestätigungen, Raum-Code und Besucherfotos.
* README: neuer Abschnitt „Was verlässt das Haus?“ mit allen Funktionen und ihrem Standard.

---

## [2.61.10] - 2026-12-07

### 🧭 Einrichtung verständlicher
* **Fernverbindung aufgeräumt:** Der Optionsschritt zeigte 28 Felder untereinander. Oben stehen jetzt nur noch die Angaben zum Partner; eigene Adressen, Raum-Code, Cloudflare, TURN-Server und die älteren Anruf-Meldungen über notify-Dienste liegen in einklappbaren Abschnitten mit kurzer Erklärung. Gespeicherte Einstellungen bleiben unverändert.
* Der Schritt heißt jetzt „Fernverbindung & Raum-Code (für Fortgeschrittene)“ und steht im Menü weiter unten. Er verweist auf den einfachen Weg: Freunde lädst du in der Karte ein.
* Menü in sinnvoller Reihenfolge: Karte, Push, Ansagen, Vorlesen, Türklingel, Transkription, KI, Statistik, Messenger, Festnetz, Fernverbindung, Datenschutz.
* Durchgehend „du“ statt gemischt „Sie“/„du“; Fachbegriffe wie „Multi-Provider Federation“ und „ICE/STUN“ durch Klartext ersetzt. Der erste Einrichtungsschritt erklärt, was ChatAssistant macht und wie es danach weitergeht.

---

## [2.61.9] - 2026-12-07

### 🌍 Karte auf Englisch
* Die Karte zeigt sich jetzt in der Sprache deines Home-Assistant-Profils: Deutsch bleibt Deutsch, alle anderen Sprachen bekommen Englisch. Bisher war die Karte immer deutsch.
* Übersetzt sind rund 1.200 Texte: Reiter, Knöpfe, Dialoge, Hinweise, Fehlermeldungen, Messenger, Telefon, Freunde, Protokolle und Statistik.
* Datum, Uhrzeit, Wochentage und Gesprächsdauer folgen ebenfalls der Sprache.
* Für Deutsch ändert sich nichts.

---

## [2.61.8] - 2026-12-07

### 🌍 Fehlermeldungen in deiner Sprache
* Meldungen des KI-Assistenten, von Brainstorm, Echo-Vorlesen und To-do-Listen erscheinen in der Karte jetzt in der Sprache deines Home Assistant. Bisher kamen einige davon auf Englisch an, obwohl alles andere deutsch war.
* Die restlichen fest auf Deutsch geschriebenen Fehlermeldungen im Hintergrund sind jetzt übersetzt (Deutsch und Englisch), auch für Automationen und Dienstaufrufe.

---

## [2.61.7] - 2026-12-06

### ⚙️ KI-Assistent mit eigenem Menüpunkt
* Die Einstellungen für den KI-Assistenten stehen jetzt unter **Optionen → 🤖 KI-Assistent** statt versteckt unter „Anrufe, Fernzugriff & Benachrichtigungen“.
* Den Assistenten wählt man aus der Liste der installierten Assistenten, statt seine ID abzutippen. Die Anweisung für die Zusammenfassung hat ein mehrzeiliges Feld, und jede Einstellung ist kurz erklärt, auch was das Haus verlässt, wenn der Assistent in der Cloud läuft.
* Bestehende Einstellungen bleiben erhalten.

---

## [2.61.6] - 2026-12-06

### 🤖 KI-Assistent im Protokoll-Dialog
* Der Dialog wählt jetzt den KI-Assistenten vor, der in den ChatAssistant-Optionen eingestellt ist, und markiert ihn mit „(Standard)“. Bisher stand einfach der erste der Liste da. Wer einmal einen anderen gewählt hat, behält diese Wahl.
* Antwortet ein Assistent nicht, nennt die Meldung jetzt seinen Namen und den Grund (z. B. „404“) und sagt, was zu tun ist. Ein entfernter Assistent wird als „nicht mehr installiert“ gemeldet. Die Texte gibt es auf Deutsch und Englisch.

---

## [2.61.5] - 2026-12-06

### 🎨 Antworten und Vorlesen nebeneinander
* Die Knöpfe „Antworten“ und „Vorlesen“ neben einer Messenger-Nachricht standen übereinander und rutschten bei kurzen Nachrichten unter die Blase. Sie stehen jetzt nebeneinander, mittig neben der Nachricht, und färben sich beim Darüberfahren.

---

## [2.61.4] - 2026-12-06

### 🔒 Fernverbindung hinter CGNAT geprüft
* Im asymmetrischen Modus (eine Seite ohne öffentliche Adresse holt die Signale ab) liefen die abgeholten Signale bisher ohne Eingangsprüfung durch. Jetzt gelten für sie dieselben Grenzen wie für den Remote-Endpunkt: Namen und Text gekürzt, unbekannter Anbieter und ungültige Adresse verworfen, fremde Bildformate abgelehnt.

---

## [2.61.3] - 2026-12-06

### 🐛 Umbenennen-Knopf rund
* Der Häkchen-Knopf beim Umbenennen des Geräts war oval, weil die allgemeine Knopfregel Mindesthöhe und Innenabstand dazugab. Er ist jetzt rund, und das Namensfeld hat dieselbe Höhe.

---

## [2.61.2] - 2026-12-06

### 🐛 Geräte-Menü im Anruf
* Das Menü „Mikrofon, Kamera, Lautsprecher“ lag hinter der zweiten Knopfreihe, wenn „Mehr“ geöffnet war. Es erscheint jetzt immer über der obersten Knopfleiste und davor.

---

## [2.61.1] - 2026-12-06

### 💡 Brainstorm in der KI-Auswahl
* „Nach Brainstorm“ ist jetzt eine Option in der Auswahl des Protokoll-Dialogs (neben Zusammenfassen, Eigene Frage …) statt eines eigenen Knopfs; „Auswerten“ öffnet die Vorschläge.
* Der KI-Assistent setzt eine Kategorie nur noch, wenn er sich sicher ist. Unsichere Einträge stehen auf **Inbox**, ihr Auswahlfeld ist markiert („Kategorie unsicher – bitte prüfen“). Wird nichts umgestellt, landen sie in der Inbox.

---

## [2.61.0] - 2026-12-06

### 💡 Protokoll → Brainstorm
* Im Protokoll-Dialog gibt es neben „Auswerten“ den Knopf **Nach Brainstorm** (sichtbar, wenn Brainstorm und ein KI-Assistent installiert sind).
* Der KI-Assistent sucht im Gespräch **Aufgaben, Einkäufe, Termine und Ideen** und schlägt zu jedem Eintrag eine der **vorhandenen Brainstorm-Kategorien** vor, dazu Fälligkeit, Person und Priorität, wenn sie im Gespräch vorkommen.
* Die Vorschläge stehen nach Listen gruppiert mit Häkchen da: ganze Listen an- oder abwählen, Text und Kategorie pro Eintrag ändern. **„n nach Brainstorm“** legt alle angehakten Einträge in einem Rutsch an, mit Quelle „Protokoll: …“ und dem Satz aus dem Gespräch als Beschreibung.
* Was in Brainstorm schon offen ist, steht grau mit „schon offen in …“ da und ist nicht angehakt.
* In der Protokoll-Liste zeigt 💡 mit Zahl, wie viele Einträge aus dem Gespräch übernommen wurden.

### 📝 Merken mit Kategorie
* „Merken → Brainstorm-Notiz“ im Nachrichtenmenü fragt jetzt nach der Kategorie. **✨ Automatisch** lässt den KI-Assistenten die passende aussuchen; die zuletzt gewählte steht oben.

---

## [2.60.0] - 2026-12-06

### 🧪 Transkription testen
* Neu unter **Einstellungen → Dieses Gerät → Transkription testen**: sprechen oder tippen, ohne jemanden anzurufen.
* Bis zu **drei Personen** mit eigenem Namen; ein Tipp auf das Symbol legt fest, wer gerade spricht. So lässt sich ein Gespräch nachstellen.
* **Als Protokoll speichern** legt es unter „Protokolle“ ab (Titel „Testgespräch: …“) und öffnet es gleich, damit die KI-Auswertung ausprobiert werden kann. Ist das Speichern von Protokollen ausgeschaltet, sagt der Dialog das.

### 🏠 Startseite
* „Letztes Protokoll“ steht jetzt ganz unten, unter Stationen und Freunden.

---

## [2.59.0] - 2026-12-06

### 📶 Anrufe überstehen den Wechsel zwischen WLAN und Mobilnetz
* Reißt die Verbindung ab, weil das Handy das WLAN verlässt oder zurückkommt, handelt die Karte über das neue Netz einen neuen Weg aus (ICE-Restart), statt aufzulegen. Das gilt für Einzelgespräche, die Hauskonferenz, Freunde als Gäste und Raum-Anrufe.
* Währenddessen erscheint „Verbindung wird wiederhergestellt …“. Aufgelegt wird erst, wenn 30 Sekunden lang nichts klappt (vorher sofort bzw. nach 8 Sekunden).
* Hausinterne Gespräche starten weiter ohne STUN/TURN; beim Neuaufbau nimmt die Karte die eingestellten Server dazu, damit das Handy auch aus dem Mobilnetz durchkommt (nicht im Datenschutzmodus „nur lokal“).
* Home Assistant hält einen laufenden Anruf jetzt 30 statt 5 Sekunden offen, während das Handy neu verbindet, und reicht in der Zeit eingegangene Signale danach nach.
* Freunde und entfernte Häuser brauchen für den Neuaufbau ebenfalls v2.59.0; mit älteren Versionen bleibt es beim Auflegen nach 30 Sekunden.

---

## [2.58.5] - 2026-12-06

### 📱 Hauskonferenz und Rundruf mit Symbol auf dem Handy
* Auf schmalen Bildschirmen (iPhone) fehlten die Symbole der Kacheln **Hauskonferenz** und **Rundruf**. Sie stehen jetzt klein über dem Titel, der Titel wird nicht mehr abgeschnitten.

---

## [2.58.4] - 2026-12-06

### ☎️ Festnetz: eindeutigere Ereignisse
* Die Ereignisse `chatassistant_phone_event` mit `fritz_unreachable` und `fritz_recovered` nennen die Leitung (`line`) nur noch, wenn mehr als eine Festnetzleitung eingerichtet ist. Mit einer Leitung sehen sie wieder aus wie vor den Mehrfachleitungen, bestehende Automationen mit festem Ereignisinhalt greifen wieder.

### 📋 Backlog
* Geplante Alexa-/Echo-Sprachintegration (Custom Skill, Routinen, technische Grenzen) im Backlog beschrieben.

---

## [2.58.3] - 2026-12-06

### 🔊 Vorlesen bricht nicht mehr sofort ab
* Vorlesen klappte oft nur beim ersten Mal; danach erschien die Vorlese-Leiste kurz und verschwand, ohne dass etwas zu hören war. Ursache: Der stille Freigabe-Ton, den das iPhone vor dem Abspielen braucht, wurde beim Ende als „Nachricht fertig“ gewertet, bevor die Sprachausgabe da war.

---

## [2.58.2] - 2026-12-06

### 📋 Langer Druck: Menü mit Vorlesen und Kopieren
* Langes Drücken auf eine Nachricht öffnet jetzt ein kleines Menü mit **🔊 Vorlesen** und **📋 Kopieren**. Kopieren übernimmt die ganze Nachricht (bei Sprachnachrichten die Abschrift), auch bei eigenen Nachrichten.
* Damit lassen sich Nachrichten auf dem Handy wieder kopieren, was mit 2.58.1 nicht mehr ging. Direkt vorlesen geht weiter über den großen 🔊 neben der Nachricht.

---

## [2.58.1] - 2026-12-06

### 👆 Vorlesen leichter treffen
* **Lange auf eine empfangene Nachricht drücken** (eine halbe Sekunde) liest sie vor. Die Nachricht wird dabei kurz hervorgehoben; Loslassen startet das Vorlesen. Kurzes Tippen und Wischen bleiben wie gewohnt.
* Auf Handy und Tablet ist der 🔊 neben der Nachricht jetzt fingergroß (44 px) und deutlicher sichtbar.
* Hinweis: Auf Touch-Geräten lässt sich Text in empfangenen Nachrichten dadurch nicht mehr per langem Druck markieren.

---

## [2.58.0] - 2026-12-06

### 🔊 Vorlesen auf Echo und Lautsprechern
* Neuer Einstellungs-Schritt **„🔊 Vorlesen“**: Stimme (leer = Home Assistant Cloud / Nabu Casa, für eine lokale Stimme Piper wählen), ab wie vielen Zeichen eine Nachricht als lang gilt, Absender in Gruppen nennen, stummgeschaltete Chats überspringen und welche Echos und Lautsprecher zum Vorlesen angeboten werden.
* Sind Lautsprecher ausgewählt, fragt der Knopf „Ungelesene vorlesen“ nach dem Ziel: **Dieses Gerät** oder ein Echo/Lautsprecher. Die Wahl wird pro Gerät gemerkt. Echos sprechen über Alexa Media Player (Alexa-Stimme), andere Lautsprecher über die gewählte Stimme.
* Neuer Dienst **`chatassistant.read_unread`** für Automationen, z. B. „beim Heimkommen ungelesene Nachrichten in der Küche vorlesen“. Optional nur bestimmte Messenger, stummgeschaltete mitlesen, höchstens N Chats; danach gelten sie als gelesen (ohne Lesebestätigung nur lokal). Nur für Administratoren.
* Echos und Lautsprecher halten sich an die Ruhezeit aus „Ansagen“; der Dienst kann sie mit `ignore_quiet` übergehen.

---

## [2.57.0] - 2026-12-06

### 🔊 Messenger: Vorlesen
* Neuer Knopf **„Ungelesene vorlesen“** oben in jedem Messenger-Reiter: ChatAssistant liest alle ungelesenen Chats nacheinander vor („Burak, drei neue Nachrichten: …“). Stummgeschaltete Chats werden übersprungen. Jeder Chat mit ungelesenen Nachrichten hat zusätzlich einen eigenen 🔊 in der Chatliste.
* Lange Nachrichten werden in der Sammel-Ansage nur angelesen („… lange Nachricht, einzeln anhören“). Jede empfangene Nachricht hat einen 🔊, der sie komplett vorliest, lange Texte abschnittsweise. Sprachnachrichten werden über ihre Abschrift gelesen, Fotos, Dokumente und Links kurz genannt.
* Eine Leiste zeigt, was gerade gelesen wird, mit Pause, nächster Chat und Stopp. Ein fertig vorgelesener Chat gilt als gelesen. Ohne Lesebestätigung geht dabei weiterhin nichts an den Absender.
* Die Stimme ist Home Assistants eigene Sprachausgabe, zuerst Home Assistant Cloud (Nabu Casa), sonst der erste eingerichtete TTS-Dienst. Abgespielt wird auf dem Gerät, gespeichert wird nichts.

---

## [2.56.1] - 2026-12-06

### 💬 Messenger: gelesene Chats bleiben gelesen, Chat öffnet am Ende
* Bei ausgeschalteten Lesebestätigungen (Datenschutz) kamen nach jedem Neuladen dieselben ungelesenen Zahlen zurück, weil nichts an Telegram & Co. ging. ChatAssistant merkt sich jetzt selbst, was gelesen ist, und zählt nur neue Nachrichten. Wer auf dem Handy liest, setzt die Zahl wie gewohnt zurück. Der Absender bekommt weiterhin keine Lesebestätigung.
* Ein Messenger-Reiter zeigt beim Aufrufen immer die neueste Nachricht. Vorher stand der Chat nach einem Seitenneubau oben und lud dabei ältere Nachrichten nach; nachladende Bilder schoben das Ende außerdem aus dem Bild.

---

## [2.56.0] - 2026-12-06

### 📲 Türklingel: Push aufs Handy
* Jedes Türklingel-Profil kann jetzt Handys mit der Companion-App benachrichtigen. Die Nachricht kommt auch an, wenn die App geschlossen oder keine Home-Assistant-Seite offen ist, also dann, wenn das Overlay nicht erscheinen kann.
* Sie zeigt das Ereignisbild, beim langen Drücken die Live-Kamera, und kommt auf dem iPhone als zeitkritisch auch im Fokus-Modus durch. „Ansehen“ öffnet Home Assistant, wo das Overlay noch läuft.
* Optional gibt es einen Knopf „Tür öffnen“. Er braucht ein Türöffner-Skript, das Handy verlangt vorher Entsperren, und er wirkt nur, solange es klingelt (höchstens 3 Minuten). Standard ist aus.
* Einstellen unter ChatAssistant → Konfigurieren → Türklingel → Profil: „Push aufs Handy“.

---

## [2.55.2] - 2026-12-06

### 🧭 Eigenes Dashboard „chatassistant“ bleibt in der Seitenleiste
* Seit v2.54.0 verschwand ein selbst angelegtes Dashboard mit der Adresse `/chatassistant` nach einem Neustart aus der Seitenleiste. Ursache war die neue eigene Seite, die dieselbe Adresse nutzte und sie beim Start freiräumte. Sie heißt jetzt `/chatassistant-app` und entfernt nur noch, was sie selbst angelegt hat. Ein solches Dashboard erscheint auch wieder in der Auswahl „Karte anzeigen“.
* Wer betroffen war, bekommt das Dashboard mit dem nächsten Neustart zurück, sofort auch durch einmaliges Speichern unter Einstellungen → Dashboards.

---

## [2.55.1] - 2026-12-06

### 🔔 Türklingel-Overlay: Korrekturen
* Das Standbild im Overlay bleibt auch auf Seiten ohne ChatAssistant-Karte aktuell. Vorher arbeitete es dort mit veralteten Home-Assistant-Daten, deren Kamera-Schlüssel nach wenigen Minuten ablaufen.
* Wer ChatAssistant einmal geöffnet hatte, sah das Overlay nach einem Seitenwechsel wie früher auch ohne den neuen Schalter. Das hatte v2.55.0 versehentlich abgeschaltet.

---

## [2.55.0] - 2026-12-06

### 🔔 Türklingel-Overlay auf allen Home-Assistant-Seiten
* **Opt-in pro Gerät:** Bestehende ChatAssistant-Stationen können unter den Geräteeinstellungen **Türklingel auf allen HA-Seiten** einschalten. Danach bleiben Direktaufrufe und SPA-Seitenwechsel auch außerhalb des ChatAssistant-Dashboards mit demselben Overlay verbunden.
* **Eine Runtime, eine Station:** Der globale Start verwendet denselben Dock, dieselbe Stations-Subscription und denselben Kameraplayer. Später geladenes ChatAssistant erzeugt keine zweite Station oder kein doppeltes Overlay.
* **Fallback auf die direkte Kamera:** Liefert ein optionaler go2rtc-Stream einen Fehler, versucht der Player nach kurzer Standbildphase automatisch die direkte Home-Assistant-`camera.*`-Entität.
* **Klare Grenze:** Eine vollständig geschlossene Companion App kann kein Live-Overlay anzeigen; dafür bleibt eine native Push-Automation der richtige Weg. Zielstationen und bestätigtes `script.*`-Türöffnen bleiben unverändert.

---

## [2.54.1] - 2026-12-06

### 🐳 Apps auch ohne App-Store
* Neu im Ordner `docker/` ist eine fertige `docker-compose.yml` für Telefon, Signal und WhatsApp (WAHA). Damit laufen die Apps auf einem NAS, Mini-PC oder Server, etwa bei Home Assistant Container/Core ohne App-Store oder um das HA-Gerät zu entlasten. Die Integration verbindet sich wie bisher über Adresse und Port.
* Das Wiki (Installation & Einrichtung) erklärt die Docker-Variante Schritt für Schritt und beschreibt die Kartenfrage bei der Einrichtung aus v2.54.0.
* Zur Erinnerung: Die Apps müssen nicht mehr von Hand kopiert werden. Seit v2.41.0 genügt es, das App-Repository `https://github.com/nukleuz80/ha_chatassistant` hinzuzufügen, dann kommen Updates automatisch.

---

## [2.54.0] - 2026-12-06

### 🧩 Karte gleich bei der Einrichtung anzeigen
* Am Ende der Installation fragt ChatAssistant, wo die Karte erscheinen soll:
  * **eigene Seite „ChatAssistant“ in der Seitenleiste**, die Karte über die ganze Breite
  * **oben in eine Ansicht eines Dashboards**, Dashboard und Ansicht wählbar (bei Ansichten mit Abschnitten als eigener Abschnitt)
  * **gar nicht**
* Dasselbe geht später unter **Optionen → 🧩 Karte anzeigen**. Dort lässt sich die Seite in der Seitenleiste auch wieder entfernen.
* Steht die Karte in einer Ansicht schon, wird sie nicht doppelt eingefügt. Panel-Ansichten mit vorhandener Karte bleiben unverändert.
* Angeboten werden nur Dashboards, die in der Oberfläche bearbeitet werden. YAML-Dashboards, Strategie-Dashboards und die automatische Übersicht bleiben unangetastet.

---

## [2.53.0] - 2026-12-06

### 🏠 Nachrichtenmenü, Stufe 3: Home Assistant hilft mit
* **Auf Echo vorlesen:** Ein Echo liest die Nachricht vor („Nachricht von …“). Zur Auswahl stehen alle Echos aus Alexa Media Player, der zuletzt gewählte steht oben.
* **Merken:** Die Nachricht wird zur Brainstorm-Notiz oder zum Eintrag in einer To-do-Liste von Home Assistant. Bei langen Texten kommt der ganze Text in die Beschreibung, dazu der Hinweis, aus welchem Chat er stammt.
* **KI-Assistent:** Eine Antwort vorschlagen (mit „In Eingabe übernehmen“), übersetzen oder zusammenfassen, über den KI-Assistenten aus den ChatAssistant-Optionen.
* Die Aktionen erscheinen nur, wenn es das Passende gibt: einen Echo, eine To-do-Liste oder Brainstorm, einen KI-Assistenten. Sie gelten nur für Textnachrichten.
* **Datenschutz:** Chats bleiben Ende-zu-Ende-verschlüsselt. Nur wenn du eine dieser Aktionen wählst, geht genau diese eine Nachricht an Home Assistant. Beim KI-Assistenten geht sie zusätzlich an dessen Anbieter.

---

## [2.52.0] - 2026-12-06

### ✏️ Nachrichtenmenü, Stufe 2
* **Bearbeiten:** Eigene Textnachrichten lassen sich 15 Minuten lang ändern. Über dem Eingabefeld steht „Nachricht bearbeiten“ (✕ bricht ab), bei beiden erscheint danach „bearbeitet“.
* **Für alle löschen:** Eigene Nachrichten lassen sich bis zu 24 Stunden lang zurückziehen. Bei beiden steht dann „Nachricht gelöscht“.
* **Anheften:** Eine Nachricht pro Chat bleibt oben in einer Leiste sichtbar, ein Tipp springt hin. „Loslösen“ nimmt sie wieder weg.
* **Sicher:** Nur wer eine Nachricht geschrieben hat, kann sie ändern oder löschen. Das prüft die Karte der Gegenseite selbst.
* **Abwärtskompatibel:** Die drei Aktionen gehen nur, wenn beide mindestens 2.52 haben, sonst kommt ein Hinweis. Ältere Versionen bekommen nichts davon und zeigen keine leeren Nachrichten, auch nicht im Konferenz-Chat.

---

## [2.51.1] - 2026-12-06

### 📱 Schlankere Chat-Kopfzeile
* Der Chat ohne Anruf hat oben nur noch eine Zeile wie bei WhatsApp: ← zum Schließen, daneben der Name und „Ende-zu-Ende-verschlüsselt“. Der leere Bereich über dem Chat ist weg, es bleibt mehr Platz für Nachrichten.

---

## [2.51.0] - 2026-12-06

### 💬 Menü für jede Nachricht
* **Öffnen wie bei WhatsApp:** Lange auf eine Nachricht drücken, am PC Rechtsklick oder den kleinen Pfeil neben der Blase. Oben stehen die Reaktionen, darunter die Aktionen.
* **Antworten:** Die Nachricht erscheint als Zitat über dem Eingabefeld (✕ bricht ab) und danach über der Antwort. Ein Tipp aufs Zitat springt zur ursprünglichen Nachricht.
* **Kopieren:** Text in die Zwischenablage, auch dort, wo der Browser die moderne Zwischenablage sperrt.
* **Weiterleiten:** Kontakt auswählen, die Nachricht geht neu verschlüsselt an ihn und trägt „Weitergeleitet“. Fotos, Videos und Sprachnachrichten werden mit weitergeleitet.
* **Speichern:** Fotos, Videos und Sprachnachrichten aufs Gerät laden.
* **Info:** Zeitpunkt, Absender, getippt oder gesprochen, Verschlüsselung, Status und Reaktionen.
* **Löschen für mich:** Entfernt die Nachricht nur auf diesem Gerät, nach Rückfrage.
* Partner mit älterer Version sehen Antworten als normale Nachricht ohne Zitat.

---

## [2.50.3] - 2026-12-06

### 💬 Eingabezeile wie in WhatsApp
* **Aufgeräumt:** Links **+**, in der Mitte ein breites, rundes Eingabefeld mit Emoji-Knopf, daneben die Kamera und rechts ein großer runder Knopf.
* **Ein Knopf für Sprache und Senden:** Ist das Feld leer, nimmt der grüne Knopf eine Sprachnachricht auf. Sobald Text drinsteht, wird er zum Senden-Pfeil.
* **„+“-Menü:** Foto, Video oder Audio aus der Mediathek und Diktieren (Sprache zu Text). Im Anruf zusätzlich ein Live-Kamerafoto. Beim Diktieren erscheint ein rotes Mikrofon im Feld, über das man es beendet.

---

## [2.50.2] - 2026-12-06

### 🐛 Behoben
* **Mini-Fenster außerhalb der Karte:** Das schwebende Fenster, das ein offener Chat oder Anruf auf anderen Seiten zeigt, reagierte auf keinen Knopf. ✕ schloss den Chat nicht, Auflegen, Stummschalten und Vergrößern blieben wirkungslos. Ursache war ein Programmfehler seit 2.36.0, der den Aufbau des Fensters abbrach, bevor die Knöpfe verbunden waren.

---

## [2.50.1] - 2026-12-05

### 📱 Aufgeräumt fürs Handy
* **Reiter in einer Zeile:** Auf schmalen Bildschirmen stehen alle Reiter samt Einstellungen nebeneinander, statt in eine zweite Zeile umzubrechen.
* **Ein Knopf pro Kontakt:** Stationen, Freunde und Raum-Partner zeigen auf dem Handy nur noch einen ⋮-Knopf. Ein Tipp klappt Klingeln, Chat, Anruf und Video darunter auf, ✕ klappt sie wieder zu. Namen haben dadurch die volle Breite.

---

## [2.50.0] - 2026-12-05

### 💬 Chat wie im Messenger
* **Emoji-Reaktionen:** Neben jeder Chat-Blase gibt es einen Smiley-Knopf. Er öffnet eine Leiste mit 👍 ❤️ 😂 😮 😢 🙏, die Reaktion steht dann unter der Nachricht. Nochmal antippen entfernt sie, mehrere Personen werden gezählt.
* **Emoji-Auswahl beim Schreiben:** Der Smiley-Knopf neben dem Eingabefeld fügt Emojis an der Cursorstelle ein.
* **Geschrieben oder gesprochen:** Neben der Uhrzeit zeigt ein kleines Symbol, ob eine Nachricht getippt (⌨) oder diktiert (🎤) wurde. Live-Kamerabilder tragen ein Kamerasymbol.
* **Diktieren:** Der neue Mikrofon-Knopf im Eingabefeld wandelt Sprache in Text um, über die Sprache-zu-Text-Engine von Home Assistant oder die Spracherkennung des Browsers. Vor dem Senden lässt sich der Text noch bearbeiten.
* **Live-Status:** Über dem Eingabefeld steht „Anna schreibt …“ oder „Anna spricht …“, solange die Gegenseite tippt, diktiert oder eine Sprachnachricht aufnimmt.
* **Live-Kamerabilder:** Im Chat ohne Anruf öffnet der Kamera-Knopf eine Live-Vorschau mit Auslöser und Wechsel zwischen Front- und Rückkamera. Das Foto geht wie alle Chat-Inhalte Ende-zu-Ende-verschlüsselt raus.
* **Verschlüsselt und abwärtskompatibel:** Reaktionen und Live-Status reisen im verschlüsselten Chat-Umschlag mit. Partner mit einer Version vor 2.50 bekommen sie nicht und sehen deshalb auch keine leeren Nachrichten. Im Konferenz-Chat filtert die Integration genauso.

### 🐛 Behoben
* **Versionshinweis (2.49.0):** Die Zeile „Neu laden“ und der Versionschip beim Raum-Partner erschienen nicht, weil die Werte nicht zwischen den Karten einer Seite geteilt wurden.

---

## [2.49.0] - 2026-12-05

### 🏷️ Versionshinweis zwischen Verbindungspartnern
* **Dezenter Chip bei anderer Version:** Neben Freunden, Raum-Partnern, Stationen, Konferenzkacheln und im Anrufkopf steht ein kleiner grauer Chip (z. B. „v2.47.3“), wenn dort eine andere ChatAssistant-Version läuft. Tooltip bzw. Antippen erklärt, was das heißt. Bei gleicher Version bleibt alles wie bisher.
* **Gelb, wenn beim Partner etwas fehlt:** Kennt der Partner eine Funktion noch nicht (z. B. Medien im Anruf-Chat), wird der Chip gelb und nennt die fehlenden Funktionen. Anrufe gehen trotzdem.
* **Rot nur, wenn es wirklich nicht geht:** Passt das Verbindungsprotokoll nicht zusammen, wird der Chip rot, die Anrufknöpfe sind gesperrt und einmalig erscheint ein Hinweis, wer aktualisieren muss. Dafür gibt es eine eigene Protokollnummer, die nur bei echten Brüchen steigt.
* **„Neu laden“, wenn die Seite veraltet ist:** Zeigt ein Browser noch eine ältere Karte als die installierte Integration, erscheint oben eine unauffällige Zeile mit Knopf „Neu laden“.
* **Freundes-Sensor:** Der Online-Sensor eines Freundes hat die neuen Attribute `version` und `version_status` (`same`, `info`, `warn`, `critical`, `unknown`).
* **Datenschutz:** Die eigene Version geht nur an Freunde, die dich sehen dürfen (nicht im Modus „Unsichtbar“), und an Raum-Partner. Freunde mit einer Version vor 2.49 erscheinen als „älter“.

---

## [2.48.0] - 2026-12-05

### 🔒 Sicherer Chat ohne Anruf
* **Dritte Kontaktaktion:** Neben Sprache und Video gibt es für lokale Stationen, erreichbare Freunde und verbundene Raum-Partner jetzt einen Chatknopf.
* **Ein gemeinsamer Chat überall:** Startansicht, Direktchat, 1:1-Gespräch, Konferenz-Drawer und Floating Dock teilen denselben kontaktbezogenen Nachrichtenstand und dieselben Mediensteuerungen statt getrennter Implementierungen.
* **Ende-zu-Ende-Verschlüsselung im Browser:** Standalone- und 1:1-Kontaktnachrichten sowie Bilder, Videos und Sprachnotizen werden mit P-256-ECDH und AES-GCM im Browser versiegelt; private Schlüssel verlassen das Gerät nicht und Home Assistant leitet nur Envelopes und Ciphertext-Dateien weiter.
* **Sichere Zustellung & Datenschutz:** Direktnachrichten setzen Verschlüsselung, bekannte sichtbare Kontakte und erreichbare Empfänger voraus und werden nicht in Anrufprotokolle geschrieben. Verschlüsselte Chatmedien behalten die bestehende 24-Stunden-Ablauffrist.

---

## [2.47.0] - 2026-12-05

### 🤖 Native Automationen in ChatAssistant
* **Admin-Automationen-Tab:** ChatAssistant zeigt zugehörige native Home-Assistant-Automationen mit Aktivstatus, letzter Auslösung, Editor-Link sowie Umschalten, Markieren und bestätigtem Löschen.
* **Exakte Kontext-Erkennung:** Regeln werden über ChatAssistant-Label/Kategorie, HA-Beziehungen und exakte Dienst-/Event-/Entitätsreferenzen gefunden. Reine Namensähnlichkeiten werden bewusst ignoriert.
* **Sichere Schnellstarts:** Anruf, Festnetz, KI-Zusammenfassung, Protokoll, Türklingel und geprüfte Türfreigabe erzeugen native Automationen ohne voreingestellte Aktionen und öffnen den HA-Editor.
* **Universelles Türklingel-Event:** Jedes akzeptierte Klingeln löst zusätzlich `chatassistant_doorbell_event` mit `profile_id`, Profilname, Adapter, Klingel- und Kamera-Entität aus.

---

## [2.46.0] - 2026-12-05

### 🔔 Universelle Mehrfach-Türklingelprofile
* **Beliebige Home-Assistant-Kamera:** Jede Türklingel wird als eigenes Profil angelegt. `camera.*` ist die direkte Standard-Livequelle, optional ergänzt durch `image.*` als Poster und einen go2rtc-Override.
* **Geführte Erkennung:** Der Assistent bewertet Kameras, gleiche-Device-Klingelentitäten und Ereignisbilder, bevorzugt `event.*` und zeigt den Erkennungsgrund an statt still zu raten.
* **Herstelleradapter:** Generische HA-Unterstützung und der Eufy-P2P-Wake-Adapter sind von der Karte getrennt. Neue Integrationen brauchen künftig nur einen kleinen Matcher-/Prepare-Adapter.
* **Sicherer Mehrfachbetrieb:** Gleichzeitige Klingeln behalten eigene `profile_id`, Warteschlange, Stationsauswahl und Öffner-Skript. Die einzelne v2.45.0-Türklingel wird automatisch migriert.

---

## [2.45.0] - 2026-12-05

### 🔔 Sofortiges Türklingel-Kameraoverlay
* **State-getriebener Klingel-Event:** Eine lokale Flanke des Klingelsensors wird sofort an jede verbundene ChatAssistant-Station verteilt; eine während des Klingelns wiederverbundene Station erhält den aktuellen Impuls nachgeliefert.
* **Standbild → Livevideo:** Ereignisbild oder Kamera-Proxy erscheint zuerst; ein inaktiver Eufy-Stream wird parallel beim Klingeln gestartet und go2rtc WebRTC/MSE übernimmt erst nach tatsächlich decodierten Videoframes. Fehler behalten Standbild und sichtbaren Status statt eines leeren Panels.
* **Sicheres Öffnen:** Eine Bestätigung ruft ein konfiguriertes Dashboard-Skript auf; das rohe Relais bzw. der Shelly-Schalter wird nie an die Karte übergeben. Laufende Haus- und Festnetzanrufe bleiben parallel aktiv.

---

## [2.44.8] - 2026-12-04

### 📝 Festnetz-Protokolle auf Wunsch
* **FRITZ!Box & sipgate:** Aktive Telefonate lassen sich als Text mit getrennten Sprechern „Ich“ und „Gegenstelle“ mitschreiben, ohne Live-Untertitel im Gespräch einzublenden.
* **Zustimmungs-Schutz:** Vor dem Start verlangt ein eigener Dialog die Bestätigung, dass die Gegenseite informiert wurde und zugestimmt hat; inklusive vorgeschlagener Ansage.
* **Standardmäßig privat:** Es wird kein Gesprächsaudio aufgezeichnet oder gespeichert. Der Text nutzt die vorhandene Protokoll-Aufbewahrung, den Protokolle-Reiter, KI-Auswertung, Berechtigungen und Löschung und wird mit dem Asterisk-Anrufverlauf verknüpft.

---

## [2.44.7] - 2026-12-04

### 📱 Freundemenü auf dem iPhone
* **Dialogfokus:** Auswahldialoge fokussieren und öffnen das systemeigene Dropdown unter iOS nicht mehr automatisch.

---

## [2.44.6] - 2026-12-04

### ☎️ Leitungswahl im Theme-Design
* **Leitungsmenü:** Das systemeigene Dropdown durch ein berührungsfreundliches und tastaturbedienbares Menü im aktiven Theme ersetzt.

---

## [2.44.5] - 2026-12-04

### 📱 Mobile Tab-Navigation
* **Kompakte Tabs:** Schmale Karten zeigen Symbole statt Beschriftungen, mit Zähler-Badges und bei Bedarf Zeilenumbruch.

---

## [2.44.4] - 2026-12-04

### ☎️ Aufgeräumte Telefonbedienung
* **Leitungswahl:** Einheitliches, berührungsfreundliches Feld mit Theme-Farben für die Optionen und sichtbarem Tastaturfokus.
* **Wählfeld:** Verbesserte Größe und Lesbarkeit des Platzhalters.

---

## [2.44.3] - 2026-12-04

### 📱 Kompakter mobiler Kartenkopf
* **Einheitliche Kopfzeilen-Buttons:** Schließen, Ruhemodus und Gerätename sind jetzt gleich große, kompakte Icon-Buttons.
* **Kürzerer Titel:** Die Lovelace-Karte zeigt „ChatAssistant“ statt „ChatAssistant Station“.

---

## [2.44.2] - 2026-12-04

### 🔧 Dual-Line-Start repariert
* **Zuverlässige Provider-Auflösung:** Die SIP-Registrar-, Domain- und Proxy-Werte werden jetzt direkt in Variablen übernommen, statt über eine fehleranfällige Mehrzeilen-Shell-Zuweisung.

---

## [2.44.1] - 2026-12-04

### 🔧 Dual-Line-App-Startdiagnostik
* **Genauere Fehlermeldung:** Das Telefon-App-Startskript meldet jetzt Zeile und Exit-Code bei Startfehlern (`addon/telefon/run.sh`), damit ein App-Start nicht mehr ohne erkennbare Ursache beendet wird.

---

## [2.44.0] - 2026-12-04

### ☎️ FRITZ!Box + SIP gemeinsam im Telefon-Reiter (Leitungswahl)
* **Zweite SIP-Leitung direkt mit in `addon/telefon` (2026.12.3):** Neben der FRITZ!Box lässt sich jetzt gleichzeitig ein direkter SIP-Anbieter (`sip2_provider`: `sipgate`, `telekom`, `easybell`, `1und1`, `custom`) parallel betreiben – ganz ohne zusätzlichen Tab.
* **Leitungswahl & Anzeige in der Karte:** Sobald 2 Leitungen aktiv sind, zeigt der Reiter **Telefon** automatisch die Auswahl **Leitung** (`FRITZ!Box` / `sipgate` / …), wählt ausgehend über die gewählte Leitung (`X-CA-Line`), überwacht den Status je Leitung per AMI und zeigt die verwendete Leitung bei ein- und ausgehenden Anrufen an.

---

## [2.43.0] - 2026-12-04

### 🗄️ Lokales SQLite-Nachrichtenarchiv & WhatsApp-Export-Import
* **Unbegrenzter Verlauf (`archive.py`):** Optional aktivierbares, lokal unter `.storage/chatassistant_archive.sqlite3` gespeichertes Nachrichtenarchiv (*Datenschutz-by-Default*: standardmäßig AUS, unter *Konfigurieren → Datenschutz* inkl. Aufbewahrungsdauer und Sofort-Löschung steuerbar).
* **Nahtloser Rückblick & kombinierte Suche:** Beim Hochscrollen über das Limit des Messengers hinaus wird automatisch der ältere SQLite-Verlauf nachgeladen; die Suche kombiniert Live-API-Treffer mit dem lokalen Archiv.
* **WhatsApp-Chat-Import (`.txt` / `.zip`):** Exportierte WhatsApp-Verläufe lassen sich direkt im Messenger-Reiter über das Archiv-Symbol importieren (Duplikat-frei für deutsche, englische, US- und ISO-Exportformate, lesbar & durchsuchbar).

---

## [2.42.0] - 2026-12-04

### 🌍 SIP-Telefonie Etappe 3: sipgate & SIP-Anbieter + Festnetz unterwegs (TURN)
* **sipgate, Telekom, easybell, 1&1 & beliebige SIP-Trunks:** `addon/telefon` unterstützt nun direkt `sip_provider` (`fritzbox`, `sipgate`, `telekom`, `easybell`, `1und1`, `custom`), getrennte Auth-ID (`sip_auth_user`), `sip_domain`, `outbound_proxy`, Port/Transport (`udp`/`tcp`) sowie Opus-Audio.
* **Festnetz unterwegs mit TURN/ICE:** `chatassistant/phone/config` liefert jetzt die konfigurierten Home-Assistant-/Nabu-Casa-/TURN-Server (`ice_servers`) an `CaPhoneClient`, während Asterisk WebRTC-Endpunkte mit `ice_support = yes`, `rtp_symmetric = yes`, `force_rport = yes` und optionaler `external_ip` / `stun_server` betreibt.

---

## [2.41.0] - 2026-12-04

### 📦 Lokale Apps als Home-Assistant-App-Repository
* **`repository.json` & Store-Metadaten:** Das Repository ist ab sofort direkt im Home Assistant App-Store als App-Repository eintragbar (`https://github.com/nukleuz80/ha_chatassistant`), um **Telefon (ChatAssistant)**, **WAHA WhatsApp** und **Signal** per Mausklick statt manuellem Kopieren nach `/addons/` zu installieren (`addon/*/config.yaml`, `README*.md` und Wiki inkl. 1-Klick-Link aktualisiert).

---

## [2.40.0] - 2026-12-04

### 🌐 FRITZ!Box per IP & Ausfall-Meldung
* **Meldung wenn die FRITZ!Box nicht antwortet:** `PhoneManager` wertet nun AMI-`Registry`-Ursachen (`fritz_auth` / `fritz_unreachable`) sowie `ContactStatus`-Ereignisse (`qualify_frequency = 30` in `addon/telefon`) aus, meldet Ausfälle am `binary_sensor` (`fritz_reachable`, `fritz_error`) sowie auf dem Bus (`fritz_unreachable` / `fritz_recovered`) und zeigt in der Karte sofort einen klaren Hinweis an.
* **IP-Standard statt `fritz.box`:** `addon/telefon/config.yaml` nutzt nun `192.168.178.1` als Standard-Vorschlag und die Dokumentation im Add-on sowie im Wiki beschreibt direkt die Verwendung der IP-Adresse statt `fritz.box`.

---

## [2.39.0] - 2026-12-04

### 📇 Kontakte ohne FRITZ!Box: CardDAV direkt & Browser-Kontaktauswahl
* **CardDAV-Adressbücher direkt anbinden:** Kontakte lassen sich jetzt auch ganz ohne FRITZ!Box über CardDAV (iCloud mit App-Passwort, Nextcloud, Synology, Google) synchronisieren (`phonebook.py` inkl. Discovery & vCard-3.0/4.0-Parser) und optional mit dem FRITZ!Box-Telefonbuch kombinieren.
* **Android-Kontaktauswahl im Browser:** Im Telefon-Tab erscheint in unterstützten mobilen Browsern (`navigator.contacts.select`) direkt neben der Nummernzeile der Knopf zum Übernehmen eines Kontakts vom Smartphone.

---

## [2.38.0] - 2026-12-04

### 🎭 Gesichtseffekte für Kinder (100 % lokal mit MediaPipe Face Landmarker)
* **8 Live-Video-Effekte direkt im Browser:** Rentiergeweih (mit leuchtender Rudolf-Nase), Kätzchen-Maske, Welpen-Maske (inkl. Zungen-Reaktion beim Mundöffnen), Party-Sonnenbrille, Goldkrone, Piratenhut & Augenklappe, Zauberhut und Schmetterlings-Maske folgen bis zu 2 Gesichtern flüssig bei Kopfneigung und -bewegung – in 1:1-Videoanrufen und Hauskonferenzen (`⋯` → `✨ Effekte`).
* **Vollständig lokal ohne Cloud:** Das `@mediapipe/tasks-vision`-Bundle (`vision_bundle.mjs`), WASM-Engine und das `face_landmarker.task`-Modell liegen lokal unter `cards/mediapipe/` (`StaticPathConfig`), ganz ohne CDN-Abrufe oder Cloud-Verbindung.
* **Nahtloser Kamerawechsel & Ansichtsschutz:** `WebRTCManager.setVideoFilterTrack()` tauscht den ausgehenden Videotrack über `replaceTrack()` ohne Neuverhandlung aus; Kamera-Umschalten (Front/Rück) und Ansichtswechsel behalten den aktiven Effekt bei.

---

## [2.37.0] - 2026-12-04

### ☎️ SIP-Telefonie Etappe 2: Halten & an Station weiterleiten
* **Gespräche halten & fortsetzen:** Aktive FRITZ!Box-Telefonate lassen sich direkt in der Telefon-Ansicht sowie im schwebenden Dock (`<chatassistant-dock>`) mit **Halten / Weiter** per SIP-Re-INVITE (`session.hold()` / `session.unhold()`) pausieren, inkl. „Gehalten“-Anzeige und neuem WebSocket-Befehl `chatassistant/phone/hold`.
* **An andere Station weiterleiten:** Über **Weiterleiten** im laufenden Telefonat wählst du jede verbundene lokale Station (z. B. Wohnzimmer oder Büro) aus. Per AMI-`Redirect` auf dem FRITZ!Box-Kanal klingelt gezielt nur noch die Ziel-Station (`chatassistant/phone/transfer` → Event `phone_transfer`) mit Push und Hinweis *„Weitergeleitet von …“*, während das Gespräch unterbrechungsfrei übergeben wird.

---

## [2.36.0] - 2026-12-04

### 📞 Gespräche überleben jeden Ansichtswechsel (Globales Gesprächsfenster)
* **Globale Gesprächs-Runtime (Lazy-Start):** Laufende 1:1-Anrufe, Freundes-/Raumanrufe, Hauskonferenzen und FRITZ!Box-Festnetztelefonate bleiben beim Wechsel der Dashboard-Ansicht, beim Öffnen von HA-Seiten (Einstellungen, Energie, Medien) oder beim Bearbeiten des Dashboards ununterbrochen verbunden (`ChatAssistantRuntime`). Der Start erfolgt erst beim ersten Öffnen einer echten ChatAssistant-Karte (Vorschauen im Karten-Picker bleiben vollständig isoliert).
* **Schwebendes Dock (`<chatassistant-dock>`) & Vollbild-Modal:** Sobald während eines Gesprächs keine ChatAssistant-Karte sichtbar ist, erscheint ein in alle 4 Ecken verschiebbarer Mini-Player (PiP) mit Kamera-/Video-Vorschau, Mikrofon-/Lautsprecher-Stummschaltung, Browser-PiP, **Vergrößern** (Voll-Modal über jeder HA-Seite), **Zur Karte** und **Auflegen**. Auch reine Audio-Anrufe, Mehrpersonen-Konferenzen und FRITZ!Box-Telefonate spielen über persistente Audio-Elemente nahtlos weiter.
* **Kachel-Minimierung & Wiederbeitritt nach Reload:** Kachel-Karten (`layout: tile`) lassen sich jetzt auch während eines laufenden Anrufs zuklappen, während das Gespräch im PiP-Dock weiterläuft; beim Zurückkehren zu einer Ansicht mit Karte dockt das Gespräch automatisch wieder ein. Nach einem versehentlichen Browser-Reload erscheint bei noch laufender Hauskonferenz 20 Sekunden lang ein **Wieder beitreten**-Hinweis.
* **Backend-Toleranzfenster (5 Sekunden):** `session_manager.py` und `chatassistant/register` (`resume: true`) halten den aktiven Anruf- oder Konferenzstatus bei kurzen WebSocket-Unterbrechungen stabil, statt sofort aufzulegen.

---

## [2.35.5] - 2026-12-04

### 🔕 Kontakte/Chats stummschalten & Konferenz-Lautstärke / Gastgeber-Stummschaltung
* **Kontakte & Messenger-Chats pro Benutzer stummschalten:** Im Stations- und Freundesmenü sowie in der Kopfzeile geöffneter Messenger-Chats lassen sich Kontakte und Chats gezielt für **8 Stunden**, **1 Woche** oder **immer** stummschalten (`chatassistant/mutes/set`, Speicherung in `.storage/chatassistant.user_mutes`). Stummgeschaltete Einträge zeigen 🔕 in der Liste, unterdrücken den Anruf-Klingelton auf eigenen Geräten und senden mobile Call-Pushs lautlos.
* **Hauskonferenz – Teilnehmer individuell regeln:** Jede entfernte Kachel in der Hauskonferenz besitzt nun einen lokalen Lautstärke-Schieberegler (`0–100 %`) sowie einen Stumm-Knopf nur für das eigene Gerät, ohne das laufende Video neu aufzubauen.
* **Hauskonferenz – „Alle anderen stummschalten“:** Der aktive Konferenz-Gastgeber (automatisch vererbt, falls der Erste geht) erhält im Konferenz-Menü die Aktion **Alle anderen stummschalten** (`chatassistant/conference/mute_all` → `conference_force_mute`).

---

## [2.35.4] - 2026-12-04

### 🩺 Anonymisiertes Diagnose-Paket & Tailscale-5-Schritt-Anleitung
* **Anonymisierter Diagnose-Export:** Neuer Admin-WebSocket-Befehl `chatassistant/privacy/diagnostics` und passender Download-Button **„Diagnose-Paket (anonymisiert) herunterladen“** im Datenschutz-Modal der Karte. Exportiert Umgebungs-, ICE-/STUN-/TURN-, Präsenz-, Aufbewahrungs- und Modul-Statusdaten ohne Klartext-URLs, Hostnamen, Tokens, Benutzer- oder Gerätenamen.
* **Tailscale 5-Schritt-Anleitung & Doku-Verlinkung:** Neue Schritt-für-Schritt-Anleitung für Tailscale Serve/Funnel und Node-Sharing im deutschen und englischen Wiki (*Freunde & Remote-Verbindungen*, direkt verlinkt aus *Installation & Einrichtung*).

---

## [2.35.3] - 2026-12-04

### 🔒 Privacy-by-Default, automatische Löschfristen & DSGVO-Betroffenenrechte
* **WebRTC ohne Google-STUN als Standard:** `ice_privacy_mode` steht standardmäßig auf `no_google` (kein `stun.l.google.com`, stattdessen HA-TURN/Cloudflare STUN). Für rein lokale Heimnetz-Anrufe werden leere `iceServers` verwendet (`[]`), und im Modus `local_or_own_turn` wird komplett auf öffentliche STUN-Server verzichtet.
* **Automatische Löschfristen (TTL) & Konfigurations-Optionen:** Neue Options-Seite **„🛡️ Datenschutz & Speicherdauer“** (`privacy`) mit konfigurierbaren Fristen für Besucher-Schnappschüsse (`14` Tage), Gesprächsprotokolle (`30` Tage) und Anrufbuch (`90` Tage Standard), inkl. automatischer 6-Stunden-Bereinigung sowie Sofort-Löschung.
* **Sparsame Voreinstellungen:** Automatische Schnappschüsse beim Annehmen von Videoanrufen (`auto_snapshot_on_call`) und automatische Messenger-Lesebestätigungen (`messenger_send_read_receipts`) sind standardmäßig deaktiviert.
* **Sensor- & Benachrichtigungsschutz:** Optionaler Sensor-Schutz (`summary_sensor_privacy`) verbirgt Anrufernamen, Transkripte und Zusammenfassungen im HA-Sensor; optionales `anonymize_notifications` entfernt Namen aus Echo-Durchsagen und Push-Mitteilungen.
* **DSGVO Art. 15 & Art. 17 in der Karte:** Neues Modal **„🛡️ Datenschutz & Transparenz“** mit Live-Übersicht aktiver Dienste und Fristen, Download aller eigenen Daten (`chatassistant/privacy/export_my_data`), Löschen lokaler Browser-Daten sowie Papierkorb zum Löschen eigener Anrufbuch-Einträge (`chatassistant/call_log/delete_own`).

---

## [2.35.2] - 2026-12-04

### 👻 Präsenz-Privatsphäre: Online-Status verbergen (`invisible`) & Abwesend (`away`)
* **Vier Präsenz-Zustände:** `online` (erreichbar), `away` (Abwesend), `dnd` (Nicht stören) und `invisible` (Unsichtbar / Online-Status verbergen), jeweils mit optionaler Laufzeit (`1 Stunde`, `8 Stunden`, `Bis 7 Uhr`, `Bis zum Ausschalten`) für einzelne Stationen oder das gesamte Zuhause.
* **Unsichtbar (`invisible`):** Externe `ping`-Abfragen melden keinen Online-Status (`offline` / `hidden`), und eingehende Anrufe sowie Konferenz-Einladungen von Freunden werden strikt abgelehnt; ausgehende Anrufe bleiben möglich.
* **Minimierte `ping`-Antworten:** `hass.config.location_name` und `remote_provider` werden bei Erreichbarkeitsprüfungen nicht mehr nach außen gesendet.
* **Pro-Freund-Sichtbarkeit:** Im **`⋮`**-Menü eines Freundes lässt sich der Online-Status gezielt für einzelne Kontakte verbergen (`follow_hub`, `hide`, `allow`); `binary_sensor.…_online` unterdrückt dabei `last_seen` und ergänzt das Attribut `availability`.
* **Home Assistant Entität & Dienst:** Neue `select.chatassistant_hub_prasenzstatus`-Entität und neuer Dienst `chatassistant.set_presence` für Automationen.
* **Konsolen-Hygiene:** Browser-Konsolen-Logs in der Karte nennen keine Stations-, Peer- oder Raum-IDs mehr.

---

## [2.35.1] - 2026-12-04

### 🔐 PIN-geschützte Freundes-Einladungscodes (`CAF2.…`)
* **Verschlüsselte Einladungen:** Neue Freundes-Einladungscodes (`CAF2.…`) werden mit einem zufälligen 6-stelligen Einmal-PIN per PBKDF2-HMAC-SHA256 + AES-GCM verschlüsselt. Weder der kopierte Code noch der QR-Code enthalten eine lesbare Nabu-Casa-, Cloudflare- oder Tailscale-URL.
* **Bestandsschutz (`CAF1.`):** Bestehende Freundschaften und ältere `CAF1.`-Einladungscodes funktionieren ohne Änderung weiter.
* **Karte:** Der Einladungsdialog zeigt den Einmal-PIN zum separaten Weitergeben an; beim Einlösen oder Scannen eines `CAF2.`-Codes fragt die Karte automatisch nach dem PIN.

---

## [2.35.0] - 2026-12-04

### 🛡️ DSGVO-Datenschutzrichtlinie, URL-Verschleierung & Log-Hygiene
* **Datenschutzrichtlinie (DSGVO):** Vollständig ausgearbeitete Datenschutzrichtlinie auf Deutsch ([PRIVACY_de.md](PRIVACY_de.md)), Englisch ([PRIVACY.md](PRIVACY.md)) und im Wiki (*Datenschutz & DSGVO*).
* **URL-Verschleierung in Logs & Exceptions:** Externe Adressen (Nabu Casa `*.ui.nabu.casa`, Cloudflare Tunnel, Tailscale `*.ts.net` / `100.64.0.0/10`, DuckDNS, eigene Domains) sowie Einladungscodes und Header-Geheimnisse werden in sämtlichen Log-Ausgaben und Fehlertexten automatisch durch nicht umkehrbare Kurz-Hashes maskiert (`[nabu_casa#…]`, `[tailscale#…]`).
* **Verschlüsselte Ablage & keine Klartext-URLs in Sensoren/Listen:** Freundes-URLs werden im privaten Speicher `.storage/chatassistant.friends` verschlüsselt gespeichert (`enc:v1:…`; bestehende Einträge werden beim Laden automatisch migriert). `remote_url` und `url` wurden vollständig aus `StationInfo.to_dict()`, `Friend.public()`, den WebSocket-Listen und den Home-Assistant-Sensoren entfernt; `stations` und `ringing_stations` werden nicht mehr im Recorder historisiert.
* **Minimierte Signalisierung & Admin-Schutz:** `sender_nabu_url` wird nicht mehr bei Freundes- oder Routine-Signalen mitgesendet. Die Übersicht *„Deine Adressen“* (`chatassistant/my_addresses`) sowie `my_nabu_url` sind auf Administratoren beschränkt.
* **Endpunkt-Härtung:** `/api/chatassistant/remote_signal` begrenzt Fehlversuche und Abrufspitzen pro IP (HTTP `429`) und gibt einheitliche Fehlerantworten ohne Konfigurations-Details zurück.

---

## [2.34.2] - 2026-12-04

### 🐛 Freundes-Anrufe: Protokoll auch beim Auflegen der Gegenseite
* Bei Anrufen mit Freunden speicherte nur das Home Assistant das Gesprächsprotokoll, auf dessen Seite aufgelegt wurde. Legte der Freund auf, war bei dir alles Mitgeschriebene weg, umgekehrt genauso. Jetzt speichern beide Seiten das Protokoll, egal wer auflegt. Damit es auch beim Freund klappt, braucht er ebenfalls 2.34.2.

---

## [2.34.1] - 2026-12-04

### 🐛 Anrufe mit Freunden: Ton und Bild kommen durch
* Bei Anrufen zwischen zwei Haushalten über das Internet kam die Verbindung zustande, aber ohne Ton und Bild. Das passiert, wenn ein Anschluss keine eigene öffentliche IPv4-Adresse hat (CGNAT, DS-Lite, oft bei Kabel und Mobilfunk). ChatAssistant nutzt jetzt die TURN-Relais, die Home Assistant kennt. Mit Nabu Casa ist das der Cloudflare-Relay, ohne weitere Einrichtung. Ein eigener TURN-Server aus den Optionen hat weiter Vorrang.
* Die Karte holt sich alle 30 Minuten und beim Zurückkehren auf die Ansicht frische Relay-Zugangsdaten, damit sie auch auf Wandtablets nicht ablaufen.

---

## [2.34.0] - 2026-12-03

### 🔔 Klingeltöne zur Auswahl und eigene Töne
* Unter **Einstellungen → Mikrofon & Ton** gibt es jetzt acht eingebaute Klingeltöne: Klassisch, Telefonklingel, Ding-Dong, Marimba, Digital, Harfe, Sanft und Retro. Mit ▶ hörst du sie vorher an.
* Für **Anrufe** (Stationen, Freunde, Konferenz-Einladungen) und **Festnetz** wählst du jeweils einen eigenen Ton. So hörst du sofort, ob das Festnetz klingelt. Die Wahl gilt pro Gerät.
* **Eigene Töne hochladen:** MP3, M4A, WAV, OGG oder FLAC bis 3 MB. Die Datei liegt danach in Home Assistant und ist auf allen Geräten wählbar. Löschen dürfen nur, wer den Ton hochgeladen hat, und Admins. Fehlt ein gewählter Ton, klingelt es klassisch.
* Der erste Klingelton kommt jetzt sofort statt nach gut zwei Sekunden.

---

## [2.33.1] - 2026-12-03

### 🐛 Festnetz: Karte verbindet sich wieder
* Nach einem Verbindungsabbruch (z. B. die iPhone-App im Hintergrund) blieb der Reiter **Telefon** bei „Verbindet …“, rausrufen ging nicht mehr. Die Karte versuchte es mit einer abgelaufenen Anmeldung immer wieder. Jetzt holt sie sich jedes Mal eine frische, sobald die App wieder im Vordergrund ist, das Netz zurück ist und sonst spätestens nach einer Minute.

---

## [2.33.0] - 2026-12-03

### 📒 FRITZ!Box-Telefonbuch
* **Namen statt Nummern:** Eingehende und ausgehende Festnetz-Anrufe zeigen den Namen aus dem FRITZ!Box-Telefonbuch: in der Karte, im Push, in der Echo-Ansage („Anruf von Oma für das Festnetz“) und im Anrufbuch. Schickt die FRITZ!Box selbst einen Namen mit, gilt der.
* **Suche beim Wählen:** Im Reiter **Telefon** Namen oder Ziffern tippen, passende Kontakte erscheinen darunter, mit Anruf-Knopf. Enter oder **Anrufen** nimmt den ersten Treffer. Unter der Nummer steht, wem sie gehört.
* **Kontakte der Smartphones:** Gleicht die FRITZ!Box Google- oder iCloud-Kontakte ab, sind sie automatisch dabei.
* **Einrichtung** unter *Konfigurieren → ☎️ Festnetz → Telefonbuch aus*: den vorhandenen Eintrag **FRITZ!Box Tools** wählen (keine neuen Zugangsdaten nötig) oder ✏️ mit eigener Adresse, Benutzer und Kennwort. Der Dialog prüft den Zugriff sofort.
* Das Telefonbuch wird alle 6 Stunden gelesen und gemerkt. Antwortet die FRITZ!Box nicht, bleiben die Namen trotzdem da, auch nach einem Neustart. Der Sensor `…_festnetz_verbunden` zeigt `phonebook_contacts` und `phonebook_error`.

---

## [2.32.0] - 2026-12-03

### ☎️ Festnetz über die FRITZ!Box
* Neue App **Telefon (ChatAssistant)** im Ordner `addon/telefon`: ein schlankes Asterisk, das sich als **IP-Telefon an der FRITZ!Box** anmeldet. Die Karten melden sich über Home Assistant bei der App an, das geht auch per HTTPS und Nabu Casa, ohne offene Ports.
* **Eingehende Anrufe:** Alle Karten klingeln mit Name und Nummer. *Nicht stören* lehnt ab, *Lautlos* klingelt stumm. Dazu ein Push mit **Öffnen** und **Ablehnen**, die Echo-Ansage (die Nummer Ziffer für Ziffer) und ein Eintrag im Anrufbuch. Verpasste Anrufe bekommen einen Push mit **Zurückrufen**.
* **Neuer Reiter „Telefon“** mit Wähltasten, den letzten Festnetz-Anrufen zum Zurückrufen und einem **Echo-Test**, der Mikrofon und Ton ohne FRITZ!Box prüft.
* **Im Gespräch:** Stummschalten, Tastatur für Tonwahl (z. B. Ansagemenüs) und Auflegen.
* **Einrichtung** unter *Konfigurieren → ☎️ Festnetz*: Adresse und Geheimnis der App. Der Dialog prüft die Verbindung sofort.
* **Für Automationen:** `binary_sensor.chatassistant_hub_festnetz_verbunden` und das Ereignis `chatassistant_phone_event`.
* Hinweis: Unterwegs steht die Anmeldung, die Sprache läuft aber erst im Heimnetz zuverlässig. Ein TURN-Relay für die App folgt.

---

## [2.31.0] - 2026-12-03

### 🔕 Lautlos-Modus pro Station
* Neu unter **⚙️ → Lautlos**: Anrufe kommen weiter an und lassen sich annehmen, aber **ohne Klingelton**, **ohne Echo-Ansage** und mit **Push ohne Ton**. Praktisch fürs Kinderzimmer-Tablet am Abend oder das Handy in der Besprechung.
* **Dauer** wählen: 1 Stunde, 8 Stunden, bis 7 Uhr oder bis zum Ausschalten. Danach klingelt die Station von selbst wieder, auch nach einem Neustart.
* **Schalter in Home Assistant** pro Station (`switch.chatassistant_hub_<station>_lautlos`) und Dienst **`chatassistant.set_quiet`** mit Dauer, für Automationen (z. B. „ab 20 Uhr lautlos“). Geht auch, wenn das Gerät gerade aus ist.
* Bei einem Rundruf wird die Echo-Ansage nur weggelassen, wenn alle angerufenen Stationen lautlos sind.
* In der Stationsliste steht bei lautlosen Stationen „Bereit · lautlos“.

### 😴 Nicht stören mit Dauer
* „Nicht stören“ fragt beim Einschalten jetzt ebenfalls nach der Dauer (1 Stunde, 8 Stunden, bis 7 Uhr, bis zum Ausschalten) und schaltet sich danach selbst aus.

---

## [2.30.0] - 2026-12-03

### 📞 Aufgeräumte Anrufleiste mit ⋯ und Kamera drehen
* Die Anrufleiste zeigt nur noch das Wichtigste: **Stumm, Kamera an/aus, Kamera drehen, Tür** (falls eingerichtet), **Chat, ⋯ und Auflegen**.
* **⋯** klappt darüber eine zweite Zeile auf mit **Geräten** (Mikrofon, Kamera, Lautsprecher), **Untertiteln**, **Schnappschuss** und **Freund einladen** (Konferenz). Die Zeile bleibt offen, bis du sie wieder schließt.
* **Kamera drehen**: wechselt im Gespräch zwischen Front- und Rückkamera (iPhone, iPad, Android). Am Computer mit mehreren Kameras geht es zur nächsten Kamera.
* Was das Gerät nicht kann, wird nicht angezeigt: „Kamera drehen“ nur mit mindestens zwei Kameras und eingeschalteter Kamera, die Lautsprecher-Wahl nur in Browsern, die sie unterstützen.

---

## [2.29.1] - 2026-12-03

### 📱 Anrufleiste auf dem Handy
* Mit dem neuen Geräte-Knopf hat die Anrufleiste sieben Knöpfe; auf schmalen Handys waren der linke und der rechte abgeschnitten. Die Leiste rückt jetzt enger zusammen und verkleinert die Knöpfe bei Bedarf etwas, alle bleiben sichtbar.

---

## [2.29.0] - 2026-12-03

### 🎧 Geräteauswahl: Mikrofon, Kamera, Lautsprecher
* Unter **⚙️ → Mikrofon & Ton** wählst du für jedes Gerät, welches **Mikrofon**, welche **Kamera** und welcher **Lautsprecher** standardmäßig benutzt wird, etwa Headset statt eingebautem Mikrofon oder Bluetooth-Kopfhörer statt Lautsprecher. Die Wahl gilt für diesen Browser auf diesem Gerät.
* **Vorschau** mit Kamerabild und Pegelbalken, **Testton** über den gewählten Lautsprecher; der Mikrofontest nimmt mit dem gewählten Mikrofon auf.
* **Im Gespräch wechseln**: Der neue Knopf in der Anrufleiste öffnet die Geräteliste. Mikrofon, Kamera und Lautsprecher wechseln ohne Auflegen, das Gegenüber merkt nur den Tausch.
* **Rückfall**: Ist das gewählte Gerät nicht angeschlossen oder belegt, nimmt die Karte das Standardgerät und sagt es dir. Wird ein Headset im Gespräch abgezogen, geht es mit dem Standard-Mikrofon weiter.
* **Neues Gerät angesteckt**: Im Gespräch erscheint „… erkannt – wechseln“, ein Tipp genügt.
* Lautsprecher-Wahl gibt es nur in Browsern, die das können (Chrome, Edge, Firefox); Safari auf dem iPhone legt den Ausgang selbst fest.

---

## [2.28.0] - 2026-12-03

### 🔗 Deine Adressen
* In den Einstellungen der Karte steht ein neuer Bereich **„Deine Adressen“**. Er zeigt, unter welchen Adressen dein Home Assistant erreichbar ist, jeweils mit **Kopieren**:
  * **Nabu Casa** (Home Assistant Cloud)
  * **Tailscale**: MagicDNS-Name oder 100er-IP, mit HTTPS-Adresse, wenn die Tailscale-App Home Assistant per „serve“ oder „funnel“ freigibt
  * **Cloudflare-Tunnel** aus der Cloudflared-App und **DuckDNS** aus der DuckDNS-App
  * die externe und die interne Adresse aus den Netzwerk-Einstellungen von Home Assistant, sonst die Adresse im Heimnetz
* Weitere Adressen, etwa eine eigene Domain, lassen sich im Optionsschritt **Remote** unter „Weitere eigene Adressen“ eintragen, eine pro Zeile.
* Die Liste sehen nur die Benutzer deines eigenen Home Assistant. An Partner und Freunde geht davon nichts.

---

## [2.27.0] - 2026-12-03

### 🔇 Stumm im Gespräch
* Wer im Anruf den Mikrofon-Knopf drückt, ist stumm: Er hört weiter alles, die anderen hören ihn nicht. Neu ist, dass die anderen das jetzt auch **sehen**: im Einzelgespräch steht „… ist stumm“ im Bild, in der Hauskonferenz erscheint ein rotes Mikrofon-Symbol an der Kachel. Das gilt auch für Anrufe mit Partner, Freunden (auch als Gäste in der Hauskonferenz) und im Raum.
* Am eigenen Bild steht deutlich **„Du bist stumm“**.
* Wer stumm ist und trotzdem spricht, bekommt den Hinweis **„Du sprichst, bist aber stumm – tippen zum Einschalten“**. Dafür wird das Mikrofon nur im eigenen Browser abgehört, es geht nichts an die anderen.
* Am PC schaltet die Taste **M** im Gespräch stumm und wieder laut (nicht beim Tippen im Chat).

---

## [2.26.0] - 2026-12-03

### 🏷️ Versionsnummer im Kopf der Karte
* Neben „ChatAssistant“ steht oben in der Karte jetzt die aktive Version (z. B. `v2.26.0`). So sieht man ohne Umweg über die Einstellungen, welche Version läuft, und ob der Browser schon die neue Karte geladen hat. Auf schmalen Bildschirmen steht sie klein unter dem Titel.

---

## [2.25.0] - 2026-12-03

### 📱 Push aufs Handy mit Antwort-Knöpfen
* Neuer Optionsschritt **📱 Push aufs Handy**: Handys mit der Home-Assistant-App auswählen, Antwort-Knöpfe festlegen (Vorgabe: „Geht gerade nicht“, „Bin einkaufen“, „Bin unterwegs“, „Rufe gleich zurück“).
* Bei einem Anruf kommt eine Push; ein Tipp öffnet ChatAssistant. Ein Antwort-Knopf schickt dem Anrufer „⚡ Schnellantwort: …“ in den Chat und lehnt ab, **Antworten …** nimmt eigenen Text, **Ablehnen** lehnt ohne Text ab. Die Karte hört dann auf zu klingeln und zeigt „Am Handy beantwortet“.
* Standardmäßig geht die Push nur an das Handy der angerufenen Person. Stationen ohne angemeldeten Benutzer und Rundumrufe gehen an alle gewählten Handys. Auch Anrufe von Partner und Freunden lösen die Push aus.
* Wird abgenommen, verschwindet die Push. Bleibt ein Anruf unbeantwortet, wird sie zu **„Verpasster Anruf von …“** mit **Zurückrufen**; der Knopf öffnet ChatAssistant und fragt „… zurückrufen?“ mit Sprach- oder Videoanruf (braucht das Anrufbuch).
* Wer bisher einen `notify.mobile_app_…`-Dienst eingetragen hatte, bekommt die neuen Pushes automatisch auf dieses Handy.
* Fix: Schnellantworten zählen im Anrufbuch jetzt als „abgelehnt“ statt „verpasst“.

---

## [2.24.0] - 2026-12-03

### ⏰ Geplante Nachrichten
* Im Messenger-Chat gibt es neben dem Senden-Knopf eine **Uhr**, sobald Text im Eingabefeld steht. Darüber wählt man „In 1 Std.“, „Heute 18:00“, „Morgen 07:00“, „Morgen 09:00“ oder ein beliebiges Datum mit Uhrzeit. Kurz nach Mitternacht steht auch „Heute 07:00“ zur Wahl.
* Home Assistant verschickt die Nachricht zur gewählten Zeit über denselben Messenger (Telegram, WhatsApp, Signal, Matrix, Discord), auch wenn keine Karte offen ist.
* Über dem Eingabefeld zeigt eine Leiste die geplanten Nachrichten des Chats. Aufgeklappt lässt sich jede **jetzt senden** oder **löschen**.
* Geplante Nachrichten überstehen Neustarts. War HA zur Sendezeit aus, geht die Nachricht nach dem Start raus, wenn sie höchstens 12 Stunden zu spät ist. Sonst erscheint sie als „Nicht gesendet“.
* Ist der Messenger gerade nicht verbunden, versucht HA es 10 Minuten lang jede Minute erneut. Danach meldet es sich mit einer Benachrichtigung.

---

## [2.23.0] - 2026-12-03

### 💬 Messenger-Zähler und Statistik-Sensoren
* Neu unter *Konfigurieren → Anrufbuch & Statistik*: **Messenger-Nachrichten zählen** (Standard aus). Ab dem Einschalten werden empfangene und gesendete Nachrichten pro Chat und Tag gezählt, für Telegram, WhatsApp, Signal, Matrix und Discord. Gespeichert werden nur Zahlen und Chatnamen, keine Texte.
* Der Reiter **Statistik** zeigt Administratoren dann den Abschnitt „Nachrichten“: Anzahl mit Vergleich zum Vorzeitraum, Empfangen/Gesendet, die aktivsten Chats und die Verteilung auf die Messenger. Ist nur der Zähler an und das Anrufbuch aus, zeigt der Reiter nur die Nachrichten.
* Neu: **Statistik-Sensoren** (Standard aus) am Hub-Gerät: Gesprächszeit heute, Gesprächszeit diesen Monat, Anrufe heute, Verpasste Anrufe heute (mit Anrufer als Attribut) und mit Zähler Nachrichten heute. Sie springen um Mitternacht auf 0 und eignen sich für Dashboards und Automationen. Ausschalten entfernt sie wieder.
* „Alle Einträge löschen“ löscht auch die Nachrichtenzahlen.

---

## [2.22.0] - 2026-12-02

### 📊 Anrufbuch in Home Assistant und Reiter „Statistik“
* Home Assistant schreibt jetzt jeden Anruf mit: wer mit wem, wann, wie lange es klingelte und wie lange gesprochen wurde, angenommen, verpasst oder abgelehnt. Das gilt auch für Hauskonferenzen, Rundumrufe, Anrufe von Freunden und dem Remote-Partner sowie Raum-Anrufe.
* Der Reiter **Anrufe** zeigt diese Liste auf allen Geräten gleich. Schnappschüsse, Protokolle und KI-Zusammenfassungen des Geräts bleiben dran. Was ein Browser schon an Anrufen kannte, wird einmalig übernommen.
* Neuer Reiter **Statistik**: Gesprächszeit (mit Vergleich zum Vorzeitraum), Gespräche und Ø-Dauer, Verpasste und Annahmequote, Ø Zeit bis zur Annahme, Rangliste „Mit wem du sprichst“ mit Anruf-Knopf, Gesprächszeit pro Tag oder Monat, „Wann telefoniert wird“ (Wochentag × Uhrzeit), Anrufarten, Geräte, Rekorde (längstes Gespräch, längste Serie, größte Konferenz) und **„Lange nicht gesprochen“** mit Ein-Tipp-Anruf. Zeitraum Woche, Monat, Jahr oder Gesamt.
* Neue Einstellung *Konfigurieren → Anrufbuch & Statistik*: Anrufbuch an/aus (Standard an), Aufbewahrung (Standard 365 Tage), Sichtbarkeit (Standard: jeder sieht nur seine eigenen Anrufe, Administratoren alles mit Umschalter „Ich / Haushalt“) und „Alle Einträge löschen“. Ausgeschaltet wird nichts gespeichert, und der Reiter verschwindet.
* Pro Gerät lässt sich der Reiter in den Karteneinstellungen ausblenden (z. B. am Wandtablet).

---

## [2.21.0] - 2026-12-02

### ✨ Medien, Dokumente und Links eines Chats
* Neuer Knopf im Chat-Kopf (Bilder-Symbol) öffnet die Übersicht wie bei WhatsApp: Reiter **Medien** (Fotos und Videos als Raster), **Dokumente** (Dateien und Audio mit Größe und Datum) und **Links** (Seitentitel, Adresse, Textausschnitt), jeweils nach Monaten gruppiert.
* Foto oder Video antippen öffnet das Vollbild: wischen oder Pfeiltasten zum Blättern, Herunterladen, „Im Chat zeigen“ springt an die Stelle im Verlauf. Auch bei Dokumenten und Links gibt es „Im Chat zeigen“.
* Vorschaubilder werden erst geladen, wenn sie ins Bild scrollen; ältere Einträge kommen beim Scrollen nach.
* Telegram filtert direkt auf dem Server (ganzer Verlauf). WhatsApp, Signal, Matrix und Discord durchsuchen pro Schritt bis zu 1000 Nachrichten; „Weiter suchen“ geht weiter zurück.

---

## [2.20.1] - 2026-12-02

### 🧹 Code aufgeräumt
* `session_manager.py` (über 3000 Zeilen) aufgeteilt: Benachrichtigungen über Telegram/WhatsApp/Signal liegen jetzt in `notify_channels.py`, die Freunde-Verwaltung in `friend_manager.py`. Verhalten unverändert, alle Tests in echtem HA laufen weiter.
* `ruff.toml` mit der Import-Reihenfolge von Home Assistant.

---

## [2.20.0] - 2026-12-02

### ✨ Online-Sensor pro Freund
* Jeder Freund mit eigenem Home Assistant bekommt einen Verbindungs-Sensor „<Name> online“ – für Automationen wie „Sag Bescheid, wenn Oma wieder erreichbar ist“ oder fürs Dashboard.
* Attribute: zuletzt erreichbar, zuletzt gesprochen, gerade im Gespräch, gemeinsam/persönlich. Adresse und Geheimnis stehen nicht in den Attributen.
* Persönliche Freunde: Sensor anfangs deaktiviert, weil Entitäten für alle Benutzer sichtbar sind.
* Sensoren kommen und gehen mit den Freunden, auch wenn ein Freund entfernt wurde, während Home Assistant aus war. Umbenennen behält die Entitäts-ID.
* `strings.json` (englische Quelle) hatte deutsche Sensornamen; korrigiert.

### 🧪 Tests
* Neuer Test in echtem HA: gemeinsamer/persönlicher/Raum-Freund, Prüfung macht den Sensor `on`, Umbenennen, Entfernen.

---

## [2.19.1] - 2026-12-02

### 🎨 Farben aus dem Theme
* Die Akzentfarben der Karte (Grün für online, Rot, Blau, Lila für Ruhemodus, Gelb/Orange für Hinweise) kommen jetzt aus dem Home-Assistant-Theme (`--green-color`, `--red-color`, `--blue-color`, `--purple-color`, `--amber-color`, `--orange-color`, `--light-blue-color`, `--disabled-text-color`) – mit den bisherigen Farben als Rückfall.
* Der Rand des Online-Punkts folgt dem Kartenhintergrund, der Hover-Ton des Hauptknopfs der Primärfarbe.
* Bewusst fest bleiben: dunkle Videoflächen mit ihren Untertiteln, Markenfarben der Messenger und der weiße Hintergrund des QR-Codes (sonst nicht scanbar).

---

## [2.19.0] - 2026-12-02

### ✨ Discord-Modul über einen eigenen Bot
* Neuer Reiter **Discord**: Textkanäle der Server, auf denen der Bot ist, und Direktnachrichten an ihn – mit Verlauf, Live-Nachrichten, Antworten, Fotos, Dateien und Suche.
* Ohne Zusatz-Bibliothek: Gateway-Websocket mit Herzschlag und Wiederaufnahme nach Verbindungsabbruch, REST für Verlauf und Senden, Wartezeit bei Discord-Ratenlimit.
* Einrichtung unter **Konfigurieren → 🎮 Messenger: Discord**; das Token wird beim Speichern geprüft und liegt im privaten Speicher.
* Sicher: kein `@everyone`- oder Rollen-Ping aus Home Assistant, Anhänge nur vom Discord-CDN, Kanal-IDs werden geprüft. Ein abgelehntes Token zeigt „nicht angemeldet“ statt endlos neu zu verbinden.
* Lange Texte werden in Stücke à 2000 Zeichen geteilt; Dateien bis 10 MB.

### 🧪 Tests
* Neue Tests in echtem HA gegen ein nachgebautes Discord (Gateway und REST): Anmeldung, Chatliste, Live-Nachricht, Senden, Aufteilen, Suche, CDN-Schutz, falsches Token, Einstellungsschritt.

---

## [2.18.1] - 2026-12-02

### 🐛 Rückmeldung bei Konferenz-Einladungen
* Wer einen Freund in die Konferenz einlädt, erfährt jetzt, wie es ausging: „hat abgelehnt“, „hat nicht geantwortet“ (nach 90 Sekunden) oder sofort „bei deinem Freund ist gerade kein Gerät frei“ statt der irreführenden Meldung „nicht erreichbar“.
* Lehnt ein Gerät beim Freund ab, hört es auf allen seinen Geräten auf zu klingeln; ein späterer Beitritt ist dann nicht mehr möglich.
* Offene Einladungen verfallen, wenn die Konferenz endet; ihre Zeitgeber laufen in der Ereignisschleife von Home Assistant und werden beim Entladen aufgeräumt.

### 🧪 Tests
* Zwei neue Tests in echtem HA: Ablehnen, keine Antwort (Zeitsprung), besetzt, Ablehnen auf Gast-Seite.

---

## [2.18.0] - 2026-12-02

### ✨ Chat und Untertitel für Gäste in der Hauskonferenz
* Konferenz-Chat (Text und Fotos) und Untertitel gehen jetzt auch an Freunde, die als Gast dabei sind, und von ihnen zurück; zwischen Gästen aus verschiedenen Häusern leitet der Gastgeber weiter.
* Untertitel: nur fertige Sätze gehen nach außen (eine Anfrage pro Satz, nicht pro Wort).
* Sätze der Gäste landen im Konferenz-Protokoll des Gastgebers; der Gast bekommt beim Verlassen oder am Ende sein eigenes Protokoll „Konferenz bei …“.
* Videos und Sprachnachrichten liegen nur auf dem eigenen Home Assistant: Gäste sehen stattdessen einen Hinweis.

### 🧪 Tests
* Die Konferenz-Gast-Tests prüfen jetzt auch Chat, Untertitel, Protokoll und die Abwehr fremder Absender.

---

## [2.17.0] - 2026-12-02

### ✨ Freunde in die Hauskonferenz einladen (Etappe 3 der Freundesliste)
* Neuer Knopf **👤+** in der Konferenz: Freund auswählen, bei ihm klingelt es, „Beitreten“ bringt ihn als Gast in die Konferenz (höchstens drei Freunde, Einladung gilt 90 Sekunden).
* Die Home Assistants leiten Angebot, Antwort und ICE-Kandidaten zwischen den Geräten weiter (neues Modul `friend_conference.py`); Gäste aus verschiedenen Häusern verbindet der Gastgeber miteinander. Bild und Ton bleiben Ende-zu-Ende zwischen den Geräten.
* Wer später der Konferenz beitritt, verbindet sich automatisch auch mit den Gästen. Verlässt jemand die Konferenz oder endet sie, erfahren es alle Seiten.
* Sicherheit: Signale nur mit dem Geheimnis des Freundes und nur zwischen Geräten, die wirklich in dieser Konferenz sind; Beitritt nur mit offener Einladung; Größenbegrenzung für weitergeleitete Signale; eigene Freunde lädt nur ihr Besitzer ein, bei ihm klingeln nur seine Geräte.
* Noch nicht dabei: Konferenz-Chat und Untertitel für Gäste.

### 🧪 Tests
* Zwei neue Tests in echtem HA: Gastgeber mit zwei Gästen (Einladen, Beitritt, Weiterleitung, Umleitung zwischen Gästen, Abwehr fremder Signale, Verlassen, Ende) und die Gast-Seite.

---

## [2.16.0] - 2026-12-02

### ✨ Einladung per QR-Code (Etappe 4 der Freundesliste)
* Der Einladungscode erscheint zusätzlich als QR-Code (in Home Assistant erzeugt, Bibliothek `segno`, im Hintergrund-Thread).
* Wo der Browser es kann (Chrome auf Android, sichere Verbindung), bietet „Freund hinzufügen“ **QR-Code scannen** an: Kamera auf, Code erkannt, Freund gespeichert. Die Kamera geht beim Schließen sofort wieder aus.
* Ohne Kamera-Scan (z. B. iPhone) bleibt Eintippen/Einfügen; die iPhone-Kamera liest den QR-Code als Text.

---

## [2.15.0] - 2026-12-02

### ✨ Raum-Freunde (Etappe 2 der Freundesliste)
* Raum-Partner (Raum-Code, für Freunde ohne eigenes Home Assistant) lassen sich mit **☆** als Freund speichern, nur für mich oder gemeinsam.
* Gespeicherte Räume stehen bei den Freunden: **🔗 Verbinden** wechselt in den Raum, dann Anruf mit einem Tipp. Der aktive Raum zeigt Anwesenheit wie bisher.
* Der Raum-Code liegt im geschützten Speicher von Home Assistant, nicht mehr nur im Browser; eigene Raum-Freunde sieht nur ihr Besitzer, auf allen seinen Geräten. Änderungen erscheinen sofort auf allen Geräten.

### 🧪 Tests
* Neuer Test in echtem HA: Raum-Freund speichern, zu kurzer Code abgelehnt, gleicher Raum ersetzt, fremde Benutzer sehen eigene Raum-Freunde nicht, gemeinsame schon, Entfernen ohne Nachricht nach außen.

---

## [2.14.0] - 2026-12-02

### ✨ Freunde (Etappe 1 der Freundesliste)
* Neuer Bereich **Freunde** auf der Startseite: andere Home Assistants mit ChatAssistant speichern und mit einem Tipp anrufen (Sprache, Video, Anruf-Chat, Medien, Mitschreiben). Beliebig viele Freunde statt nur eines Remote-Partners.
* **Einladungscode** (gilt 24 Stunden, nur einmal): einer erstellt ihn, der andere gibt ihn ein. Danach hat jede Freundschaft ein eigenes, zufälliges Geheimnis.
* **Nur für mich oder gemeinsam:** Eigene Freunde sieht nur ihr Besitzer (auf allen seinen Geräten), und nur seine Geräte klingeln, ohne Echo-Ansage im ganzen Haus. Gemeinsame Kontakte sehen alle.
* Umbenennen, in die gemeinsamen Kontakte verschieben, entfernen (auf beiden Seiten). Online-Punkt, alle 5 Minuten geprüft. Ein Freund erscheint mit dem hier gespeicherten Namen.
* Der bisherige Remote-Partner aus den Optionen funktioniert unverändert weiter.

### 🔒 Sicherheit
* Cloudflare-Access-Schlüssel gehen nur noch an den konfigurierten Partner, nie an Freunde.
* Lehnt die Gegenseite ab (401), hört ChatAssistant auf, sie anzupingen, damit dort keine IP-Sperre entsteht.

### 🧪 Tests
* Neue Tests in echtem HA: Einladen, einmaliges Einlösen, falsches Geheimnis, eigener Freund klingelt nur beim Besitzer, fremde Benutzer dürfen ihn weder sehen, anrufen noch entfernen, Verschieben, Entfernen auf beiden Seiten, Einladung annehmen und anrufen.

---

## [2.13.3] - 2026-12-02

### ✨ Reiter je Messenger
* Statt eines gemeinsamen Reiters „Chats“ hat jeder Messenger seinen eigenen Reiter mit seinem Namen: **Telegram**, **WhatsApp**, **Signal**, **Matrix**. Jeder zeigt nur seine Chats und seine eigene Zahl ungelesener Nachrichten; „Neuer Chat“ startet direkt im passenden Messenger.

---

## [2.13.2] - 2026-12-02

### 🐛 Fehlerbehebung
* Das eigene Namensschild oben in der Karte und die eigene Kachel in der Konferenz zeigen jetzt auch den Benutzernamen, z. B. „iPhone (Alex)“, so wie die anderen Geräte es sehen. Bisher stand dort nur der Gerätename.

---

## [2.13.1] - 2026-12-02

### 📝 Texte
* Beispielnamen in Optionen, README und Changelog neutral formuliert.

---

## [2.13.0] - 2026-12-02

### ✨ Benutzernamen und Ansagen auf Echo-Geräten
* **Benutzername neben dem Gerätenamen**, z. B. „Windows-PC (Alex)“: in der Stationsliste, beim eingehenden Anruf, in Konferenz und Chat, in Protokollen und beim Raum-Partner. Der Name kommt vom angemeldeten Home-Assistant-Benutzer (vom Server, nicht fälschbar). Heißen Gerät und Benutzer gleich, steht er nur einmal da.
* **Ansage auf Echo-Geräten** bei Anrufen, Rundumruf, Anrufen vom Nabu-Casa-Partner und beim Start der Hauskonferenz, über Alexa Media Player.
* Neuer Optionsdialog **„📢 Ansagen auf Echo & Benutzernamen“**: Echo-Geräte auswählen, eigene Texte mit den Platzhaltern {anrufer}, {ziel} und {art}, Ruhezeit (auch über Mitternacht), Benutzernamen ein/aus.
* Wird vor der Ansage schon abgenommen oder abgelehnt, bleibt der Echo still.

### 🧪 Tests
* Neue Tests in echtem HA: Namen mit Benutzer, Ansage über gerätebezogenen und allgemeinen Alexa-Dienst, Konferenz-Ansage nur einmal, Ruhezeit, Optionsdialog.

---

## [2.12.0] - 2026-12-02

### ✨ Videos und Sprachnachrichten im Anruf-Chat
* Im Chat während eines Anrufs (Gegensprechen, Hauskonferenz, Nabu-Casa-Partner, Raum-Code) gehen jetzt neben Text und Fotos auch **Videos, Audiodateien und Sprachnachrichten**.
* Neuer **Mikrofon-Knopf** im Anruf-Chat: antippen, sprechen, nochmal antippen zum Senden (höchstens 3 Minuten).
* Die **Büroklammer** öffnet die Dateiauswahl für Fotos, Videos und Audio; bei Videoanrufen schickt der Kamera-Knopf weiterhin ein Foto vom eigenen Bild.
* Abspielen direkt in der Sprechblase, mit **Download-Link**.
* Grenzen: im eigenen Home Assistant 20 MB, zum Nabu-Casa-Partner 8 MB, im Raum 1,5 MB (der öffentliche Vermittler lässt nicht mehr durch).
* Dateien liegen unter `/config/chatassistant/call_media` und werden nach 24 Stunden gelöscht. Abruf nur mit Anmeldung und signierter Adresse.
* Im Gesprächsprotokoll steht eine Zeile wie „🎤 Sprachnachricht“ oder „🎬 Video“.
* Der Nabu-Casa-Partner braucht v2.12.0, um Medien zu empfangen.

### 🧪 Tests
* Neue Tests in echtem HA: Hochladen (Ablehnung ohne Anruf, falscher Typ, fremde Station), Weitergabe in der Konferenz, Abruf, Protokollzeile, Senden und Empfangen über den Nabu-Casa-Partner.

---

## [2.11.56] - 2026-12-02

### ✨ Mitschreiben mit externen Partnern
* **Raum-Code-Anrufe** werden jetzt gespeichert: Am Ende übergibt die Karte die Mitschrift an Home Assistant, sie erscheint unter Protokolle mit Vorschau und Download (Titel „Raum-Anruf mit …“).
* **Nabu-Casa-Partner** können dem Mitschreiben zustimmen: Anfrage, Zustimmung, Ablehnung und Beenden laufen jetzt auch zum gekoppelten Home Assistant. Beide Seiten brauchen v2.11.56.
* Wie bei der Hauskonferenz: Jede Seite kann das Mitschreiben beenden.
* Raum: Zustimmungs-Nachrichten werden nur noch vom Raum-Partner angenommen.

### 🧪 Tests
* Neuer Test in echtem HA: Raum-Protokoll speichern (auch Abweisung fremder Verbindungen), Zustimmung mit Nabu-Casa-Partner in beide Richtungen.

---

## [2.11.55] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Raum-Code-Anrufe gehen wieder.** Der öffentliche PeerJS-Server leitet seit Kurzem nur noch Nachrichten in seinem eigenen Format weiter (bis etwa 17 KB) und verwirft alles andere. Die Karte verpackt jetzt alle Raum-Signale (Anwesenheit, Anruf, Chat, Mitschrift, Auflegen) in gültige Nachrichten und teilt große Inhalte wie Bilder in Stücke. Beide Seiten brauchen v2.11.55.

### 🧪 Tests
* Gegen den echten Vermittler geprüft: zwei Raum-Clients mit Anwesenheit, Anruf, 150-KB-Bild, Auflegen; dazu ein echter WebRTC-Anruf in Chromium (ICE verbunden).

---

## [2.11.54] - 2026-12-02

### 🐛 Fehlerbehebungen
* Dienste (`chatassistant.call`, `set_dnd`, `transcribe` …) lehnen mit einer klaren Meldung ab, solange der Integrationseintrag deaktiviert oder nicht geladen ist, statt Aufträge an eine stillgelegte Instanz zu geben.

### 🧪 Tests
* Neuer Test in echtem HA: Einrichtung (nur ein Eintrag), alle Seiten des Optionsmenüs, Entitäten mit Übersetzungsschlüssel, Dienste mit ihren Fehlerfällen.

---

## [2.11.53] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Raum-Code zeigte „verbunden“, obwohl nichts ankam:** Der öffentliche Vermittler 0.peerjs.com trennt zurzeit jeden, der eine Nachricht an den Partner schickt. Die Karte erkennt das jetzt nach zwei Versuchen und zeigt „Vermittlung gestört“ (Startseite und Einstellungen) mit einem Hinweis, statt still alle 10 Sekunden neu zu verbinden. Sobald der Partner wieder erreichbar ist, verschwindet die Meldung.

### 🧪 Tests
* Echte-HA-Tests unter `tests/ha`: Mitschreiben über Websockets, Rechte, echte Sprache durch das Stream-Protokoll (Vosk), WhatsApp (WAHA) und Signal gegen nachgebaute Gateways.

---

## [2.11.52] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Protokolle doppelt in der Liste:** Beim allerersten Protokoll nach dem Update stand das gerade gespeicherte Gespräch zweimal im Reiter Protokolle.
* Ältere Protokolle heißen nicht mehr „Hauskonferenz hauskonferenz“.

### 🧹 Aufgeräumt
* Rund 4 KB nicht mehr genutzte Stile der alten Startseite entfernt; Kachel *Rundruf* mit kürzerem Text.
* Neuer Ablauftest `tests/test_transcript_flow.py`: Konferenz mit drei Stationen, früh Verlassen, Chat im Gespräch, Protokoll-Liste mit Rechten, KI-Auswertung.

---

## [2.11.51] - 2026-12-02

### 🎨 Design
* **Startseite neu im WashData-Stil:** Reiter **Start · Protokolle · Anrufe · Chats · ⚙** statt einer langen Seite voller Knöpfe. Start zeigt nur noch die Kacheln *Hauskonferenz* und *Rundruf*, das letzte Protokoll und die Stationen mit je einem runden Knopf für Sprache und Video. Raum-Code, Remote-Prüfung, Cloud-Adresse, Gerätename, Nicht stören und Mikrofon & Ton liegen jetzt im Reiter ⚙ Einstellungen.
* Während des Mitschreibens zeigt ein roter Punkt **„Mitschrift“** oben rechts allen, dass mitgeschrieben wird; ein Tipp öffnet den Verlauf.

### ✨ Neu
* **Reiter „Protokolle“:** Alle Protokolle liegen in Home Assistant (neuer Index `.storage/chatassistant.call_transcripts`, Befehl `chatassistant/transcript/list`) und sind auf jedem Gerät abrufbar, an dem man teilgenommen hat; Administratoren sehen alle und können löschen. Vorschau der ersten Sätze, Dauer, Suche. Ältere Protokolldateien werden beim ersten Start übernommen.
* **Download in drei Formaten:** Text, Markdown oder Untertitel (WebVTT mit Sprechern).

### 🐛 Fehlerbehebung
* **Protokoll ging verloren, wenn im Gespräch gechattet wurde:** Chatnachrichten kamen mit Millisekunden-Zeitstempel ins Protokoll; beim Speichern brach die Formatierung ab („year out of range“) und es entstand gar keine Datei.
* **Unsinnige KI-Zusammenfassungen:** Mit dem eingebauten Home-Assistant-Agenten entstand Text wie „Kein Bereich mit dem Namen …“. Ohne KI-Assistenten wird jetzt keine Zusammenfassung erzeugt (einmalige Warnung im Log). Der Standard-Auftrag war nur für Haustür-Besucher formuliert und passt jetzt für jedes Gespräch.
* Konferenzprotokolle heißen „Hauskonferenz“ statt „Hauskonferenz hauskonferenz“.

---

## [2.11.50] - 2026-12-02

### ✨ Neu
* **Verlauf beim Mitschreiben:** Neuer Knopf **„Verlauf“** oben im Gespräch, solange mitgeschrieben wird. Er zeigt alles bisher Mitgeschriebene aller Teilnehmer mit Uhrzeit und aktualisiert sich laufend (neuer Befehl `chatassistant/transcript/current`).
* **Protokoll beim Verlassen:** Wer eine laufende Konferenz verlässt, bekommt sofort den Teil bis dahin als Protokoll („Protokoll (Teil)“). Die anderen schreiben weiter; wenn der Letzte geht, ersetzt das vollständige Protokoll den Teil.
* **KI-Assistent fürs Protokoll:** Im Protokoll-Fenster lässt sich das Gespräch an einen installierten KI-Assistenten geben: Zusammenfassen, Aufgaben & Termine, Protokoll mit Beschlüssen, Ins Englische übersetzen oder eine eigene Frage. Mit mehreren Assistenten gibt es eine Auswahl; der eingebaute Home-Assistant-Agent wird ausgelassen, weil er keine Texte auswerten kann. Ergebnis und Protokoll lassen sich herunterladen (neuer Befehl `chatassistant/transcript/process`).

---

## [2.11.49] - 2026-12-02

### 🐛 Fehlerbehebung
* **Mitschreiben auf dem iPhone:** iOS lässt die Tonaufnahme für die Untertitel nur laufen, wenn sie direkt beim Antippen startet. Die Karte fragte vorher das Backend und verlor so den Tipp; die Aufnahme blieb angehalten. Jetzt startet sie beim Antippen von „Mitschreiben“ bzw. „Zustimmen“; ist sie trotzdem blockiert, übernimmt die Spracherkennung des Browsers.
* **Besucherfoto an Telegram:** Die Knöpfe unter dem Foto hatten ein Format, das Home Assistant ablehnt („too many values to unpack“); das Foto kam gar nicht an. Fehler beim Senden landen jetzt als Warnung im ChatAssistant-Log.

---

## [2.11.48] - 2026-12-02

### 🔒 Datenschutz
* **Mitschreiben nur mit Zustimmung:** Untertitel und Gesprächsprotokoll starten nicht mehr von selbst. Neuer Knopf **„Mitschreiben“** (CC) in Einzelgespräch, Konferenz und Raum: Er fragt die anderen, die ein Fenster mit *Zustimmen* / *Ablehnen* sehen. Jede Station schreibt nur die eigene Stimme mit, und erst nachdem ihr Nutzer zugestimmt hat. Ein erneuter Druck beendet es für alle. Bei Kumpel-Anrufen über Nabu Casa, die noch nicht antworten können, wird nichts transkribiert. Neuer Befehl `chatassistant/transcript_consent`.

---

## [2.11.47] - 2026-12-02

### 🎨 Bedienung
* **Eindeutige Gerätenamen:** Bisher hieß jedes Gerät „Wandstation“. Jetzt benennt sich jedes Gerät selbst nach seiner Art (iPhone, iPad, Windows-PC, Mac, Android-Handy, Echo Show …) und bekommt eine Nummer, wenn der Name schon vergeben ist.
* **Namen auf der Karte ändern:** Antippen des Namens oben rechts öffnet ein Eingabefeld; der Name gilt nur für dieses Gerät und wird sofort an alle Stationen verteilt (neuer Befehl `chatassistant/rename`, ohne Neuanmeldung).

---

## [2.11.46] - 2026-12-02

### 🐛 Fehlerbehebung
* **iPhone zeigt das Konferenzbild der anderen:** Auf iOS kam das Video der anderen Station an und wurde decodiert, blieb aber schwarz. Die Kachel entstand über ein `<template>`, dessen Video WebKit nicht zeichnet. Kacheln entstehen jetzt direkt im Dokument, die Videos liegen absolut in der Kachel. Die Diagnosebox erscheint nur noch bei schwarzen Kacheln.

---

## [2.11.45] - 2026-12-02

### 🔍 Diagnose
* **Empfangsdaten direkt in der Kachel:** Jede Konferenz-Kachel zeigt nach 7 Sekunden, was ankommt (Verbindung, Spuren, empfangene Bytes und Bilder, Codec, Bildgröße) und aktualisiert das dreimal. Das funktioniert auch für Benutzer ohne Admin-Rechte, die nicht ins HA-Protokoll schreiben dürfen.

---

## [2.11.44] - 2026-12-02

### 🐛 Fehlerbehebung
* **Eigenes Bild in der Konferenz als volle Kachel:** Das eigene Bild klebte als kleines Vorschaubild oben rechts in seiner Kachel (Stil aus dem Einzelgespräch). Die Knopfleiste verdeckt die untere Kachel nicht mehr.
* **Diagnose für schwarze Kacheln:** Bleibt das Bild einer Station schwarz, steht das in der Kachel, und die Karte schreibt Verbindungs- und Empfangsdaten ins HA-Protokoll.

---

## [2.11.43] - 2026-12-02

### 🐛 Fehlerbehebung
* **iPhone zeigt das Bild der Gegenseite:** Auf iOS (Safari und Companion-App) blieb das Video der anderen Station schwarz, weil iOS Videos mit Ton nicht von selbst startet; zu sehen war nur das eigene Bild. Das Video startet jetzt stumm, ein Knopf „Tippen für Ton“ schaltet den Ton zu. Spuren ohne Stream-Kennung werden nicht mehr verworfen.

---

## [2.11.42] - 2026-12-02

### 🎨 Bedienung
* **Fotos im Gesprächs-Chat vergrößern:** Antippen (oder Enter) öffnet das Foto groß. Nach einem Foto scrollt der Chat jetzt ganz nach unten, auch wenn das Bild erst später geladen ist. Screenreader lesen neue Chat-Nachrichten vor.

---

## [2.11.41] - 2026-12-02

### 🎨 Bedienung
* **Neue Chat-Nachrichten im Gespräch sichtbar:** Schickte die Gegenseite während eines Gesprächs eine Nachricht oder ein Foto, während der Chat zu war, bekam man davon nichts mit. Jetzt zeigt der Chat-Knopf einen roten Zähler (bis „9+“), den Screenreader als „2 neue Nachrichten“ vorlesen; beim Öffnen verschwindet er.
* Wurde die Gesprächsansicht doch einmal neu aufgebaut, bleibt ein offener Chat jetzt offen (vorher brauchte der Knopf danach zwei Klicks).

---

## [2.11.40] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Kurzer Verbindungsaussetzer klappte den Gesprächs-Chat zu:** Verband sich die Karte während eines Gesprächs neu mit Home Assistant oder mit dem Raum (WLAN-Wechsel, kurzer Aussetzer), baute sie die Gesprächsansicht neu auf. Das Gespräch selbst lief weiter, aber Chat und Entwurf waren weg. Jetzt bleibt die Ansicht stehen.

---

## [2.11.39] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Hauskonferenz: Chat klappte bei jedem Kommen und Gehen zu:** Trat jemand der Konferenz bei oder verließ sie, baute die Karte die ganze Ansicht neu auf (pro Teilnehmer sogar mehrmals, für Ton und Bild einzeln) – der Chat schloss sich, Entwürfe gingen verloren und alle Videos liefen neu an. Jetzt werden nur die betroffenen Kacheln ergänzt oder entfernt, Zähler und Raster passen sich an.

---

## [2.11.38] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Schnappschuss im Gespräch klappte den Chat zu:** Ein Schnappschuss während des Gesprächs – oder eine KI-Zusammenfassung des vorigen Gesprächs, die erst jetzt fertig wurde – baute ebenfalls die ganze Gesprächsansicht neu auf. Beides wird jetzt still im Verlauf gespeichert und nach dem Auflegen angezeigt.

---

## [2.11.37] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Chat im Gespräch klappte von selbst zu:** Ging während eines Gesprächs irgendeine andere Station online oder offline, baute die Karte die ganze Gesprächsansicht neu auf – der Chat schloss sich, halb getippter Text war weg und die Videobilder mussten neu anlaufen. Die Stationsliste wird während eines Gesprächs jetzt nur still aktualisiert und nach dem Auflegen gezeichnet.

---

## [2.11.36] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Stumm-Knopf zeigte „Mikrofon an“, obwohl stumm:** Änderte sich während eines Gesprächs die Stationsliste (z. B. eine andere Station ging online), baute die Karte die Gesprächsansicht neu auf, und Stumm- und Kamera-Knopf sprangen optisch auf „an“ – das Mikrofon blieb aber stumm. Beide Knöpfe werden jetzt immer aus dem tatsächlichen Zustand gezeichnet.

### 🎨 Bedienung
* Stumm- und Kamera-Knopf sagen Screenreadern, ob sie gedrückt sind („Mikrofon ist stumm – einschalten“).

---

## [2.11.35] - 2026-12-02

### 🎨 Bedienung
* **Eingehender Anruf für Tastatur und Screenreader:** Das Klingelfenster ist jetzt als Warnungsdialog ausgezeichnet, sodass Screenreader „Eingehender Sprachanruf – von Flur“ sofort vorlesen. Der Fokus springt auf „Annehmen“ (Enter nimmt ab) – außer du tippst gerade woanders im Dashboard.

---

## [2.11.34] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Raum-Anruf an jemanden, der schon weg ist:** Verließ der Kumpel den Raum, während es noch klingelte (Tab geschlossen, Raum verlassen), klingelte es trotzdem bis zum Zeitlimit weiter. Jetzt endet der Anruf sofort mit „Kumpel ist nicht mehr im Raum.“ Laufende Gespräche bleiben davon unberührt.

---

## [2.11.33] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Raum-Code-Anruf klingelte endlos:** Nahm der Kumpel nicht ab (Tablet aus, Tab im Hintergrund), klingelte es bei beiden Seiten ohne Ende – anders als bei Anrufen im Haus gibt es hier keinen Home-Assistant-Zeitgeber. Jetzt hört es wie im Haus nach 45 Sekunden auf: Der Anrufer sieht „Niemand hat abgenommen.“ und „Nicht erreicht“ im Verlauf, beim Kumpel steht „Verpasst“.

---

## [2.11.32] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Gespräch hing nach Verbindungsabbruch:** Brach bei einem Einzelgespräch die Audio-/Videoverbindung dauerhaft ab (Tablet abgestürzt, WLAN weg, Router gewechselt), blieb die Gesprächsansicht mit stehendem Bild offen – bei Raum-Code-Gesprächen sogar für immer, weil dort kein Server mitbekommt, dass die Gegenseite weg ist. Jetzt beendet die Karte das Gespräch nach der Schonfrist für kurze WLAN-Aussetzer (gut 15 s) und meldet „Verbindung zu … abgebrochen.“

---

## [2.11.31] - 2026-12-02

### 🎨 Bedienung
* **Hinweis, wenn die Gegenseite auflegt:** Bisher verschwand das Gespräch einfach. Jetzt sagt die Karte „Flur hat aufgelegt.“, „Verbindung zu Flur verloren.“ (Tablet abgestürzt oder offline) oder „Verpasster Anruf von Flur.“, wenn der Anrufer aufgibt, bevor du abnimmst.

### 🐛 Fehlerbehebungen
* Beendet die Gegenseite das Gespräch, schickt die Karte kein überflüssiges zweites „Auflegen“ mehr an Home Assistant bzw. über den Raum zurück.

---

## [2.11.30] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Verlauf auf dem Handy:** Hatte ein Eintrag ein Gesprächsprotokoll, drückte der Knopf „Protokoll“ den Namen auf einen Buchstaben zusammen, und Uhrzeit und Status überlappten sich. Name und Zeit behalten jetzt ihren Platz; Status und Knöpfe rutschen bei Bedarf in eine eigene Zeile.
* **Reiter in einer Zeile:** In schmalen Karten brach „Stationen (2)“ auf zwei Zeilen um. Unter 400 px Kartenbreite verzichten die Reiter auf ihre Symbole und bleiben einzeilig.

---

## [2.11.29] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Stationsliste auf dem Handy:** Auf schmalen Bildschirmen (z. B. 360 px) wurden der Video-Knopf einer Station und der Knopf „Starten/Beitreten“ der Hauskonferenz am Rand abgeschnitten. In schmalen Karten stehen die Anrufknöpfe jetzt in einer eigenen Zeile über die volle Breite.

---

## [2.11.28] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Kopfzeile auf dem Handy:** In schmalen Karten stand „Nicht stören aus“ auf drei Zeilen, und der Stationsname wurde am Rand abgeschnitten. Die Kopfzeile bricht jetzt sauber um; unter 400 px Kartenbreite zeigt der Knopf nur die Glocke (Vorlesetext bleibt „Nicht stören an/aus“).
* **Stationsname einheitlich:** Nach dem Umschalten von „Nicht stören“ wechselte das Ortssymbol vor dem Stationsnamen zu einem 📍-Emoji. Jetzt bleibt es das gleiche Symbol.

---

## [2.11.27] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Chat im Gespräch auf schmalen Bildschirmen:** Der Senden-Knopf ragte auf dem Handy aus dem Chatfeld und war nur halb zu sehen. Das Feld passt sich jetzt der Breite an.
* **Enter mitten im Wortvorschlag:** Auf Handytastaturen mit Wortvorschlägen schickte Enter die Nachricht schon ab, bevor das Wort fertig übernommen war. Jetzt wartet die Karte, bis die Eingabe abgeschlossen ist – auch in den Dialogen.

### 🎨 Bedienung
* Größere Knöpfe im Anruf-Chat (Schließen, Foto, Senden: 40 × 40 px), sichtbarer Fokus im Eingabefeld, Tastatur zeigt „Senden“.
* Auf dem iPhone zoomt die Seite beim Tippen in Chat- und Messenger-Feldern nicht mehr hinein.
* Leerer Chat zeigt einen kurzen Hinweis statt einer leeren Fläche.

---

## [2.11.26] - 2026-12-02

### 🐛 Fehlerbehebungen
* **KI-Zusammenfassung am richtigen Eintrag:** Endete kurz nach einem Anruf mit dem Flur eine Hauskonferenz, an der der Flur teilnahm, konnte die Zusammenfassung des Anrufs am Konferenzeintrag landen – und umgekehrt. Home Assistant kennzeichnet jetzt auch Zusammenfassungen von Konferenzen, und die Karte ordnet sie nur passenden Einträgen zu.

---

## [2.11.25] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Protokoll der Hauskonferenz am richtigen Eintrag:** Nach einer Hauskonferenz hängte die Karte das Gesprächsprotokoll an den neuesten Verlaufseintrag ohne Protokoll – das konnte ein früheres Gespräch mit einem der Teilnehmer sein. Jetzt erscheint jede Konferenz als eigener Eintrag („Hauskonferenz: Büro, Flur“, mit Dauer und Gruppensymbol), und Home Assistant kennzeichnet Konferenzprotokolle, damit sie genau dort landen.

---

## [2.11.24] - 2026-12-02

### 🎨 Bedienung
* **Freundlichere Texte beim Anrufen:** Statt „Rufe an: Flur... – Warte auf Bestätigung des Gesprächspartners...“ steht dort „Anruf an Flur … – Es klingelt – warte, bis jemand abnimmt.“ Die Chatfelder im Gespräch heißen kurz „Nachricht …“.

---

## [2.11.23] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Dauer angenommener Anrufe:** Auf dem Tablet, das einen Anruf angenommen hat, stand im Verlauf nie eine Gesprächsdauer, weil die Startzeit nur beim Anrufer gemessen wurde. Jetzt zeigen beide Seiten, wie lange gesprochen wurde – auch im Schnappschuss-Dialog im neuen Format („3:05 Min.“).

---

## [2.11.22] - 2026-12-02

### 🎨 Design
* **Wer spricht, wie lange:** Im laufenden Gespräch steht oben rechts der Name des Gegenübers mit einer mitlaufenden Uhr. Bei Sprachanrufen zeigt die Fläche statt Schwarz einen großen Avatar mit Initialen.

---

## [2.11.21] - 2026-12-02

### 🎨 Bedienung
* **Raum-Code-Dialog verständlicher:** Statt „Eigene Peer-Rolle: 1 (Eine Station muss 1, die andere 2 sein)“ steht dort „Du: Seite 1 · Kumpel: Seite 2“. Einladungstext, Hinweise und Raumanzeige sprechen ebenfalls von „Seite“. Beide Eingabefelder sind gleich hoch.
* **README:** Die Anleitung für Raum-Codes nennt die Knöpfe so, wie sie in der Karte heißen.

---

## [2.11.20] - 2026-12-02

### 🎨 Design
* **Häkchen in Theme-Farbe:** Kontrollkästchen und Regler in der Karte (z. B. „Mikrofon & Ton einstellen“) nehmen die Hauptfarbe des Home-Assistant-Themes an statt des Browser-Blaus.

---

## [2.11.19] - 2026-12-02

### 🎨 Bedienung
* **Verlauf leichter lesbar:** Anrufe von heute und gestern stehen als „Heute“ und „Gestern“ in der Liste, Anrufe der letzten Woche mit Wochentag. Die Dauer heißt jetzt „42 s“ oder „3:05 Min.“ statt „185s“.

---

## [2.11.18] - 2026-12-02

### 🎨 Design
* **Klarerer Stationsstatus:** Der Punkt vor einer Station ist bei laufendem Gespräch jetzt gelb statt rot – Rot bleibt „Bitte nicht stören“. Statt pauschal „Im Gespräch“ zeigt die Liste „Klingelt gerade“ und „In der Hauskonferenz“.
* **„Mikrofon & Ton testen“** ist sauber ausgerichtet und hat eine ausreichend große Tippfläche.

---

## [2.11.17] - 2026-12-02

### 🔒 Sicherheit
* **Live-Untertitel nur beim Gesprächspartner:** Wie die Chatnachrichten in 2.11.16 konnte jede Station Untertitel an jedes Tablet schicken, die dort als Worte des Gesprächspartners erschienen. Jetzt gehen sie nur an die andere Seite des Gesprächs.

---

## [2.11.16] - 2026-12-02

### 🔒 Sicherheit
* **Keine fremden Nachrichten im Gespräch:** Jede Station konnte Chatnachrichten an jedes Tablet schicken, und das Tablet zeigte sie unter dem Namen seines aktuellen Gesprächspartners. Eine dritte Station hätte so Nachrichten „von der Küche“ in ein laufendes Gespräch einschleusen können. Jetzt stellt Home Assistant Chatnachrichten nur zwischen den beiden Seiten eines Gesprächs zu, beim Rundruf an die Station, die angenommen hat. Hauskonferenzen sind unverändert.

---

## [2.11.15] - 2026-12-02

### 🐛 Fehlerbehebung
* **Fotos im Gesprächs-Chat kamen nicht an:** Ein Bild aus der Dateiauswahl ging unverändert raus. Handyfotos (mehrere MB, oft HEIC) und GIFs zeigte die Gegenseite nie an, ohne Hinweis. Jetzt wird das Bild vorher auf ein JPEG mit höchstens 1280 px verkleinert (meist unter 300 KB). Ein Format, das der Browser nicht lesen kann, meldet die Karte.

### 🔒 Sicherheit
* Chatnachrichten zwischen Stationen haben dieselben Grenzen wie die des Partners: Text bis 4000 Zeichen, Bilder nur als JPEG, PNG oder WebP in vernünftiger Größe.
* Besucherfotos werden nur gespeichert, wenn es wirklich JPEG-Daten sind, und mit `nosniff` ausgeliefert.

---

## [2.11.14] - 2026-12-02

### 🐛 Fehlerbehebung
* **Wandtablet blieb nach einem Neustart offline:** Verband sich die Karte, während Home Assistant noch startete, schlug die Anmeldung der Station fehl, und es gab keinen zweiten Versuch. Die Station war bis zum Neuladen der Seite nicht erreichbar. Jetzt versucht sie es erneut, mit wachsender Pause bis zu einer Minute.
* Dasselbe galt für den Reiter „Chats“: Er erscheint jetzt auch dann, wenn der erste Abruf zu früh kam.

---

## [2.11.13] - 2026-12-02

### 🐛 Fehlerbehebung
* **Anrufverlauf ging verloren:** Endete ein Gespräch, bevor das Besucherfoto auf dem Server lag, landete das Foto zusätzlich als Kopie im Browser-Speicher, und diese Kopie wurde nie wieder entfernt. Nach einigen Dutzend Anrufen war der Speicher voll (etwa 5 MB), und neue Anrufe fehlten nach dem Neuladen ohne jeden Hinweis.
  * Die Kopie fällt jetzt weg, sobald der Server das Foto hat.
  * Ist der Speicher trotzdem voll, entfernt die Karte zuerst die ältesten Foto-Kopien, damit der Verlauf erhalten bleibt.

---

## [2.11.12] - 2026-12-02

### 🔒 Datenschutz
* **Kein Gesprächstext mehr in der Datenbank:** Das Ereignis `chatassistant_ai_summary_ready` enthielt das komplette Transkript, und der Recorder speichert Ereignisse dauerhaft. Das Ereignis bringt jetzt nur noch `summary`, `caller` und `timestamp`. Das Transkript steht weiter im Attribut `transcript` des Zusammenfassungs-Sensors, das nicht gespeichert wird.
  * **Umstellung:** Automationen, die `trigger.event.data.transcript` gelesen haben, nehmen stattdessen `state_attr('sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung', 'transcript')`.
* Sehr lange Gespräche gehen gekürzt an das Sprachmodell (Anfang und Ende, höchstens 20.000 Zeichen).

### 📖 Doku
* Die README nennt die echten Entitäts-IDs (z. B. `sensor.chatassistant_hub_letzte_ki_gesprachszusammenfassung`, auf Englisch `…_hub_last_ai_call_summary`) und keine erfundenen Attribute mehr.

---

## [2.11.11] - 2026-12-02

### 🎨 Helles Design
* **Schließen-Knopf sichtbar:** In den Dialogen „Freunde per Raum-Code“, „Mikrofon & Ton einstellen“ und beim Besucherfoto war das X weiß auf weißem Grund und damit unsichtbar. Jetzt passt es sich dem Design an, hat eine größere Tippfläche und eine Beschriftung für Screenreader.
* Echoprobe, Rollen-Zeile und Nabu-Casa-Adresse nutzen die Flächenfarbe des Designs statt fest dunkler Kästen; die Download-Schaltfläche beim Besucherfoto ist im hellen Design lesbar.
* Der Status der Echoprobe kommt ohne Emojis aus, und unter dem Knopf bleibt kein leerer Platz mehr.
* „Senden“ und „Chat schließen“ im Gesprächs-Chat sind für Screenreader beschriftet.

---

## [2.11.10] - 2026-12-02

### 🌍 Bedienung
* **Dienste übersetzt:** Namen und Beschreibungen der fünf Aktionen (Anruf starten, Bitte nicht stören, Nachricht in den Gesprächs-Chat, KI-Zusammenfassung, Abschreiben) kommen jetzt aus den Übersetzungen. Wer Home Assistant auf Englisch nutzt, sieht sie nicht mehr auf Deutsch.
* **Zu lange Nachrichten:** Die Karte meldet „Die Nachricht ist zu lang: 4200 von höchstens 4096 Zeichen“, statt eine technische Fehlermeldung zu zeigen; der Text bleibt im Feld stehen. Eine Bildunterschrift über 1024 Zeichen wurde bisher ohne Hinweis abgeschnitten, jetzt kommt vorher die Meldung.

---

## [2.11.9] - 2026-12-02

### 🎨 Design & Bedienung
* **Einheitliche Symbole:** Sprachnachrichten, Videos und Dateien im Messenger, der Raumstatus und die Hauskonferenz-Zeile nutzen jetzt MDI-Symbole statt Emojis (🎤 ✅ ⏳ 🟢 ⬇).
* **„Verbindung prüfen“** zeigt das Ergebnis als Hinweis. Der Knopf behält Symbol und Text; vorher wurde er überschrieben, und ein Partnername mit „&“ erschien als „&amp;amp;“.
* „1 Station im Gespräch“ statt „1 Station(en)“.

---

## [2.11.8] - 2026-12-02

### 🔒 Datenschutz
* **KI-Zusammenfassung nur bei den Beteiligten.** Die Zusammenfassung eines Gesprächs ging bisher an jedes Tablet im Haus. Unbeteiligte Stationen hängten sie an ihren eigenen letzten Anruf und überschrieben dabei sogar eine vorhandene Zusammenfassung. Jetzt bekommen sie nur die Stationen des Gesprächs, jeweils mit dem Namen des Gegenübers.
* Die Karte ordnet eine Zusammenfassung nur einem Anruf der letzten 15 Minuten ohne eigene Zusammenfassung zu, nie einem älteren.

---

## [2.11.7] - 2026-12-02

### 🔒 Sicherheit
* **Sichere Raum-Codes.** „Neu“ erzeugt jetzt einen zufälligen 12-stelligen Code aus der Krypto-Quelle des Browsers (z. B. `ca-k7mq-2xpt-9hvd`) statt 6 Zeichen aus `Math.random`. Bei selbst gewählten kurzen Codes kommt ein Hinweis, dass Fremde sie erraten könnten.
* **Nur der Raumpartner darf klingeln.** Der Raum-Client nahm Anruf-, Auflegen- und Chat-Signale von jeder Gegenstelle am Relay an; jetzt nur noch vom Partner des Raums.

### 🐛 Fehlerbehebungen
* „Einladung kopieren“ und „Adresse kopieren“ funktionieren auch ohne HTTPS: Statt still zu scheitern, zeigt die Karte den Text zum Markieren an. Die Knöpfe behalten ihre Symbole.

---

## [2.11.6] - 2026-12-02

### 🎨 Bedienung
* **Klare Worte statt Fachjargon:** „Freunde per Raum-Code“ statt „Anonymer Raum-Code & Magic Invite“, „Im ganzen Haus“ statt „WebRTC Mesh“, „Mikrofon & Ton testen“ statt „Audio-DSP & Mikrofon-Test“.
* Die kleinen Hinweis-Pillen („Keine URL nötig“, Raum-Code) waren ungestaltet und erschienen als großer Fließtext. Jetzt sind sie einheitlich gestaltet, hell wie dunkel.
* Die Trennlinie über den Schnellantworten ist auch im hellen Theme sichtbar.

---

## [2.11.5] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Reiter „Chats“ bleibt nicht mehr leer, wenn ein Messenger hakt.** Ein unerwarteter Fehler in einem Modul (z. B. Telegram ohne Netz) versteckte bisher auch WhatsApp und Signal. Jetzt erscheinen die anderen Chats, und die Fehlerzeile nennt den Messenger mit Namen.
* **Dienst `chatassistant.call` sagt, warum er nicht wählt:** „Station … telefoniert gerade.“ oder „Eine Station kann sich nicht selbst anrufen.“ statt still nichts zu tun.

---

## [2.11.4] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Anruf vom Partner klingelt nicht mehr endlos.** Ging das Auflegen des Partner-Home-Assistant unterwegs verloren, klingelten die eigenen Stationen ohne Ende und waren für andere Anrufe besetzt. Nach einer Minute hört es jetzt auf, und der Partner erfährt „niemand hat abgenommen“.
* **Verständliche Hinweise statt Codes:** „Niemand hat abgenommen.“, „Besetzt – die Station telefoniert gerade.“ oder „Alle Stationen haben abgelehnt.“ statt „Anruf abgelehnt (no_answer)“. Ein Anruf ohne Antwort steht im Verlauf als „Nicht erreicht“.

---

## [2.11.3] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Protokoll nur aus dem Gespräch.** Chat- oder Untertitelzeilen außerhalb eines Gesprächs wurden gesammelt und tauchten später im Protokoll des nächsten Gesprächs auf. Ein Rundruf, den niemand annimmt, verwirft seine Zeilen jetzt.
* **Reservierte Stationsnamen gesperrt.** Eine Station konnte sich mit der ID „all“ oder der des Partner-Home-Assistant anmelden und damit Rundruf oder Partnerverbindung stören. Stations-ID, Name und Konferenzname sind jetzt in der Länge begrenzt.
* Eine Station kann sich nicht mehr selbst anrufen; sie blieb sonst bis zum Zeitlimit „besetzt“.
* Nachrichten, die Automationen per Event an die Karten schicken, werden auf reinen Text begrenzt.

---

## [2.11.2] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Verlauf: „Nicht erreicht“ statt „Verpasst“.** Rief man selbst an und niemand nahm ab, stand bei einem selbst „Verpasst“, als hätte man einen Anruf verpasst.
* **Rundruf:** Im Verlauf steht jetzt die Station, die abgenommen hat, statt „Alle Stationen (Rundumruf)“. Das Backend ordnet Untertitel an „alle“ nach dem Abnehmen dem richtigen Gespräch zu, damit nichts im Protokoll fehlt.
* Gespeicherte Protokolle löschen dürfen nur Admins.

---

## [2.11.1] - 2026-12-02

### 🐛 Fehlerbehebungen
* **Chat vom Partner-Home-Assistant wird geprüft.** Text und Bild wurden ungeprüft an alle Stationen weitergereicht. Jetzt nur noch Text bis 2000 Zeichen und Bilder (JPEG/PNG/WebP) bis 3 MB. Die Chatzeilen des Partners stehen jetzt auch im Gesprächsprotokoll, wie die eigenen.
* **„Verlauf leeren“ fragt nach.** Ein Fehltipp löschte bisher den ganzen Anrufverlauf samt Schnappschüssen und Zusammenfassungen.
* **Einheitliche Hinweise auch im Messenger:** gleiche Gestaltung wie im Rest der Karte, mit Schließen-Knopf, über dem Eingabefeld.
* Ein eigener Kartentitel mit Sonderzeichen wird korrekt angezeigt.

---

## [2.11.0] - 2026-12-02

### 📝 Gesprächsprotokolle
* **Was im Gespräch gesagt wurde, bleibt erhalten.** Läuft die Transkription, speichert Home Assistant am Ende jedes Anrufs und jeder Hauskonferenz ein Protokoll mit Uhrzeit und Sprecher als Textdatei in `/config/chatassistant/transcripts` (die neuesten 200). Bisher wurde der Text nach der KI-Zusammenfassung verworfen.
* **Im Anrufverlauf** hat das Gespräch einen Knopf „Protokoll“: Er zeigt den Text und lädt ihn als `.txt` herunter. Das Protokoll ist für alle Stationen des Gesprächs abrufbar, auch ohne KI-Zusammenfassung.
* Neue Option unter Transkription: **Gesprächsprotokolle speichern** (an). Aus: der Text dient nur der KI-Zusammenfassung.
* Für Automationen: Ereignis `chatassistant_call_event` mit `action: transcript_saved`.

### 🐛 Fehlerbehebungen
* **Hauskonferenz: Untertitel und Chat gingen verloren.** Sie wurden gesammelt, aber nie abgeholt: Sie blieben bis zum Neustart im Speicher und kamen in keine Zusammenfassung. Jetzt landen sie im Protokoll und in der Zusammenfassung, sobald die Konferenz endet.
* Der Text der KI-Zusammenfassung im Verlauf war im hellen Theme kaum lesbar (weiß auf hell).
* Letzte Emojis im Anrufverlauf durch Icons ersetzt.

---

## [2.10.0] - 2026-12-02

### 🎨 Einheitliches Design
* **Moderne Icons statt Emojis.** Alle Knöpfe und Hinweise nutzen jetzt die Material Design Icons von Home Assistant (wie im restlichen Dashboard) statt Emojis, die auf jedem Gerät anders aussehen.
* **Einheitliche Knöpfe:** gleiche Form (abgerundet), mindestens 40 px hoch für Touch, sichtbarer Fokusrahmen bei Tastaturbedienung, Hover- und Deaktiviert-Zustand.
* **Passt zu hellen und dunklen Themes.** Flächen, Rahmen, Eingabefelder und Dialoge leiten ihre Farben aus dem Home-Assistant-Theme ab statt aus festen Weißtönen. Erfolg-, Fehler- und Warnfarben folgen `--success-color`, `--error-color` und `--warning-color`. Die Anrufansicht über dem Video bleibt bewusst dunkel.
* Feste Abstufungen für Rundungen und Schriftgrößen statt Dutzender Einzelwerte.

### 🐛 Fehlerbehebungen
* **Anonymer Raum: Partner wurde nie als offline erkannt.** Ging der Partner, blieb „Partner online“ stehen. Jetzt prüfen beide Seiten alle 15 Sekunden, ob der andere noch da ist, und wer den Raum verlässt, meldet sich sofort ab.
* Der Sensor „Letzte Anrufzusammenfassung“ hatte ein Icon, das es nicht gibt, und zeigte keins. Die Aktionen (Anrufen, Nicht stören, Rundruf, Zusammenfassung, Transkription) haben jetzt eigene Icons.
* Ist die eigene Rolle im Raum schon belegt (zweiter Tab oder zweites Gerät), erscheint ein Hinweis statt endloser stiller Verbindungsversuche.

### ✨ Bedienung
* **Keine Browser-Pop-ups mehr.** Meldungen erscheinen als Hinweis am unteren Rand, der von selbst verschwindet; Rückfragen (Schnappschuss löschen, Raum verlassen) und „Neuer Chat“ als eigener Dialog mit Auswahlliste und Eingabefeld. Pop-ups blockierten die ganze Seite und funktionierten in Kiosk-Browsern und der Companion-App teils gar nicht.
* „DND An/Aus“ heißt jetzt „Nicht stören an/aus“; Knöpfe nur mit Icon haben eine Beschriftung für Screenreader.

---

## [2.9.4] - 2026-12-01

### 🐛 Fehlerbehebungen
* **v2.9.3 ließ sich nicht laden – bitte direkt auf 2.9.4 aktualisieren.** In v2.9.3 waren versehentlich unfertige Änderungen an der Gesprächsprotokollierung enthalten: Die Integration startete nicht (fehlende Konstanten), und ein Rundruf an alle Stationen brach ab. 2.9.4 baut auf 2.9.2 auf und enthält nur die geprüften Korrekturen aus 2.9.3.
* **Chat während eines Gesprächs und in der Hauskonferenz kam nie bei den anderen an.** Die Karte schickt das ungenutzte Feld (Bild bei Text, Text bei Foto) leer mit, und Home Assistant hat solche Nachrichten abgelehnt. Man sah nur die eigenen Nachrichten. Jetzt kommen Text, Fotos und Schnellantworten an.
* Wird eine Chatnachricht trotzdem abgelehnt, steht darunter „Nicht zugestellt“, statt so zu tun, als wäre sie angekommen.

---

## [2.9.3] - 2026-12-01

### 🐛 Fehlerbehebungen
* **Gespräche zwischen zwei Home-Assistant-Instanzen klingeln nur noch an freien Stationen.** Bisher klingelte ein Anruf vom Partner auch an Stationen, die gerade telefonierten oder im Ruhemodus waren. Legte der Partner vor dem Abheben auf, klingelten die Stationen weiter. Jetzt merkt sich jede klingelnde Station den Anrufer: Auflegen, Ablehnen oder Abheben an einer anderen Station beendet das Klingeln überall. Ist keine Station frei, hört der Anrufer sofort „besetzt“.
* Lehnt eine Station einen Partner-Anruf ab, klingelt es an den anderen weiter, statt dass der ganze Anruf abgebrochen wird.
* **Späte Klicks stören kein laufendes Gespräch mehr.** Ein verspätetes „Ablehnen“ nach einem Rundruf, ein „Annehmen“ nach dem Auflegen oder ein altes „Auflegen“ konnten ein anderes Gespräch beenden oder einen toten Anruf annehmen. Home Assistant prüft das jetzt.
* **Hauskonferenz mit drei oder mehr Stationen:** Bei der ersten Station fehlte manchmal das Bild einer Teilnehmerin, weil der Videostrom überschrieben wurde. Kurze WLAN-Aussetzer werfen niemanden mehr sofort aus der Konferenz, und ein erneuter Beitritt entfernt nicht mehr die neue Verbindung.
* Hebt eine andere Station einen Rundruf ab, räumt die Karte Audio, Transkription und Verbindung vollständig auf. Scheitert der Verbindungsaufbau beim Abheben, legt die Karte sauber auf, statt im Anruf hängen zu bleiben.

---

## [2.9.2] - 2026-12-01

### 🐛 Fehlerbehebungen
* **Ohne Mikrofon oder Kamera nur zuhören statt Fehlermeldung.** Wurde Home Assistant ohne HTTPS geöffnet (z. B. `http://192.168.x.x:8123`), gibt der Browser Mikrofon und Kamera nicht frei, und der Beitritt zur Hauskonferenz brach mit „navigator.mediaDevices is undefined“ ab. Jetzt tritt die Station trotzdem bei, zeigt Ton und Bild der anderen und erklärt in einem Hinweis, warum sie nicht senden kann und was hilft (HTTPS oder Companion-App). Dasselbe gilt für blockierte Berechtigungen und fehlende Mikrofone.
* Fehlt nur die Kamera oder ist sie belegt, geht das Gespräch mit Ton weiter.
* Die Stationsliste warnt vorab, wenn die Seite ohne HTTPS geöffnet ist; der Mikrofontest meldet den Grund verständlich.

---

## [2.9.1] - 2026-12-01

### 🐛 Fehlerbehebungen
* **Gespräch oder Hauskonferenz blieb offen, wenn man die Ansicht verließ.** Die Karte hat beim Verlassen nicht aufgelegt und sich nicht abgemeldet. Die Gegenstelle blieb deshalb „Im Gespräch“ mit gesperrten Knöpfen, und die Konferenz zeigte weiter Teilnehmer. Jetzt legt die Karte beim Verlassen auf bzw. verlässt die Konferenz, und die Station meldet sich ab.
* Wird eine Station neu geladen, ohne sich zu verabschieden (Absturz, Neuladen der Seite), räumt Home Assistant beim erneuten Anmelden das alte Gespräch bzw. die Konferenz auf.

---

## [2.9.0] - 2026-12-01

### 🎙️ Transkription über Home Assistant
* **Live-Untertitel im Anruf über die Spracherkennung von Home Assistant** (z. B. Home Assistant Cloud, Whisper oder jede andere STT-Integration) statt nur über die Spracherkennung des Browsers. Damit funktionieren Untertitel jetzt auch in Firefox, in der Companion-App, auf Wandtablets und ohne Google-Server.
* Die Karte erkennt selbst, wann jemand spricht (adaptive Sprachpausenerkennung mit Rauschanpassung), schickt jeden Satz als 16-kHz-Audio über die bestehende Home-Assistant-Verbindung und zeigt eine graue Live-Zeile, bis der Text da ist. Die Sätze erscheinen immer in der gesprochenen Reihenfolge.
* Stummgeschaltet wird nichts übertragen. Ein Satz, der beim Stummschalten noch lief, wird bis dahin abgeschrieben.
* Fällt die Spracherkennung von Home Assistant aus (keine Engine, wiederholte Fehler), wechselt die Karte automatisch auf den Browser. Ein kleiner Status-Chip zeigt, was gerade transkribiert und ob es Probleme gibt.
* **Sprachnachrichten in Telegram, WhatsApp, Signal und Matrix werden abgeschrieben:** Der Text erscheint unter der Nachricht. Eingehende Sprachnachrichten werden automatisch abgeschrieben (abschaltbar), für alles andere gibt es den Knopf *📝 Text*. Lange Nachrichten werden an Sprechpausen in Stücke geteilt, sodass auch mehrminütige Aufnahmen vollständig ankommen. Die Texte werden zwischengespeichert und nur einmal erzeugt.
* Neuer Optionsschritt **Transkription**: Untertitel-Modus (automatisch / Home Assistant / Browser / aus), Spracherkennung, Sprache und automatisches Abschreiben. Ohne Angabe nimmt ChatAssistant die Spracherkennung und Sprache der Assist-Pipeline.
* Karten-Option `transcription: auto | ha | browser | off`.
* Neuer Dienst **`chatassistant.transcribe`** (mit Antwort): schreibt eine Audiodatei oder eine Sprachnachricht aus einem Chat ab, z. B. für Automationen.

### 🐛 Fehlerbehebungen
* Untertitel: Zwischenergebnisse überschreiben jetzt die laufende Zeile, statt den Verlauf zu füllen. Höchstens vier Zeilen, alte verschwinden nach 15 Sekunden.
* Untertitel: Die Browser-Erkennung startete nach Fehlern in einer Endlosschleife neu und lief beim Stummschalten weiter. Jetzt mit Pause zwischen Neustarts, sauberem Stopp beim Stummschalten und klarer Meldung, wenn das Mikrofon verweigert wird.
* Untertitel im Remote-Raum: Zwischenergebnisse werden nicht mehr an den Server geschickt, nur fertige Sätze. Sie landen jetzt auch in der KI-Zusammenfassung.
* Untertitel-Texte sind auf 1000 Zeichen begrenzt und werden escaped.
* Konferenz: Untertitel zeigen den Namen der Station statt ihrer ID.

---

## [2.8.1] - 2026-12-01

### 🔧 Karte kommt mit der Integration
* Die Integration liefert ihre Karte jetzt selbst aus `custom_components/chatassistant/cards/` aus und lädt sie auf jeder Seite. Installationen über den Marketplace brauchen keine Dashboard-Ressource und keine Dateien in `www/` mehr, und Updates bringen die passende Karte automatisch mit.
* Auch das Kopf-Icon kommt jetzt von der Integration.
* README: Installation über den Marketplace mit richtiger Repository-URL und Knopf *Im Marketplace öffnen*; manuelle Installation aus dem Release-ZIP; Hinweis für das Update von einer manuell eingebundenen Karte.

---

## [2.8.0] - 2026-11-30

### ✨ Neu: Matrix im Reiter `💬 Chats`
* Neues Messenger-Modul **🟩 Matrix** für jeden Homeserver (matrix.org oder eigener). Anmeldung in den Optionen mit Passwort oder Zugangstoken; die Server-Adresse wird über `.well-known` gefunden. Keine Zusatz-App und keine neue Abhängigkeit.
* Chatliste mit Ungelesen-Zählern, Verlauf mit Nachladen, Live-Nachrichten, Lesebestätigungen der anderen (✓✓), Gelesen-Abgleich mit Element & Co.
* Fotos, Videos, Dateien und Sprachnachrichten senden und empfangen, Antworten mit Zitat, Suche auf dem Server (mit Sprung zum Treffer).
* Einladungen erscheinen oben in der Liste, Öffnen nimmt sie an. ✏️ startet einen Direktchat mit einer Matrix-ID; gibt es mehrere Messenger mit dieser Funktion, fragt die Karte zuerst, welcher.
* Räume von Bridges (Discord, Slack, IRC …) funktionieren wie normale Chats.
* 🔒 Ende-zu-Ende-verschlüsselte Räume werden mit Schloss angezeigt, sind aber nicht lesbar; Senden dorthin ist gesperrt.

---

## [2.7.0] - 2026-11-30

### 🔒 Fernverbindung sicherer und verlässlicher
* **TURN mit Ablaufzeit:** Neues Feld „TURN-Secret“ in den Optionen (Fernverbindung). Mit gesetztem Secret (coturn `use-auth-secret`) bekommt jeder Nutzer eigene TURN-Zugangsdaten, die nach 12 Stunden ablaufen; Benutzername und Passwort werden dann nicht mehr ans Dashboard gegeben. Ohne Secret bleibt alles wie bisher.
* **Asymmetrischer Modus (CGNAT):** Die erreichbare Seite merkt jetzt, dass der Partner sie abfragt, und legt Anrufsignale sofort für ihn bereit, statt erst einen Versand zu versuchen, der 12 Sekunden lang ins Leere läuft. Der Partner erscheint auch ohne eingetragene Partner-URL als Station und gilt als erreichbar. Antwortet der Partner mit einem HTTP-Fehler (z. B. 502/530 von Cloudflare oder Nabu Casa), wird das Signal wie bei einem Netzwerkfehler gepuffert.
* Verbindungsart und Absender-URL vom Partner werden geprüft; unbekannte Werte werden verworfen.

### 🧹 Aufgeräumt
* Ungenutzte Importe und Variablen entfernt, stille `except: pass` durch gezielte Behandlung mit Log ersetzt.
* Nicht mehr genutzte Kartenmodule (`cards/modules`) entfernt.
* `sync_to_ha.sh` findet Repo und Konfigurationsordner selbst und funktioniert auch auf Netzlaufwerken (`rsync --inplace`).

---

## [2.6.1] - 2026-11-30

### 🔧 Telegram bereit für Home Assistant 2026.12
* Nachrichten und Besucherfotos an Telegram nutzen jetzt `chat_id` statt `target`. In Home Assistant 2026.12 fällt `target` bei `telegram_bot` weg; ohne die Umstellung wäre dort keine Nachricht mehr angekommen, und der Fehler hätte nur als Warnung im Log gestanden. `chat_id` funktioniert schon mit den aktuellen Versionen.

---

## [2.6.0] - 2026-11-30

### ✨ Neu: Fotos, Sprachnachrichten, Antworten und Suche im Reiter `💬 Chats`
Für Telegram, WhatsApp und Signal gleichermaßen:
* **📎 Fotos, Videos und Dateien senden** (bis 15 MB), auch per Einfügen (Strg+V); der eingegebene Text wird zur Bildunterschrift.
* **🎤 Sprachnachrichten aufnehmen:** Bei leerem Eingabefeld wird ➤ zum Mikrofon (höchstens 5 Minuten, 🗑️ verwirft). Die Aufnahme wird mit ffmpeg in das Format des Messengers umgewandelt (Opus/Ogg für Telegram und WhatsApp, AAC für Signal) und erscheint dort als echte Sprachnachricht mit Dauer. Ohne ffmpeg geht sie als Audiodatei raus.
* **Empfangene Sprachnachrichten, Audio und Videos abspielen** (▶) und **Dateien herunterladen** (⬇, mit Name und Größe).
* **↩ Antworten** auf eine Nachricht (Knopf am Rand, am PC Doppelklick); Zitate werden angezeigt und springen beim Antippen zur Originalnachricht, ältere Nachrichten werden dafür nachgeladen.
* **🔍 Suche im Verlauf** eines Chats mit hervorgehobenen Treffern; ein Treffer springt an die Stelle im Verlauf, „↓ Neueste“ führt zurück. Telegram sucht auf dem Server, WhatsApp in den letzten 1000 Nachrichten, Signal im lokalen Verlauf.
* Signal: gesendete Fotos und Dateien bleiben sichtbar (lokale Kopie der letzten 200 in `.storage/chatassistant.signal_media`), Zitate werden auch beim Empfang erkannt.

### 🔒 Sicherheit
* Anhänge werden nur als Bild, Audio oder Video direkt angezeigt; alles andere (z. B. HTML-Dateien) nur als Download, mit `nosniff` und Sandbox-CSP. Upload und Medien nur für Administratoren.

---

## [2.5.1] - 2026-11-24

### 🐛 Fehlerbehebungen (Telegram im Chats-Reiter)
* **Link-Vorschauen** wurden als Foto (Vorschaubild wie ein Bild) oder als „📎 Anhang“ angezeigt. Jetzt erscheinen sie als Link-Karte mit Seite, Titel, Beschreibung und Bild unter dem Text.
* **Versteckte Links** („hier klicken“ mit dahinterliegender Adresse) sind jetzt anklickbar; erlaubt sind nur http(s)- und mailto-Links.
* **Als Datei gesendete Bilder** (unkomprimiertes JPEG/PNG/WebP) werden als Bild angezeigt statt „📎 Datei“.
* Normale Links nehmen keine Satzzeichen am Ende mehr mit (z. B. `).` oder `,`).
* Ein Foto, das nicht geladen werden kann, zeigt „📷 Foto nicht verfügbar“ statt eines leeren Rahmens.

---

## [2.5.0] - 2026-11-24

### ✨ Neu: Signal-Modul
* **Signal im Reiter `💬 Chats`:** Chatliste, Verlauf, Fotos, Lesehaken (✓✓ bei gelesen), Senden, Gruppenchats; Nachrichten vom gekoppelten Handy und „am Handy gelesen“ werden abgeglichen.
* **Neue Nummer direkt in den Optionen registrieren** (Captcha von signalcaptchas.org, Code per SMS oder Anruf, Profilname, optionale Signal-PIN) – ohne Handy-App. Alternativ **mit dem Handy koppeln** per QR-Code im Chats-Reiter.
* Knopf **✏️ Neuer Chat:** Chat mit jeder Telefonnummer starten, die Signal nutzt (wird vorher geprüft).
* Signal speichert keinen Verlauf auf dem Server, deshalb speichert ChatAssistant die Chats lokal (`.storage/chatassistant.signal_history`, 500 Nachrichten pro Chat). Selbstlöschende Nachrichten werden auch hier gelöscht; Einmal-Ansicht-Medien werden nicht gespeichert.
* **Signal-App für Home Assistant** in `addon/signal` (signal-cli-rest-api 0.102, json-rpc-Modus, Port geschlossen, Kontodaten in den App-Daten).

---

## [2.4.0] - 2026-11-24

### ✨ Neu: WhatsApp-Modul
* **WhatsApp als gekoppeltes Gerät** (wie WhatsApp Web) im Reiter `💬 Chats`: Chatliste mit Ungelesen-Zählern, Verlauf, Fotos, Lesehaken pro Nachricht, Senden, Gelesen-Abgleich mit dem Handy.
* Verbindung über das lokale **WAHA**-Gateway (GOWS-Engine, ohne Browser); Ereignisse kommen live über den WebSocket von WAHA und verbinden sich bei Abbrüchen selbst neu.
* **Koppeln in der Karte:** Solange WhatsApp nicht verbunden ist, zeigt der Chats-Reiter den QR-Code (erneuert sich automatisch) – am Handy unter *Verknüpfte Geräte* scannen.
* Optionsmenü: neuer Punkt **🟢 Messenger: WhatsApp** (Adresse, API-Key, Verbindungstest, Abmelden).
* **WAHA-App für Home Assistant** in `addon/waha`: API-Key aus den App-Optionen, Port standardmäßig geschlossen, Sitzung in den App-Daten (in Backups enthalten).

### 🧹 Sonstiges
* Die Messenger-Schnittstelle unterstützt Text-IDs und Cursor (für WhatsApp nötig); der Foto-Endpunkt akzeptiert WhatsApp-IDs.

---

## [2.3.0] - 2026-11-24

### ✨ Neu: Messenger-Module – Chats wie in der App
* **Neuer Reiter `💬 Chats`** in der Karte: Chatliste mit Ungelesen-Zählern, angehefteten und stummen Chats, Suche, Verlauf mit Tagestrennern, Fotos und Sticker, Lesehaken (✓/✓✓), Links, ältere Nachrichten durch Hochscrollen, Senden. Zweispaltig auf breiten Bildschirmen; Ungelesen-Summe im Reiter.
* **Telegram-Modul mit deinem eigenen Konto** (offizielle Telegram-API über Telethon, kein Bot): Anmeldung in den Optionen mit API-ID, API-Hash, Telefonnummer, Login-Code und ggf. Cloud-Passwort. Nachrichten vom Handy erscheinen live, Lesen am Handy setzt den Zähler zurück, Lesen hier markiert den Chat überall als gelesen.
* **Jeder Messenger ist ein Modul** zum Ein- und Ausschalten; die Optionen sind jetzt ein Menü (Anrufe/Fernzugriff, Telegram).
* Chats und Fotos gibt es **nur für Administratoren** (WebSocket-Befehle und Foto-Endpunkt).

### 🧹 Sonstiges
* Beim Speichern eines Options-Bereichs bleiben die anderen Bereiche erhalten.
* Die Optionen in `strings.json` sind jetzt englisch (Quellsprache); neue Texte auf Deutsch und Englisch.

---

## [2.2.0] - 2026-11-24

### 🔒 Sicherheit & Datenschutz
* **Besucherfotos sind privat:** Ablage in `/config/chatassistant/snapshots/` mit zufälligen Dateinamen, Auslieferung nur an angemeldete Nutzer über `/api/chatassistant/snapshot/…` (die Karte nutzt signierte Links). Vorhandene Fotos werden beim Start aus dem öffentlichen `www`-Ordner verschoben. Base64 wird geprüft und auf 5 MB begrenzt.
* **Kein eingeschleuster Code in der Karte:** eine Escape-Funktion für Text und Attribute (inklusive Anführungszeichen); Bilder nur noch aus JPEG/PNG/WebP-Daten oder vom Foto-Endpunkt. Betrifft Chat, Untertitel, Stationsliste sowie Raum- und Remote-Nachrichten.
* **Remote-Endpunkt abgesichert:** aus, wenn der Fernzugriff aus ist; falsche Secrets zählen für die IP-Sperre von Home Assistant; Secrets unter 12 Zeichen werden abgelehnt; Nicht-Text-Secrets führen nicht mehr zu einem 500er; eingehende Namen, Texte und Bilder werden geprüft.
* **Stationen gehören ihrer Verbindung:** WebSocket-Befehle wirken nur für Stationen, die auf derselben Verbindung angemeldet sind; ein alter Tab, der schließt, meldet keine neuere Anmeldung mehr ab.

### 🐛 Fehlerbehebungen
* **Stationen konnten sich nie anmelden:** Der Anmeldebefehl rief das nicht existierende `connection.on_close` auf; das Abmelden läuft jetzt über die Aufräumliste der Verbindung.
* **Hauskonferenz verbindet:** Karte und Server nutzen dieselben Felder (`peers` / `participants`); die neue Station ruft alle bereits Anwesenden an.
* **ICE-Kandidaten werden gepuffert,** bis Gegenstelle und Remote-Beschreibung existieren; beim Rundumruf wechselt die Karte auf die Station, die abgenommen hat.
* **Rundumrufe enden sauber:** Auflegen gibt alle klingelnden Stationen frei; unbeantwortete Anrufe enden nach 45 s; beendete Sitzungen werden entfernt; der Telegram-Knopf `/ca_end` funktioniert.
* **Lebenszyklus der Karte:** Kamera, Verbindungen, Klingelton und Abo werden beim Entfernen der Karte freigegeben; nach einem HA-Neustart meldet sich die Station automatisch wieder an.
* **Raum-Client** gerät nach `disconnect()` nicht mehr in eine Reconnect-Schleife.
* **Kein Neuladen von Modulen zur Laufzeit** (blockierend, verschluckte Fehler); WebSocket-Befehle, Views und Services werden einmal registriert.

### 🧹 Standards
* Service-Aktionen mit Schemas, registriert in `async_setup`; `chatassistant.call` lässt jetzt eine Dashboard-Station wählen; unbekannte Stationen lösen einen übersetzten `ServiceValidationError` aus.
* Manifest: richtiger Code-Owner und richtige URLs, `dependencies` / `after_dependencies`; das Gerät zeigt die echte Integrationsversion; der Klingel-Sensor nutzt nicht mehr die Geräteklasse „Verbindung“; der Zusammenfassungs-Sensor ist „unbekannt“ statt eines deutschen Platzhalters, das Transkript wird nicht aufgezeichnet; keine Nachrichteninhalte im Log; kein ungefragter Import-Flow.

---

## [2.1.1] - 2026-11-24

### 🐛 Fehlerbehebungen (Code-Review von v2.1.0)
* **Speichern der Optionen wirft keine Dashboards mehr raus:** Beim Neuladen des Eintrags bleiben lokale Stationen, Sitzungen und Konferenzen erhalten (Dashboards melden sich nur einmal pro Verbindung an); nur die Partner-Station wird neu aufgebaut.
* **Asymmetrische Abfrageschleife verzögert den HA-Start nicht mehr:** Sie läuft jetzt als Hintergrundaufgabe.
* **Keine Log-Flut mehr, wenn der Partner offline ist:** Eine Warnung beim Wegfall, eine Info-Zeile, wenn er wieder erreichbar ist.
* **Begrenzter Signalpuffer für abfragende Partner:** nur im asymmetrischen Modus, höchstens 100 Signale, Ablauf nach 30 s, Pings werden nicht gepuffert, offene Signale eines Anrufs verfallen bei Auflegen oder Ablehnen.
* **Secrets im Optionsdialog maskiert:** Shared Secret, Cloudflare Client Secret und TURN-Passwort als Passwortfelder.
* **Provider-Auswahl übersetzt:** Auswahlliste mit lesbaren Namen statt Rohwerten.
* Beim Entladen werden Fehler nicht mehr stumm verschluckt; Cache-Buster der Karte erhöht (die Kachel-Änderung nach dem Tag v2.1.0 gehört jetzt zu einer Version).

---

## [2.1.0] - 2026-11-24

### 🌐 Multi-Provider Remote-Federation & TURN-Relay Fallback
* **Multi-Provider Remote-Verbindung (Nabu Casa, Cloudflare Tunnels, Tailscale & Custom):**
  * Flexible Vernetzung zweier unabhängiger Home Assistant Instanzen über unterschiedliche Zugangspfade.
  * Unterstützt offizielle Nabu Casa Remote UI, Cloudflare Tunnels (inklusive Cloudflare Zero Trust Service Token Authentifizierung via `CF-Access-Client-Id` und `CF-Access-Client-Secret` Headern zur Umgehung von Login-Gates), sowie Tailscale Funnel / MagicDNS (`.ts.net` oder `100.x.y.z`).
  * Automatische Provider-Erkennung in `ConfigFlow` und `OptionsFlow` basierend auf `external_url` und Cloud-Status.
* **Konfigurierbarer STUN/TURN-Relay Fallback:**
  * Optionale Konfiguration eines dedizierten TURN-Servers (`turn_server`, `turn_username`, `turn_password`) zur Überwindung von symmetrischem NAT, CGNAT und restriktiven Mobilfunk- oder Firmen-Firewalls.
  * Dynamische Übergabe der ICE-Server an die Lovelace-Karte (`WebRTCManager`), wodurch Mediendaten bei direkten P2P-Blockaden zuverlässig über das TURN-Relay geroutet werden.
* **Asymmetrischer Signalisierungs-Modus (`asymmetric_reverse`):**
  * Zuverlässige Signalisierung auch dann, wenn eine Instanz hinter striktem CGNAT ohne eingehenden Port, Tunnel oder öffentliche IP-Adresse betrieben wird.
  * Hintergrund-Polling-Loop (`poll_signals`), die Signalisierungsereignisse (Offers, Answers, Candidates) bei der erreichbaren Remote-Instanz abruft und puffert.
* **Frontend-Provider-Badging (`chatassistant-card.js`):**
  * Dynamische Status-Pills in der Stationen-Liste für Remote-Partner:
    * `🌐 Nabu Casa`
    * `☁️ Cloudflare`
    * `🛡️ Tailscale`
    * `🔗 Remote`
* **Sauberes Lifecycle-Management & Unload-Sicherheit:**
  * `async_unload_entry` räumt Hintergrund-Tasks (`_asymmetric_poll_task`), Messenger-Listener und aktive Stationen restlos ab.
* **100% Abwärtskompatibilität:**
  * WebRTC-Hauskonferenz (`v2.0.0`), 1:1 P2P-Direktrufe, Anonymer Raum-Code, Besucher-Fotos, KI-Gesprächszusammenfassungen und Chat-Brücken bleiben uneingeschränkt funktionsfähig.

---

## [2.0.2] - 2026-11-24

### 🐛 Fehlerbehebungen
* **Optionsdialog funktioniert wieder:** Der Options-Flow setzt `self.config_entry` nicht mehr (in aktuellem Home Assistant schreibgeschützt). Dadurch schlug „Konfigurieren“ für Fernzugriff, Telegram, WhatsApp, Signal und KI fehl.
* **Stationen können sich wieder anmelden:** `chatassistant/register` akzeptiert jetzt das Feld `dnd`, das die Karte seit v1.4.0 mitschickt, und reicht es weiter. Vorher wurde die Anmeldung abgelehnt und keine Station erschien.
* **Telegram-Türknopf abgesichert:** Der Inline-Knopf `/ca_door` löst `chatassistant_door_unlock_requested` nur noch aus, wenn eine `telegram_chat_id` eingetragen ist; das Ereignis enthält jetzt `chat_id` und `user_id`, damit Automationen den Absender prüfen können.
* Installationsbeispiel im README verweist auf die aktuelle Kartenversion.

---

## [2.0.1] - 2026-11-24

### 🎨 Branding
* **Integrations-Logo wird in Home Assistant angezeigt:** `icon.png`, `icon@2x.png`, `logo.png` und `logo@2x.png` in `custom_components/chatassistant/brand/` (und `brand/`) ergänzt. Home Assistant liest für eigene Integrationen nur PNG-Dateien, der bisherige reine SVG-Ordner zeigte daher kein Logo.

---

## [2.0.0] - 2026-11-23

### 👥 Mehrteilnehmer-Konferenz (Multi-Party WebRTC Mesh Intercom & Multi-Video-Grid)
* **WebRTC Full-Mesh Hauskonferenz:**
  * Unterstützt gleichzeitige Gruppen-Video- und Audiokonferenzen zwischen 3+ Wandtablets, Smartphones und Dashboards im Haus ohne externen SFU/Media-Server.
  * Jede Station teilt ihre lokale Kamera/Mikrofon-Spur (`_localStream`) nahtlos über individuelle DTLS-SRTP E2EE Peer-Verbindungen zu allen anderen Konferenzteilnehmern.
* **Dynamisches Responsive Multi-Video-Grid:**
  * Intelligentes Grid-Layout in `chatassistant-card.js`, das sich automatisch an die Teilnehmerzahl anpasst:
    * 1 Teilnehmer: 1x1 Vollbildansicht
    * 2 Teilnehmer: 1x2 Zweispalten-Ansicht (responsive Umschaltung auf Mobilgeräten)
    * 3–4 Teilnehmer: 2x2 Kachel-Grid
    * 5–6 Teilnehmer: 3x2 Breitwand-Grid
  * Jeder Teilnehmer erhält eine edle Pro-Card-Kachel (`.conf-tile`) mit Live-Video, Teilnehmer-Badge (`📍 Name`) und optionalem Sprecher-Indikator.
* **1-Klick Konferenz-Beitritt („Hauskonferenz“):**
  * Prominentes Pro Card Banner im Stationen-Tab (`👥 Hauskonferenz`) mit Live-Teilnehmerzähler (`🟢 X Stationen im Gespräch`) und animiertem Statusindikator (`pulse-green`).
  * Beitritt und Verlassen mit einem Klick ohne manuelle Wählprozeduren.
* **Konferenz-Signaling & WebSocket-Protokoll:**
  * Neue WebSocket-Befehle `chatassistant/conference_join`, `chatassistant/conference_leave` und `chatassistant/get_conferences`.
  * Automatische Benachrichtigung aller Stationen bei Beitritt (`conference_peer_joined`), Verlassen (`conference_peer_left`) oder Statuswechsel (`conference_state_updated`).
  * Automatische Gruppen-Weiterleitung von Chat-Nachrichten und Live-Transkriptionen an alle Konferenzteilnehmer.
* **100% Abwärtskompatibilität:**
  * 1:1 P2P-Direktrufe, Anonymer Raum-Code, Türklingel-Schnappschüsse, KI-Zusammenfassungen und Messenger-Bridges bleiben vollständig und unverändert betriebsbereit.

---

## [1.8.0] - 2026-11-23

### ✨ KI-Gesprächszusammenfassung via Home Assistant Assist & LLMs (P4)
* **Automatische KI-Analyse von Anrufen & Voicemails:**
  * Sobald ein Anruf beendet oder mit Sprachnachricht abgewiesen wird, analysiert ChatAssistant das während des Rufs erfasste Transkript und erzeugt über `conversation.process` eine prägnante, deutschsprachige 1–2-Satz-Zusammenfassung.
  * Kompatibel mit allen in Home Assistant konfigurierten Conversation-Agents (Home Assistant Assist, Google AI / Gemini, Claude, Ollama, OpenRouter).
* **Neue Entität `sensor.chatassistant_last_call_summary`:**
  * Liefert die Zusammenfassung als Sensorzustand und vollständige Metadaten (`caller`, `transcript`, `agent_used`, `timestamp`) in den Attributen für Dashboards und Benachrichtigungen.
* **Pro Card Callout im Anrufverlauf (`📜 Verlauf`):**
  * Anrufe mit hinterlassenen Nachrichten oder Transkripten erhalten eine edle, lila-blaue Pro Card Callout-Box (`✨ KI-Zusammenfassung`) mit formatiertem Text direkt im Verlauf.
* **Multi-Channel Zusammenfassungs-Zustellung:**
  * Die KI-Zusammenfassung wird bei Vorliegen automatisch an verbundene Messenger (Telegram, WhatsApp, Signal) und mobile Push-Dienste übertragen.
* **Neuer Home Assistant Service `chatassistant.generate_summary`:**
  * Erlaubt das manuelle oder automatisierte Triggern von KI-Zusammenfassungen für beliebige Transkripte.

---

## [1.7.0] - 2026-11-23

### 💬 Universelle Messenger-Bridges: WhatsApp & Signal (Bidirektional) (P2)
* **WhatsApp Chat-Brücke:**
  * Nahtlose Anbindung an Home Assistant WhatsApp-Dienste (`notify.whatsapp` oder konfigurierter Service).
  * Konfigurierbare Zielrufnummer und automatischer Fotoversand von Besucher-Schnappschüssen bei Türklingel-Events.
  * Eingehende WhatsApp-Texte werden in Echtzeit in den In-Call Chat-Drawer aller aktiven Wandtablets eingespeist und mit einem markanten grünen `🟢 WhatsApp` Pro-Badge hervorgehoben.
  * Ausgehende Antworten aus dem Chat-Drawer werden automatisch an die hinterlegte WhatsApp-Rufnummer weitergeleitet.
* **Signal Chat-Brücke:**
  * E2EE-Signal-Anbindung über Signal-CLI REST API (`notify.signal` oder konfigurierter Service).
  * Konfigurierbare Signal-Empfängernummer bzw. Gruppen-ID mit automatischer Besucher-Fotoübertragung bei Türklingeln.
  * Eingehende Signal-Nachrichten erscheinen mit stilvollem blauem `🔵 Signal` Pro-Badge im Chat-Drawer.
  * Ausgehende Antworten aus dem In-Call Drawer werden direkt an den Signal-Kontakt übermittelt.
* **Neuer Home Assistant Service `chatassistant.send_broadcast_message`:**
  * Erlaubt externen Automatisierungen, Skripten und Webhook-Gateways die direkte Texteinspeisung in den aktiven Video-Chat-Drawer aller Wandstationen inklusive wählbarem Plattform-Badge (`whatsapp`, `signal`, `telegram`, `system`).
* **Modernisiertes Pro-Badging im Chat-Drawer:**
  * Stilvolle, runde Pill-Badges für alle Messenger-Plattformen im Einklang mit den Pro Cards & Bubble Card Richtlinien.

---

## [1.6.0] - 2026-11-23

### ✈️ Telegram Chat-Brücke (Bidirektional) (P1)
* **Direkte Home Assistant Telegram-Integration:** Nahtlose Anbindung an die offizielle `telegram_bot`-Integration ohne externe Zusatzdienste.
* **Besucher-Fotos mit Inline-Aktionen:** Sobald ein Besucher klingelt bzw. ein Schnappschuss erfasst wird, sendet ChatAssistant das Foto automatisch via Telegram (`telegram_bot.send_photo`) mit interaktiven Schnellaktionen:
  * `[📦 Paket ablegen]` – Sendet sofort die Durchsage an die Außenstation.
  * `[⏳ Gleich da]` – Informiert den Besucher, dass jemand im Anmarsch ist.
  * `[🔓 Haustür öffnen]` – Löst den Türöffner aus.
  * `[🚫 Beenden]` – Bricht den Ruf ab.
* **Bidirektionaler Text-Chat:** Nachrichten aus Telegram (`telegram_text`) werden in Echtzeit in den Chat-Drawer aller aktiven Stationen weitergeleitet und mit einem blauen `✈️ Telegram`-Badge gekennzeichnet. Im Chat-Drawer geschriebene Nachrichten werden automatisch an den Telegram-Chat gespiegelt.

### 🎨 WashData & Bubble Card Pro Layout-System (P1)
* **Modulare Layout-Modi:** Konfigurierbar über die Option `layout: 'tile' | 'detail' | 'panel'`.
* **Kompakter Kachelmodus (`tile`):**
  * Entwickelt für moderne Home Assistant Dashboards im Stil von `ha_washdata` und `custom:bubble-card`.
  * Schlanke, einzeilige Kachel mit animiertem Status-Icon, Online-Zähler, 1-Klick DND-Schalter, Schnellruf-Taste und Verlaufs-Zähler.
  * 1-Klick-Expansion: Klick auf `⛶` öffnet die vollständige Gegensprechanlage direkt vor Ort und lässt sich über `✕ Schließen` sofort wieder zur Kachel minimieren.
* **Auto-Expand bei eingehendem Ruf:** Bei ankommenden Anrufen schaltet auch die Kachelansicht sofort in den Video-Intercom-Modus.

---

## [1.5.0] - 2026-11-23

### 📸 Besucher-Schnappschuss-Archiv & Klingel-Historie (P2)
* **Automatischer Schnappschuss:** Bei Videoanrufen wird nach Signalaufbau automatisch ein hochauflösendes Standbild des Besuchers aus dem Live-Videostream erfasst.
* **Manuelle Foto-Auslösung:** Neue `📸`-Aktionstaste in der aktiven Steuerleiste für spontane Schnappschüsse während des Gesprächs inklusive animiertem Erfolgs-Toast.
* **Lokale DSGVO-konforme Speicherung:** Schnappschüsse werden über den neuen WebSocket-Endpunkt `chatassistant/save_snapshot` sicher unter `/config/www/chatassistant/history/` abgelegt und sind via `/local/chatassistant/history/` erreichbar.
* **Automatisches Rollen-Pruning:** Der Speicher wird automatisch auf maximal 50 Schnappschüsse bereinigt, um Speicherplatz zu schonen.
* **Thumbnail-Vorschau im Verlauf:** Der Reiter `📜 Verlauf` zeigt für jeden Anruf mit Bildnachweis ein interaktives Thumbnail mit Zoom-Effekt und Lupen-Symbol.
* **Interaktiver Vollbild-Modal-Viewer (Lightbox):** Klick auf das Vorschaubild öffnet eine Detailansicht mit vollem Besucherfoto, Zeitstempel, Status, Download-Funktion (`⬇️ Speichern`) und DSGVO-Löschfunktion (`🗑️ Löschen`).

---

## [1.4.2] - 2026-11-23

### 🐛 Bugfix Release
* **Korrektur WebSocket-Importe:** Ergänzung des fehlenden `config_validation` Imports in `websocket.py`.
* **Korrektur Options-Parser:** Behebung eines Syntaxfehlers beim Auslesen der `notify_service` Konfiguration in `session_manager.py`.

---

## [1.4.1] - 2026-11-23

### 🚀 GitHub Actions Automatisierung & HACS Release-Packaging
* **Automatisierter Release-Workflow:** Neuer GitHub Actions Workflow (`.github/workflows/release.yml`) zur automatischen Generierung von GitHub Releases bei jedem Git-Tag-Push.
* **HACS-konformes ZIP-Packaging:** Automatisches Packen und Anhängen des `chatassistant.zip` Release-Assets für zuverlässige 1-Klick-Installationen und Updates via HACS.
* **Synchronisierte Versionspflege:** Konsistente Versionsabgleiche über Manifest, Lovelace-Ressourcen und Git-Tags.

---

## [1.4.0] - 2026-11-23

### 🌙 „Bitte nicht stören“ (DND) & Schlafmodus (P3)
* **1-Klick DND-Schalter im Karten-Header:** Stationen können sofort per Klick auf `🌙 DND` stummgeschaltet werden.
* **Akustische Stummschaltung:** Eingehende Anrufe spielen keinen Rufton mehr ab, sodass Schlaf- oder Arbeitsbereiche ungestört bleiben.
* **Ruhemodus-Signalisierung:** Stationen im DND-Modus werden auf anderen Stationen mit dem violetten Abzeichen `🌙 Ruhemodus` gekennzeichnet.
* **Ausschluss bei Rundumrufen:** Bei einem Broadcast-Anruf (`📢 Alle Stationen anrufen`) werden DND-Stationen automatisch übersprungen.
* **Neuer Home-Assistant-Dienst:** `chatassistant.set_dnd` ermöglicht zeitgesteuerte Automatisierungen (z. B. automatische Nachtruhe von 22:00 bis 07:00 Uhr).

### 📱 Mobile Companion Push-Aufweckung (Actionable Notifications) (P2)
* **Benachrichtigung auf Smartphones:** Bei jedem Anruf kann eine Push-Mitteilung an die Home Assistant Companion App gesendet werden (konfigurierbar über `notify_service`).
* **Interaktive Schnellaktionen:** Direkte Buttons in der Benachrichtigung:
  * `[📹 Anruf öffnen]` (springt direkt in das Dashboard)
  * `[📦 Paket ablegen]` (sendet sofort Schnellantwort an die Station)
  * `[🚫 Ablehnen]`
* **Automatisches Bereinigen:** Sobald der Anruf an einer Station entgegengenommen oder beendet wird, verschwindet die Push-Mitteilung automatisch vom Smartphone.

### 🎛️ Audio-DSP-Kalibrierung & 4-Sekunden-Echoprobe (Loopback) (P3)
* **WebRTC-Audioverarbeitung anpassbar:** Akustische Echounterdrückung (AEC), Rauschunterdrückung (Noise Suppression) und Auto-Gain (AGC) können per Checkbox individuell ein- oder ausgeschaltet werden.
* **4-Sekunden-Mikrofontest:** Integrierter Schnelltest nimmt 4 Sekunden Sprache auf und spielt sie zur unmittelbaren Qualitäts- und Lautstärkekontrolle direkt ab.
* **Dienst-Dokumentation (`services.yaml`):** Alle ChatAssistant-Dienste (`call`, `set_dnd`) sind ab sofort vollständig in Home Assistant dokumentiert.

---

## [1.3.0] - 2026-11-23

### 🔐 Anonymer P2P-Raum & Magic Invite Token (Ohne Nabu Casa URL)
* **Datensparsame Remote-Verbindung:** Verbinde dich mit Freunden und Familie, ohne deine persönliche Nabu Casa Cloud-URL, DuckDNS-Domain oder IP-Adresse preiszugeben.
* **Weltweiter anonymer WebRTC-Broker:** Vermittlung über den globalen, verschlüsselten Signaling-Broker `0.peerjs.com` direkt im Browser/Card-Frontend.
* **Geheimer Raum-Code:** Beide Stationen treten demselben selbstgewählten oder per Zufallsgenerator erzeugten Raum-Code (z. B. `kumpel-chat-2026` oder `ca-7x4k9m`) bei.
* **1-Klick-Einladungslink (Magic Invite):** Fertiger Text für Messenger (WhatsApp, Signal, Telegram) wird direkt mit Raum-Code und zugewiesener Peer-Rolle (Rolle 1 / Rolle 2) in die Zwischenablage kopiert.
* **Dynamische Rollen-Umschaltung:** Integrierter Button `🔄 Rolle tauschen`, falls beide Teilnehmer versehentlich auf derselben Rolle beitreten.
* **Automatische Anwesenheits-Erkennung:** Signaling-Heartbeats und PING/PONG-Presence zeigen sofort an, ob der Partner im Raum online und anrufbereit ist.
* **Voller Funktionsumfang im Raum:** Audio- und HD-Videoanrufe, Live-Untertitel, Text- & Fotochat sowie Schnellantworten funktionieren nahtlos über die anonyme Raum-Verbindung.
* **Options Flow & UI-Card Integration:** Raum-Code kann entweder global in den Integrations-Optionen oder direkt in der Lovelace-Karte über das neue Dialog-Overlay konfiguriert werden.

---

## [1.2.0] - 2026-11-23

### 🚪 Türöffner & Quick Actions (P1)
* **Direktes Entriegeln im Video-Call:** Prominenter Türöffner-Button (`🔓`) in der aktiven Gesprächsleiste zur sofortigen Ansteuerung konfigurierter `lock.*`, `switch.*` oder `button.*` Entitäten ohne Verlassen des Streams.
* **Optisches Erfolgsfeedback:** Einblendung eines schwebenden Status-Banners (`🔓 Haustür entriegelt! ✓`) direkt auf dem Videobild.

### ⚡ Vordefinierte Schnellantworten (P1)
* **1-Klick-Antworten im Klingel-Modal:** Sofortiges Versenden vordefinierter Textnachrichten (📦 *Paket ablegen*, ⏳ *Komme gleich*, 🚫 *Später*) an Besucher oder Paketboten.
* **Signal-Weiterleitung:** Die Gegenstation empfängt die Schnellantwort direkt im Anruf-Overlay und beendet den Rufvorgang sauber.

### 📢 Rufgruppen & Paralleles Klingeln (Simultaneous Ringing) (P1)
* **Broadcast-Anrufe:** Neuer Button `📢 Alle Stationen anrufen (Rundumruf)` bei mehreren verfügbaren Stationen im Haus.
* **First-to-Answer Prinzip:** Die erste annehmende Station übernimmt die Verbindung (`call_claimed_by_peer`). Alle übrigen Geräte stoppen sofort das Klingeln.

### 📜 Anruf-Historie & Tab-Umschaltung (P2)
* **Lokales Anrufprotokoll:** Neuer Reiter `📜 Verlauf` mit lückenloser Historie aller Rufe (Angenommen, Verpasst, Abgelehnt, Schnellantwort) inklusive Gesprächsdauer und Zeitstempeln.
* **Verlauf leeren:** 1-Klick-Bereinigungsfunktion für das Anrufprotokoll.

---

## [1.1.0] - 2026-11-23

### 🌐 Remote-Verbindung & Nabu Casa Cloud Federation
* **Weltweite Remote-Verbindung:** Direkte Verbindung zweier unabhängiger Home Assistant Instanzen über Nabu Casa Cloud ohne Portweiterleitungen im Router.
* **Sicherer Signalisierungs-Endpunkt:** Neuer aiohttp-View `/api/chatassistant/remote_signal` zur Vermittlung von Anrufen, ICE-Kandidaten, Transkriptionen und Chatnachrichten via HTTPS.
* **Pre-Shared Key Authentifizierung (PSK):** Kryptografischer Handshake mit Constant-Time Hash-Vergleich zur Abwehr von Brute-Force- und Timing-Angriffen.
* **Automatische Nabu-Casa-Erkennung:** Eigene Nabu-Casa-Adresse wird automatisch ermittelt und in der Lovelace-Karte mit Ein-Klick-Kopierbutton bereitgestellt.
* **STUN-Server-Erweiterung:** Google- und Cloudflare-STUN-Server (`stun:stun.l.google.com:19302`, `stun:stun.cloudflare.com:3478`) für zuverlässige NAT-Traversal-Verbindungen.
* **Options Flow & UI-Konfiguration:** Vollständig geführter Einstellungsdialog unter *Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren*.
* **Live-Verbindungstest:** Neuer Ping-Befehl (`chatassistant/ping_remote`) und Karten-Button zur sofortigen Prüfung des Remote-Partner-Status.

---

## [1.0.1] - 2026-11-23

### 🎨 Design & Branding
* **Offizielles Vektor-Logo eingebunden:** Integration des hochauflösenden ChatAssistant-Logos (`logo.svg` und `icon.svg`) in die Dokumentation (`README.md`, `README_de.md`) und im Repository-Root (`brand/`).
* **Lovelace-Karten-Header:** Einbindung des ChatAssistant-Emblems (`icon.svg`) direkt im Kopfbereich der Dashboard-Karte.
* **Auto-Import Flow:** Automatische Initialisierung der Konfigurationseinträge beim Laden der Integration.

---

## [1.0.0] - 2026-11-23

### 🎉 Initialer Release

* **🔒 Ende-zu-Ende-Verschlüsselung (E2EE):** Vollständig lokale Audio- und Videokommunikation über WebRTC mit erzwungenem DTLS-SRTP Standard.
* **🤝 Beidseitige Zustimmung („Mutual Consent“):** Privacy-First-Anrufannahme. Kamera und Mikrofon werden erst nach expliziter Auswahl (`[Mit Video annehmen]` oder `[Nur Audio annehmen]`) freigeschaltet.
* **🎥 HD-Video & Duplex-Audio:** Unterstützung für H.264 / VP8 Video mit adaptiver Bildrate sowie Opus 48 kHz Audio mit Echo- und Rauschunterdrückung.
* **🎙️ Live-Transkription:** Echtzeit-Spracherkennung beider Teilnehmer als interaktiver Untertitel-Ticker direkt über dem Videobild.
* **💬 Text- & Medien-Chat:** Integrierter Drawer zum Versenden von Textnachrichten und Kamera-Schnappschüssen während des Gesprächs.
* **📊 Home-Assistant-Integration & Entitäten:**
  * `sensor.chatassistant_online_stations`: Anzahl verbundener Stationen.
  * `sensor.chatassistant_active_calls`: Laufende Gespräche im Haus.
  * `binary_sensor.chatassistant_ringing`: Klingel-Zustand für Automationen.
  * `chatassistant_call_event`: Native Bus-Events für `browser_mod` Popups und Medien-Gongs.
* **🧩 Strikte Modularität:** Saubere Trennung in ES-Module im Frontend und typisierte Service-Klassen im Backend.
