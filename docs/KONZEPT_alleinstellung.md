# Konzept: Vier Alleinstellungsmerkmale

Stand 26.12.2026, noch nichts gebaut. Ziel ist je Merkmal eine Stufe 1, die man zu Hause ausprobieren kann.
Jede Stufe 1 entsteht in einem eigenen Zweig und wartet als Entwurf mit dem Label `feature-shelf`.

| Merkmal | Nutzen | Stufe 1 | Hauptrisiko |
| --- | --- | --- | --- |
| **Probeanruf** | Ausfälle fallen auf, bevor es zählt | Prüfung auf Knopfdruck | falsches „in Ordnung“ |
| **Wartender Anruf** | verbindet, wenn beide können | im eigenen Haus | verrät, was jemand gerade tut |
| **Traumglas-Post** | Stimme der Familie zum Einschlafen | im eigenen Haus | wird nachts laut |
| **Nachtschicht** | nur einer wird geweckt | Dienst von Hand, danach beide | niemand wird geweckt |

## Regeln für alle vier

- Aus, bis jemand sie einschaltet. Bestehende Alarme und Anrufe ändern sich ohne Einschalten nicht.
- Rechte wie heute: Bereiche je Benutzer (`access.py`), persönliche Freunde nur für ihren Besitzer.
- Zustand übersteht Neuladen und Neustart. Fristen werden als Zeitpunkt gespeichert und beim Start neu eingeplant.
- Alte Karte mit neuem Backend und umgekehrt funktioniert weiter. Neue Felder nur zusätzlich.
- Platin-Regeln, Texte Deutsch und Englisch, Tests auch für Ausfälle.

## 1. Probeanruf

**Ablauf:** Das Backend wählt nacheinander Paare aus verbundenen Stationen. Beide Karten bauen eine Verbindung wie bei einem Anruf auf, senden aber ein gezeichnetes Bild und einen erzeugten Ton. Die Gegenseite misst, ob Bilder und Tonpegel ankommen.

- Kein Zugriff auf Mikrofon oder Kamera. Es geht kein Kameralicht an, und die Wiedergabe bleibt stumm.
- Ob beide erlaubt sind, wird nur abgefragt. Kann der Browser das nicht sagen, steht dort „unbekannt“.
- Es klingelt nicht, und in der Anrufliste entsteht kein Eintrag.
- Belegte Stationen, laufende Anrufe und Babyphone werden übersprungen. Ein echter Anruf bricht die Probe sofort ab.

**Ergebnis je Gerät:** in Ordnung, Problem mit Grund, nicht geprüft mit Grund. „Nicht geprüft“ zählt nie als „in Ordnung“.

**Bausteine:** Messung aus `cards/system-check.mjs`, Stationen und Signalweg der Session-Schicht. Neu: `line_check.py` mit Ablauf und letztem Ergebnis, ein WebSocket-Befehl zum Starten, ein kleines Kartenmodul.

**Stufen:** 1 Knopf und Ergebnisliste · 2 nachts, Bericht nur bei neuem Ausfall · 3 Hilfe je Befund.

**Abnahme Stufe 1**
- Zwei offene Geräte ergeben „in Ordnung“, `getUserMedia` wird dabei nie aufgerufen.
- Eine blockierte Verbindung, ein geschlossenes Gerät und eine Zeitüberschreitung ergeben jeweils den richtigen Grund.
- Ein eingehender Anruf während der Probe klingelt normal.

## 2. Wartender Anruf

**Ablauf:** Anrufen → besetzt oder nicht frei → „Verbinden, wenn er Zeit hat“. Ist die Person zwei Minuten durchgehend frei, erscheint auf ihrem Gerät eine Frage: jetzt, in zehn Minuten, heute nicht. Erst nach „Jetzt“ klingelt es beim Anrufer.

- **Frei:** kein Gespräch, kein „Nicht stören“, keine Ruhezeit, Station erreichbar. Ab Stufe 2 zusätzlich selbst gewählte Entitäten.
- **Datenschutz:** Der Anrufer sieht nur „wartet“, „jetzt möglich“ oder „meldet sich“. Der Grund steht nicht in den Daten, die sein Gerät bekommt.
- **Ende:** nach „heute nicht“, Abbruch, zustande gekommenem Gespräch oder um 22 Uhr (einstellbar).
- **Grenzen:** ein Wunsch je Paar, höchstens fünf offene Wünsche je Station. Nach „heute nicht“ bis zum nächsten Tag kein neuer.
- Notrufe und Hilferufe warten nie.

**Bausteine:** `presence.py`, `quiet.py`, Anrufaufbau in `session/calls.py`. Neu: `call_wishes.py` mit Speicher und Zustandsablauf `waiting → asking → connecting → done`.

**Stufen:** 1 eigenes Haus · 2 Signale je Person, Start über Assist · 3 verbundene Häuser.

**Abnahme Stufe 1**
- Ein kurzer Wechsel auf „frei“ löst keine Frage aus.
- Der Wunsch übersteht Neuladen und Neustart, eine abgelaufene Frage kommt nicht erneut.
- Zwei gleichzeitige Antworten ergeben genau ein Gespräch.

## 3. Traumglas-Post

**Ablauf:** Aufnehmen (höchstens 60 Sekunden), Traum wählen, senden. Ein Elternteil hört vor und gibt frei. Das goldene Glas leuchtet in der Szene „Traumgläser“ und öffnet sich durch Antippen oder beim Start der Einschlafmusik.

- Zwischen 21 und 6 Uhr (einstellbar) öffnet es sich nur durch Antippen.
- Die Musik wird leiser, die Stimme bleibt unter der eingestellten Höchstlautstärke.
- Die Stimme im Zimmer darf den Weinalarm nicht auslösen, die Überwachung aber auch nicht abschalten. Ausfall- und Akkuwarnungen laufen weiter.
- Höchstens 30 Gläser. Nicht behaltene verschwinden 30 Tage nach dem Öffnen. Löschen entfernt auch die Aufnahme.

**Bausteine:** Aufnahme der Sprachnachrichten, Einschlafmusik, Szene aus `dreams.mjs` (#660). `call_media.py` löscht nach 24 Stunden, deshalb neu: `dream_post.py` mit eigenem Speicher und Abruf nur für Berechtigte.

**Stufen:** 1 eigenes Haus · 2 verbundene Häuser (bis 8 MB je Datei gehen heute schon) · 3 Kind schickt ein Glas zurück.

**Abnahme Stufe 1**
- Ohne Freigabe ist das Glas im Kinderzimmer weder zu sehen noch abrufbar.
- Ohne 3D erscheint das flache Bild, die Stimme spielt trotzdem.
- Musik kehrt nach der Stimme zur alten Lautstärke zurück, auch wenn die Wiedergabe scheitert.

**Hängt ab von:** #660. Vorher kann das Backend entstehen.

## 4. Nachtschicht

**Ablauf:** Vor dem Schlafen wählt ein Elternteil „Ich habe Dienst“. Bei Weinen klingelt nur dieses Handy. Kommt innerhalb von zwei Minuten keine Bestätigung, klingeln beide.

- **Bestätigung:** „Ich gehe“, ab Stufe 2 Bewegung an einem gewählten Melder nach dem Alarm. Ein geöffnetes Livebild verlängert die Frist nur einmal.
- **Im Zweifel beide:** Meldung nicht angenommen, Melder nicht erreichbar, kein Dienst, Dienst länger als 14 Stunden alt, Neustart ohne gültigen Zustand.
- **Immer sofort beide:** Verbindung weg, Mikrofon aus, Akku leer, Raumklima über der Grenze.
- Die Frist läuft im Backend, nicht im Browser oder auf dem Handy.

**Bausteine:** Alarmversand und Handy-Zuordnung in `babyphone.py`, Zustellprüfung aus #654. Neu: `night_shift.py`.

**Stufen:** 1 Dienst von Hand · 2 Melder und Knopf in der Handy-Meldung · 3 Wochenplan und Tausch.

**Abnahme Stufe 1**
- Für jede Zeile unter „Im Zweifel“ und „Immer sofort“ ein Test, dass beide Meldungen hinausgehen.
- Neuladen während der laufenden Frist verliert die Weitergabe nicht.
- Ohne gewählten Dienst verhält sich das Babyphone genau wie heute.

**Hängt ab von:** #654 und den Fehlerbehebungen an der Wiederherstellung.

## Reihenfolge

1. Nachtschicht, Backend (nach #654)
2. Wartender Anruf, Backend und Karte
3. Traumglas-Post, Backend; Karte nach #660
4. Probeanruf, Karte und kleines Backend

## Vor dem Bauen zu prüfen

- Hält ein Wandtablet nachts mit dunklem Bildschirm die Verbindung?
- Welche Browser geben Auskunft über Mikrofon- und Kamerarechte?
- Läuft die 3D-Szene auf älteren Tablets flüssig?
- Dass es diese Funktionen anderswo nicht gibt, ist nur mit einer kurzen Websuche geprüft.
