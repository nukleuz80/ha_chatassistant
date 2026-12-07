# Konzept: Auf jeder HA-Seite erreichbar (Idee 07.12.2026)

**Idee (Jan):** Eine Option, mit der man angerufen werden kann (und mehr), sobald man in Home Assistant angemeldet ist, egal auf welcher Seite man gerade ist. Dafür soll das Overlay der Türklingel genutzt werden.

**Einordnung:** Bis 31.12. gilt der Feature-Freeze, deshalb erst 2027. Am besten nach E1b (Karte zerlegt), weil Dock, Overlay und Laufzeit dann eigene Module sind. Backlog-Zeilen G1–G4.

---

## 1. Was es schon gibt

| Baustein | Seit | Stand |
| :--- | :--- | :--- |
| Karte auf jeder HA-Seite geladen | v2.8.1 | `__init__.py::_async_register_card` → `add_extra_js_url`; das Skript läuft also auch auf Seiten ohne Karte |
| Globale Laufzeit `ChatAssistantRuntime` | v2.36.0 | `window.__caRuntime`, eine Laufzeit pro Tab; Gespräche laufen beim Seitenwechsel weiter |
| Dock (`chatassistant-dock`) | v2.36.0 | Hängt an `document.body`, Modi `hidden` / `pip` / `expanded`; im PiP **schon mit Annehmen / Ablehnen** für interne Anrufe und Festnetz |
| Türklingel auf allen HA-Seiten | v2.45.0 / v2.55.1 | Schalter in Einstellungen → `caGlobalDoorbellEnabled` (localStorage pro Station); `caScheduleGlobalDoorbellRuntime` startet die **ganze** Laufzeit (`runtime.boot` → `engine._initModules`); `refreshGlobalHass` hält hass ohne Karte frisch |

**Folgerung:** Sobald der Türklingel-Schalter an ist, abonniert die Laufzeit laut Code schon alle Ereignisse der Station. Ein eingehender Anruf (`incoming_call` → `_handleIncomingCall`) setzt `_call.state = 'ringing'`, und das Dock erscheint als kleines Fenster mit Annehmen/Ablehnen. Die technische Grundlage steht also. Es fehlen Name, Bedienung, Vollbild und ein paar Lücken, die erst auffallen, wenn es *alle* Seiten betrifft. *(Noch im Test-HA bestätigen: Anruf an eine Station mit globalem Schalter an, Seite ohne Karte.)*

---

## 2. Lücken

1. **Schalter heißt „Türklingel“.** Dass auch Anrufe ankommen, ist Zufall und nirgends erklärt.
2. **Ohne Station keine Erreichbarkeit.** Die Laufzeit startet nur, wenn `chatassistant_station_id` im Browser liegt, also wenn ChatAssistant auf dem Gerät schon einmal geöffnet war.
3. **Klingeln ist nur ein kleines Fenster.** Auf einer fremden Seite fällt das PiP in der Ecke kaum auf, das Türklingel-Vollbild dagegen schon.
4. **Ton ist ohne Klick gesperrt.** Browser lassen den AudioContext erst nach einer Bedienung zu. Nach einem Neuladen ohne Tippen klingelt es also stumm (Wandtablet, Kiosk).
5. **Mehrere Tabs = dieselbe Station mehrfach.** Es gibt keine Tab-Absprache (`navigator.locks` / `BroadcastChannel` fehlen). Das klingelt doppelt, beide Tabs nehmen an oder senden doppelte Anwesenheit. Bisher selten, mit „überall“ häufig.
6. **Hintergrund-Tab.** Der Klingelton läuft, aber man sieht nichts. Hier fehlen Browser-Benachrichtigung, blinkender Tab-Titel und Vibration.
7. **Kosten auf jeder Seite.** Die Laufzeit startet auf jeder Seite alle Module. Messen, ob das Dashboards spürbar bremst (~/ca-perf).
8. **Einstellung nur pro Browser.** Wer mehrere Geräte hat, muss überall einzeln einschalten.

---

## 3. Vorschlag

### 3.1 Einstellung „Überall erreichbar“
Der bisherige Schalter wird zu einem Bereich **„Auf allen HA-Seiten“** mit einzelnen Häkchen:

| Häkchen | Standard | Wirkung |
| :--- | :--- | :--- |
| Türklingel | wie bisher | Türklingel-Vollbild (unverändert) |
| Anrufe im Haus & von Freunden | an | Klingel-Overlay, Annehmen mit Ton oder Video, Ablehnen |
| Festnetz | an, wenn Festnetz eingerichtet | Gleiches Overlay mit Festnetz-Nummer und Telefonbuch-Namen |
| Hauskonferenz / Rundruf | an | Einladung als Overlay („Beitreten“) |
| Neue Nachrichten | aus | Kleine Einblendung (Toast) mit Absender und erster Zeile; Tippen öffnet den Chat im Dock |

- Der Schalter gilt **pro Gerät**. Zusätzlich gibt es „Für alle meine Geräte übernehmen“, gespeichert in den HA-Benutzerdaten (`frontend/set_user_data`, Schlüssel `chatassistant_reachable`, wie im AI-Sessions-Panel). Das Gerät gewinnt vor dem Benutzerwert.
- In den Integrationsoptionen kann der Admin die Funktion insgesamt abschalten (`global_reachability`, Standard an). Kein 🌍-Satz nötig, denn es verlässt nichts das Haus.
- Bitte nicht stören, Ruhezeiten und stummgeschaltete Kontakte gelten wie in der Karte, denn sie laufen über dieselbe `_handleIncomingCall`-Prüfung.

### 3.2 Station ohne Kartenbesuch
Beim Einschalten (auch über den Benutzerwert) legt die Laufzeit selbst eine Station an. Die ID wird erzeugt wie in der Karte (`station_…`), der Name nach dem Muster „Gerät (Benutzer)“ aus v2.13.0. Ohne Benutzerwert bleibt alles wie heute, es entsteht also keine Station ungefragt.

### 3.3 Klingel-Overlay nach dem Vorbild der Türklingel
- Das Overlay der Türklingel (`dock.showDoorbell` / `_syncDoorbellLayout`) wird verallgemeinert zu `dock.showRinging({kind: 'call'|'phone'|'doorbell'|'conference', …})`.
- Inhalt: Avatar/Initialen, Name, „Video-Anruf“ oder „Anruf“, große runde Knöpfe (Video annehmen, Ton annehmen, Ablehnen, ggf. „Nachricht statt Annehmen“ mit Schnellantworten). Touchziele mindestens 48 px, Escape oder Wischen schließt es in den PiP-Modus, ohne abzulehnen.
- Pro Gerät wählbar: **Vollbild** (Standard auf Tablets und kleinen Bildschirmen) oder **Karte oben rechts** (Desktop), damit es nicht mitten in der Arbeit alles verdeckt.
- Nach dem Annehmen geht es weiter wie heute: Das Dock wird `expanded` und kann mit „Minimieren“ ins PiP.
- Klingeln Türklingel und Anruf gleichzeitig, steht die Türklingel vorn und der Anruf darunter als Leiste.

### 3.4 Ton freischalten
- Ein globaler `pointerdown`/`keydown`-Listener (einmalig, passiv) entsperrt den AudioContext beim ersten Tippen irgendwo in HA.
- Solange der Ton gesperrt ist, zeigt das Overlay „🔇 Tippen für Klingelton“, und die Seite vibriert, wo möglich.
- Hinweis in den Einstellungen für Wandtablets: Fully Kiosk „Autoplay erlauben“ bzw. Chrome-Flag. Gehört in die Wiki-Seite.

### 3.5 Ein Tab übernimmt
- Mit `navigator.locks.request('chatassistant-station-<id>')` wird ein Tab zum **Leiter**. Nur er meldet die Station an, abonniert die Ereignisse und klingelt.
- Die anderen Tabs hören über `BroadcastChannel('chatassistant')` mit und zeigen dasselbe Overlay. „Annehmen“ in einem Nebentab holt das Gespräch per `focus`-Wechsel in diesen Tab (der Leiter gibt den Lock ab, der Nebentab übernimmt), sonst bleibt es im Leiter-Tab.
- Schließt der Leiter-Tab, bekommt automatisch der nächste Tab den Lock.
- Fallback ohne `navigator.locks` (alte WebViews): Verhalten wie heute.

### 3.6 Hintergrund
- Ist der Tab nicht sichtbar (`document.hidden`): Browser-Benachrichtigung über die Notification API, nur wenn sie im Overlay einmal erlaubt wurde. Dazu blinkt der Tab-Titel („📞 Anruf von …“).
- Companion-App im Hintergrund: Dort ist die WebSocket-Verbindung weg, deshalb übernimmt wie bisher der Push (v2.25.0). „Am Handy angenommen“ schließt das Overlay über `call_claimed_by_peer` (gibt es schon).

### 3.7 Leicht bleiben
- Ohne Karte startet die Laufzeit nur Signalisierung, Anwesenheit und Dock. Messenger, Transkription, WebRTC und JsSIP werden erst beim ersten Anruf geladen (`__caWebRtcLoading` / `__caJsSipLoading` sind schon lazy).
- Messen vorher/nachher: Ladezeit eines Dashboards ohne Karte, Speicher pro Tab, Ziel unter 5 % Unterschied.

---

## 4. Stufen

| Stufe | Inhalt | Größe |
| :--- | :--- | :--- |
| **G1** | Schalter „Auf allen HA-Seiten“ mit Häkchen, Anrufe offiziell, Station ohne Kartenbesuch, Ton-Freischaltung, Test im Test-HA | klein |
| **G2** | Tab-Absprache (Lock + BroadcastChannel), Hintergrund-Benachrichtigung, Tab-Titel | mittel |
| **G3** | Klingel-Overlay verallgemeinert (Vollbild/Karte), Festnetz und Konferenz-Einladung darin, Schnellantworten | mittel |
| **G4** | Neue Nachrichten als Toast, Benutzerwert „alle meine Geräte“, Admin-Schalter, schlanker Start ohne Karte | mittel |

Jede Stufe ist eine eigene Minor-Version. Tests: UI-Test mit Chromium (tests/ui aus E1h) mit zwei Tabs, einer Seite ohne Karte und gesperrtem Autoplay; echte HA-Tests für die Optionen.

---

## 5. Offene Fragen an Jan

1. Beim Klingeln standardmäßig **Vollbild** oder **kleine Karte**?
2. Sollen **neue Nachrichten** auch auf allen Seiten erscheinen oder nur Anrufe?
3. Einschalten **pro Gerät** reicht, oder gleich **pro Benutzer** für alle Geräte?
