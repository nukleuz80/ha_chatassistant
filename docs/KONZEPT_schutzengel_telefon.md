# Konzept: Schutzengel fürs Telefon der Eltern

Stand 25.12.2026, noch nichts gebaut. Grundlage ist der [Telefon-Türsteher](KONZEPT_telefon_tuersteher.md). Die Entscheidungen für Jan stehen am Ende.

## Kurz gesagt

Ruft bei den Eltern eine unbekannte Nummer an, geht zuerst ein Assistent ran und fragt nach Name und Anliegen. Die Familie bekommt einen Push, liest mit und tippt **Durchstellen**, **Übernehmen** oder **Auflegen**. Nummern aus dem Telefonbuch klingeln wie immer.

- **Machbar:** ja, das meiste ist da. Neu sind der Weg vor dem Klingeln, das Durchstellen an die normalen Telefone und die Verbindung zum anderen Haus.
- **Schlüssel:** Die FRITZ!Box leitet Unbekannte selbst zum Assistenten um. Dann klingelt es bei den Eltern gar nicht erst, und bekannte Nummern laufen nie über Home Assistant.
- **Größtes Risiko:** ein echter Anruf, der bei einem Ausfall verloren geht. Deshalb steht vor dem Bauen ein Test mit echten Anrufen (Stufe 0).
- **Kein Versprechen:** Das senkt das Risiko. Es verhindert nicht jeden Betrug.

## So läuft ein Anruf ab

1. Eine unbekannte Nummer ruft an. Bei den Eltern bleibt es still.
2. Der Assistent sagt, dass er ein Assistent ist, dass mitgeschrieben wird und dass die Familie mitliest. Dann fragt er nach Name und Anliegen.
3. Die Familie bekommt sofort einen Push und nach jeder Antwort den neuen Text.
4. Jemand entscheidet:
   - **Durchstellen:** Es klingelt bei den Eltern. Das Mitschreiben endet, bevor sie abheben.
   - **Übernehmen:** Die Familie spricht selbst mit dem Anrufer.
   - **Auflegen:** Der Assistent verabschiedet sich.
5. Entscheidet niemand, nimmt der Assistent eine Nachricht mit Rückrufnummer auf.

Drückt jemand zuerst, gilt das. Die anderen sehen, wer entschieden hat.

## Was der Türsteher heute kann und was fehlt

| Baustein | Heute im Code | Fehlt |
| --- | --- | --- |
| **Vor dem Klingeln annehmen** | Der Wählplan klingelt erst und übergibt nach Ablauf der Wartezeit (`addon/telefon/run.sh`, Abschnitt `ca-guard`). | Eigener Weg ohne Klingeln und eine passende Ansage. Die heutige sagt „der Anruf wurde nicht angenommen“. |
| **Andere Telefone** | Die App ist ein IP-Telefon neben anderen. Alle Telefone mit dieser Rufnummer klingeln gleichzeitig. | Umleitung in der FRITZ!Box, siehe unten. |
| **Bekannt oder unbekannt** | `telephony.py`, `_incoming`: bekannt ist, wer im Telefonbuch steht **oder** für wen die FRITZ!Box einen Namen schickt. | Strengere Regel, siehe „Gefälschte Nummern“. |
| **Mitlesen** | `phone_guard.py` hört bis zur Sprechpause zu und wandelt den Abschnitt dann um. Gespeichert wird nur die Zusammenfassung. | Text nach jedem Abschnitt weitergeben. Wort für Wort geht es nicht, die Spracherkennung liefert den Text erst am Ende eines Abschnitts. |
| **Durchstellen** | `async_transfer` leitet an eine Karte im selben Haus weiter. Laufende Türsteher-Anrufe sind nicht vorgesehen. | Weiterleiten aus dem Gespräch mit dem Assistenten an die normalen Telefone der FRITZ!Box. |
| **Übernehmen** | Karten melden sich nur am eigenen Home Assistant an. | Weg für die Familie im anderen Haus. |
| **Auflegen** | `async_hangup` lehnt nur klingelnde Anrufe ab und schließt Türsteher-Anrufe aus. | Auflegen während des Gesprächs, mit einem höflichen Satz davor. |
| **Anderes Haus** | Freunde haben ein eigenes Geheimnis und einen geprüften Weg (`friend_manager.py`, `views.py`, `remote_signal`). `family_alerts.py` schickt schon Hilferufe an ein befreundetes Haus. | Eigene Nachrichten für diesen Zweck und ein eigenes Recht. |
| **Grenzen** | Ein Anruf zur Zeit, 20 in 24 Stunden. Danach klingelt es normal. | Hier wäre das eine Lücke: Wer zweimal gleichzeitig oder oft genug anruft, käme durch. |

Eindeutige Werbung beendet der Türsteher heute selbst. Beim Schutzengel soll die KI **nie** allein auflegen.

## Der technische Weg

### Unbekannte umleiten

Es gibt zwei Wege. Empfohlen ist A.

**A. Rufumleitung in der FRITZ!Box.** Unter **Telefonie → Rufbehandlung → Rufumleitung** lassen sich Anrufe nach Anrufer auswählen und an ein bestimmtes Telefon leiten ([Computerwoche](https://www.computerwoche.de/article/2858363/nur-bekannte-rufnummern-durchlassen.html)). [heise](https://heise.de/-9808835) nennt dort auch die Auswahl „Nicht im Telefonbuch“. Ziel wäre das IP-Telefon der App.

- Bei den Eltern klingelt es für Unbekannte nicht.
- Bekannte Nummern gehen nie über Home Assistant. Fällt es aus, ändert sich für sie nichts.
- Anrufe ohne Nummer brauchen vermutlich eine zweite Regel.
- Fällt die App aus, landet der Unbekannte womöglich im Leeren. Das ist das Hauptrisiko.

**B. Schnell abheben.** Die App nimmt an, sobald sie den Anruf als unbekannt erkennt. Alle Telefone klingeln kurz an.

- Fällt etwas aus, klingelt es normal weiter. Das ist der sichere Rückfall.
- Wer beim ersten Ton abhebt, hat den Anrufer direkt dran.
- Kurzes Anklingeln bei jedem fremden Anruf verunsichert.

Bei beiden Wegen nutzt der Assistent den vorhandenen Tonweg (`assist_media.py`, AudioSocket). Die Telefon-App braucht eine neue Version und muss weiter auf demselben Rechner laufen.

### Durchstellen

Die App ruft die Telefone der Eltern intern an und verbindet beide Seiten. Der [interne Rundruf `**9`](https://fritz.com/en/apps/knowledge-base/FRITZ-Box-4690/71_Conducting-internal-calls) erreicht alle Telefone, eine einzelne interne Nummer nur eins. Vermutlich zeigt das Telefon dann „ChatAssistant“ statt der Nummer des Anrufers.

Hebt nach 45 Sekunden niemand ab, geht der Anrufer zurück an den Assistenten und kann eine Nachricht hinterlassen.

### Übernehmen

| Weg | Vorteil | Nachteil |
| --- | --- | --- |
| **Anruf aufs Handy (Empfehlung zuerst):** Die FRITZ!Box der Eltern ruft eine fest hinterlegte Nummer der Familie an und verbindet beide. | Geht ohne offene Karte, auch unterwegs. | Belegt einen zweiten Sprachkanal und kann kosten. |
| **Direkt in der Karte:** Das andere Haus bekommt für diesen einen Anruf einen kurzlebigen Zugang. | Ein Tipp, keine Telefonkosten. | Mehr Aufwand, neuer Zugang von außen, braucht eine Sicherheitsprüfung. |

Die Nummer steht nur in den Einstellungen bei den Eltern. Das andere Haus kann sie nicht ändern. Sonst könnte jemand mit einem gestohlenen Zugang auf deren Kosten telefonieren.

### Was nur ein echter Anruf klärt

| Nr. | Frage | Wenn es nicht klappt |
| --- | --- | --- |
| 1 | Gibt es auf der FRITZ!Box die Auswahl „Nicht im Telefonbuch“ mit dem Ziel „An Telefon“, und darf das ein IP-Telefon sein? | Zwei Regeln wie bei Computerwoche: Telefonbuch an die Telefone, alles andere an die App. |
| 2 | Bleibt es bei den Eltern wirklich still? | Weg B. |
| 3 | Kommt die echte Nummer des Anrufers bei der App an? | Push ohne Nummer, der Assistent fragt danach. |
| 4 | **Was hört ein Anrufer, wenn die App aus, der Rechner aus oder das Netzwerkkabel gezogen ist?** | Ist der Anruf verloren, dann Weg B. |
| 5 | Lässt sich ein IP-Telefon anlegen, das nur umgeleitete Anrufe bekommt? | Die App braucht ein zweites Konto. |
| 6 | Klappt der interne Anruf aus der App, während der Anrufer wartet? Klingelt die App dabei selbst mit? | Einzelne interne Nummern statt Rundruf. |
| 7 | Lässt sich ein Anruf mitten im Gespräch mit dem Assistenten weiterleiten, ohne abzureißen? | Der Assistent beendet den Tonweg selbst, danach verbindet der Wählplan. |
| 8 | Wie lange dauert es vom Anruf bis zum Push und bis zum ersten Text? | Kürzere Ansage, andere Spracherkennung. |

Bei Kabel- und Glasfaseranschlüssen kann es Unterschiede geben. Andere Router brauchen einen eigenen Weg und sind nicht Teil dieses Konzepts.

## Wenn etwas ausfällt

**Grundregel:** Ein technischer Fehler führt immer zum Klingeln. Nur wenn der Assistent wirklich arbeitet, kommt er zuerst.

| Fall | Verhalten |
| --- | --- |
| **Niemand reagiert** | Nach 45 Sekunden nimmt der Assistent eine Nachricht mit Rückrufnummer auf. Die Familie bekommt einen zweiten, lauteren Push. Die Nachricht steht auch bei den Eltern im Anrufbuch. |
| **Spracherkennung, Stimme oder KI fällt vorher aus** | Es klingelt bei den Eltern. |
| **Ausfall mitten im Gespräch** | Der Assistent sagt „Ich verbinde“, und es klingelt bei den Eltern. |
| **Internet weg** | Läuft das Telefon über denselben Anschluss, kommt ohnehin kein Anruf an. Fehlt nur der Weg zum anderen Haus, klingelt es bei den Eltern. |
| **Home Assistant hängt oder startet neu** | Die App muss das **selbst** merken und die Telefone der Eltern anrufen. Heute klingelt sie in diesem Fall nur bei offenen Karten. |
| **App oder Rechner aus** | Das kann nur die FRITZ!Box auffangen, siehe Frage 4. |

Zusätzlich:

- **Schalter in der FRITZ!Box:** Die [FRITZ!Box-Integration](https://www.home-assistant.io/integrations/fritz/) von Home Assistant hat Schalter für Rufumleitungen. Meldet der Schutzengel einen Fehler oder wird Home Assistant ordentlich beendet, schaltet er die Umleitung vorher ab. Bei einem Absturz hilft das nicht.
- **Wächter im anderen Haus:** Verbundene Häuser prüfen sich schon regelmäßig (`_async_ping_friends`). Bleibt das Haus der Eltern stumm, bekommt die Familie „Schutz ausgefallen, Anrufe prüfen“.
- **Reparaturhinweis** in Home Assistant, wenn Umleitung, App oder Assistent nicht stimmen.

### Arzt, Klinik, Notruf

Ein Arzt ruft oft von einer fremden oder unterdrückten Nummer an. Diese Anrufe laufen genauso über den Assistenten. Sie gehen nicht verloren, kommen aber später an. Das müssen die Eltern vor dem Einschalten wissen.

- **Wichtige Nummern zuerst:** Die Einrichtung fragt nach Hausarzt, Pflegedienst, Hausnotruf, Apotheke und Nachbarn und erinnert daran, sie ins Telefonbuch einzutragen. Das Telefonbuch kann laut [FRITZ!Box-Anleitung](https://fritz.com/apps/knowledge-base/FRITZ-Box-7590/142_Rufsperren-fur-ankommende-und-ausgehende-Anrufe-z-B-0900-Nummern-einrichten?market=de-de) auch ganze Bereiche wie `030*` enthalten. Für eine Klinik mit vielen Durchwahlen ist das praktisch. Ob es auch bei Umleitungen gilt, gehört in den Test.
- **Klingt es dringend,** darf die KI den Push lauter machen, aber nie leiser.
- **Der eigene Notruf** ist nicht betroffen. Der Schutzengel fasst abgehende Anrufe nicht an.
- **Rückruf der Leitstelle:** Leitstellen rufen bei unklaren Notrufen zurück ([Beispiel Göppingen](https://www.stuttgarter-zeitung.de/lokales/goeppingen/rettungseinsaetze-im-kreis-wenn-handy-uhr-und-auto-hilfe-holen-78966474.html)). Nach einem Anruf an 110 oder 112 schaltet sich der Schutzengel deshalb für 2 Stunden ab. Die App sieht heute nur Anrufe aus der Karte. Für alle Telefone braucht es den [Anrufmonitor](https://www.home-assistant.io/integrations/fritzbox_callmonitor/) der FRITZ!Box. Einen Notruf vom Handy erkennt auch der nicht.
- **Hausnotrufgerät am selben Anschluss:** nur nach Rücksprache mit dem Anbieter und einem Probealarm.

## Gefälschte Nummern und Irrtümer der KI

**Die angezeigte Nummer ist kein Beweis.** Die [Bundesnetzagentur](https://www.bundesnetzagentur.de/DE/Vportal/TK/Aerger/Faelle/Manipulation/artikel.html) nennt sie „nicht uneingeschränkt vertrauenswürdig“. Netzbetreiber müssen Fälschungen erschweren ([§ 120 TKG](https://www.gesetze-im-internet.de/tkg_2021/__120.html)), ausgeschlossen sind sie nicht. Wer die Nummer der Tochter vortäuscht, klingelt durch. Dagegen hilft der Schutzengel nicht.

Was wir tun können:

- **Nur echte Einträge zählen.** Heute gilt auch als bekannt, wem die FRITZ!Box irgendeinen Namen gibt. Bei Weg A entscheidet die FRITZ!Box, bei Weg B zählt nur das Telefonbuch.
- **Genauer vergleichen.** `phonebook.py`, `lookup`, lässt ab 6 übereinstimmenden Endziffern einen eindeutigen Treffer gelten. Für den Namen auf dem Display ist das gut, als Eintrittskarte zu locker. Hier muss die ganze Nummer mit Vorwahl stimmen.
- **110 und 112 als Anrufer** sind immer gefälscht. Sie gelten nie als bekannt.
- **Keine Lücke durch viele Anrufe:** Ein zweiter gleichzeitiger Anruf hört einen festen Satz und kann später erneut anrufen. Die Familie sieht ihn. Nach vielen Anrufen klingelt es nicht einfach durch, sondern die Familie bekommt einen Hinweis.

**Die KI kann sich irren, und Betrüger können überzeugend lügen.**

- Sie fasst zusammen und markiert höchstens „vorsichtig sein“ mit Grund, zum Beispiel „fragt nach Geld“. Ein grünes „sicher“ gibt es nicht.
- Der Text des Anrufers steht immer daneben. Entscheiden muss ein Mensch.
- Was der Anrufer sagt, ist für die KI nur Text. Sie hat keine Werkzeuge, wie beim Türsteher.
- Der Assistent verrät nichts über die Eltern: nicht das Alter, nicht ob jemand da ist, nicht wer mitliest.

**Was bleibt:** Durchgestellte Anrufer, gefälschte bekannte Nummern, Anrufe aufs Handy, Messenger und die Haustür. Die [Tipps der Polizei](https://www.polizei-beratung.de/themen-und-tipps/betrug/schockanrufe/) gelten weiter: sofort auflegen, die Person unter der bekannten Nummer anrufen, nie Geld übergeben. Sie gehören in die Einrichtung und auf einen ausdruckbaren Zettel fürs Telefon.

So dürfen wir es beschreiben: „Unbekannte Anrufer sprechen zuerst mit einem Assistenten.“ Nicht: „Schützt vor Betrug“ oder „kommt nie durch“.

## Rechtslage

**Keine Rechtsberatung.** Vor dem Einschalten für andere Nutzer sollte das jemand vom Fach prüfen.

| Thema | Was wir wissen | Was offen ist |
| --- | --- | --- |
| **Aufnehmen, [§ 201 Abs. 1 StGB](https://www.gesetze-im-internet.de/stgb/__201.html)** | Unbefugtes Aufnehmen auf einen Tonträger ist strafbar. Wir speichern keinen Ton. | Ob schon das kurze Zwischenspeichern im Arbeitsspeicher eine Aufnahme ist. Die [GDD](https://www.gdd.de/wp-content/uploads/2026/01/GDD-Kurzpapier-4-Gespraechstranskription.pdf) sieht darin bei den meisten Werkzeugen eine Aufnahme. |
| **Abhören, § 201 Abs. 2 StGB** | Strafbar ist unbefugtes Abhören von Worten, die nicht für einen bestimmt sind. Deshalb sagt die Ansage vorher, dass die Familie mitliest. | Ob Mitlesen als Text überhaupt darunterfällt. |
| **Heimliches Mithören** | Das [Bundesverfassungsgericht](https://www.bundesverfassungsgericht.de/SharedDocs/Entscheidungen/DE/2002/10/rs20021009_1bvr161196.html) schützt das Recht am gesprochenen Wort: Wer spricht, soll selbst bestimmen, wer zuhört. | – |
| **Zustimmung des Anrufers** | Strafrechtlich kann es laut GDD reichen, wenn jemand nach dem Hinweis weiterspricht. Für die DSGVO reicht ihr das nicht. | Ob im privaten Haushalt eine andere Grundlage trägt. Eine Taste wäre klarer, aber mancher Arzt legt dann auf. |
| **DSGVO** | Sie gilt nicht für [ausschließlich persönliche oder familiäre Tätigkeiten](https://dsgvo-gesetz.de/art-2-dsgvo/). | Ob das auch gilt, wenn Fremde verarbeitet werden, ein zweites Haus mitliest oder ein Online-Dienst beteiligt ist. Pflegedienste und Heime fallen sicher nicht darunter. |
| **KI-Verordnung** | [Artikel 50](https://artificialintelligenceact.eu/article/50/) verlangt, dass Menschen erfahren, wenn sie mit einer KI sprechen. Die Ansage tut das. | Welche Pflichten ein kostenloses Projekt genau hat. |
| **Andere Länder** | – | Österreich und die Schweiz haben eigene Regeln und sind nicht geprüft. |

Daraus folgt für die Umsetzung:

- **Erst die Ansage, dann der Ton, dann zuhören.** Vorher wird nichts verarbeitet. Der Hinweis lässt sich nicht abschalten.
- **Vorschlag für die Ansage:**
  > Guten Tag, hier ist ein automatischer Assistent. Was Sie sagen, wird in Text umgewandelt, und die Familie kann mitlesen. Ton wird nicht gespeichert. Wenn Sie das nicht möchten, legen Sie bitte auf. Sonst sagen Sie nach dem Ton Ihren Namen und worum es geht.
- **Läuft etwas über einen Online-Dienst,** sagt die Ansage das wie heute dazu.
- **Mit dem Durchstellen oder Übernehmen endet das Mitschreiben.** Das Gespräch der Eltern liest niemand mit.
- **Kein Wortprotokoll:** Der Live-Text verschwindet nach dem Anruf in beiden Häusern. Es bleibt die Zusammenfassung im Anrufbuch der Eltern.

## Wer darf was

- **Die Eltern entscheiden.** Eingeschaltet wird nur in ihrem Haus. Die Einrichtung erklärt auf einer Seite, wer was sieht, und fragt ausdrücklich nach ihrem Ja. Richtet das Kind alles ein, sollen die Eltern dabei sein.
- **Kann ein Elternteil nicht mehr selbst zustimmen,** braucht es eine Vollmacht oder rechtliche Betreuung. Ob sie das abdeckt, ist eine Rechtsfrage und bleibt offen.
- **Rechte je verbundenem Haus,** ab Werk alle aus: *benachrichtigen*, *mitlesen*, *durchstellen und auflegen*, *übernehmen*. Eine Freundschaft allein gibt keins davon.
- **Nur gemeinsame Freunde des Haushalts.** Raum-Freunde ohne eigenes Home Assistant sind ausgeschlossen.
- **Im anderen Haus** wählt ein Admin die Personen aus. Das Haus der Eltern kennt nur das Geheimnis des anderen Hauses, nicht die einzelne Person (`friends.py`, `by_secret`). Es muss sich hier auf das andere Haus verlassen. Das sagen wir in der Einrichtung.
- **Das Haus der Eltern prüft jeden Befehl selbst:** Recht vorhanden, Anruf läuft noch, nur eine Entscheidung je Anruf. Befehle gelten nur für diesen Anruf.
- **Widerruf mit einem Tipp** auf der Karte der Eltern. Er gilt sofort, auch mitten im Anruf. Im anderen Haus verschwindet der Text.
- **Verlauf für die Eltern:** Im Anrufbuch steht, welches Haus wann mitgelesen und was es entschieden hat.

## Bedienung

**Bei den Eltern ändert sich fast nichts.** Sie telefonieren mit ihrem normalen Telefon, ohne App und ohne Tasten.

- Auf einem Tablet zeigt die Karte groß „Schutz ist an“ und einen Knopf **Pause**, zum Beispiel für 2 Stunden, wenn ein Rückruf erwartet wird.
- Mitteilungen in einfachen Sätzen: „Frau Muster von der Praxis hat angerufen. Sie ruft morgen wieder an.“
- Kein Alarmton und kein Rot bei den Eltern, wenn ein verdächtiger Anruf abgewehrt wurde.

**Bei der Familie** zeigt der Push Nummer, Name und Anliegen mit den Knöpfen. **Auflegen** steht nicht direkt neben **Durchstellen**. Mit anonymen Benachrichtigungen steht der Inhalt nur in der Karte.

**Einrichtung in fünf Schritten:**

1. Voraussetzungen prüfen: Telefon-App, Assistent, Telefonbuch, Push.
2. Wichtige Nummern durchgehen.
3. Familie auswählen und Rechte vergeben, dann das Ja der Eltern.
4. Umleitung in der FRITZ!Box anlegen, mit Bildern.
5. **Probeanruf von einer fremden Nummer.** Erst wenn Durchstellen, Auflegen und der Ausfall-Test geklappt haben, ist der Schutz an.

## Qualitätsregeln

Es gilt die Quality Scale bis Platin wie für jeden Code:

- Netzwerk nur asynchron, gemeinsame Sitzung von Home Assistant, volle Typprüfung.
- Entitäten: ein Schalter „Schutzengel“ und ein Sensor „Schutz bereit“, mit Übersetzung, Symbol und Kategorie.
- Fehler als Reparaturhinweis, Ausfall und Rückkehr einmal im Protokoll.
- Diagnose und Protokoll ohne Nummern, Namen und Gesagtes.
- Tests für jeden Fall aus „Wenn etwas ausfällt“, Abdeckung mindestens 95 %. Doku in Deutsch und Englisch.

Neue Nachrichten zwischen Häusern brauchen eine Versionsprüfung (`versioning.py`). Kennt das andere Haus sie nicht, bleibt das Recht gesperrt, mit Hinweis.

## Stufen

| Stufe | Inhalt | Umfang | Fertig, wenn |
| --- | --- | --- | --- |
| **0. Testanruf** | Fragen 1 bis 8 an einer echten FRITZ!Box klären. Wegwerf-Code, nichts wird ausgeliefert. | klein | Alle acht Fragen haben eine Antwort. Es steht fest, ob Weg A oder B kommt. |
| **1. Abfangen und durchstellen** | Assistent vor dem Klingeln, Push an Handys, die **am Home Assistant der Eltern** angemeldet sind, mit **Durchstellen** und **Auflegen**. Nachricht, wenn niemand reagiert. | 3 PRs: Telefon-App, Integration, Karte mit Doku | Siehe unten. |
| **2. Anderes Haus** | Rechte je Haus, Push und Live-Text im verbundenen Haus, Widerruf, Wächter. | 2 PRs, dazu Sicherheitsprüfung | Mitlesen und Entscheiden klappt aus dem anderen Haus. Ohne Recht kommt nichts an. Ein Widerruf wirkt mitten im Anruf. |
| **3. Übernehmen** | Anruf aufs Handy der Familie, später direkt in der Karte. | 1 bis 2 PRs | Beide Seiten hören sich. Legt einer auf, sind alle Leitungen frei. |

Stufe 1 ist die kleinste nützliche: Oft betreut ein Kind das Home Assistant der Eltern und hat dort schon die App.

**Abnahme für Stufe 1**, mit echten Anrufen und erfundenen Anliegen:

- 20 Anrufe von einer Nummer im Telefonbuch: Es klingelt jedes Mal wie gewohnt.
- 20 Anrufe von fremden und unterdrückten Nummern: Keiner geht verloren. Bei Weg A klingelt es vorher kein einziges Mal.
- Jeder Fall aus der Ausfall-Tabelle, je dreimal: Es klingelt, oder es bleibt eine Nachricht. Kann die FRITZ!Box den Fall „Rechner aus“ nicht auffangen, kommt Weg A nicht.
- Der Push kommt spätestens 5 Sekunden nach dem Annehmen, der Text spätestens 5 Sekunden nach der Sprechpause. Das sind Zielwerte, gemessen ist noch nichts.
- Nach dem Durchstellen wird nachweislich nichts mehr umgewandelt.
- Zwei Anrufe gleichzeitig: Keiner rutscht ungeprüft durch.
- Eine ältere Person, die nicht am Projekt beteiligt ist, kommt ohne Erklärung damit zurecht.

## Entscheidungen für Jan

| Nr. | Frage | Empfehlung | Andere Möglichkeit |
| --- | --- | --- | --- |
| 1 | Darf an deiner FRITZ!Box getestet werden? | Ja, an einer eigenen Rufnummer und mit dir zusammen | Eigene Test-FRITZ!Box |
| 2 | Welcher Weg? | A, aber nur wenn Frage 4 gut ausgeht | B mit kurzem Anklingeln |
| 3 | Was passiert, wenn niemand reagiert? | Nachricht aufnehmen, Familie lauter benachrichtigen | Nach der Ansage bei den Eltern klingeln. Kein Anruf wartet, aber der Schutz ist dann weg |
| 4 | Wie stimmt der Anrufer zu? | Ansage und Weitersprechen | Taste 1 drücken |
| 5 | Dürfen Online-Dienste mithören? | Ja, mit Zusatz in der Ansage wie beim Türsteher | Nur lokal |
| 6 | Wie übernehmen? | Zuerst Anruf aufs Handy | Gleich in der Karte |
| 7 | Rechtliche Prüfung | Vor der Freigabe für andere, spätestens vor Stufe 2 | Nur Hinweis wie beim Türsteher |

**Nächster Schritt:** der echte Testanruf mit dem vorhandenen Türsteher. Er steht noch aus und beantwortet einen Teil von Stufe 0 gleich mit.
