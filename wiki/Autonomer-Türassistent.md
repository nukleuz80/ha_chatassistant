🏠 [Start](Home) · 🇬🇧 [English version](Autonomous-Door-Assistant)

## Autonomer Türassistent (Vorschau)

Beim echten Klingeln spricht ChatAssistant direkt über die Klingel mit dem Besuch. Die Vorlage fragt nach dem Anliegen und unterscheidet etwa zwischen Besuch und Paketlieferung. **Der Assistent öffnet die Tür nie automatisch.** Im autonomen Modus sind Türöffner-Skript und Öffnen per Push für dieses Profil deaktiviert.

Der Ton wurde an der Eufy T8200 getestet. Der Ablauf ist noch nicht im Alltag erprobt. ChatAssistant versucht, einen laufenden Eufy-Livestream mitzunutzen, und beendet ihn anschließend nicht selbst. Ein unterbrechungsfreies Livebild ist dabei noch nicht am Gerät bestätigt.

## Türstation einrichten

1. Prüfe, ob Home Assistant auf FFmpeg und eine Assist-Pipeline mit Spracherkennung (STT) und Sprachausgabe (TTS) zugreifen kann. Die Klingel muss über `eufy-security-ws` Livestream und Gegensprechen unterstützen. Nutze den WebSocket nur im vertrauenswürdigen Netz ohne Portfreigabe.
2. Öffne **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Türklingel → Türklingel-Bild & Liveansicht**. Erstelle oder bearbeite ein [Klingelprofil](Türklingel). Gib einen Namen an, wähle Klingel-Entität und Kamera und aktiviere das Profil.
3. Trage unter **Eufy-WS-URL** die Adresse des WebSocket-Servers mit `ws://` oder `wss://` ohne Zugangsdaten ein. Gib die Seriennummer der Klingel an und wähle die **Assist-Pipeline für autonomen Betrieb**. Mit **Direkt auf Eufy-Klingeln hören** ersetzt im autonomen Betrieb das Eufy-Signal den Entitätsauslöser.
4. Wähle unter **Innenmeldungen nach jeder Antwort** bei Bedarf Handy-Push, Echo oder Mediaplayer. Die Meldungen nennen Kategorien wie „Paketlieferung an der Tür“. Ruhezeiten gelten für alle Ziele. Lautsprecher melden sich nur, wenn mindestens eine Person in Home Assistant den Zustand `home` hat.
5. Lass den **Freigabesensor für Paketablage** zunächst leer. Prüfe vor der Freigabe den Ablageort weiter unten. Wähle als Gesprächsablauf die Vorlage und speichere das Profil zunächst mit **Aus**, wenn du zuerst den Probelauf machen möchtest.
6. Öffne als Administrator in der ChatAssistant-Karte **Einstellungen → Türklingel**. Wähle bei deiner Station den Modus und klicke auf **Übernehmen**. ChatAssistant lädt neu, laufende Gespräche können enden.

| Modus | Beim Klingeln |
| --- | --- |
| Aus | Der Türassistent bleibt aus. |
| Assistiert | Eine Station übernimmt das Gespräch über den bisherigen KI-Türassistenten. Aktiviere ihn mit Pipeline unter **Türklingel → KI-Türassistent** in den Integrationsoptionen. |
| Autonom | Die Klingel spricht und hört selbst. Zum Testen am Gerät den echten Klingeltaster drücken. |

## Paketablage freigeben

Die Vorlage fragt den Paketdienst, ob eine Unterschrift nötig ist. Bei „Ja“ bittet sie um Hilfe im Haus. Bei „Nein“ darf sie mit Freigabe sagen **„Sie können das Paket hinter dem Haus ablegen.“** Prüfe, ob dieser Ort passt.

Wähle im Profil eine Entität aus der Domäne `sensor`. Lass sie nur für eine heute erwartete Lieferung den Namen des Paketdienstes melden, etwa `DHL`. Der Zustand muss bis auf Groß- und Kleinschreibung genau zum erkannten Dienst passen. Die Vorlage kennt DHL, DPD, GLS, Hermes, UPS und Amazon. Die letzte Aktualisierung (`last_updated`) muss von heute und höchstens 30 Minuten alt sein. Fehlt die Freigabe, führt die Vorlage zum Hilfeschritt. Schreibe den Ablageort nur in den geschützten Schritt.

## Ablauf bearbeiten und testen

Öffne **Ablauf bearbeiten** an der Station. Beginne mit der Vorlage.

1. Wähle einen Schritt oder **Schritt hinzufügen**. Gib den Satz ein und wähle **Freitext**, **Ja oder Nein**, **Auswahl** oder **Abschlusssatz**. Mit **Als Start wählen** legst du den Einstieg fest. Die Pfeile sortieren nur die Liste.
2. Lege für jeden Weg ein Ziel fest. Trenne Stichwörter einer Regel durch Kommas, etwa `Paket, Lieferung`. Die erste passende Regel gewinnt. Eine Auswahl braucht mindestens eine Regel. Verbinde alle Schritte ohne Schleifen, höchstens 40 pro Ablauf.
3. Setze für Fragen ein Zeitlimit von 1 bis 30 Sekunden und ein Ziel **Bei Zeitüberschreitung**. **Einmal nachfragen** erlaubt einen weiteren Versuch etwa bei Stille. Ein leeres Feld überspringt ihn.
4. Starte **Probelauf**. Gib „DHL“ und dann „Nein“ ein. Die Vorlage nimmt den Weg ohne Lieferfreigabe. Mit **Von vorn** und **Stille** prüfst du den Zeitablauf. Der Test verwendet nur Text, keine Geräte, Benachrichtigungen oder echten Sensorwerte.
5. Wechsle zurück zu **Bearbeiten** und klicke auf **Speichern**. Wähle an der Station **Eigener Ablauf → Übernehmen**, falls noch die Vorlage aktiv ist. **Vorlage wiederherstellen** löscht nach Bestätigung den eigenen Ablauf und ungespeicherte Änderungen. Zum vorübergehenden Wechsel genügt die Auswahl **Vorlage** an der Station.

### „Wie bitte?“ und Englisch

Mit **Nachfragen werden automatisch beantwortet** wiederholt der Assistent bei „Wie bitte?“ die aktuelle Frage, ohne den zusätzlichen Antwortversuch zu verbrauchen. „English please“ wechselt für das weitere Gespräch auf Englisch und wiederholt die Frage. Nach drei Wiederholungen im selben Schritt führt eine weitere Nachfrage zum Hilferuf und beendet den Dialog. „Stopp“ bricht das Gespräch ab.

STT und TTS wechseln die Sprache jeweils nur, wenn der Anbieter Englisch unterstützt. Für eigene Schritte ohne englischen Text verwendet der Assistent englische Standardsätze. Prüfe das im Probelauf.

## Ereignisse und Rückfrage ans Haus

`chatassistant_door_step` meldet `session`, `step`, `number` (Schrittzähler) und `timestamp`. Beispiele für `step` sind `K` (Start), `B` (erste Ansage), `repeat`, `language_en`, `failed` und `ended`. Das Ereignis enthält keinen Gesprächstext.

Aktiviere bei einem Abschlusssatz **Im Haus nachfragen (keine Türöffnung)**. Warte auf `chatassistant_door_decision` mit `state: requested`. Der Admin-Dienst `chatassistant.door_decision` akzeptiert für diese `session` einmalig `answer: true` oder `answer: false` innerhalb von höchstens 15 Sekunden. Das Ergebnisereignis meldet `yes`, `no`, `expired` oder `cancelled`. Auch „Ja“ betätigt keinen Türöffner.

Diese Beispielautomation beantwortet **jede** solche Rückfrage sofort mit „Nein“. Aktiviere sie nur für den Test.

```yaml
alias: Türassistent im Test ablehnen
triggers:
  - trigger: event
    event_type: chatassistant_door_decision
    event_data:
      state: "requested"
actions:
  - action: chatassistant.door_decision
    data:
      session: "{{ trigger.event.data.session }}"
      answer: false
```

## Datenschutz

ChatAssistant speichert kein Gesprächsaudio. Für ein Textprotokoll müssen **Gesprächsprotokolle speichern** und im Profil **Um Zustimmung zum Protokoll bitten** aktiv sein. Erst nach einem ausdrücklichen „Ja“ oder „Yes“ wird der folgende Dialog für Administratoren mitgeschrieben. Ein „Nein“ lässt das Gespräch ohne Protokoll weiterlaufen.

Die Spracherkennung verarbeitet bereits die Antwort auf die Zustimmungsfrage. Wähle lokale STT- und TTS-Anbieter, wenn Sprache und Texte im Haus bleiben sollen. Echo und Handy-Push übermitteln Meldungskategorien an externe Dienste.

## Fehlersuche

* **Kein Gespräch** – Prüfe aktives Profil, Modus und Klingelsignal. Testklingeln startet keinen autonomen Dialog. Während eines laufenden Besuchs startet kein zweiter.
* **Kein Ton oder früher Abbruch** – Prüfe WebSocket-Adresse, Seriennummer, Gegensprechen, FFmpeg und beide Sprachdienste. Das Zeitlimit des Klingelprofils begrenzt das gesamte Gespräch. Teste zunächst bei geschlossenem Livebild.
* **Keine Innenmeldung** – Prüfe Ziele, Ruhezeit und Anwesenheit. `delivery_failed` im Schritt-Ereignis weist auf eine fehlgeschlagene Benachrichtigung hin.
