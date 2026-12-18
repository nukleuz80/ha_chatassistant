# Chat Server als Vorbild für ChatAssistant

**Empfehlung für [#316](https://github.com/nukleuz80/ha_chatassistant/issues/316)**

Zuerst die Zustellung nach einem Konferenzaustritt testen. Den größten direkten
Nutzen für die Karte hat anschließend ein Suchsprung, der auch die Antworten
nach dem Treffer zeigt. Dafür lässt sich die vorhandene
Messenger-Suche um eine lokale Kontextabfrage erweitern. Ein zusätzlicher Chat-Server
würde eine zweite Benutzerverwaltung und einen weiteren Nachrichtenbestand
ins Haus bringen.

Verglichen wurden [Chat Server 0.48.1, Stand 5cd9ea0](https://github.com/gregorwolf1973/chat-server-addon/tree/5cd9ea0a3d60fbb5e5692063fae1e90458c5122b)
und [ChatAssistant beta, Stand 8ff3400](https://github.com/nukleuz80/ha_chatassistant/tree/8ff34007f89ee0e68decd4aa1674b30c50f66d12).
Die Prüfung des Fremdprojekts war rein statisch. Weder Server noch Build,
Tests, Konten oder externe Dienste wurden dort ausprobiert.

Die [MIT-Lizenz](https://github.com/gregorwolf1973/chat-server-addon/blob/5cd9ea0a3d60fbb5e5692063fae1e90458c5122b/LICENSE)
erlaubt Änderungen und Weitergabe. Bei Kopien oder wesentlichen Teilen müssen
Urheberrechts- und Erlaubnisvermerk erhalten bleiben. Für mitgelieferte
Drittbibliotheken und Grafiken wären deren eigene Bedingungen zu prüfen.
Diese Analyse übernimmt ausschließlich Ideen.

## Wie eine Nachricht durch Chat Server läuft

Die Funktionsnamen beziehen sich auf
[chat_server/app/server.py](https://github.com/gregorwolf1973/chat-server-addon/blob/5cd9ea0a3d60fbb5e5692063fae1e90458c5122b/chat_server/app/server.py).
Die Browserseite besteht aus Flask-Templates, JavaScript und lokal ausgelieferten
Bibliotheken, darunter Socket.IO und Leaflet.

1. **Anmelden und Raum öffnen.** Flask 3.0.3 liefert Seiten und HTTP-APIs.
   Eigene Konten verwenden Werkzeug-Passworthashes. Neue Anträge warten auf
   Freigabe. Login-Versuche sind begrenzt. `session_user` prüft Kontostatus
   in der Datenbank und vergleicht die Passwortversion mit dem signierten Cookie.
   `on_connect` prüft beides erneut und ordnet die Verbindung dem Benutzer
   und seinen Räumen zu. Flask-SocketIO 5.3.6 nutzt Python-SocketIO,
   Engine.IO und simple-websocket im Threadbetrieb. Der Browser beginnt mit
   HTTP-Long-Polling und wechselt nach Möglichkeit zu WebSocket.
2. **Schreiben und lesen.** `on_send` prüft aktive Mitgliedschaft, Eigentum
   am Anhang und Raumbezug des Zitats. SQLite speichert Nachricht und
   Lesestand vor dem Versand an den Socket.IO-Raum. Die Bestätigung geht
   an den Absender. `api_suche` begrenzt Text- und Dateinamensuche auf
   Mitgliedschaften und schließt gelöschte Nachrichten aus. `api_messages`
   lädt mit `um` beide Seiten eines Treffers in chronologischer Reihenfolge.
3. **Anhänge.** `api_upload` trennt zufällige Speichernamen von bereinigten
   Dateinamen. Das Standardlimit beträgt 25 MB pro Anfrage. `api_file`
   prüft Eigentum oder Zugriff über Raum, Termin, Tipp oder Galerie.
   Eine Positivliste begrenzt die Inline-Anzeige auch beim Abruf alter Dateien.
   Download-Zwang, eigene Content Security Policy und `nosniff` ergänzen
   sich. Der gemeldete MIME-Typ bleibt eine Clientangabe. Sprachdauer und
   gemeinsame Albumkennung sind Metadaten einzelner Nachrichten.
4. **Benachrichtigen.** Für abonnierte, abwesende und nicht stummgeschaltete
   Empfänger sendet `on_send` bis zu 180 Zeichen Vorschau über
   `pywebpush` mit VAPID. `push_to_users` entfernt abgelaufene Abos bei
   HTTP 404/410. Der Service Worker in `static/sw.js` öffnet beim Antippen
   den Raum. Die Vorschau kann auf dem Sperrbildschirm stehen. Die
   Empfängerauswahl variiert je Aufrufer. Bei Umfragen prüft
   `api_create_poll` die Abwesenheit, lässt aber den Stummfilter aus.
5. **Anrufen.** `on_anruf_signal` prüft die Teilnahme beider Konten am
   Anruf und leitet Signale weiter. Die Browser bauen WebRTC-Verbindungen
   auf, bei Bedarf über TURN. Ein externer STUN-Dienst ist voreingestellt.
   Laut `STUN_SERVER` greift auch bei leerem Wert der externe Standard.
   Erst ein expliziter Abschaltwert wie `off` deaktiviert ihn.

### Speicherung und Betrieb

`init_db`, `migrate` und `db` verwalten SQLite unter `/data` mit
Schema-Erweiterungen und WAL. Konten, Mitgliedschaften, Nachrichten und
Push-Abos überstehen einen Neustart. Präsenz und Anrufe liegen im
Prozessspeicher. Der Server kann Nachrichten im Klartext lesen und durchsuchen.
Die Markierung als gelöscht kann den Text in der Datenbank belassen.
Die zeitgesteuerte Bereinigung ist ab Werk aus. `alt_aufraeumen` entfernt
alte Nachrichten und prüft über `datei_aufraeumen` auch Verweise aus
Terminen, Tipps und Galerie. Ein Upload, der nie an einer Nachricht hing,
wird von diesem Durchlauf nicht erfasst.

[Konfiguration und Build](https://github.com/gregorwolf1973/chat-server-addon/tree/5cd9ea0a3d60fbb5e5692063fae1e90458c5122b/chat_server)
folgen in wesentlichen Punkten dem HA-App-Aufbau. Es gibt `repository.yaml`,
Optionsschema, Bashio-Start, HA-Basisabbilder für amd64 und aarch64 sowie
vorgebaute GHCR-Images. `ReverseProxied` berücksichtigt den Ingress-Pfad
auch für Socket.IO. Für Automationen akzeptiert `/api/notify` ein
rotierbares Token im Authorization-Header, vergleicht es mit
`secrets.compare_digest` und weist die Übergabe per URL zurück.

Nach der [HA-Konfigurationsreferenz](https://contributors.home-assistant.io/apps/reference/configuration/)
ist die feste Portzuordnung zusätzlich zu Ingress eine aktive Freigabe am
Host. Beide Zugänge verwenden Port 8099 im Container. Ein Watchdog fehlt.
`backup_exclude` nennt `uploads`. Beim Wiederherstellen können daher
Nachrichten und Dateiverweise ohne Dateien zurückkehren. Ein Restore-Test
müsste die tatsächliche Wirkung des Ausschlusses und die Anzeige fehlender
Medien prüfen. Eine vollständige Supervisor-Abnahme steht aus.

## Sicherheit und Wartbarkeit

| Priorität | Beobachtung im geprüften Stand | Konsequenz für ChatAssistant |
|---|---|---|
| Hoch | [Registrierung](https://github.com/gregorwolf1973/chat-server-addon/blob/5cd9ea0a3d60fbb5e5692063fae1e90458c5122b/chat_server/app/server.py#L1479) sendet `user_pending` ohne Empfängerbegrenzung. `user_payload` enthält auch E-Mail, Telefon und Notiz. Erst `static/app.js` prüft in Zeile 817 die Adminrolle. | Schon serverseitig auf Berechtigte begrenzen. Für einen Hinweis genügt die Zahl offener Anträge. Auch unsichtbare Ereignisse im Test erfassen. |
| Hoch | [Raumaustritt](https://github.com/gregorwolf1973/chat-server-addon/blob/5cd9ea0a3d60fbb5e5692063fae1e90458c5122b/chat_server/app/server.py#L1912-L1935) entfernt die Datenbankmitgliedschaft. Für bestehende Verbindungen ist kein Verlassen des Socket.IO-Raums erkennbar. `raumVerlassen` aktualisiert die Oberfläche. `on_send` verteilt weiter an den Raum. | Bis zur Neuverbindung könnten ausgeschiedene Geräte weitere Nachrichten empfangen. Alle Verbindungen berücksichtigen und nach Austritt auch den Empfang testen. |
| Hoch | `config.yaml` enthält ein festes Startpasswort. `init_db` verwendet es beim ersten Anlegen. Spätere Optionsänderungen ersetzen es nicht. Der Direktzugang läuft mit `allow_unsafe_werkzeug=True` und ohne Secure-Attribut am Sitzungscookie. | Hostports geschlossen lassen. Für einen separaten Dienst individuelle Erstzugänge und geschützten Transport vorsehen. |
| Mittel | HttpOnly, SameSite=Lax und ein CSP-Nonce schützen die Oberfläche. Bei offenem Socket.IO-CORS vergleicht `_gleiche_herkunft` Host und Port, akzeptiert aber eine fehlende Origin. Die CSP erlaubt beliebige einbettende Seiten. | Die tatsächlich erlaubten Einbettungen und Ursprünge je Zugang festlegen. HA-Berechtigungen bei jeder Zustellung beachten. |

Das sind Befunde aus dem Code. Eine Ausnutzung oder tatsächliche Zustellung
an unberechtigte Geräte wurde nicht praktisch geprüft.

Die benannten Hilfsfunktionen, parametrisierten SQL-Abfragen und Kommentare
machen einzelne Abläufe nachvollziehbar. In 6.105 Zeilen Python und 6.627
Zeilen `static/app.js` teilen sich Chat, Spiele, Termine und Verwaltung
jedoch viel Zustand. Abweichende Stummfilter zeigen den Wartungsaufwand.
Ein eigener Hintergrundthread pro Push-Auftrag bietet keine zentrale
Lastbegrenzung. Auch die Protokollierung sollte enger ausfallen.
`register_page` protokolliert den Benutzernamen und `push_to_users`
übernimmt Ausnahmetexte direkt. Bei uns gehören nur erforderliche
Statusangaben und über `privacy.redact_sensitive_text` bereinigte Fehler
ins Log.

Die [21 Testskripte](https://github.com/gregorwolf1973/chat-server-addon/tree/5cd9ea0a3d60fbb5e5692063fae1e90458c5122b/tests)
sprechen HTTP und Socket.IO gegen jeweils frisch gestartete Server mit
leerem Datenverzeichnis. Besonders nützlich sind die Negativfälle zu
Dateirechten und MIME-Typen in `test_security.py` sowie die getrennten
Reihen für Suche, Anrufe und Bereinigung. Der Workflow
`.github/workflows/builder.yaml` baut beide Architekturen. Das Dockerfile
prüft Python-Syntax und statische Dateien. Ein Lauf der Testskripte ist
dort nicht eingerichtet.

## Abgleich mit ChatAssistant

| Bereich | Was wir bereits haben | Was Chat Server ergänzt oder anders löst |
|---|---|---|
| Hausfunk und Chat | `session/calls.py` und `session/conference.py` verbinden Stationen für Anrufe, Rundruf und Hauskonferenzen. Der Direktchat unterstützt Medien, Sprachnachrichten und Reaktionen. `direct_chat_store.py` hält optional verschlüsselte Verläufe mit bis zu 200 Nachrichten pro Thread. | Dauerhafte Gruppen mit Lesestand je Mitglied, Abstimmungen und Terminzusagen bleiben auch nach dem Anruf bestehen. Ein entsprechender Hausgruppenchat bräuchte Regeln für Schlüsselwechsel und historische Sichtbarkeit. |
| Freunde und Räume | `friends.py` unterscheidet persönliche oder geteilte HA-Freundschaften mit Einmal-Einladung und eigenem Geheimnis von gespeicherten Broker-Raumcodes. `friend_conference.py` verwaltet Gäste, Aliasnamen und Signale zwischen Installationen. | Freundschaften entstehen durch Anfrage und Bestätigung zwischen Konten desselben Servers. Jedes Gruppenmitglied kann weitere Konten hinzufügen. Der Verlauf prüft die heutige Mitgliedschaft ohne Beitrittsgrenze. Ein Raumcode bei uns sollte keinen rückwirkenden Archivzugriff gewähren. |
| Messenger | Der Hub in `messenger/` bündelt Telegram, WhatsApp, Signal, Discord und Matrix. `media.py` konvertiert Sprache je Dienst. `archive.py` bietet bereits SQLite, Aufbewahrungsfrist und Import. `websocket_messenger.py` vereint Live- und Archivsuche. | Chat Server kontrolliert alle Nachrichten selbst. Dadurch kann er Kontext und Alben einheitlich liefern. Seine HA-Bot-API deckt keinen bidirektionalen Austausch mit diesen Messengern ab. |
| Lokale Apps | `addon/waha` und `addon/signal` koppeln externe Konten über lokale APIs. Beide haben Watchdogs und standardmäßig geschlossene Hostports. WAHA sieht einen API-Schlüssel vor, die Signal-API hat keinen Passwortschutz. | Chat Server bietet eine eigenständige Weboberfläche mit eigenen Konten. Das wäre ein zusätzlicher Dienst neben den beiden Brücken und würde keine davon ersetzen. |
| Karte und Push | `cards/chatassistant-card.js` bietet Galerie, globale Suche, Trefferfokus und je nach Modul Umfragen. `_jumpTo` lädt bei fehlendem Treffer über `before` bis zu 40 Nachrichten. `mute_store.py` kennt persönliche Stummschaltungen. `push.py` bietet Companion-Anrufaktionen und Rückruf. | Das zweiseitige Trefferfenster zeigt unmittelbar die Reaktion auf eine Nachricht. Ein Bildraster im Verlauf ergänzt die Galerie. Browser-Push würde eine eigene Aboverwaltung und einen Service Worker erfordern. |

## Entscheidung und Aufwand

S steht für eine begrenzte Test- oder Detailänderung, M für das Zusammenspiel
mehrerer Komponenten, L für einen neuen Dienst oder ein neues Rechte- und
Speichermodell. Die Größen schätzen den Aufwand einer Umsetzung.

| Entscheidung | Gegenstand | Begründung | Aufwand |
|---|---|---|---|
| übernehmen | Mehrbenutzertests mit positiven und negativen Empfängern | Prüft die tatsächlich zugestellten Ereignisse über das Ende der Teilnahme hinaus. | S |
| anpassen | Kontext vor und nach Archivtreffern | Lokal zuverlässig umsetzbar. Live-Dienste behalten ihre eigenen Cursor. | M |
| anpassen | Bildalben in der Karte | Gemeinsame Anzeige spart Platz. Einzelne Antworten und Löschungen bleiben möglich. | M |
| anpassen | Einheitliche Stummprüfung | Einen gemeinsamen Empfängertest für verschiedene Nachrichtentypen verwenden. Anrufregeln getrennt halten. | S |
| nicht übernehmen | Zentraler Gruppenserver mit Klartextarchiv und eigener Anmeldung | Doppelte Identitäten, zusätzlicher Betrieb und geänderte Vertraulichkeit des Direktchats. | L |
| nicht übernehmen | Paralleler Web-Push mit Vorschau und externer STUN-Vorgabe | Companion deckt Anrufaktionen ab. Externe Dienste und Push-Inhalte müssen ab Werk aus bleiben. | M |

## Vorschläge für Folge-Issues

1. **S – Konferenzaustritt mit zwei Gästen absichern.** In
   `tests/ha/test_live_friend_conference.py` den bestehenden Austrittstest
   fortsetzen. Nach bestätigtem Austritt Chat und Untertitel senden. Nur der
   verbleibende Gast erhält sie. Verspätete Signale des ausgeschiedenen
   Gasts erreichen niemanden. Den Fall auch nach Entfernen der Freundschaft
   prüfen. Das ist eine Vorsorgeprüfung für ChatAssistant.
2. **M – Archivtreffer mit Antworten öffnen.** Für einen freigegebenen
   Messenger-Chat bis zu 20 ältere und 20 neuere Einträge sowie den Treffer
   laden. Gleiche Zeitstempel über eine stabile zweite Sortierung auflösen.
   Grenzen, gelöschte Treffer, fehlende Rechte und Chatwechsel während des
   Ladens testen. Die Karte behält Fokus, Hervorhebung und Rückkehr zur
   neuesten Nachricht. Ohne Archiv bleibt der bisherige Sprung erhalten.
3. **M – Bildserie im Messenger-Verlauf bündeln.** Zuerst ein Modul mit
   verlässlicher Gruppenkennung wählen. Nur Bilder desselben Chats und
   Absenders mit gleicher Kennung gruppieren. Ohne Kennung einzeln zeigen.
   Nachladen über Seitengrenzen, Löschen eines Bildes, Tastaturbedienung
   und Touch-Ziele ab 44 px prüfen. Für beide Kartenänderungen jeweils das
   Label `karte` vorsehen und die Issues nacheinander bearbeiten.
4. **S – Stummschaltung nach Nachrichtentyp testen.** Für zwei Benutzer
   mit unterschiedlicher Einstellung Text, Anhang und unterstützte Umfragen
   vergleichen. Befristete und dauerhafte Stummschaltung sowie Ablauf
   abdecken. Nur berechtigte Empfänger mit aktivierten Benachrichtigungen
   berücksichtigen. Keine Nachrichteninhalte in Logs oder Bus-Ereignissen.
