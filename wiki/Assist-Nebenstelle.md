🏠 [Start](Home) · 🇬🇧 [English version](Assist-Extension) · [Festnetz](Festnetz-ueber-die-FRITZBox)

# Assist-Nebenstelle `*44` einrichten und testen

Teste zuerst die Tonverbindung, dann eine lokale Sprachfrage und zuletzt den Sonnenstand per Telefontaste. Nach jeder Stufe kannst du aufhören. Die ChatAssistant-Karte kann geschlossen bleiben.

## Vorbereitung

Diese Anleitung gilt für **ChatAssistant 3.0.0-beta.8** und **Telefon (ChatAssistant) 2026.12.9** auf demselben Home-Assistant-System. Installiere die Telefon-App bei Bedarf wie in [Schritt 2 der Festnetz-Anleitung](Festnetz-ueber-die-FRITZBox) beschrieben. Für den Test kannst du beide Amtsleitungen leer lassen.

Die Nebenstelle ist ab Werk aus. Nur ein direkt an der App angemeldetes SIP-Telefon darf sie anrufen. Die FRITZ!Box kann das WLAN bereitstellen. Über ihre Telefonanlage oder eine Amtsleitung bleibt `*44` gesperrt, weil sich interne und externe Anrufer dort nicht zuverlässig unterscheiden lassen.

Verwende ein vertrauenswürdiges privates IPv4-Netz (`10.0.0.0/8`, `172.16.0.0/12` oder `192.168.0.0/16`). SIP und die Audioübertragung über RTP sind unverschlüsselt. Auch Tastentöne lassen sich mitlesen. Richte weder Portfreigaben ins Internet noch Rufumleitungen von außen ein.

## Telefon-App mit ChatAssistant verbinden

1. Öffne **Einstellungen → Apps → Telefon (ChatAssistant) → Konfiguration**. Behalte ein vorhandenes `secret` bei. Erzeuge sonst ein zufälliges **AMI-/SIP-Geheimnis** mit mindestens 16 Zeichen, am einfachsten aus Buchstaben und Ziffern.
2. Schalte **Interne Assist-Nebenstelle (\*44)** (`assist_enabled`) ein. Erzeuge für **Eigenes Passwort für caassist** (`assist_password`) mindestens 20 zufällige Zeichen. Erlaubt sind nur `A–Z`, `a–z`, `0–9`, `_` und `-`.
3. Verwende dafür weder `secret` noch `sip_password`, `sip2_password` oder das aus `secret` abgeleitete SIP-Passwort der Karte. Lass **Im LAN lauschen** (`listen_lan`) und **Debug-Protokoll** (`debug`) aus. Bei einem Passwortverstoß oder einem dieser beiden aktiven Schalter lässt die App die Nebenstelle ohne eigene Fehlermeldung aus.
4. Speichere und starte die App neu. Öffne **Protokoll**. Bei `Asterisk startet` sollte `Manager 127.0.0.1:5038` stehen. Ohne konfigurierte Amtsleitungen bedeutet `nur der Echo-Test (*43) geht`, dass `*44` aus ist. Eine positive Statusmeldung fehlt. Mit Amtsleitung entfällt auch dieser Warnhinweis. Prüfe deshalb die Funktion in Stufe 1.
5. Öffne **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Festnetz**. Aktiviere **Festnetz verwenden**. Trage als App-Adresse genau `127.0.0.1` ein und als Geheimnis dasselbe `secret` wie in Schritt 1. Lass die Standardports AMI `5038` und WebSocket `8188` stehen. Speichere, um die Verbindung zu prüfen.

Der Sensor **Festnetz verbunden** zeigt die Registrierung einer Amtsleitung an. Ohne Amtsleitung prüfst du in seinen Attributen, ob `app_connected` auf `true` steht. Das bestätigt die Verbindung zwischen ChatAssistant und App.

## SIP-Telefon anmelden

Wähle für den Test **ein** Gerät. Eine zweite Anmeldung kann die erste ersetzen. Der Schalter `listen_lan` betrifft die Verwaltung der App. Das Telefon erreicht den SIP-Anschluss auch bei ausgeschaltetem Schalter.

| Feld am Telefon | Wert |
| --- | --- |
| Server / Registrar / Domain | Private IPv4-Adresse des HA-Rechners im Heimnetz. `127.0.0.1` würde hier auf das Telefon selbst zeigen. |
| Serverport und Transport | `5070` über UDP. Die App-Option `sip_port` gehört zur Amtsleitung. |
| Benutzer und Anmeldename | `caassist` |
| Passwort | `assist_password` aus der Telefon-App |
| Audio | G.711 A-law (PCMA) oder µ-law (PCMU) |
| Tastentöne (DTMF) | RFC 4733 über RTP |

- **Handy mit Softphone, z. B. Linphone:** Verbinde das Handy mit dem Heim-WLAN, erlaube den Mikrofonzugriff und füge ein vorhandenes SIP-Konto mit den Tabellenwerten hinzu. Bei nur einem Serverfeld gib die Adresse mit `:5070` am Ende ein.
- **IP-Tischtelefon:** Öffne die Kontoeinstellungen des Telefons, lege eine eigene SIP-Leitung mit den Tabellenwerten an und aktiviere die Registrierung. Wähle diese Leitung vor dem Anruf aus.

## Stufe 1 – Echo hören

1. Prüfe unter **Einstellungen → Sprachassistenten**, dass noch kein Assistent genau `*44` heißt. Benenne ihn bei Bedarf vorübergehend um.
2. Warte, bis das Telefon das Konto als angemeldet zeigt. Wähle darauf `*44`, sage „Test, eins, zwei“ und halte kurz inne.
3. Du solltest deine eigene Stimme zurückhören. Lege auf. `*43` ist der separate Echotest der Karte.

## Stufe 2 – Eine lokale Frage stellen

1. Lade auf deinem lokalen Ollama-Server ein Modell herunter und deaktiviere Cloud-Funktionen. Füge unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** **Ollama** mit der lokalen Serveradresse hinzu. Richte einen Gesprächsagenten mit diesem Modell ein. Lass Werkzeuge und die Steuerung von Home Assistant ausgeschaltet. Modelle mit `cloud` im Namen, Remote-Modelle oder Modelle ohne Angaben zur Architektur werden abgewiesen.
2. Richte lokale Spracherkennung (STT, z. B. Whisper) und Sprachausgabe (TTS, z. B. Piper) ein und verbinde beide über **Wyoming Protocol** mit Home Assistant. STT muss WAV/PCM mit 16 kHz, 16 Bit und einem Kanal akzeptieren. TTS muss WAV mit 16 Bit und einem Kanal liefern.
3. Verwende für die Dienste private IP-Adressen oder bei lokal erreichbaren Diensten Loopback bzw. `localhost`. Für Wyoming-Apps werden auch `core-whisper`, `core-speech-to-phrase` und `core-piper` akzeptiert. Nutze nur Dienste, die selbst keine Inhalte speichern oder weiterleiten. Es gibt keinen Cloud-Ersatz bei Fehlern.
4. Lege unter **Einstellungen → Sprachassistenten** genau einen Assistenten (Pipeline) namens `*44` an. Wähle den Ollama-Agenten, beide Wyoming-Dienste und jeweils die passende Sprache, z. B. Deutsch. Speichere und rufe erneut `*44` an. Der Name aktiviert den Dialog ab dem nächsten Anruf.
5. Warte den vollständigen Hinweis ab. Auf Deutsch hörst du „Du sprichst mit einem digitalen Assistenten. Deine Sprache wird lokal verarbeitet. Stell eine kurze Frage.“
6. Frage etwa „Wie viel ist drei plus vier?“ und pausiere mindestens 0,6 Sekunden. Die Antwort kommt am Hörer. Du kannst sie mit einer weiteren Frage unterbrechen. Jede Frage beginnt ohne Gesprächsverlauf. Lege zum Beenden auf, auch mitten in der Antwort.

Pro Anruf stehen insgesamt **30 Sekunden** einschließlich Aufbau und Verarbeitung zur Verfügung. Jede Frage dauert höchstens **8 Sekunden**. Die Ausgabe ist auf die ersten 300 Zeichen einer Antwort und 15 Sekunden Audio pro Ausgabe begrenzt.

## Stufe 3 – Sonnenstand per Tastatur abfragen

1. Lass die Pipeline aus Stufe 2 aktiv. Der Tastenkurzbefehl ist ab Werk aus. Öffne im Konfigurationsordner von Home Assistant die Datei `secrets.yaml` und ergänze diese Zeile auf oberster Ebene. Ersetze die Beispielziffern durch sechs eigene zufällige Ziffern und behalte die Anführungszeichen bei. Verwende die PIN nirgendwo sonst.

   ```yaml
   chatassistant_sun_pin: "047295"
   ```

2. Speichere die Datei. Änderungen gelten ab dem nächsten Anruf. Zum Abschalten entfernst du den Eintrag.
3. Rufe `*44` an. Warte den Hinweis ab und öffne das Tastenfeld. Gib vor der ersten Sprachfrage deine PIN und direkt danach `*1#` ein, im Beispiel `047295*1#`. Du hast **einen Versuch pro Anruf** und **10 Sekunden ab der ersten Taste**.
4. Du hörst „Die Sonne steht über dem Horizont.“, „Die Sonne steht unter dem Horizont.“ oder „Der Sonnenstand ist unbekannt.“ Lege danach auf. Die Abfrage liest nur `sun.sun` und schaltet keine Geräte.

Bei falscher, verspäteter oder unvollständiger Eingabe bleibt es still. Lege auf und rufe neu an. Drei falsche PINs im vollständigen Format sperren die Abfrage **5 Minuten** für alle Anrufe der Nebenstelle, auch parallele. Eine richtige PIN vor dem dritten Fehler setzt den Zähler zurück. Die Sperre endet nach Ablauf oder beim Neuladen der Integration. Sprachfragen funktionieren in einem neuen Anruf weiterhin.

## Fehlersuche

| Symptom | Mögliche Ursache | Lösung |
| --- | --- | --- |
| Keine Verbindung oder sofortiges Auflegen | Falscher Server, fehlende Manager-Verbindung oder schon zwei aktive Sitzungen | Am Telefon HA-Adresse und UDP 5070 prüfen. In ChatAssistant `127.0.0.1` und `secret` prüfen. Andere Testanrufe beenden. |
| Registrierung scheitert | Konto deaktiviert oder falsches Passwort | App-Optionen und Netzbereich prüfen, App neu starten und `caassist` mit `assist_password` anmelden. |
| Stille | Mikrofon gesperrt, falscher Codec oder RTP blockiert | Mikrofon freigeben, G.711 wählen und im privaten Netz den Audioweg zur App (UDP 10000–10200) prüfen. |
| Echo statt Assist | Keine passende Pipeline geladen | Namen exakt auf `*44` setzen, speichern und neu anrufen. |
| Anruf endet vor dem Hinweis | Mehrere gleichnamige Pipelines oder ungeeigneter Dienst | Nur eine Pipeline behalten und lokale Adressen, Modell, Werkzeuge, Sprachen und Audioformate prüfen. |
| PIN wirkt nicht | Falsches Format, zu früh, zu spät oder nach einer Frage eingegeben | Sechs Ziffern in Anführungszeichen und RFC 4733 prüfen. Neu anrufen und direkt nach dem Hinweis `PIN*1#` eingeben. |
| Auch die richtige PIN bleibt stumm | Sperre nach drei Fehlversuchen möglich | Fünf Minuten ab dem dritten Fehler warten, dann neu anrufen. |

Für eine gezielte Diagnose kannst du in der Home-Assistant-Logger-Konfiguration unter `logger` → `logs` den Eintrag `custom_components.chatassistant.assist_media: debug` setzen. Dieser Logger schreibt keine Gesprächsinhalte oder PINs. `AudioSocket unavailable` weist auf ein Verbindungsproblem hin, `Local Assist call ended` auf einen allgemeinen Abbruch und `Phone shortcut unavailable` auf einen Lesefehler der Geheimnisdatei. Nicht jeder Abbruch erzeugt einen Eintrag. Lass App-Debug und ausführliche Anbieterprotokolle aus.

## Test-Checkliste

- [ ] Stufe 1 – Ich höre meine Stimme über `*44` zurück.
- [ ] Stufe 2 – Ich höre den Hinweis und eine passende Antwort.
- [ ] Beim Auflegen mitten in der Antwort endet die Wiedergabe. Ein neuer Anruf beginnt mit dem Hinweis.
- [ ] Stufe 3 – Die richtige PIN mit `*1#` liefert eine Sonnenstandsansage.
- [ ] Sperrtest – Ich gebe in drei getrennten Anrufen jeweils eine falsche sechsstellige PIN mit `*1#` ein. Im vierten Anruf bleibt die richtige Eingabe stumm. Nach fünf Minuten höre ich bei einem neuen Anruf wieder die Ansage.
