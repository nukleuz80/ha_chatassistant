# Plan: Entitäten zwischen verbundenen Häusern teilen

Stand 22.12.2026 · Idee von Jan (Brainstorm 50da83cc) · Entscheidung Jan 22.12.: erst nach 1.0.0

Zwei Home-Assistant-Häuser, die über ChatAssistant befreundet sind (HA-Freund,
`kind == "ha"`), geben sich gegenseitig einzelne Entitäten frei. Das andere Haus
sieht sie und kann sie, wenn erlaubt, auch steuern. Am Ende stehen sie dort wie
eigene Entitäten zur Verfügung, auch für Automationen und Assist.

## 1. Ist das umsetzbar?

**Ja.** Fast alles Nötige ist schon vorhanden:

| Baustein | Heute vorhanden | Neu nötig |
| --- | --- | --- |
| Vertrauensbeziehung | Freundschaft per Einladungscode, ein eigenes Geheimnis je Freund, URL verschlüsselt gespeichert (`friends.py`) | – |
| Transport | `POST /api/chatassistant/remote_signal` über Nabu Casa oder eigene URL, Warteschlange, `poll_signals` für Häuser, die nur ausgehend erreichbar sind (`session/remote_link.py`) | 3 neue Aktionen |
| Persönlich/gemeinsam | `owner` am Freund (persönlich = ein HA-Benutzer, gemeinsam = Haushalt) | Teilen erst einmal nur bei gemeinsamen Freunden |
| Online-Status | `binary_sensor` je Freund | Spiegel-Entitäten werden `unavailable`, wenn der Freund offline ist |
| Freigabe-Muster | Großeltern-Netz (#489): Senden und Empfangen getrennt freigegeben, nur bekannte Codes | wird auf beliebige Entitäten verallgemeinert |

Neue Teile:

1. **Freigabeliste je Freund** (Admin, Optionsfluss): Liste von `entity_id` mit dem Recht *lesen* oder *steuern*.
   Am Anfang ist nichts freigegeben. Die Freigabe lässt sich jederzeit entziehen und wirkt sofort.
2. **Drei Signale:**
   - `share_list`: Abbild aller freigegebenen Entitäten (Zustand, ausgewählte Attribute, Domain, Gerätetyp, Einheit).
   - `share_update`: Änderungen, gedrosselt und gebündelt (z. B. höchstens 1×/s je Entität, Messwerte erst ab einer Mindeständerung).
   - `share_call`: Dienstaufruf auf eine freigegebene Entität. Erlaubt sind nur Dienste aus einer festen Liste je Domain (z. B. `light.turn_on/off`, `climate.set_temperature`).
     Das Haus, dem die Entität gehört, prüft jeden Aufruf **selbst** gegen seine Freigabe.
3. **Spiegel-Entitäten beim Empfänger:** ein Gerät „Haus <Freund>“ mit Plattformen für `sensor`,
   `binary_sensor`, `switch`, `light`, `cover`, `climate`, `button`/`scene`.
   Die Entitäten sind standardmäßig aus, und der Admin schaltet sie gezielt ein.
   So entstehen keine Entitätsfluten, und die Quality-Scale-Regeln bleiben erfüllt.

### Schwierige Punkte

- **Sicherheit:** Das ist der Kern. Folgende Regeln sollen gelten:
  - Lesen und Steuern werden getrennt freigegeben.
  - Für Schlösser, Alarmanlage, Türöffner und Garagentore kommt *steuern* erst in einer späteren Stufe. Dann braucht jeder Aufruf eine Bestätigung im Eigentümer-Haus oder eine PIN.
  - Jeder fremde Aufruf landet im Logbuch mit Freund und Dienst.
  - Es gibt eine Ratenbegrenzung.
  - Attribute sind gefiltert: Es geht nur eine Auswahl raus, z. B. keine GPS-Koordinaten oder Kamera-Tokens.
  - Das gehört ins Sicherheitskonzept vor 1.0.0 (Marktreife-Plan).
- **Datenschutz:** Personen, Standorte und Kalender sind sensibel. Sie werden nur mit ausdrücklichem Hinweis freigegeben.
- **Last:** Schnelle Sensoren wie Strom-Leistung können den Signalweg fluten. Deshalb werden Änderungen gedrosselt und gebündelt. Bei längerer Funkstille wird das ganze Abbild neu geschickt.
- **Erreichbarkeit:** Ist nur ein Haus von außen erreichbar, holt das andere die Änderungen per `poll_signals` ab. Das bedeutet Verzögerung, aber es funktioniert.
- **Abgrenzung:** Das HACS-Projekt *remote_homeassistant* spiegelt ganze Instanzen. Es braucht dafür einen Zugangs-Token mit vollen Rechten und eine direkte Verbindung.
  ChatAssistant kommt ohne Token aus, teilt in beide Richtungen, gibt jede Entität einzeln frei und nutzt die vorhandene Freundschaft. Das ist ein klares Alleinstellungsmerkmal.

## 2. Ist das sinnvoll?

Ja. Es passt genau zur Familien-Linie (Großeltern-Netz, Babyphone, Hauskonferenz).
ChatAssistant verbindet die Häuser dann nicht nur zum Reden, sondern auch für die Technik.

**Was man damit machen kann:**

- **Bei Oma/Opa nach dem Rechten sehen:**
  - Raumtemperatur, Rauchmelder, Wassermelder, Fenster offen.
  - „Lebenszeichen“: letzte Bewegung, Kühlschrank geöffnet, Medikamentendose.
  - Heizung aus der Ferne hochdrehen.
- **Ferienwohnung oder Haus der Eltern betreuen:** Licht, Rollläden, Heizung, Wasserleck. Im Urlaub Anwesenheit simulieren.
- **Nachbarschaftshilfe im Urlaub:** Der Nachbar sieht Alarm, Briefkasten-Sensor und Gießsensor und darf das Außenlicht schalten.
- **Doppelhaus / gemeinsame Technik:** gemeinsame Wallbox, PV-Anlage, Garage, Hoftor, Zisterne.
- **Automationen über Hausgrenzen** (der größte Hebel), zum Beispiel:
  - „Bewegt sich bei Oma 12 h nichts → Videoanruf anbieten.“
  - „Unsere PV speist ein → Nachbarn-Wallbox darf laden.“
- **Assist:** „Wie warm ist es bei Oma?“ oder „Mach bei Mama das Flurlicht an.“ Das passt zu Messenger per Sprache (#478).

## 3. Stufen (Vorschlag)

| Stufe | Inhalt | Aufwand (Codex-Pakete) |
| --- | --- | --- |
| **1 – Nur lesen** | Freigabeliste, `share_list`/`share_update`, Spiegel als `sensor`/`binary_sensor`, Reiter „Geteilt“ in der Karte | 1 Paket |
| **2 – Steuern** | `share_call` mit Dienst-Liste je Domain: `switch`, `light`, `cover`, `climate`, `scene`, `button`. Logbuch und Ratenbegrenzung | 1 Paket + Sicherheitsreview |
| **3 – Kritisches & Ereignisse** | Schlösser, Alarmanlage und Tore mit Bestätigung oder PIN. `event`-Entitäten (Klingel, Taster). Kamera-Schnappschüsse über den vorhandenen Medienweg | 1–2 Pakete |
| **4 – Komfort** | Vorlagen wie das „Oma-Paket“ (Lebenszeichen + Rauch + Temperatur), zeitlich begrenzte Freigaben („2 Wochen Urlaub“), Assist-Sätze, Freigaben auch an persönliche Freunde mit Benutzerrechten | 1–2 Pakete |

## 4. Wohin die Reise gehen kann

- **Familien-Netz statt Paar:** Mehrere Häuser teilen sich eine Gruppe (Familiengruppe). Ein Dashboard zeigt „alle Häuser der Familie“ mit Status, Online, Alarmen.
- **Hilfe aus der Ferne:** Zusammen mit Fernsteuerung (G7) und Bildschirmfreigabe kann das Kind beim Smart Home der Eltern helfen, ohne deren Admin-Zugang.
- **Gemeinsame Szenen:** „Gute Nacht“ in einem Haus schaltet geteilte Lichter im anderen.
- **Dateitransfer** (Idee 2241d1ca, siehe unten) läuft über denselben Weg.
- **Langfristig** wird ChatAssistant zum „Familien-Hub“ für Home Assistant: Kommunikation plus geteilte Geräte, ohne zusätzliche Cloud außer dem vorhandenen Fernzugang.

## Verwandt: Dateitransfer zwischen zwei HA-Instanzen (Brainstorm 2241d1ca)

Dieselbe Freundschaft und derselbe Transport tragen auch Dateien:

- **Senden:** Auswahl aus `/media` oder Upload in der Karte. Der Empfänger bestätigt.
- **Ablage:** Die Datei landet beim Empfänger in `/media/chatassistant/<Freund>/`.
- **Übertragung:**
  - in Stücken (wie die Raum-Stücke à 12 KB, hier größer) mit Prüfsumme;
  - fortsetzbar, wenn die Verbindung abreißt;
  - Größenlimit einstellbar.
  - Große Dateien direkt per WebRTC-Datenkanal, wenn beide Karten offen sind.
- **Später:** Dienst `chatassistant.send_file` für Automationen, z. B. Klingel-Schnappschüsse oder ein Backup an das Haus der Eltern als Zweitstandort.

## Offene Fragen an Jan

1. Erst Stufe 1 (nur lesen) nach 1.0.0, oder schon als Beta vor dem 01.01.?
2. Sollen persönliche Freunde (nicht Haushalt) überhaupt Entitäten bekommen?
3. Dateitransfer als eigenes Issue oder als Teil von Stufe 3?
