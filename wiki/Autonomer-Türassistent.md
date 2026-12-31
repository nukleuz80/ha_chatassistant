🏠 [Start](Home) · 🇬🇧 [English version](Autonomous-Door-Assistant)

## Autonomer Türassistent (Vorschau)

Beim echten Klingeln spricht ChatAssistant direkt über die Klingel mit dem Besuch. Der Standardablauf fragt nach dem Anliegen und unterscheidet etwa zwischen Besuch und Paketlieferung. **Der Assistent öffnet die Tür nie selbst.** Im autonomen Modus entfällt auch der Knopf **Tür öffnen** in der Push-Nachricht. Wenn du im Profil ein Türöffner-Skript gewählt hast, kannst du es weiterhin von Hand in der Karte auslösen.

Der Ton wurde an der Eufy T8200 getestet. Der Ablauf ist noch nicht im Alltag erprobt. ChatAssistant versucht, einen laufenden Eufy-Livestream mitzunutzen, und beendet ihn anschließend nicht selbst. Ein unterbrechungsfreies Livebild ist dabei noch nicht am Gerät bestätigt.

## Vor dem Start

Du brauchst eine Klingel, die über `eufy-security-ws` sprechen und Ton übertragen kann, ihre Seriennummer und die Serveradresse. Nutze den Server nur im vertrauenswürdigen Netz ohne Portfreigabe. Home Assistant braucht FFmpeg und einen Sprachassistenten, der zuhören und sprechen kann. Mit lokalen Sprachdiensten bleiben Ton und Text im Haus.

## Türstation einrichten

1. Öffne **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → 🚪 Türassistent → 🔔 Klingeln und Betriebsart**. Wähle eine [Klingel](Türklingel) oder füge eine hinzu. Beim ersten Mal überspringt der Assistent die Profilliste. Gibt es nur eine Kamera, verwendet er sie automatisch. Wähle den Klingelknopf, falls Home Assistant ihn nicht gefunden hat.
2. Wähle unter **Wer antwortet beim Klingeln?** den Eintrag **Die Klingel antwortet selbst**. Ab Werk ist **Aus** gewählt. Die **Klassische KI (Station)** nutzt eine eigene Station an der Tür und hat [eigene Einstellungen](Einstellungen#besuchsarten).
3. Prüfe den Sprachassistenten. Kann nur einer zuhören und sprechen, steht sein Name über dem Formular. Andernfalls wählst du einen aus. Eine gespeicherte Auswahl bleibt erhalten, auch wenn sie gerade offline ist.
4. Wähle, wer nach jeder Antwort benachrichtigt wird. Lass das Feld leer, wenn du keine Meldungen möchtest. Handys können Antworten und Nachrichten erhalten. Lautsprecher nennen nur die Besuchsart und melden sich nur bei Anwesenheit. Die Ruhezeiten gelten für alle Ziele.
5. Öffne **Erweitert**. Für Eufy-Klingeln trage die **Eufy-WS-URL** (`ws://` oder `wss://` ohne Zugangsdaten) und die Seriennummer ein. Für andere Kameras wähle bei Bedarf einen optionalen **`media_player`** als Lautsprecher und aktiviere **Kamera-Ton und Echo jetzt prüfen** (spricht einen kurzen Testsatz laut an der Tür ab und speichert die gemessene Verzögerung). Ohne bestandene Prüfung lässt sich der autonome Betrieb für Kameras nicht einschalten. Lass den Gesprächsablauf auf **Standard** und den Freigabesensor für Paketablage leer, bis du den Ablageort geprüft hast. Speichere das Profil. ChatAssistant lädt neu und kann laufende Gespräche beenden.

| Kameratyp | Hören | Sprechen | An echter Hardware getestet |
| --- | --- | --- | --- |
| Eufy | Eufy-Livestream | Eufy-Talkback | Ja (Ton an Eufy T8200 getestet; Gesprächsablauf im Alltag offen) |
| Reolink-Kamera | HA-Kamerastream (Audio) | Reolink Baichuan | Teilweise (Sprechen & Hören an echter Kamera getestet; autonomes Gespräch offen) |
| Kamera + `media_player` | HA-Kamerastream (Audio) | `media_player.play_media` | Nein (noch nicht an echter Hardware getestet) |

Unter **Erweitert** kannst du Kamera, Klingelknopf, Zeitlimit, Melderegeln und weitere Optionen ändern. Wenn du direkt auf Eufy-Klingeln hörst, ersetzt dieses Signal im autonomen Betrieb den Klingelknopf.

## Begrüßung ohne Klingeln anhören

Öffne als Administrator in der Karte **Einstellungen → Türklingel**. Bei **Nicht bereit** steht der nächste Schritt. Folge dem Link und öffne den Reiter nach dem Speichern erneut. **Bereit** bedeutet, dass die Einstellungen vollständig sind. Den Lautsprecher prüfst du selbst.

Tippe auf **Begrüßung an der Klingel abspielen**. Die Standardbegrüßung ertönt in der Sprache der Karte. Der Test läuft nur auf Wunsch und startet kein Gespräch. Prüfe das Ergebnis neben dem Knopf und höre an der Tür zu. Fehlt der Knopf, prüfe, ob die Station die Klingel sehen darf, der Profilname eindeutig ist und gerade kein Gespräch läuft.

## Während eines Besuchs

Im Klingelfenster steht, was der Assistent gerade tut: **Assistent spricht**, **Assistent hört zu** oder **Assistent denkt nach**. Tippe auf **Gespräch übernehmen**, um über die Klingel zu sprechen, wenn Gegensprechen verfügbar ist. Eventuell musst du den Mikrofonzugriff erlauben. Ohne Gegensprechen stoppt der Assistent, damit du selbst zur Tür gehen kannst. Eine **Kurzantwort** liest den gewählten Text vor. **Beenden** stoppt das Gespräch. Keine dieser Aktionen öffnet die Tür.

Hat der Besuch dem Protokoll zugestimmt, steht darunter sein letzter Satz. Ohne Zustimmung geht der Satz gar nicht an die Karte. Er landet weder im Log noch im Ereignisbus.

Zum Schluss erscheint kurz das Ergebnis: **Paket**, **Nachricht** (Nachricht bei Abwesenheit gespeichert), **Besuch** oder **Niemand hat geantwortet**. Übernimmst du das Gespräch, steht dort **Gespräch übernommen**. Ein erkanntes Paket oder eine Nachricht bleibt dabei das Ergebnis, sonst zählt der Besuch. Bricht das Gespräch ab oder scheitert es, zeigt die Karte, was bis dahin erkannt war, sonst **Niemand hat geantwortet**. Diese Anzeige sehen nur Administratoren an der angeklingelten Station.

## Antworten vom Handy

Wählst du unter **Wer wird nach jeder Antwort benachrichtigt?** ein Handy mit der Companion App, zeigt die Mitteilung, was der Besuch gesagt hat, und bis zu vier Knöpfe:

| Knopf | Was passiert |
| --- | --- |
| **Komme gleich** | Die Klingel sagt den Text an. |
| **Bitte abstellen** | Die Klingel sagt den Text an. Der Knopf erscheint nur, wenn die Paketablage freigegeben ist. |
| **Bitte morgen wiederkommen** | Die Klingel sagt den Text an. |
| **Ich übernehme** | Der Assistent hört ohne Ansage auf, damit du selbst sprechen kannst. |

Jede Antwort beendet den Dialog. Die Texte änderst du im Klingelprofil unter **Schnellantworten (Deutsch)** und **Schnellantworten (Englisch)**. Lehnt der Besuch das Protokoll ab, steht das Gesagte nicht in der Mitteilung. Auf Lautsprechern wird es nie vorgelesen.

## Nachricht bei Abwesenheit

1. Wähle im Klingelprofil unter **Anwesenheitsentitäten** Personen, Schalter oder Zonen. Bei `home`, `on` oder einer belegten Zone gilt jemand als anwesend. Ohne Auswahl bleibt der Ablauf wie bisher.
2. Wähle unter **Wer wird nach jeder Antwort benachrichtigt?** mindestens ein Handy.
3. Stelle **Overlay schließen nach** lang genug ein. Diese Zeit begrenzt das gesamte Gespräch.

Ist niemand da, sagt der Assistent das dem Besuch und fragt, ob er eine Nachricht hinterlassen möchte. Bei „Ja“ hat der Besuch 20 Sekunden Zeit. Die gewählten Handys bekommen den Text und einen geschützten Link zum Ton. Die Nachricht ist 24 Stunden abrufbar. Danach löscht Home Assistant die Datei bei der nächsten Bereinigung, alle 6 Stunden und beim Start. Ruhezeiten gelten auch hier.

> [!NOTE]
> Der Besuch erfährt so, dass niemand zu Hause ist. Lass das Feld leer, wenn du das nicht möchtest.

## Bekannte Gesichter begrüßen

Hat Home Assistant schon eine Gesichtserkennung, kann der Assistent Oma mit „Hallo Oma, ich sage Bescheid.“ begrüßen, statt zu fragen, wer da ist. ChatAssistant erkennt selbst keine Gesichter, sondern liest nur den Namen, den zum Beispiel Frigate, Double Take, CompreFace oder eine Eufy-Kamera meldet.

1. Wähle im Klingelprofil unter **Bekannte Gesichter: Quelle** die Entität, die den erkannten Namen liefert. Die Felder erscheinen erst, wenn es eine passende Entität gibt.
2. Trage unter **Bekannte Gesichter: Namen und Anrede** eine Zeile je Person ein, zum Beispiel `erika = Oma`. Links steht der Name aus der Gesichtserkennung.
3. Lass das **Zeitfenster** bei 20 Sekunden, oder verlängere es, wenn deine Kamera langsamer ist.

Danach fragt der Assistent wie gewohnt im Haus nach. Ist niemand da, bietet er an, eine Nachricht zu hinterlassen. Der Name steht nur in der Mitteilung aufs Handy, Lautsprecher melden **„Bekannter Besuch an der Tür.“** Nach dem Protokoll fragt der Assistent in diesem Fall nicht. Unbekannte Gesichter und ausgefallene Quellen ändern nichts am Ablauf.

> [!WARNING]
> Eine Kamera lässt sich mit einem Foto täuschen. Ein erkanntes Gesicht öffnet deshalb nie die Tür und gibt keine Paketablage frei. Sieh selbst nach, bevor du öffnest.

Gesichtserkennung verarbeitet biometrische Daten. Lerne nur Personen an, die zugestimmt haben.

## Paketablage freigeben

Der Standardablauf fragt den Paketdienst, ob eine Unterschrift nötig ist. Bei „Ja“ bittet er um Hilfe im Haus. Bei „Nein“ darf er mit Freigabe sagen **„Sie können das Paket hinter dem Haus ablegen.“** Prüfe, ob dieser Ort passt.

Wähle im Profil eine Entität aus der Domäne `sensor`. Lass sie nur für eine heute erwartete Lieferung den Namen des Paketdienstes melden, etwa `DHL`. Der Zustand muss bis auf Groß- und Kleinschreibung genau zum erkannten Dienst passen. Der Standardablauf kennt DHL, DPD, GLS, Hermes, UPS und Amazon. Die letzte Aktualisierung (`last_updated`) muss von heute und höchstens 30 Minuten alt sein. Fehlt die Freigabe, nennt der Assistent keinen Ablageort. Schreibe den Ablageort nur in den geschützten Schritt.

## Ablauf bearbeiten und testen

Öffne **Konfigurieren → 🚪 Türassistent → 💬 Autonom (Klingel): Gesprächsablauf** und wähle die Klingel. Das Formular beginnt mit dem Standardablauf.

1. Öffne unter **Gesprächsschritte** einen Schritt oder füge einen hinzu. Jeder Schritt braucht eine eigene **Schritt-ID** aus Kleinbuchstaben, Ziffern und Unterstrichen, zum Beispiel `paket_frage`. Trage die **Ansage** und auf Wunsch die **Ansage auf Englisch** ein, jeweils bis 300 Zeichen.
2. Wähle den **Antworttyp** und verbinde die Schritte über ihre IDs. **Erste Schritt-ID** legt den Einstieg fest.

| Antworttyp | Was du angibst |
| --- | --- |
| **Freie Antwort** | **Nächste Schritt-ID**, bei Bedarf **Regeln in Prüfungsreihenfolge** |
| **Auswahl** | Mindestens eine Regel und die **Nächste Schritt-ID** für alles andere |
| **Ja oder Nein** | **Schritt bei Ja** und **Schritt bei Nein** |
| **Anwesenheit** | **Schritt bei Ja** und **Schritt bei Nein**, ohne Ansage. Der Weg richtet sich nach den Anwesenheitsentitäten. |
| **Nachricht** | Nur die Ansage. Bietet dem Besuch an, eine Nachricht zu hinterlassen, und beendet das Gespräch. |
| **Ende** | Nur die Ansage. Auf Wunsch **Ja/Nein-Rückfrage im Haus** |

3. Eine Regel besteht aus **Stichwörtern** und der **Nächsten Schritt-ID**. Die erste passende Regel gewinnt. Erlaubt sind 20 Regeln je Schritt und 24 Stichwörter je Regel.
4. Setze für Fragen die **Wartezeit in Sekunden** von 1 bis 30 und einen **Schritt bei Zeitüberschreitung**. Eine **Rückfrage** erlaubt einen weiteren Versuch, etwa bei Stille. Ein leeres Feld überspringt ihn.
5. Nennt ein Schritt den Ablageort, schalte **Ablagefreigabe erforderlich** ein und gib den **Schritt ohne Ablagefreigabe** an.
6. Wähle unter **Aktion beim Bestätigen** den Eintrag **Ablauf ohne Geräte testen**. Trage unter **Testantworten** eine Antwort pro Zeile ein, zum Beispiel „DHL“ und darunter „Nein“. Eine Leerzeile steht für Stille. Nach dem Bestätigen zeigt das Formular die besuchten Schritt-IDs. Der Test verwendet nur Text, keine Geräte, Mitteilungen oder echten Sensorwerte, und speichert nichts.
7. Stelle die Aktion auf **Speichern** und bestätige. Wähle danach im Klingelprofil unter **Gesprächsablauf (experimentell)** den Eintrag **Eigener Ablauf**.

Ein Ablauf darf 40 Schritte haben, **Anwesenheit** und **Nachricht** zählen nicht mit. Alle Schritte müssen erreichbar sein, Schleifen sind nicht erlaubt. Bei einem Fehler nennt das Formular die Nummer des Schritts. **Eigenen Ablauf löschen und Standard wiederherstellen** verwirft deine Änderungen. Willst du nur vorübergehend wechseln, wähle im Klingelprofil **Standard**.

### „Wie bitte?“ und Englisch

Mit **Automatisch wiederholen und Englisch erkennen** wiederholt der Assistent bei „Wie bitte?“ die aktuelle Frage, ohne den zusätzlichen Antwortversuch zu verbrauchen. „English please“ wechselt für das weitere Gespräch auf Englisch und wiederholt die Frage. Nach drei Wiederholungen im selben Schritt ruft der Assistent bei einer weiteren Nachfrage jemanden im Haus und beendet den Dialog. „Stopp“ bricht das Gespräch ab.

STT und TTS wechseln die Sprache jeweils nur, wenn der Anbieter Englisch unterstützt. Für eigene Schritte ohne englischen Text verwendet der Assistent englische Standardsätze. Prüfe das im Test.

## Ereignisse und Rückfrage ans Haus

`chatassistant_door_step` meldet `session`, `step`, `number` (Schrittzähler) und `timestamp`. Beispiele für `step` sind `K` (Start), `known` (bekanntes Gesicht, ohne Namen), `B` (erste Ansage), `repeat`, `language_en`, `failed` und `ended`. Das Ereignis enthält keinen Gesprächstext.

Schalte bei einem Schritt vom Typ **Ende** die **Ja/Nein-Rückfrage im Haus** ein. Warte auf `chatassistant_door_decision` mit `state: requested`. Der Admin-Dienst `chatassistant.door_decision` akzeptiert für diese `session` einmalig `answer: true` oder `answer: false` innerhalb von höchstens 15 Sekunden. Das Ergebnisereignis meldet `yes`, `no`, `expired` oder `cancelled`. Auch „Ja“ betätigt keinen Türöffner. Mit `reply` statt `answer` sprichst du aus einer Automation eine der [Antworten vom Handy](#antworten-vom-handy). Alle Felder stehen unter [Dienste & Ereignisse](Dienste-und-Ereignisse#chatassistantdoor_decision).

Diese Beispielautomation beantwortet **jede** solche Rückfrage sofort mit „Nein“. Aktiviere sie nur für den Test.

```yaml
alias: Türassistent im Test ablehnen
triggers:
  - trigger: event
    event_type: chatassistant_door_decision
    event_data:
      state: "requested"
actions:
  - action: chatassistant.door_decision
    data:
      session: "{{ trigger.event.data.session }}"
      answer: false
```

## Datenschutz

ChatAssistant speichert vom Gespräch keinen Ton. Einzige Ausnahme ist die [Nachricht bei Abwesenheit](#nachricht-bei-abwesenheit), und auch sie nur nach einem ausdrücklichen „Ja“. Für ein Textprotokoll müssen **Gesprächsprotokolle speichern** und im Profil **Um Zustimmung zum Protokoll bitten** aktiv sein. Erst nach einem ausdrücklichen „Ja“ oder „Yes“ wird der folgende Dialog für Administratoren mitgeschrieben. Ein „Nein“ lässt das Gespräch ohne Protokoll weiterlaufen.

Die Spracherkennung verarbeitet bereits die Antwort auf die Zustimmungsfrage. Wähle lokale STT- und TTS-Anbieter, wenn Sprache und Texte im Haus bleiben sollen. Echo und Handy-Push laufen über externe Dienste. Echo erhält nur die Kategorie der Meldung, Handy-Push auch das Gesagte und die Nachricht des Besuchs.

## Fehlersuche

* **Kein Gespräch** – Prüfe aktives Profil, Modus und Klingelsignal. Testklingeln startet keinen autonomen Dialog. Während eines laufenden Besuchs startet kein zweiter.
* **Kein Ton oder früher Abbruch** – Prüfe WebSocket-Adresse, Seriennummer, Gegensprechen, FFmpeg und beide Sprachdienste. Das Zeitlimit des Klingelprofils begrenzt das gesamte Gespräch. Teste zunächst bei geschlossenem Livebild.
* **Keine Innenmeldung** – Prüfe Ziele, Ruhezeit und Anwesenheit. `delivery_failed` im Schritt-Ereignis weist auf eine fehlgeschlagene Benachrichtigung hin.
