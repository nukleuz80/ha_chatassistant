# HA_SIP_Service für ChatAssistant bewerten

**Empfehlung für [#315](https://github.com/nukleuz80/ha_chatassistant/issues/315)**

Zuerst eine eigene interne Assist-Nebenstelle in der Telefon-App erproben.
Asterisk übernimmt bereits die Anmeldung bei der FRITZ!Box und den Medienverkehr
mit den Karten. Aus HA_SIP_Service lohnen sich vor allem der Gesprächsablauf,
die Tastenauswertung und das Testkonzept. Für „Festnetz ohne App“ fehlt dem
Projekt die entscheidende Gegenrichtung der SIP-Anmeldung.

Grundlage ist eine statische Prüfung von [HA_SIP_Service 0.3.3, Stand 13dc33b](https://github.com/Luisnator/HA_SIP_Service/tree/13dc33b4c0d942d11a08d85064c65607eda0b500)
und ChatAssistant [beta, Stand bd4643c](https://github.com/nukleuz80/ha_chatassistant/tree/bd4643ca0dcf48ea7bb1787ad3cadef724558de1).
Fremdcode und fremde Tests wurden ausschließlich gelesen. Die folgenden
Dateipfade zum Fremdprojekt beziehen sich auf dessen
[Integration](https://github.com/Luisnator/HA_SIP_Service/tree/13dc33b4c0d942d11a08d85064c65607eda0b500/custom_components/sip_assistant).

## Vom Anruf bis zur Antwort

1. **Verbindung.** Pro Konfigurationseintrag startet `SipAssistantGateway`
   einen selbst geschriebenen SIP-Server auf Basis von `asyncio.DatagramProtocol`.
   Das Manifest führt keine zusätzlichen Python-Pakete auf. `sip/message.py`,
   `sip/auth.py`, `sip/sdp.py` und [sip/server.py](https://github.com/Luisnator/HA_SIP_Service/blob/13dc33b4c0d942d11a08d85064c65607eda0b500/custom_components/sip_assistant/sip/server.py)
   behandeln Parsing, Digest, Medienaushandlung, Wiederholungen und Dialoge
   über UDP. Erst mit ACK beginnt die Anwendungssitzung. CANCEL, BYE,
   fehlendes ACK und erneute Medienaushandlung haben eigene Pfade.
   `_handle_register` bestätigt Kontakte gegenüber Telefonen. Eine dauerhafte
   Vermittlung zu diesen Kontakten, eigene REGISTER beim Router und der Aufbau
   ausgehender Telefonate fehlen.
2. **Menü.** `call_session.py` führt durch Begrüßung, optionale PIN, Menü
   oder direkt zum Sprachprofil. `rtp/dtmf.py` erkennt RFC-4733-Ereignisse
   anhand des RTP-Zeitstempels und liest alternativ SIP INFO. Wiederholte
   Endpakete derselben Taste zählen einmal. Die Erkennung merkt nur den letzten
   Zeitstempel. Verspätete Pakete nach der nächsten Taste und parallel
   signalisierte INFO-Ereignisse verdienen eigene Tests. `*` wiederholt das
   Menü, `#` schließt eine Eingabe ab. Teiltreffer warten auf weitere Ziffern.
   `commands.py` kann Entitätsdienste oder validierte HA-Aktionsfolgen ausführen.
3. **Ton.** SDP handelt G.711 A-Law oder µ-Law (PCMA/PCMU, 8 kHz) aus.
   `rtp/session.py` taktet die Ausgabe in 20-ms-Blöcken, sendet in Pausen
   Stille und erfasst die abgespielte Dauer je Antwort. `speech.py` fordert
   für Menüansagen Mono-WAV von HA-TTS an, passt bei Bedarf die Abtastrate an,
   kodiert nach G.711 und hält Ansagen im Arbeitsspeicher vor.
4. **Sprachdialog.** `voice/agent.py` öffnet mit der HA-HTTP-Sitzung und
   API-Schlüssel einen WebSocket zu OpenAI. [voice/realtime.py](https://github.com/Luisnator/HA_SIP_Service/blob/13dc33b4c0d942d11a08d85064c65607eda0b500/custom_components/sip_assistant/voice/realtime.py)
   konfiguriert das ausgehandelte G.711-Format und die serverseitige
   Erkennung des Sprechendes (`semantic_vad`). Der Agent sendet die
   Nutzdaten Base64-kodiert und reiht empfangene Audiostücke zur Wiedergabe
   ein. Beim Dazwischenreden kürzt er den Modellkontext auf die tatsächlich
   abgespielte Dauer. `voice/live.py` implementiert separat GPT-Live mit
   delegierten Aufgaben. `voice/tools.py` bindet je Profil HA-Werkzeuge,
   Telefonbefehle und optional Websuche an und filtert administrative
   LLM-APIs aus. Schon der Sprachdialog überträgt Audio außer Haus.
5. **Konfiguration.** Der Config Flow erfasst die Verbindung. Das Lit-Panel
   unter [frontend/src](https://github.com/Luisnator/HA_SIP_Service/tree/13dc33b4c0d942d11a08d85064c65607eda0b500/frontend/src)
   bietet Übersicht, Verbindung, Anrufablauf, Befehle und Sprachprofile mit
   HA-Formularen. `panel.py` und die vier WebSocket-Handler in `websocket.py`
   verlangen Adminrechte. `validation.py` prüft Eingaben serverseitig.
   Bei Menüänderungen behalten laufende Gespräche ihre Einstellungen. Änderungen der
   Serverkonfiguration führen zum Reload.

## Vertrauensgrenzen und Datenschutz

| Befund im geprüften Stand | Konsequenz für ChatAssistant |
|---|---|
| `const.py`, `config_flow.py`, `defaults.py` erlauben standardmäßig private und lokale Netze. SIP-Passwort und PIN sind optional. Eine leere Netzliste erlaubt alle Quellen. Die Digest-Challenge bietet MD5 an. Die drei PIN-Versuche gelten pro Gespräch. | Ohne weitere Einrichtung kann ein erreichbares Gerät im zugelassenen Netz ins Menü gelangen. Nur eine ausdrücklich gebundene interne Leitung zulassen, Gegenstelle authentifizieren und Fehlversuche über Anrufe hinweg begrenzen. Rufnummer und Telefonbuchname sind keine Berechtigungsnachweise. |
| Der UDP/RTP-Pfad bietet weder TLS noch SRTP. In `_handle_request` werden Dialoganfragen vor der Netzprüfung weitergereicht. `_handle_in_dialog` ordnet sie über Call-ID und lokalen Tag zu. `RtpSession` akzeptiert auch den im SDP genannten Medienhost. | Keine öffentliche Freigabe. Signalisierungs- und Medienpartner getrennt prüfen, auch bei Dialogänderungen. Eine PIN im ungeschützten Medienpfad reicht als alleiniger Schutz nicht aus. |
| Das voreingestellte Profil erlaubt mit konfiguriertem Schlüssel Haussteuerung, Telefonbefehle und Nachlauf nach dem Auflegen. Die Befehlsliste startet leer, die Websuche ist aus. `CallSession` erzeugt einen eigenen HA-Kontext ohne angemeldeten Bewohner. `async_run_detached` kann Aktionen vom Gespräch entkoppeln. | Zunächst nur freigegebene, lesende Funktionen. Keine beliebigen Skripte oder Dienste. Beim Auflegen neue Aktionen sperren und ausstehende Antworten verwerfen. Bereits ausgeführte Aktionen lassen sich dadurch nicht rückgängig machen. |
| SIP-Passwort und API-Schlüssel liegen in `entry.data`. Das Panel erhält Statusfelder und die letzten vier Zeichen längerer API-Schlüssel. Die Anrufoptionen einschließlich gesetzter PIN gehen an das Admin-Panel zurück. `diagnostics.py` maskiert alle drei Geheimnisse, enthält aber SIP-URI, Optionen und aktive Rufdaten. | Geheimnisse nur ersetzbar machen. Diagnose auf technische Zustände und Zähler begrenzen. Auch Konfigurationssicherungen als vertraulich behandeln. |
| `gateway.py` und `call_session.py` veröffentlichen Anruferdaten und Menücodes auf dem Bus. `voice/realtime.py` protokolliert verfügbare Transkripte auf Debug-Stufe. | Keine Ziffern, Rufdaten, Gesprächsinhalte oder Anbieterantworten in Ereignissen, Logs oder Diagnosen. Fehler über `privacy.redact_sensitive_text` bereinigen. Cloud, Mitschrift und externe Ausgaben einzeln freischalten, ab Werk aus. |

## Wartbarkeit und HA-Konformität

Die Trennung von Protokoll, Sitzung und Sprachdienst erleichtert isolierte
Tests. `__init__.py` verankert das Gateway in `entry.runtime_data`, bindet
Listener an den Eintrag und entlädt die Plattformen. Das Gateway beendet
Sitzungen und Hintergrundaufgaben, der Server wartet auf die Socket-Freigabe.
Das passt zum [HA-Lebenszyklus](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/config-entry-unloading/).
Sensoren, Ereignisentität, Auflegen-Taste und Übersetzungen sind vorhanden.

Zwei Grenzen sind für die Übernahme wichtig. Der Server verwaltet Dialoge
nach Call-ID und Tag, das Gateway indiziert Sitzungen und Aufgaben nur nach
Call-ID. Bei gleicher ID könnte eine zweite Sitzung die erste überschreiben.
Außerdem haben Ziffernwarteschlange und Audioausgabe keine explizite
Kapazitätsgrenze. Für einen Pilotversuch sind eine interne Sitzungskennung,
begrenzte Puffer und ein definierter Abbruch bei Überlast sinnvoll.

[Tests](https://github.com/Luisnator/HA_SIP_Service/tree/13dc33b4c0d942d11a08d85064c65607eda0b500/tests)
mit einem simulierten UDP-Telefon prüfen unter anderem Digest, PIN,
RTP, Auflegen und Entladen. Weitere Tests decken Adminrechte und den
Nachlauf der Sprachagenten ab. Die [CI](https://github.com/Luisnator/HA_SIP_Service/blob/13dc33b4c0d942d11a08d85064c65607eda0b500/.github/workflows/validate.yml)
enthält Hassfest, Ruff, pytest mit Abdeckungsbericht und Frontend-Prüfungen.
Daraus lassen sich weder eine erreichte Testquote noch eine HA-Qualitätsstufe
oder die Kompatibilität mit realen Telefonanlagen ableiten.

## Abgleich mit ChatAssistant

| Bestand auf beta | Bedeutung für den Telefonzugang |
|---|---|
| [Telefonbuch](../custom_components/chatassistant/phonebook.py) liest Kontakte über TR-064 mit `fritzconnection` oder über CardDAV. | Der Namensabgleich liefert weder einen Sprachkanal noch die Identität des Anrufers. |
| [Telefon-App](../addon/telefon/run.sh) registriert Asterisk per PJSIP an der FRITZ!Box oder beim Anbieter. Sie unterstützt RFC 4733 und vermittelt zur WebRTC-Karte mit JsSIP über den [Telefonzugang](../custom_components/chatassistant/ws/phone.py). | Die App kann als Grenze zwischen Telefonnetz und HA dienen. Der aktuelle Wählplan führt eingehende Leitungen zum gemeinsamen Klingeln. Eine eigene, sicher unterscheidbare Route für Assist fehlt. Die [App im Hostnetz](../addon/telefon/config.yaml) und der Fremdserver nutzen überlappende RTP-Portbereiche. Bei Parallelbetrieb getrennt vergeben. |
| [Telephony](../custom_components/chatassistant/telephony.py) nutzt AMI für Rufereignisse und Steuerung, etwa Ablehnen und Weiterleiten. Über `announce_call` erreicht ein Anruf die [Echo-Ansagen](../custom_components/chatassistant/announce.py). | AMI liefert hier kein Gesprächsaudio. Für Assist braucht es einen bidirektionalen Medienkanal. Echo bleibt ein separat konfigurierter Hinweis im Haus. Der Asterisk-Echotest `*43` prüft dagegen den Gesprächston. Beide Funktionen müssen unabhängig bleiben. |
| [Klingel und K1](../custom_components/chatassistant/doorbell.py) verwalten mit `DoorVisit` Hinweis, Zuhören, Antwort, Abbruch und Bewohnerübernahme. K1 prüft die gewählte Assist-Pipeline auf Wyoming für STT/TTS und Ollama für die eingeschränkte Antwortauswahl. | Für die Tür denselben Besuch weiterführen. Die Audioausgabe geht heute über `DoorVisit.publish` an die initiierende Station. Bei Übernahme muss der Audiokanal exklusiv wechseln. Bei G.711 muss ein Telefonadapter die Audiodaten zu Mono-PCM mit 16 kHz für den [Transcriber](../custom_components/chatassistant/transcription.py) wandeln und die TTS-Ausgabe für die Leitung zurückwandeln. Ein normaler Assist-Dialog braucht eine eigene Rechteprüfung. |
| [Messenger](../custom_components/chatassistant/messenger/base.py) abstrahiert mehrere Anbieter. K1 bindet `DoorChat` an einen Telegram-Dialog und sperrt diesen Pfad bei aktivem lokalem Archiv. | Dieselbe Bindung und die vorhandenen Freigaben respektieren. Keine automatische Weiterleitung von Telefontranskripten. Nach Gesprächsübernahme dürfen verspätete Chatantworten nicht mehr an der Tür erklingen. |

### „Festnetz ohne App“ (bc50464a)

[#315](https://github.com/nukleuz80/ha_chatassistant/issues/315) nennt diesen
Backlog-Punkt. Im [deutschen Backlog](../BACKLOG_de.md) des geprüften Stands
ist der genaue Wortlaut nicht auffindbar. Die Kennung ließ sich auch als
Commit nicht auflösen. Für die Planung sind zwei Ziele zu unterscheiden.

* **Ohne offene Karte** kann eine interne Nebenstelle mit der bestehenden
  Telefon-App funktionieren, sobald Asterisk den Anruf eigenständig annimmt
  und Audio an Assist übergibt. Heute wartet der Wählplan bei fehlenden
  Kartenkontakten auf deren Anmeldung.
* **Ohne Telefon-App** könnte ein direkt wählendes SIP-Telefon den untersuchten
  Server im LAN erreichen. Das deckt nur eingehende Direktanrufe ab. Für die
  [bestehende Festnetzfunktion](../wiki/Festnetz-ueber-die-FRITZBox.md)
  müssten Registrierung samt Erneuerung, ausgehende Wahl, Vermittlung
  zwischen SIP/RTP und WebRTC, Leitungswahl sowie die bisherigen AMI-Ereignisse
  anderweitig bereitstehen. Dafür zuerst eine gepflegte SIP-Bibliothek und
  deren Plattformunterstützung bewerten. Der Aufwand für einen vollständigen
  Ersatz ist unabhängig vom Assist-Pilotprojekt groß.

## Entscheidung und Aufwand

S steht für eine isolierte Änderung mit Tests, M für mehrere zusammenhängende
Bausteine, L für eine neue Medien- oder Systemgrenze mit Integrationstests.

| Gegenstand | Entscheidung | Aufwand | Begründung |
|---|---|:---:|---|
| Simuliertes Telefon und reproduzierbare Rufabläufe | übernehmen | S | Die Idee lässt sich mit synthetischen Rufereignissen für den Adapter prüfen. |
| Phasen pro Gespräch und Abbruch bei Übernahme | übernehmen | S | Der Ablauf passt zu K1 und macht verspätete Antworten prüfbar. |
| DTMF-Menü mit Ansage, Frist und Wiederholung | anpassen | M | Asterisk wertet die Telefonereignisse aus. HA akzeptiert nur freigegebene Befehle im aktiven Gespräch. |
| Audiopuffer, Wiedergabefortschritt und Unterbrechung | anpassen | L | Lokale Assist-Komponenten brauchen PCM, eine Rückrichtung und zuverlässigen Wiedergabestopp. |
| Admin-Konfiguration | anpassen | M | Leitung, Rechte und lokale Pipeline in bestehende Optionen einfügen. Ein zweites Panel würde Einstellungen verdoppeln. |
| Eigener UDP-Server als Asterisk-Ersatz | nicht übernehmen | L | Fehlende Client- und WebRTC-Funktionen sowie dauerhaft zusätzlicher Protokollaufwand. |
| OpenAI-Profile mit Hauszugriff und Nachlauf | nicht übernehmen | L | Externe Audioübertragung und weiterlaufende Befehle widersprechen den Vorgaben für den lokalen Pilotversuch. |
| Busdaten und Debug-Transkripte | nicht übernehmen | S | Technische Statuscodes reichen für die Fehlersuche. |

**Lizenz.** Diese Analyse übernimmt keinen Fremdcode. Bei Übernahme von Code
oder wesentlichen Teilen einschließlich Tests den Copyright-Vermerk
„Copyright (c) 2026 Luis“ und den vollständigen
[MIT-Lizenztext](https://github.com/Luisnator/HA_SIP_Service/blob/13dc33b4c0d942d11a08d85064c65607eda0b500/LICENSE)
mitliefern. Quelle, Stand und betroffene Dateien für die Zuordnung festhalten.

## Vorschläge für Folge-Issues

1. **Interne Assist-Nebenstelle und Medienweg nachweisen (L).** Eine
   dedizierte interne Route in Asterisk einrichten und einen lokalen,
   authentifizierten Audiokanal zur Integration erproben. Vorbedingung ist
   eine verlässliche Trennung von internen und externen Rufen. Falls die
   FRITZ!Box beide gleich signalisiert, bleibt die Route gesperrt.
   Abnahme mit synthetischen Rufen für zwei Leitungen, beidseitigem Testton
   ohne offene Karte, unverändertem normalen Klingeln und Freigabe aller
   Ressourcen bei Auflegen, Zeitüberschreitung und Reload.
2. **HA anrufen und mit lokalem Assist sprechen (M nach 1).** Nach
   Authentifizierung und Hinweis eine kurze Frage verarbeiten und die Antwort
   nur am Hörer ausgeben. Zunächst einen lokalen Agenten ohne Werkzeuge
   zulassen. Fehlende lokale Engine beendet den Versuch ohne Cloud-Ausweichweg.
   Abnahme mit zwei aufeinanderfolgenden Fragen, Unterbrechung während TTS,
   Auflegen während STT und Prüfung auf inhaltsfreie Logs und Ereignisse.
3. **DTMF-Kurzbefehle für die Nebenstelle (M nach 1).** Mit einem
   freigegebenen Statusabruf beginnen. Ungültige, unvollständige und
   abgelaufene Eingaben bleiben wirkungslos. Doppelte Pakete lösen genau
   eine Abfrage aus. Nach wiederholter falscher PIN greift eine Sperre auch
   beim nächsten Anruf. Türöffnen und beliebige Dienstnamen bleiben gesperrt.
4. **K1-Besuch am Festnetz übernehmen (L nach 1, auf [#317](https://github.com/nukleuz80/ha_chatassistant/pull/317) aufbauen).**
   Der nach dem geprüften Stand in beta aufgenommene PR #317 ergänzt
   unter anderem das Gegensprechen. Für den Festnetzweg zusätzlich eine
   fest konfigurierte interne Nebenstelle bei aktivem Besuch anrufen.
   Erst nach bestätigter Annahme durch den berechtigten Bewohner die
   Tür-Audioverbindung übergeben. Im Test mit gleichzeitiger Kartenannahme
   gewinnt genau eine Seite. K1-Ausgabe und wartende Messenger-Antworten
   stoppen vor dem Verbinden. Bei Besetzt oder Zeitablauf bleibt der
   bestehende Besuch bedienbar.
5. **Festnetz ohne Telefon-App getrennt untersuchen (M für die Studie).**
   Den gewünschten Funktionsumfang von bc50464a klären und Direktanruf,
   FRITZ!Box-Nebenstelle und vollständige Kartentelefonie getrennt bewerten.
   Als Ergebnis für jede Variante Anmeldung, Medien, Wartungsaufwand,
   unterstützte HA-Plattformen und verbleibende Funktionslücken belegen.
