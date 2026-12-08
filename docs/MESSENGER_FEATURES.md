# Messenger-Recherche und Gap-Matrix

Recherche für Dezember 2026 · Quellenabruf am **08.12.2026** (Datum der
Arbeitsumgebung, gilt für alle verlinkten Quellen) · Codebasis
ChatAssistant [v2.63.4][ca-manifest], Commit `6b077b5`.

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
| F1 | Reaktionen | Emoji-Reaktionen, auch per Doppeltipp. [Meta][wa-reactions] | Keine gemeinsame externe Aktion und kein eigenes Reaktionsereignis. [Modulvertrag][ca-base], [WebSocket][ca-ws] | hoch · M · mittel · P1 |
| F2 | Tippen / Präsenz | Tippanzeige im aktiven Chat, Sichtbarkeit von „online“/„zuletzt online“ einstellbar. [WhatsApp-Hilfe][wa-presence], [Meta][wa-privacy] | Versand und Empfang von Tipp-/Präsenzsignalen fehlen in der gemeinsamen Schnittstelle. [Modulvertrag][ca-base], [WebSocket][ca-ws] | hoch · M · hoch: Aktivitätsdaten · P2 |
| F3 | Bearbeiten | Eigene gesendete Nachrichten binnen 15 Minuten bearbeiten. [Meta][wa-edit] | Keine Bearbeitungsaktion im externen Chat. [WebSocket][ca-ws] | hoch · M · mittel · P1 |
| F4 | Für alle löschen | Zwei Tage für eigene Nachrichten und für Admins auch für fremde Gruppennachrichten. Bereits gespeicherte Medien können erhalten bleiben. [WhatsApp-Hilfe][wa-delete] | Keine externe Löschaktion für alle. [WebSocket][ca-ws] | hoch · M · mittel · P1 |
| F5 | Weiterleiten | Zwischen WhatsApp-Chats, fremde Nachrichten mit Weiterleitungskennzeichnung. Meta meldet am 04.12. zusätzlich den optionalen EU-Rollout für Drittanbieter-Gruppenchats mit zunächst einem Partner. [WhatsApp-Hilfe][wa-forward], [Meta][wa-interop] | Keine externe Weiterleitungsaktion. Das Versenden einer Kopie an ein anderes Netz würde den bestehenden Sendepfad nutzen. [Modulvertrag][ca-base], [WebSocket][ca-ws] | hoch · L · hoch: neuer Empfänger · P1 |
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
| F16 | Umfragen | Erstellen, abstimmen, Einzel-/Mehrfachwahl. Für Gruppen kamen Frist, verborgene Wählernamen und Bearbeiten der Frage binnen 15 Minuten hinzu. [WhatsApp-Blog][wa-polls], [Meta][wa-group-updates] | Kein gemeinsamer Umfragetyp für Erstellen, Abstimmen oder Ergebnisse. [Modulvertrag][ca-base], [WebSocket][ca-ws] | mittel · L · mittel · P3 |
| F17 | Sticker/GIF | GIF-Suche und Versand, statische und animierte Sticker sowie selbst erstellte Text-Sticker. [WhatsApp-Hilfe][wa-gif], [Meta animierte Sticker][wa-animated], [Text-Sticker][wa-member-tags] | Die Karte rendert Sticker-Medien als Bilder, sofern das Modul sie als Medium liefert. Telegram kann z. B. Bildsticker laden, Discord verwendet bei Stickern den Namen als Text. [Karte][ca-preview], [Telegram][ca-telegram], [Discord][ca-discord] | mittel · M · mittel · P3 |
| F18 | Gruppenverwaltung | Erstellen und einladen, Gruppeninfo und Mitgliederrechte verwalten. [WhatsApp-Hilfe Einladen][wa-group], [Einstellungen][wa-group-edit] | Gruppen erscheinen in der Chatliste. Eine gemeinsame Gruppenverwaltung fehlt. [Modulvertrag][ca-base], [WhatsApp][ca-wa], [Signal][ca-signal] | mittel · L · hoch: Mitgliedschaft · P3 |
| F19 | Mehrfachauswahl | In WhatsApp Web lassen sich mehrere Nachrichten zum Weiterleiten auswählen. Im Bereich „Medien, Links und Dokumente“ lassen sich mehrere Medien zum Löschen auswählen. [WhatsApp-Hilfe Weiterleiten][wa-forward], [Löschen][wa-delete] | Keine Mehrfachauswahl im externen Nachrichtenmenü. Die dafür relevanten externen Aktionen stehen unter F4 und F5. [Karte][ca-composer], [WebSocket][ca-ws] | mittel · M · mittel · P3 |
| F20 | Selbstlöschend / einmal ansehen | Nachrichtentimer (24 Stunden, 7 oder 90 Tage) und Einmalansicht für Fotos, Videos und Sprachnachrichten. [Meta][wa-expiry], [WhatsApp-Hilfe][wa-view-once] | Signal markiert eingehende Einmalansicht ohne Anhang und entfernt abgelaufene Einträge aus dem sichtbaren lokalen Verlauf. Eine gemeinsame Steuerung und Löschgarantie für archivierte Kopien sind nicht belegt. [Signal][ca-signal], [Modulvertrag][ca-base], [Archivpfad][ca-ws] | niedrig · L · hoch · P4 |
| F21 | Status/Stories/Kanäle | Status mit Zielgruppenauswahl, Reaktionen und 24 Stunden Laufzeit. Kanäle können separat abonniert werden. [Meta Status][wa-status], [Kanäle][wa-channels] | Kanal-/Raumtypen sind teilweise dargestellt. Eigene Statusansicht und Kanalverwaltung fehlen im gemeinsamen API. [Telegram][ca-telegram], [Discord][ca-discord], [Modulvertrag][ca-base] | niedrig · L · hoch · P4 |
| F22 | Mitglied-Tags/Ereignisse | Eigene Tags je Gruppe, Terminerinnerungen und seit dem im November angekündigten Rollout eine Terminübersicht sowie Einladungen mit Zusage auch für Gäste ohne Konto. [Meta Gruppenfunktionen][wa-member-tags], [Events][wa-events] | Keine gemeinsame Aktion für Gruppen-Tags oder externe Termine. [Modulvertrag][ca-base], [WebSocket][ca-ws] | niedrig · M · mittel · P4 |
| F23 | Messenger-Anrufe | Audio und Video für Einzel- und Gruppenanrufe auch in WhatsApp Web. Teilnahme per Gastlink im Desktop-Browser nach Freigabe. [Meta Web-Anrufe][wa-web-calls], [Gastanrufe][wa-guest-calls] | Anrufsignalisierung im internen ChatAssistant-WebSocket. Externe Module bieten keine Anrufaktionen. [Interne Anrufe][ca-calls], [Modulvertrag][ca-base] | niedrig · L · hoch · P4 |

## R2 · WAHA nach Engine

Die Repository-App setzt `WHATSAPP_DEFAULT_ENGINE=GOWS` und verwendet die
GOWS-Tags `gows` und `gows-arm` ohne Versionspin. WEBJS nutzt Chromium, NOWEB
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
| F20 | Ablaufende Nachrichten / Einmalansicht | Versand in Chats mit Nachrichtentimer laut Changelog | wie WEBJS | wie WEBJS | [Changelog 2025.3.1][waha-changelog]. Steuerung der Timer, Einmalansicht und archivübergreifende Löschung nicht belegt. |
| F21 | Status senden, lesen und löschen | Text/Bild/Audio/Video; Zielgruppe aus den App-Einstellungen. Löschen im Release-Code und Changelog belegt, Matrix ohne Eintrag | gleiche Formate, gezielte Kontaktliste mit Store und Löschendpunkt | gleiche Formate, gezielte Kontaktliste und Löschendpunkt | [Status-Doku][waha-status] beschreibt Abruf in `status@broadcast` und Empfang per `message`/`message.any`. [Code WEBJS][waha-status-webjs], [Changelog 2026.11.1][waha-changelog] auch zu eingehendem Gruppenstatus mit `isGroupStatus`. |
| F21 | Kanäle | Listen, Vorschau und Nachrichten abrufen; Folgen nicht belegt | Listen und Vorschau; Erstellen und Löschen; Verlauf und Folgen nicht belegt | Listen und Vorschau, Erstellen, Folgen und Stummschalten; Nachrichtenabruf mit verlinktem Issue | [Engine-Matrix Kanäle][waha-channels], [Kanal-API][waha-channels-api]. Versand von Kanalumfragen nicht belegt. |
| F22 | Mitglied-Tags / Termine | Tags lesen/eigenen Tag setzen und Tag-Ereignis; Termin-API nicht belegt | wie WEBJS | dieselben Tags, zusätzlich Termine senden und Antworten empfangen | [Gruppen][waha-groups], [Changelog 2026.10.1][waha-changelog], [Event Message][waha-event-engine]. Einladungen an Gäste und Terminübersicht nicht belegt. |
| F23 | Anrufsignale | Eingang und Ablehnen, Ablehnungsereignis beim Ablehnen per API | Eingang, Annahme- und Ablehnungsereignis sowie Ablehnen | wie NOWEB | [Engine-Matrix Anrufe][waha-call-engine], [Calls API][waha-calls]. Annehmen oder Starten mit Audio/Video nicht belegt. |

Für F8 und F10 liegt die Emoji-Auswahl beziehungsweise das Speichern von
Entwürfen auf der Oberfläche. Eine WAHA-Operation zum Synchronisieren von
Entwürfen ist in der [Engine-Übersicht][waha-engine] nicht belegt.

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


[ca-manifest]: ../custom_components/chatassistant/manifest.json#L30-L33
[ca-base]: ../custom_components/chatassistant/messenger/base.py#L69
[ca-ws]: ../custom_components/chatassistant/websocket_messenger.py#L616
[ca-wa]: ../custom_components/chatassistant/messenger/whatsapp_waha.py
[ca-discord]: ../custom_components/chatassistant/messenger/discord.py
[ca-signal]: ../custom_components/chatassistant/messenger/signal_cli.py
[ca-telegram]: ../custom_components/chatassistant/messenger/telegram_user.py
[ca-matrix]: ../custom_components/chatassistant/messenger/matrix.py
[ca-gallery]: ../custom_components/chatassistant/cards/chatassistant-card.js#L18334
[ca-composer]: ../custom_components/chatassistant/cards/chatassistant-card.js#L19237
[ca-chat-list]: ../custom_components/chatassistant/cards/chatassistant-card.js#L19406
[ca-preview]: ../custom_components/chatassistant/cards/chatassistant-card.js#L19628
[ca-calls]: ../custom_components/chatassistant/websocket.py#L688
[ca-waha-run]: ../addon/waha/run.sh#L14
[ca-waha-build]: ../addon/waha/build.yaml
[ca-signal-build]: ../addon/signal/build.yaml
[ca-signal-run]: ../addon/signal/run.sh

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
