# Konzept: Entitäten mit einem befreundeten Haus teilen

Stand 30.12.2026 · Entwurf für #786 aufbauend auf #781, #783 und #785

**Ab Werk ist nichts freigegeben.** Ein Admin kann einem gemeinsamen Freund einzelne Zustände zeigen und für ausgewählte Geräte zusätzlich die Bedienung erlauben. Die Freigabe gilt pro Freund. Das empfangende Haus entscheidet getrennt über Automationen und Sprachassistenten.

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

Messwerte kommen von `binary_sensor` und `sensor` mit **Zahlenwert**. Textsensoren können beliebige private Inhalte enthalten und bleiben ausgeschlossen. Geräte aus Abschnitt 6 erscheinen ohne Schaltrecht als Binärsensoren. Listen mit Bedienelementen enthalten zusätzlich eine zufällige Sitzungskennung. Nur die beiden Integrationen benötigen sie.

| Ereignis | Folge im anderen Haus |
| --- | --- |
| Freigabe entzogen, Entität gelöscht | Die Spiegel-Entität verschwindet. |
| Entität umbenannt | Der Name ändert sich, die Entitäts-ID bleibt. |
| Entität im Ursprungshaus nicht verfügbar | Der Spiegel ist ebenfalls nicht verfügbar. |
| Enddatum erreicht, Freund entfernt | Gerät und Entitäten verschwinden. |

Bereits aufgezeichnete Werte bleiben im Verlauf des anderen Hauses, sie lassen sich nicht zurückholen. Automationen mit verschwundenen Entitäten laufen dort ins Leere. Bei einer neuen Freigabe derselben Entität an denselben Freund kommt sie mit der alten ID zurück.

**Enddatum:** Es gilt bis zum Ende des Tages im freigebenden Haus und steht in jeder Zustandsliste. Beide Häuser prüfen es selbst, der Empfänger merkt es sich über einen Neustart hinweg. So endet die Freigabe auch, wenn das andere Haus gerade offline ist.

## 3. Verbindung und Alter der Werte

**Abweichung vom Vorschlag:** `poll_signals` und der Online-Status passen hier nicht. Das Abholen gibt es nur für den alten fest eingerichteten Partner, bei Freunden wird es abgelehnt. Der Online-Status wird in der Gegenrichtung gemessen und zeigt „unsichtbare“ Häuser als offline.

Das freigebende Haus schickt über `remote_signal` mit der Aktion `shared_entities` immer die **ganze Liste**. Was nicht mehr darin steht, wird entfernt. Eine verlorene Nachricht gleicht die nächste aus.

| Lage | Verhalten |
| --- | --- |
| Normalbetrieb | Senden bei Änderung, spätestens alle 5 Minuten |
| 15 Minuten nichts gehört | Alle Spiegel dieses Freundes sind nicht verfügbar |
| Neustart beim Empfänger | Nicht verfügbar bis zur nächsten Liste. Sein vorhandener Ping beim Start löst sie meist sofort aus, sonst kommt sie nach höchstens 5 Minuten. |
| Nur ein Haus erreichbar | Für Zustände muss der Empfänger erreichbar sein. Befehle brauchen auch den Rückweg. |
| Ältere Version drüben | Unterstützt das andere Haus Zustandslisten, aber keine Schaltbefehle, erhält es weiterhin nur Zustände. Fehlt die Listenfunktion ganz, meldet das Formular den Updatebedarf. |

**Rauchmelder:** Das ersetzt **kein Alarmsystem**. Fällt Strom, Internet oder ein Home Assistant aus, kommt nichts an, und das fällt erst nach bis zu 15 Minuten auf. Laute Handy-Meldungen kann das Großeltern-Netz, auch das ist kein zertifizierter Alarm.

## 4. Drosselung und Grenzen

- Melder (an/aus) gehen innerhalb etwa einer Sekunde raus, höchstens alle 5 Sekunden.
- Messwerte gehen höchstens einmal pro Minute raus, gebündelt.
- Höchstens **50 Entitäten** je Freund. Eine Liste hat dann grob 12 KB, bei Messwerten im Minutentakt sind das unter 20 MB am Tag.

## 5. Sicherheit

Ein kompromittierter Freund kann falsche Werte schicken, bis zu 50 Spiegel mit irreführenden Namen anlegen und jedes ausdrücklich zur Bedienung freigegebene Gerät schalten. Deshalb nie Türen oder Alarme allein von fremden Werten abhängig machen. Nur Geräte auswählen, die sich auch bei Abwesenheit gefahrlos bedienen lassen. Auch lokale Automationen können auf eine Schalthandlung reagieren.

Der Empfänger prüft die Freundschaft, Größe und Anzahl, endliche Zahlen, erlaubte Zustände, bekannte Geräteklassen und passende Einheiten. Namen dürfen höchstens 40 Zeichen aus Buchstaben, Ziffern, Leerzeichen und `- . , ( )` enthalten. Fehlerhafte oder zu schnelle Nachrichten lehnt er ab.

**Assist:** Home Assistant gibt neue Temperatur-, Feuchte-, Fenster-, Tür- und Bewegungsmelder von selbst für Assist frei. Bei Spiegeln schalten wir das beim Anlegen ab, im anderen Haus kann ein Admin sie danach einzeln freigeben. Restrisiko: Auch ein kurzer Name ist fremder Text, den eine KI dann mitliest.

Wer nichts empfangen will, deaktiviert das Gerät in Home Assistant. Dafür braucht es keine weitere Option.

## 6. Schalten mit zwei getrennten Freigaben

Im Ursprungshaus wählt ein Admin unter **Entitäten teilen** zuerst den Freund und die sichtbaren Zustände. Eine zweite, anfangs leere Auswahl mit Warnung erlaubt die Bedienung einzelner Geräte aus dieser Liste. Die Optionen enthalten dafür die stabilen Registry-Kennungen. Ein Gerät, das eine alte Entitäts-ID übernimmt, erbt keine Rechte. Das Formular prüft beim Speichern die Registry-Kennung jeder ausgewählten Quelle. Bei einem vorübergehenden Ausfall bleibt eine bestehende Schaltfreigabe sichtbar und widerrufbar.

Unregistrierte Geräte, empfangene Spiegel und erkennbare Gruppen sind ausgeschlossen. Die Prüfung umfasst die HA-Plattform `group`, die Merkmale `is_group` und `is_hue_group`, Mitgliederlisten in `entity_id` und bei Homematic IP Cloud die Zuordnung zu einem physischen Gerät. Andere Integrationen können Gruppen ohne erkennbare Merkmale anbieten. Der Admin muss deshalb prüfen, dass jede Auswahl genau ein Gerät bedient.

| Quelle | Spiegel bei Schaltfreigabe | Erlaubte Befehle |
| --- | --- | --- |
| `light`, `switch`, `input_boolean`, `fan` | `switch` | `on`, `off` |
| `cover` außer `door`, `garage`, `gate` | `cover` | Je nach gemeldeter Funktion `open`, `close`, `stop` |

Im Empfangshaus erscheinen die Bedienelemente in der Liste und auf den Kacheln im Chat. Der WebSocket-Befehl `friends/control` verlangt Lese- und Schaltrechte für den lokalen Spiegel. Für Abdeckungen überträgt das Ursprungshaus die unterstützten Aktionen. Beide Häuser prüfen die Aktion, das Ursprungshaus zusätzlich unmittelbar vor dem Dienstaufruf. Erst eine eigene Auswahl des empfangenden Admins unter **Entitäten teilen** erlaubt HA-Aktionen und Automationen. Diese Zustimmung gilt pro Freund, Schlüssel und Spiegeldomäne. Beim Wechsel zwischen Schalter und Abdeckung ist eine neue Zustimmung nötig. Sprachassistenten brauchen zusätzlich die übliche Freigabe in Home Assistant.

## 7. Prüfung im Ursprungshaus

1. Die Verbindungsprüfung meldet die Unterstützung von Schaltbefehlen. Fehlt die Unterstützung, fragt der Sender nach fünf Minuten beim nächsten Versand erneut nach. Die Zustandsliste übermittelt dann die aktuelle Sitzungskennung. Die Kennung wechselt beim Neuladen und wird im Empfangshaus nur im Speicher gehalten.
2. `shared_control` verwendet dieselbe authentifizierte Verbindung. Nur ein eindeutig zugeordneter gemeinsamer HA-Freund darf Befehle senden. Der Befehl enthält die Sitzung, einen undurchsichtigen Schlüssel, die Aktion, einen Zeitstempel und einen zufälligen Einmalwert. Fremde Entitäts-IDs und zusätzliche Dienstdaten sind ausgeschlossen.
3. Das Ursprungshaus akzeptiert maximal 30 Sekunden Uhrabweichung und zehn neue Anfragen je Freund und Minute. Es merkt sich Einmalwerte für das gesamte Zeitfenster vor dem ersten asynchronen Dienstaufruf. Befehle kommen nie in die Warteschlange.
4. Vor jedem Aufruf prüft das Haus die aktuelle Freigabe, Frist, Registry-Kennung, Verfügbarkeit, Domäne, Geräteklasse einschließlich ursprünglicher Klasse und die erlaubte Aktion. Der lokale Dienst erhält ausschließlich die vor Ort ermittelte Entitäts-ID. Ein Widerruf sperrt neue Befehle sofort. Ab Beginn des Entladens bleiben Befehle bis zum erneuten Laden gesperrt, auch wenn eine Plattform beim Entladen scheitert.
5. Das Logbuch löst die Freundeskennung beim Anzeigen zum lokalen Namen auf. Das Ereignis enthält nur die lokale Freundeskennung, die geprüfte Aktion, das Ergebnis und gegebenenfalls das lokale Ziel. Namen, Zugangsdaten und Fehlertexte fremder Dienste bleiben aus dem normalen Log.
6. Nur die nächste Zustandsmeldung aktualisiert die Anzeige. Eine fehlende Bestätigung führt zu einem Fehlerhinweis. Nach dem Widerruf des Schaltrechts ersetzt ein Binärsensor den Schalter oder die Abdeckung, sofern die Zustandsfreigabe bestehen bleibt.

## 8. Lebenszyklus und Tests

Die Auswahl liegt in den Integrationsoptionen. Der private Speicher für Zustandslisten enthält Metadaten ohne Messwerte. Beim Neustart sind die Spiegel bis zur ersten neuen Liste nicht verfügbar. Das Speichern der Optionen lädt die Integration neu und beendet laufende Gespräche.

`test_shared_entities.py` prüft die Verbindung über die HA-Empfangsansicht, Schaltrechte, abgelehnte Anfragen, Wiederholungen, Drosselung, Geräteklassenwechsel, Umbenennen, Ablauf und Widerruf. `ui.test.mjs` prüft Bedienelemente, Tastatur, Fehlermeldung und Zustandsrückmeldung.

## Ausblick

- **Dateien** zwischen zwei Häusern (Brainstorm 2241d1ca): eigenes Thema über dieselbe Freundschaft, der Empfänger bestätigt jede Datei.
