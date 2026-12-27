# Konzept: Entitäten mit einem befreundeten Haus teilen

Stand 25.12.2026 · Ideen von Jan (Brainstorm 50da83cc, Urlaubsvertretung vom 25.12.) · Ziel: 1.2.0 · am 25.12. freigegeben

**Kurz:** Ein Haus gibt einem befreundeten Haus einzelne Messwerte und Melder frei. Dort erscheinen sie als ein Gerät mit dem Namen des Freundes. 1.2.0 kann nur ansehen, nicht steuern. Am Anfang ist nichts freigegeben.

## 1. So läuft es ab

**Oma:** Bei Oma öffnet ein Admin *Einstellungen → Haus → Entitäten teilen*:

```text
1. Freund wählen     [ Haus der Kinder ▾ ]
2. Auswählen         [x] Temperatur Wohnzimmer
                     [x] Fenster Küche
                     [x] Rauchmelder Flur
   Freigeben bis     [ leer = unbegrenzt ]
3. Speichern
```

Bei den Kindern erscheint das Gerät „Oma“ mit drei Entitäten. Sie sind in Dashboards und Automationen nutzbar, in Assist erst nach eigener Freigabe (Abschnitt 5).

**Urlaubsvertretung:** Eine Familie gibt dem Nachbarn Wassermelder, Fenster, Temperatur und Bodenfeuchte frei, „bis 10.01.“. Danach endet die Freigabe von selbst.

Es geht nur mit **gemeinsamen Freunden** des Haushalts, die ein eigenes Home Assistant haben. Solche Freunde kann schon heute nur ein Admin anlegen. Die Entitäten sehen im anderen Haus alle Benutzer, darauf weist das Formular hin. Auch Fenster und Bewegung verraten, ob jemand zu Hause ist.

## 2. Was übertragen wird

| Wird gesendet | Wird nie gesendet |
| --- | --- |
| Anzeigename, Zustand, Einheit, Geräteklasse, Art des Messwerts (für Statistiken), zufällig wirkende Kennung, Enddatum | Entitäts-ID, Bereich, Gerät, Hersteller, Seriennummer, Standort, Benutzer, Bilder, Verlauf und alle übrigen Attribute |

Erlaubt sind `binary_sensor` und `sensor` mit **Zahlenwert**. Textsensoren bleiben draußen: Sie können beliebige private Inhalte enthalten, und fremder Text könnte über Assist bei einer KI landen. Hat ein Sensor keinen Anzeigenamen, heißt er drüben „Sensor“, denn sonst würde Home Assistant den Namen aus der Entitäts-ID bilden.

| Ereignis | Folge im anderen Haus |
| --- | --- |
| Freigabe entzogen, Entität gelöscht | Die Spiegel-Entität verschwindet. |
| Entität ohne feste Kennung verschwindet, eine andere übernimmt ihre ID | Die andere wird nicht übertragen. Sie muss neu ausgewählt werden. |
| Entität umbenannt | Der Name ändert sich, die Entitäts-ID bleibt. |
| Entität im Ursprungshaus nicht verfügbar | Der Spiegel ist ebenfalls nicht verfügbar. |
| Enddatum erreicht, Freund entfernt | Gerät und Entitäten verschwinden. |

Bereits aufgezeichnete Werte bleiben im Verlauf des anderen Hauses, sie lassen sich nicht zurückholen. Automationen mit verschwundenen Entitäten laufen dort ins Leere. Bei einer neuen Freigabe derselben Entität an denselben Freund kommt sie mit der alten ID zurück.

**Enddatum:** Es gilt bis zum Ende des Tages im freigebenden Haus und steht in jeder Nachricht. Beide Häuser prüfen es selbst, der Empfänger merkt es sich über einen Neustart hinweg. So endet die Freigabe auch, wenn das andere Haus gerade offline ist.

## 3. Verbindung und Alter der Werte

**Abweichung vom Vorschlag:** `poll_signals` und der Online-Status passen hier nicht. Das Abholen gibt es nur für den alten fest eingerichteten Partner, bei Freunden wird es abgelehnt. Der Online-Status wird in der Gegenrichtung gemessen und zeigt „unsichtbare“ Häuser als offline.

Einfacher ist: Das freigebende Haus schickt über das vorhandene `remote_signal` immer die **ganze Liste** mit einer einzigen neuen Aktion. Was nicht mehr darin steht, wird entfernt. Eine verlorene Nachricht gleicht die nächste aus. Jede Liste trägt ihre Sendezeit, damit eine verspätete alte nichts zurückholt. Ein Widerruf gilt sofort, nicht erst nach dem Neuladen.

| Lage | Verhalten |
| --- | --- |
| Normalbetrieb | Senden bei Änderung, spätestens alle 5 Minuten |
| 15 Minuten nichts gehört | Alle Spiegel dieses Freundes sind nicht verfügbar |
| Neustart beim Empfänger | Nicht verfügbar bis zur nächsten Liste. Sein vorhandener Ping beim Start löst sie meist sofort aus, sonst kommt sie nach höchstens 5 Minuten. |
| Nur ein Haus erreichbar | Es zählt nur, ob der **Empfänger** von außen erreichbar ist. Ist er es nicht, kommen keine Werte an. |
| Ältere Version drüben | Sie lehnt die Aktion ab. Nichts geht kaputt, das Formular meldet „Der Freund braucht ein Update“. |

**Rauchmelder:** Das ersetzt **kein Alarmsystem**. Fällt Strom, Internet oder ein Home Assistant aus, kommt nichts an, und das fällt erst nach bis zu 15 Minuten auf. Laute Handy-Meldungen kann das Großeltern-Netz, auch das ist kein zertifizierter Alarm.

## 4. Drosselung und Grenzen

- Melder (an/aus) gehen innerhalb etwa einer Sekunde raus, höchstens alle 5 Sekunden.
- Messwerte gehen höchstens einmal pro Minute raus, gebündelt. Meldet sich dazwischen ein Melder, enthält die Liste noch die alten Messwerte.
- Der Empfänger nimmt höchstens 4 Listen in 15 Sekunden an und höchstens **150 neue Entitäten je Freund und Tag**. Darüber hinaus werden nur die neuen abgelehnt, entzogene Entitäten verschwinden trotzdem. Home Assistant merkt sich jede gelöschte Entität, ohne Grenze könnte ein böswilliger Freund die Registry füllen. Ständig wechselnde Werte kann er innerhalb dieser Grenzen weiter schicken, das bläht die Datenbank auf. Dagegen hilft, das Gerät zu deaktivieren oder den Freund zu entfernen.
- Höchstens **50 Entitäten** je Freund. Eine Liste hat dann grob 12 KB, bei Messwerten im Minutentakt sind das unter 20 MB am Tag.

## 5. Sicherheit

**Schlimmstenfalls** kann ein böswilliger oder übernommener Freund:

- falsche Werte schicken, etwa „kein Wasser“. Deshalb nie Türen oder Alarme allein davon abhängig machen;
- bis zu 50 Entitäten mit unpassenden Namen anlegen, höchstens 150 neue am Tag, und mitlesen, was ihm freigegeben ist.

Er kann **nicht** steuern, nichts weiter auslesen, sich selbst nichts freigeben und keine eigenen Entitäten des Hauses verändern.

Der Empfänger prüft jede Nachricht streng: Geheimnis der Freundschaft, gemeinsamer Freund, Größe, Anzahl, nur die zwei Arten, endliche Zahlen, bekannte Geräteklassen mit passender Einheit, Namen mit höchstens 40 Zeichen, nur Buchstaben, Ziffern, Leerzeichen und `- . , ( )`. Fehlerhafte oder zu schnelle Nachrichten lehnt er ab. Namen und Werte stehen weder im Log noch in der Diagnose.

**Assist:** Home Assistant gibt neue Temperatur-, Feuchte-, Fenster-, Tür- und Bewegungsmelder von selbst für Assist frei. Bei Spiegeln schalten wir das beim Anlegen ab, im anderen Haus kann ein Admin sie danach einzeln freigeben. Restrisiko: Auch ein kurzer Name ist fremder Text, den eine KI dann mitliest.

Wer nichts empfangen will, deaktiviert das Gerät in Home Assistant. Dafür braucht es keine weitere Option.

## 6. Sofort an oder erst aus?

**Sofort an.** Die Quality Scale will nur seltene oder unruhige Entitäten ausgeschaltet haben. Hier hat ein Mensch jede einzeln ausgesucht, Menge und Tempo sind begrenzt. Dafür ist eine andere Regel neu zu erfüllen: Bisher gibt es nur ein Gerät (`stale-devices` ist ausgenommen), künftig müssen Geräte von Freunden sauber verschwinden.

## 7. Aufwand

| Paket | Inhalt | Dateien |
| --- | --- | --- |
| **1. Empfangen** | Prüfung, Gerät und Spiegel, Ablauf, Aufräumen | neu `shared_entities.py`; `session/remote_link.py`, `sensor.py`, `binary_sensor.py` |
| **2. Freigeben** | Formular, Senden, Drosselung, Enddatum | `shared_entities.py`, `config_flow.py`, `__init__.py`, Übersetzungen |
| **3. Abschluss** | Test mit zwei Häusern, Doku DE/EN, Quality Scale | Tests, README/Wiki, `quality_scale.yaml` |

- **Enddatum:** ein Feld, eine Prüfung je Haus und ein kleiner Speicher beim Empfänger, also wenig zusätzlich. Nachgerüstet würde eine ältere Version drüben das Datum nicht kennen.
- **Tests:** kaputte Nachrichten, Entzug, Umbenennen, Ablauf (auch offline und nach Neustart), Funkstille, ältere Gegenseite, Drosselung.
- **Kartenumbau:** keine Überschneidung, die Auswahl liegt im Optionsfluss und die Karte bleibt unverändert.
- **Speicherort:** Die Auswahl gehört in die Optionen, nicht in den Freundesspeicher. Ältere Versionen verwerfen Freunde mit einem unbekannten Feld, ein Zurückgehen auf 1.1 könnte also Freunde kosten.
- **Nachteil:** Speichern lädt die Integration neu, wie bei den anderen Optionen. Laufende Gespräche enden dabei.

## 8. Entscheidungen

Jan hat am 25.12.2026 alle drei Empfehlungen angenommen.

1. **Erscheinen die Entitäten beim Freund ohne Rückfrage?** Empfehlung: ja, sofort und eingeschaltet. Alternative: Der Empfänger bestätigt einmal je Freund, das ist sicherer, aber ein Schritt mehr.
2. **„Freigeben bis“ schon in 1.2.0?** Empfehlung: ja, ein optionales Datum je Freund.
3. **Textsensoren weglassen?** Empfehlung: ja, vorerst nur Zahlen und Melder. Dann fehlt zum Beispiel „Waschmaschine: Schleudern“.

## Ausblick (nicht in 1.2.0)

- **Steuern** von Licht, Rollläden und Bewässerung, einzeln freigegeben, mit Prüfung und Logbuch im eigenen Haus.
- Schlösser, Tore und Alarmanlagen, wenn überhaupt, nur mit Bestätigung im eigenen Haus. Kamerabilder und fertige Vorlagen („Oma“, „Urlaub“).
- **Dateien** zwischen zwei Häusern (Brainstorm 2241d1ca): eigenes Thema über dieselbe Freundschaft, der Empfänger bestätigt jede Datei.
