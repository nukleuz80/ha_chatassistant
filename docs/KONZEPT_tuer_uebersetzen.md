# Konzept: Gegensprechen an der Tür live übersetzen

Stand 28.12.2026 · Brainstorm 2d7d1889 · frühestens 1.2.0 · noch kein Code

## Ziel

An der Tür steht jemand, der kein Deutsch spricht, zum Beispiel ein Paketbote. Du liest auf dem
Handy, was er sagt, und antwortest auf Deutsch. Er hört die Antwort in seiner Sprache.

## So sieht es aus

Im Klingelfenster kommt neben **Sprechen** der Knopf **Übersetzen** dazu.

```
┌ Haustür ─────────────────────── ● Live ┐
│              [ Kamerabild ]            │
│  Sprache:  [Polnisch] Englisch  Mehr…  │
│                                        │
│  Besucher   Ich habe ein Paket für     │
│             Ihren Nachbarn.            │
│             Mam paczkę dla sąsiada.    │
│                                        │
│  Du         Legen Sie es bitte vor     │
│             die Tür.      ✓ gesprochen │
│                                        │
│  [Vor die Tür legen] [Komme gleich]    │
│  [ Halten und Deutsch sprechen ]  [⌨]  │
│                             [Beenden]  │
└────────────────────────────────────────┘
```

1. Es klingelt, du tippst auf **Übersetzen** und wählst die Sprache.
2. Der Besucher hört in seiner Sprache: „Dieses Gespräch wird automatisch übersetzt. Bitte sprechen
   Sie nach dem Ton.“
3. Was er sagt, steht groß auf Deutsch da, das Original klein darunter.
4. Du antwortest: Satz antippen, halten und sprechen oder tippen.
5. Er hört die Antwort. Danach hört die Tür wieder zu, bis du beendest.

Es spricht immer nur eine Seite. Während die Tür spricht, hört sie nicht zu, sonst würde sie sich
selbst übersetzen.

## Was es schon gibt

| Baustein | Heute | Für die Übersetzung |
|---|---|---|
| Ton von der Eufy-Klingel | Mithören und Zuhören mit Sprechpausen-Erkennung | nutzbar |
| Ansagen an der Eufy-Klingel | Text wird gesprochen, auch Schnellantworten | nutzbar, Sprache je Satz wählen |
| Spracherkennung | eine Sprache aus der Sprachpipeline | Sprache je Seite wählen |
| Übersetzung | Messenger und Untertitel über eine KI-Aufgabe | nutzbar |
| Türassistent | schaltet bei englischen Besuchern auf Englisch um | später um weitere Sprachen erweitern |
| QR-Klingel | Gespräch über den Browser des Besuchers | eigener Schritt, siehe Stufe 3 |

Neu sind der Ablauf im Wechsel, die Sprachwahl und die Ansicht. Eine neue Bibliothek ist nicht nötig.

## Stufen

### Stufe 1: Fertige Sätze in fremden Sprachen

Du wählst die Sprache und tippst einen Satz an, zum Beispiel „Bitte vor die Tür legen“, „Ich komme
gleich“, „Bitte beim Nachbarn abgeben“ oder „Bitte warten“. Die Tür spricht ihn.

- Die Übersetzungen der Standardsätze liegen bei. Dafür braucht es keine KI.
- Eigene Schnellantworten übersetzt die KI-Aufgabe einmal beim Speichern. Du siehst das Ergebnis und
  kannst es ändern.
- Häufige Ansagen bleiben im Arbeitsspeicher, damit sie beim nächsten Mal schneller starten.
- Kein Mikrofon, keine Aufnahme, keine Spracherkennung.

Das hilft schon, wenn du nur etwas sagen willst, und hat am wenigsten Risiko.

### Stufe 2: Gespräch in beide Richtungen

Der Ablauf von oben für Eufy-Klingeln. Beide Richtungen laufen über den Server:

```
Besucher → Klingel → Spracherkennung (seine Sprache) → Übersetzung → Text auf deinem Gerät
Du       → Karte   → Spracherkennung (Deutsch)       → Übersetzung → Sprachausgabe → Klingel
```

**Sprache erkennen.** Eine Spracherkennung in Home Assistant braucht die Sprache meist vorher. Deshalb
wählst du sie zuerst selbst. Zuletzt benutzte Sprachen stehen vorn. Danach gibt es zwei Wege für eine
Automatik, die ein Versuch vergleicht:

- **Whisper im Haus** mit automatischer Erkennung, falls die Einrichtung das zulässt.
- **KI-Aufgabe mit Ton:** Ein Aufruf liefert Sprache, Text und Übersetzung. Ob die gewählte KI Ton
  annimmt, ist nicht geprüft. Der Ton ginge dann an den Anbieter.

### Stufe 3: QR-Klingel und Türassistent

- **QR-Klingel:** Der Besucher nutzt sein eigenes Handy. Der Browser meldet dessen Sprache, die Wahl
  entfällt meistens. Er kann mitlesen, statt nur zu hören. Die Seite selbst erscheint in seiner Sprache.
- **Türassistent:** Er begrüßt heute auf Deutsch und wechselt nur zu Englisch. Er bekäme weitere
  Sprachen, und die Zusammenfassung bliebe Deutsch.
- **Reolink und Ring** erst, wenn Sprechen dort überhaupt geht (Konzept Türklingel für jede Kamera).

## Wie schnell ist das?

Geschätzt, nicht gemessen: 3 bis 7 Sekunden je Wechsel. Dazu gehören Sprechpause, Erkennung,
Übersetzung und Sprachausgabe. Die Klingel muss beim ersten Mal zusätzlich aufwachen.

- Die Karte zeigt sofort, was gerade passiert: „Hört zu“, „Übersetzt“, „Spricht“.
- Fertige Sätze überspringen Erkennung und Übersetzung.
- Vor Stufe 2 messen wir zehn Wechsel an der echten Klingel. Dauert der mittlere Wechsel über
  8 Sekunden, bleibt es bei Stufe 1. Die Grenze ist ein Vorschlag.

## Datenschutz

- **Ab Werk aus.** Ein Administrator schaltet es je Klingel ein.
- **Hinweis zuerst:** Die Tür hört erst zu, wenn der Hinweis ganz gesprochen ist.
- **Nichts wird gespeichert:** Ton und Text sind nach dem Gespräch weg. Ein Protokoll gibt es nur mit
  Zustimmung des Besuchers, wie beim Türassistenten.
- **Cloud sichtbar machen:** Bei der Einrichtung steht, wohin Ton und Text gehen. Ganz im Haus geht es
  nur, wenn Spracherkennung, Übersetzung und Sprachausgabe alle lokal laufen.
- Ob der Hinweis rechtlich reicht, klärt dieses Konzept nicht. Vor einer Veröffentlichung prüfen lassen.

## Sicherheit

- **Übersetzter Text löst nie etwas aus.** Er öffnet keine Tür und startet keine Automation. Der
  Türöffner bleibt der eigene Knopf mit Rückfrage.
- Text des Besuchers geht als Inhalt an die KI, nicht als Anweisung. Die Antwort wird nur angezeigt.
- Das Original steht immer dabei. Ein Hinweis erinnert daran, dass Übersetzungen falsch sein können.
- Rechte wie beim Sprechen: Bei Eufy dürfen das heute nur Administratoren.

## Wenn etwas nicht klappt

| Fall | Verhalten |
|---|---|
| Nichts verstanden | Die Tür bittet einmal um Wiederholung, danach entscheidest du |
| Übersetzung fällt aus | Original anzeigen, fertige Sätze gehen weiter |
| Keine Stimme für die Sprache | Sprache steht nicht zur Wahl |
| Verbindung zur Klingel weg | Meldung, Knopf **Neu verbinden** |
| Zweites Gerät tippt auf Übersetzen | Es sieht mit, sprechen darf nur eines |

## Prüfung

- Tests ohne Gerät: Wechsel, Abbruch, Zeitlimits, fehlende Sprache, Ausfall jedes Dienstes, kein Ton im
  Speicher nach dem Ende, Rechte.
- An der Klingel: Polnisch, Englisch und Türkisch mit je zehn Sätzen, bei Ruhe und Straßenlärm.
- Jemand, der die Sprache spricht, hört die mitgelieferten Sätze gegen.

## Entscheidungen

1. **Womit anfangen?** Empfehlung: Stufe 1 bauen, parallel an der Klingel messen, dann Stufe 2.
2. **Welche Sprachen liegen bei?** Empfehlung: Englisch, Polnisch, Türkisch, Rumänisch, Ukrainisch,
   Russisch. Weitere über die KI-Aufgabe.
3. **Deutsche Übersetzung auch vorlesen?** Empfehlung: nur Text, Vorlesen als Schalter.
4. **Welche Dienste?** Empfehlung: die vorhandene Übersetzungs-KI und die Stimmen von Home Assistant
   Cloud, lokale Dienste wählbar.
