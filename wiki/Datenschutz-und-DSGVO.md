🏠 [Start](Home) · 🇬🇧 [English version](Privacy-and-GDPR)

Alle Details zur **DSGVO-Datenschutzrichtlinie**, zur technischen **URL-Verschleierung** (Nabu Casa, Cloudflare Tunnel, Tailscale) sowie zu Speicherorten, Löschfristen und Betroffenenrechten.

> [!NOTE]
> Die ausführliche Datenschutzrichtlinie liegt zusätzlich direkt im Repository unter [PRIVACY_de.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY_de.md).

## 🌍 Was verlässt das Haus?

[Welche Daten wohin gehen](https://github.com/nukleuz80/ha_chatassistant/blob/beta/docs/DATENFLUSS.md) zeigt für jede Verbindung die Voreinstellungen, Abschaltmöglichkeiten und Codebelege. WebRTC kann verschlüsselte Medien auch über einen TURN-Server leiten.

| Funktion | Was das Haus verlässt | Ab Werk |
|---|---|---|
| Verbindungsaufbau (STUN) | Deine öffentliche IP-Adresse an Cloudflare (bei „Alle“ auch an Google) | an, abschaltbar unter Datenschutz |
| KI-Zusammenfassung, Brainstorm-Vorschläge und Wochenrückblick | Protokolltext, deine Liste **Namen und Begriffe**, deine eigenen Stichworte zum Protokoll und bei Vorschlägen Metadaten wie Namen und Kategorien gehen an deinen KI-Assistenten, bei einem Cloud-Dienst also nach außen | aus |
| Untertitel „Automatisch“ / „Browser“ | Mikrofonton kann an einen Spracherkennungsdienst gehen. Der Anbieter hängt vom Browser ab. | aus („Nur Home Assistant“) |
| Spracherkennung / Vorlesen über Home Assistant Cloud | Audio bzw. Text an Nabu Casa (Whisper und Piper bleiben lokal) | abhängig von der gewählten Engine und möglichen Ersatzdiensten |
| Push aufs Handy | Anrufer- und Gerätename über den eingerichteten Benachrichtigungsdienst | aus |
| Push für Messenger-Nachrichten | Name, Nachrichtentext und Messenger über Apple oder Google. Einmal-Ansichten nur als „Neue Nachricht“ | aus |
| Ansagen und Vorlesen auf Echo | Ansagetext mit Namen an Amazon | aus |
| Messenger-Module | Deine Nachrichten an den jeweiligen Dienst (wie in der App) | aus |
| Standort im Messenger teilen | Koordinaten und bei Zonen der Name gehen an den Messenger-Chat. Beim Öffnen der Standortkarte erhält OpenStreetMap die Koordinaten. | nur bei Nutzung |
| [Lokale Linkvorschau](Messenger-Module#lokale-linkvorschau) | Schon beim Schreiben und beim Anzeigen einer Nachricht fragt Home Assistant die öffentliche Zielseite direkt ab. Auch das Bild kommt über Home Assistant. Adressen im Heimnetz werden übersprungen. | an |
| Klassischer KI-Türassistent | Sprache und Antworten bleiben bei lokaler Einrichtung im Haus. Freigegebene Telegram-Chats erhalten die Mitschrift und optional ein Foto. Push und Echo können die Besuchsart weitergeben. | aus |
| Autonomer Türassistent | Sprache und Antworten gehen an die gewählte Assist-Pipeline, bei Cloud-Diensten also nach außen. Handy-Push enthält das Gesagte, bei bekannten Gesichtern die Anrede und nach ausdrücklicher Zustimmung eine hinterlassene Nachricht. | aus |
| QR-Klingel | Deine Home-Assistant-Adresse steht im QR-Code. Besucher können nach dem Annehmen die IP-Adresse der Station sehen, mit eigenem TURN-Server nur dessen Adresse. Handy-Push enthält den Text hinterlassener Nachrichten. | aus |
| Telefon-Türsteher | Was unbekannte Anrufer nach dem Ton sagen, geht an die gewählte Assist-Pipeline, bei Cloud-Diensten also nach außen. Handy-Push enthält die Zusammenfassung. | aus |
| Xplora-Uhr | Nachrichten, Medien und synchronisierte Änderungen an Xplora | nur bei Nutzung |
| Lesebestätigungen und Tippstatus | Ob du gelesen hast oder gerade schreibst | aus |
| Raum-Code | Raum-Code, Name, IP-Adresse, die geöffnete Home-Assistant-Adresse, Schnellantworten und ggf. Untertitel an 0.peerjs.com. Dein Gegenüber kann deine IP-Adresse erfahren. | nur bei Nutzung |
| Freunde | Signalisierung und Chat an das andere Home Assistant. Direktchat ist bei der Übertragung verschlüsselt, Konferenzchat kann lesbar sein. | nur bei Nutzung |

Namen in Push und Ansagen lassen sich unter *Datenschutz → anonymisieren* weglassen.

## Transkription komplett lokal

[Whisper über Wyoming einrichten](Transkription-Protokolle-und-KI#transkription-komplett-lokal) und für Untertitel **Nur Home Assistant** wählen. Cloud-Spracherkennung (Nabu Casa, Google, OpenAI) sendet Audio an den Anbieter. Auch bei lokaler Transkription erhält ein Cloud-Agent für die KI-Zusammenfassung das Transkript. Lass die Zusammenfassung aus oder nutze einen lokalen Agenten wie Ollama.

## Grundsätze (Privacy by Design & Default)

* **Selbst gehostet:** Lokale Daten bleiben auf deiner Home-Assistant-Instanz, wenn keine externe Funktion sie überträgt. Es gibt keine Entwickler-Telemetrie.
* **WebRTC Ende-zu-Ende (DTLS-SRTP):** Audio- und Videoströme laufen üblicherweise direkt zwischen den Endgeräten. Bei Bedarf kann ein TURN-Relay die verschlüsselten Daten weiterleiten.
* **URL-Verschleierung & verschlüsselte Ablage:**
  * Nabu-Casa- (`*.ui.nabu.casa`), Cloudflare- und Tailscale-URLs (`*.ts.net`) werden niemals in Logs, Exceptions, Sensoren (`sensor.*`), Recorder-Datenbanken oder Dashboard-Listen im Klartext ausgegeben.
  * Gespeicherte Freundes-URLs liegen verschlüsselt (`enc:v1:…`) im privaten Speicher `.storage/chatassistant.friends`.
  * `sender_nabu_url` wird nicht bei Freundes- oder Routine-Signalen mitgeschickt; „Deine Adressen“ (`chatassistant/my_addresses`) ist auf Administratoren beschränkt.
* **Endpunkt-Schutz:** `/api/chatassistant/remote_signal` nutzt Per-IP Rate-Limiting (HTTP `429`), Home Assistants IP-Ban-Zähler (`process_wrong_login`) und einheitliche Fehlerantworten ohne Konfigurations-Lecks.

## Diagnose herunterladen

- **In der ChatAssistant-Karte:** Öffne als Administrator **Einstellungen → Datenschutz → Datenschutz & Transparenz → Diagnose-Paket (anonymisiert) herunterladen**. Die JSON-Datei enthält Versionen, Verbindungsmodi, Speicherfristen und Zähler. Adressen werden maskiert.
- **In Home Assistant:** Öffne **Einstellungen → Geräte & Dienste → ChatAssistant** und wähle im Dreipunkt-Menü des Integrationseintrags **Diagnose herunterladen**. Dieser Bericht enthält geschwärzte Konfigurationsdaten, Modulstatus, Zähler und letzte Fehlerkategorien. [Home-Assistant-Anleitung zur Diagnose](https://www.home-assistant.io/integrations/diagnostics/)
- Öffne die JSON-Datei vor dem Teilen in einem Issue und entferne eventuell verbliebene private Angaben. **Meine Daten herunterladen** in der Karte ist der separate Export deiner persönlichen Daten.

## Externe Dienste & Speicherorte

Siehe die vollständige Aufstellung in [PRIVACY_de.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY_de.md) sowie [Entitäten & Speicher](Entitäten-und-Speicher) und [Freunde & Remote-Verbindungen](Freunde-und-Remote-Verbindungen).
