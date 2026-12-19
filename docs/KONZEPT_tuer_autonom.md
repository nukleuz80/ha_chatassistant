# Autonomer KI-Türassistent

Entscheidungsvorlage zu [#373](https://github.com/nukleuz80/ha_chatassistant/issues/373) · Machbarkeit und Zielbild · Basis `beta` · 19.12.2026

**Entscheidung vor dem Bau** — Autonom heißt, dass die Klingel selbst spricht und zuhört. HA führt das Gespräch bei geschlossener Karte, ohne Tablet oder Außenstation. Zuerst muss dieser Weg an den vorgesehenen Eufy-Geräten schnell und verständlich funktionieren. Bis dahin bleiben Editor und Gesprächslogik ein Offline-Entwurf. Wenn der Weg dauerhaft scheitert, entfällt gegebenenfalls das ganze Feature.

**Empfehlung für 3.0.0 am 01.01.2027** — Nur Machbarkeit untersuchen. Keine neue Automatik in den Release aufnehmen. Frühestens für 3.1 nach bestandener Abnahme einen kleinen, ab Werk ausgeschalteten Dialog planen. Eine Öffnung braucht später nach dem Ja am Innen-Echo die persönliche Bestätigung am entsperrten Handy.

## Phase 0 · Kann die Klingel ein Gespräch führen?

### Befund vom 19.12.2026

Lesende Bestandsaufnahme über eufy-security-ws 3.1.0, Schema 21. Alle vier Geräte melden über `device.get_commands` sowohl Start und Stopp des Livestreams als auch Start und Stopp von Talkback. Kein Stream wurde geöffnet. Es gibt noch **keine akustischen Messwerte**. Die Buchstaben unterscheiden die beiden Exemplare nur nach dem gelesenen Lautsprecherstatus. Für aktive Tests immer lokal die Seriennummer abgleichen.

| Gerät | Ampel und Bedeutung | Nächster Nachweis |
| --- | --- | --- |
| T8200 · 2K wired · FW 2.354 | 🟡 Eingeschränkt prüfbar. Zusätzlich `quick_response`. Mikrofon- und Lautsprecherstatus fehlen im Ergebnis. | Zuerst hier Klingeltaster, beide Tonrichtungen und Zeit bis zur Begrüßung prüfen. |
| T8134 A · FW 3.3.6.0 | 🟡 Eingeschränkt prüfbar. Mikrofon und Lautsprecher aktiv gemeldet. | Eigener Test für die SoloCam mit realem Klingelauslöser. Eine Bewegung allein darf kein Gespräch starten. |
| T8134 B · FW 3.3.6.0 | 🔴 Derzeit für Autonomie gesperrt. Mikrofon aktiv, Lautsprecher aus gemeldet. | Betreiber prüft die Einstellung. Erst nach bewusster Freigabe und neuer Abfrage separat testen. |
| T8410 | 🟡 Befehle vorhanden, beide Audiogeräte aktiv gemeldet. | Nur Vergleichsgerät. Kein Ersatz für die Abnahme der Türgeräte. |

Grün bedeutet, dass genau diese Kombination aus Gerät, Firmware, Auslöser und Zugriffspfad die Messreihe bestanden hat. Rot bezeichnet auch ein gesperrtes Profil, ohne einen dauerhaften Hardwaredefekt zu unterstellen. Nach Firmware- oder Treiberwechsel erneut testen.

### Welcher Weg trägt den Ton?

Die HA-Integration `eufy_security` 8.2.5 bietet im betrachteten Aufbau Livebild und feste Schnellantworten. Für freie Sprache ist der direkte WebSocket zur vorhandenen App der erste Kandidat. Die Probe benötigt keine zusätzlichen Eufy-Kontodaten. Den Zugang nur im vertrauenswürdigen Netz nutzen, ohne Portfreigabe. Die App hat weit mehr Rechte als für Audio nötig.

1. [Serverzustand](https://github.com/bropat/eufy-security-ws/blob/3.1.0/src/lib/state.ts) und [Befehlsverarbeitung](https://github.com/bropat/eufy-security-ws/blob/3.1.0/src/lib/device/message_handler.ts) erklären die Abfolge. `set_api_schema` und `start_listening` abonnieren nur WS-Ereignisse. Ab Schema 13 liefert der Zustand Seriennummern. Eigenschaften und Befehle getrennt abrufen. `device.talkback_audio_data` gehört zum WS-Protokoll ab Schema 13 und erscheint deshalb nicht als eigener Gerätebefehl.
2. [Client 4.1.0](https://github.com/bropat/eufy-security-client/blob/4.1.0/src/http/station.ts) verlangt einen laufenden P2P-Stream. Nach `device.start_livestream` auf `livestream started` warten. Wired Doorbell und eigenständige SoloCam nutzen den Sprechbefehl über das Doorbell-Payload. Bei einer über HomeBase gesteuerten SoloCam wechselt der Client den Befehl. Die tatsächliche Bindung pro Gerät festhalten.
3. [Weiterleitung der Audioereignisse](https://github.com/bropat/eufy-security-ws/blob/3.1.0/src/lib/forward.ts) liefert `livestream audio data` mit Gerätebezug, Buffer und Codec. Ob die Firmware Audio liefert, in welchem Format und mit welcher Rate, bleibt offen. Die Probe unterstützt AAC/AAC_LC mit ADTS-Rahmen. Die Probe liest Abtastrate und Kanalkonfiguration (1 für Mono) aus einem anfänglichen ADTS-Header. FFmpeg dekodiert auf 16 kHz, Mono, PCM16 für lokale STT. Diese Ausgaberate belegt keine Eingangsrate. Bei fehlenden Frames, AAC_ELD oder abweichender Rahmung den Decoder gesondert untersuchen.
4. Zum Sprechen `device.start_talkback`, auf `talkback started` warten, dann `device.talkback_audio_data` mit je einem ADTS-Rahmen als Byte-Liste. [Erfahrungsbericht zur T8210](https://github.com/bropat/eufy-security-client/issues/153) liefert den Versuchswert AAC-LC, mono, 16 kHz, 16 kbit/s, 1.024 Samples alle 64 ms. Für T8200 und T8134 ist das eine Hypothese. Nach dem letzten Rahmen `device.stop_talkback`, am Sitzungsende `device.stop_livestream`. Jeweils auf das passende Stopp-Ereignis warten. Einzelne Bestätigungen garantieren weder Wiedergabe noch vollständige Satzenden.
5. Derselbe WS-Server kann mehrere Zuschauer auf einem Livestream führen. Der Sprechkanal ist exklusiv und der Server hält einen gemeinsamen Talkback-Stream. Deshalb alle anderen Sprechclients ausschließen. Parallelität mit HA/go2rtc, App und gegebenenfalls HomeBase einzeln prüfen. Die Probe verweigert bereits laufende Streams. Für einen Konkurrenztest den Zuschauer erst nach der Probe starten und prüfen, ob er nach deren Ende weiterläuft. Bei Verlust von Bild, Ton oder Kontrolle abbrechen.
6. Der [Eufy-Client](https://github.com/bropat/eufy-security-client/tree/4.1.0) verwendet Cloud-Anmeldung und lokale oder entfernte P2P-Verbindungen. Ein WS im LAN garantiert keinen rein lokalen Medienweg. Anmeldung, kalten Verbindungsaufbau, Wiederverbindung und laufenden Stream bei fehlendem Internet getrennt bewerten. Bei ungeklärtem Datenweg keine Freigabe als rein lokale Funktion. Externe Verarbeitung erfordert eine bewusste Entscheidung.

### Probe durch den Betreiber

[Werkzeug](../tools/eufy_talkback_probe.py) außerhalb der HA-Installation in einer eigenen Umgebung ausführen. Python ab 3.11 und `websockets` ab 15, für Audio zusätzlich FFmpeg mit AAC-Unterstützung im Suchpfad. Geheimnisse lokal eingeben, keine Verbindungsdaten, Seriennummern, Mitschnitte oder Rohprotokolle veröffentlichen. Beispiel für Bash im Projektverzeichnis.

```bash
python3 -m venv .venv-probe
source .venv-probe/bin/activate
python -m pip install 'websockets>=15,<18' pytest
python -m pytest tools/test_eufy_talkback_probe.py -q
read -rs -p 'WS-URL der App eingeben ' EUFY_WS_URL
export EUFY_WS_URL
python tools/eufy_talkback_probe.py
```

Der letzte Aufruf liest nur. Er zeigt Modell, Firmware, verfügbare Schalter und relevante Befehle ohne Namen oder Seriennummern. Die laufende Nummer ist kein stabiler Geräteschlüssel. Zur Auswahl die Seriennummer am Gerät prüfen und den lesenden Aufruf mit gesetzter Variable wiederholen.

```bash
read -rs -p 'Seriennummer des Testgeräts eingeben ' EUFY_SERIAL
export EUFY_SERIAL
python tools/eufy_talkback_probe.py
```

**Aktive Einzeltests ausschließlich durch den Betreiber** in einem abgesprochenen Zeitfenster mit einwilligenden Testpersonen, ohne Passanten und konkurrierende Gespräche. Beide starten einen Kamera-Livestream. Bilddaten werden verworfen. Jeweils nur den gewünschten Befehl ausführen. Erst eine kurze leise lokale PCM-WAV testen, dann separat eine neutrale Antwort aufnehmen. Höchstens 30 Sekunden je Versuch. Bei Störung abbrechen und überprüfen, ob Stream und Talkback beendet sind, besonders nach Netzverlust.

```bash
python tools/eufy_talkback_probe.py --say begruessung.wav
python tools/eufy_talkback_probe.py --listen 6 --output antwort.wav
unset EUFY_SERIAL EUFY_WS_URL
```

Die WAV entsteht mit eingeschränkten Dateirechten und ohne Überschreiben. Nur lokal anhören, lokal transkribieren, Treffer zählen und die Datei unmittelbar löschen. Kein synchronisierter Ordner. Der separate Prüfmitschnitt ist eine Ausnahme zum späteren flüchtigen Betrieb. Fehler wie „Stream belegt“ oder fehlende Audiobefehle zuerst klären, niemals automatisch Schalter ändern.

### Stufe 2 · Zwei Ansagen in einem Livestream

**Stand nach [Stufe 1](https://github.com/nukleuz80/ha_chatassistant/issues/373)** — Bei der T8200 war Mono mit 16 kbit/s verzerrt. Stereo mit 64 kbit/s bei 16 kHz klang verständlich. Bei getrennten Aufrufen dauerte es nach der Frage 1,7–1,8 s bis zur Aufnahmebereitschaft. Das [Dialoglabor](../tools/eufy_dialog_lab.py) hält deshalb einen Stream über beide Ansagen und die Antwort. Es bereitet alle festen Sätze vor dem ersten Auslöser als AAC-LC/ADTS vor (Stereo, 16 kHz, 64 kbit/s, Faktor 1,5 und Limiter 0,95). Die Einzelprobe oben behält ihre alten Einstellungen.

**Nur beaufsichtigter Versuch durch den Betreiber.** Das Labor ist aktiv, auch mit `--manual`. Enter ersetzt nur den Klingeltaster. Einwilligung, freies Testfeld und Seriennummer wie oben prüfen. Keine weiteren Sprechclients zulassen. Das Labor öffnet keine Tür und benachrichtigt niemanden, auch wenn der Testsatz Hilfe ankündigt.

#### Vorbereitung und Aufruf

In der separaten Probe-Umgebung unter Linux mit FFmpeg die Zusatzpakete installieren. Die Tests erzeugen synthetische Töne und verwenden simulierte WebSockets und Sprachdienste. Sie brauchen keine Zugangsdaten.

```bash
python -m pip install numpy av
python -m pytest tools/test_eufy_dialog_lab.py -q
```

Für lokale Sprache zusätzlich `python -m pip install 'piper-tts>=1.9' faster-whisper`. Deutsche Piper-Stimme als ONNX mit zugehöriger `.onnx.json` und ein faster-whisper-Modell vorher lokal bereitstellen. `--model` nimmt einen Modellordner oder eine bereits lokal verfügbare Größe wie `small`. Das Programm lädt das Modell einmal pro Serie und führt einen Warmlauf aus. Keine automatische Modellbeschaffung. Vor dem aktiven Versuch die beiden Eufy-Variablen erneut verdeckt setzen. Neue Dateinamen in einem privaten, unsynchronisierten Verzeichnis wählen.

```bash
read -rs -p 'WS-URL der App ' EUFY_WS_URL
read -rs -p 'Seriennummer ' EUFY_SERIAL
export EUFY_WS_URL EUFY_SERIAL
python tools/eufy_dialog_lab.py --manual --observe --csv einzel.csv \
  --voice stimme.onnx --model small
```

Für eine Reihe `--manual` weglassen und `--runs 20` ergänzen. Nach „Warte auf Klingeln“ genau einmal klingeln. Erst nach erneuter Bereitschaft wiederholen. K ist der Empfang des [Geräteereignisses](https://github.com/bropat/eufy-security-ws/blob/3.1.0/src/lib/forward.ts#L1251) `rings` mit `state=true` für die ausgewählte Seriennummer. Den physischen Tastendruck zusätzlich wie im Messblatt erfassen, damit der Verzug vor dem WS-Ereignis sichtbar bleibt.

Optional lassen sich `--stt ha` und `--tts ha` einzeln oder zusammen wählen. Für lokale TTS weiter `--voice` angeben. Nur eine vorher geprüfte deutschsprachige Pipeline verwenden. Anbieter, Cloud-Wege, HA-Debugaufnahmen und Speicherung in Assist vorab prüfen. Die [Assist-Pipeline](https://developers.home-assistant.io/docs/voice/pipelines/) läuft je Aufruf ausschließlich von STT bis STT oder TTS bis TTS. Für die festen Ansagen holt das Labor den Audiostream am selben HA-Server ab. Kein Intent, kein Dienstaufruf. Für `HA_WS_URL` den vollständigen WebSocket-Pfad einschließlich `/api/websocket` verwenden, vorzugsweise über WSS.

```bash
read -rs -p 'HA-WebSocket ' HA_WS_URL
read -rs -p 'HA-Token ' HA_TOKEN
read -rs -p 'Pipeline-ID ' HA_PIPELINE
export HA_WS_URL HA_TOKEN HA_PIPELINE
python tools/eufy_dialog_lab.py --observe --runs 20 --csv reihe.csv \
  --stt ha --tts ha --echo-ms 300 --silence-ms 700
unset HA_WS_URL HA_TOKEN HA_PIPELINE EUFY_SERIAL EUFY_WS_URL
```

#### Beobachten und auswerten

- Mit `--observe` im Terminal ohne Enter **B** bei der ersten hörbaren Silbe, **E** bei der letzten Besuchersilbe und **F** beim ersten hörbaren Folgeton drücken. Pro Taste zählt der erste Druck im Durchgang. Ohne Beobachter bleiben diese Felder leer.
- Die Aufnahme beginnt nach bestätigtem Talkback-Stopp und Echopause. Die Pegelerkennung arbeitet auf Mono mit 16 kHz. Bei Straßenlärm die RMS-Schwelle `--threshold` (0,01) in Vorversuchen abstimmen und für die Reihe festhalten. Nach 700 ms Ruhe oder spätestens 8 s endet die Aufnahme. `limit=True` weist auf das Zeit- oder Samplelimit hin. Vollständigkeit gesondert beurteilen. Vor STT wird der Spitzenpegel normalisiert. Leise oder verrauschte Sprache kann trotzdem verloren gehen.
- Einschränkungen wie Nachnahme, Nachname(n), Unterschrift, Postident und Zoll führen vorrangig zur Warteansage. „Vor/von der Tür abstellen“ führt zum Haftungshinweis. Bei erkanntem Dienst folgt die Unterschriftsfrage. „Hier“ kann ein falsch erkanntes „Hermes“ sein und löst wie ein Paket ohne Dienst eine Nachfrage aus. Sonst folgt die Zielfrage. Keine Ablagefreigabe. Die Regeln verstehen Verneinungen nur begrenzt.
- Pro Versuch eine CSV-Zeile mit monotonen Sekunden ab Programmstart und zugehörigen UTC-Feldern. `K_stream`, `K_talk` und `K_first` messen bis zur Streambereitschaft, zum Sprechkanal und zum ersten Sendeframe. `last_listen` schließt das Auslaufen der Ansage und den Stopp ein, `stopped_listen` misst die Echopause. `speech_end` ist der letzte als aktiv erkannte Audioblock, `vad` die spätere Entscheidung. `speech_stt` enthält die Stillezeit, `stt_follow` die Zeit bis zum ersten Folgeframe. **`speech_follow`** misst beide Abschnitte zusammen. Für die akustische Abnahme **`K_B` und `E_F`** und das Messblatt unten verwenden. `hit` bedeutet nur, dass Text vorlag. Die Richtigkeit getrennt bewerten.
- p50, p95 und Maximum je Differenz verwenden aufsteigende Ränge, fehlende Werte zählen als unendlich. Bei Fehler oder Strg+C endet die Reihe mit einer Fehlerzeile. Teilserien sind keine Freigabe. Nach Verbindungsabbruch Kanalzustand manuell prüfen.
- CSV und optionale WAV werden exklusiv mit Modus 0600 angelegt. `--keep-text` schreibt zusätzlich die Mitschrift in die CSV. `--debug-wav antwort.wav` speichert die normalisierte Antwort eines einzelnen erfolgreichen Durchgangs. Beides nur mit gesonderter Einwilligung nutzen und zeitnah löschen.

**Paralleltest mit HA** — In [eufy-security-ws 3.1.0](https://github.com/bropat/eufy-security-ws/blob/3.1.0/src/lib/device/message_handler.ts#L299-L372) erhält ein bloß verbundener Client [keine Audioframes](https://github.com/bropat/eufy-security-ws/blob/3.1.0/src/lib/forward.ts#L283-L304). Bei laufendem Stream meldet `device.start_livestream` den zweiten Zuschauer an. Das Labor sendet in diesem Fall keinen Stream-Stopp und trennt am Ende seinen WebSocket. Der [Server](https://github.com/bropat/eufy-security-ws/blob/3.1.0/src/lib/server.ts#L527-L550) entfernt den Zuschauer und kann den Stream beenden, wenn kein anderer registrierter Client bleibt. Für eigene Streams fordert das Labor den Stopp an. Talkback bleibt exklusiv.

Zuerst ohne Zuschauer messen, danach das HA-Livebild vor K öffnen und bis nach dem Versuch offen halten. `shared=True`, Empfang der Antwort, beide hörbaren Ansagen und lückenloses Bild während und nach dem Dialog prüfen. Andere Zugriffswege wie RTSP können abweichen. Bei Störung abbrechen. Die gemeinsame Nutzung ist aus dem Protokoll abgeleitet und mit Mocks geprüft. Der Nachweis an der T8200 steht aus.

### Go/No-Go und Messblatt

**Erste Hürde** — Je Gerät drei kurze Einzeltests für beide Richtungen. Testperson hört Anfang und Ende eines vorab festgelegten Satzes. Eine zweite Person spricht eine bekannte Antwort, etwa „Paket mit Zoll“. Lokale STT muss den entscheidenden Begriff erkennen. Bei stummem Gerät, fremdem Ton, hängendem Stream oder unbrauchbarem Codec sofort stoppen. Eine gelungene WAV-Runde erlaubt erst den nächsten Versuch.

**Zweite Hürde** — Vor jedem Editor oder Flow einen zeitlich zusammenhängenden Zweitsatz-Test auf demselben Stream durchführen. Die Einzelaufrufe der Probe messen Transport und Codec. Sie enthalten weder Klingeltrigger noch STT und können diese Abnahme allein nicht leisten. Für die nächste Laborstufe einen Wegwerfversuch mit realem Klingelsignal, zwei vorbereiteten lokalen Sätzen, Sprachendeerkennung und lokaler STT vorsehen. Die Folgefrage erst nach passender Erkennung senden. Keine manuelle Pause zwischen Prozessen als Dialoglatenz ausgeben.

1. Pro Gerät und Szenario 20 kalte Starts ohne Sitzung und 20 warme Starts nach kürzlichem Zugriff, jeweils ohne dauerhaft offenes Mikrofon. In jeder Gruppe zehn ruhige und zehn mit typischem Straßenlärm. Für parallel benötigtes HA-Livebild die Reihe mit Zuschauer wiederholen. Keine fremden Personen aufnehmen.
2. Beobachter an der Tür markiert mit derselben Stoppuhr **K** Tastendruck, **B** erste hörbare Silbe der Begrüßung, **E** letzte gesprochene Silbe der Antwort und **F** erste hörbare Silbe der Folgefrage. Zusätzlich Anfang und Ende beider Ansagen sowie Vollständigkeit des Antworttons bewerten. Bei Grenzfällen mit synchronisierten Markierungen nachmessen.
3. Probelog enthält UTC und monotone Sekunden ab Programmstart für Verbindung, Befehle, Bestätigungen, Start-Ereignisse, erste Empfangsdaten, Sendephase und Ende. Im Zweitsatz-Test zusätzlich HA-Eingang, Erkennung des Sprachendes, finales STT-Ergebnis als Treffer ja/nein und TTS-Bereitschaft markieren. Zeitdifferenzen nur innerhalb derselben Uhr bilden. So lassen sich Triggerverzug, P2P-Aufbau, Echopause und STT getrennt beurteilen.
4. Für den Hörtest zehn vorab vereinbarte kurze Besuchs- und Paketsätze in wechselnder Reihenfolge verwenden, einschließlich Verneinung und Nachnahme. Der Hörer wiederholt die Frage ohne Sicht auf das Skript. STT-Treffer bedeutet, dass Besuchsart, Ziel und gegebenenfalls Einschränkung korrekt erkannt wurden. Nur Bewertungen eintragen.

Gerät/Kürzel ___ · Firmware ___ · WS/Client ___ · HomeBase ___ · Codec ___ · STT/TTS ___ · Netz ___ · Zuschauer ___ · Datum ___

| Nr. | kalt/warm · Lärm | K / B / E / F in s | B−K | F−E | Anfang/Ende vollständig? | Frage verstanden? | STT korrekt? | Abbruch/Fehler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | | | | | | | | |
| 02 | | | | | | | | |
| …20 | | | | | | | | |

| Reihe | p95 B−K | p95 F−E | vollständig /20 | verstanden /20 | STT /20 | Abbrüche | Entscheidung |
| --- | --- | --- | --- | --- | --- | --- | --- |
| kalt | | | | | | | |
| warm | | | | | | | |

**Vorgeschlagene Freigabeschwellen je Reihe** — p95 jeweils der 19. aufsteigend sortierte Wert aus 20. Fehlende Ausgabe zählt als unendlich. Begrüßung warm unter 2 s, kalt unter 3 s. Folgefrage immer p95 unter 3 s. Kein Einzelwert über 5 s. 20/20 vollständige Anfänge und Enden, mindestens 19/20 verständliche Fragen und 19/20 korrekte STT-Ergebnisse. Keine verlorene Einschränkung, keine Zuordnung zur falschen Tür, kein hängen gebliebener Kanal und kein Ausfall der normalen Klingel. Alle Kriterien müssen zusammen gelten.

Bei Verfehlung Ursache eingrenzen und nach einer gezielten Korrektur die gesamte betroffene Reihe wiederholen. Kein Mitteln über Modelle. Nur bestandene Profile kommen infrage. Bleibt die benötigte Eufy-Konfiguration unzuverlässig, lautet die Empfehlung **No-Go**. Weder ein Stationsbetrieb noch eine schnelle Demo rechtfertigt dann den Bau des Editors.

## Ausprobieren

[Interaktiven Entwurf herunterladen](konzept/tuer.html) (auf GitHub über **Download raw file**) und lokal im Browser öffnen. Begrüßung ändern, **Probelauf** wählen, „Paket“, „DHL“ und dann „Nein“ antippen. Im Paketabschnitt Variante B und eine passende Sendung simulieren, neu durchspielen und nach dem Hinweis „Unterschrift nötig“ wählen. Alternativ „Vor der Tür?“ oder freien Text eingeben. Für die spätere Innenrückfrage „Privatbesuch“ wählen und ein Ziel eintippen. Danach wechselt die Vorschau von der Besuchereingabe zu den internen Ja/Nein-Tasten. Auf dem Desktop stehen Editor und Ergebnis nebeneinander.

Der Entwurf zeigt eine Beispielklingel mit ausstehender Audioabnahme. Er arbeitet offline, verwirft Änderungen beim Neuladen und zeigt Meldungen als Text. Die Vorschau startet direkt beim ersten Satz unabhängig vom Übernahmemodus. Sie demonstriert ausgewählte Regeln auf Deutsch. Zeitablauf, Berechtigungen, Audio, Übersetzungen und echte Zustellung sind Gegenstand der Folge-Issues.

| Ablauf am Handy | Paketdienst | Innenrückfrage im Zielbild |
| --- | --- | --- |
| ![Modus, Fragen und aufklappbare Regeln](konzept/handy.png) | ![DHL benötigt nach dem Ablagehinweis eine Unterschrift](konzept/probelauf.png) | ![Nach der Zielfrage ist nur noch die Innenansicht aktiv](konzept/rueckfrage.png) |

![Desktop mit Paketregel und simulierter Frage zur Ablage vor der Tür](konzept/desktop.png)

## Bedienung in der Karte

Unter **Einstellungen → Türklingel → Profil → Türassistent** zuerst den Modus festlegen. Darunter stehen Audioziel, Betriebsbereitschaft und „Ton prüfen“. Nur berechtigte Administratoren bearbeiten und aktivieren den Ablauf.

| Modus | Auslöser bei einem echten, angenommenen Klingelereignis |
| --- | --- |
| Aus (Werkseinstellung) | Normales Klingeln bleibt unverändert. |
| Auf Abruf | Bewohner tippt in der Karte auf „KI übernimmt“. |
| Nach X Sekunden | 1–60 s, Vorgabe 15. Annahme oder Ende löscht den Timer. |
| Autonom | Ohne Tablet über die geprüfte Klingel begrüßen, sobald der Audioweg bereit ist. Keine Wartezeit auf Kalender, Kameraaufnahme oder externe Dienste. |

**Standard-Haushalt** startet mit den drei sichtbaren Sätzen im Mockup. **Paket-Fokus** fragt zuerst „Hallo, hier ist der KI-Türassistent. Wer ist da und für welchen Dienst liefern Sie gegebenenfalls?“ und klappt die Paketregeln auf. Beide verwenden dieselben Bausteine. Vorlagenwechsel zeigt die Unterschiede und erlaubt Abbrechen. Im MVP bleiben die Schritte fest, alle Sätze, Fragen, Dienstnamen, Stichwörter, Wartezeiten und Ziele sind editierbar. Auch Wiederholung, Abschluss, Innenmeldung und Rückfrage sind eigene Textfelder. Pflichtinformationen zur KI und Verarbeitung vor Aktivierung prüfen.

Im Vollausbau fügt **+ Schritt** eine Karte mit „Wenn …“, „Dann …“ und „Sonst …“ ein. Bedingungen erscheinen als lesbare Auswahl, etwa „Besuchsart ist Paket“ oder „Antwort enthält eines dieser Wörter“. Einrückung höchstens eine Ebene, längere Zweige als benannte Unterlisten mit Zurück-Taste. Verschieben mit Auf/Ab, Duplizieren, Löschen mit Rückgängig. Fehler direkt am Feld, etwa „Bei Stille fehlt ein Ziel“. Entwurf getrennt vom aktiven Stand speichern. Erst **Prüfen und aktivieren** tauscht die Version für künftige Gespräche.

**So klingt es an der Tür** spielt nur am bearbeitenden Gerät per lokaler TTS ab. **Probelauf** nutzt später denselben Zustandsautomaten mit künstlicher Uhr, getippten Antworten, simulierten Sensorwerten und einer Liste der geplanten Ausgaben. Zeige Auswahlgrund, Empfänger und übersprungene Ziele. Keine Dienstaufrufe, echten Timer, Mikrofone, Benachrichtigungen oder Freigaben. Testklingeln darf ebenfalls keine reale Öffnung vorbereiten.

## Gespräch und Regeln

| Ereignis | Tür | Im Haus |
| --- | --- | --- |
| Klingeln | „Hallo, hier ist der KI-Türassistent. Wer ist da?“ | Normale Klingelmeldung |
| „Ich bin vom Pflegedienst.“ | „Zu wem möchten Sie?“ | Sofort an alle erlaubten Ziele, z. B. „Besuch meldet sich.“ Mit Freigabe „Pflegedienst ist da.“ |
| „Zur Familie im Erdgeschoss.“ | „Bitte warten Sie einen Moment.“ Mikrofon aus. | Sofort „Ziel genannt“ bzw. freigegebene Zielangabe. Danach im Zielbild „Tür öffnen?“ nur innen. |
| Nein, Stille oder Fristablauf innen | „Danke. Das Gespräch endet jetzt.“ | Geschlossen lassen, Rückfrage schließen. |

Jede endgültige, nicht leere STT-Antwort erhält eine laufende Nummer. Erst lokal klassifizieren und die Meldungen einreihen, dann den nächsten Türsatz spielen. Keine Teilergebnisse senden. Ein zweites „DHL“ ist eine neue Antwort. Ein erneut zugestelltes Ergebnis desselben Aufnahmefensters zählt nur einmal.

### Paketabfrage in Stufen

Pro Profil die vorhandene Dienstliste bearbeiten, anfangs DHL, DPD, GLS, Hermes, UPS und Amazon. Ganze Wörter prüfen, „Schwups“ zählt nicht als UPS. Dienst und Paketabsicht getrennt erfassen. Das Wort „Paket“ allein löst die Dienstfrage aus. Wurde der Dienst bereits eindeutig genannt, die Frage überspringen. Eine bloße Behauptung reicht nie für den Ablageort.

| Variante | Freigabe nach der Abfrage | Vorteil | Nachteil |
| --- | --- | --- | --- |
| A · Bewohner entscheiden | Nach Dienst und Unterschriftfrage immer intern übergeben. Kein Ort aus der Automatik. | Sicherer Einstieg ohne Sensoren, auch bei unbekannten Diensten. | Bewohner müssen reagieren. |
| B · Sendung erwartet | Nur bei eindeutiger Verneinung und passender, noch offener Zustellung heute für diesen Dienst den freigegebenen Hinweis sprechen. | Weniger Unterbrechungen bei planbaren Lieferungen. | Eine passende Tageslieferung kann Zufall sein. Verspätete Updates führen zur Übergabe. |
| C · Zusätzlich Paket sichtbar | Wie B, dazu aktueller lokaler Frigate-Hinweis auf ein Paket an genau diesem Eingang während des Besuchs. | Zweites unabhängiges Indiz verhindert manche Fehlzuordnungen. | Mehr Einrichtung, Verdeckungen und Fehlklassifikationen. Zusätzliche Bildverarbeitung. |

**Empfehlung** — Mit A beginnen. Im Probelauf für B und C anzeigen, wann ein Hinweis gefallen wäre. Nach Prüfung der Fehlentscheidungen B je Profil bewusst freischalten, C bei nutzbarer lokaler Erkennung wählen. Keine Variante belegt eine Identität. Nur öffentlich vertretbare Hinweise zulassen. Private Zugänge, Codes und versteckte Schlüssel bleiben tabu. Quellen, zulässiges Alter (Vorschlag Sendungsstatus 30 min, Bildhinweis 15 s), Text und Variante pro Profil wählen. Ohne Freigabe, bei fehlenden, veralteten oder widersprüchlichen Daten immer A. Keine externe Abfrage an der Tür starten.

**Reihenfolge nach jeder Antwort** — Erst die Innenmeldung auslösen, dann folgende Regeln prüfen. Alle Sätze und Fristen sind pro Profil änderbar. Freigabebedingungen dürfen durch einen eigenen Satz oder eine KI-Klassifikation nicht umgangen werden.

1. Unterschrift, Postident, Nachnahme, Zoll, Widerspruch oder unsichere Verneinung haben Vorrang. „DHL mit Nachnahme“ führt direkt zu „Bitte warten Sie. Ich rufe jemanden.“ Ein eindeutiges „Nein“ zählt nur unmittelbar auf die Unterschriftfrage. Ein unklarer Dienst führt nach höchstens einer Nachfrage zur Übergabe.
2. „Darf ich es vor der Tür abstellen?“ erhält den freien Hinweis „Bitte nicht vor der Tür abstellen. Klären Sie bei Verlust die Haftung mit Ihrem Dienst.“ Keine Haftungszusage. Noch 12 s für Rückfragen zuhören, keine neue Ortsfreigabe. Bei erneutem Klärungsbedarf übernehmen Bewohner.
3. „Ich habe ein Paket.“ → „Für welchen Dienst liefern Sie?“ → „DHL“ → „Brauchen Sie eine Unterschrift?“ → „Nein“. Erst jetzt Variante prüfen. Bei Ja, Stille oder unklarer Antwort Bewohner rufen. Kein Wechsel in die allgemeine Zielfrage oder Öffnung.
4. Nur bei bestandener Prüfung beispielsweise „Sie können das Paket hinter dem Haus ablegen.“ **Weiter zuhören** für 12 s ab Wiedergabeende. Auf „Doch noch Zoll“ sofort übergeben, auf „Vor der Tür?“ Regel 2 anwenden. Bei Stille oder „Danke“ beenden. Auch späte Antworten einzeln im Haus melden.

Bei normalen Fragen nach 10 s Stille einmal mit eigenem Wiederholungstext nachfragen. Dann bei Stille neutral abschließen und intern „Keine Antwort“ anzeigen. Bei unsicherer Erkennung weder Namen erfinden noch Anwesenheit bestätigen. Bei manueller Annahme sofort schweigen.

### Bausteine und Daten

| Schritt | Ausführung und Übergang |
| --- | --- |
| Ansage | Lokalen Text spielen, auf Wiedergabeende warten. „Weiter zuhören“ fügt ein begrenztes Antwortfenster an. |
| Frage | Satz plus Antwortfenster, Ergebnis als „wer“, „zu wem“ oder „Rückfrage“ für die Sitzung markieren. |
| Warten | Sprachende oder Frist abwarten. Je ein Ziel für Antwort, Stille und Fehler. |
| Verzweigung | Geordnete Regeln über Besuchsart, Stichwörter oder optional lokale KI-Kategorie. Pflichtziel „sonst“. |
| Benachrichtigen | Feste Aktion nach jeder Antwort. Zusätzliche Meldungen etwa bei Übergabe möglich. |
| Tür-Rückfrage | Ausschließlich interne Anfrage an eine separate Berechtigungsprüfung. Ausgänge bestätigt, abgelehnt, abgelaufen. |
| Ende | Audiokanal und Timer freigeben, offene Anfragen verwerfen und flüchtige Daten löschen. |

[Bestehender Pilot](../custom_components/chatassistant/doorbell.py) — `visit_type` und `VISIT_TYPES` bleiben die einzige Quelle für Termin (`appointment`), Paket (`parcel`), Einkauf (`shopping`), Privat (`private`) und Unbekannt (`unknown`). Der Editor bearbeitet die Stichwörter des vorhandenen Paketprofils. Technisch die dortige Liste um eine Kennzeichnung „Dienst“ ergänzen. Allgemeine Paketbegriffe lösen keine konkrete Ablageanweisung aus. Kalender, Sendungssensor, Gesichts- oder Zeitindizien bleiben Hinweise. Ein passendes Zeitfenster allein sagt nichts über die aktuelle Person aus.

Manuelle Korrektur wie bisher für den Besuch festhalten. Expliziter Hilfebedarf hat immer Vorrang. Anschließend direkte Sprachsignale vor indirekten Hinweisen auswerten. Optionale lokale KI darf bei unklarem Text nur aus den fünf Arten wählen. Ungültig, unsicher oder zu langsam ergibt `unknown`. Kein freier Agent mit HA-Werkzeugen. Vorhandenes Wissen und Schnellantworten bleiben am Typ. `DoorVisit.select` unterdrückt heute Mehrfachmeldungen pro Typ. Im neuen Modus ersetzt der Versand pro Antwort diesen Weg, inklusive automatischer Zusammenfassungen und Chat-Weiterleitung. Keine Doppelzustellung oder rückwirkende Übertragung beim Typwechsel.

**Speicherentwurf** — Ein versionierter HA-`Store` je Config Entry, Schlüssel `chatassistant.door_flows.<entry_id>`, Version 1. Pro Profil aktive Revision und Entwurf. Laufende Besuche halten ihre Startrevision, Widerruf von Rechten oder Abschalten wirkt sofort. Beim Speichern Revision vergleichen, bei Konflikt neu laden lassen. Beispiel einer verkürzten, abgeschlossenen Exportvorlage für eine einzelne Frage mit explizitem Antwortfenster.

```json
{
  "schema": 1,
  "revision": 3,
  "locale": "de",
  "mode": "off",
  "start": "who",
  "on_answer": {"type": "notify", "targets": [], "names": false},
  "steps": [
    {"id": "who", "type": "ask", "text": "Hallo, hier ist der KI-Türassistent. Wer ist da?", "next": "listen", "error": "end"},
    {"id": "listen", "type": "wait", "slot": "visitor", "seconds": 10, "answer": "check", "timeout": "end", "error": "end"},
    {"id": "check", "type": "branch", "rules": [{"kind": "parcel", "next": "help"}], "else": "end"},
    {"id": "help", "type": "say", "text": "Bitte warten Sie.", "next": "end", "error": "end"},
    {"id": "end", "type": "end"}
  ]
}
```

Export nur nach Vorschau der potenziell privaten Freitexte, ohne Gerätebindungen, Berechtigungen, Adressen aus der Konfiguration oder Gesprächsdaten. Import als deaktivierter Entwurf. Unbekannte Versionen ablehnen, ältere schrittweise migrieren. Vor Übernahme eindeutige IDs, gültige Typen, erreichbare Enden auf allen Pfaden, maximal 40 Schritte, 300 Zeichen pro Satz und begrenzte Wartezeiten prüfen. Keine freien Schleifen, Templates, URLs oder HA-Aktionen. Wiederholung als begrenzte Option. Bei Fehler bleibt der aktive Stand erhalten. Bestehende Pilotprofile behalten ihren bisherigen Betrieb, bis der Admin die Übernahme bestätigt. Dann manuell bzw. nach 15 s vorbelegen, externe Ziele neu freigeben und den alten Starttimer für dieses Profil abschalten.

## Audio ohne Tablet

Im Zielbild verwaltet HA pro Besuch genau einen Audiokanal. Die Karte konfiguriert ihn und zeigt den Zustand an. Sie muss für den Kamerapfad nicht geöffnet sein.

1. Beim Einrichten lokal Mikrofonspur und sendefähigen Rückkanal aushandeln. Mit Zustimmung Testton senden, Hörbarkeit bestätigen, Testantwort lokal erkennen und prüfen, ob der Klingeltaster weiter funktioniert. Modell, Firmware und getesteten Codec festhalten. Ein Livebild oder eine WebRTC-Verbindung allein genügt nicht.
2. Beim Klingeln zuerst den in Phase 0 abgenommenen Eufy-Pfad öffnen. Feste Begrüßung lokal vorab kodieren. Für den gesamten Besuch dieselbe P2P-Sitzung halten. Vor jeder Ausgabe den exklusiven Sprechkanal übernehmen und danach wieder freigeben. Maximal eine aktive Tonquelle. Keine Medienadressen aus Besuchertext übernehmen.
3. Halbduplex beginnen. Während TTS Eingang verwerfen, nach bestätigtem Wiedergabeende und kurzer Echopause das Mikrofonfenster öffnen. Eingehende Spur zu Mono-PCM für lokale Sprachaktivitätserkennung und STT dekodieren. Bei fehlender Wiedergabebestätigung abbrechen. [Whisper und Piper](https://www.home-assistant.io/voice_control/voice_remote_local_assistant) sind Kandidaten für freie Antworten und Ansagen. Keine automatische Cloud-Ausweichroute.
4. Bei Ausfall mitten im Satz schweigen und manuelle Übernahme anbieten. Vor dem ersten Satz nur ausdrücklich eingerichtete Alternativen verwenden.

### Rückfallebenen

- **Feste Ansage** über `quick_response` ist für die T8200 gemeldet. Vorab hinterlegte Eufy-Aufnahme wie „Bitte warten“ prüfen. Kein dynamischer Dialog, keine sichere Bestätigung, dass der Besucher die Ansage gehört hat. Für beide T8134 fehlt dieser Befehl.
- **Alternativer Rückkanal** über [go2rtc Streams](https://go2rtc.org/internal/streams/) oder bidirektionales WebRTC nur bei nachgewiesener Sendespur der Quelle. Das Weiterreichen eines Eufy-Livebilds stellt allein keinen Weg zurück zum Lautsprecher bereit. Adapter, Codec und Parallelbetrieb brauchen dieselbe Abnahme.
- **Optionale [Türstation](../wiki/Türklingel.md)** setzt offene Karte, Mikrofon und Wiedergaberechte voraus. Ein [Assist-Satellit](https://www.home-assistant.io/integrations/assist_satellite) wäre weitere Außenhardware. Vorher Freitext, Abbruch und lokale Verarbeitung prüfen. Ohne gewählte Alternative normal klingeln lassen und manuelle Übernahme anbieten.

| Klingel | Bewertung für die Geräteprüfung |
| --- | --- |
| Reolink Video Doorbell PoE | Alternativgerät. [Gerätebericht zu PCMU/8000](https://github.com/OpenHomeFoundation/roadmap/issues/84) und [go2rtc-RTSP-Hinweise](https://go2rtc.org/internal/rtsp/). Rückkanal direkt an der Klingel testen, danach mit konkurrierender App und Recorder. Keine Zusage für alle Varianten. |
| DoorBird | [LAN-API, Live Audio Transmit](https://www.doorbird.com/downloads/api_lan.pdf?rev=0.33#page=18) als eigener lokaler Adapter möglich. Empfang separat prüfen. Die Hersteller-App kann unterbrechen. |
| Eufy | Direkte WS-Anbindung gemäß Phase 0. RTSP-Rückkanal für diese Geräte ungeprüft. |
| Ring | [go2rtc Ring](https://go2rtc.org/internal/ring/) unterstützt Gegensprechen mit Ring-Kontozugang. Damit technisch möglich, für den rein lokalen Betrieb ausgeschlossen. |
| Nest | [Google Device Access](https://developers.google.com/nest/device-access/traits/device/camera-live-stream) verlangt für WebRTC-Audio `recvonly`. Über diesen Weg kein Senden zur Tür. |

Im Betrieb nach 3 s ohne Audiokanal oder 5 s ohne STT-Ergebnis an Bewohner übergeben. Die strengeren Freigabekriterien aus Phase 0 gelten zusätzlich.

**Konkurrenz** — Im MVP eine aktive Sitzung wie beim bisherigen Pilot. Erneutes Klingeln desselben Profils währenddessen verlängert keine Frist. Andere Tür normal melden, ohne Gespräche zu mischen. Manuelle Übernahme hat Vorrang. Bei Abbruch, Profilwechsel, Verbindungsverlust, Reload oder Unload Aufnahme und Wiedergabe stoppen, Tasks und Listener entfernen, Kanal freigeben, verspätete Ergebnisse anhand der Sitzungskennung verwerfen. Nach Neustart keine Fortsetzung.

## Meldungen nach jeder Antwort

Pro Profil eine Mehrfachauswahl mit Vorschau je Ziel. Für jede neue Antwort alle freigegebenen Ziele parallel anstoßen, pro Ziel Reihenfolge erhalten. Doppelte Zielauswahl zusammenführen. Schlüssel aus Sitzung, Antwortnummer und Ziel gegen Doppelsendungen verwenden. Nach 5 s ohne Übergabebestätigung im UI „Zustellung unklar“ anzeigen. Kein automatischer Neuversand. Ein defekter Player blockiert weder andere Ziele noch den Dialog.

| Ziel | Inhalt und Einschränkung |
| --- | --- |
| Lokale Media Player | Je Antwort lokalisierte Kurzmeldung. Nur innen, niemals an den Türlautsprecher oder eine Gruppe mit Türgerät. |
| Echo/Alexa | Alle gewählten Innen-Echos über den konfigurierten Ansageweg. „Verlässt das Haus · Amazon“ vor Aktivierung. |
| Companion-Push | Pro Antwort eigene Meldung, neutraler Sperrbildschirm. „Verlässt das Haus · Push-Dienst“. Rückfrage getrennt von Inhaltsmeldungen. |
| Telegram | Nur explizit gebundener Zielchat, „Verlässt das Haus · Telegram“. Keine Freigabe über Chat oder Schnellantwort. |

Ab Werk keine Ziele. Externe Kanäle einzeln einschalten. Unbekannte Player als potenziell extern behandeln. Vor jedem Versand globale Anonymisierung, Zielrechte, Anwesenheit und Ruhezeit in HA-Ortszeit prüfen, auch über Mitternacht. Standard für Lautsprecher nur bei bestätigter Anwesenheit und außerhalb der Ruhezeit. In Ruhezeit nur ausdrücklich erlaubte stille Meldungen. Bei unbekannter Anwesenheit keine Ausgabe an anwesenheitsgebundene Ziele. Sind alle gesperrt, nur lokale Statusanzeige.

Werkseitig feste Kategorien wie „Paketdienst“, „Ziel genannt“, „Unterschrift nötig“. Nur bei zusätzlicher Freigabe je Ziel und ausgeschalteter globaler Anonymisierung strukturierte, tatsächlich genannte Angaben wie „[Besucher] möchte zu [Ziel]“ zulassen. Keine ungeprüfte Wiedergabe von Besuchertext, Sprachbefehlen oder Kontaktlisten. Unklare Angaben anonymisieren. Namen und freie Inhalte für externe Ziele im MVP gesperrt.

## Sicherheit der Rückfrage

**Der Besucher darf nie öffnen können.** Der Dialog besitzt weder Türöffner-Aktion noch Zugriff auf frei wählbare HA-Dienste. Weder „Ja“ im Besucherton noch ein erkannter Name, eine KI-Ausgabe oder ein Audio-Replay sind eine Berechtigung. Türstation als öffentliches Gerät behandeln, dort keine Admin-Sitzung mit erreichbaren Öffnerfunktionen belassen. Bei Nutzung des Stations-Fallbacks einen eingeschränkten Stationsmodus oder eine gleichwertige Abschottung verlangen.

**Alexa im Zielbild** — Nach der Warteansage das Außenmikrofon schließen und alle Innenmeldungen ausspielen. Ein ausgewähltes Innen-Echo fragt „Tür öffnen?“ und wartet z. B. 15 s. Die reine Alexa-Media-Player-Ansage hat keinen korrelierten Ja/Nein-Rückweg. [Alexa Actionable Notifications](https://github.com/keatontaylor/alexa-actions) zeigt das Prinzip mit Custom Skill. Vor Produktivbetrieb Verfügbarkeit für DE/EN prüfen. Anfragen nach [Amazon-Vorgaben](https://developer.amazon.com/en-US/docs/alexa/custom-skills/handle-requests-sent-by-alexa.html) validieren, Skill, Konto, Innen-Gerät und einmalige Anfrage zuordnen. Ein öffentliches HA-Ereignis allein genügt nicht. Alternativ innen einen Assist-Satelliten mit Ja/Nein-Auswahl nutzen. Ein normaler Player kann nur die Frage ausgeben.

**Nein** beendet die Anfrage. **Ja** startet die persönliche Bestätigung. Durch Türen hörbare Stimmen und abgespielte Aufnahmen machen eine rein akustische Freigabe unsicher. Ohne Skill direkt [Companion-Push mit Aktionen](https://companion.home-assistant.io/docs/notifications/actionable-notifications/) „Prüfen“ und „Nein“ anbieten. „Prüfen“ verlangt Entsperren und führt zur erneuten authentifizierten Bestätigung mit Klingelprofil und Restzeit. Bei fehlendem Entsperrnachweis keine direkte Aktion vom Sperrbildschirm. Ohne entsperrtes, authentifiziertes Handy bleibt die Tür zu.

**Einziger Freigabeweg im Zielbild**

1. HA erzeugt für einen aktiven echten Ruf eine einmalige Anfrage, gebunden an Profil, Sitzung, berechtigten Bewohner und zugelassenes Innengerät. Ablauf spätestens 180 s nach dem ursprünglichen Klingeln, zusätzlich höchstens 30 s für die Bestätigung. Monotone Frist, kein Neustart durch weitere Antworten.
2. Unmittelbar vor Ausführung serverseitig alle Bindungen, frische persönliche Authentifizierung, aktuelle Berechtigung und bestätigte Anwesenheit dieses Bewohners im Haus prüfen. Für mobile Geräte zusätzlich vertrauenswürdigen lokalen Zugang fordern. Ein Standortsignal allein reicht nicht. Bei fehlendem verlässlichem Nachweis ablehnen.
3. Bei Nein, Konflikt, unbekanntem Status, Übernahme, Ende oder Timeout verwerfen. Gültige Anfrage vor Ausführung atomar verbrauchen, gleichzeitige Bestätigungen sperren. Nur das fest zugeordnete Skript einmal aufrufen. Bei unklarem Ausgang keine Wiederholung. „Auftrag übergeben“ ist kein Beleg für eine offene Tür.
4. Lokales, zugriffsbeschränktes Protokoll mit Zeitpunkt, pseudonymem Profil- und Bewohnerbezug, Kanal, Ergebnis und Ablehnungsgrund. Keine Rohtexte oder Freigabewerte. Vorschlag nach sieben Tagen automatisch löschen.

**Abhängigkeit im Bestand** — `_on_push_action` prüft heute Profil und aktives 180-s-Fenster. Das ersetzt keine Bindung an einen bestimmten Ruf und Bewohner. Vor Aktivierung des neuen Modus alte Push-Öffner, Kartenaktionen und Telegram-/Automationswege für dieses Profil auf Umgehungen prüfen. Im MVP inkompatible Öffnerkonfigurationen von der Aktivierung ausschließen. Später alle angebotenen Öffnungswege an dieselbe Prüfung binden. Externe, unabhängig eingerichtete Automationen muss der Betreiber separat prüfen.

## Datenschutz, Sprachen und Zugang

- **Vor dem Zuhören** sichtbarer Hinweis an der Klingel und verständliche Vorstellung als KI. Über Zweck, Verarbeitung, Empfänger, Dauer, Kontakt und eine Alternative ohne Sprachdialog informieren. Wer nicht sprechen möchte, kann regulär klingeln und auf persönliche Annahme warten. Bei erforderlicher Einwilligung erst nach aktiver Zustimmung zuhören.
- **Mitschrift** im MVP nur flüchtig für die aktive Sitzung und berechtigte Innenansicht. Audio nach der jeweiligen Erkennung verwerfen. Dialog spätestens nach 180 s ab Klingeln löschen, auch bei Fehler oder Abbruch. Keine Ablage in Store, Recorder, Mediencache, Zusammenfassungen oder Backups. Für Anbieter und Endgeräte gelten eigene Aufbewahrungsregeln. Lokales Löschen entfernt zugestellte Nachrichten nicht.
- **Fehler** nur als bereinigter Typ über `privacy.redact_sensitive_text`. Keine Inhalte in Logs, Bus-Ereignissen oder Diagnose. Auch Dienstparameter, Traces, TTS-Cache und Debug-Ausgaben der Zielintegration im Test prüfen. Bei nicht ausschließbarer Inhaltsweitergabe nur feste neutrale Signale oder Ziel sperren.
- **Prüfung je Einsatzort** — Anwendbarkeit, Rechtsgrundlage, Datenminimierung, Informationspflichten und Löschkonzept anhand der [DSGVO, insbesondere Art. 2, 5, 6, 13 und 25](https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:32016R0679) klären. Bei nichtöffentlich gesprochenem Wort in Deutschland auch [§ 201 StGB](https://www.gesetze-im-internet.de/stgb/__201.html) beachten. Keine pauschale Annahme einer Haushaltsausnahme oder einer Einwilligung durch Klingeln.
- **DE/EN** — Bedienoberfläche folgt HA, Sprache an der Tür je Profil. `caT` für die Karte, `strings.json` und Übersetzungen für Backend-Meldungen. Getrennte Vorlagen, Synonyme und lokale Stimmen, etwa „Zu wem möchten Sie?“ / „Who are you here to see?“ und „Unterschrift“ / „signature“. Eigene Texte beim Sprachwechsel erhalten, fehlende Übersetzung vor Aktivierung anzeigen.
- **Barrierefreiheit** — Theme-Variablen für Hell/Dunkel, Touchflächen mindestens 44 × 44 px, Umbruch bei 320 px und Zoom, sichtbarer Fokus, Tastaturbedienung ohne Ziehen. Zustände mit Symbol und Text, beschriftete Felder, Änderungen per Live-Region, Schriftansicht statt Audiozwang. Am Eingang bei verfügbarer Anzeige zusätzlich Frage und Status anzeigen.

## Schnitt für 3.0.0 und Folge-Issues

**Bis 27.12.** sind Werkzeug, Quellenprüfung und einzelne beaufsichtigte Hörtests realistisch, sofern ein Testfenster verfügbar ist. Für Transportprobe und Auswertung 1–2 Codex-Läufe, für den zusammenhängenden Laborversuch zusätzlich 1–2 plus Hardwarezeit einplanen. Ohne verfügbare Testpersonen bleibt die Entscheidung offen. Schon zwei Geräte erfordern mindestens 80 vollständige Dialoge ohne Konkurrenztest. Wiederholungen und Review kommen hinzu.

**Bis 01.01.2027** bleibt 3.0.0 unabhängig vom Ergebnis. Kein Editor, kein produktiver Autostart und kein Öffner. Selbst bei früher grüner Ampel reicht die Zeit für Integration, Datenschutzprüfung, Gerätematrix und Regression nicht verlässlich. Kein Ausweichen auf eine Tablet-Version. Release und Merge liegen beim Hauptentwickler.

**Kleinster sinnvoller MVP ab 3.1 nach Go** — Nur freigegebene Profile und lokale Sprachverarbeitung. Den Eufy-Zugang mit Cloud-Anmeldung gesondert freigeben. Aus ab Werk. Zwei Vorlagen mit fester Reihenfolge, vier Modi, editierbare Sätze, Paketvariante A, neutrale lokale Innenmeldungen und persönliche Übernahme ohne Öffner. Schätzung einschließlich zugehöriger Tests, ohne Review und Gerätewartezeiten.

| Arbeit nach dem Go | Codex-Läufe |
| --- | ---: |
| Eufy-Adapter, Sitzungsverwaltung, lokale STT/TTS und Abbruch | 2–3 |
| Store, Vorlagen, Regeln, Paketübergabe und Simulation | 2 |
| Versand je Antwort, Ruhezeiten, Rechte und Sperre bestehender Öffner | 1–2 |
| Mobiler Editor und Probelauf DE/EN in einem Karten-Issue | 2 |
| Regression, Datenschutz, Dokumentation und erneute Geräteabnahme | 1–2 |
| **Summe** | **8–11** |

| Danach | Voraussetzung für Freigabe | Läufe |
| --- | --- | ---: |
| Freie Schrittfolge, JSON-Import/-Export, lokale Hörprobe und optionale lokale KI-Klassifikation | Validierung und identische Pfade in Simulation und Betrieb | 3–4 |
| Paketvarianten B und C | Sensoralter, Widerruf, Fehlalarme und sichere Übergabe geprüft | 2–3 |
| Assist-Satellit | Freitext, Abbruch und lokale Verarbeitung nachgewiesen | 1–2 |
| Push, Telegram und freigegebene strukturierte Angaben je Ziel | Datenabfluss und Widerruf geprüft | 2 |
| Persönliche Freigabe innen und per Companion-App | Alle Öffnungswege abgesichert, Wiederholungs- und Konkurrenztests bestanden | 3–4 |
| Alexa-Ja/Nein per Skill | Vorige Freigabeprüfung vorhanden, realer Echo-Test in DE und EN | 2–3 |

### Abnahmeplan für die Umsetzung

| Ebene | Prüffälle und erwartetes Ergebnis |
| --- | --- |
| Simulation ohne Klingel | Künstliche Uhr, reine Texte, simulierte Ausgabekanäle. Standarddialog liefert zwei Meldungen pro Ziel. „DHL“ → „Vor der Tür?“ → „Doch Unterschrift“ liefert drei, genau einen Hilferuf und keine Öffnung. „DHL mit Zoll“ überspringt die Ablage. A nennt nie einen Ort, B nur bei passender Sendung, C zusätzlich mit aktuellem Bildhinweis. Veraltete Signale sperren die Ablage. Stille nach Ablage beendet. |
| HA-Tests | Alle Modi, Annahme kurz vor Timer, Doppelklingeln, zweite Tür, alte STT-Ergebnisse, fehlende Pipeline, Zielausfall, Mitternacht, Reload/Unload und Neustart. Keine verwaisten Tasks, kein Mehrfachversand. Store-Migration, fehlerhafter Import und konkurrierende Revisionen. |
| Sicherheit | Außen-„Ja“, abgespieltes „Ja“, fremdes Handy, alter Push während neuem Ruf, gesperrtes Gerät, unbekannte Anwesenheit, Frist bei 179/180/181 s und Konkurrenz zweier Bewohner. Im MVP stets null Skriptaufrufe, später nur vor Ablauf und mit vollständiger Prüfung höchstens einer. |
| Datenschutz | Markierten Testtext durch alle Pfade schicken. Keine Treffer in Logs, Ereignissen, Diagnose oder persistierten Daten. Keine externen Aufrufe ab Werk. Rechteentzug zwischen Antworten verhindert weiteren Versand. |
| Karte | Node-Tests für Zustandswechsel und Validierung. Browser bei 320/390 px und Desktop, DE/EN, hell/dunkel, Zoom, Tab-Reihenfolge, Screenreader und Touch. Probelauf darf keine echte Aktion erreichen. |
| Geräte | Echo der eigenen Ansage, laute Umgebung, unterbrochene Wiedergabe, konkurrierende Hersteller-App, manueller Abbruch und kalter Start. Latenzen und Erfolgsquote je Modell dokumentieren. |

Je Folge-PR gezielte Tests plus vollständige HA- und Node-Suiten, mindestens 95 % Abdeckung für geändertes Verhalten und Prüfung der betroffenen Quality-Scale-Regeln. Die Mockups in dieser Phase zeigen ausschließlich die Bedienidee.
