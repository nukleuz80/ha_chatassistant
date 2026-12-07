# A0: Modulzuschnitt für den Umbau (Epic E1)

Stand: 07.12.2026, gemessen an v2.61.18. Gehört zu `PLAN_marktreife_messenger.md`, Abschnitt 5.
Das ist ein Plan, kein Code. Umgesetzt wird ab Januar 2027 als Epic **E1 Architektur**.

## 1. Warum

- Die Karte ist eine Datei mit **20 722 Zeilen** und 22 Klassen. `ChatAssistantCard` allein hat 10 530 Zeilen.
- Im Backend hat `session_manager.py` 3 919 Zeilen, `websocket.py` 2 168 und `config_flow.py` 2 090 mit 26 Schritten.
- Jede Messenger-Funktion aus E2–E7 würde diese Dateien weiter aufblähen. Außerdem lässt sich die Kartenlogik heute kaum einzeln testen: Die Node-Tests prüfen meist nur, ob bestimmter Text im Quellcode steht.

## 2. Regeln für den Umbau

1. **Nutzer merken nichts.** Gleiches Verhalten, gleiche Texte, gleiche Einstellungen. Ein Umbau-Schritt bringt keine Funktion mit.
2. **Weiter eine ausgelieferte Datei.** `cards/chatassistant-card.js` bleibt das, was HA lädt (mit `?v=`). Sie wird gebaut und eingecheckt, damit Marketplace-ZIP und manuelle Installation ohne Node funktionieren.
3. **Kein Framework.** Vanilla Custom Elements bleiben. Kein Lit, kein TypeScript im ersten Schritt.
4. **Ein Schnitt pro Version.** Jede Version löst genau einen Teil heraus, mit grünen Tests und einem Vergleich der Demo-Bilder (Abschnitt 6). Geht etwas schief, nimmt man nur diese Version zurück.
5. **Verschieben statt umschreiben.** Code wandert unverändert in die neue Datei. Aufräumen im selben Schritt nur, wenn ein Test es absichert.

## 3. Ist-Zustand der Karte (Zeilen)

| Teil | Zeilen | Inhalt |
| :--- | ---: | :--- |
| Kopf: Hilfen und Tabellen | 760 | Sprache (`caT`, `caTable`), Datum, Versionen, Toast, Kamera-Sheet, Automationsvorlagen |
| `CaChatE2ee` | 423 | Verschlüsselung im Anruf-Chat |
| `AudioSynthesizer`, `AudioLoopbackTester`, `CaResampler` | 238 | Klingeltöne, Mikrofontest, Resampling |
| `SignalingClient`, `RoomSignalingClient` | 687 | HA-Signalisierung und PeerJS-Raum |
| `CaFaceFxEngine` | 601 | Gesichtseffekte |
| `WebRTCManager` | 556 | Peer-Verbindungen |
| `ConsentDialog` | 80 | Zustimmung zum Mitschreiben |
| `CaVad`, `CaSttTap`, `CaSttSegment`, `TranscriptionEngine`, `CaPhoneTranscriber` | 850 | Transkription |
| `ChatOverlay` | 461 | Chat im Anruf |
| `CaPhoneClient` | 526 | Festnetz |
| `ChatAssistantRuntime`, `ChatAssistantDock` | 1 147 | Hintergrund-Runtime, Türklingel-Overlay auf allen Seiten |
| `ChatAssistantCard` | 10 530 | Karte (siehe unten) |
| `CaReader` | 113 | Vorlesen |
| `ChatAssistantMessenger` | 2 467 | Messenger-Reiter |
| `ChatAssistantPanel` + Türklingel-Start | 84 | Seitenleisten-Panel |
| `caEnTexts()` | 1 199 | englische Übersetzungstabelle |

`ChatAssistantCard` nach Bereichen (Methoden nach Namen grob zugeordnet):

| Bereich | Zeilen | Beispiele |
| :--- | ---: | :--- |
| CSS in `_render()` | 1 925 | ein einziger Template-String |
| Ansicht, Start, Stationen | 1 283 | `_updateView` (894), `_homeHtml`, `_startTabHtml` |
| Lebenszyklus, Allgemeines | 1 816 | `setConfig`, `hass`, `_initModules`, Hilfen |
| Signalisierung und Anrufe | 1 333 | `_onSignalingEvent` (282), `_startConference`, `_checkRemoteVideo` |
| Einstellungen, Datenschutz, Audio | 925 | `_settingsTabHtml`, `_bindPrivacyModal`, `_openTxTest` |
| Festnetz | 851 | `_phoneTabHtml`, `_bindPhoneTab`, `_renderPhoneOverlay` |
| Chat im Anruf | 821 | `_bindChatControls`, `_receiveChatMessage`, `_sendChatMedia` |
| Protokolle und Anrufliste | 548 | `_showTranscriptDialog`, `_historyTabHtml` |
| Automationen, Brainstorm | 477 | `_openBrainstormPicker`, `_loadAutomationsFallback` |
| Freunde | 263 | Einladung, Raum-Code |
| Statistik | 209 | `_statsTabHtml` |
| Türklingel | 78 | Schnappschüsse |

## 4. Zielbild der Karte

```
frontend/
  package.json            esbuild als einzige Abhängigkeit, Skripte build und check
  build.mjs               bündelt src/index.js nach cards/chatassistant-card.js (IIFE, kein Minify)
  src/
    index.js              importiert alles in der heutigen Reihenfolge, registriert die Elemente
    core/
      i18n.js             caLangCode, caT, caK, caTable, caSetLang, caLocale
      i18n-en.js          caEnTexts()
      format.js           caFmt, caMsgTime, Dauer, Escape
      ui.js               caToast, Kamera-Sheet, kleine DOM-Helfer
      version.js          CA_VERSION, Feature-Flags, caVersionCompat
    audio/                AudioSynthesizer, AudioLoopbackTester, CaResampler, Klingelton-Muster
    crypto/e2ee.js        CaChatE2ee
    signaling/            SignalingClient, RoomSignalingClient
    webrtc/               WebRTCManager, CaFaceFxEngine
    transcription/        CaVad, CaSttTap, CaSttSegment, TranscriptionEngine, CaPhoneTranscriber, ConsentDialog
    phone/client.js       CaPhoneClient
    overlay/chat.js       ChatOverlay
    runtime/              ChatAssistantRuntime, ChatAssistantDock, globaler Türklingel-Start
    card/
      card.js             Klasse ChatAssistantCard: Lebenszyklus, Ansicht, Start
      styles.js           CSS aus _render() als String
      calls.js            Signalisierung und Anrufe
      chat.js             Chat im Anruf
      phone-tab.js        Festnetz-Reiter
      transcripts.js      Protokolle und Anrufliste
      stats.js            Statistik
      automations.js      Automationen und Brainstorm
      settings.js         Einstellungen, Datenschutz, Audio-Dialog
      friends.js          Freunde
    messenger/            ChatAssistantMessenger (später nach Liste, Verlauf, Eingabe geteilt), CaReader
    panel.js              ChatAssistantPanel
```

**Wie die Karte zerfällt, ohne umgeschrieben zu werden:** Die Bereiche werden Objekte mit Methoden, die an die Klasse gehängt werden:

```js
// card/stats.js
export const statsMethods = {
  _statsTabHtml() { /* unverändert */ },
  _statsCompute() { /* unverändert */ },
};
// card/card.js
Object.assign(ChatAssistantCard.prototype, statsMethods, phoneTabMethods, /* … */);
```

`this` bleibt die Karte, kein Aufruf ändert sich. Das ist bewusst schlicht. Echte Controller-Klassen mit eigenem Zustand erst, wenn ein Bereich danach ohnehin neu gebaut wird, etwa der Messenger in E2.

**Gemeinsame Namen:** Heute kennt jede Klasse alle Konstanten der Datei. Nach dem Schnitt importiert jedes Modul, was es braucht. Damit nichts vergessen wird, baut der Build mit `--bundle` und prüft unbekannte Namen. Zusätzlich läuft ESLint mit der Regel `no-undef` in `check`.

## 5. Zielbild Backend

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

## 6. Absicherung vor dem ersten Schnitt

1. **Demo-Testaufbau ins Repo:** `tests/ui/` mit der Demo-Seite (Beispieldaten, Hell/Dunkel, DE/EN) und `demoshot.js`, die schon die Bilder für D14 gemacht haben. Sie liegen heute nur in `~/ca-perf`.
2. **Bildvergleich:** Vor jedem Schnitt werden 10 feste Ansichten fotografiert (Start, Festnetz, Protokolle, Anrufe, Statistik, Einstellungen, Audio-Dialog, Messenger mit offenem Chat, Handy hell, englisch). Danach wird verglichen. Erlaubt sind 0 Pixel Unterschied, außer der Versionsnummer.
3. **Bundle-Test:** Ein Node-Test baut `frontend/src` neu und vergleicht das Ergebnis mit der eingecheckten Datei. So kann niemand nur die gebaute Datei ändern. Der Test läuft auch in GitHub Actions.
4. **Echte Modultests:** Neue Node-Tests importieren Module direkt (zuerst `core/i18n`, `core/format`, Statistik-Berechnung, Signal-Parser). Die alten Tests, die nur Quelltext durchsuchen, laufen so lange weiter, wie sie passen. Danach werden sie ersetzt.
5. Die 154 HA-Tests bleiben unverändert der Maßstab für das Backend.

## 7. Reihenfolge

Zuerst die Teile ohne Abhängigkeiten zur Karte, zuletzt die Karte selbst. Jede Zeile ist eine Version.

| Schritt | Version | Inhalt | Risiko |
| :- | :- | :--- | :- |
| 1 | 2.62.0 | `frontend/` mit esbuild, `src/index.js` enthält zunächst die ganze Datei unverändert; Bundle-Test, `tests/ui` mit Bildvergleich | klein |
| 2 | 2.62.1 | `core/` (Sprache, Formate, Toast, Version) und `i18n-en.js` | klein |
| 3 | 2.62.2 | `audio/`, `crypto/e2ee.js` | klein |
| 4 | 2.62.3 | `transcription/` | mittel |
| 5 | 2.62.4 | `signaling/`, `webrtc/` | mittel |
| 6 | 2.62.5 | `phone/client.js`, `overlay/chat.js`, `runtime/` | mittel |
| 7 | 2.62.6 | `messenger/`, `panel.js` | mittel |
| 8 | 2.62.7 | `card/styles.js` (CSS heraus) | klein |
| 9 | 2.62.8–2.62.15 | Kartenbereiche einzeln: Statistik, Automationen, Freunde, Festnetz-Reiter, Protokolle, Einstellungen, Chat, Anrufe | mittel |
| 10 | 2.63.0 | Backend: `websocket.py` aufteilen | klein |
| 11 | 2.63.1–2.63.5 | Backend: `session_manager.py` in fünf Teile | hoch bei `calls.py` |
| 12 | 2.63.6 | `config_flow.py` + `options/` | mittel |
| 13 | 2.64.0 | Messenger: Fähigkeitsflags und gemeinsames Nachrichtenmodell | mittel |

Danach beginnt E2 (Basis-Parität) auf dem neuen Zuschnitt.

**Aufwand:** etwa drei bis vier Wochen im Januar. Die Schritte 1–8 sind mechanisch und lassen sich zügig machen. Die Kartenbereiche und `calls.py` brauchen jeweils einen Gerätetest durch Jan (Anruf zwischen zwei Geräten, Festnetz, Konferenz).

## 8. Risiken und Gegenmittel

| Risiko | Gegenmittel |
| :--- | :--- |
| Reihenfolge beim Laden ändert sich (Konstanten, `customElements.define`, Türklingel-Start) | `index.js` importiert in der heutigen Reihenfolge, Registrierung erst am Ende. Bildvergleich und Laden im Test-HA nach jedem Schritt |
| Ein Name fehlt nach dem Verschieben | ESLint `no-undef`, Build bricht ab |
| Datei wird größer oder langsamer | kein Minify im ersten Schritt, Größe im Bundle-Test auf ±2 % prüfen |
| Jemand ändert nur die gebaute Datei (andere Agenten, Hotfix) | Bundle-Test schlägt fehl. Hinweis oben in der gebauten Datei: „Nicht bearbeiten, Quelle in frontend/src“ |
| Marketplace-ZIP ändert sich | `release.yml` bleibt gleich, gezippt wird weiter nur `custom_components/chatassistant` |
| Backend-Umbau bricht Remote-Anrufe zwischen alten und neuen Versionen | Protokoll bleibt gleich. HA-Tests für Remote-Signale laufen bei jedem Schritt. Gerätetest mit einer zweiten Instanz (Test-HA) |

## 9. Was ausdrücklich nicht dazugehört

- Kein neues Aussehen, keine neuen Funktionen, keine geänderten Texte.
- Kein TypeScript, kein Lit, kein Minify. Das lässt sich später einzeln entscheiden.
- Matrix-Verschlüsselung und Messenger-Anrufe bleiben bei E7.
