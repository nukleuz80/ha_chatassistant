# Messenger-Recherche und Gap-Matrix

Recherche für Dezember 2026 · Code-Abgleich am **13.12.2026** (externe
Quellenabrufe Stand **08.12.2026**) · Codebasis ChatAssistant
[v2.71.0][ca-manifest], Commit `71a6144`.

**Nicht belegt** bedeutet, dass die geprüften Quellen die konkrete Operation
für diese Schnittstelle oder Engine offenlassen. Ein dokumentierter Endpunkt
belegt die genannte Operation. Kontorechte, Rollout, Empfängersicht und
Laufzeitverhalten der eingesetzten Versionen wurden keinem Live-Test unterzogen.
Nutzen, Aufwand, Datenschutz und Priorität sind Planungsbewertungen der
bestehenden Matrix. Aufwand S/M/L ist relativ.

## R1 · WhatsApp und priorisierte F1–F23-Gap-Matrix

Die Spalte WhatsApp beschreibt die App beziehungsweise WhatsApp Web. Die
Gateway-Nachweise zu denselben Zeilen folgen in R2 und R3.

| Nr. | Funktion | WhatsApp | ChatAssistant laut Code | Nutzen · Aufwand · Datenschutz · Prio |
|---|---|---|---|---|
| F1 | Reaktionen | Emoji-Reaktionen, auch per Doppeltipp. [Meta][wa-reactions] | Umgesetzt (`reactions`) in WhatsApp/WAHA, Telegram, Signal, Discord und Matrix inkl. `react`, `reaction_details`, `poll_reactions` und Karten-UI. [Modulvertrag][ca-base], [WebSocket][ca-ws-react], [Karte][ca-composer] | hoch · M · mittel · P1 (umgesetzt) |
| F2 | Tippen / Präsenz | Tippanzeige im aktiven Chat, Sichtbarkeit von „online“/„zuletzt online“ einstellbar. [WhatsApp-Hilfe][wa-presence], [Meta][wa-privacy] | Umgesetzt: `typing` (`messenger/typing`) in allen fünf Modulen; `presence` (online/zuletzt online) in WhatsApp/WAHA, Telegram, Discord und Matrix. [Modulvertrag][ca-base], [WebSocket][ca-ws-typing] | hoch · M · hoch: Aktivitätsdaten · P2 (umgesetzt) |
| F3 | Bearbeiten | Eigene gesendete Nachrichten binnen 15 Minuten bearbeiten. [Meta][wa-edit] | Umgesetzt (`edit`, `messenger/edit`) in WhatsApp/WAHA, Telegram, Discord und Matrix (inkl. Edit-Zeitfenster und Redaction-Wiederherstellung); Signal abhängig vom Gateway. [WebSocket][ca-ws-edit], [WhatsApp][ca-wa], [Telegram][ca-telegram] | hoch · M · mittel · P1 (umgesetzt) |
| F4 | Für alle löschen | Zwei Tage für eigene Nachrichten und für Admins auch für fremde Gruppennachrichten. Bereits gespeicherte Medien können erhalten bleiben. [WhatsApp-Hilfe][wa-delete] | Umgesetzt (`delete_for_all`, `messenger/delete_for_all`) in WhatsApp/WAHA, Telegram, Discord und Matrix (v2.68.0) sowie Nachrichtenlöschung im Xplora-Chat. [WebSocket][ca-ws-delete], [Xplora-WS][ca-xplora-ws], [Xplora-Karte][ca-xplora-card] | hoch · M · mittel · P1 (umgesetzt) |
| F5 | Weiterleiten | Zwischen WhatsApp-Chats, fremde Nachrichten mit Weiterleitungskennzeichnung. Meta meldet am 04.12. zusätzlich den optionalen EU-Rollout für Drittanbieter-Gruppenchats mit zunächst einem Partner. [WhatsApp-Hilfe][wa-forward], [Meta][wa-interop] | Umgesetzt (`forward`, `messenger/forward`, v2.70.0) in WhatsApp/WAHA, Telegram und Discord inkl. `forwarded`-Flag und netzübergreifendem Versand via `async_get_forward_source`. Matrix/Signal ohne natives Forward. [WebSocket][ca-ws-forward], [WhatsApp][ca-wa], [Discord][ca-discord] | hoch · L · hoch: neuer Empfänger · P1 (umgesetzt) |
| F6 | Globale Suche | Suche über Chats und nach Medienarten, Links oder Umfragen. [WhatsApp-Hilfe][wa-search] | Suche je Chat plus separate Archivsuche. WhatsApp und Discord scannen bis zu 1.000 Nachrichten, Signal nutzt den lokalen Verlauf, Telegram sucht serverseitig, Matrix sucht serverseitig mit Scan bei API-Fehler. [WebSocket][ca-ws], [WhatsApp][ca-wa], [Discord][ca-discord], [Signal][ca-signal], [Telegram][ca-telegram], [Matrix][ca-matrix] | hoch · L · hoch: Index und Abfragen · P1 |
| F7 | Chat-Info | Chat-Info mit Medien, Links und Dokumenten. Gruppeninfo umfasst unter anderem Bild, Beschreibung und Einstellungen. [WhatsApp-Hilfe Medien][wa-delete], [Gruppeninfo][wa-group-edit] | Galerie für Medien, Links und Dokumente. Der gemeinsame Modulvertrag bietet keinen Endpunkt für Mitglieder und Profile. [Karte][ca-gallery], [Modulvertrag][ca-base] | mittel · M · mittel · P2 |
| F8 | Emoji-Auswahl | Emoji-/Sticker-Menü im WhatsApp-Composer. [WhatsApp-Hilfe][wa-gif] | Eigenständige Auswahl im externen Composer fehlt. Die Eingabe akzeptiert Text mit Emoji. [Karte][ca-composer], [WebSocket][ca-ws] | mittel · S · niedrig · P2 |
| F9 | Erwähnungen | Gruppenmitglieder gezielt erwähnen. `@all` ist in Gruppen mit mehr als 32 Mitgliedern auf Admins beschränkt. [WhatsApp-Hilfe][wa-mention], [Meta][wa-group-updates] | Kein gemeinsames Erwähnungsfeld, Discord erlaubt beim Senden das Parsen von Nutzererwähnungen. [WebSocket][ca-ws], [Discord][ca-discord] | mittel · M · mittel · P2 |
| F10 | Entwürfe | WhatsApp hat einen Entwurfshinweis für ungesendete Texte angekündigt. Geräteübergreifende Synchronisation nicht belegt. [WhatsApp-Ankündigung][wa-drafts] | Externer Composer ohne gespeicherte Entwürfe je Chat. [Karte][ca-composer], [WebSocket][ca-ws] | hoch · S–M · mittel: lokale Texte · P2 |
| F11 | Chatfilter | Alle, ungelesen, Gruppen, Favoriten und eigene Listen. [Meta][wa-filters], [WhatsApp-Blog Favoriten][wa-favorites], [Listen][wa-lists] | Modulauswahl und Namensfilter, Ungelesen-Zähler und Anzeige für angeheftete Chats. [Karte][ca-chat-list] | hoch · M · niedrig · P2 |
| F12 | Stern-Markierung | Nachrichten mit Stern markieren und gesammelt aufrufen. [WhatsApp-Hilfe][wa-star] | Kein gemeinsames Markieren von Nachrichten. Angeheftete Chats sind ein eigenes Feld. [WebSocket][ca-ws], [Karte][ca-chat-list] | mittel · M · mittel: Speicherung · P2 |
| F13 | Linkvorschau | Vorschauen für gesendete Links lassen sich in den Datenschutzeinstellungen abschalten. [WhatsApp-Hilfe][wa-links] | Die Karte rendert gelieferte Vorschauen. Telegram liefert Vorschau-Metadaten an die Karte. [Karte][ca-preview], [Telegram][ca-telegram] | mittel · M · hoch · P2 |
| F14 | Standort | Feste Position und zeitlich begrenzter Live-Standort. [WhatsApp-Hilfe][wa-location] | Kein strukturierter Versand und keine Standortansicht im externen Chat. [Modulvertrag][ca-base], [Karte][ca-preview] | mittel · M · hoch · P3 |
| F15 | Kontakt/vCard | Kontaktinformationen als Nachricht teilen. [WhatsApp-Hilfe][wa-contact] | Kein gemeinsamer Kontakt-Nachrichtentyp. [Modulvertrag][ca-base], [Karte][ca-preview] | mittel · M · hoch · P3 |
| F16 | Umfragen | Erstellen, abstimmen, Einzel-/Mehrfachwahl. Für Gruppen kamen Frist, verborgene Wählernamen und Bearbeiten der Frage binnen 15 Minuten hinzu. [WhatsApp-Blog][wa-polls], [Meta][wa-group-updates] | Backend-WS-Befehle `poll_create` & `poll_vote`, Normalisierung in `poll` (auch im Archiv) und `poll_update`-Events für WhatsApp (WAHA), Telegram und Matrix (unverschlüsselt); Discord-Bots nur Anzeige (`PollVoteNotAllowedError`). [Modulvertrag][ca-base], [WhatsApp][ca-wa], [Telegram][ca-telegram], [Matrix][ca-matrix], [Discord][ca-discord] | mittel · L · mittel · P3 (Backend umgesetzt) |
| F17 | Sticker/GIF | GIF-Suche und Versand, statische und animierte Sticker sowie selbst erstellte Text-Sticker. [WhatsApp-Hilfe][wa-gif], [Meta animierte Sticker][wa-animated], [Text-Sticker][wa-member-tags] | Die Karte rendert Sticker-Medien als Bilder, sofern das Modul sie als Medium liefert. Telegram kann z. B. Bildsticker laden, Discord verwendet bei Stickern den Namen als Text. [Karte][ca-preview], [Telegram][ca-telegram], [Discord][ca-discord] | mittel · M · mittel · P3 |
| F18 | Gruppenverwaltung | Erstellen und einladen, Gruppeninfo und Mitgliederrechte verwalten. [WhatsApp-Hilfe Einladen][wa-group], [Einstellungen][wa-group-edit] | Backend-WS-Befehle `group_update`, `group_members`, `group_admin`, `group_leave` sowie `can_manage`/`is_admin` in `chat_info` für WhatsApp (WAHA), Telegram und Matrix (unverschlüsselt); Discord/Signal sauber nicht unterstützt (`GroupManagementUnsupportedError`). [Modulvertrag][ca-base], [WhatsApp][ca-wa], [Telegram][ca-telegram], [Matrix][ca-matrix] | mittel · L · hoch: Mitgliedschaft · P3 (Backend umgesetzt) |
| F19 | Mehrfachauswahl | In WhatsApp Web lassen sich mehrere Nachrichten zum Weiterleiten auswählen. Im Bereich „Medien, Links und Dokumente“ lassen sich mehrere Medien zum Löschen auswählen. [WhatsApp-Hilfe Weiterleiten][wa-forward], [Löschen][wa-delete] | Backend-WS-Befehle `delete_many`, `forward_many` (max. 50 IDs, Ergebnis pro ID) und `copy_many` (ohne Netzaufruf über Archiv) umgesetzt; Karten-UI folgt. [WebSocket][ca-ws] | mittel · M · mittel · P3 (Backend umgesetzt) |
| F20 | Selbstlöschend / einmal ansehen | Nachrichtentimer (24 Stunden, 7 oder 90 Tage) und Einmalansicht für Fotos, Videos und Sprachnachrichten. [Meta][wa-expiry], [WhatsApp-Hilfe][wa-view-once] | Ablaufzeit in der Chat-Info und „Einmal ansehen“ beim Senden für Telegram und Signal, für WhatsApp nur Anzeige (WAHA hat dafür keinen Endpunkt). Archiv ohne Einmalansichten und abgelaufene Nachrichten. [Signal][ca-signal], [Modulvertrag][ca-base], [Archivpfad][ca-ws] | niedrig · L · hoch · P4 |
| F21 | Status/Stories/Kanäle | Status mit Zielgruppenauswahl, Reaktionen und 24 Stunden Laufzeit. Kanäle können separat abonniert werden. [Meta Status][wa-status], [Kanäle][wa-channels] | Statusansicht für WhatsApp und Telegram mit Veröffentlichen und Löschen, Kanäle als Filter in der Chatliste. Folgen und Anlegen von Kanälen bleibt in der App. [Telegram][ca-telegram], [Discord][ca-discord], [Modulvertrag][ca-base] | niedrig · L · hoch · P4 |
| F22 | Mitglied-Tags/Ereignisse | Eigene Tags je Gruppe, Terminerinnerungen und seit dem im November angekündigten Rollout eine Terminübersicht sowie Einladungen mit Zusage auch für Gäste ohne Konto. [Meta Gruppenfunktionen][wa-member-tags], [Events][wa-events] | Eingehende Gruppen-Systemereignisse (`joined`, `left`, `admin_changed`, `name_changed`, `description_changed`) als `group_event` (inkl. Archiv) für WhatsApp/WAHA, Telegram und Matrix normalisiert; Member-Tags lesen und setzen für WhatsApp (nur der eigene) und Telegram (Admins). [Modulvertrag][ca-base], [WebSocket][ca-ws] | niedrig · M · mittel · P4 (umgesetzt) |
| F23 | Messenger-Anrufe | Audio und Video für Einzel- und Gruppenanrufe auch in WhatsApp Web. Teilnahme per Gastlink im Desktop-Browser nach Freigabe. [Meta Web-Anrufe][wa-web-calls], [Gastanrufe][wa-guest-calls] | Interne WebRTC-Anrufsignalisierung inkl. Bildschirmfreigabe im Anruf (`v2.71.0`) sowie dedizierter Xplora-Uhr-Bereich (`v2.66.0`/`v2.69.0`: Chat, Medien, Schulzeiten, Erinnerungen, Bewegung). Eingehende Anrufe über WhatsApp, Telegram und Signal werden angezeigt, bei WhatsApp und Telegram auch abgelehnt. Annehmen und Starten geht über keines der Gateways. [Interne Anrufe][ca-calls], [Screen-Share][ca-screen], [Xplora-WS][ca-xplora-ws], [Modulvertrag][ca-base] | niedrig · L · hoch · P4 |

## R2 · WAHA nach Engine

Die Repository-App setzt `WHATSAPP_DEFAULT_ENGINE=GOWS` und verwendet die
GOWS-Tags `gows-2026.11.1` und `gows-arm-2026.11.1` (fest gepinnt). WEBJS nutzt Chromium, NOWEB
und GOWS verbinden sich per WebSocket zum Dienst. Die Operationsbelege stammen
aus der Engine-Tabelle, den Fachseiten und dem Changelog und, bei Abweichungen, dem Quellcode des [Releases 2026.11.1][waha-release].
[App-Startskript][ca-waha-run], [App-Images][ca-waha-build],
[Engine-Matrix][waha-engine], [Changelog][waha-changelog].

| Nr. | Operation | WEBJS | NOWEB | GOWS | Quellen |
|---|---|---|---|---|---|
| F1 | Reaktion setzen und empfangen | `/api/reaction` und `message.reaction` | wie WEBJS | wie WEBJS | [Nachrichten][waha-messages] |
| F2 | Tippen und Präsenz | Start/Stopp, Präsenz je Chat und `presence.update` | wie WEBJS, zusätzlich gesammelte Präsenz abrufen | wie NOWEB | [Nachrichten][waha-messages], [Präsenz][waha-presence] |
| F3 | Einzelne Nachricht bearbeiten | Nachrichten-PUT, `message.edited` | wie WEBJS | wie WEBJS | [Nachrichten][waha-messages], [Chats][waha-chats] |
| F4 | Einzelne Nachricht widerrufen | Nachrichten-DELETE ruft `delete(true)` auf; `message.revoked` | Nachrichten-DELETE sendet einen Löschschlüssel; `message.revoked` | Nachrichten-DELETE ruft `RevokeMessage` auf; `message.revoked` | [Lösch-API][waha-delete], [Ereignisse][waha-messages], [Quellcode WEBJS][waha-revoke-webjs], [NOWEB][waha-revoke-noweb], [GOWS][waha-revoke-gows]. Erfolg je Rolle und Zeitfenster nicht belegt. |
| F5 | Nativ weiterleiten | `forwardMessage`, Rückgabe nur `sent: true` | `forwardMessage`, lädt das Original aus dem Store | `forwardMessage` im Release-Code, Engine-Tabelle ohne Eintrag. GOWS lehnt Umfragen und Weiterleitungen aus Sitzungen mit deaktivierter Nachrichtenspeicherung ab. | [Route][waha-forward-route], [Code WEBJS][waha-forward-webjs], [NOWEB][waha-forward-noweb], [GOWS][waha-forward-gows], [Engine-Tabelle][waha-messages]. Die [Anleitung][waha-send] weist auf mögliche Fehler bei einem neuen Zielchat hin. |
| F6 | Verlauf als Suchgrundlage | Verlauf je Chat | Verlauf je Chat und chatübergreifend mit `chatId=all`, Store erforderlich | Verlauf je Chat und mit `chatId=all` | [Chatverlauf][waha-chats]. Volltextendpunkt nicht belegt. |
| F7/F11 | Chat-Info und Metadaten | Chatliste/-bild, Gruppenmitglieder, Chat als ungelesen markieren | wie WEBJS, Chatliste/-bild und Ungelesen-Aktion mit Store | wie WEBJS | [Chats][waha-chats], [Gruppen][waha-groups]. [Labels seit 2026.10.1][waha-labels] führen Typ und Aktivstatus auch für eingebaute Listen. |
| F9 | Erwähnungen | `sendText` dokumentiert `mentions` für Mitglieder und `all` | dieselbe gemeinsame API | dieselbe gemeinsame API | [Senden][waha-send]. Die Doku weist die Varianten und Rollen nicht je Engine aus. |
| F12 | Nachricht mit Stern markieren | `/api/star` | `/api/star` | nicht belegt | [Nachrichten][waha-messages]. Anheften ist eine separate [Chat-API][waha-chats]. |
| F13 | Linkvorschau | `sendText` mit `linkPreview`; eigener Vorschauinhalt nicht belegt | `linkPreview`, zusätzlich `/api/send/link-custom-preview` | wie NOWEB | [Senden][waha-send], [Nachrichten][waha-messages], [GOWS-Changelog 2025.3][waha-202503] |
| F14/F15 | Standort und Kontakt teilen | `sendLocation` für feste Koordinaten, `sendContactVcard` | wie WEBJS | wie WEBJS | [Nachrichten][waha-messages], [Senden][waha-send]. Live-Standort nicht belegt. |
| F16 | Chat-Umfrage erstellen, abstimmen, Stimmen empfangen | alle drei | erstellen und `poll.vote` empfangen; Abstimmen nicht belegt | alle drei | [Engine-Matrix Umfragen][waha-polls-engine], [Umfrage-API][waha-polls]. Frist, ausgeblendete Namen und spätere Fragebearbeitung nicht belegt. |
| F17 | Sticker und GIF | `sendSticker`; Wiedergabemarkierung für GIF nicht belegt | `sendSticker`; `sendVideo` setzt bei GIF-Eingabe `gifPlayback` | wie NOWEB | [Nachrichten][waha-messages], [Code NOWEB][waha-gif-noweb], [GOWS][waha-gif-gows], [Changelog][waha-changelog] (2026.5.1 GIF-Konvertierung, 2026.8.2 Lottie-Empfang). |
| F18 | Gruppen verwalten | Erstellen, Einladungen, Beitrittsanfragen, Mitglieder und Admins, Gruppe per DELETE entfernen | Verwaltung wie links; Gruppen-DELETE wirft `NotImplementedByEngineError` | wie NOWEB | [Engine-Matrix Gruppen][waha-groups], [Gruppen-API][waha-groups-api], [Code NOWEB][waha-group-noweb], [GOWS][waha-group-gows] |
| F19 | Sammellöschung | Gesamten Verlauf eines Chats leeren | nicht belegt | nicht belegt | [Chats][waha-chats]. Sammelaktion für eine freie Auswahl nicht belegt. |
| F20 | Ablaufende Nachrichten / Einmalansicht | Versand in Chats mit Nachrichtentimer laut Changelog | wie WEBJS | wie WEBJS | [Changelog 2025.3.1][waha-changelog]. In OpenAPI und Quellcode von 2026.11.1 gibt es weder einen Endpunkt für die Ablaufzeit noch ein Feld für die Einmalansicht. |
| F21 | Status senden, lesen und löschen | Text/Bild/Audio/Video; Zielgruppe aus den App-Einstellungen. Löschen im Release-Code und Changelog belegt, Matrix ohne Eintrag | gleiche Formate, gezielte Kontaktliste mit Store und Löschendpunkt | gleiche Formate, gezielte Kontaktliste und Löschendpunkt | [Status-Doku][waha-status] beschreibt Abruf in `status@broadcast` und Empfang per `message`/`message.any`. [Code WEBJS][waha-status-webjs], [Changelog 2026.11.1][waha-changelog] auch zu eingehendem Gruppenstatus mit `isGroupStatus`. |
| F21 | Kanäle | Listen, Vorschau und Nachrichten abrufen; Folgen nicht belegt | Listen und Vorschau; Erstellen und Löschen; Verlauf und Folgen nicht belegt | Listen und Vorschau, Erstellen, Folgen und Stummschalten; Nachrichtenabruf mit verlinktem Issue | [Engine-Matrix Kanäle][waha-channels], [Kanal-API][waha-channels-api]. Versand von Kanalumfragen nicht belegt. |
| F22 | Mitglied-Tags / Termine | Tags lesen/eigenen Tag setzen und Tag-Ereignis; Termin-API nicht belegt | wie WEBJS | dieselben Tags, zusätzlich Termine senden und Antworten empfangen | [Gruppen][waha-groups], [Changelog 2026.10.1][waha-changelog], [Event Message][waha-event-engine]. Einladungen an Gäste und Terminübersicht nicht belegt. |
| F23 | Anrufsignale | Eingang und Ablehnen, Ablehnungsereignis beim Ablehnen per API | Eingang, Annahme- und Ablehnungsereignis sowie Ablehnen | wie NOWEB | [Engine-Matrix Anrufe][waha-call-engine], [Calls API][waha-calls]. Annehmen oder Starten mit Audio/Video nicht belegt. |

Für F8 und F10 liegt die Emoji-Auswahl beziehungsweise das Speichern von
Entwürfen auf der Oberfläche. Eine WAHA-Operation zum Synchronisieren von
Entwürfen ist in der [Engine-Übersicht][waha-engine] nicht belegt.

### WAHA-Engines: Empfehlung

Abgleich auf Basis der aktuellen ChatAssistant-App ([`addon/waha/config.yaml`](../addon/waha/config.yaml) mit Version `2026.12.0`, [`addon/waha/run.sh`](../addon/waha/run.sh) mit `WHATSAPP_DEFAULT_ENGINE=GOWS` und [`addon/waha/build.yaml`](../addon/waha/build.yaml) mit `devlikeapro/waha:gows` / `gows-arm`) sowie der offiziellen WAHA-Engine-Dokumentation ([Engines][waha-engine], [Changelog][waha-changelog], [Release 2026.11.1][waha-release]).

#### P1-Operationen in ChatAssistant je Engine

| P1-Operation | WEBJS | NOWEB | GOWS | WAHA-Version & Quelle |
|---|---|---|---|---|
| Text senden & empfangen | **Ja** | **Ja** | **Ja** | `2026.11.1` / `2026.12.0` · [Engine-Matrix][waha-engine], [Senden][waha-send] |
| Medien (Bild/Video/Datei) | **Ja** | **Ja** | **Ja** | `2026.11.1` · [Nachrichten][waha-messages], [Senden][waha-send] |
| Sprachnachrichten (Opus/Voice) | **Ja** (mit `ffmpeg`/Browser) | **Ja** (inkl. `/media/convert/voice` in Plus) | **Ja** (inkl. `/media/convert/voice` in Plus) | `2026.11.1` · [Senden][waha-send], [Sprachnachrichten][waha-voice] |
| Reaktionen setzen & empfangen | **Ja** (`/api/reaction`, `message.reaction`) | **Ja** | **Ja** | `2026.11.1` · [Nachrichten][waha-messages] |
| Antworten / Zitate | **Ja** (`reply_to`) | **Ja** | **Ja** | `2026.11.1` · [Senden][waha-send] |
| Bearbeiten & Für alle löschen | **Ja** (`PUT`, `DELETE` → `delete(true)`) | **Ja** (`PUT`, `DELETE` → Löschschlüssel) | **Ja** (`PUT`, `DELETE` → `RevokeMessage`) | `2026.11.1` · [Lösch-API][waha-delete], [WEBJS][waha-revoke-webjs], [NOWEB][waha-revoke-noweb], [GOWS][waha-revoke-gows] |
| Lesebestätigung (`sendSeen`) | **Ja** | **Ja** | **Ja** | `2026.11.1` · [Nachrichten][waha-messages], [Lesebestätigung][waha-seen] |
| Suche / Verlauf | **Teilweise** (Verlauf je Chat; ChatAssistant scannt bis 1.000 Nachrichten; kein nativer Volltextendpunkt) | **Teilweise** (Verlauf je Chat + `chatId=all` **nur mit Store**; kein nativer Volltextendpunkt) | **Teilweise** (Verlauf je Chat + `chatId=all`; kein nativer Volltextendpunkt) | `2026.11.1` · [Chats][waha-chats] |
| Gruppen (Liste, Mitglieder, Nachrichten) | **Ja** (inkl. Gruppe per `DELETE` entfernen) | **Teilweise** (`DELETE` Gruppe nicht implementiert; alle Chat-/Mitglieder-Operationen ja) | **Teilweise** (`DELETE` Gruppe nicht implementiert; alle Chat-/Mitglieder-Operationen ja) | `2026.11.1` · [Gruppen][waha-groups], [Gruppen-API][waha-groups-api] |
| WhatsApp-Verlaufsimport | **Ja** (erfolgt in ChatAssistant lokal über SQLite `archive.py`, engine-unabhängig) | **Ja** (engine-unabhängig) | **Ja** (engine-unabhängig) | ChatAssistant-Archiv (`archive.py`) |
| QR-Login | **Ja** (`SCAN_QR_CODE` + `/auth/qr`) | **Ja** (`SCAN_QR_CODE` + `/auth/qr`) | **Ja** (`SCAN_QR_CODE` + `/auth/qr`) | `2026.11.1` · [Sessions][waha-sessions] |
| Wiederverbinden nach Neustart | **Ja** (`WHATSAPP_RESTART_ALL_SESSIONS=True`, persistentes `/data/sessions`) | **Ja** | **Ja** | `2026.11.1` · [Sessions][waha-sessions], [Storage][waha-storage] |

#### Laufzeit & Ressourcen

| Kriterium | WEBJS | NOWEB | GOWS | Quellen |
|---|---|---|---|---|
| **Architektur** | Puppeteer + **Chromium/Chrome** | Node.js WebSocket (Baileys), **ohne Chromium** | Go (Golang) WebSocket, **ohne Chromium** | [Engine-Matrix][waha-engine] |
| **Chromium nötig?** | **Ja** (schwerer Browser-Prozess je Session) | **Nein** | **Nein** | [Engine-Matrix][waha-engine] |
| **RAM / CPU (1 Session)** | ~0,3 CPU · **~400 MB RAM** | ~0,1 CPU · **~200 MB RAM** | ~0,1 CPU · **~200 MB RAM** | [Engine-Matrix][waha-engine] |
| **Skalierung (10 Sessions)** | ~3,0 CPU · ~2,5 GB RAM | ~1,0 CPU · ~2,0 GB RAM | ~0,5 CPU · ~1,0 GB RAM | [Engine-Matrix][waha-engine] |
| **Stabilität** | Reif und browsernah; höhere Neustartdauer und Speicherlast auf Raspberry Pi / ARM | Stabil ohne Browser; benötigt aktivierten Store für Verlauf/`forward` | Sehr geringe Last, schnelle Starts, nativ für ARM64; einzelne Upstream-Bugs bei neuen WA-Protokolländerungen möglich | [Engine-Matrix][waha-engine], [Changelog][waha-changelog] |
| **Sperr-Risiko** | Inoffizieller WA-Web-Client; geringstes Fingerprinting-Risiko bei Browser-Parität, aber kein Schutz vor Spam-/Bulk-Sperren | Inoffizieller WebSocket-Client; Sperr-Risiko steigt bei Datacenter-IPs, fehlendem `sendSeen`/Typing-Pacing oder frischen SIMs | Wie NOWEB; zusätzlich bei History-Sync-/Device-Props-Fehlern oder Datacenter-IPs riskant. Zu Hause über Heim-IP + menschliche Nutzung geringes Risiko | [WAHA Security/Anti-Ban][waha-antiban] |

#### Fehlende Laufzeitnachweise & Testplan (Test-HA)

Alle oben genannten Engine-Werte stammen aus WAHA-Dokumentation, Changelog und Release-Quellcode (**Laufzeitnachweis im Live-HA fehlt**). Für die Abnahme im Test-HA mit Zweitnummer:

1. **QR-Kopplung & Neustart-Recovery (`GOWS` amd64 + aarch64):** QR-Code in der Karte scannen, Nachricht senden/empfangen, `addon/waha` neu starten und prüfen, ob die Session ohne erneuten QR-Scan automatisch wieder `WORKING` erreicht.
2. **Sprachnachrichten & Medien:** Eingehende und ausgehende `.opus`-Sprachnachrichten sowie Fotos/Dokumente senden und in Chrome/iOS-Companion abspielen.
3. **Bearbeiten & Löschen für alle:** Nachricht innerhalb von 15 Min bearbeiten und innerhalb von 2 Tagen in Direktchat und Gruppe widerrufen (`RevokeMessage`); prüfen, ob `message.revoked` auch im Archiv greift.
4. **Ressourcenmessung am Host:** RAM- und CPU-Verbrauch von `addon/waha` (`GOWS`) über 24 h im Leerlauf und bei aktivem Chat auf dem Test-HA protokollieren.
5. **Fallback-Gegenprobe (optional):** Bei auffälligen Protokollfehlern temporär auf `WEBJS` (amd64) umschalten und Verhalten vergleichen.

#### Empfehlung

* **Standard-Engine: `GOWS` (`WHATSAPP_DEFAULT_ENGINE=GOWS`) beibehalten.** Für Home Assistant (meist 1–2 Haushalts-Sessions auf Mini-PC oder Raspberry Pi / ARM64) ist **GOWS** der beste Standard: kein Chromium (~200 MB statt ~400+ MB RAM, ~0,1 CPU), native ARM64-Unterstützung (`gows-arm`) und volle Abdeckung aller in ChatAssistant genutzten P1-Operationen.
* **Wann `WEBJS` wählen:** Nur auf x86_64/amd64-Hosts mit ausreichend RAM, falls eine kurzfristige WhatsApp-Web-Protokolländerung die Socket-Engines (`GOWS`/`NOWEB`) vorübergehend stört oder falls ausdrücklich `WEBJS`-exklusive Endpunkte (z. B. gesamten Chatverlauf serverseitig leeren) benötigt werden.
* **Wann `NOWEB` wählen:** Als browserloser Node.js-Fallback, falls ein spezifischer `GOWS`-Upstream-Fehler auftritt (dabei WAHA-Store aktivieren).

> [!NOTE]
> **Befund für ein späteres App-Update (nur Hinweis, kein Code-Eingriff in diesem PR):** `addon/waha/build.yaml` referenziert aktuell die gleitenden Tags `devlikeapro/waha:gows` bzw. `gows-arm` ohne festen Versions-Tag, während `addon/waha/config.yaml` `version: "2026.12.0"` deklariert. Ein expliziter Tag-Pin im `build.yaml` würde reproduzierbare Builds sicherstellen.

## R3 · Telegram, Signal, Discord und Matrix

Telegram verwendet ein Nutzerkonto. Die in der Tabelle genannten TL-Requests
und Medientypen wurden mit dem [Telethon-Wheel 1.46.0][tg-wheel] aus
[PyPI][tg-pin] abgeglichen. Die Online-Kurzreferenz nennt Version 1.45.0.
[Telethon-Referenz][tg-client]. Signal bezieht sich auf die [REST-App 0.102 im Repository][ca-signal-build]
mit [JSON-RPC-Modus][ca-signal-run] und auf die Implementierung der REST-Routen
[im API-Code][sig-api] und [im weiterleitenden Client][sig-client]. Discord
bezieht sich auf die Bot-API. Der ChatAssistant-Code sieht zugängliche
Serverkanäle und DMs an den Bot. Der Zugriff auf Nachrichteninhalte hängt
unter anderem vom `MESSAGE_CONTENT`-Intent ab. ChatAssistant liest keine
verschlüsselten Matrix-Nachrichten und blockiert den Versand in
verschlüsselte Räume. [Telegram-Modul][ca-telegram], [Discord-Modul][ca-discord],
[Discord-Nachrichten][dc-message], [Matrix-Modul][ca-matrix].

| Nr. | Funktion | Telegram über Telethon | Signal REST 0.102 | Discord Bot API | Matrix Client-Server |
|---|---|---|---|---|---|
| F1 | Reaktionen | `SendReactionRequest`, Reaktions-Updates. [Telegram][tg-reactions] | Setzen/Entfernen unter `/v1/reactions/{number}`. [API][sig-api] | Reaktionsendpunkte und Gateway-Events. [Nachrichten][dc-message], [Events][dc-events] | `m.reaction` mit `m.annotation`. [Spezifikation][mx-reactions] |
| F2 | Tippen/Präsenz | `client.action`/`SetTypingRequest`, eigener Status per `UpdateStatusRequest`. [Telethon][tg-client], [Telegram][tg-status] | Tippindikator PUT/DELETE; Online-Präsenz nicht belegt. [API][sig-api] | Kanal-Tippindikator; Präsenz-Events mit passendem Intent. [Kanäle][dc-channels], [Gateway][dc-gateway] | `m.typing` und Präsenz-API. [Tippen][mx-typing], [Präsenz][mx-presence] |
| F3 | Bearbeiten | `edit_message` und `MessageEdited`; API- und Kontorechte gelten. [Telethon][tg-client], [Telegram][tg-edit] | `/v2/send` mit `edit_timestamp`, im JSON-RPC-Client weitergereicht. [API][sig-api], [Client][sig-client] | Eigene Nachricht per PATCH bearbeiten. [Nachrichten][dc-message] | `m.replace`, Ersetzung durch denselben Absender. [Spezifikation][mx-edits] |
| F4 | Für alle löschen | `delete_messages` mit `revoke`; Privat- und Kanal-/Gruppenregeln beachten. [Telethon][tg-client], [Telegram Privat-/Basisgruppen][tg-delete], [Kanäle/Supergruppen][tg-channel-delete] | `DELETE /v1/remote-delete/{number}` mit Empfänger und Zeitstempel. [API][sig-api], [Client][sig-client] | Delete Message; für fremde Servernachrichten `MANAGE_MESSAGES`. [Nachrichten][dc-message] | Redaction mit Raumrechten; entfernt vor allem den Inhalt des Events. [Spezifikation][mx-redaction] |
| F5 | Nativ weiterleiten | `forward_messages`. Einschränkungen bei geschützten Chats. [Telethon][tg-client], [Telegram][tg-forward] | nicht belegt. [API][sig-api] | `FORWARD`-Referenz mit Snapshot für unterstützte Nachrichtentypen; Umfragen und Anrufe ausgenommen. [Nachrichten][dc-message] | Element bietet Weiterleiten im Client; eigenes stabiles Forward-Event nicht belegt. [Element][mx-element], [Spezifikation][mx-spec] |
| F6 | Suche | `SearchGlobalRequest` für globale Suche; Telethon-Suche je Dialog ebenfalls verfügbar. [Telegram][tg-search], [Telethon][tg-client] | Abruf eingehender Nachrichten, kein Volltextendpunkt belegt. [API][sig-api] | Server-Suche je Guild mit `READ_MESSAGE_HISTORY` und `MESSAGE_CONTENT`; globale Bot-Suche nicht belegt. [Nachrichten][dc-message] | `POST /search` für Raumereignisse der zugänglichen Räume; optionale Raumfilter. [Spezifikation][mx-search] |
| F7 | Chat-Info | Teilnehmer, vollständige Chat-/Kanalinfos. [Telethon][tg-client], [Telegram][tg-groups] | Gruppeninfo, Gruppenbild und Kontakte abrufbar. [API][sig-api] | Guild-Mitglieder und Kanalmetadaten, mit Zugriffsrechten bzw. Intent. [Guilds][dc-guild], [Kanäle][dc-channels] | Mitglieder, Raumzustand und Profile. [Mitgliedschaft][mx-members], [Profile][mx-profile] |
| F9 | Erwähnungen | Nachrichten-Entities für Nutzername und Nutzer-ID. [Telegram][tg-entities] | `mentions` in `/v2/send`; der Client reicht die Felder weiter. [API][sig-api], [Client][sig-client] | Nutzer, Rollen, `@everyone`; kontrollierbar per `allowed_mentions`. [Nachrichten][dc-message] | `m.mentions` für Nutzer und Raum. [Spezifikation][mx-mentions] |
| F10/F11 | Entwürfe, Filter und Listen | Synchrone Entwürfe und Dialogfilter. [Entwürfe][tg-drafts], [Filter][tg-filters] | Entwurfssynchronisation und Chatfilter nicht belegt. [API][sig-api] | Kanal- und Threadtypen; private Filter/Entwürfe für Bots nicht belegt. [Kanäle][dc-channels] | Raum-Tags wie `m.favourite`, Spaces; Entwurfssynchronisation im stabilen API nicht belegt. [Tags][mx-tags], [Spaces][mx-spaces] |
| F12 | Stern-Markierung | Persönliche Ablage über „Gespeicherte Nachrichten“ und Nachrichten-Anheften belegt; Stern am Original nicht belegt. [Telegram][tg-saved], [Telethon][tg-client] | Gruppen-Pin; Stern-Markierung nicht belegt. [API][sig-api] | Kanal-Pins; private Stern-Markierung für Bots nicht belegt. [Nachrichten][dc-message] | `m.room.pinned_events`; persönlicher Nachrichtenstern nicht belegt. [Spezifikation][mx-pins] |
| F13 | Linkvorschau | `send_message(link_preview=...)` und `GetWebPagePreviewRequest`. [Telethon][tg-client], [Telegram][tg-preview] | `link_preview` in `/v2/send`; Metadaten werden vom Aufrufer geliefert. [API][sig-api], [Client][sig-client] | Embeds beim Senden und `SUPPRESS_EMBEDS`. [Nachrichten][dc-message] | Medienendpunkt `preview_url`, falls serverseitig angeboten. [Spezifikation][mx-preview] |
| F14 | Standort | Feste Position und Live-Standort via `InputMediaGeoPoint` und `InputMediaGeoLive`. [Position][tg-location], [Live-Standort][tg-live] | nicht belegt. [API][sig-api] | Strukturierter Standort nicht belegt. [Nachrichten][dc-message] | Feste Position via `m.location` mit Geo-URI. [Spezifikation][mx-location] |
| F15 | Kontakt/vCard | `InputMediaContact` mit vCard-Feld. [Telegram][tg-contact] | Abruf und lokale Kontaktverwaltung, `/contacts/{number}/sync` synchronisiert eigene Geräte; Kontakt als Chat-Nachricht nicht belegt. [API][sig-api] | Datei als Anhang möglich; strukturierte Kontaktkarte nicht belegt. [Nachrichten][dc-message] | `m.file` für Dateien; strukturiertes Kontaktformat nicht belegt. [Spezifikation][mx-spec] |
| F16 | Umfrage erstellen/abstimmen | `InputMediaPoll` via `sendMedia` und `SendVoteRequest`. [Telegram][tg-polls], [Telethon-Paket][tg-pin] | Erstellen, abstimmen, schließen über `/v1/polls/{number}` und `/vote`. [API][sig-api] | Über Create Message erstellen und Ergebnisse abfragen; Apps dürfen nicht abstimmen. [Poll-API][dc-polls] | Erstellen und abstimmen im angenommenen [MSC3381][mx-polls] und in Element Web belegt. [Erstellen][mx-element-create], [Abstimmen][mx-element-vote]. In der geprüften stabilen [Client-Server-Spezifikation][mx-spec] fehlt der Abschnitt. |
| F17 | Sticker/GIF | Statische/animierte Sticker und GIFs, die Telegram auch als stumme MP4-Animation behandelt. [Sticker][tg-stickers], [GIFs][tg-gifs] | `sticker` in `/v2/send`, Stickerpacks; binärer Anhang möglich, eigener GIF-Endpunkt nicht belegt. [API][sig-api] | `sticker_ids` beim Senden und Dateianhänge; eigener GIF-Suchendpunkt nicht belegt. [Nachrichten][dc-message], [Sticker][dc-stickers] | `m.sticker` und Bildnachrichten mit MIME-Typ; GIF-Suche nicht belegt. [Sticker][mx-stickers], [Spezifikation][mx-spec] |
| F18 | Gruppenverwaltung | Teilnehmer, Einladungen, Erstellung und Adminrechte für Gruppen/Supergruppen. [Telegram][tg-groups], [Telethon][tg-client] | Erstellen, Einladungsbeitritt, Mitglieder und Admins verwalten. [API][sig-api] | Server-, Rollen-, Kanal- und Threadverwaltung mit Berechtigungen. [Guilds][dc-guild], [Kanäle][dc-channels] | Räume erstellen, einladen, beitreten, entfernen oder bannen; Power Levels regeln die Rechte. [Mitgliedschaft][mx-members], [Power Levels][mx-power] |
| F19 | Aktionen auf mehrere Nachrichten | Weiterleiten und Löschen per ID-Liste. [Telethon][tg-client] | Sammellöschen bzw. Sammelweiterleiten nicht belegt. [API][sig-api] | Bulk Delete für 2–100 Nachrichten in Serverkanälen mit Recht, keine Nachricht älter als zwei Wochen. [Nachrichten][dc-message] | Redaction pro Event. Sammeloperation nicht belegt. [Spezifikation][mx-redaction] |
| F20 | Selbstlöschend / einmal ansehen | Chat-Verlaufstimer und `ttl_seconds` für Medien, einschließlich Einmalansicht in geeigneten Chats. [Timer][tg-ttl], [Medien][tg-views] | Ablauftimer für Kontakte/Gruppen und `view_once` für Anhänge. [API][sig-api], [Client][sig-client] | `EPHEMERAL` für private Interaktionsantworten; Chat-Timer oder Einmalansicht nicht belegt. [Nachrichten][dc-message] | Stabile Chat-Timer- oder Einmalansicht-Operation nicht belegt. [Spezifikation][mx-spec] |
| F21 | Status/Stories/Kanäle | `stories.sendStory` und Broadcast-Kanäle. [Stories][tg-stories], [Kanäle][tg-groups] | `ignore_stories` beim HTTP-Abruf außerhalb des JSON-RPC-Modus; Story-Versand und Verarbeitung im JSON-RPC-Stream nicht belegt. [API][sig-api] | Kanaltypen einschließlich Ankündigungskanälen, Crosspost; Stories nicht belegt. [Kanäle][dc-channels], [Nachrichten][dc-message] | Öffentliche Räume, Raumverzeichnis und Spaces; persönliche Stories im stabilen API nicht belegt. [Spezifikation][mx-spec], [Spaces][mx-spaces] |
| F22 | Mitglied-Tags/Ereignisse | Mitglied-Tags über `EditChatParticipantRankRequest` je nach Gruppenrechten. Geplante Gruppenanrufe mit Startbenachrichtigung; allgemeine Gruppentermine mit Zusagen nicht belegt. [Telegram Tags][tg-ranks], [Gruppenanrufe][tg-group-calls] | Mitglied-Tags und Termine nicht belegt. [API][sig-api] | Rollen je Mitglied und terminierte Guild-Events mit teilnehmenden Nutzern. [Guilds][dc-guild], [Guild Scheduled Events][dc-scheduled] | Mitgliedsereignisse und Power Levels; vergleichbare Mitglied-Tags und Terminplanung mit Zusagen im stabilen API nicht belegt. [Mitgliedschaft][mx-members], [Power Levels][mx-power] |
| F23 | Anrufe | TL-Signalisierung für Einzel- und Gruppenanrufe vorhanden. Audio-/Video-Transport im ChatAssistant-Modul ist nicht belegt. [Telegram Einzelanrufe][tg-calls], [Gruppenanrufe][tg-group-calls], [Telethon-Paket][tg-pin], [Modul][ca-telegram] | REST-Operation für Anrufe nicht belegt. [API][sig-api] | Bots können auf Sprachkanäle zugreifen. Persönliche Messenger-Anrufe für Bots sind nicht belegt. [Voice-Verbindungen][dc-voice] | VoIP-Signalisierung in der Client-Server-Spezifikation. Gruppenanrufe über MatrixRTC haben eigene Spezifikationsvorschläge. [VoIP][mx-voip], [MatrixRTC][mx-rtc] |

Die Emoji-Auswahl (F8) ist eine Oberfläche. Die APIs zu Reaktionen und
Nachrichten in F1 und F9 dokumentieren, welche Emoji-Daten übertragen werden.

## F15 und F17 im Backend

| Messenger | Kontakte senden | Sticker hochladen | GIF senden |
| --- | --- | --- | --- |
| WhatsApp | WAHA `sendContactVcard` | WebP über WAHA `sendSticker` (ab WAHA 2026.8.2) | WAHA `sendVideo` konvertiert GIF zu MP4. NOWEB und GOWS setzen `gifPlayback`. [Senden][waha-send], [NOWEB][waha-gif-noweb], [GOWS][waha-gif-gows] |
| Telegram | [MTProto-Kontakt][tg-contact] mit vCard | WebP oder TGS als [Sticker][tg-stickers] | [MTProto-Animation][tg-gifs] |
| Signal | `.vcf`-Anhang | Datei-Upload als Sticker wird abgelehnt | GIF-Anhang |
| Matrix | `.vcf`-Anhang | WebP als [`m.sticker`][mx-stickers] | GIF-Anhang als `m.image` |
| Discord | `.vcf`-Anhang | Datei-Upload als Sticker wird abgelehnt | GIF-Anhang |

- `chatassistant/messenger/send_contact` erwartet `module`, `chat_id` und entweder
  `contact_id` aus `chatassistant/phone/contacts` oder `name` und `numbers` als Liste.
  Eine Telefonbuch-ID steht für genau einen Nummerneintrag. Mit `numbers` lassen sich
  mehrere ausgewählte Nummern in einer vCard 3.0 senden.
- `chatassistant/messenger/send_sticker` erwartet `module`, `chat_id`, `filename` und
  die Datei als `content_base64`. Beide Befehle erfordern Adminrechte und akzeptieren
  `reply_to`. GIFs werden über den bestehenden Medien-Upload mit `image/gif` gesendet.
- Nachrichten enthalten bei erkannten Kontakten `contact` mit `name` und `numbers`.
  Bei mehreren Karten in einer Nachricht wird der erste lesbare Kontakt angezeigt.
  Als Anhang bleibt die Originaldatei verfügbar. Sticker und GIFs ergänzen den
  bestehenden `media`-Wert um `kind: sticker` bzw. `kind: gif`.
- Bei aktivierter Archivierung bleiben Kontakt- und Sticker-/GIF-Felder verfügbar.
  Der Versand erfolgt über das jeweils eingerichtete Messenger-Konto und nur auf
  ausdrückliche Anforderung. Die Karte und externe GIF-Suchdienste sind außerhalb
  dieses Backend-Pakets.

## Vergleich und Ideen

- [Beeper](https://www.beeper.com/) präsentiert einen gemeinsamen Posteingang
  und beschreibt für die meisten Dienste Verbindungen auf dem Gerät. Nicht
  annehmen, dass dies für alle Netzwerke und Funktionen gleichermaßen gilt.
- [mautrix](https://docs.mau.fi/bridges/) dokumentiert selbst betriebene
  Matrix-Bridges und nennt auch gehostete Angebote. Brücken können neue
  Vertrauens- und Verschlüsselungsgrenzen schaffen.
- [Ferdium](https://github.com/ferdium/ferdium-app) bündelt Dienste in einer
  Desktop-Anwendung; daraus folgt keine identische Protokoll- oder
  Datenhaltung zu ChatAssistant.
- [Franz](https://meetfranz.com/) beschreibt isolierte Dienste, gemeinsame
  Benachrichtigungen und Aufgaben. Idee: nachvollziehbare Netz- und
  Kontokennzeichnung; diese Funktionen sind keine Alleinstellungsmerkmale.
- [Beeper-Verbindungstypen](https://help.beeper.com/en_US/chat-networks/using-on-device-chat-network-connections-in-beeper):
  On-Device muss pro Gerät eingerichtet werden; Cloud synchronisiert über
  Beeper-Server. Daraus folgt keine pauschale Datenschutzparität.
- Produktidee: transparente Fähigkeitsanzeigen je Konto/Chat und ein klar
  als **neues Senden** gekennzeichnetes Weiterleiten zwischen Diensten.
  HA-Integration und lokale Steuerung sind Positionierungsmöglichkeiten,
  aber keine ohne Wettbewerbsprüfung nachgewiesenen Alleinstellungsmerkmale.

## Backlog-Abgleich und offene Nachweise

- E1 (Architektur) ist die Grundlage für Fähigkeiten und gemeinsame Ereignisse;
  E2–E7 entsprechen im Wesentlichen F1–F23. Nicht als bereits umgesetzt abhaken.
- Die Anforderung „Globale Suche“ steht unter E3; die bereits vorhandene
  Chat-Suche und Archivsuche sind nicht gleichbedeutend mit globaler Suche.
- Die Tabellen erfassen die für F1–F23 gefundenen Hersteller- und API-Belege.
  Offene Nachweise stehen in der jeweiligen Zelle. Besonders offen sind
  WAHA-Engine- und Versionsunterschiede sowie das Zusammenspiel aus
  Rechteprüfung, Empfängersicht und Archiv bei Löschaktionen.
- Live-Tests mit Testkonten müssen getrennt Empfangen/Senden/Update/Rechte,
  Gast-/Gruppenfälle, Synchro, Neustart und Fehler prüfen. Keine echten
  Nachrichten oder Konten ohne ausdrückliche Freigabe verwenden.
- Doppelte und veraltete Brainstorm-Einträge zunächst nur als Vorschläge
  kennzeichnen; nichts löschen oder abschließen, solange der Nachweis fehlt.
- `d123649d` E2: Die pauschale Behauptung „alle Gateways können es“ wurde
  korrigiert; F5 netzübergreifend bedeutet neues Senden. `00a42eab` E3
  enthält globale Suche und ist kein
  Duplikat der vorhandenen Einzelchat- oder Archivsuche.
- `ec334366` Archiv und `8594a4e5` Stummschalten überschneiden sich mit
  erledigten Repository-Einträgen, aber deren vollständige Anforderungen,
  insbesondere Signal-Verlaufsgrenze und alle Ton-/Push-Pfade, sind noch
  nicht nachgewiesen. Nicht abschließen.
- Interner Chat und externe Messenger getrennt halten: erledigte interne
  Reaktionen/Kontextmenüs sind kein Duplikat von E2.

## Lückenbewertung

R5 bewertet die Lücken im externen Messenger-Chat auf Basis von [R1](#r1--whatsapp-und-priorisierte-f1f23-gap-matrix),
[R2](#r2--waha-nach-engine) und [R3](#r3--telegram-signal-discord-und-matrix).
Die [Backlog-Einträge][r5-backlog] liefern die Zuordnung zu den Epics, der
[Release-Plan][r5-plan] die Reihenfolge der Züge. Die Prioritäten sind Vorschläge
für den Haushaltsalltag. P1 deckt häufige Kernaktionen und das Wiederfinden von
Nachrichten ab. P2 steht für nützliche Ausbauschritte, P3 für gelegentlichen Bedarf
und P4 für geringen Haushaltsnutzen oder offene Voraussetzungen. S steht für einen
kleinen Eingriff, M für mehrere Komponenten und L für Änderungen über mehrere
Adapter oder Datenpfade hinweg. Die Aufwände gelten für den beschriebenen Umfang
nach E1c (Fähigkeitsflags) und E1d (Nachrichtenmodell).

Die Gateway-Spalten zeigen dokumentierte Möglichkeiten für WAHA (WEBJS, NOWEB
und GOWS), Telegram mit Nutzerkonto, Signal REST 0.102 im JSON-RPC-Modus, Discord mit
Bot und Matrix im aktuellen ChatAssistant-Zugriffsrahmen. Bei Matrix setzt dieser
lesbare, unverschlüsselte Räume voraus. „Offen“ bezeichnet eine Operation ohne
Beleg in den geprüften Quellen. Konto-, Raum- und Serverrechte gelten zusätzlich.
Neue Funktionen, die Daten aus dem Haus übertragen, bleiben ab Werk aus und
erfordern eine bewusste Freigabe. Die Bewertung beruht auf Dokumentation und
Quellcode. Das Verhalten mit realen Gateways, Clients und Konten ist ungeprüft.
[WAHA-Engines][waha-engine], [Signal-App][ca-signal-run], [Matrix-Adapter][ca-matrix].

Mit **Adapter** sind die [Messenger-Module][r5-adapters] gemeint. **Basis** steht
für [`messenger/base.py`][ca-base], **Hub** für [`messenger/__init__.py`][r5-hub],
**WS** für [`websocket_messenger.py`][r5-ws], **Karte** für
[`chatassistant-card.js`][r5-card] und **Archiv** für [`archive.py`][r5-archive].

| Funktion und Lücke | Nutzen im Haushalt | Aufwand und betroffene Module | Datenschutzrisiko | WAHA | Telegram | Signal | Discord | Matrix | Prio · Epic |
|---|---|---|---|---|---|---|---|---|---|
| **F1 · Reaktionen setzen und anzeigen** | Hoch. Zusagen und Empfang kurz bestätigen. | M · Basis, Adapter, Hub, WS, Karte | Mittel. Emoji, Urheber und Zeit geben Gesprächskontext preis. | Setzen und Ereignisse auf allen drei Engines. [Nachrichten][waha-messages] | Setzen und Updates. [Reaktionen][tg-reactions] | Setzen und Entfernen per REST, Empfang im Adapter aufarbeiten. [API][sig-api], [Adapter][ca-signal] | Setzen, Entfernen und Gateway-Ereignisse. [Nachrichten][dc-message], [Ereignisse][dc-events] | `m.reaction` und `m.annotation`. [Spezifikation][mx-reactions] | **P1 · E2** |
| **F2 · Tippen und Präsenz** | Mittel. Bei Absprachen sehen, ob eine Antwort bevorsteht. | M · Basis, Adapter, Hub, WS, Karte | Hoch. Status verrät Aktivitätszeiten. Tippanzeige kurzlebig halten und Online-Anzeige gesondert freigeben. | Tippen und Präsenz je Chat, Sammelabruf in NOWEB/GOWS. [Präsenz][waha-presence] | Tippen und eigener Online-Status. [Telethon][tg-client], [Status][tg-status] | Tippindikator. Online-Präsenz offen. [API][sig-api] | Kanal-Tippindikator, Präsenz-Events mit Intent. [Kanäle][dc-channels], [Gateway][dc-gateway] | `m.typing` und Präsenz-API. [Tippen][mx-typing], [Präsenz][mx-presence] | **P2 · E2** |
| **F3 · Eigene Nachrichten bearbeiten und Änderungen anzeigen** | Hoch. Falsche Uhrzeiten oder Abholorte korrigieren. | M · Basis, Adapter, Hub, WS, Karte, Archiv | Mittel. Überholte Texte könnten weiter in Suche oder Archiv erscheinen. | Bearbeitung und `message.edited` auf allen drei Engines. [Chats][waha-chats], [Nachrichten][waha-messages] | Bearbeiten und `MessageEdited`. [Telethon][tg-client] | `/v2/send` mit `edit_timestamp`. Verarbeitung eingehender Änderungen prüfen. [API][sig-api], [Client][sig-client] | Eigene Nachricht per PATCH. [Nachrichten][dc-message] | `m.replace` durch denselben Absender. [Spezifikation][mx-edits] | **P1 · E2** |
| **F4 · Für alle löschen und Widerruf anzeigen** | Hoch. Versehentlich geteilte Nachrichten zurückziehen. | L · Basis, Adapter, Hub, WS, Karte, Archiv und [`messenger/media.py`][r5-media] | Hoch. Widerruf, lokale Kopien und bereits gespeicherte Medien haben verschiedene Reichweiten. Erfolg und Reichweite sichtbar machen. | Widerruf und Ereignis auf allen drei Engines. Rechte und Fristen offen. [Lösch-API][waha-delete], [Ereignisse][waha-messages] | Löschen mit Widerruf, abhängig von Dialogtyp und Rechten. [Privatchats][tg-delete], [Kanäle][tg-channel-delete] | `remote-delete` mit Empfänger und Zeitstempel. [API][sig-api] | Eigene löschen, fremde im Serverkanal mit `MANAGE_MESSAGES`. [Nachrichten][dc-message] | Redaction mit Raumrechten. [Spezifikation][mx-redaction] | **P1 · E2** |
| **F5 · Weiterleiten** | Hoch. Einladungen und Absprachen gezielt weitergeben. | L · Basis, Adapter, WS, Karte, Medienpfad | Hoch. Inhalt und Anhänge gelangen an neue Empfänger. Zielnetz und Zielchat vor dem Senden bestätigen. | Nativ in WEBJS/NOWEB und im GOWS-Release-Code. GOWS braucht das gespeicherte Original und schließt Umfragen aus. [Senden][waha-send], [GOWS][waha-forward-gows] | Nativ, geschützte Chats können Weiterleiten sperren. [API][tg-forward] | Natives Weiterleiten offen. Neues Senden grundsätzlich möglich. [API][sig-api] | `FORWARD`-Snapshot für unterstützte Nachrichtentypen. [Nachrichten][dc-message] | Element bietet Weiterleiten im Client. Stabiles Forward-Event offen. [Element][mx-element], [Spezifikation][mx-spec] | **P1 · E2** nativ, **P2 · E2** netzübergreifend als neues Senden |
| **F6 · Globale Suche über die vorhandene Chat- und Archivsuche hinaus** | Hoch. Absprachen, Links und Dokumente über mehrere Familienchats wiederfinden. | L · Hub, Adapter, WS, Archiv, Karte | Hoch. Suchwörter gehen bei Serversuche an den jeweiligen Dienst. Lokalen Index auf freigegebene Quellen begrenzen. | Verlauf für lokalen Trefferabgleich. WEBJS je Chat, NOWEB mit Store und GOWS auch über `chatId=all`. [Chats][waha-chats] | `SearchGlobalRequest` für das jeweilige Konto. [API][tg-search] | Lokaler empfangener Verlauf. REST-Volltextsuche offen. [API][sig-api], [Adapter][ca-signal] | Suche je Server mit `READ_MESSAGE_HISTORY` und `MESSAGE_CONTENT`. [Nachrichten][dc-message] | `/search` über zugängliche Räume. [Spezifikation][mx-search], [Adapter][ca-matrix] | **P1 · E3** |
| **F7 · Chat-Info um Mitglieder und Chat-Aktionen ergänzen** | Mittel. Teilnehmende und Chat-Kontext prüfen, wichtige Chats anpinnen oder stummschalten. | M · Adapter, WS, Karte und [`mute_store.py`][r5-mutes] | Mittel. Mitgliedschaft, Profile und Kontakte nur für berechtigte Ansichten abrufen. | Chatmetadaten und Gruppenmitglieder. Der Adapter liest Pin- und Stummstatus. [Chats][waha-chats], [Gruppen][waha-groups], [Adapter][ca-wa] | Chat-/Kanalinfo und Teilnehmer je nach Rechten. Dialog-Pin und Benachrichtigungseinstellungen verfügbar. [Gruppen][tg-groups], [Pin][r5-tg-pin], [Stumm][r5-tg-mute] | Gruppeninfo, Gruppenbild und Kontakte. [API][sig-api] | Kanalinfos und berechtigte Mitgliederabfrage. [Kanäle][dc-channels], [Server][dc-guild] | Raumzustand, Mitglieder und Profile. [Mitgliedschaft][mx-members], [Profile][mx-profile] | **P2 · E3** |
| **F8 · Emoji-Auswahl im Eingabefeld** | Mittel. Schnelle Eingabe am gemeinsamen Tablet. | S · Karte | Niedrig. Lokale Auswahl genügt. | Unicode im vorhandenen Sendepfad. [Senden][waha-send] | Unicode im vorhandenen Sendepfad. [Telethon][tg-client] | Unicode im vorhandenen Sendepfad. [API][sig-api] | Unicode im vorhandenen Sendepfad. [Nachrichten][dc-message] | Unicode im vorhandenen Sendepfad. [Spezifikation][mx-spec] | **P2 · E4** |
| **F9 · Gezielte Erwähnungen senden und hervorheben** | Mittel. Aufgaben einem Gruppenmitglied zuordnen. | M · Basis, Adapter, WS und Karte mit den Teilnehmerdaten aus F7 | Mittel. Erwähnungen verknüpfen Profile mit Inhalt und können Push auslösen. Sammelerwähnungen bewusst freigeben. | `mentions`, Rollen- und Engine-Details offen. [Senden][waha-send] | Entities für Nutzernamen und Nutzer-IDs. [Entities][tg-entities] | `mentions` in `/v2/send`. [Client][sig-client] | Nutzererwähnungen werden beim Versand bereits geparst. Gemeinsame Anzeige und gezielte Auswahl ergänzen. [Adapter][ca-discord], [API][dc-message] | `m.mentions` für Nutzer und Raum. [Spezifikation][mx-mentions] | **P2 · E4** |
| **F10 · Entwurf pro Chat behalten** | Hoch. Unterbrochene Eingabe wiederaufnehmen. | S · Karte für lokale Entwürfe. Telegram-Sync wäre M mit Adapter und WS. | Mittel lokal, hoch bei Sync. Ungesendeter Text kann auf gemeinsam genutzten Geräten oder beim Anbieter sichtbar werden. | Lokal möglich, Gateway-Sync offen. [Engine-Übersicht][waha-engine] | Lokaler Entwurf oder nativer Geräte-Sync. [Entwürfe][tg-drafts] | Lokal möglich, Gateway-Sync offen. [API][sig-api] | Lokal möglich, Bot-Sync offen. [Kanäle][dc-channels] | Lokal möglich, stabiler Sync offen. [Spezifikation][mx-spec] | **P2 · E4**, lokal zuerst |
| **F11 · Chatliste nach ungelesen, Gruppen und Favoriten filtern** | Hoch. Wichtige Haushaltschats in langen Listen schneller finden. | M · Karte, WS, Adapter und [`messenger/read_markers.py`][r5-markers] | Niedrig bei lokalen Filtern. Synchrone Favoriten und Lesestatus verraten Gewohnheiten. | Chatmetadaten, Ungelesen-Markierung und Labels je Engine. [Chats][waha-chats], [Labels][waha-labels] | Native Dialogfilter. [API][tg-filters] | Lokale Filter anhand des bekannten Verlaufs und der Gruppen. [Adapter][ca-signal], [API][sig-api] | Kanal-/Threadtypen, private Bot-Filter offen. [Kanäle][dc-channels] | Favoritentag und Spaces als mögliche Quellen. [Tags][mx-tags], [Spaces][mx-spaces] | **P2 · E4** |
| **F12 · Nachrichten persönlich markieren und gesammelt anzeigen** | Mittel. Rezepte, Listen und Adressen wiederfinden. | M · WS, Karte und lokaler Speicher plus WAHA-Adapter für native Synchronisation | Mittel. Eine persönliche Merkliste bündelt sensible Verweise. | `/api/star` in WEBJS und NOWEB, GOWS offen. [Nachrichten][waha-messages] | Lokaler Stern möglich. Gespeicherte Nachrichten sind eine eigene Ablage. [API][tg-saved] | Lokaler Stern möglich. Dokumentierter Gruppen-Pin ist für die Gruppe sichtbar. [API][sig-api] | Lokaler Stern möglich, Kanal-Pins sind geteilt. [Nachrichten][dc-message] | Lokaler Stern möglich, Raum-Pins sind geteilt. [Spezifikation][mx-pins] | **P2 · E3** |
| **F13 · Linkvorschau beim Senden und Empfangen steuerbar machen** | Mittel. Geteilte Links schneller einschätzen. | M · Basis, Adapter, WS, Karte und [`privacy.py`][r5-privacy] | Hoch. Der Vorschauabruf kann URL, Netzwerkadresse und Abrufzeit offenlegen. Externe Abrufe gesondert freigeben. | `linkPreview` auf allen drei Engines, eigene Metadaten in NOWEB/GOWS. [Senden][waha-send], [GOWS][waha-202503] | Vorschauen beim Versand steuerbar, Metadaten teilweise schon dargestellt. [Telethon][tg-client], [Adapter][ca-telegram] | `/v2/send` nimmt bereitgestellte Vorschau-Metadaten an. [Client][sig-client] | Embeds und `SUPPRESS_EMBEDS`. [Nachrichten][dc-message] | `preview_url`, falls der Homeserver den Endpunkt anbietet. [Spezifikation][mx-preview] | **P2 · E4** |
| **F14 · Standort strukturiert senden und anzeigen** | Mittel. Treffpunkte und Abholorte teilen. | M · Basis, Standort-Adapter, WS, Karte. Live und HA-Zonen wären weiterer Aufwand. | Hoch. Genaue Koordinaten und Live-Verläufe legen Aufenthaltsorte offen. Feste Position nur nach Bestätigung senden. | Feste Position auf allen drei Engines, Live offen. [Senden][waha-send] | Feste Position und Live-Standort. [Position][tg-location], [Live][tg-live] | Strukturierter Standort offen. [API][sig-api] | Strukturierter Standort offen. [Nachrichten][dc-message] | Feste Position per `m.location`. [Spezifikation][mx-location] | **P3 · E5**, zuerst feste Position |
| **F15 · Kontakt als Kontaktkarte teilen** | Mittel. Einen benötigten Kontakt gezielt weitergeben. | M · Basis, Adapter, WS, Karte und [`phonebook.py`][r5-phonebook] | Hoch. Telefonnummern und weitere Daten Dritter verlassen den Haushalt. Felder einzeln auswählbar machen. | `sendContactVcard` auf allen drei Engines. [Senden][waha-send] | Strukturierter Kontakt mit vCard-Feld. [API][tg-contact] | Kontaktverwaltung möglich, Versand als Kontaktkarte offen. [API][sig-api] | vCard-Datei als Anhang möglich, Kontaktkarte offen. [Nachrichten][dc-message] | Datei per `m.file` möglich, Kontaktkarte offen. [Spezifikation][mx-spec] | **P3 · E5** |
| **F16 · Umfragen erstellen, abstimmen und auswerten** | Mittel. Termine, Essen und gemeinsame Aktivitäten abstimmen. | L · Basis, Adapter, Hub, WS, Karte | Mittel. Stimmen können einzelnen Personen zugeordnet sein. Sichtbarkeit vor dem Erstellen anzeigen. | WEBJS/GOWS können erstellen und abstimmen. NOWEB kann erstellen und Stimmen empfangen. [Engine-Matrix][waha-polls-engine], [API][waha-polls] | Erstellen, abstimmen und Ergebnisse. [API][tg-polls] | Erstellen, abstimmen und schließen. [API][sig-api] | Erstellen und Ergebnisse abrufen. Abstimmen für Apps gesperrt. [API][dc-polls] | In Element für MSC3381 umgesetzt. Stabile API offen. [MSC3381][mx-polls], [Element][mx-element-vote] | **P3 · E5** |
| **F17 · Sticker und GIFs gezielt versenden** | Mittel. Ausdrucksmöglichkeiten im Familienchat. | M · Basis, Adapter, WS, Karte, Medienpfad | Mittel. Externe Katalogsuche kann Suchbegriffe und Abrufdaten übertragen. | Sticker auf allen drei Engines, GIF-Wiedergabe in NOWEB/GOWS belegt. [Nachrichten][waha-messages], [NOWEB][waha-gif-noweb], [GOWS][waha-gif-gows] | Sticker und GIFs bzw. stumme MP4-Animationen. [Sticker][tg-stickers], [GIFs][tg-gifs] | Sticker und Dateianhänge. Eigene GIF-Suche offen. [API][sig-api] | Sticker und Dateianhänge. Eigene GIF-Suche offen. [Sticker][dc-stickers], [Nachrichten][dc-message] | `m.sticker` und Bild mit MIME-Typ. GIF-Suche offen. [Sticker][mx-stickers] | **P3 · E5** |
| **F18 · Gruppen verwalten** | Mittel. Haushaltsgruppen und Einladungen pflegen. | L · Basis, Adapter, WS, Karte | Hoch. Rollenänderungen und Einladungen verändern den Zugriff auf private Gruppen. Berechtigung und Ziel vor der Aktion prüfen. | Erstellen, einladen, Mitglieder und Admins verwalten. Gruppen-DELETE nur für WEBJS belegt. [Gruppen][waha-groups], [NOWEB][waha-group-noweb], [GOWS][waha-group-gows] | Gruppen, Einladungen und Adminrechte. [API][tg-groups] | Erstellen, Einladung, Mitglieder und Admins. [API][sig-api] | Server-, Rollen-, Kanal- und Threadverwaltung mit Rechten. [Server][dc-guild], [Kanäle][dc-channels] | Räume, Einladungen und Mitgliedschaft mit Power Levels. [Mitgliedschaft][mx-members], [Rechte][mx-power] | **P3 · E6** |
| **F19 · Mehrere Nachrichten auswählen** | Mittel. Zusammenhängende Nachrichten in einem Schritt kopieren, weiterleiten oder löschen. | M · Karte, WS, Adapter nach F4/F5 | Hoch bei Weiterleiten oder Löschen. Ziel und Anzahl vorab anzeigen, Teilerfolg je Nachricht ausweisen. | Auswahl über Einzelaktionen. Native Sammelaktion für freie Auswahl offen. [Chats][waha-chats], [Senden][waha-send] | Native ID-Listen für Löschen und Weiterleiten. [Telethon][tg-client] | Einzelwiderruf möglich, Sammeloperation offen. [API][sig-api] | Bulk Delete mit Recht für 2–100 Nachrichten bis zu zwei Wochen alt in Serverkanälen. [Nachrichten][dc-message] | Auswahl über einzelne Redactions, native Sammeloperation offen. [Spezifikation][mx-redaction] | **P3 · E6** |
| **F20 · Ablaufsteuerung und Einmalansicht** | Niedrig. Gelegentlich kurzlebige Familieninhalte teilen. | L · Basis, Adapter, Hub, WS, Karte, Archiv und Medienpfad | Hoch. `view_once`-Medien werden nicht im Archiv gespeichert; selbstlöschende Nachrichten werden nach Ablauf aus dem Archiv entfernt. | Nur lesend: eingehend `ephemeral` + `view_once`. WAHA bietet kein Setzen und kein Senden. [Changelog][waha-changelog] | `messages.setHistoryTTL` (0/24h/7d/90d), `ttl_seconds` beim Senden in Direktchats, eingehend `ephemeral` + `view_once`. [Timer][tg-ttl], [Medien][tg-views] | `expiration_in_seconds` für Kontakte und `expiration_time` für Gruppen ab 0.90 (24h/7d/90d, 0 verwirft das Gateway), `view_once` ab 0.94. Eingehend `expiresInSeconds` und `viewOnce` ohne Mediendownload. [API][sig-api], [Adapter][ca-signal] | Nicht unterstützt (`disappearing` / `view_once` nicht vorhanden). [Nachrichten][dc-message] | Nicht unterstützt (`disappearing` / `view_once` nicht vorhanden). [Spezifikation][mx-spec] | **P4 · E7** (umgesetzt) |
| **F21 · Status, Stories und Kanalverwaltung** | Niedrig. Haushaltsmeldungen erreichen die Zielgruppe meist schon per Chat. | L · Basis, Adapter, Hub, WS, Karte, Medienpfad | Hoch. Empfängerkreise und Sichtbarkeit können sich stark von Chats unterscheiden. | Status auf allen drei Engines mit unterschiedlicher Zielgruppensteuerung. Kanalfunktionen je Engine, Folgen in GOWS. [Status][waha-status], [Kanäle][waha-channels] | Stories und Broadcast-Kanäle. [Stories][tg-stories], [Kanäle][tg-groups] | Story-Versand und Verarbeitung im JSON-RPC-Stream offen. [API][sig-api] | Ankündigungskanäle und Crosspost. Stories offen. [Kanäle][dc-channels], [Nachrichten][dc-message] | Öffentliche Räume, Verzeichnis und Spaces. Stabile Stories offen. [Spezifikation][mx-spec], [Spaces][mx-spaces] | **P4 · E7** (WhatsApp und Telegram umgesetzt) |
| **F22 · Mitglied-Tags und Gruppenereignisse** | Mittel. Rollen kenntlich machen und Zusagen für Familientermine sammeln. | M · Basis, Adapter, Hub, WS und Karte. Einheitliche Terminverwaltung wäre L. | Mittel. Tags, Zusagen und Erinnerungen verraten Rollen und Verfügbarkeit. | `member_tags` (`chat_info.members[].tag`, `chatassistant/messenger/group_member_tag`) + Gruppenereignisse (`member_tag_changed`, `group_changed`). [Gruppen][waha-groups], [Termine][waha-event-engine] | `member_tags` (Admin-Custom-Title `rank` in `chat_info.members[].tag` lesen & via `group_member_tag` setzen) + Gruppenereignisse. [Tags][tg-ranks], [Gruppenanrufe][tg-group-calls] | Nicht unterstützt (`member_tags` nicht vorhanden). [API][sig-api] | Nicht unterstützt (`member_tags` nicht vorhanden). [Server][dc-guild], [Termine][dc-scheduled] | Power-Level-Namen (`Admin`/`Moderator`) lesend in `chat_info.members[].tag`; kein Schreiben. [Spezifikation][mx-spec] | **P4 · E6**, nach F18 (umgesetzt) |
| **F23 · Externe Messenger-Anrufe** | Niedrig. Interne Anrufe decken den häufigen Haushaltsfall bereits ab. | L · Adapter, WS, Karte und vorhandene [Anrufsignalisierung][ca-calls] | Hoch. Audio, Video und Verbindungsdaten können Geräte und Haushalt verlassen. | Eingangssignale und Ablehnen. Audio-/Video-Annahme oder -Start per API offen. [Anrufe][waha-call-engine] | Signalisierung vorhanden. Medienpfad im verwendeten Modul offen. [Einzelanrufe][tg-calls], [Gruppenanrufe][tg-group-calls] | REST-Anrufoperation offen. [API][sig-api] | Bot-Sprachkanäle möglich, persönliche Bot-Anrufe offen. [Voice][dc-voice] | VoIP-Signalisierung und separate MatrixRTC-Vorschläge für Gruppen. [VoIP][mx-voip], [MatrixRTC][mx-rtc] | **P4 · E7** (Anzeigen und Ablehnen umgesetzt, Gespräche nur bei belegtem Medienpfad) |

### Vorschlag für die Release-Züge

- **E2 nach E1c/E1d.** Im ersten Zug F1 und F3 beginnen, zunächst mit GOWS und
  Telegram. Im nächsten Zug F4 mit geklärtem Widerrufsverhalten im Archiv und
  F5 nativ für belegte Gateway-Operationen. F2 und netzübergreifendes F5 folgen
  als P2, sobald die Freigabe je Konto und die Zielbestätigung verfügbar sind.
- **E3 nach E2.** F6 zuerst. Telegram und Matrix liefern kontobezogene
  Suchergebnisse, Discord je Server. Signal und WAHA ergänzen Treffer aus dem
  verfügbaren lokalen bzw. abgerufenen Verlauf. F7 und F12 folgen mit der
  vorhandenen Galerie, lokalen Stummschaltung und persönlicher Merkliste als
  Ausgangspunkt. [WS][r5-ws], [Archiv][r5-archive], [Mute-Speicher][r5-mutes].
- **E4 bis E7** folgen gemäß Plan. F8 ist eine kleine lokale Ergänzung. F19
  folgt den Einzelaktionen aus F4/F5, F20 setzt einen geklärten Umgang mit
  lokalen Kopien voraus. Eine konkrete Zugnummer hängt von E1 und der Freigabe
  der jeweiligen Schritte ab. [Release-Plan][r5-plan].

### Neue Vorschläge außerhalb des Backlogs

| Vorschlag | Nutzen und Aufwand | Prio · Epic |
|---|---|---|
| Suchabdeckung je Quelle anzeigen | Bei F6 auf einen Blick sehen, ob ein Ergebnis aus dem Archiv, einem abgerufenen Verlauf oder einer Serversuche stammt und welche Quellen fehlen. M · WS und Karte. Die Abdeckung lässt sich ohne zusätzliche Nachrichtendaten anzeigen. [Quellen im Ist-Stand][r5-ws], [Discord-Suche][dc-message], [WAHA-Verlauf][waha-chats] | **P2 · E3**, nach F6 |
| Versionsgebundene API-Vertragstests für die Adapter | Synthetische Ereignisse und Antworten für F1/F3/F4 bei Gateway-Updates prüfen, insbesondere die Unterschiede der WAHA-Engines und Signal-JSON-RPC. M · Adapter und gemeinsamer Ereignisvertrag. Testdaten enthalten ausschließlich erfundene Inhalte. [WAHA-Release][waha-release], [Signal-Client][sig-client], [Modulvertrag][ca-base] | **P2 · E2**, parallel zu den ersten Basisaktionen |


### Nächste sinnvolle Lücken (Nutzen / Aufwand)

1. **F6 · Globale Suche über alle Chats und Dienste (Nutzen: hoch · Aufwand: L)** – Bisher wird nur pro ausgewähltem Chat bzw. im lokalen Archiv gesucht; eine dienstübergreifende Suche mit Quellenanzeige fehlt.
2. **F10 · Lokale Entwürfe pro Chat (Nutzen: hoch · Aufwand: S)** – Ungesendete Eingaben im externen Composer pro `module + chat_id` lokal im Browser/Store behalten, damit beim Chatwechsel nichts verloren geht.
3. **F11 · Chatfilter nach ungelesen, Gruppen und Favoriten (Nutzen: hoch · Aufwand: M)** – Vorhandene Ungelesen-Zähler, Chat-Arten und Pin-/Stumm-Metadaten in der Liste filterbar machen.
4. **F8 · Emoji-Auswahl im externen Composer (Nutzen: mittel · Aufwand: S)** – Kompaktes Emoji-Menü direkt am Eingabefeld für Touch-Displays/Tablets.
5. **F7 / F12 · Chat-Info (Mitglieder/Gruppendetails) & persönliche Stern-Markierung (Nutzen: mittel · Aufwand: M)** – Ergänzung zur bestehenden Mediengalerie.


[ca-manifest]: ../custom_components/chatassistant/manifest.json#L28-L34
[ca-base]: ../custom_components/chatassistant/messenger/base.py#L71
[ca-ws]: ../custom_components/chatassistant/websocket_messenger.py#L588
[ca-ws-react]: ../custom_components/chatassistant/websocket_messenger.py#L293
[ca-ws-edit]: ../custom_components/chatassistant/websocket_messenger.py#L329
[ca-ws-delete]: ../custom_components/chatassistant/websocket_messenger.py#L371
[ca-ws-forward]: ../custom_components/chatassistant/websocket_messenger.py#L459
[ca-ws-typing]: ../custom_components/chatassistant/websocket_messenger.py#L728
[ca-wa]: ../custom_components/chatassistant/messenger/whatsapp_waha.py
[ca-discord]: ../custom_components/chatassistant/messenger/discord.py
[ca-signal]: ../custom_components/chatassistant/messenger/signal_cli.py
[ca-telegram]: ../custom_components/chatassistant/messenger/telegram_user.py
[ca-matrix]: ../custom_components/chatassistant/messenger/matrix.py
[ca-gallery]: ../custom_components/chatassistant/cards/chatassistant-card.js#L20516
[ca-composer]: ../custom_components/chatassistant/cards/chatassistant-card.js#L20112
[ca-chat-list]: ../custom_components/chatassistant/cards/chatassistant-card.js#L19327
[ca-preview]: ../custom_components/chatassistant/cards/chatassistant-card.js#L22294
[ca-calls]: ../custom_components/chatassistant/websocket.py#L910
[ca-screen]: ../custom_components/chatassistant/cards/chatassistant-card.js#L2856
[ca-xplora-ws]: ../custom_components/chatassistant/websocket_xplora.py
[ca-xplora-card]: ../custom_components/chatassistant/cards/xplora-chat.js
[ca-waha-run]: ../addon/waha/run.sh#L14
[ca-waha-build]: ../addon/waha/build.yaml
[ca-signal-build]: ../addon/signal/build.yaml
[ca-signal-run]: ../addon/signal/run.sh
[r5-backlog]: ../BACKLOG_de.md#-marktreife--messenger-parität-plan-06122026
[r5-plan]: PLAN_marktreife_messenger.md#7-ab-januar-2027-epics-je-schritt-eine-version-stabil-mit-dem-nächsten-zug
[r5-adapters]: ../custom_components/chatassistant/messenger/
[r5-hub]: ../custom_components/chatassistant/messenger/__init__.py
[r5-ws]: ../custom_components/chatassistant/websocket_messenger.py
[r5-card]: ../custom_components/chatassistant/cards/chatassistant-card.js
[r5-archive]: ../custom_components/chatassistant/archive.py
[r5-media]: ../custom_components/chatassistant/messenger/media.py
[r5-mutes]: ../custom_components/chatassistant/mute_store.py
[r5-markers]: ../custom_components/chatassistant/messenger/read_markers.py
[r5-privacy]: ../custom_components/chatassistant/privacy.py
[r5-phonebook]: ../custom_components/chatassistant/phonebook.py
[r5-tg-pin]: https://core.telegram.org/method/messages.toggleDialogPin
[r5-tg-mute]: https://core.telegram.org/method/account.updateNotifySettings

[wa-reactions]: https://about.fb.com/news/2025/01/introducing-fun-new-ways-to-chat-on-whatsapp/
[wa-presence]: https://faq.whatsapp.com/419827870318306/?cms_platform=android&locale=en_US
[wa-privacy]: https://about.fb.com/news/2022/08/new-privacy-features-on-whatsapp/
[wa-edit]: https://about.fb.com/news/2023/05/edit-whatsapp-messages/
[wa-delete]: https://faq.whatsapp.com/1370476507114859/?cms_platform=web
[wa-forward]: https://faq.whatsapp.com/887468535575482/?cms_platform=web
[wa-interop]: https://about.fb.com/news/2026/12/messaging-interoperability-whatsapp-brings-group-messaging-to-third-party-chats-in-europe/
[wa-search]: https://faq.whatsapp.com/1131773267485499/?cms_platform=web
[wa-group-edit]: https://faq.whatsapp.com/493270532852273/?cms_platform=web
[wa-gif]: https://faq.whatsapp.com/674208810641277/?cms_platform=android
[wa-mention]: https://faq.whatsapp.com/521835819370205/?cms_platform=web
[wa-group-updates]: https://about.fb.com/news/2026/08/were-upgrading-your-whatsapp-group-chats/
[wa-drafts]: https://x.com/WhatsApp/status/1857106471596781697
[wa-filters]: https://about.fb.com/news/2024/04/whatsapp-chat-filters/
[wa-favorites]: https://blog.whatsapp.com/choose-your-favorites-on-whatsapp
[wa-lists]: https://blog.whatsapp.com/focus-on-what-matters-with-custom-lists/
[wa-star]: https://faq.whatsapp.com/1221996151866148/?cms_platform=web
[wa-links]: https://faq.whatsapp.com/445453537819972/?cms_platform=iphone
[wa-location]: https://faq.whatsapp.com/6780014865351544
[wa-contact]: https://faq.whatsapp.com/453914586839706/?cms_platform=iphone
[wa-polls]: https://blog.whatsapp.com/new-updates-to-polls-and-sharing-with-captions-on-whatsapp
[wa-animated]: https://about.fb.com/news/2020/07/animated-stickers-qr-codes-more/
[wa-group]: https://faq.whatsapp.com/3242937609289432/?cms_platform=web
[wa-expiry]: https://about.fb.com/news/2021/12/whatsapp-default-disappearing-messages-multiple-durations/
[wa-view-once]: https://faq.whatsapp.com/1077018839582332
[wa-status]: https://about.fb.com/news/2023/02/new-whatsapp-status-features/
[wa-channels]: https://about.fb.com/news/2023/09/whatsapp-channels-heres-everything-you-need-to-know/
[wa-member-tags]: https://about.fb.com/news/2026/01/whatsapp-group-chats-member-tags-text-stickers-event-reminders/
[wa-events]: https://about.fb.com/news/2026/11/whatsapp-events-brings-people-together-beyond-the-group-chat/
[wa-web-calls]: https://about.fb.com/news/2026/07/whatsapp-web-calling-new-features/
[wa-guest-calls]: https://about.fb.com/news/2026/10/introducing-whatsapp-guest-calling/

[waha-engine]: https://waha.devlike.pro/docs/how-to/engines/
[waha-messages]: https://waha.devlike.pro/docs/how-to/engines/#-messages
[waha-presence]: https://waha.devlike.pro/docs/how-to/engines/#-presence
[waha-chats]: https://waha.devlike.pro/docs/how-to/chats/
[waha-delete]: https://waha.devlike.pro/docs/how-to/chats/#delete-message
[waha-send]: https://waha.devlike.pro/docs/how-to/send-messages/
[waha-changelog]: https://waha.devlike.pro/docs/overview/changelog/
[waha-groups]: https://waha.devlike.pro/docs/how-to/engines/#-groups
[waha-groups-api]: https://waha.devlike.pro/docs/how-to/groups/
[waha-labels]: https://waha.devlike.pro/blog/waha-2026-10/
[waha-202503]: https://waha.devlike.pro/blog/waha-2025-3/
[waha-polls-engine]: https://waha.devlike.pro/docs/how-to/engines/#-polls
[waha-polls]: https://waha.devlike.pro/docs/how-to/polls/
[waha-status]: https://waha.devlike.pro/docs/how-to/status/
[waha-channels]: https://waha.devlike.pro/docs/how-to/engines/#-channels
[waha-channels-api]: https://waha.devlike.pro/docs/how-to/channels/
[waha-event-engine]: https://waha.devlike.pro/docs/how-to/engines/#-event-message
[waha-call-engine]: https://waha.devlike.pro/docs/how-to/engines/#-calls
[waha-calls]: https://waha.devlike.pro/docs/how-to/calls/
[waha-sessions]: https://waha.devlike.pro/docs/how-to/sessions/
[waha-storage]: https://waha.devlike.pro/docs/how-to/storages/
[waha-seen]: https://waha.devlike.pro/docs/how-to/send-messages/#send-seen
[waha-voice]: https://waha.devlike.pro/docs/how-to/send-messages/#send-voice
[waha-antiban]: https://waha.devlike.pro/docs/how-to/security/
[waha-release]: https://github.com/devlikeapro/waha/releases/tag/2026.11.1
[waha-forward-route]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/api/chatting.controller.ts#L236
[waha-revoke-webjs]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/webjs/session.webjs.core.ts#L1005
[waha-revoke-noweb]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/noweb/session.noweb.core.ts#L1165
[waha-revoke-gows]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/gows/session.gows.core.ts#L1305
[waha-forward-webjs]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/webjs/session.webjs.core.ts#L1243
[waha-forward-noweb]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/noweb/session.noweb.core.ts#L1605
[waha-forward-gows]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/gows/session.gows.core.ts#L1429-L1467
[waha-gif-noweb]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/noweb/session.noweb.core.ts#L1377
[waha-gif-gows]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/gows/session.gows.core.ts#L1570
[waha-group-noweb]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/noweb/session.noweb.core.ts#L2233
[waha-group-gows]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/gows/session.gows.core.ts#L2034
[waha-status-webjs]: https://github.com/devlikeapro/waha/blob/2026.11.1/src/core/engines/webjs/session.webjs.core.ts#L2370

[tg-pin]: https://pypi.org/project/Telethon/1.46.0/
[tg-wheel]: https://files.pythonhosted.org/packages/82/33/30d84b58c52231ae6b3e6b918cee4a8a040338eef814e4e57217e849f18a/telethon-1.46.0-py3-none-any.whl
[tg-client]: https://docs.telethon.dev/en/stable/quick-references/client-reference.html
[tg-reactions]: https://core.telegram.org/api/reactions
[tg-status]: https://core.telegram.org/method/account.updateStatus
[tg-edit]: https://core.telegram.org/method/messages.editMessage
[tg-delete]: https://core.telegram.org/method/messages.deleteMessages
[tg-channel-delete]: https://core.telegram.org/method/channels.deleteMessages
[tg-forward]: https://core.telegram.org/method/messages.forwardMessages
[tg-search]: https://core.telegram.org/method/messages.searchGlobal
[tg-groups]: https://core.telegram.org/api/channel
[tg-entities]: https://core.telegram.org/api/entities
[tg-drafts]: https://core.telegram.org/api/drafts
[tg-filters]: https://core.telegram.org/method/messages.getDialogFilters
[tg-saved]: https://core.telegram.org/api/saved-messages
[tg-preview]: https://core.telegram.org/method/messages.getWebPagePreview
[tg-location]: https://core.telegram.org/constructor/inputMediaGeoPoint
[tg-live]: https://core.telegram.org/api/live-location
[tg-contact]: https://core.telegram.org/constructor/inputMediaContact
[tg-polls]: https://core.telegram.org/api/poll
[tg-stickers]: https://core.telegram.org/api/stickers
[tg-gifs]: https://core.telegram.org/api/gifs
[tg-ttl]: https://core.telegram.org/method/messages.setHistoryTTL
[tg-views]: https://core.telegram.org/api/views
[tg-stories]: https://core.telegram.org/api/stories
[tg-ranks]: https://core.telegram.org/api/rank
[tg-calls]: https://core.telegram.org/api/end-to-end/video-calls
[tg-group-calls]: https://core.telegram.org/api/group-calls

[sig-api]: https://github.com/bbernhard/signal-cli-rest-api/blob/0.102/src/api/api.go
[sig-client]: https://github.com/bbernhard/signal-cli-rest-api/blob/0.102/src/client/client.go

[dc-message]: https://docs.discord.com/developers/resources/message
[dc-channels]: https://docs.discord.com/developers/resources/channel
[dc-events]: https://docs.discord.com/developers/events/gateway-events
[dc-gateway]: https://docs.discord.com/developers/events/gateway#gateway-intents
[dc-guild]: https://docs.discord.com/developers/resources/guild
[dc-polls]: https://docs.discord.com/developers/resources/poll
[dc-stickers]: https://docs.discord.com/developers/resources/sticker
[dc-scheduled]: https://docs.discord.com/developers/resources/guild-scheduled-event
[dc-voice]: https://docs.discord.com/developers/topics/voice-connections

[mx-spec]: https://spec.matrix.org/latest/client-server-api/
[mx-reactions]: https://spec.matrix.org/latest/client-server-api/#event-annotations-and-reactions
[mx-typing]: https://spec.matrix.org/latest/client-server-api/#typing-notifications
[mx-presence]: https://spec.matrix.org/latest/client-server-api/#presence
[mx-edits]: https://spec.matrix.org/latest/client-server-api/#event-replacements
[mx-redaction]: https://spec.matrix.org/latest/client-server-api/#redactions
[mx-element]: https://docs.element.io/latest/element-support/quick-start-guide/the-middle-panel/
[mx-search]: https://spec.matrix.org/latest/client-server-api/#server-side-search
[mx-members]: https://spec.matrix.org/latest/client-server-api/#room-membership
[mx-profile]: https://spec.matrix.org/latest/client-server-api/#profiles
[mx-mentions]: https://spec.matrix.org/latest/client-server-api/#user-and-room-mentions
[mx-tags]: https://spec.matrix.org/latest/client-server-api/#room-tagging
[mx-spaces]: https://spec.matrix.org/latest/client-server-api/#spaces
[mx-pins]: https://spec.matrix.org/latest/client-server-api/#mroompinned_events
[mx-preview]: https://spec.matrix.org/latest/client-server-api/#get_matrixclientv1mediapreview_url
[mx-location]: https://spec.matrix.org/latest/client-server-api/#mlocation
[mx-polls]: https://github.com/matrix-org/matrix-spec-proposals/blob/main/proposals/3381-polls.md
[mx-element-create]: https://github.com/element-hq/element-web/blob/v1.12.36/apps/web/src/components/views/elements/PollCreateDialog.tsx#L170
[mx-element-vote]: https://github.com/element-hq/element-web/blob/v1.12.36/apps/web/src/components/views/messages/MPollBody.tsx#L243
[mx-stickers]: https://spec.matrix.org/latest/client-server-api/#sticker-messages
[mx-power]: https://spec.matrix.org/latest/client-server-api/#mroompower_levels
[mx-voip]: https://spec.matrix.org/latest/client-server-api/#voice-over-ip
[mx-rtc]: https://github.com/matrix-org/matrix-spec-proposals/blob/main/proposals/4143-matrix-rtc.md

---

## F20 Backend-Vertrag (Selbstlöschende Nachrichten & Einmalansicht)

- **Capabilities:** `disappearing` (Chat-Timer setzen/lesen) und `view_once` (Medien mit `view_once` senden).
- **WAHA (`whatsapp`):** Keine der beiden Capabilities. Eine Einmalansicht wird vor dem Senden abgelehnt, weil WAHA das Feld ignoriert und ein dauerhaftes Foto senden würde.
- **Telegram (`telegram`):** Beide. Die Ablaufzeit kommt aus der vollständigen Chat-Information, `view_once` nur in Direktchats für Foto, Video und Sprachnachricht.
- **Signal (`signal`):** `disappearing` ab Gateway 0.90, `view_once` ab 0.94 (Foto, Video). Ausschalten (0) bietet das Modul nicht an, weil das Gateway den Wert im JSON-RPC-Modus verwirft. Gesendete Einmalfotos werden lokal nicht gespeichert.
- **WebSocket:** `chat_info` liefert `chat_timer` und `chat_timer_options`, `chat_timer_set` nimmt nur diese Werte an.
- **Matrix (`matrix`) & Discord (`discord`):** Nicht unterstützt (keine Capabilities, lokalisierte Fehler bei Aufruf).
- **Datenschutz im Archiv (`archive.py`):** `view_once`-Nachrichten werden nicht archiviert; Nachrichten mit `ephemeral.expires_at` werden bei Ablauf sofort aus `messages` entfernt.

## F21/F23 Vertrag (Status und Anrufe)

- **Capabilities:** `status` (ansehen, eigene löschen), `status_text`, `status_photo`.
- **Status:** `status_list`, `status_send`, `status_delete`; Fotos über den Upload mit `status=1` (Chat-ID in der URL wird ignoriert). Medien laufen über die normale Medien-URL mit der Chat-ID `status@broadcast` (WhatsApp) oder `story:<peer>` (Telegram). Es wird keine Lesebestätigung gesendet und nichts archiviert.
- **Anrufe:** `emit_call`/`end_call` im Hub senden `type: call` an die Karte und `chatassistant_messenger_call` an Home Assistant. Ein Anruf endet spätestens nach 60 Sekunden oder mit der Verbindung. `can_reject` gibt es für WhatsApp und Telegram.
