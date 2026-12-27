# Konzept: Das Haus als Chat-Partner

Stand 27.12.2026. Version 1 entsteht im selben Zweig.

## Was es tut

In einem Messenger-Chat schreibt jemand „Haus, ist die Haustür zu?“ oder
„Haus, Licht im Kinderzimmer aus“. Home Assistant antwortet im selben Chat. Die
Familie braucht dafür keine App und keinen Zugang zu Home Assistant.

Version 1 läuft mit WhatsApp, Signal, Telegram, Matrix und Discord, also mit den
Konten, die in ChatAssistant schon verbunden sind. Ab Werk ist alles aus.

## Wann es antwortet

Pro Chat wird eine von zwei Arten gewählt:

- **Mit Anredewort** (Vorgabe „Haus“, änderbar). Die Nachricht muss damit
  beginnen, gefolgt von Komma, Doppelpunkt oder Ausrufezeichen, oder mit
  „@Haus“. „Haus ist schön“ löst nichts aus.
- **Eigener Chat.** Jede Textnachricht der freigegebenen Personen gilt dem Haus.

Keine Antwort bekommen nicht freigegebene Personen, auch keine Absage. So erfährt
niemand Fremdes, dass es die Funktion gibt.

## Wer darf was

Ein Administrator legt fest:

1. **Chats:** in welchen Chats das Haus zuhört.
2. **Personen je Chat:** „nur fragen“ oder „auch schalten“. Geprüft wird die
   Messenger-ID des Absenders (Nummer, Konto-ID), nie der Anzeigename. In Gruppen
   heißt das: der einzelne Absender, nicht die Gruppe.
3. **Geräte:** eine Liste, je Gerät „fragen“ oder „fragen und schalten“.

Geschaltet wird nur, wenn Person und Gerät beide freigegeben sind.

**Nie schaltbar** in Version 1, auch wenn jemand es einstellen wollte: Schlösser,
Alarmanlagen, Ventile, Skripte, Szenen, Automationen, Taster und Helfer, dazu alle
Abdeckungen außer Rollladen, Jalousie, Vorhang, Plissee und Markise. Eine
Abdeckung ohne Geräteklasse könnte ein Garagentor sein und bleibt deshalb gesperrt.
Schalter sind nur schaltbar, wenn Home Assistant sie als Steckdose führt. Ein
Türöffner hängt oft an einem einfachen Schalter und ist sonst nicht zu erkennen.
Gesperrt ist außerdem alles, was zu einem Gerät mit Schloss, Alarmanlage oder Tor
gehört, und jede Gruppe mit einem gesperrten Mitglied.

Abfragen lassen sich alle ausgewählten Geräte, auch Schlösser und Tore.

## Was Assist wirklich erreicht, und wie die Auswahl hält

Geprüft am Quelltext und mit Tests in Home Assistant 2026.10.4 und 2026.12.3:

- Ein normaler Assist-Aufruf (`conversation.process`) kennt **eine** gemeinsame
  Freigabeliste für alle. Einen Filter pro Aufruf oder Person gibt es nicht.
- Er führt außerdem Satz-Auslöser von Automationen und eigene Absichten aus. Die
  halten sich an keine Geräteliste.
- KI-Agenten bekommen die Werkzeuge, die in ihren Einstellungen stehen, auch
  Skripte, MCP-Server oder die Websuche. Ihr Vorgabetext darf Zustände beliebiger
  Entitäten enthalten.

Eine Bitte im Prompt reicht als Schutz also nicht. Deshalb ruft das Haus Assist nie
auf dem normalen Weg auf:

**Eingebauter Assist-Agent.** Er erkennt nur den Satz und liefert Absicht, Name,
Bereich und Werte. Das ist ein eigener Schritt ohne Ausführung. Danach sucht
ChatAssistant die passenden Geräte ausschließlich in der eigenen Auswahl und führt
selbst aus. Erlaubt ist eine feste Liste von Absichten: Zustand, Wetter,
Temperatur, an und aus, Helligkeit, Position, Solltemperatur.

**KI-Agent.** Er bekommt für diesen Aufruf statt seiner eigenen Werkzeuge genau
zwei: „Geräte lesen“ und, nur bei Schaltrecht, „Gerät schalten“. Beide prüfen
selbst jedes Gerät. Auch der Vorgabetext wird durch einen eigenen ersetzt.
Angeboten werden nur Agenten aus Home Assistant selbst, deren Werkzeuge
nachweislich über diesen Weg laufen (dieselbe Prüfung wie bei der
Protokoll-Auswertung), und nur ohne eingeschaltete Websuche oder
Code-Ausführung. Andere Agenten erscheinen nicht in der Auswahl.

**Wenn sich Home Assistant ändert.** Seit 2026.12 liefert die Satzerkennung eine
Liste statt eines Ergebnisses und heißt anders. Beide Formen werden unterstützt.
Fehlt die Schnittstelle, sieht sie anders aus oder holt ein KI-Agent seine Werkzeuge
nicht mehr über den bekannten Weg, antwortet das Haus nicht und schreibt eine Zeile
ins Protokoll. Auf den normalen Assist-Aufruf weicht es nie aus.

Beide Wege enden in derselben Prüfung direkt vor dem Dienstaufruf. Ein
missverstandener Satz, eine eingeschleuste Anweisung oder ein falsch antwortendes
Modell kann damit höchstens ein ausgewähltes Gerät schalten, und nur für eine
Person mit Schaltrecht. **Die Beschränkung ist also verbindlich, „auch schalten“
kann in Version 1 enthalten sein.**

Zusätzlich gilt die Assist-Freigabe von Home Assistant. Wird ein Gerät dort
entzogen, kennt es das Haus ab der nächsten Nachricht nicht mehr.

Eine Grenze bleibt: Hängt eine Automation an einer freigegebenen Lampe, läuft sie
wie bei jedem anderen Schalten auch.

## Keine Schleifen

- Nachrichten vom eigenen Konto werden nie beantwortet. Wer das verbundene Konto
  selbst nutzt, kann das Haus deshalb nicht von dort aus fragen.
- Jede Antwort beginnt mit „🤖“ und dem Anredewort. Nachrichten, die mit „🤖“
  beginnen, werden übergangen. Das ist dieselbe Kennung wie bei der automatischen
  Antwort (#698), beide reagieren also nicht aufeinander.
- Übergangen werden auch Bots, Kanäle, Gruppen-Ereignisse, weitergeleitete,
  gelöschte und bearbeitete Nachrichten und alles, was älter als zwei Minuten ist.
  Nach einem Neustart wird nichts nachträglich geschaltet.
- Höchstens 10 Fragen je Chat in fünf Minuten und 60 je Stunde im ganzen Haus.
  Danach schweigt es und schreibt eine Zeile ins Protokoll.

## Ich selbst: das eigene Konto

Bei WhatsApp und Signal ist das verbundene Konto oft das Handy desjenigen, der alles
einrichtet. Ausgerechnet diese Person kann das Haus in Version 1 nicht fragen. Der
Dialog sagt das.

Der Grund: Für die Messenger sieht alles gleich aus, was das Konto sendet, ob am Handy
getippt, in der Karte geschrieben, geplant, von einer Automation geschickt oder von der
Familiengruppe aus einem anderen Messenger gespiegelt. Gespiegelte Texte stammen von
anderen Personen. Würde einer davon als „Ich selbst“ gelten, hätte ein Fremder die Rechte
des Besitzers. Sicher wird es erst, wenn jeder Sendeweg aller fünf Module eine
Nachricht vor dem Senden vormerkt, damit auch ein Echo erkannt wird, das vor der
Sendebestätigung eintrifft. Eine gemeinsame Stelle dafür gibt es heute nicht.

Das wird ein eigener, zweiter Schritt: Vormerkung in allen Modulen, Freigabe „Ich
selbst“ ab Werk aus, immer nur mit Anredewort.

## Datenschutz

Beim Einrichten steht deutlich da:

- Frage und Antwort liegen beim Messenger-Anbieter und auf den Handys aller, die im
  Chat sind. In einer Gruppe lesen alle mit, ob die Haustür offen ist.
- Bei einem Cloud-Agenten gehen die Frage und die Zustände der ausgewählten Geräte
  zusätzlich an dessen Anbieter. Der eingebaute Agent arbeitet lokal.

Der Agent bekommt nur die Nachricht, nicht den Chatverlauf und keine Namen oder
Nummern. Im Protokoll von Home Assistant stehen weder Texte noch Kontakte.

## Was es schon gibt, und was hier neu ist

- Für Telegram gibt es Vorlagen aus der Community, die Nachrichten an Assist
  weitergeben, mit einer Liste erlaubter IDs
  ([Vorlage](https://community.home-assistant.io/t/760429),
  [zweite Vorlage](https://community.home-assistant.io/t/blueprint-to-use-your-telegram-bot-for-assist-commands/951091)).
  Das Prinzip ist nicht neu.
- Für Signal zeigt Home Assistant selbst, wie eine Nachricht eine Automation
  auslöst ([Anleitung](https://home-assistant.io/integrations/signal_messenger)).
- Diese Wege nutzen den normalen Assist-Aufruf und damit die
  [gemeinsame Freigabeliste](https://www.home-assistant.io/voice_control/voice_remote_expose_devices/).

Neu ist die Verbindung: fünf Messenger mit einer Einrichtung ohne YAML, Rechte je
Person und Gerät, und eine Auswahl, an der auch ein KI-Agent nicht vorbeikommt.
Eine Lösung mit all dem habe ich bei einer kurzen Suche nicht gefunden. Das ist
kein Beleg, dass es keine gibt, und taugt nicht als Werbeaussage.

## Nicht in Version 1

- Fragen vom verbundenen Konto selbst (siehe „Ich selbst“)
- Schlösser, Alarm, Tore und Türöffner schalten, auch nicht mit Rückfrage oder PIN
- Xplora-Uhr: eigener Nachrichtenweg außerhalb der Messenger-Module
- Sprachnachrichten, Fotos und Rückfragen mit Gedächtnis („und im Bad?“)
- Szenen, Skripte, Einkaufsliste, Timer, Farben, Lautstärke
- Meldungen, die das Haus von sich aus schickt
- Verschiedene Gerätelisten je Chat oder Person
