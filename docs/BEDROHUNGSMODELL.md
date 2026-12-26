# Bedrohungsmodell

[English](THREAT_MODEL.md) · [Datenflüsse](DATENFLUSS.md) · [Sicherheitslücke privat melden](../SECURITY.md)

Stand 1.0.0-rc.23. Das Dokument beschreibt, wovor ChatAssistant schützen soll, wem es vertraut und welche Risiken bewusst bleiben. Jede Schutzregel nennt den Code und den Test, der sie prüft. Prüfer mit eigener KI können so gezielt nachsehen, ob Behauptung und Code zusammenpassen.

## Was geschützt wird

- **Gesprächsinhalte:** Ton, Bild, Untertitel, Chat und gespeicherte Protokolle.
- **Messenger-Konten:** Sitzungen von Telegram, WhatsApp (WAHA), Signal, Matrix und Discord. Wer sie hat, kann im Namen des Haushalts schreiben.
- **Geheimnisse:** Verbindungsgeheimnisse von Freunden, TURN-Schlüssel, Einladungscodes, Raum-Codes.
- **Steuerung im Haus:** Türöffner, Kameras, Babyphone, Durchsagen.
- **Wer wann zu Hause ist:** Anwesenheit, Anrufzeiten, Online-Status.

## Wem vertraut wird

| Rolle | Darf | Darf nicht |
|---|---|---|
| HA-Admin | alles einrichten, alle gemeinsamen Daten sehen | private Kontakte anderer Konten sehen |
| HA-Benutzer ohne Admin | eigene Stationen, eigene private Freunde, freigegebene Kinder-Kontakte | Messenger-Konten, Einstellungen, fremde Stationen, Protokolle anderer |
| Gekoppeltes Haus (Freund) | Anrufe und Signale mit eigenem Geheimnis, Chat, freigegebene Untertitel, Großeltern-Meldungscodes | Einstellungen, Entitäten oder Daten des anderen Hauses lesen |
| Raum-Partner (Raum-Code) | Anruf und Chat im Raum | etwas außerhalb des Raums |
| Sprachsatellit (ohne Anmeldung) | was Assist für alle erlaubt, z. B. Messenger per Sprache, wenn eingeschaltet | getippte Assist-Befehle mit den Rechten eines anderen Benutzers |
| Besucher mit QR-Klingelschild | klingeln, nach dem Annehmen sprechen, eine Nachricht hinterlassen | Tür öffnen, Aktionen in HA auslösen, Namen oder Anwesenheit der Bewohner erfahren |
| Fremde im Internet | nichts | jede Schnittstelle ohne gültiges Geheimnis |

**Nicht im Schutzumfang:** ein kompromittiertes HA, ein Angreifer mit Admin-Konto oder Dateizugriff, Schwachstellen in HA selbst, im Browser oder bei Messenger-Anbietern. Wer HA besitzt, kann alles lesen, was HA speichert. Strikte Chat-Verschlüsselung schützt nur Einzelchats vor einem neugierigen HA-Server.

## Vertrauensgrenzen und Schutz

| Grenze | Angriff | Schutz | Beleg |
|---|---|---|---|
| Internet → `/api/chatassistant/remote_signal` | Signale fälschen, Geheimnis raten | Geheimnis pro Freund, Vergleich in konstanter Zeit, IP-Sperre von HA bei Fehlversuchen, Felder werden geprüft, aus bei abgeschalteter Fernverbindung | [views](../custom_components/chatassistant/views.py) · [test_view_errors](../tests/ha/test_view_errors.py) · [test_live_remote_payload](../tests/ha/test_live_remote_payload.py) |
| Freund → eigene Aktionen | Aktionen, die nur das eigene Haus auslösen darf | Liste erlaubter Aktionen pro Herkunft, Großeltern-Alarm nur vom gewählten Freund und nur bekannte Codes | [remote_link](../custom_components/chatassistant/session/remote_link.py) · [test_friend_boundaries](../tests/ha/test_friend_boundaries.py) · [test_family_alerts](../tests/ha/test_family_alerts.py) |
| Besucher → QR-Klingel (`/api/chatassistant/door/…`, ohne Konto) | Code raten, Dauerklingeln, Anwesenheit ausforschen, Inhalte einschleusen, Netz des Hauses ausspähen | Ab Werk aus. Zufälliger Code mit 128 Bit, falscher, pausierter und ausgeschalteter Code antworten gleich. Feste Liste von sechs Aktionen, Größen- und Formatprüfung, strenge Inhaltsrichtlinie. 3 Klingelversuche in 10 Minuten pro Adresse und 10 pro Stunde und Schild, bei erreichter Schildgrenze ein Hinweis an den Haushalt. Bis zum Annehmen sieht der Besucher immer dasselbe, auch bei „Nicht stören“, Lautlos und Ablehnen. Kein Türöffner und kein Dienstaufruf. Adressen aus dem Heimnetz werden entfernt, mit TURN-Server auch die öffentliche, und die Karte verbindet sich dann nur über ihn. TURN-Zugangsdaten gehen nie an Besucher. | [door_view](../custom_components/chatassistant/door_view.py) · [door_sign](../custom_components/chatassistant/door_sign.py) · [Kartenmodul](../custom_components/chatassistant/cards/door-sign.mjs) · [test_door_sign](../tests/ha/test_door_sign.py) |
| Tablet an der Tür → Klingelknopf in der Karte | Dauerklingeln, Tür vom Tablet draußen öffnen | Ab Werk aus. Nur angemeldete Benutzer mit Leserecht auf die Kamera, ein Klingeln in zehn Sekunden. Das klingelnde Gerät bekommt kein Klingelfenster, und der Server lehnt „Tür öffnen“ von ihm ab, solange es klingelt. Skript und Schloss verlangen immer das Bedienrecht des HA-Kontos. Ein Tablet draußen braucht deshalb ein eigenes Konto ohne dieses Recht. | [calls](../custom_components/chatassistant/ws/calls.py) · [test_doorbell_setup](../tests/ha/test_doorbell_setup.py) |
| Anrufer → Telefon-Türsteher | der KI Anweisungen geben, Kosten oder Dauerbelegung verursachen, sich als Bekannter ausgeben, Inhalte einschleusen | Ab Werk aus. Nur eine KI ohne Gerätesteuerung und ohne Gedächtnis, das Gesagte gilt als Inhalt. Aus ihrer Antwort zählen nur feste Felder, gekürzt und ohne Steuerzeichen. Gesprochen werden nur feste Sätze, nie Text der KI. Ein Anruf zur Zeit, höchstens 20 in 24 Stunden, gut 2 Minuten je Anruf. Ton nur über `127.0.0.1` mit einmaligem Schlüssel. Ein laufendes Gespräch kann er nicht übernehmen. | [phone_guard](../custom_components/chatassistant/phone_guard.py) · [run.sh](../addon/telefon/run.sh) · [test_phone_guard](../tests/ha/test_phone_guard.py) |
| Karte → WebSocket | fremde Station abmelden, `sender_id` fälschen | Befehle nur für Stationen, die auf derselben Verbindung angemeldet sind; Admin-Prüfung für Einstellungen und Messenger | [websocket](../custom_components/chatassistant/websocket.py) · [test_station_permissions](../tests/ha/test_station_permissions.py) · [test_websocket_commands](../tests/ha/test_websocket_commands.py) |
| Elterngerät → Babyphone | nach Standby fremde Freigabe übernehmen, Alarm-Link weitergeben oder durch Dauersprechen die Weinerkennung stilllegen | Wiederaufnahme nur für dieselbe lokale Station am angemeldeten WebSocket und dasselbe HA-Konto. Die Karte speichert das Zuschauertoken lokal. Der Link enthält nur eine Sitzungskennung. Push nur nach Auswahl einer eindeutig eigenen Mobile-App. Entfernen und Senderstopp widerrufen den Zugriff. Ein ausgefallener Sender darf höchstens 12 Stunden lang weitermachen, nur mit demselben Token und Konto; bewusst gestoppte Sitzungen kommen nie zurück. Das Sprechrecht vergibt und beendet HA: nur an ein verbundenes, freigegebenes Gerät, höchstens 60 Sekunden, danach 5 Sekunden Pause. | [babyphone](../custom_components/chatassistant/babyphone.py) · [test_babyphone](../tests/ha/test_babyphone.py) · [Node](../tests/test_babyphone.js) |
| Babyphone-App → WebSocket | sich als Kamera ausgeben, falsche Alarme senden, unbefugt mithören | Befehl `babyphone_server` nur für Admin-Konten (die App meldet sich über den Supervisor an). Eine Quelle gehört der Verbindung, die sie angemeldet hat, und endet mit ihr. Felder und Mindestwerte werden geprüft, Adressen von Kameras nicht angenommen. Zuhören darf nur die eingetragene Station mit dem eingetragenen HA-Konto. Das Bild verlangt Leserechte auf die Kamera. | [websocket](../custom_components/chatassistant/websocket.py) · [babyphone](../custom_components/chatassistant/babyphone.py) · [test_babyphone_server](../tests/ha/test_babyphone_server.py) |
| Nicht-Admin → Messenger | Konto des Haushalts lesen oder nutzen | eigene, stark begrenzte Kinder-Schnittstelle, Freigaben bei jedem Aufruf neu geprüft | [websocket_messenger](../custom_components/chatassistant/websocket_messenger.py) · [test_child_messenger](../tests/ha/test_child_messenger.py) |
| Kind → Kontakt | Kontakte mit Nachrichten überfluten | Grenze pro Kind und Kontakt, ab Werk 20 in 10 Minuten und 200 in 24 Stunden. Sie gilt auch bei gleichzeitigen Aufrufen. Der Hinweis in HA enthält keinen Nachrichtentext. | [messenger](../custom_components/chatassistant/messenger/__init__.py) · [test_child_messenger](../tests/ha/test_child_messenger.py) |
| Nicht-Admin → Assist | Kinder-Sperre über „Messenger per Sprache“ umgehen | getippte Eingaben nur für Admins, offene Rückfragen getrennt nach Benutzer und Gerät | [voice_messenger](../custom_components/chatassistant/voice_messenger.py) · [test_voice_messenger](../tests/ha/test_voice_messenger.py) |
| Benutzer → Protokolle | Gespräche anderer lesen | Suche und Anzeige nur für Beteiligte bzw. Admins | [services](../custom_components/chatassistant/services.py) · [test_search_transcripts](../tests/ha/test_search_transcripts.py) |
| Handy → Durchsage-Antwort | Antwort für jemand anderen abgeben | nur der Besitzer des Handys zählt, jede Person einmal | [services](../custom_components/chatassistant/services.py) · [test_announce_with_replies](../tests/ha/test_announce_with_replies.py) |
| Nachricht → Karte | Skript über Namen, Links oder Bilder einschleusen | Text wird maskiert, Bild-URLs geprüft | [Karte](../custom_components/chatassistant/cards/chatassistant-card.js) · Node-Tests in `tests/*.js` |
| Medien-Download | Dateien ohne Anmeldung abrufen | signierte, zeitlich begrenzte Links | [views](../custom_components/chatassistant/views.py) · [test_live_call_media](../tests/ha/test_live_call_media.py) |
| Diagnose-Datei | Geheimnisse beim Weitergeben verraten | nur geprüfte Ein/Aus-Schalter | [diagnostics](../custom_components/chatassistant/diagnostics.py) · [Prüfung](SECURITY_AUDIT.md) |

## Bewusst in Kauf genommen

- **Sprachsatelliten haben keine Anmeldung.** Wer „Messenger per Sprache“ einschaltet, erlaubt jedem im Raum mit dem Satelliten das Vorlesen und Senden. Deshalb ist die Funktion ab Werk aus und fragt vor dem Senden nach.
- **Raum-Vermittlung über `0.peerjs.com`.** Namen, Schlüssel und Verbindungsdaten laufen über einen fremden Server, Medien nicht.
- **Haus-Durchsage nutzt interne Daten der Mobile-App-Integration**, um Handy und Besitzer zuzuordnen. Ändert HA das, fällt die Zuordnung aus. Sie wird dadurch nicht offener.
- **Signal-App ohne eigenes Passwort** (siehe BACKLOG): andere Apps im internen Netz von HA könnten sie erreichen.
- **Die Zähler des Kinder-Messengers liegen im Arbeitsspeicher.** Nach einem Neustart von HA beginnen sie neu. Ein Admin kann die Grenzen mit 0 abschalten.
- **Gesichter lassen sich mit einem Foto vortäuschen.** Der Türassistent begrüßt dann die falsche Person mit einem bekannten Namen und meldet ihn aufs Handy. Wegen eines Gesichts öffnet er nie die Tür und gibt keine Ablage frei, das entscheiden die Bewohner.
- **Rufnummern lassen sich fälschen.** Wer die Nummer eines Kontakts vortäuscht, wird vom Telefon-Türsteher nicht abgefangen, es klingelt dann wie bisher. Die Tagesgrenze liegt im Arbeitsspeicher und beginnt nach einem Neustart neu.
- **QR-Klingel macht die HA-Adresse sichtbar.** Der QR-Code enthält sie, also findet jeder mit dem Schild auch die Anmeldeseite. Empfohlen ist die Zwei-Faktor-Anmeldung für alle Konten.
- **QR-Klingel ohne TURN-Server** zeigt dem Besucher nach dem Annehmen die öffentliche IP-Adresse der Station. Hinter manchen Proxys und bei Nabu Casa sieht HA nicht die Adresse des Besuchers. Dann gilt nur die Grenze pro Schild.

## Laufende Prüfung

- CI auf jedem Push: CodeQL, Bandit, pip-audit (Manifest), mypy strikt, Ruff, Hassfest, HACS, Node- und HA-Tests ([ci.yml](../.github/workflows/ci.yml)).
- Dependabot und Secret-Scanning auf GitHub.
- Vor jeder Version: neue WebSocket-Befehle, HTTP-Views, Dienste und Freundes-Aktionen gegen diese Tabelle prüfen. Neue Grenze → neue Zeile mit Test.
- Zuletzt vom Projekt selbst geprüft: alle Schnittstellen bis 1.0.0-rc.19 (22.12.2026). Ein Fund wurde behoben: getippte Assist-Befehle von Nicht-Admins.
- Eine externe Prüfung hat noch nicht stattgefunden. Sie ist nach 1.0.0 geplant.
