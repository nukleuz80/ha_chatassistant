# 🛡️ Datenschutzrichtlinie (DSGVO) – ChatAssistant

**Stand:** 2026-12-24

Diese Datenschutzrichtlinie beschreibt detailliert, welche personenbezogenen Daten **ChatAssistant** in Home Assistant verarbeitet, zu welchen Zwecken und auf welcher Rechtsgrundlage dies geschieht, wie externe Verbindungen (Nabu Casa, Cloudflare Tunnel, Tailscale, STUN/TURN, Messenger, KI) technisch abgesichert sind und welche Rechte Betroffene nach der Datenschutz-Grundverordnung (**EU-DSGVO**) haben.

---

## 1. Verantwortlichkeit & Betriebsmodell (Art. 4 Nr. 7 DSGVO)

**ChatAssistant** ist eine selbst gehostete Open-Source-Erweiterung für Home Assistant.
* **Verantwortlicher** im Sinne der DSGVO ist stets die Betreiberin bzw. der Betreiber der jeweiligen Home-Assistant-Instanz (Haushalt / Administrator).
* **Keine Entwickler-Telemetrie:** Das Projekt überträgt keinerlei Nutzungs-, Diagnose- oder Analysedaten an die Entwickler oder an zentrale ChatAssistant-Server.
* Alle Konfigurations-, Protokoll-, Schnappschuss- und Verlaufsdaten verbleiben lokal auf dem System der betreibenden Home-Assistant-Instanz, sofern nicht ausdrücklich optionale Drittanbieterdienste aktiviert werden.

---

## 2. Grundsätze der Datenverarbeitung (Art. 5 & Art. 25 DSGVO)

ChatAssistant folgt den Prinzipien **Privacy by Design** und **Privacy by Default**:

1. **Ende-zu-Ende-Verschlüsselung (P2P-Medien):** Audio- und Videoströme bei lokalen Anrufen, Hauskonferenzen, Freundes-Anrufen und Raum-Code-Verbindungen werden direkt zwischen den Endgeräten über **WebRTC (DTLS-SRTP)** verschlüsselt übertragen. Wenn die direkte Verbindung scheitert, kann ein TURN-Relay die verschlüsselten Medien weiterleiten. Bei diesen Anrufen übernimmt Home Assistant die Signalisierung.
2. **Ende-zu-Ende-verschlüsselter Kontakt- & 1:1-Chat:** Standalone- und 1:1-Intercom-Texte, Bilder, Videos und Sprachnotizen werden vor dem Transport im Browser mit P-256-ECDH und AES-GCM verschlüsselt. Jede Station behält ihren privaten Schlüssel im lokalen Browserspeicher; Home Assistant, gekoppelte Instanzen und der Raum-Broker leiten nur öffentliche Schlüssel, verschlüsselte Envelopes und Ciphertext-Medien weiter.
3. **URL-Verschleierung & Log-Hygiene:**
   * Externe Zugangs-URLs (**Nabu Casa** `*.ui.nabu.casa`, **Cloudflare Tunnel**, **Tailscale** `*.ts.net`, DuckDNS, eigene Domains) werden ausschließlich dort verwendet, wo sie für den Verbindungsaufbau technisch unerlässlich sind (ausgehende HTTPS-Signalisierung im Arbeitsspeicher).
   * In sämtlichen Protokollen/Logs (`_LOGGER`) sowie Fehler- und Exception-Meldungen werden URLs, Hostnamen, Tailnet-IPs, Einladungscodes und Authentifizierungsschlüssel automatisch durch nicht umkehrbare Kurz-Hashes maskiert (z. B. `[nabu_casa#a3f8c1]`, `[tailscale#7b2e04]`).
   * **Zugriff im Heimnetz** ist ab Werk aus. Home Assistant speichert die von Administratoren eingetragenen HTTPS-Adressen in den Integrationsoptionen. Der QR-Hinweis nutzt nur die lokale Adressprüfung und die normale Namensauflösung. Jede Freundesanfrage prüft die aktuelle Liste und verwendet die geprüften IP-Adressen. Linkvorschauen erhalten keine Ausnahme. Der Rücktest meldet nur Erfolg oder Misserfolg, ohne Adresse oder Fehlerdetails.
   * Gespeicherte Freundes-URLs werden im privaten Speicher (`.storage/chatassistant.friends`) verschlüsselt abgelegt (`enc:v1:…` via lokalem Schlüssel in `.storage/chatassistant.privacy_key`).
   * Freundes- und Stations-URLs werden **nicht** in Home-Assistant-Entitäten (`sensor.*`), nicht in der Recorder-Datenbank und nicht in der WebSocket-Liste für Dashboard-Karten ausgegeben.
   * `sender_nabu_url` wird bei Freundes- und Routine-Signalen (`ping`, `ice_candidate`, `chat_message`, `mute_state`, `transcription` usw.) nicht mitgesendet.
   * Die Übersicht *„Deine Adressen“* (`chatassistant/my_addresses`) sowie die eigene externe URL (`my_nabu_url`) stehen ausschließlich Home-Assistant-Administratoren zur Verfügung.
4. **Schutz gegen Missbrauch (Art. 32 DSGVO):**
   * Jede Freundschaft verwendet ein eigenes 256-Bit-Geheimnis (`secrets.token_urlsafe`), geprüft in konstanter Zeit (`secrets.compare_digest`).
   * Der unauthentifizierte Signalisierungs-Endpunkt `/api/chatassistant/remote_signal` nutzt ein IP-basiertes Rate-Limiting (HTTP `429`), bindet Home Assistants `process_wrong_login` (IP-Ban) ein und gibt bei Fehlern keine internen Konfigurationsdetails preis.
5. **Beidseitige Zustimmung (*Mutual Consent*):** Kamera/Mikrofon sowie Live-Untertitel/Mitschriften (`CC`) werden erst nach aktiver Zustimmung der Gegenseite aktiviert.

---

## 3. Verarbeitungszwecke, Datenkategorien & Rechtsgrundlagen (Art. 6 DSGVO)

| Verarbeitungsbereich | Verarbeitete Daten | Zweck | Rechtsgrundlage |
| :--- | :--- | :--- | :--- |
| **Lokale Gegensprechanlage & Hauskonferenz** | Stations-ID, Gerätename, optional Benutzername, Status (`idle`/`dnd`/`ringing`/`connected`), WebRTC-SDP/ICE-Kandidaten, verschlüsselte 1:1-Chats/Medien | Echtzeit-Kommunikation im Haushalt | Art. 6 Abs. 1 lit. b / f (Nutzung der Hauskommunikation) bzw. lit. a (Einwilligung bei Kamera/Mikrofon) |
| **Freunde (HA ↔ HA)** | Freundesname, verschlüsselte Ziel-URL, 256-Bit-Geheimnis, `last_talked`, optional Erreichbarkeitsstatus | Verschlüsselte Signalisierung zwischen zwei berechtigten HA-Haushalten | Art. 6 Abs. 1 lit. a (Einwilligung durch Einladungsaustausch) |
| **Raum-Code** | Temporäre Raum-ID / Peer-ID, WebRTC-SDP/ICE | Kommunikation ohne Austausch von HA-URLs mit der Gegenseite oder Portfreigaben | Art. 6 Abs. 1 lit. a (aktive Teilnahme am Raum) |
| **Besucher-Schnappschüsse** | JPEG-Standbild aus dem Videostream | Nachweis verpasster/angenommener Türklingel-Kontakte | Art. 6 Abs. 1 lit. f (berechtigtes Interesse Haussicherheit) bzw. lit. a |
| **Türklingel-Liveoverlay** | Klingelzeitpunkt sowie bestehende Kamera-/Bildzustände, die verbundene Stationen abrufen | Sofortige lokale Ansicht und optional bestätigtes Öffnen | Art. 6 Abs. 1 lit. f (berechtigtes Interesse Haussicherheit) bzw. lit. a; es entsteht kein neues Audio-/Videoarchiv |
| **KI-Türassistent** | Sprache und Antworten des Besuchs, optional Kamerafoto, Textprotokoll und hinterlassene Nachricht (Ton und Text) | Anliegen an der Tür klären und Bewohner informieren | Art. 6 Abs. 1 lit. f bzw. lit. a. Ab Werk aus. Protokoll und hinterlassene Nachricht im autonomen Betrieb nur nach ausdrücklichem Ja. Die Begrüßung bekannter Gesichter liest nur den Namen aus deiner Gesichtserkennung. Für deren biometrische Daten brauchst du die Einwilligung der Person (Art. 9 Abs. 2 lit. a). |
| **QR-Klingel** | Klingelzeit, Name des Schilds, Verbindungsdaten, Live-Ton und optional -Bild, hinterlassene Nachricht (Text oder Ton) | Besucher ohne Konto können klingeln, sprechen und eine Nachricht hinterlassen | Art. 6 Abs. 1 lit. f (Erreichbarkeit an der Tür) bzw. lit. a (Freigabe von Mikrofon und Kamera). Ab Werk aus. Kein Mitschnitt und keine Mitschrift. Die IP-Adresse liegt für die Begrenzung nur im Arbeitsspeicher. |
| **Live-Transkription & Protokolle (`CC`)** | Gesprochene/erkannte Textzeilen, Zeitstempel, Teilnehmernamen | Barrierefreiheit, Gesprächsnotiz und optionale KI-Zusammenfassung | Art. 6 Abs. 1 lit. a (**explizite beidseitige Zustimmung**) |
| **Festnetz-/SIP-Textprotokolle** | Erkannte Textzeilen mit Sprecherrolle „Ich“/„Gegenstelle“, Zeitstempel, Rufnummer-/Leitungsbezug | Optionale Gesprächsnotiz nach vorheriger Information und Zustimmung der Gegenseite | Art. 6 Abs. 1 lit. a (Einwilligung; technische Bestätigung ersetzt keine Rechtsprüfung). **Kein Audio-Recording durch ChatAssistant.** |
| **Telefon-Türsteher** | Gesprochenes unbekannter Anrufer (flüchtig), Rufnummer, kurze Zusammenfassung mit genanntem Namen und Anliegen | Unbeantwortete Festnetzanrufe entgegennehmen und den Haushalt informieren | Art. 6 Abs. 1 lit. f bzw. lit. a. Ab Werk aus. Feste Ansage vor dem Zuhören, kein Ton und kein Wortprotokoll gespeichert, Zusammenfassung im Anrufbuch. Die Betreiberin bzw. der Betreiber prüft die Zulässigkeit selbst (in Deutschland u. a. § 201 StGB). |
| **Anrufbuch & Statistik** | Teilnehmer, Richtung, Status, Start-/Endzeit, Gesprächsdauer | Übersicht über verpasste/geführte Anrufe im Haushalt | Art. 6 Abs. 1 lit. f / a |
| **FRITZ!Box-Festnetz & Telefonbuch** | Rufnummern, Anrufrichtung, Telefonbuch-Kontaktnamen | Führen von Festnetzanrufen und Anzeige bekannter Anrufer | Art. 6 Abs. 1 lit. b / f |
| **Messenger-Module** | Konto-/Bot-Sitzungsdaten, Chat-IDs, Nachrichten, Medien, optionale Zähler | Integration eigener Messenger-Konten im Admin-Dashboard | Art. 6 Abs. 1 lit. a (bewusste Aktivierung und Anmeldung) |
| **Babyphone** | Live-Bild und -Ton, abstrakte Klangmerkmale nach einer Bewertung | Aufsicht über Kinder oder Haustiere im eigenen Haushalt | Art. 6 Abs. 1 lit. a / f. Keine Tonaufnahmen durch ChatAssistant, außer den Grüßen, die jemand für die Traumglas-Post selbst aufnimmt. Eine Musiksuche über Music Assistant geht an die dort eingerichteten Musikdienste. |
| **Familiengruppe** | Nachrichten, Medien und Anzeigenamen der verbundenen Chats | Gemeinsame Unterhaltung über mehrere Messenger | Art. 6 Abs. 1 lit. a (Zustimmung jedes Chats mit JA, Widerruf mit STOPP) |
| **Kinder-Messenger** | HA-Benutzer des Kindes, freigegebene Kontakte, Textnachrichten, Zahl ungelesener Nachrichten pro Kontakt, Sendezähler im Arbeitsspeicher | Begrenzter Messenger-Zugang für Kinder | Art. 6 Abs. 1 lit. a / f (Einrichtung durch die Sorgeberechtigten) |
| **Großeltern-Netz** | Art der Meldung (Hilfe oder Rauch), Haushaltsname, Empfangszeit | Benachrichtigung eines befreundeten Haushalts | Art. 6 Abs. 1 lit. a / d |

---

## 4. Externe Dienste, Empfänger & Drittlandtransfer (Art. 13 Abs. 1 lit. e, Art. 44 ff. DSGVO)

Abhängig von der Konfiguration können folgende externe Dienste eingebunden sein:

1. **Fernzugriff / Tunnel (vom Betreiber gewählt):**
   * **Home Assistant Cloud (Nabu Casa):** Weiterleitung der Signalisierung über HTTPS; bei aktivem Nabu Casa stellt Home Assistant ggf. auch Cloudflare TURN-Relays bereit.
   * **Cloudflare Tunnel / Zero Trust:** Signalisierung über Cloudflare Edge (inkl. optionaler Service Tokens `CF-Access-Client-Id` / `CF-Access-Client-Secret`).
   * **Tailscale (Tailnet / Funnel):** Direktes Mesh-VPN (WireGuard) bzw. optionaler Funnel-Endpunkt.
2. **WebRTC ICE / STUN / TURN:**
   * **STUN/TURN-Server sehen die öffentliche IP-Adresse** der verbindenden Endgeräte (IP-Adressen sind personenbezogene Daten).
   * Bei Verwendung von `stun:stun.l.google.com:19302` (Google LLC, USA) oder `stun:stun.cloudflare.com:3478` (Cloudflare) erfolgt eine Anfrage an externe Server (Drittlandbezug USA, ggf. EU-US Data Privacy Framework).
   * Für maximale Datensparsamkeit empfiehlt sich der Betrieb eines eigenen **`coturn`**-Servers (mit zeitlich auf 12 Stunden begrenzten `use-auth-secret`-Zugangsdaten) und die Deaktivierung externer STUN-Server für lokale Gespräche.
3. **Raum-Code (`0.peerjs.com`):**
   * Der öffentliche Broker `wss://0.peerjs.com/peerjs` erhält Raum-Code, Namen, Version, Verbindungsdaten (inkl. IP-Adresse) und über den Browser die Home-Assistant-Adresse, über die die Karte geöffnet wurde. Schnellantworten und geteilte Untertitel können lesbar mitgehen. Auch die Gegenseite kann die IP-Adresse erfahren. Medien bleiben mit WebRTC verschlüsselt und können über TURN weitergeleitet werden.
4. **Spracherkennung (STT) & KI-Zusammenfassung:**
   * Bei Nutzung lokaler Engines (z. B. **Whisper**, **Ollama**) verlassen keine Sprach- oder Textdaten das Heimnetz.
   * Bei Auswahl Cloud-basierter Assistenten (z. B. Home Assistant Cloud STT, Google AI, OpenAI) werden Audio bzw. Transkripte an den jeweiligen Anbieter übermittelt.
   * Lange Protokolle gehen in mehreren Anfragen an den gewählten Assistenten, je Auswertung bis zu etwa 200.000 Zeichen.
   * Einträge unter **Namen und Begriffe** gehen bei jeder Auswertung vollständig an den gewählten Assistenten.
   * **Eigene Stichworte** zu einem Protokoll gehen nur dann an den gewählten Assistenten, wenn ihr Verfasser es selbst auswerten lässt.
   * Der autonome Türassistent sendet Sprache und Antworten an die gewählte Assist-Pipeline. Es gelten dieselben Regeln für lokale und Cloud-Dienste.
   * Der Telefon-Türsteher sendet das nach dem Ton Gesprochene an die gewählte Assist-Pipeline. Laufen nicht alle Teile nachweislich lokal, weist die Ansage auf den Online-Dienst hin.
5. **Benachrichtigungen & Echo-Ansagen:**
   * **Mobile Push:** Übermittlung von Benachrichtigungstexten (und ggf. signierten Snapshot-Pfaden) über die Home Assistant Companion App (Apple APNs / Google FCM). Sind Handys für Messenger-Nachrichten gewählt, gehören dazu Name und Nachrichtentext, ab Werk aus.
   * **Alexa Echo-Ansagen:** Über `alexa_media` werden Ansagetexte (inkl. konfigurierter Platzhalter wie Anrufername) an Amazon-Server gesendet.
6. **Messenger-Module & Türklingel-Bridges:**
   * Telegram (MTProto / `telegram_bot`), WhatsApp (lokales WAHA-Gateway zu WhatsApp-Servern), Signal (lokaler `signal-cli`-Container zu Signal-Servern), Matrix (konfigurierter Homeserver) und Discord (Discord Gateway/API).
   * WhatsApp-Profilbilder lädt Home Assistant direkt von den WhatsApp-Servern, sobald ein Chat in der Karte sichtbar wird, und behält sie nur im Arbeitsspeicher. Dein Browser fragt dafür nicht bei WhatsApp an.

7. **Xplora-Uhr:** Die separate Xplora-Integration liefert Uhrendaten und übermittelt Nachrichten, Medien und synchronisierte Änderungen an Xplora.
8. **Brainstorm-Vorschläge und Wochenrückblick:** Wenn du diese Funktionen einschaltest, erhält der gewählte Assistent Protokolltext und für Vorschläge den relevanten Kontext, etwa Namen und Kategorien. Bei einem Cloud-Assistenten gehen diese Daten an seinen Anbieter. Bestätigte Vorschläge werden an Brainstorm übergeben.
9. **Messenger-Standorte:** Der gewählte Messenger erhält Koordinaten und bei einer Home-Assistant-Zone deren Namen. Beim Öffnen einer Standortkarte in einem neuen Tab erhält OpenStreetMap die Koordinaten.
10. **Live-Übersetzung:** Die gewählte KI-Aufgabe erhält Nachrichten, Antworten und Untertitel. Bei einer Cloud-KI gehen die Texte an deren Anbieter. Ohne KI-Aufgabe ist die Funktion aus. **An der Tür übersetzen** (ab Werk aus) sendet zusätzlich das Gesagte von Besuch und Bewohner an die Spracherkennung und die Antworten an die Sprachausgabe der gewählten Assist-Pipeline. Der Besuch hört vorher einen Hinweis. ChatAssistant speichert davon weder Ton noch Text.
11. **Familiengruppe:** Jeder beteiligte Messenger-Dienst erhält die weitergeleiteten Nachrichten und Medien.

---

## 5. Speicherorte, Speicherdauer & Löschung (Art. 5 Abs. 1 lit. e, Art. 17 DSGVO)

| Datenbestand | Speicherort | Umfang / Begrenzung | Sichtbarkeit |
| :--- | :--- | :--- | :--- |
| **Freunde & Einladungen** | `.storage/chatassistant.friends` + `.storage/chatassistant.privacy_key` | Max. 100 Freunde; URLs verschlüsselt (`enc:v1:…`); Einladungen 24 h TTL | Persönliche Freunde nur für Besitzer; gemeinsame für Haushalt (ohne URL/Secret) |
| **Besucher-Schnappschüsse** | `/config/chatassistant/snapshots/` | Max. 50 Dateien; nicht öffentlich in `/www/`, Abruf nur angemeldet | Haushaltsbenutzer (Löschung per WS/Admin) |
| **Gesprächsprotokolle** | `/config/chatassistant/transcripts/` + `.storage/chatassistant.call_transcripts` | Max. 200 Dateien, standardmäßig 30 Tage. Der Index kann Brainstorm-Vorschläge enthalten. | Beteiligte Benutzer bzw. Stationen und Administratoren |
| **Eigene Stichworte zum Protokoll** | Nur im Browser bzw. in der App des Verfassers, nicht in Home Assistant | Max. 1.000 Zeichen je Protokoll. Entfernt mit dem Protokoll, bei nicht mehr angemeldeten Benutzern nach 30 Tagen beim nächsten Laden der Protokolle. | Der Home-Assistant-Benutzer, der sie geschrieben hat, auf diesem Gerät |
| **Sprachnachrichten-Abschriften** | `.storage/chatassistant.transcripts` | Max. 3.000 Einträge (Cache) | Nur Admins (Messenger-Reiter) |
| **Chatmedien** | `/config/chatassistant/call_media/` | Direktchat-Medien als Ciphertext. Automatische Löschung nach **24 Stunden** | Nur angemeldete Benutzer mit unerratbarer ID; bei verschlüsselten Medien Entschlüsselung im Browser |
| **Direktchat-Verlauf (abschaltbar)** | `.storage/chatassistant.direct_chats` | Max. 200 Nachrichten pro Thread; geschützt via `privacy_key` (oder reiner Browser-E2EE-Ciphertext nach beidseitigem Einverständnis) | Nur eigener HA-Benutzer; pro Thread oder in den Datenschutz-Optionen löschbar |
| **Anrufbuch** | `.storage/chatassistant.call_log` | Max. 10.000 Einträge; konfigurierbare Aufbewahrungsfrist (Standard 90 Tage) | Konfigurierbar (`own` / `all`); Festnetzanrufe sehen immer alle Benutzer im Haushalt; Löschung durch Admin |
| **Babyphone-Zähler** | `.storage/chatassistant.babyphone_stats` | Laufzeit, Starts, Alarme und Ausfälle pro Tag mit Gerätekennung und Gerätename, kein Ton. Frist wie beim Anrufbuch | Administratoren alle, andere nur selbst gestartete oder freigegebene Babyphones; Löschung durch Admin |
| **Messenger-Verlauf / Sessions** | `.storage/chatassistant.telegram_session`, `.matrix_session`, `.discord_session`, `.signal_history`, `.scheduled` | Signal-Cache max. 500 Nachrichten / 300 Chats | Ausschließlich Home-Assistant-Administratoren |
| **Wochenrückblick** | `.storage/chatassistant.weekly_review` | Letzter Rückblick mit Zusammenfassung und offenen Punkten | Administratoren |
| **Optionales Messenger-Archiv** | `.storage/chatassistant_archive.sqlite3` | Ab Werk aus. Speicherdauer einstellbar. Archiv kann geleert werden. | Administratoren |
| **Archivierte Messenger-Chats** | `.storage/chatassistant.archived_chats` | Bis zu 1.000 je Benutzer mit Chat-ID und Name, keine Nachrichten. Entfernt mit dem Benutzer. | Zugeordneter Home-Assistant-Benutzer |
| **Messenger-Sternmarkierungen** | `.storage/chatassistant.starred` | Backend-Funktion, bis zu 2.000 Einträge je Benutzer mit Textvorschauen | Zugeordneter Home-Assistant-Benutzer |
| **Messenger-Entwürfe** | Browser-Speicher je Home-Assistant-Benutzer | Text je Chat. Nach 30 Tagen ausgeblendet und beim nächsten Speichern bereinigt. | Aktueller Browser |
| **Lautlos-Status** | `.storage/chatassistant.quiet` | Stationen ohne Aktivität > 30 Tage werden vergessen | Haushalt |
| **Traumglas-Post** | `.storage/chatassistant.dream_post`, `/config/chatassistant/dream_post` | Ab Werk aus. Höchstens 30 selbst aufgenommene Grüße bis 60 Sekunden mit Benutzerkennung, Traum und Zeitpunkten. Gelöscht 30 Tage nach dem ersten Öffnen, wenn nicht behalten, sonst von Hand oder mit dem Benutzer | Administratoren alle, Absender eigene, andere mit Babyphone-Recht erst nach der Freigabe und ohne Absender |
| **Babyphone-Training** | `.storage/chatassistant.babyphone` | Max. 2.000 bewertete Beispiele je Geräusch (Weinen, Hund) als Klangmerkmale und persönliche Gewichte, kein Ton. Jederzeit zurücksetzbar. | Wird nicht angezeigt; Zurücksetzen durch Administratoren |
| **Familiengruppen** | `.storage/chatassistant.bridges` | Namen, Mitglieder und Zustimmungen. Einladungen verfallen nach 7 Tagen. | Administratoren |
| **Türassistent** | `.storage/chatassistant.door`, `.storage/chatassistant.door_flows`, hinterlassene Nachrichten unter `/config/chatassistant/call_media/` | Einstellungen und Gesprächsabläufe bis zur Änderung. Ton der Nachrichten **24 Stunden** abrufbar, danach löscht die nächste Bereinigung die Datei (alle 6 Stunden und beim Start) | Einstellungen für Administratoren; Nachrichten für die gewählten Handys |
| **QR-Klingel** | `.storage/chatassistant.door_signs`, Tonnachrichten unter `/config/chatassistant/door_messages/` | Schilder bis zum Löschen. Max. 50 Nachrichten, Frist wie beim Anrufbuch. | Schilder und Codes nur Administratoren; Nachrichten Haushaltsbenutzer, Löschung durch Administratoren |
| **Browser-Speicher (Karte)** | `window.localStorage` (`chatassistant_*`) | Gerätename, lokale ID, privater P-256-Chatschlüssel, Audio-Gerätewahl, lokaler Fallback-Verlauf (je Home-Assistant-Konto getrennt) | Nur jeweiliges Endgerät; der private Schlüssel wird nie hochgeladen |

Beide Beteiligten stimmen der strikten Verschlüsselung neu gespeicherter Direktchat-Nachrichten zu. Bei zwei Home-Assistant-Instanzen sind dafür eine bestätigte Verbindung und die aktualisierte Integration auf beiden Seiten erforderlich.

---

## 6. Rechte der betroffenen Personen (Art. 15–21 DSGVO)

* **Auskunftsrecht (Art. 15):** Betroffene können beim Administrator Auskunft über ihre gespeicherten Stationen, Anrufdatensätze, Protokolle und persönlichen Freunde verlangen.
* **Berichtigung & Löschung (Art. 16, 17):** Einzelne Schnappschüsse und Gesprächsprotokolle sowie das gesamte Anrufbuch lassen sich direkt über die Karte bzw. WebSocket-Befehle löschen; das Entfernen eines Freundes löscht die Verbindung auf beiden Seiten.
* **Widerruf von Einwilligungen (Art. 7 Abs. 3):** Kamera/Mikrofon lassen sich jederzeit stummschalten/beenden; Live-Transkriptionen (`CC`) können jederzeit durch Klick auf Stopp beendet werden; Messenger-Sitzungen lassen sich in den Optionen abmelden und löschen.

---

## 7. Empfehlungen für einen maximal datensparsamen Betrieb

1. **Freunde ohne Klartext-Austausch:** Mit dem **Raum-Code** erfährt die Gegenseite deine Instanz-URL nicht. Der öffentliche Broker `0.peerjs.com` sieht sie.
2. **Lokale Verarbeitung bevorzugen:** Für Transkription und KI-Zusammenfassung lokale Engines (z. B. Whisper + Ollama) statt Cloud-Anbietern wählen.
3. **Eigener TURN-Server:** Für Fernanrufe hinter CGNAT einen eigenen `coturn` mit `turn_secret` betreiben.
4. **HA-Sicherheit aktivieren:** In Home Assistant `http: ip_ban_enabled: true` aktivieren, um Brute-Force-Versuche automatisch dauerhaft zu sperren.

## Klingelbilder

**Beim Klingeln ein Bild aufnehmen** ist pro Klingel ausgeschaltet. Aktiviere es nur für den eigenen Eingang. ChatAssistant wartet im Hintergrund bis zu 15 Sekunden auf ein Kamerabild oder ein seit dem Klingeln aktualisiertes Ereignisbild. In der Klingelhistorie können nur Administratoren das Vorschaubild öffnen und löschen. Für alle Klingeln zusammen bleiben bis zu 50 Bilder im privaten Speicher. Die Aufbewahrungsdauer für Schnappschüsse gilt auch hier, das Limit für Anrufbilder bleibt getrennt.

**Klingelnachricht** bleibt ohne Empfänger aus. Wähle im Klingelprofil zuvor unter „Kontakte für Automationen“ freigegebene Chats. Im Text stehen `{doorbell}` für den Namen, `{time}` für die Ortszeit, `{person}` für die erkannte Anrede und `{visitor}` für die letzte bereits bekannte Aussage aus dem Türdialog mit Zustimmung zur Abschrift. Unbekannte Werte bleiben leer. Die Pause gilt je Klingel (60 Sekunden). Bei ausgewählten Personen oder Gruppen unterdrücken Anwesenheit und unbekannter Status den Versand. Gleiche Start- und Endzeiten erlauben den ganzen Tag, auch Zeitfenster über Mitternacht sind möglich.

**Anmelde-Link zur Türansicht hinzufügen** ist je Klingel ausgeschaltet. Speichere zuerst ein Schloss oder ein Öffnerskript und öffne das Profil erneut. Bei freigegebenen Messenger-Kontakten kannst du den Link aktivieren. Damit erhalten der Messenger und der Chat die externe Home-Assistant-Adresse sowie die Kennungen von Tür und Klingelereignis. Ohne externe URL bleibt die Nachricht ohne Link. Der Link enthält kein Token und erteilt keine Rechte. Nach der Anmeldung siehst du bei entsprechender Berechtigung das Livebild. Die Historie markiert das Klingeln, solange es dort steht. Auch nach Ablauf des Klingelns gelten die üblichen Regeln der Türansicht. Zum Öffnen brauchst du die Türberechtigung und musst „Tür öffnen“ bestätigen.

Pro Chat geht eine Nachricht über den gewählten Messenger nach draußen, ohne Türöffner. Bei aktivierter Aufnahme wird der Text zur Bildunterschrift. Fehlt das Bild nach spätestens 15 Sekunden oder unterstützt der Dienst keine Bildunterschriften, geht nur Text raus. Die Historie zeigt die Ergebnisse in Auswahlreihenfolge. Der Handy-Push über Apple/Google kommt sofort und wird mit demselben Kennzeichen leise um das Bild ergänzt. Dafür braucht die App Administratorzugriff. Lokales Löschen entfernt keine bereits zugestellten Kopien.
