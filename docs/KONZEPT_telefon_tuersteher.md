# Entwurf: Telefon-Türsteher (#438)

Stand 24.12.2026, noch nichts gebaut. Vier Entscheidungen stehen am Ende.

## Was er tut

Nimmt am Festnetz niemand ab, geht ein Assistent ran. Er sagt, dass er ein
Assistent ist, fragt nach Name und Anliegen, verabschiedet sich und schickt eine
kurze Zusammenfassung aufs Handy. Ab Werk ist er aus.

1. Es klingelt überall wie bisher.
2. Nach 25 Sekunden nimmt der Assistent an. Die Zeit ist einstellbar.
3. Ansage, dann höchstens zwei Fragen.
4. Push: Nummer, Name, Anliegen, dazu „Zurückrufen“ und „Ignorieren“.

Bekannte Nummern aus dem Telefonbuch klingeln immer durch. Der Assistent
nimmt sie nie an.

## Ansage

> Guten Tag. Hier ist ein automatischer Assistent, der Anruf wurde
> nicht angenommen. Was Sie sagen, wird in Text umgewandelt und als kurze Nachricht
> weitergegeben. Der Ton wird nicht gespeichert. Wenn Sie das nicht möchten,
> legen Sie einfach auf. Sonst sagen Sie nach dem Ton bitte Ihren Namen und
> worum es geht.

Der Hinweis auf
Assistent, Textumwandlung und Weitergabe lässt sich nicht abschalten. Der
Familienname kommt in der Ansage nicht vor.

## Einwilligung

- Erst Ansage, dann Ton, dann Zuhören. Vor dem Ton wird nichts verarbeitet.
- Wer danach spricht, handelt wie bei einem Anrufbeantworter. Wer schweigt, wird
  nach 8 Sekunden einmal gefragt, danach endet der Anruf.
- Ton wird nie gespeichert, auch nicht kurz auf der Platte.
- Gespeichert wird nur die Zusammenfassung im Anrufbuch, mit dessen
  Speicherdauer. Ein Wortprotokoll gibt es nicht.
- Läuft Spracherkennung, Stimme oder KI in der Cloud, geht das Gesprochene
  dorthin. Das steht beim Einschalten, und die Ansage sagt dann zusätzlich
  „über einen Online-Dienst“.

Das ist ein vorsichtiger Vorschlag, keine Rechtsprüfung. In Deutschland ist das
heimliche Aufnehmen von Gesprächen strafbar (§ 201 StGB). Ob eine Umwandlung in
Text ohne gespeicherten Ton darunterfällt, ist nicht abschließend geklärt. Deshalb
wird vorher angesagt und nichts mitgeschnitten. Der Hinweis zur Prüfung vor dem
Einschalten gehört auch ins Wiki.

## Werbeanrufe

Die KI ordnet das Anliegen nur in feste Gruppen ein: privat, Termin oder
Lieferung, Werbung, unklar. Nur bei eindeutiger Werbung sagt der Assistent „Kein
Interesse, bitte rufen Sie nicht mehr an“ und legt auf. Im Zweifel nimmt er eine
Nachricht an. Auch Werbeanrufe stehen im Anrufbuch, eine Push kommt dafür nicht.

## Schutz

- Was Anrufer sagen, ist für die KI nur Text. Sie hat keine Werkzeuge, steuert
  nichts im Haus und öffnet keine Tür.
- Der Assistent verrät nichts: nicht wer hier wohnt, nicht ob jemand zu Hause ist
  oder wann jemand zurückkommt. Er spricht nur feste Sätze.
- Höchstens 2 Minuten pro Anruf, ein Anruf gleichzeitig, 20 am Tag.
- Die angezeigte Nummer kann gefälscht sein. Eine Nummer aus dem Telefonbuch
  bekommt deshalb nur das normale Klingeln, keine weiteren Rechte.
- Fällt Spracherkennung oder Stimme aus, nimmt der Assistent nicht an, und es
  klingelt normal weiter.

## Technik

Der Tonweg vom Telefon zu Home Assistant ist da: Die interne Nebenstelle `*44`
nutzt ihn schon (`assist_media.py`, AudioSocket). Neu sind:

- ein eigener Weg in der Telefon-App, der einen klingelnden Anruf an den
  Assistenten übergibt. Dafür braucht es eine neue Version der App.
- ein Ablauf mit festen Sätzen. Er nutzt Spracherkennung und Stimme des
  Türassistenten, aber nicht dessen Klingel-Teile.
- eine Seite in den Einstellungen und die Anzeige im Anrufbuch.

Grenzen:

- Es geht nur, wenn die Telefon-App auf demselben Rechner wie Home Assistant läuft.
- Nimmt der Assistent an, hören auch die anderen Telefone an der FRITZ!Box auf zu
  klingeln. Ab da zahlt der Anrufer wie bei einem Anrufbeantworter.
- Ist an der FRITZ!Box ein Anrufbeantworter mit kürzerer Zeit eingestellt, nimmt
  der zuerst ab.

## Bauen

1. **PR A:** Telefon-App und Backend, ab Werk aus. Tests mit nachgestellten Anrufen:
   bekannte Nummer klingelt durch, Werbung wird beendet, Nachricht kommt an,
   Ausfall lässt normal weiterklingeln, vor dem Ton wird nichts verarbeitet.
2. **PR B:** Einstellungen, Karte, Wiki und Datenschutztexte in Deutsch und Englisch.
3. **Test** mit einem echten Anruf vom Handy, bevor es jemand anderes einschaltet.

Später möglich: das laufende Gespräch in der Karte übernehmen.

## Entscheidungen

| Frage | Empfehlung | Andere Möglichkeit |
| --- | --- | --- |
| Wann nimmt er an? | Nur wenn 25 Sekunden niemand abnimmt | Zusätzlich sofort, solange „Nicht stören“ oder die Ruhezeit gilt |
| Wie stimmt der Anrufer zu? | Ansage und Ton wie beim Anrufbeantworter | Taste 1 drücken. Sicherer, aber manche legen dann auf |
| Was wird gespeichert? | Nur die Zusammenfassung | Zusätzlich das Wortprotokoll, nur nach Taste 1 |
| Darf Cloud-KI mithören? | Ja, mit klarem Hinweis und Zusatz in der Ansage | Nur lokale Spracherkennung und KI |
