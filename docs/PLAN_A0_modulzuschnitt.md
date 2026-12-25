# A0: Modulzuschnitt für den Umbau (Epic E1)

Stand: 25.12.2026, gemessen an der Karte von beta mit 37 439 Zeilen. Gehört zu `PLAN_marktreife_messenger.md`, Abschnitt 5. Die erste Fassung vom 07.12.2026 kannte Babyphone und Klingelseite noch nicht.

Der Umbau läuft auf dem Zweig `umbau/karte`. **Die Schritte 1 bis 5 und alle Teile, die ohne Änderung an der Karte gehen, sind gebaut:** Dazu kommt `CaBabyphone` als erste Klasse aus mehreren Modulen (Schritt 6b). Die Karte liegt in 136 Quelldateien unter `frontend/src/`, 75 davon sind echte Module. Die Arbeitsweise beschreibt [CARD_SOURCES.md](CARD_SOURCES.md).

## 1. Warum

- Die Karte ist eine Datei mit 37 439 Zeilen, fast doppelt so viele wie Anfang Dezember. `ChatAssistantCard` allein hat rund 13 100 Zeilen, der Messenger 6 200, das Babyphone 4 400.
- Die Kartenlogik lässt sich kaum einzeln testen. Viele Node-Tests schneiden Funktionen aus dem Quelltext oder prüfen, ob ein Text darin steht.

## 2. Regeln für den Umbau

1. **Nutzer merken nichts.** Gleiches Verhalten, gleiche Texte, gleiche Einstellungen. Ein Umbau-Schritt bringt weder Funktion noch Fehlerbehebung mit. Fehler werden in beta behoben.
2. **Weiter eine ausgelieferte Datei.** `cards/chatassistant-card.js` bleibt das, was HA lädt (mit `?v=`), und bleibt eingecheckt.
3. **Kein Framework.** Kein Lit, kein TypeScript, kein Minify.
4. **Ein Bereich pro PR**, mit grünen Tests. Geht etwas schief, nimmt man nur diesen PR zurück.
5. **Verschieben statt umschreiben, und die Reihenfolge bleibt.** Solange der Code in der Karte an derselben Stelle steht, lassen sich Fixes aus beta fast ohne Konflikte übernehmen.

## 3. Heutiger Zuschnitt der Karte

Die Teile stehen in `frontend/src/parts.txt` in der Reihenfolge, in der sie zusammengesetzt werden.

| Ordner | Zeilen | Dateien | Inhalt |
| :--- | ---: | ---: | :--- |
| `header.js` | 17 | 1 | Kopfkommentar, Version, Adressen |
| `core/` | 3 838 | 22 | Sprache, englische Tabelle (2 136), Versionsvergleich, Konstanten, Klingelstatus, Chat-Bausteine, Foto und QR, Fehlerbericht, Speicher, Rechte, Station, signierte Adressen, Ungelesen-Zähler der Seitenleiste, Berechnung der Statistik |
| `ui/` | 513 | 3 | gemeinsame Styles, Bytes und Base64, Toast und Dialoge |
| `crypto/` | 167 | 1 | Verschlüsselung im Anruf-Chat |
| `audio/` | 542 | 5 | Sprachnachricht, Klingeltöne, Gerätewahl mit Mikrofontest, Mikrofonzugriff, Wiedergabe-Sitzung |
| `signaling/` | 728 | 2 | Signalisierung über HA und für Räume |
| `webrtc/` | 1 644 | 4 | Gesichtseffekte, Bildschirm teilen, Verbindungen, Wartezeiten beim Netzwechsel |
| `transcription/` | 1 030 | 4 | Zustimmung, Spracherkennung, Festnetz-Mitschrift |
| `overlay/` | 477 | 1 | Chat im Anruf |
| `phone/` | 532 | 1 | Festnetz-Client |
| `runtime/` | 2 682 | 6 | gemeinsamer Zustand, Browser-Tabs, Hintergrund-Runtime, Dock mit Klingelbild, Start auf allen Seiten |
| `camera/` | 734 | 2 | Kamerabild, Player |
| `babyphone/` | 4 464 | 18 | Erkennung, Nachtbild, Einschlafmusik, Kinderzimmer, Zoom, Fernsteuerung. `CaBabyphone` selbst in `controller`, `panel`, `menu`, `sender`, `viewer`, zusammengesetzt in `index` |
| `card/` | 13 084 | 34 | `ChatAssistantCard` nach Bereichen, von `lifecycle` bis `versions` |
| `messenger/` | 7 209 | 30 | Formate, Vorlesen, `ChatAssistantMessenger` nach Bereichen, Familiengruppe |
| `register.js`, `panel.js` | 81 | 2 | Elemente anmelden, Seitenleisten-Panel |

**Module sind bisher:** alle Teile außer `register.js` und den Stücken von `ChatAssistantMessenger` und `ChatAssistantCard`, siehe unten. Die Zeilenzahlen enthalten die `import`-Zeilen.

**Was sich nicht so einfach umstellen lässt:** Drei Klassen sind über mehrere Dateien geschnitten (`card/`, `messenger/`, die fünf genannten Babyphone-Dateien). Eine solche Datei enthält nur Methoden und ist allein kein gültiges JavaScript. Das löst erst Abschnitt 4.

**Bewusst groß geblieben:** `card/render.js` (2 175 Zeilen, fast nur CSS), `card/update-view.js` (1 045) und `messenger/shell.js` (1 013, zur Hälfte CSS) sind je eine einzige Methode. Sie zu teilen ändert Code und gehört deshalb nicht in Schritt 1.

## 4. Echte Module: Braucht es esbuild?

**Entschieden am 25.12.2026: nein.** Das eigene Skript lässt beim Zusammensetzen die Zeilen mit `import` und das Wort `export` weg. Alle Namen der Karte liegen schon heute in einem gemeinsamen Bereich und sind eindeutig.

| | eigenes Skript | esbuild |
| :--- | :--- | :--- |
| Ergebnis | dieselbe Karte wie heute, Kommentare und Reihenfolge bleiben | neu geschriebene Datei |
| Node-Tests | laufen weiter | Versuch vom 25.12.: 203 von 216 gemeldeten Tests scheitern. esbuild schreibt etwa `var X = class` statt `class X` und lässt die meisten Kommentare weg |
| Prüfung in der CI | ohne `npm install` | braucht `npm install`, also eine Änderung an `ci.yml` |
| Fixes aus beta übernehmen | Zeilen passen zueinander | die Karte sieht überall anders aus |
| Findet fehlende Importe | ja, mit eigener Prüfung und bekannten Grenzen | ja, zum Teil |

esbuild lohnt sich erst, wenn wir fremde Pakete einbinden oder die Karte verkleinern wollen. Dann müssen vorher die Tests, die den Quelltext lesen, auf Importe umgestellt sein.

**So arbeitet das Skript (Schritt 2):** Erlaubt ist je eine feste Schreibweise für `import` und `export`, alles andere bricht den Bau mit Datei und Zeile ab. `split` setzt beides wieder ein. Fehlende, überflüssige und doppelte Namen werden gemeldet. Die Regeln und die Grenzen dieser Prüfung stehen in [CARD_SOURCES.md](CARD_SOURCES.md).

**So zerfallen die drei großen Klassen:** Jeder Bereich wird eine kleine Klasse mit unveränderten Methoden. Ein Helfer überträgt sie:

```js
// card/stats.js
export class CardStats {
  _statsTabHtml() { /* unverändert */ }
}
// register.js, vor customElements.define
caMixin(ChatAssistantCard, CardStats, CardFriends /* … */);
```

`caMixin` kopiert mit `Object.defineProperties`. So bleiben Getter und Setter erhalten, und die Methoden sind wie heute nicht aufzählbar. `this` bleibt die Karte. Gegenüber `Object.assign` mit Objekten aus der ersten Fassung braucht das keine Kommas zwischen den Methoden, also pro Bereich nur wenige geänderte Zeilen. Eigenschaften dieser Klassen, die das verhindern würden, gibt es nicht: `super` steht nur in den Konstruktoren, private Felder kommen nicht vor.

**Vorsicht bei Kreisen:** Führt Node die Dateien einzeln aus, zählt die Reihenfolge der Importe. Tabellen, die beim Laden `caT` oder `caTable` aufrufen, dürfen deshalb nur Dateien aus `core/` importieren, die selbst nichts aus Karte oder Messenger brauchen. Bisher gibt es einen Kreis: `runtime/runtime.js` und `runtime/global-start.js` rufen sich gegenseitig auf, aber erst nach dem Laden.

## 5. Backend

Stand: `websocket.py` ist nach `ws/` aufgeteilt (E1f), `session/` und `config_flow_steps/` sind angelegt. `session_manager.py` hat noch 1 461 Zeilen, `config_flow.py` 1 479. Die Tabelle ist das Zielbild der ersten Fassung mit den Zahlen von damals, der Rest folgt nach der Karte.

| Heute | Ziel | Inhalt |
| :--- | :--- | :--- |
| `session_manager.py` (3 919) | `session_manager.py` hält nur noch die Teile (Komposition) | Aufbau, Laden, Entladen, Konfiguration |
| | `stations.py` | Anmelden, Abmelden, Präsenz, Umbenennen |
| | `calls.py` | Anruf starten, annehmen, ablehnen, beenden, Rundruf, ICE. `_async_handle_partner_signal` (460 Zeilen) wird hier in einen Handler pro Signaltyp geteilt |
| | `conference.py` | Hauskonferenz beitreten und verlassen |
| | `transcript_manager.py` | Protokolle speichern, KI-Zusammenfassung, Telefon-Protokolle |
| | `remote_link.py` | Remote-Posts, Ring-Timer, Weiterleiten an Partner |
| | `privacy.py` (gibt es) | Datenschutz-Übersicht, Export, Diagnose dazu |
| `websocket.py` (2 168) | `ws_calls.py` | Anruf, ICE, Renegotiate, Konferenz, Chat-Schlüssel |
| | `ws_phone.py` | 8 Festnetz-Befehle |
| | `ws_transcripts.py` | Protokolle, Mitschreib-Zustimmung, Anrufliste |
| | `ws_friends.py` | Freunde, Adressen, Ping |
| | `ws_settings.py` | Präsenz, Nicht stören, Lautlos, Stummschaltungen, Klingeltöne, Datenschutz |
| | `ws_automations.py` | Automationen, Brainstorm, Schnappschüsse |
| `config_flow.py` (2 090, 26 Schritte) | `config_flow.py` + `options/` | eine Datei je Menübereich (Karte, Türklingel, Festnetz, KI, Vorlesen, Datenschutz …), gemeinsame Schemas in `options/schemas.py` |

`websocket_messenger.py` und `messenger/*` bleiben, wie sie sind. Dort kommen in E1 nur die Fähigkeitsflags (`capabilities`) und das gemeinsame Nachrichtenmodell dazu (Plan Abschnitt 5, Punkte 2 und 3).

## 6. Absicherung

1. **Gleichstand:** `tests/test_card_sources.js` vergleicht Quellen und Karte Byte für Byte. Der Test läuft in der heutigen CI mit `node --test tests/*.js` mit.
2. **UI-Tests** in `tests/ui` für jeden PR. Solange die Karte Byte für Byte gleich bleibt, ist ein Bildvergleich überflüssig. Ab dem ersten Bereich mit `caMixin` gehört er dazu.
3. **Modultests:** Jeder Bereich, der ein echtes Modul wird, bekommt Tests, die ihn direkt importieren (E1h). Tests, die nur Quelltext durchsuchen, werden dabei ersetzt.
4. **CI:** `ci.yml` startet nur bei PRs gegen `main` und `beta`. Für PRs gegen `umbau/karte` zählen die lokalen Ergebnisse, bis der Zweig dort eingetragen ist.

## 7. Reihenfolge

Zuerst die Teile ohne Abhängigkeiten, zuletzt die Karte selbst. Jede Zeile ist mindestens ein PR gegen `umbau/karte`.

| Schritt | Inhalt | Risiko |
| :- | :--- | :- |
| 1 | Quelldateien, Skript, Gleichstand-Test ✅ | klein |
| 2 | Skript versteht `import`/`export`, Test für fehlende Importe; als Erstes `core/i18n`, `core/i18n-en`, `core/version`, `core/statistics`, dazu `core/escape` und `core/escape-map`, weil `core/version` sie braucht ✅ | klein |
| 3 | übriges `core/`, `ui/`, `crypto/`, `audio/`, dazu `header.js` und `runtime/frontend-hass.js`, weil andere Module sie brauchen; sechs Tests importieren jetzt direkt ✅ | klein |
| 4 | `transcription/`, `signaling/`, `webrtc/` ✅ | mittel |
| 5 | `phone/`, `overlay/`, `camera/`, `runtime/`, dazu drei Helferteile aus `messenger/` und `babyphone/`, die sie brauchen ✅ | mittel |
| 6a | `babyphone/`: Musik, Nachtbild, Erkennung, Zoom und die übrigen eigenständigen Teile, dazu `messenger/reader`, `messenger/family-group` und `panel.js` ✅ | klein |
| 6b | `CaBabyphone` mit `caMixin` ✅. Hier ändert sich die Karte zum ersten Mal, deshalb Übernahme erst nach der stabilen 1.1.0 | mittel |
| 7 | `messenger/`: die Klasse je Bereich, danach `register.js` | mittel |
| 8 | `card/`: Statistik, Automationen, Freunde, Navigation, Protokolle, Einstellungen, Xplora, Festnetz-Reiter, Kameras | mittel |
| 9 | `card/`: Chat, Konferenz, Anrufe | hoch |
| 10 | CSS aus `card/render.js` und `messenger/shell.js` in eigene Dateien, `card/update-view.js` je Ansicht teilen | mittel |
| 11 | Backend: Rest von E1e und E1g | mittel |

Solange die gebaute Karte Byte für Byte gleich bleibt, braucht ein Schritt keinen eigenen Gerätetest. Vor 1.3.0 testet Jan gesammelt: Anruf zwischen zwei Geräten, Festnetz, Konferenz, Babyphone.

## 8. Risiken und Gegenmittel

| Risiko | Gegenmittel |
| :--- | :--- |
| Reihenfolge beim Laden ändert sich | `parts.txt` legt sie fest, sie bleibt wie heute |
| Ein Name fehlt nach dem Verschieben | Test auf fehlende Importe, UI-Tests |
| Jemand ändert nur die Karte (Hotfix, anderer Agent) | Gleichstand-Test schlägt fehl und nennt den Befehl, `split` übernimmt die Änderung |
| Fix aus beta trifft genau einen Teilanfang | `split` bricht ab und nennt die Datei, es schreibt nichts |
| Version steht nur in der Karte | nach dem Hochzählen `split`, siehe [CARD_SOURCES.md](CARD_SOURCES.md) |
| Marketplace-ZIP ändert sich | gezippt wird weiter nur `custom_components/chatassistant` |

## 9. Was ausdrücklich nicht dazugehört

- Kein neues Aussehen, keine neuen Funktionen, keine geänderten Texte.
- Die eigenständigen Dateien neben der Karte (`door-sign.mjs`, `doorbell-setup.mjs`, `system-check.mjs`, `babyphone/`, `xplora-*.js`) bleiben, wie sie sind.
