# Autonomer KI-Türassistent

Entscheidungsvorlage zu [#373](https://github.com/nukleuz80/ha_chatassistant/issues/373) · Phase 1 · Basis `beta` bei `c45ae17` · 19.12.2026

**Vorschlag für 3.0.0 am 01.01.2027** — Bis 27.12. den Dialog an der vorhandenen Türstation mit zwei anpassbaren Vorlagen, lokalem Probelauf und Meldungen nach jeder Antwort bauen. Im Modus „Autonom“ soll die Station sofort übernehmen. Der Bewohner übernimmt anschließend persönlich. Der neue Ablauf bekommt im MVP **keinen Öffner**. Kamerarückkanal und bestätigte Öffnung separat freigeben, sobald Gerätetests und Berechtigungsprüfung bestanden sind.

Drei Entscheidungen vor den Folge-Issues bleiben beim Projektleiter.

1. Reicht die Station für den ersten Release oder ist Betrieb ohne Tablet Voraussetzung? Im zweiten Fall den Kamerapfad zuerst am Gerät prüfen und den Termin neu bewerten.
2. Ist „Ja“ am Innen-Echo plus persönliche Bestätigung akzeptabel? Ein Echo im Haus allein kann die sprechende Person nicht zuverlässig belegen.
3. Darf die Ablageanweisung schon bei einer mündlichen Dienstangabe ertönen? Empfehlung nur nach ausdrücklicher Freigabe je Profil. Jeder kann „DHL“ sagen.

## Ausprobieren

[Interaktiven Entwurf herunterladen](konzept/tuer.html) (auf GitHub über **Download raw file**) und lokal im Browser öffnen. Begrüßung ändern, **Probelauf** wählen, „DHL“ und dann „Unterschrift nötig“ antippen. Alternativ „Vor der Tür?“ oder freien Text eingeben. Für die spätere Innenrückfrage „Privatbesuch“ wählen und ein Ziel eintippen. Danach wechselt die Vorschau von der Besuchereingabe zu den internen Ja/Nein-Tasten. Auf dem Desktop stehen Editor und Ergebnis nebeneinander.

Der Entwurf zeigt eine bereits eingerichtete Beispielklingel. Er arbeitet offline, verwirft Änderungen beim Neuladen und zeigt Meldungen als Text. Die Vorschau startet direkt beim ersten Satz unabhängig vom Übernahmemodus. Sie demonstriert ausgewählte Regeln auf Deutsch. Zeitablauf, Berechtigungen, Audio, Übersetzungen und echte Zustellung sind Gegenstand der Folge-Issues.

| Ablauf am Handy | Paketdienst | Innenrückfrage im Zielbild |
| --- | --- | --- |
| ![Modus, Fragen und aufklappbare Regeln](konzept/handy.png) | ![DHL benötigt nach dem Ablagehinweis eine Unterschrift](konzept/probelauf.png) | ![Nach der Zielfrage ist nur noch die Innenansicht aktiv](konzept/rueckfrage.png) |

![Desktop mit Paketregel und simulierter Frage zur Ablage vor der Tür](konzept/desktop.png)

## Bedienung in der Karte

Unter **Einstellungen → Türklingel → Profil → Türassistent** zuerst den Modus festlegen. Darunter stehen Audioziel, Betriebsbereitschaft und „Ton prüfen“. Nur berechtigte Administratoren bearbeiten und aktivieren den Ablauf.

| Modus | Auslöser bei einem echten, angenommenen Klingelereignis |
| --- | --- |
| Aus (Werkseinstellung) | Normales Klingeln bleibt unverändert. |
| Auf Abruf | Berechtigte Station tippt „KI übernimmt“. |
| Nach X Sekunden | 1–60 s, Vorgabe 15. Annahme oder Ende löscht den Timer. |
| Autonom | Ohne Wartezeit begrüßen, sobald der Audioweg bereit ist. Keine Wartezeit auf Kalender, Kameraaufnahme oder externe Dienste. |

**Standard-Haushalt** startet mit den drei sichtbaren Sätzen im Mockup. **Paket-Fokus** fragt zuerst „Hallo, hier ist der KI-Türassistent. Wer ist da und benötigen Sie eine Unterschrift?“ und klappt die Paketregeln auf. Beide verwenden dieselben Bausteine. Vorlagenwechsel zeigt die Unterschiede und erlaubt Abbrechen. Im MVP bleiben die Schritte fest, alle Sätze, Fragen, Dienstnamen, Stichwörter, Wartezeiten und Ziele sind editierbar. Auch Wiederholung, Abschluss, Innenmeldung und Rückfrage sind eigene Textfelder. Pflichtinformationen zur KI und Verarbeitung vor Aktivierung prüfen.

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

**Paketregeln** greifen bei jeder Antwort, auch mitten in der Zielfrage. Groß-/Kleinschreibung und Satzzeichen normalisieren, ganze Wörter und Wortgruppen abgleichen. „UPS“ trifft nicht auf „Schwups“. Dienstliste initial DHL, DPD, GLS, Hermes, UPS, Amazon. Einträge lassen sich hinzufügen und entfernen. Erste passende Regel gewinnt.

1. Unterschrift, unterschreiben, Postident, Nachnahme oder Zoll → „Bitte warten Sie. Ich rufe jemanden.“ Sofort Hilfe im Haus melden, an Bewohner übergeben. Auch bei „DHL mit Nachnahme“ keine Ablage anbieten.
2. „Darf ich es vor der Tür abstellen?“ → „Bitte nicht vor der Tür abstellen. Klären Sie bei Verlust die Haftung mit Ihrem Dienst.“ Frei änderbarer Hinweis ohne verbindliche Haftungszusage. Noch einmal 12 s zuhören.
3. Eindeutige Dienstangabe → sofort „Sie können das Paket hinter dem Haus ablegen.“ Nur bei bestätigtem, öffentlich geeignetem Text, sonst Bewohner rufen. **Weiter zuhören** für 12 s ab Wiedergabeende. Keine Zielfrage dazwischenschieben.
4. Nach Ablage bei Stille oder „Danke“ beenden. Bei weiterer unklarer Rückfrage, Widerspruch oder verneinter Dienstangabe Bewohner rufen. Kein Kreislauf. Keine Paketregel erteilt eine Öffnungsfreigabe.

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
2. Beim Klingeln go2rtc-Stream exklusiv für die Sprachausgabe reservieren. HA liefert vorgewärmte lokale TTS über [go2rtc Streams](https://go2rtc.org/internal/streams/) an das konfigurierte Ziel. Im Adapter auf den ausgehandelten Codec umsetzen. Alternativ einen bidirektionalen WebRTC-Peer mit Sende- und Empfangsspur betreiben. Medienquelle und Ziel ausschließlich aus geprüfter Konfiguration. Steuer-API intern halten, keine frei eingebbaren Streambefehle.
3. Halbduplex beginnen. Während TTS Eingang verwerfen, nach bestätigtem Wiedergabeende und kurzer Echopause das Mikrofonfenster öffnen. Eingehende Spur zu Mono-PCM für lokale Sprachaktivitätserkennung und STT dekodieren. Bei fehlender Wiedergabebestätigung abbrechen. [Whisper und Piper](https://www.home-assistant.io/voice_control/voice_remote_local_assistant) sind Kandidaten für freie Antworten und Ansagen. Keine automatische Cloud-Ausweichroute.
4. Vor dem ersten Satz bei fehlendem Rückkanal einmal auf die gewählte [Türstation](../wiki/Türklingel.md) wechseln. Sie benötigt offene Karte, Mikrofon und erlaubte Wiedergabe. Bei Ausfall mitten im Satz stoppen und manuelle Annahme anbieten. Kein paralleles Abspielen. Als weitere Option [Assist-Satellit](https://www.home-assistant.io/integrations/assist_satellite) mit Ansage und `ask_question` prüfen. Für freie Namen zuerst Rückgabe des Rohtexts, lokale Pipeline und Abbruch am konkreten Gerät testen.

| Klingel | Bewertung für die Geräteprüfung |
| --- | --- |
| Reolink Video Doorbell PoE | Erster Kandidat. [Gerätebericht zu PCMU/8000](https://github.com/OpenHomeFoundation/roadmap/issues/84) und [go2rtc-RTSP-Hinweise](https://go2rtc.org/internal/rtsp/). Rückkanal direkt an der Klingel testen, danach mit konkurrierender App und Recorder. Keine Zusage für alle Varianten. |
| DoorBird | [LAN-API, Live Audio Transmit](https://www.doorbird.com/downloads/api_lan.pdf?rev=0.33#page=18) als eigener lokaler Adapter möglich. Empfang separat prüfen. Die Hersteller-App kann unterbrechen. |
| Eufy | Der vorhandene Adapter bereitet Streaming vor. [Eufy-Client](https://github.com/bropat/eufy-security-client) dokumentiert modellspezifisches Talkback, etwa E340, und Cloud/P2P-Abhängigkeiten. Kein genereller Nachweis eines lokalen RTSP-Rückkanals. Bis zur Prüfung Station verwenden. |
| Ring | [go2rtc Ring](https://go2rtc.org/internal/ring/) unterstützt Gegensprechen mit Ring-Kontozugang. Damit technisch möglich, für den rein lokalen Betrieb ausgeschlossen. |
| Nest | [Google Device Access](https://developers.google.com/nest/device-access/traits/device/camera-live-stream) verlangt für WebRTC-Audio `recvonly`. Über diesen Weg kein Senden zur Tür. |

**Messziele, noch keine Messwerte** — Bei warmer Station p95 unter 2 s vom Klingeln zum ersten Ton und unter 3 s vom Antwortende zur Folgeansage. Je 20 kalte und warme Durchgänge pro Gerät. Kanalaufbau, STT, Regelwahl und TTS separat messen. Nach 3 s ohne Audiokanal Fallback, nach 5 s ohne STT-Ergebnis Übergabe. Nur feste öffentliche Sätze vorab synthetisieren.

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

**Der Besucher darf nie öffnen können.** Der Dialog besitzt weder Türöffner-Aktion noch Zugriff auf frei wählbare HA-Dienste. Weder „Ja“ im Besucherton noch ein erkannter Name, eine KI-Ausgabe oder ein Audio-Replay sind eine Berechtigung. Türstation als öffentliches Gerät behandeln, dort keine Admin-Sitzung mit erreichbaren Öffnerfunktionen belassen. Vor autonomem Einsatz einen eingeschränkten Stationsmodus oder eine gleichwertige Abschottung verlangen.

**Alexa im Zielbild** — Nach der Warteansage das Außenmikrofon schließen und alle Innenmeldungen ausspielen. Ein ausgewähltes Innen-Echo fragt „Tür öffnen?“ und wartet z. B. 15 s. Die reine Alexa-Media-Player-Ansage hat keinen korrelierten Ja/Nein-Rückweg. [Alexa Actionable Notifications](https://github.com/keatontaylor/alexa-actions) zeigt das Prinzip mit Custom Skill. Vor Produktivbetrieb Verfügbarkeit für DE/EN prüfen. Anfragen nach [Amazon-Vorgaben](https://developer.amazon.com/en-US/docs/alexa/custom-skills/handle-requests-sent-by-alexa.html) validieren, Skill, Konto, Innen-Gerät und einmalige Anfrage zuordnen. Ein öffentliches HA-Ereignis allein genügt nicht. Alternativ innen einen Assist-Satelliten mit Ja/Nein-Auswahl nutzen. Ein normaler Player kann nur die Frage ausgeben.

**Nein** beendet die Anfrage. **Ja** startet die persönliche Bestätigung. Durch Türen hörbare Stimmen und abgespielte Aufnahmen machen eine rein akustische Freigabe unsicher. Ohne Skill direkt [Companion-Push mit Aktionen](https://companion.home-assistant.io/docs/notifications/actionable-notifications/) „Prüfen“ und „Nein“ anbieten. „Prüfen“ verlangt Entsperren und führt zur erneuten authentifizierten Bestätigung mit Klingelprofil und Restzeit. Bei fehlendem Entsperrnachweis keine direkte Aktion vom Sperrbildschirm. Ohne Push kann eine geschützte Innenstation dieselbe Prüfung anbieten.

**Einziger Freigabeweg im Zielbild**

1. HA erzeugt für einen aktiven echten Ruf eine einmalige Anfrage, gebunden an Profil, Sitzung, berechtigten Bewohner und zugelassenes Innengerät. Ablauf spätestens 180 s nach dem ursprünglichen Klingeln, zusätzlich höchstens 30 s für die Bestätigung. Monotone Frist, kein Neustart durch weitere Antworten.
2. Unmittelbar vor Ausführung serverseitig alle Bindungen, frische persönliche Authentifizierung, aktuelle Berechtigung und bestätigte Anwesenheit dieses Bewohners im Haus prüfen. Für mobile Geräte zusätzlich vertrauenswürdigen lokalen Zugang fordern. Ein Standortsignal allein reicht nicht. Bei fehlendem verlässlichem Nachweis nur gesicherte Innenstation zulassen.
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

Schätzung in Codex-Läufen einschließlich zugehöriger Tests, ohne Wartezeit für Review oder Hardware. Die Termine setzen eine Entscheidung am 19./20.12. und eine verfügbare Teststation voraus. Nur ein Karten-Issue gleichzeitig.

| Ziel bis | Paket | Läufe |
| --- | --- | ---: |
| 21.12. | Versionierter Store, Prüfung und Übernahme der Pilotprofile, zwei Vorlagen, deterministische Regeln und Simulation | 2 |
| 23.12. | Station, vier Modi, lokale STT/TTS, Paketfälle, Fristen und Abbruch, Abschottung der Öffner | 2 |
| 24.12. | Mehrfachversand nach jeder Antwort über vorhandene Player-/Echo-Wege, Anwesenheit, Ruhezeit und neutrale Texte | 1 |
| 26.12. | Ein Karten-Issue für mobilen Vorlageneditor, Textvorschau, Probelauf und DE/EN | 2 |
| 27.12. | Integration, Datenschutzprüfung, Regression, Dokumentation und Abnahme mit Station | 1–2 |
| **MVP** | **Opt-in, standardmäßig aus** | **8–9** |

Am 23.12. entscheiden, ob die Station sicher isoliert ist und der Dialog zuverlässig abbricht. Falls nicht, für 3.0.0 auf Editor und Simulation begrenzen. Keine automatische Übernahme ohne bestandene Abnahme. Bei Zeitdruck zuerst die zweite Vorlage zurückstellen. Freigabe und Merge bleiben beim Hauptentwickler.

| Danach | Voraussetzung für Freigabe | Läufe |
| --- | --- | ---: |
| Freie Schrittfolge, JSON-Import/-Export, lokale Hörprobe und optionale lokale KI-Klassifikation | Validierung und identische Pfade in Simulation und Betrieb | 3–4 |
| Rückkanal ohne Tablet | Reolink-Prototyp mit dokumentierter Firmware und Regression bei App-Zugriff, weitere Adapter je 1–2 Läufe zusätzlich | 2–3 |
| Assist-Satellit | Freitext, Abbruch und lokale Verarbeitung nachgewiesen | 1–2 |
| Push, Telegram und freigegebene strukturierte Angaben je Ziel | Datenabfluss und Widerruf geprüft | 2 |
| Persönliche Freigabe innen und per Companion-App | Alle Öffnungswege abgesichert, Wiederholungs- und Konkurrenztests bestanden | 3–4 |
| Alexa-Ja/Nein per Skill | Vorige Freigabeprüfung vorhanden, realer Echo-Test in DE und EN | 2–3 |

### Abnahmeplan für die Umsetzung

| Ebene | Prüffälle und erwartetes Ergebnis |
| --- | --- |
| Simulation ohne Klingel | Künstliche Uhr, reine Texte, simulierte Ausgabekanäle. Standarddialog liefert zwei Meldungen pro Ziel. „DHL“ → „Vor der Tür?“ → „Doch Unterschrift“ liefert drei, genau einen Hilferuf und keine Öffnung. „DHL mit Zoll“ überspringt die Ablage. Stille nach Ablage beendet. |
| HA-Tests | Alle Modi, Annahme kurz vor Timer, Doppelklingeln, zweite Tür, alte STT-Ergebnisse, fehlende Pipeline, Zielausfall, Mitternacht, Reload/Unload und Neustart. Keine verwaisten Tasks, kein Mehrfachversand. Store-Migration, fehlerhafter Import und konkurrierende Revisionen. |
| Sicherheit | Außen-„Ja“, abgespieltes „Ja“, fremdes Handy, alter Push während neuem Ruf, gesperrtes Gerät, unbekannte Anwesenheit, Frist bei 179/180/181 s und Konkurrenz zweier Bewohner. Im MVP stets null Skriptaufrufe, später nur vor Ablauf und mit vollständiger Prüfung höchstens einer. |
| Datenschutz | Markierten Testtext durch alle Pfade schicken. Keine Treffer in Logs, Ereignissen, Diagnose oder persistierten Daten. Keine externen Aufrufe ab Werk. Rechteentzug zwischen Antworten verhindert weiteren Versand. |
| Karte | Node-Tests für Zustandswechsel und Validierung. Browser bei 320/390 px und Desktop, DE/EN, hell/dunkel, Zoom, Tab-Reihenfolge, Screenreader und Touch. Probelauf darf keine echte Aktion erreichen. |
| Geräte | Echo der eigenen Ansage, laute Umgebung, unterbrochene Wiedergabe, konkurrierende Hersteller-App, manueller Abbruch und kalter Start. Latenzen und Erfolgsquote je Modell dokumentieren. |

Je Folge-PR gezielte Tests plus vollständige HA- und Node-Suiten, mindestens 95 % Abdeckung für geändertes Verhalten und Prüfung der betroffenen Quality-Scale-Regeln. Die Mockups in dieser Phase zeigen ausschließlich die Bedienidee.
