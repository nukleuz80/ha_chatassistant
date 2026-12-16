# Echo-Ansagen am Abend leiser machen

Entwurf für [#237](https://github.com/nukleuz80/ha_chatassistant/issues/237)
einschließlich der Ergänzung zu Ausnahmen. Stand des untersuchten Zweigs
`beta` ist `c9ccd6a`.

**Empfehlung für die erste Ausbaustufe**

Ein Schalter im Schritt „Ansagen & Namen“ aktiviert einen gemeinsamen Zeitplan
für automatische Ansagen. Tagsüber gilt Stufe 6 von 10. Um 18 Uhr sinkt der
Pegel erstmals um eine Stufe, dann stündlich bis mindestens 3. In der Ruhezeit
entfällt die Ansage. Zwischen Ansagen bleibt die Lautstärke unangetastet.
Die Funktion ist ab Werk aus, auch nach einem Update.

Die wichtigste offene Frage ist die Zuverlässigkeit des Zurückstellens.
Vor einer Freigabe mit einem einzelnen Echo prüfen, ob die Ansage tatsächlich
im gewünschten Pegel erklingt und der alte Wert danach wieder gilt.
Eine Vorschau des Zeitplans funktioniert schon ohne Gerätezugriff.

## So sieht die Einstellung aus

Beispiel mit bereits gewählten Echos und vorhandener Ruhezeit. Im Normalfall
kommt genau ein Schalter hinzu.

```text
Ansagen & Namen
  Echo-Geräte                     [ 2 ausgewählt       ]
  Ruhezeit                        [ 22:00 ] bis [ 07:00 ]
  Lautstärke nach Uhrzeit         [ Ein ]
  Tagsüber 6 von 10, ab 18 Uhr stündlich leiser bis 3.
  Jetzt um 19:30 würde Stufe 4 gelten.

  ▸ Zeitplan ändern
  ▸ Ausnahmen (0)
  ▸ Namen, Ansagetexte und Xplora
```

Die Pfeile stehen für weitere Optionsschritte. In HA kann das Formular
über „Weiter“ zu einem Menü mit „Speichern“ als erstem Eintrag führen.
Änderungen bis zum Speichern gemeinsam vorhalten, beim Abbrechen verwerfen.
Gerätewahl, beide Zeitfelder, Namensanzeige, beide Textvorlagen und der
separate Xplora-Schalter behalten ihre Werte und Datenschutzhinweise.
Ohne Echo-Auswahl erklären, dass keine Ansage erfolgt. Bei ausgeschaltetem
Zeitplan steht dort „Echo-Lautstärke bleibt unverändert“. Ausnahmen bleiben
unabhängig erreichbar, auch für Push.

Unter **Zeitplan ändern** genügen drei Felder. Zwei ganzzahlige
`NumberSelector` von 1 bis 10 bestimmen Tageswert und Untergrenze.
Ein `TimeSelector` bestimmt die erste Absenkung. Der Abstand von einer
Stunde und die Schrittweite 1 sind fest. Die Zusammenfassung wird beim
Aufruf und nach Eingaben neu berechnet. Sie braucht keine laufende Uhr.
„Ausnahmen“ bleibt zunächst verborgen, bis es unterstützte Regeln gibt.

| Neuer Schlüssel | Deutsch | Englisch |
| --- | --- | --- |
| `announce_volume_enabled` | Lautstärke nach Uhrzeit | Schedule announcement volume |
| `announce_volume_day` | Lautstärke am Tag | Daytime volume |
| `announce_volume_start` | Erstmals leiser um | First decrease at |
| `announce_volume_min` | Niedrigste Lautstärke | Minimum volume |
| `announce_volume_now` | Jetzt gilt Stufe {level} von 10. | Current level is {level} of 10. |
| `announce_volume_quiet` | Ruhezeit bis {end}. Keine reguläre Ansage. | Quiet until {end}. No regular announcement. |
| `announce_volume_invalid` | Die Untergrenze darf höchstens dem Tageswert entsprechen. | Minimum volume cannot exceed daytime volume. |
| `announce_exceptions` | Ausnahmen ({count}) | Exceptions ({count}) |
| `announce_preview` | So klingt es jetzt | Play a sample at the current volume |

Feldtexte und Hinweise unter `options.step` in `strings.json` (Englisch)
sowie `translations/de.json` und `translations/en.json` pflegen. Dynamische
Werte über `description_placeholders` in die Schrittbeschreibung einsetzen,
Fehler unter `options.error`, Auswahltexte über übersetzte Selektoren.
Beim Einschalten erklären, dass Amazon die Befehle erhält, sich der
Gerätepegel kurz ändert und bei Verbindungsabbruch verändert bleiben kann.

## Berechnung und Tageswechsel

```text
Stufe         07:00      18:00  19:00  20:00      22:00       07:00
  6           ┌──────────┐                                    ┌────
  5           │          └──────┐                             │
  4           │                 └──────┐                      │
  3           │                        └──────────┐           │
keine Ansage ─┘                                   └───────────┘
                  Tag       −1     −1     Minimum    Ruhezeit
```

Zeitachse schematisch. „Keine Ansage“ bedeutet, dass auch kein
Lautstärkebefehl gesendet wird. Die Untergrenze ist ein Sollwert.
Wie gut Stufe 3 hörbar ist, hängt von Raum, Modell und Nebengeräuschen ab.

1. Lokale HA-Zeit wie in `in_quiet_time` verwenden. Das tägliche Fenster
   schließt den Beginn ein und das Ende aus, auch über Mitternacht.
   In der Ruhezeit nur ausdrücklich zugelassene Ausnahmen sprechen lassen,
   dann bei aktivem Plan auf der Untergrenze.
2. Der aktive Tag beginnt am Ruhezeitende. Beide Uhrzeiten, jetzt und
   erste Absenkung, als Sekunden seit diesem Tagesbeginn modulo 86 400
   ausdrücken. Vor der ersten Absenkung gilt der Tageswert. Danach gilt
   `max(Untergrenze, Tageswert − 1 − floor((jetzt − Start) / 3600))`.
   Beispiel für eine späte Ruhezeit von 01 bis 07 Uhr mit Start um 23 Uhr
   und Tageswert 6 ergibt um 00:15 noch Stufe 4.
3. Ohne Ruhezeit gilt als täglicher Rücksetzpunkt 00:00. Dies im Formular
   anzeigen, weil es nachts lauter werden kann. Gleiche oder fehlende
   Grenzen deaktivieren das Fenster wie bisher. Bei neuen Eingaben nur
   beide Felder zusammen setzen oder leeren. Einen Absenkungsstart in der
   Ruhezeit bei aktivem Plan ablehnen. Gleiche Pegel erlauben eine feste
   Ansagelautstärke. Ungültige gespeicherte Planwerte deaktivieren die
   Pegeländerung, die Ruhezeit bleibt wirksam.
4. Bei jeder Ansage neu rechnen. Im Frühjahr übersprungene Stunden
   überspringen auch Stufen, im Herbst ergibt dieselbe Ortszeit dieselbe
   Stufe. Kein stündlicher Dienstaufruf und kein eigener Zeitgeber.

Eine stetige Kurve müsste für die Skala gerundet werden. Frei einstellbare
Stützpunkte erfordern zusätzliche Eingaben und Konfliktprüfungen. Feste
Stundenstufen machen den ersten Wechsel und das Minimum vorhersehbar.
Erst bei Bedarf pro Einzelgerät einen abweichenden Tageswert anbieten,
mit derselben Startzeit und Untergrenze. Kein zweiter Wochenplan pro Raum.

## Was heute tatsächlich ansagt

Alle Dateipfade in diesem Abschnitt sind relativ zu
[`custom_components/chatassistant`](../custom_components/chatassistant/).

| Pfad | Heutiges Verhalten | Konsequenz für den Entwurf |
| --- | --- | --- |
| `config_flow_steps/announce.py` | `async_step_announce` wählt mehrere Alexa-Media-Player, Texte, tägliche Ruhezeit und Xplora. Vorlesen und Push haben eigene Schritte. | Optionen ergänzen, keine Zielauswahl duplizieren. |
| `session_manager.py` | Anrufe und Hauskonferenzen nutzen Vorlagen oder anonymisierte Texte. Tägliche Ruhezeit oder alle gerufenen Stationen ruhig verhindern die Ansage. Bei Sitzungsbezug prüft die Hintergrundaufgabe, ob es noch klingelt. | Nach Wartezeiten erneut prüfen, bevor gesprochen wird. |
| `websocket_xplora.py` | Neue Nachrichten lösen nach der Cursorpflege ein Ereignis aus. Danach sperrt die tägliche Ruhezeit sowohl Push als auch Echo. Nur freigegebene Textnachrichten gehen an Echo, mit `private_message=True`. | Die Entscheidung je Kanal vor dem Versand treffen. Cursor und Ereignis unverändert lassen. |
| `read_aloud.py`, `message_actions.py` | Auch bewusst ausgelöstes Vorlesen bzw. Sprechen nutzt teils denselben Echo-Helfer. Vorlesen kennt eigene Ziele und für externe Lautsprecher die tägliche Ruhezeit. | Zunächst nur automatische Ansagen einbeziehen. Den Plan explizit vom Aufrufer übergeben. |

[`announce.py`](../custom_components/chatassistant/announce.py) sendet
`data.type = announce` über `notify.alexa_media_<gerät>`. Fehlt dieser
Dienst, sammelt der Helfer die übrigen Ziele für `notify.alexa_media`.
Ein Fehler des vorhandenen Einzeldienstes löst keinen zweiten Versand aus.
`media_player` dient hier als Zielkennung. Der Helfer setzt keinen Pegel.
Sein Zähler beschreibt abgeschickte Aufträge. Selbst ein blockierend
abgewarteter privater Aufruf bestätigt kein hörbares Ende.

### Zwei Arten von Ruhe und persönliche Stummschaltung

- Das tägliche Fenster gehört zu `announce.py`. Der separate
  `QuietStore` in `quiet.py` merkt sich Ruhe **pro Station**, etwa für
  eine Stunde, acht Stunden, bis 7 Uhr oder dauerhaft. `all_quiet` setzt
  mindestens eine Station voraus. Eine noch aktive gerufene Station
  genügt für die bisherige gemeinsame Ansage. Ein Echo lässt sich daraus
  keinem bestimmten Zimmer zuordnen.
- `mute_store.py` speichert in `UserMuteStore` je Benutzer Kontakte
  (`contacts`, Anruferkennung) und Chats (`chats`, `modul:chat_id`) für
  acht Stunden, eine Woche oder dauerhaft. `websocket_messenger.py`
  kombiniert persönliche und vom Messenger gemeldete Stummschaltung
  in der Chatansicht. Dies ist heute kein allgemeiner Echo-Filter.
- `push.py` berücksichtigt ausgewählte Mobilgeräte, Ereignisse und
  die Zuordnung zum Benutzer. Eingehende Anrufe kommen bei
  `all_quiet` oder stummem Kontakt auf dem jeweiligen Telefon lautlos an.
  Das tägliche Echo-Fenster sperrt diesen Anruf-Push nicht.
  Xplora hat eigene aktivierte Push-Ziele, prüft über
  `notify_channels.py` und `_XploraPush` Registrierung, aktiven Benutzer
  und Leserecht. Anonymisierung bleibt in allen Pfaden erhalten.

## Eine Liste für Ausnahmen

Unter „Ausnahmen“ zeigt die Seite nur vorhandene Regeln und „Hinzufügen“.
Zuerst „Für wen?“ mit Messenger, eindeutigem Kontakt oder Chat wählen,
dann genau eine Wirkung. Die Auswahl zeigt nur unterstützte Kombinationen.
Löschen stellt die Vererbung wieder her.

| Wirkung | Echo | Bereits aktivierter Handy-Push |
| --- | --- | --- |
| Standard (keine Regel) | Wie bisher | Wie bisher |
| Nie Echo / Never on Echo | Aus | Unverändert, einschließlich Zeitfenster |
| Nur Handy / Phone only | Aus | Nur Text, ohne Bild oder Tonaufnahme, zur üblichen Zeit |
| Ohne Ruhezeit / Ignore scheduled quiet time | Auch im täglichen Fenster | Auch im täglichen Fenster |

„Immer melden“ ist die Kurzbeschreibung von „Ohne Ruhezeit“. Ein vierter
Schalter mit fast derselben Bedeutung würde die Auswahl erschweren.
„Nur Handy“ betrifft Benachrichtigungen. Eingang, Verlauf, Anrufannahme und
bewusstes Vorlesen bleiben erhalten. Für Medien genügt ein neutraler
Texthinweis. Fehlt ein berechtigtes Handy, vor dem Speichern warnen und
zur Push-Auswahl führen. Niemals auf Echo ausweichen.

**Reihenfolge der Entscheidung**

1. Nur für die Quelle freigegebene Kanäle, zulässige Nachrichtentypen
   und berechtigte Ziele berücksichtigen. Keine Regel schaltet Cloud,
   Klartext, Echo oder Push ein. Geräte-DND und manuelle Stationsruhe
   behalten Vorrang. Stationsruhe nur dort auswerten, wo Stationen
   bekannt sind. Keine künstliche Zuordnung für Xplora.
2. Pro Quelle und Ziel genau eine passende Regel auswählen. Ein konkreter
   Chat geht vor dem Kontakt, dieser vor dem Messenger, sonst gilt der
   Bestand. Doppelte Schlüssel beim Bearbeiten ersetzen. Stabile interne
   Kennungen im jeweiligen Konto verwenden, keine Anzeigenamen.
   Bei Gruppen nur die Chatregel oder Messengerregel anwenden, solange
   der Absender nicht verlässlich zugeordnet werden kann.
3. Zeitfenster und Kanäle gemäß Tabelle auswerten. Persönliche
   Stummschaltung darf dabei nie aufgehoben werden. Bei Anrufen den
   lautlosen Push erhalten, bei stummen Messenger-Chats neue Hinweise
   für diesen Benutzer unterdrücken. Bei gemeinsamem Echo für neue
   Messenger-Ansagen nur sprechen, wenn alle betroffenen Empfänger
   eindeutig feststehen, berechtigt und ungemutet sind. Sonst bleibt
   das Gerät still. Eine persönliche Freigabe gilt nie für den Haushalt.
4. Erst danach Text gemäß Datenschutzoptionen bilden und für erlaubte
   Echo-Ziele den Pegel berechnen. Ohne aktivierten Plan bleibt auch bei
   einer nächtlichen Ausnahme der Gerätepegel bestehen. Dies beim
   Einrichten der Ausnahme ausdrücklich anzeigen.

Beispiel für die spätere Messenger-Anbindung. „Matrix → immer melden“
erlaubt nachts einen Hinweis auf bereits freigegebenen Kanälen. Ein
bestimmter Matrix-Chat mit „Nur Handy“ erbt diese Ausnahme nicht.
Um 23 Uhr bleibt er bei einem Fenster von 22 bis 07 Uhr still, mittags
erhält nur das berechtigte Telefon Text. Ein stummer Chat bleibt stumm.

**Grenze des heutigen Umfangs**

Es gibt im untersuchten Ansagepfad keinen automatischen Echo-Versand
für beliebige Matrix-Chats. Eine Regel allein erzeugt ihn nicht.
Zuerst Anrufe und Xplora anbinden. Für Matrix später einen separaten,
standardmäßig inaktiven Eingang für neue, deduplizierte Nachrichten mit
Empfängerprüfung und neutralem Hinweis vorsehen. Keine historischen
Nachrichten beim Verbinden vorlesen. Haushaltsregeln in den Entry-Optionen
speichern, persönliche Stummschaltungen weiter aus dem vorhandenen Store
lesen. Keine zweite Liste stummer Chats und keine Regel für private Chats
in einem für andere Benutzer sichtbaren Auswahlmenü offenlegen.

## Lautstärke setzen und zurückstellen

[Home Assistant](https://www.home-assistant.io/integrations/media_player/)
bietet `media_player.volume_set` mit `volume_level` von 0 bis 1.
Stufe 6 entspricht 0,6. Im geprüften Alexa Media Player v5.25.0 reicht
[`notify.py`](https://github.com/alandtse/alexa_media_player/blob/v5.25.0/custom_components/alexa_media/notify.py)
bei Ansagen unter anderem Ziele, Methode und Warteschlangenverzögerung
weiter. Ein temporärer Pegel fehlt.
[`media_player.py`](https://github.com/alandtse/alexa_media_player/blob/v5.25.0/custom_components/alexa_media/media_player.py)
kann den Gerätepegel separat setzen und lokal aktualisieren, teils
während der Cloud-Auftrag noch läuft. Der gespeicherte Vorwert allein
bewirkt keine automatische Rückkehr nach einer Ansage.

**Vorgeschlagener Ablauf je Einzelgerät**

1. Ziele deduplizieren. Bei ausgeschaltetem Plan den bisherigen Versand
   beibehalten. Sonst pro physischem Gerät eine Sperre verwenden, auch
   für die Hörprobe. Verschiedene Geräte begrenzt parallel behandeln.
   Veraltete Anrufe verwerfen, bei Nachrichtenserien die Warteschlange
   begrenzen und zu einem neutralen Hinweis zusammenfassen.
2. Unter der Sperre Berechtigung, Ruhe, Sitzungsstatus und Gerätezustand
   erneut prüfen. Nur bei verfügbarem, inaktivem Einzelgerät mit
   `VOLUME_SET`, bekanntem gültigem Ausgangswert und eindeutigem
   Stummschaltstatus schreiben. Bei stumm, Pegel null, bekanntem DND
   oder Nichterreichbarkeit auslassen. Bei Musik, Gruppen, unklarem
   Zustand oder fehlender Unterstützung im aktiven Plan Echo auslassen,
   damit keine unerwartet laute Ansage erfolgt. Push bleibt unabhängig.
   Im Formular diese Einschränkung nennen.
3. Ausgangspegel ohne Rundung merken. Bei gleichem Sollwert direkt
   ansagen. Sonst Zustandsbeobachtung vor dem Setzen anmelden,
   `volume_set` abwarten und das Erreichen des Zielwerts mit kurzer
   Frist prüfen. Ein lokales Update ist nur ein Indiz. Bei Zeitüberschreitung
   keine Ansage auf Verdacht. Auch bei unklarem Ausgang des Schreibens
   die Wiederherstellung prüfen.
4. Direkt vor `notify` erneut prüfen, ob die Ansage noch zulässig ist.
   Vorhandene Dienstwahl und Schutz privater Fehler beibehalten.
   Generische Ziele einzeln adressieren, damit die Pegel getrennt bleiben.
   Dienstabschluss abwarten, danach eine begrenzte Sprechdauer einplanen.
   Ein Wechsel von `playing` zu `idle` kann auch fremde Wiedergabe betreffen.
5. In `finally` nur zurückstellen, wenn tatsächlich ein Schreibversuch
   erfolgte, das Gerät noch den eigenen Sollwert zeigt und inzwischen
   keine fremde Pegeländerung, Stummschaltung oder neue Wiedergabe
   beobachtet wurde. Auch ein zwischenzeitliches Wegdrehen und Zurückdrehen
   zählt. Abweichungen durch Geräterundung vorab prüfen. Bei unklarer
   Zuordnung den aktuellen Wert bewahren. Rückkehr mit Frist prüfen,
   Listener entfernen und Sperre lösen. Beim Entladen neue Aufträge
   stoppen und laufende Aufräumarbeiten begrenzt abwarten.

**Zeitbudget als Versuchswert, bisher ohne Gerätemessung**

Bei geändertem Pegel entstehen zwei zusätzliche Schreibaufträge je Echo.
Zunächst bis zu 2 Sekunden für das Setzen einschließlich Zustandsabgleich,
bis zu 3 Sekunden für den Notify-Aufruf und bis zu 2 Sekunden für die
Rückkehr vorsehen. Nach erfolgreicher Übergabe als erste Näherung
2 Sekunden für Warteschlange und Gong plus eine Sekunde je angefangene
12 Zeichen ansetzen, höchstens 30 Sekunden insgesamt für diese Wartephase.
Bei 60 Zeichen ergibt das 7 Sekunden Wartezeit und mit den drei Fristen
bis zu 14 Sekunden Belegung ab Sperrerwerb. Die Verzögerung bis zum
ersten Ton separat messen. Push und Klingeln warten darauf nicht.

Zu frühes Zurückstellen verändert die letzten Worte, zu spätes unter
Umständen schon die nächste Musikwiedergabe. Späte Cloud-Befehle,
Verbindungsabbruch und HA-Neustart können den Pegel verändert lassen.
Bei fehlender Bestätigung keine blinden Wiederholungen und nach einem
Neustart keinen alten Wert erzwingen. Nur anonyme Fehlerzähler und
bereinigte Fehler über `privacy.redact_sensitive_text` vorsehen.
Keine Inhalte oder Gerätekennungen in Logs, Bus-Ereignissen oder Diagnose.
Auch den bisherigen Fehlerpfad für nicht private Ansagen vor Wiederverwendung
prüfen.

**Gerätefälle für die Freigabe**

Bei laufender Musik weder pausieren noch Wiedergabelisten rekonstruieren.
Gruppen und gleichzeitig ausgewählte Mitglieder können doppelt sprechen
oder verschiedene Pegel haben. Bei unklarer Mitgliedschaft die betroffenen
Ziele ausschließen. Bei Echo Show zusätzlich prüfen, ob Text sichtbar
bleibt, wie laut der Gong ist und wie „Bitte nicht stören“ wirkt.
Die Standardmethode `all` im Alexa-Adapter ist ein Grund, die Anzeige
beim Datenschutztest ausdrücklich einzubeziehen.

## Was sich von anderen Lösungen übernehmen lässt

| Vorbild | Beobachtung und Entscheidung |
| --- | --- |
| [Alexa Adaptive Volume](https://digprjsurvey.amazon.com/csad/help/node/TLQpCWtJ6O5QvhPxv9) | Alexa passt Antworten an Umgebungsgeräusche an. Das belegt keine Pegelsteuerung für fremde Ansagen. Keine automatische Anhebung am Abend einplanen. |
| [Google Home und Nest](https://support.google.com/googlehome/answer/7072489) | Der Nachtmodus begrenzt die maximale Lautstärke. Ein verständlicher Zeitplan passt gut. Für den gewünschten Verlauf ergänzen wir Stundenstufen und eine Untergrenze. |
| [Sonos Night Sound](https://support.sonos.com/en-ie/article/reduce-loud-tv-audio-with-night-sound) | Bei TV-Ton werden Spitzen abgeschwächt und leisere Passagen angehoben. Für verständliche Sprache sinnvoll, über einen einzelnen Echo-Pegel lässt sich diese Dynamikbearbeitung nicht nachbilden. |
| [HA-Blueprint für Sonos-TTS](https://community.home-assistant.io/t/script-for-sonos-speakers-to-do-text-to-speech-and-handle-typical-oddities/424842) | Zustand sichern und anschließend wiederherstellen. Für Echo nur den selbst veränderten Pegel übernehmen. Die Sonos-Gruppenlogik ist gerätespezifisch. |
| [Apple Fokus](https://support.apple.com/guide/iphone/allow-or-silence-notifications-for-a-focus-iph21d43af5b/ios) | Ausnahmen nach Personen und Apps passen zu Kontakten und Messengern. Eine gemeinsame Liste hält die Standardansicht klein. |

### Sinnvolle Erweiterungen in dieser Reihenfolge

1. **Hörprobe** auf einem gewählten Einzelgerät nach bewusster Bestätigung
   mit lokalisiertem neutralem Beispielsatz und Hinweis auf Amazon.
   Während der Ruhezeit nur die berechnete Vorschau anzeigen.
2. **Dringlichkeit** aus der Ereignisart ableiten. Eine später angebundene
   Türklingel könnte eine Stufe über Chat liegen, höchstens beim Tageswert.
   Keine Umgehung der Ruhezeit und keine Inhaltsanalyse.
3. **Raumbelegung** mit expliziter Zuordnung zu vorhandenen lokalen
   Anwesenheitssensoren. Nur belegte Räume ansprechen, bei unbekanntem
   Zustand das zugeordnete Ziel überspringen.
4. **Umgebungspegel und Einblenden** zurückstellen. Allenfalls einen
   vorhandenen lokalen Schallpegelwert verwenden, keine Tonaufnahmen.
   Mehrere Cloud-Schreibbefehle zum Einblenden erhöhen die Latenz und
   können die ersten Silben verschlucken.

## Umsetzung und Abnahme

Jeder Schritt ist als eigenes kleines Folgepaket gedacht.

1. **Zeitfunktion und Optionen.** Reine Berechnung mit injizierter
   Ortszeit, Validierung, Übersetzungen und Vorschau. Tests für Altbestand
   ohne neue Schlüssel, Speichern und Abbrechen, Werte 1 und 10, Minimum
   über Tageswert, gleiche Pegel, unvollständige Zeiten, Mitternacht und
   beide Zeitumstellungen. Für das Diagramm gilt folgende Prüftabelle.

   | Ortszeit | 06:59 | 07:00 | 17:59 | 18:00 | 19:00 | 20:00 | 21:59 | 22:00 |
   | --- | --- | --- | --- | --- | --- | --- | --- | --- |
   | Erwartung | still | 6 | 6 | 5 | 4 | 3 | 3 | still |

2. **Einzelgerät im Test.** HA-Dienste simulieren. Reihenfolge
   Setzen → Ansage → Rückkehr, identischen Zielwert, generischen Dienst,
   fehlende Zustände, Musik, Gruppen, manuelles Drehen, parallele Ansagen,
   verspätete Updates, Abbruch, Timeout und Entladen prüfen. Bei Fehlern
   darf kein zweiter Versand entstehen. Keine Inhalte in Fehlerausgaben.
3. **Automatische Ansagen anbinden.** Erst Anruf und Konferenz, dann
   Xplora. Tests für Annahme während des Setzens, gemischte Stationsruhe,
   Fensterwechsel beim Warten, anonymisierte Texte, mehrere Geräte,
   unveränderten Push und unverändertes manuelles Vorlesen. Ohne Plan
   muss die Zahl zusätzlicher Lautstärkeaufrufe null sein.
4. **Freigabe durch Gerätetests.** In einer separat freigegebenen
   Testumgebung je Modell kurze und lange neutrale Texte wiederholt
   prüfen. Zeit bis zum ersten Ton, tatsächliches Ende, Rückkehr und
   Fehlversuche erfassen. Auch Echo Show, DND, Musikstart, Gruppen und
   Netzabbruch prüfen. Bei abgeschnittenen Worten, überschriebenen
   Benutzereingriffen oder unzuverlässiger Rückkehr im Normalbetrieb
   die betreffende Gerätekonstellation nicht freigeben.
5. **Ausnahmen separat ergänzen.** Regeln je Kanal vor der bisherigen
   gemeinsamen Xplora-Zeitsperre auswerten. Tests für Vorrang, Löschung,
   abgelaufene Mutes, fehlende Rechte, leere Push-Ziele, Text ohne
   Anhang, zwei Benutzer mit verschiedenen Mutes und unveränderte
   Ereignisse. Matrix erst mit eigenem geprüften Eingang anbieten.
