# Entwurf: Der Anruf, der das Haus kennt

Stand 25.12.2026. Nur ein Entwurf, gebaut ist noch nichts.

## Ziel

Klingelt es, zeigt die Karte neben dem Namen passende Infos aus Home Assistant und wenige
Knöpfe. Ruft die Schule an, steht dort zum Beispiel, wo das Kind ist und wie voll der Akku
seiner Uhr ist. **Von selbst wird nichts ausgelöst**, und der Anrufer erfährt nichts davon.

![Handy hell: Schule, Paketdienst mit Bestätigung, Einrichtung](konzept/anruf-handy-hell.png)

![Handy dunkel: Schule, Paketdienst mit Bestätigung, Einrichtung](konzept/anruf-handy-dunkel.png)

| Wandtablet hell | Wandtablet dunkel |
|---|---|
| ![Schule, Standort ausgeblendet, hell](konzept/anruf-tablet-schule-hell.png) | ![Schule, Standort ausgeblendet, dunkel](konzept/anruf-tablet-schule-dunkel.png) |
| ![Paketdienst, hell](konzept/anruf-tablet-paketdienst-hell.png) | ![Paketdienst, dunkel](konzept/anruf-tablet-paketdienst-dunkel.png) |
| ![Einrichtung, hell](konzept/anruf-tablet-einrichtung-hell.png) | ![Einrichtung, dunkel](konzept/anruf-tablet-einrichtung-dunkel.png) |

Namen, Nummern und Bilder sind erfunden. Beim Paketdienst ist das Wandtablet für die Garage
freigegeben, bei der Schule nicht für den Standort.

## Ablauf

1. Der Anruf erscheint sofort wie heute, mit **Annehmen** und **Ablehnen** direkt unter dem Namen.
   Diese Knöpfe verrutschen nie, auch wenn später Infos dazukommen.
2. Erst danach fragt die Karte die Infos ab. Jede hat höchstens 3 Sekunden Zeit. Was nicht
   rechtzeitig kommt, steht als „nicht verfügbar“ da.
3. Jede Info nennt ihr Alter („Stand vor 4 Minuten“). Ein alter Standort wirkt sonst wie ein neuer.
4. Die Knöpfe bleiben im Gespräch und bis 2 Minuten danach sichtbar. Ein Knopf, der selbst
   anruft, geht erst nach dem Gespräch.
5. Tür, Schloss und Garage fragen immer ein zweites Mal nach und zeigen dabei, falls
   eingerichtet, das Kamerabild. Die Rückfrage verfällt nach 20 Sekunden.

Passt keine Regel, sieht der Anruf aus wie heute.

## Welche Regel gilt

| Anruf | Erkannt an | Wie sicher ist das? |
|---|---|---|
| Festnetz | Rufnummer, verglichen mit dem Telefonbuch | **Fälschbar** |
| Freunde | Verbindung mit eigenem Schlüssel | verlässlich |
| Im Haus | angemeldete Station | verlässlich |
| Raum-Code | selbst gewählter Name | unsicher, zählt als „Unbekannt“ |
| Nummer unbekannt oder unterdrückt | kein Treffer | eigene Regel „Unbekannte Nummer“ |

Die genaueste Regel gewinnt: Kontakt, dann Gruppe, dann „Unbekannt“. Mehrere Regeln werden nicht
gemischt.

## Einstellungen

Neue Seite **Infos beim Anruf** in den Optionen der Integration, nur für Administratoren. Höchstens
20 Regeln. Je Regel:

| Feld | Inhalt |
|---|---|
| Wer ruft an? | Kontakte, Freunde, Stationen oder „Unbekannte Nummer“. Mehrere bilden eine Gruppe. |
| Wer sieht das? | Benutzer. Ab Werk leer, dann sieht es niemand. |
| Infos (höchstens 4) | siehe unten |
| Knöpfe (höchstens 3) | siehe unten |
| Standort, Tür und Garage zeigen auf | Geräte mit ausdrücklicher Freigabe. Ab Werk keines. |

Eine Vorschau zeigt die Regel, ohne dass es klingelt. Knöpfe lösen dort nichts aus.

**Infos:** Zustand einer Entität · Person oder Standort · Akku · Kamerabild · nächster Termin aus einem
Kalender · Schulzeit der Xplora-Uhr · letzter Kontakt aus dem Anrufbuch.

**Knöpfe:** Licht oder Schalter · Szene oder Skript · Tür, Schloss oder Garage · jemandem Bescheid geben ·
zurückrufen oder eine andere Nummer anrufen · an den Telefon-Türsteher geben.

## Jans Beispiele geprüft

| Beispiel | Geht das? |
|---|---|
| Schule: Standort, Akku, Schulzeit | Ja. Die Daten liest die Karte für den Xplora-Reiter schon heute. |
| Kind anrufen | Ja, nach dem Gespräch. Die Nummer der Uhr ist bekannt, gewählt wird übers Festnetz oder Handy. |
| Partner Bescheid geben | Ja, als Push mit festem Text. |
| Paketdienst: Kamera, niemand zu Hause, Garage | Ja. |
| Ansage zum Ablegen | An der Haustür ja, über ein eigenes Skript oder einen Lautsprecher in HA. **Nicht ins Telefonat:** Dafür müsste Home Assistant den Ton des laufenden Anrufs mischen. |
| Oma: letzter Kontakt, Termine, Licht | Ja. „Letzter Kontakt“ braucht das eingeschaltete Anrufbuch. |
| Unbekannte Nummer an den Assistenten geben | Ja, mit Einschränkung, siehe unten. |

### An den Türsteher geben

Zuständig ist der **Telefon-Türsteher**, nicht der Türassistent an der Haustür. Er nimmt heute nach
Ablauf seiner Wartezeit an. Der Knopf würde den klingelnden Anruf über die bestehende Verbindung zur App
Telefon sofort dorthin umleiten. Der nötige Eingang im Wählplan ist da.

- Nur für unbekannte Nummern und nur bei eingeschaltetem Türsteher. Sonst fehlt der Knopf.
- **Offenes Risiko:** Heute kann ein angenommenes Gespräch nie an den Türsteher verloren gehen, weil
  die Telefonanlage selbst entscheidet. Beim Umleiten kann jemand im selben Moment abnehmen. Das muss
  vor dem Bau an einer echten Leitung geprüft werden. Deshalb erst Stufe 2.

## Sicherheit und Privatsphäre

- **Nur der Server entscheidet.** Die Karte schickt nie eine Entität, sondern nur „Knopf 2 zu diesem
  Anruf“. Der Server prüft bei jeder Abfrage und jedem Druck neu:
  1. Der Anruf besteht noch oder endete vor höchstens 2 Minuten und klingelte auf dieser Station.
  2. Der Benutzer steht in der Regel und darf den Bereich nutzen (`access.py`): Anrufe oder Festnetz,
     dazu Kameras und Xplora für solche Infos.
  3. Home Assistant erlaubt ihm das Lesen oder Steuern der Entität.
  4. Standort, Tür und Garage: Das Gerät ist freigegeben.
- **Die HA-Rechte allein reichen nicht.** Normale Benutzer dürfen in Home Assistant ab Werk fast alles
  steuern. Deshalb gibt es „Wer sieht das?“ und die Gerätefreigabe zusätzlich.
- **Wandtablet:** Es zählt der dort angemeldete Benutzer, davor kann aber jeder stehen. Eine Freigabe für
  Tür oder Garage sagt das deutlich dazu.
- **Ein Skript kann alles tun,** auch eine Tür öffnen. Der Server erkennt das nicht. Bei Skript und Szene
  ist „vorher nachfragen“ deshalb ab Werk an.
- **Sperrbildschirm:** Der Push bleibt wie heute, ohne Infos und ohne Hausknöpfe. Antippen öffnet die Karte.
- **Nichts wird gespeichert:** Infos stehen weder im Anrufbuch noch im Log. Die Diagnose nennt nur die Zahl
  der Regeln, keine Namen oder Entitäten.
- Freunde bekommen Infos und Knöpfe nie übertragen, auch nicht als Teil des Anrufs.

## Datenmodell

In den Optionen der Integration, erfundene Werte:

```yaml
call_cards:
  - id: 7f3a
    name: Schule
    callers: [{kind: phone, number: "03023125014", name: Grundschule}]   # oder friend, station, unknown
    users: [<Benutzer-ID>]
    trusted_stations: [<Stations-ID>]
    infos:
      - {kind: person, entity_id: person.beispiel}
      - {kind: school_time, entity_id: sensor.beispiel_uhr}
    buttons:
      - {id: b1, kind: notify, user: <Benutzer-ID>, text: "Die Schule ruft gerade an."}
      - {id: b2, kind: cover, entity_id: cover.beispiel, confirm: true}   # bei Tür, Schloss, Garage fest
```

Gespeichert wird die Nummer selbst, nicht die Kennung des Kontakts. Die ändert sich, sobald jemand den
Kontakt umbenennt.

Zwei neue Befehle: `call_card/get` liefert fertige Texte und Knopfnamen, `call_card/run` führt einen Knopf
aus. Bei Tür, Schloss und Garage antwortet der erste Aufruf nur mit einem kurz gültigen Einmalcode, erst der
zweite öffnet. Ein Doppeltipp öffnet also nichts.

## Was schon da ist

| Baustein | Stand |
|---|---|
| Klingelanzeige für Festnetz, Haus und Freunde | da, bekommt einen zweiten Bereich |
| Telefonbuch und Nummernabgleich | da |
| Kamerabild und Türöffner mit Rückfrage | da, im Türklingel-Popup |
| Bereiche je Benutzer | da |
| Xplora: Standort, Akku, Schulzeit, Rufnummer | da |
| Push und Anrufbuch | da |
| Regeln, Prüfung je Info, Einmalcode, Kalenderabfrage | **neu** |

## Qualitätsregeln

Alle Stufen bis Platin gelten von Anfang an. Für diese Funktion heißt das:

- Kalender, Kamera und Zustände laufen über die asynchronen Schnittstellen von Home Assistant. Keine neue
  Bibliothek, keine eigenen Netzzugriffe.
- Neue Datei mit `mypy --strict`, Fehler mit `translation_key`, Texte auf Deutsch und Englisch.
- Fehlt eine eingetragene Entität, erscheint ein Reparaturhinweis. Der Anruf klingelt trotzdem.
- Tests für jede Prüfung einzeln: falscher Benutzer, gesperrter Bereich, fremde Station, beendeter Anruf,
  abgelaufener Einmalcode, langsame Info.

Nach heutigem Stand braucht keine Regel eine Ausnahme.

## Stufen

| Stufe | Inhalt | Aufwand |
|---|---|---|
| 1 | Regeln, Infos, Knöpfe mit Rückfrage, Gerätefreigabe, Vorschau, Wiki DE und EN. Für Festnetz, Haus und Freunde. | groß, in zwei PRs: erst Server und Einrichtung, dann Karte |
| 2 | An den Telefon-Türsteher geben, dazu die Prüfung an echter Leitung | mittel |
| 3 | Vorschläge der KI für neue Regeln. Sie schlägt nur vor, gespeichert wird von Hand. | mittel, eigenes Konzept |

Vor Stufe 1 ist nichts Technisches mehr zu klären. Danach braucht es einen Test mit Handy, Wandtablet
und einem eingeschränkten Konto.

## Offene Fragen

1. Mit Stufe 1 beginnen, den Türsteher-Knopf erst in Stufe 2? *Empfehlung: ja, wegen des Risikos oben.*
2. Tür und Garage auf Wandtablets erlauben? *Empfehlung: nur nach Freigabe je Gerät, ab Werk aus.*
3. Tür und Garage auch beim Anruf einer unbekannten Nummer? *Empfehlung: nein, dort nur Kamera und Licht.*
4. „Bescheid geben“ mit festem Text oder zum Tippen? *Empfehlung: fester Text je Knopf, geht im Klingeln
   schneller.*
5. Dürfen Benutzer eigene Regeln anlegen? *Empfehlung: nein, in Stufe 1 nur Administratoren.*
