# Messenger-Recherche und Gap-Matrix

Stand: 07.12.2026 · Codebasis: ChatAssistant v2.63.1, Commit `1a1a86d`

Diese Bestandsaufnahme ist **vorläufig**, keine Zusage für vollständige
Messenger-Parität. Untersucht wurden Code und öffentlich zugängliche
Herstellerdokumentation, nicht die tatsächlichen Konten oder Nachrichten.
Die jeweils installierten Gateway-Versionen und kostenpflichtige Funktionen
wurden nicht live getestet. Eine aktuelle Hersteller-API garantiert keine
Unterstützung in unserer installierten Version.

## Einordnung

- **CA**: aktueller Stand von ChatAssistant laut Code.
- **Dok.**: externe API dokumentiert; nicht gleichbedeutend mit implementiert,
  für alle Konten verfügbar oder Ende-zu-Ende getestet.
- **?**: nicht hinreichend geprüft; bedeutet nicht „unmöglich“.
- Aufwand S/M/L ist eine grobe relative Schätzung, kein Zeitplan. Datenschutz:
  niedrig = kein zusätzliches Teilen erforderlich; mittel/hoch = neue Daten,
  zusätzlicher Empfänger oder Speicherung möglich.

Die alte Matrix in [PLAN_marktreife_messenger.md](PLAN_marktreife_messenger.md)
wurde durch einen Verweis auf diese Bestandsaufnahme ersetzt. Insbesondere sind
„alle Gateways können es“ und
messengerübergreifendes Weiterleiten als fertiges Produkt nicht belegt.

## WAHA: Engine-Vergleich

Die mitgelieferte App setzt `WHATSAPP_DEFAULT_ENGINE=GOWS` in
[`addon/waha/run.sh`](../addon/waha/run.sh); die Images stehen in
[`addon/waha/build.yaml`](../addon/waha/build.yaml). Das ist der Stand des
Repositories, nicht der Nachweis für die tatsächlich laufende Instanz.
GOWS- und NOWEB-Images kommunizieren laut WAHA ohne Browser, WEBJS nutzt
Chromium; WAHA bietet zusätzlich WPP. Der Image-Tag ist nicht versionsgebunden.
In der Supervisor-Inventarliste vom 07.12.2026 war keine WAHA-App installiert;
das schließt eine externe Installation nicht aus.

| Fähigkeit laut WAHA-Dokumentation | WEBJS | NOWEB | GOWS |
|---|---|---|---|
| Nachrichten, Bearbeiten, Löschen, Reaktionen | dokumentiert | dokumentiert | dokumentiert |
| Chatverlauf abrufen | dokumentiert | Store erforderlich | dokumentiert |
| Native Weiterleitung `forwardMessage` | dokumentiert, Einschränkung laut WAHA-Issue | dokumentiert | in Tabelle nicht aufgeführt |
| Nachrichten markieren `star` | dokumentiert | dokumentiert | in Tabelle nicht aufgeführt |
| Umfragen senden / abstimmen | ja / ja | ja / nicht aufgeführt | ja / ja |
| Präsenz und Tipp-Status | dokumentiert, Freigaben beachten | dokumentiert | dokumentiert |

Quellen: [Engine-Matrix](https://waha.devlike.pro/docs/how-to/engines/),
[Umfragen](https://waha.devlike.pro/docs/how-to/polls/),
[Präsenz](https://waha.devlike.pro/docs/how-to/presence/).
WAHA warnt, dass Payloads und Antworten zwischen Engines abweichen und beim
Wechsel getestet werden müssen; Sessionspeicher kann ebenfalls betroffen sein.
**Empfehlung:** GOWS zunächst beibehalten, nicht allein für eine Funktion
wechseln. Exakte WAHA-Version, Tarif, ARM-Image und reale Endpunkte in einem
isolierten Test prüfen; native Weiterleitung in GOWS nicht versprechen.

## WhatsApp: belegte Entwicklungen 2024–2026

Dies ist eine Auswahl relevanter Funktionen, kein vollständiger Katalog und
kein Nachweis ihrer Gateway-Verfügbarkeit:

| Jahr | Herstellerfunktion | Einordnung für ChatAssistant |
|---|---|---|
| 2024 | [Chatfilter: alle, ungelesen, Gruppen](https://about.fb.com/news/2024/04/whatsapp-chat-filters/) | F11: Oberfläche auf vorhandenen Chat-Metadaten möglich; Herkunft und Verlässlichkeit pro Modul prüfen. |
| 2025 | [Schnellreaktionen und Sticker](https://about.fb.com/news/2025/01/introducing-fun-new-ways-to-chat-on-whatsapp/) | F1/F17: WAHA-Endpunkte dokumentiert; nicht in die externe Messenger-Oberfläche integriert. |
| 2026 | [Member-Tags, Text-Sticker, Termin-Erinnerungen](https://about.fb.com/news/2026/01/whatsapp-group-chats-member-tags-text-stickers-event-reminders/) | F17/F22; WAHA dokumentiert Tag-Endpunkte, nicht automatisch alle Ereignis- und Stickerfunktionen. |
| 2026 | [Umfragen mit Ablaufzeit, verborgenen Namen und Bearbeitung; @all](https://about.fb.com/news/2026/08/were-upgrading-your-whatsapp-group-chats/) | F9/F16: WAHA dokumentiert einfache Umfragen, nicht damit automatisch diese Optionen. |
| 2026 | [WhatsApp-Web-Anrufe, einschließlich Gruppen und Video](https://about.fb.com/news/2026/07/whatsapp-web-calling-new-features/) | F23: Herstellerfunktion ist vorhanden; eine geeignete WAHA-/ChatAssistant-Anbindung ist nicht nachgewiesen. |

[WhatsApp-Sitemap](https://blog.whatsapp.com/sitemap.xml) enthält weitere
Beiträge; `lastmod` ist kein verlässliches Veröffentlichungsdatum. Die
Hilfe und weitere relevante Beiträge sind noch nicht vollständig ausgewertet.

## Tatsächliche Integrationsgrenzen

- Die gemeinsame Schnittstelle in
  [`messenger/base.py`](../custom_components/chatassistant/messenger/base.py)
  kennt u. a. Text, Medien, Suche und Lesestatus, aber keine gemeinsamen
  Operationen für Reaktionen, Bearbeiten oder Löschen. Fähigkeiten werden
  derzeit nicht je Funktion angeboten.
- WhatsApp verarbeitet in
  [`whatsapp_waha.py`](../custom_components/chatassistant/messenger/whatsapp_waha.py)
  unter anderem `message.any` und `message.ack`; Ereignisse für Reaktionen und
  Änderungen werden dort nicht als solche verarbeitet. Die Suche scannt bis
  zu 1000 jüngere Nachrichten.
- Telegram verwendet Telethon `1.46.0` und sucht serverseitig im jeweiligen
  Chat. [Telethon](https://docs.telethon.dev/en/stable/quick-references/client-reference.html)
  dokumentiert Bearbeiten, Löschen und Weiterleiten; [Telegram](https://core.telegram.org/api/reactions)
  dokumentiert Reaktionen. Verfügbarkeit im konkret gepinnten Telethon und die
  nötigen Rechte vor Implementierung testen.
- Signal führt einen lokalen Verlauf und ignoriert in
  [`signal_cli.py`](../custom_components/chatassistant/messenger/signal_cli.py)
  bisher u. a. Reaktionen und Gruppenereignisse. [signal-cli](https://github.com/AsamK/signal-cli)
  ist inoffiziell; die Möglichkeiten seiner JSON-RPC-Schnittstelle dürfen nicht
  ungeprüft mit denen der verwendeten REST-Version gleichgesetzt werden.
  Die Repository-App verwendet das Image `0.102`; die separat installierte
  lokale App meldete am 07.12.2026 über `/v1/about` ebenfalls REST-Version
  `0.102` und Modus `json-rpc`. Damit sind einzelne Aktionen noch nicht
  end-to-end geprüft.
  Der [0.102-Quellcode](https://github.com/bbernhard/signal-cli-rest-api/blob/0.102/src/api/api.go)
  beschreibt REST-Endpunkte für Reaktionen, Typing, Remote-Löschen, Gruppen
  sowie Umfragen erstellen/abstimmen; `EditTimestamp` ist im Sendemodell
  enthalten. Laufzeitverhalten und Berechtigungen sind offen.
- Discord ist ein **Bot**, kein persönlicher Discord-Client; der Code sieht
  Kanäle eingeladener Server und DMs an den Bot. Suche scannt jüngere
  Nachrichten. Discord beschränkt Nachrichteninhalte durch Berechtigungen und
  gegebenenfalls den privilegierten
  [`MESSAGE_CONTENT`-Intent](https://docs.discord.com/developers/resources/message).
- Matrix nutzt die Client-Server-API. Verschlüsselte Räume sind im aktuellen
  Modul nicht lesbar und gegen versehentlichen unverschlüsselten Versand
  gesperrt: siehe [`matrix.py`](../custom_components/chatassistant/messenger/matrix.py).
  API-Support bedeutet deshalb nicht E2EE-Support in ChatAssistant.
- Die Reaktionen, Bearbeiten und Weiterleiten im **internen ChatAssistant-Chat**
  sind nicht gleichbedeutend mit denselben Funktionen in den externen
  Messenger-Modulen; die gemeinsamen Schnittstellen sind getrennt.

## Priorisierte F1–F23-Gap-Matrix

Die Spalte „Machbarkeit“ nennt belegte Anhaltspunkte, nicht pauschale
Unterstützung aller Gateways. Jede Zeile braucht Tests für die konkret
unterstützten Richtungen, Rollen und Versionen.

| Nr. | Funktion | CA / Machbarkeit | Nutzen · Aufwand · Datenschutz · Prio |
|---|---|---|---|
| F1 | Reaktionen | Kein gemeinsames API; WAHA-Events/API und Telegram-API dokumentiert; Signal/Discord/Matrix einzeln prüfen | hoch · M · mittel · P1 |
| F2 | Tippen / Präsenz | WAHA dokumentiert, Sichtbarkeit abhängig von Freigaben; bei anderen prüfen | hoch · M · hoch: Aktivitätsdaten · P2 |
| F3 | Bearbeiten | WAHA und Telethon dokumentieren API; Bearbeitungsrechte und Updates prüfen | hoch · M · mittel · P1 |
| F4 | Für alle löschen | WAHA/Telethon dokumentieren Löschoperationen; Semantik, Zeitfenster und Empfängerwirkung prüfen | hoch · M · mittel · P1 |
| F5 | Weiterleiten | Telethon nativ; WAHA GOWS nicht in Matrix; netzübergreifend wäre neues Senden, nicht native Weiterleitung | hoch · L · hoch: neuer Empfänger · P1 |
| F6 | Globale Suche | Einzelsuche vorhanden; WAHA/Discord begrenzter Scan, Signal lokal, Telegram serverseitig, Matrix Server/Fallback | hoch · L · hoch: Index und Abfragen · P1 |
| F7 | Chat-Info | Galerie teilweise vorhanden; Mitglieder/Profil pro Gateway prüfen | mittel · M · mittel · P2 |
| F8 | Emoji-Auswahl | Oberfläche, kein Gateway-Feature | mittel · S · niedrig · P2 |
| F9 | Erwähnungen | Plattform- und Gruppensyntax sowie Berechtigungen prüfen; Discord-Nachrichtenmodell dokumentiert Mentions | mittel · M · mittel · P2 |
| F10 | Entwürfe | Oberfläche/Storage; getrennt pro Nutzer und Chat entwerfen | hoch · S–M · mittel: lokale Texte · P2 |
| F11 | Chatfilter | UI auf verfügbaren Metadaten; Favoriten und „ungelesen“ je Modul prüfen | hoch · M · niedrig · P2 |
| F12 | Stern-Markierung | WAHA: WEBJS/NOWEB dokumentiert, GOWS nicht aufgeführt; lokaler Ersatz gesondert kennzeichnen | mittel · M · mittel: Speicherung · P2 |
| F13 | Linkvorschau | Gateway- und Empfangsverhalten je Modul prüfen; Abruf kann IP und URL an Dritte senden | mittel · M · hoch · P2 |
| F14 | Standort | WAHA dokumentiert `sendLocation`; Formate und Empfang anderer Module prüfen | mittel · M · hoch · P3 |
| F15 | Kontakt/vCard | WAHA dokumentiert `sendContactVcard`; andere REST-APIs und Einwilligung prüfen | mittel · M · hoch · P3 |
| F16 | Umfragen | WAHA GOWS/WEBJS Senden und Abstimmen dokumentiert; NOWEB Senden, Abstimmen nicht aufgeführt; Signal REST 0.102 erstellt und beantwortet laut Quellcode; Discord-Apps dürfen laut API nicht abstimmen | mittel · L · mittel · P3 |
| F17 | Sticker/GIF | Teile werden angezeigt; WAHA `sendSticker` dokumentiert; GIF-Formate je Gateway prüfen | mittel · M · mittel · P3 |
| F18 | Gruppenverwaltung | [WAHA-Gruppen-API](https://waha.devlike.pro/docs/how-to/groups/) dokumentiert viele Operationen; Adminrechte und andere Gateways prüfen | mittel · L · hoch: Mitgliedschaft · P3 |
| F19 | Mehrfachauswahl | UI-Funktion, abhängig von sicher verfügbaren Aktionen F4/F5 | mittel · M · mittel · P3 |
| F20 | Selbstlöschend / einmal ansehen | Gateway-Verhalten und Löschgarantien offen; Archiv und Export besonders beachten | niedrig · L · hoch · P4 |
| F21 | Status/Stories/Kanäle | WAHA dokumentiert Status-Senden und einige Kanaloperationen, nicht automatisch vollständige Ansicht | niedrig · L · hoch · P4 |
| F22 | Mitglied-Tags/Ereignisse | WAHA dokumentiert Gruppen-Tags; Formate und Rechte prüfen | niedrig · M · mittel · P4 |
| F23 | Messenger-Anrufe | Keine tragfähige Gateway-Implementierung nachgewiesen; eigene ChatAssistant-Anrufe sind unabhängig | niedrig · L · hoch · P4 |

Quellen zusätzlich: [Discord Message API](https://docs.discord.com/developers/resources/message),
[Discord Poll API](https://docs.discord.com/developers/resources/poll),
[Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/).

## Konkrete Gateway-Nachweise und Grenzen

Diese Tabelle ergänzt die Bewertungen oben; „?“ bedeutet ungeprüft. Ein
Eintrag beschreibt nur die genannte Operation, nicht deren vollständige
Synchronisation und nicht die Implementierung in ChatAssistant.

| Funktion | WAHA GOWS, aktuelle Doku | Telegram / Telethon-Doku | Signal REST 0.102 Quellcode | Discord Bot API | Matrix Client-Server |
|---|---|---|---|---|---|
| Reaktion setzen | `/api/reaction` | [SendReactionRequest](https://tl.telethon.dev/methods/messages/send_reaction.html) | `/v1/reactions/{number}` | Message API: Reaktionen | Ereignisbeziehungen, genauer Client-Support zu prüfen |
| Typing senden | `/api/startTyping` | Client-Aktion prüfen | `/v1/typing-indicator/{number}` | Kanal-Typing, Rechte prüfen | Typing-API, Rechte und E2EE gesondert prüfen |
| Bearbeiten | Nachrichten-PUT | `edit_message` | `edit_timestamp` im Sendemodell | eigene Nachricht bearbeiten | Ersetzungsereignis, Client-Support prüfen |
| Löschen | Nachrichten-DELETE; Wirkung prüfen | `delete_messages`, Rechte prüfen | `/v1/remote-delete/{number}` | eigene; fremde nur mit Rechten | Redaction; Raumrechte |
| Nativ weiterleiten | nicht in Engine-Tabelle markiert | `forward_messages` | ? | Message Reference/Snapshot; Grenzen prüfen | ? |
| Umfrage erstellen / abstimmen | dokumentiert / dokumentiert | ? | Endpunkte / Endpunkte | Create Message / **Apps dürfen nicht abstimmen** | ? |
| Gruppen verwalten | Gruppen-API; Rechte | Teilnehmer-/Adminmethoden | Gruppen-/Mitglieder-/Adminendpunkte | Server-/Kanalrechte, nicht wie private Gruppen | Raum-API, Power Levels |

Referenzen: [WAHA-Engines](https://waha.devlike.pro/docs/how-to/engines/),
[WAHA-Umfragen](https://waha.devlike.pro/docs/how-to/polls/),
[Telethon-Methoden](https://docs.telethon.dev/en/stable/quick-references/client-reference.html),
[Signal REST 0.102](https://github.com/bbernhard/signal-cli-rest-api/blob/0.102/src/api/api.go),
[Discord Message](https://docs.discord.com/developers/resources/message),
[Discord Poll](https://docs.discord.com/developers/resources/poll),
[Matrix API](https://spec.matrix.org/latest/client-server-api/).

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
- WhatsApp-Funktionsliste und Hilfeseiten sind noch nicht vollständig
  ausgewertet. Für die vollständige F1–F23-Matrix fehlen je Gateway belastbare
  Nachweise zu zahlreichen Einzeloperationen und Versionen; `?` nicht als
  „nicht möglich“ auslegen. Discord-Apps dürfen nicht abstimmen.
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
