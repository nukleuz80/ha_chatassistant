# Plan: Marktreife, Release-Züge und Messenger-Parität ab 2027

Stand: 07.12.2026 (Zeitplan neu: Release-Züge statt Feature-Freeze, Abschnitt 6) · erstellt 06.12.2026 mit v2.61.1

## 1. Ziel und Leitlinien

**Langfristiges Ziel:** ChatAssistant kann alles, was man von WhatsApp, Telegram, Signal, Discord und Matrix kennt, in einer Oberfläche in Home Assistant, und es läuft **lokal**.

**Kurzfristiges Ziel:** Mit dem stabilen Zug am **11.01.2027** ist ChatAssistant so stabil und gut dokumentiert, dass das Marketing beginnt. Bis dahin sind Änderungen erlaubt (Abschnitt 6).

Leitlinien:

1. **Lokal zuerst.** Alles läuft im eigenen Home Assistant und in lokalen Apps (WAHA, signal-cli, Telethon, Matrix-Client, Discord-Bot). Keine eigene Cloud, kein Konto bei uns.
2. **Privatsphäre ist Sache der Nutzer.** Manche Funktionen schwächen sie, etwa Messenger-Brücken, KI-Auswertung über Cloud-Assistenten, Nabu-Casa-Fernzugriff oder Push-Bilder. Diese Funktionen sind **aus, bis man sie einschaltet**. Beim Einschalten steht ein Satz dazu, was dabei das Haus verlässt. Wer sie einschaltet, trägt die Verantwortung.
3. **Änderungen jederzeit, stabil im Zug.** Neue Funktionen und Fixes kommen sofort als Pre-release. Alle zwei Wochen montags wird ein Stand stabil. Der Feature-Freeze vom 06.12. ist am 07.12. aufgehoben (Jan).
4. **Kleine Schritte.** Jede Aufgabe passt in eine Sitzung, also etwa eine Patch-Version: Änderung, Test, Tag. Das schont das Kontingent und hält jeden Stand rückrollbar.
5. **Ein Feature nur, wenn mindestens ein Messenger es wirklich kann.** Die Oberfläche zeigt pro Chat nur, was das jeweilige Modul unterstützt. Dafür gibt es Fähigkeitsflags, siehe Abschnitt 5.

## 2. Ist-Stand der Messenger-Ansicht (geprüft im Code, v2.61.1)

| Bereich | Vorhanden | Anmerkung |
| :--- | :--- | :--- |
| Chatliste, ungelesen, angepinnt, stumm | ✅ | pro Modul, Reiter je Messenger (v2.13.3) |
| Text senden, Antworten/Zitat | ✅ | |
| Fotos, Videos, Dateien, Sprachnachricht aufnehmen | ✅ | Upload über HA, Sprachnachricht per MediaRecorder |
| Sprachnachrichten abschreiben (HA-STT) | ✅ | Cache in `.storage/chatassistant.transcripts` |
| Lesebestätigungen, Gelesen markieren | ✅ | `read_markers.py` |
| Suche im Chat mit Treffer-Markierung | ✅ | `chatassistant/messenger/search`, `<mark>`, Sprung zur Nachricht |
| Medien / Dokumente / Links als Reiter | ✅ | Galerie seit v2.21.0, generisch über `async_list_media` |
| Geplante Nachrichten | ✅ | `scheduled.py` |
| WhatsApp-Export importieren, lokales Archiv mit Suche | ✅ | SQLite-Archiv `archive.py` |
| Neue Unterhaltung starten | ✅ | `new_chat` |
| Reaktionen (Emoji auf Nachricht) | ❌ | |
| Nachricht bearbeiten | ❌ | |
| Für alle löschen | ❌ | |
| Weiterleiten | ❌ | |
| „schreibt …“-Anzeige, online/zuletzt online | ❌ | Python kennt Teile, die Karte zeigt nichts |
| @Erwähnungen | ❌ | |
| Emoji-Auswahl, Sticker, GIF | ❌ | Sticker werden nur angezeigt |
| Entwürfe pro Chat | ❌ | |
| Linkvorschau | teilweise | prüfen |
| Markierte (Stern-)Nachrichten | ❌ | |
| Umfragen | ❌ | |
| Standort senden/anzeigen | ❌ | |
| Kontakt (vCard) teilen | ❌ | |
| Suche über alle Chats und Messenger | ❌ | nur im Archiv |
| Chat-Info-Seite (Profil, Mitglieder, Medien-Reiter, Stummschalten) | teilweise | Galerie ja, Info-Seite nein |
| Chatliste filtern (Ungelesen, Gruppen, Favoriten) | ❌ | |
| Gruppen verwalten (Mitglieder, Admin, Beschreibung) | ❌ | |
| Status/Stories, Kanäle | ❌ | niedrige Priorität |
| Selbstlöschende / einmal ansehen | ❌ | niedrige Priorität |
| Anrufe über die Messenger | ❌ | eigene Anrufe gibt es, Messenger-Anrufe kaum lokal machbar |

## 3. Erste Gap-Analyse mit Einschätzung

Aufwand: **S** = eine Sitzung, **M** = 2–3 Sitzungen, **L** = mehr als 3.
Machbarkeit: was das lokale Gateway heute kann. Bei WAHA hängt das von der Engine ab (WEBJS, NOWEB, GOWS). Das wird in der Recherche (Abschnitt 4) verifiziert.

| # | Funktion | WA (WAHA) | TG (Telethon) | Signal (cli) | Discord | Matrix | Aufwand | Prio | Begründung |
| :- | :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :--- |
| F1 | Reaktionen anzeigen + setzen | ✅ | ✅ | ✅ | ✅ | ✅ | M | **P1** | täglich genutzt, alle Gateways können es |
| F2 | „schreibt …“ + online-Status | ✅ | ✅ | ✅ | ✅ | ✅ | M | **P1** | fühlt sich „lebendig“ an, nur Ereignisse durchreichen |
| F3 | Bearbeiten (Anzeige „bearbeitet“, selbst bearbeiten) | ✅ | ✅ | ✅ | ✅ | ✅ | M | **P1** | Standard seit 2023 |
| F4 | Für alle löschen + gelöschte anzeigen | ✅ | ✅ | ✅ | ✅ | ✅ | S–M | **P1** | |
| F5 | Weiterleiten (auch zwischen Messengern) | ✅ | ✅ | ✅ | ✅ | ✅ | M | **P1** | messengerübergreifend = Alleinstellungsmerkmal |
| F6 | Globale Suche über alle Chats + Messenger, Treffer markiert, Reiter Nachrichten/Medien/Links/Dokumente | teilw. | ✅ | lokal | ✅ | ✅ | L | **P1** | Jans Kernwunsch, baut auf Archiv + `async_search` auf |
| F7 | Chat-Info-Seite mit Reitern (Info, Medien, Dokumente, Links, Mitglieder) | ✅ | ✅ | ✅ | ✅ | ✅ | M | **P1** | bündelt vorhandene Galerie, wie WhatsApp |
| F8 | Emoji-Auswahl im Eingabefeld | – | – | – | – | – | S | **P2** | rein Karte |
| F9 | @Erwähnungen in Gruppen | ✅ | ✅ | ✅ | ✅ | ✅ | M | **P2** | |
| F10 | Entwürfe pro Chat behalten | – | – | – | – | – | S | **P2** | rein Karte (localStorage) |
| F11 | Chatliste filtern (Ungelesen, Gruppen, Favoriten) | – | – | – | – | – | S | **P2** | rein Karte |
| F12 | Markierte Nachrichten (Stern) | ✅ | (lokal) | (lokal) | (lokal) | (lokal) | M | **P2** | lokal speicherbar, wo das Netz es nicht kennt |
| F13 | Linkvorschau beim Senden und Empfangen | ✅ | ✅ | ✅ | ✅ | ✅ | M | **P2** | Datenschutz: Vorschau lokal abrufen, abschaltbar |
| F14 | Standort senden/anzeigen (Karte, HA-Zonen) | ✅ | ✅ | ❌ | ❌ | ✅ | M | **P2** | HA-Bezug: „Ich bin zu Hause“ |
| F15 | Kontakt teilen (vCard, aus Telefonbuch) | ✅ | ✅ | ✅ | ❌ | ❌ | S–M | **P3** | Telefonbuch gibt es schon |
| F16 | Umfragen erstellen/abstimmen | ✅ (GOWS) | ✅ | ✅ | ✅ | ✅ | L | **P3** | |
| F17 | Sticker/GIF senden | ✅ | ✅ | ✅ | ✅ | ✅ | M | **P3** | |
| F18 | Gruppen verwalten | ✅ | ✅ | ✅ | teilw. | ✅ | L | **P3** | |
| F19 | Mehrfachauswahl (löschen, weiterleiten, kopieren) | – | – | – | – | – | M | **P3** | rein Karte, braucht F4/F5 |
| F20 | Selbstlöschend / einmal ansehen | ✅ | ✅ | ✅ | ❌ | ❌ | M | **P4** | |
| F21 | Status/Stories, Kanäle | teilw. | ✅ | ✅ | ❌ | ❌ | L | **P4** | wenig Nutzen im Smart Home |
| F22 | Member-Tags, Ereignisse in Gruppen | teilw. | – | – | ✅ | – | M | **P4** | WhatsApp-Neuheit Jan. 2026 |
| F23 | Anrufe über Messenger | ❌ | teilw. | ❌ | ❌ | teilw. | L+ | **P4** | lokal kaum machbar; eigene Anrufe vorhanden |

Was ChatAssistant **besser** kann als die Messenger-Apps und im Marketing nach vorne gehört:

- alle Messenger in **einer** Oberfläche, im eigenen HA
- Weiterleiten zwischen Messengern (F5)
- Sprachnachrichten lokal abschreiben, KI-Auswertung, Protokoll → Brainstorm
- Echo vorlesen, Merken in To-do/Brainstorm, Türklingel, Hauskonferenz, Festnetz
- lokales Archiv mit Suche, unabhängig vom Telefon

## 4. Aufgabe: ausführliche Recherche (R1–R6)

Ergebnis: pro Messenger eine Funktionsliste. Sie kommt als Matrix in `docs/MESSENGER_FEATURES.md` und ersetzt die Tabelle in Abschnitt 3.

| # | Aufgabe | Ergebnis |
| :- | :--- | :--- |
| R1 | WhatsApp: Funktionsliste aus dem offiziellen Blog 2024–2026 und der Hilfe | Liste mit „können wir / Gateway kann / geht nicht“ |
| R2 | WAHA: Engine-Tabelle (WEBJS/NOWEB/GOWS) gegen die Liste; welche Engine läuft bei uns | Empfehlung, welche Engine man nutzen sollte |
| R3 | Telegram (Telethon), Signal (signal-cli REST), Discord (Bot-API), Matrix (Client-Server-API): dasselbe | je eine Spalte |
| R4 | Vergleichbare Projekte (Beeper/Matrix-Bridges, Franz/Ferdium, mautrix): was lösen sie wie | Ideen + Abgrenzung fürs Marketing |
| R5 | Jede Lücke bewerten: Nutzen, Aufwand, Datenschutzwirkung, Machbarkeit pro Gateway | Prio P1–P4 je Zeile |
| R6 | Abgleich mit dem Backlog: Doppeltes zusammenlegen, Veraltetes schließen | aufgeräumtes BACKLOG |

Die Recherche ist reine Lese- und Schreibarbeit ohne Code. Sie läuft im Dezember parallel zum Bugfixing (je eine Sitzung, R1–R6).

## 5. Aufgabe: Code besser sortieren (Architektur-Analyse)

### Befund (v2.61.1)

| Datei | Zeilen | Problem |
| :--- | ---: | :--- |
| `cards/chatassistant-card.js` | 19 257 | eine Datei mit 22 Klassen (WebRTC, Signalisierung, Transkription, Telefon, Dock, Karte, Messenger, Panel); `ChatAssistantCard` allein ~10 000 Zeilen; CSS als Strings dazwischen |
| `session_manager.py` | 3 883 | Stationen, Anrufe, Konferenz, Protokolle, Remote, Push, KI in einer Klasse (teilweise Mixins) |
| `websocket.py` | 2 167 | alle WS-Befehle außer Messenger in einer Datei |
| `config_flow.py` | 2 008 | sehr viele Optionsschritte |
| `messenger/*.py` | 555–1 032 | ordentlich getrennt, gemeinsame Basisklasse, aber ohne Fähigkeitsflags |

### Vorschlag

1. **Karte in ES-Module zerlegen, mit Build-Schritt.**
   - Quellcode unter `frontend/src/` (z. B. `webrtc/`, `signaling/`, `transcription/`, `phone/`, `messenger/`, `ui/dialogs.js`, `ui/styles/*.css.js`, `card.js`, `panel.js`).
   - **esbuild** bündelt das in die bekannte eine Datei `cards/chatassistant-card.js`. Die Integration liefert weiter eine Datei mit `?v=` aus, Cache-Busting und Marketplace-Installation bleiben gleich.
   - Die gebündelte Datei wird mit eingecheckt, damit Installationen ohne Build-Werkzeug funktionieren. Ein Test prüft, dass Bundle und Quellcode zusammenpassen.
   - Kein Framework-Wechsel: Wir bleiben bei Vanilla Custom Elements. Lit würde alles umschreiben, ohne dass Nutzer etwas davon merken. Stattdessen kommen kleine Helfer für Templates und Event-Delegation dazu.
   - Zerlegen schrittweise: jeweils eine Klasse pro Version herauslösen, Verhalten unverändert, Browser-Testaufbau als Absicherung.
2. **Fähigkeitsflags für Messenger** (`MessengerModule.capabilities`: `reactions`, `edit`, `delete_all`, `typing`, `polls`, `location` …).
   - `chatassistant/messenger/modules` liefert sie mit.
   - Die Karte blendet Knöpfe danach ein.
   - Das ist die Voraussetzung für F1–F23.
3. **Gemeinsames Nachrichtenmodell.**
   - Ein Format für Nachrichten aller Module, als dataclass in `messenger/base.py`, mit Feldern für Reaktionen, bearbeitet, gelöscht, Antwort, Weiterleitung, Medien, Standort.
   - Heute baut jedes Modul ein eigenes Dict.
4. **`session_manager.py` aufteilen** in klar abgegrenzte Teile, die der Manager hält (Komposition statt weiterer Mixins):
   - `stations.py` (Anmeldung, Präsenz)
   - `calls.py` (Anruf, Rundruf, Wiederaufbau)
   - `conference.py`
   - `transcript_manager.py`
   - `remote_link.py`
5. **`websocket.py` nach Bereichen trennen**, wie es `websocket_messenger.py` schon macht: `ws_calls.py`, `ws_transcripts.py`, `ws_friends.py`, `ws_settings.py`.
6. **`config_flow.py`:** Optionsschritte nach Bereichen in eigene Dateien, und gemeinsame Schemas.
7. **Tests:**
   - Kartenlogik mit dem Node-Test-Runner gegen die neuen Module (heute nur Chromium-Testaufbau im Scratchpad); den Testaufbau ins Repo holen (`tests/ui/`).
   - Die vier dauerhaft roten Altfälle reparieren oder löschen.

**Wann:** Nicht im Dezember, denn Umbau ist das Gegenteil von Stabilisierung. Er kommt als **erstes Epic im Januar 2027**, vor der Messenger-Parität, weil sonst jede neue Funktion die 19 000-Zeilen-Datei weiter aufbläht. Ausnahme im Dezember: A0, die Planung des Zuschnitts. Das ist ein Dokument, kein Code. Ausgearbeitet in [PLAN_A0_modulzuschnitt.md](PLAN_A0_modulzuschnitt.md) (D16, v2.61.19).

## 6. Zeitplan ab 07.12.2026: Release-Züge (Jan, 07.12.)

Der Dezember-Plan (6a) ist bis auf D3, D4 und D17 erledigt. Statt Feature-Freeze gilt jetzt:

1. **Änderungen jederzeit.** Funktionen und Fixes kommen sofort als Pre-release nach main, ins Test-HA und auf Jans Wunsch ins echte HA.
2. **Stabile Version alle zwei Wochen, montags.** Was fertig ist, fährt mit, der Rest mit dem nächsten Zug. Stabil = Tag mit `[stable]` oder Pre-release hochstufen (Skill chatassistant-release).
3. **Drei ruhige Tage vor jedem Zug (Fr–So):** nur Fixes in main. Neue Funktionen in der Zeit auf einem eigenen Zweig, nach dem Zug nach main.
4. **Großer Umbau (E1) nur im Zweig**, nach main erst mit grünen Tests.
5. **Jans Wunsch geht vor:** „Jetzt rein“ kommt rein, auch in der Ruhezeit; der Zug verschiebt sich notfalls um ein paar Tage.

| Zug | Ruhe ab | Stabil am | Inhalt |
| :--- | :--- | :--- | :--- |
| **Z1** | Fr 11.12. | **Mo 14.12.** | v2.63.x: G3 Klingelkarte, Einstellungs-Reiter, Dezember-Fixes. Vorher D3 Gerätetest, Ende D4 Log-Durchsicht |
| **Z2** | Fr 25.12. | **Mo 28.12.** | Kleine Funktionen nach Jans Wahl (Kandidaten unten), Doku, Recherche R1–R3 |
| **Z3** | Fr 08.01. | **Mo 11.01.2027** | **Marketingstart** (D18-Paket), D19 Jahresrückblick; E1 beginnt im Zweig |
| **Z4** | Fr 22.01. | Mo 25.01.2027 | Erste E1-Teile, wenn grün; danach E2 Zug für Zug |

Danach geht es im Zwei-Wochen-Takt weiter (08.02., 22.02., …).

**Kandidaten für Z2** (Brainstorm, Jan wählt): Chat-Knopf neben Sprache/Video im Anruf · Türklingel-go2rtc nicht nach 8 s abbrechen · G1 „Auf allen HA-Seiten“ mit Häkchen und Ton-Freischaltung · Kontakte/Chats stummschalten · Datenschutz Freunde (Nabu-Casa-URL nirgends zeigen/loggen).

## 6a. Ursprünglicher Dezember-Plan (06.12.2026, weitgehend erledigt)

Jede Zeile ist ein kleiner Schritt, meist eine Patch-Version oder eine Doku-Sitzung. Abende und Feiertage nur für Doku.

### KW 50 (07.–13.12.): Fehler und Tests

| # | Aufgabe | Art |
| :- | :--- | :--- |
| D1 | Die vier roten Tests (archive, privacy_v3, mutes_conf, presence) reparieren oder begründet entfernen | Test |
| D2 | Offene Code-Review-Befunde schließen: CGNAT-Pufferung, zeitlich begrenzte TURN-Zugangsdaten, `remote_provider` prüfen | Fix |
| D3 | Gerätetest-Runde mit Jan: Android-App, iPhone-App, Firefox, Wandtablet, je Anruf, Konferenz, Messenger, Transkription; Befunde als Zeilen | Test |
| D4 | Log-Durchsicht im echten HA (eine Woche): Warnungen der Integration beheben | Fix |
| D5 | Agentenauswahl im Protokoll-Dialog: Standard-Assistent aus den Optionen vorwählen; tote Assistenten verständlich melden | Fix |

### KW 51 (14.–20.12.): Politur und Einrichtung

| # | Aufgabe | Art |
| :- | :--- | :--- |
| D6 | Einrichtungsassistent durchgehen: neue Installation im Test-HA von null; jeden unklaren Schritt umbenennen oder erklären | Politur |
| D7 | Übersetzungen vollständig: fest codierte deutsche Texte in Karte und Backend finden; EN prüfen | Politur |
| D8 | Datenschutz-Schalter: Liste aller Funktionen, die Daten nach außen geben; je Schalter ein Satz „was verlässt das Haus“; Standard aus | Politur |
| D9 | Leistung: Ladezeit der Karte auf Tablet/Handy messen; teure Renderpfade (Chatliste, Galerie) entschärfen | Fix |
| D10 | Barrierefreiheit: Tastatur, Fokus, `aria`-Labels, Kontraste in hell und dunkel | Politur |
| D11 | Recherche R1–R3 | Recherche |

### KW 52 (21.–27.12.): Doku (Feiertage, also leichte Arbeit)

| # | Aufgabe | Art |
| :- | :--- | :--- |
| D12 | README DE/EN neu gliedern: Was ist es, für wen, drei Kernvorteile, Screenshots, Installation, Datenschutz | Doku |
| D13 | Wiki: Seiten aktualisieren (Messenger, Protokolle, Freunde, Festnetz, Türklingel), Stand v2.6x | Doku |
| D14 | Screenshots und kurze GIFs (hell/dunkel, Handy/Tablet). **Videos nur nach Rückfrage** | Doku |
| D15 | Recherche R4–R6, Gap-Matrix fertig, Backlog aufräumen | Recherche |
| D16 | A0: Zuschnitt der Module für den Umbau festlegen (Abschnitt 5), als Dokument | Plan |

### KW 53 (28.–31.12.): Release-Kandidat

| # | Aufgabe | Art |
| :- | :--- | :--- |
| D17 | Release-Kandidat taggen; eine Woche Beobachtung im echten HA | Release |
| D18 | Marketing-Paket vorbereiten: Kurztext, Feature-Liste, Vergleich „lokal statt Cloud“, Zielorte (Forum, Reddit, simon42, YouTube) | Marketing |
| D19 | Rückblick: was offen bleibt, geht in den Januar-Plan | Plan |

**Marktreif heißt:**

- keine bekannten P1/P2-Fehler
- alle Tests grün
- Neuinstallation ohne Hilfe möglich
- README und Wiki aktuell
- Datenschutz-Schalter erklärt

## 7. Ab Januar 2027: Epics (je Schritt eine Version, stabil mit dem nächsten Zug)

| Epic | Inhalt | Reihenfolge |
| :--- | :--- | :- |
| **E1 Architektur** | Abschnitt 5: Build-Schritt, Karte zerlegen (eine Klasse pro Version), Fähigkeitsflags, Nachrichtenmodell, Backend aufteilen | 1 |
| **E2 Basis-Parität** | F1 Reaktionen, F2 schreibt/online, F3 Bearbeiten, F4 Löschen, F5 Weiterleiten | 2 |
| **E3 Suche & Medien** | F6 globale Suche mit Reitern und Markierung, F7 Chat-Info-Seite, F12 Stern | 3 |
| **E4 Eingabe-Komfort** | F8 Emoji, F9 Erwähnungen, F10 Entwürfe, F11 Filter, F13 Linkvorschau | 4 |
| **E5 Inhalte** | F14 Standort, F15 Kontakt, F16 Umfragen, F17 Sticker/GIF | 5 |
| **E6 Gruppen** | F18 Gruppen verwalten, F19 Mehrfachauswahl, F22 Member-Tags | 6 |
| **E7 Extras** | F20 Selbstlöschend, F21 Status/Kanäle, F23 Messenger-Anrufe (nur wo lokal machbar) | 7 |

Jede Funktion wird in Schritte zerlegt (Backend-Modul für Modul, dann Karte), jeder Schritt bekommt eine Version. Reihenfolge der Module pro Funktion: zuerst WhatsApp (meistgenutzt), dann Telegram, Signal, Matrix, Discord.

## 8. Quellen der ersten Einschätzung

- WhatsApp-Blog, Gruppen-Update Januar 2026 (Member-Tags, Text-Sticker, Ereignis-Erinnerungen)
- WAHA-Dokumentation, Engine-Tabelle (Reaktionen, Bearbeiten, Umfragen ab GOWS 2025.5, Präsenz)
- eigener Code v2.61.1 (Abschnitt 2)
