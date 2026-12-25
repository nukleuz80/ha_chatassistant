# Konzept: Eigene Messenger-Konten je Benutzer

Stand 25.12.2026, noch nichts gebaut. Die Entscheidungen für Jan stehen am Ende.

## Kurz gesagt

Jedes Familienmitglied verbindet sein eigenes WhatsApp, Signal oder Telegram und sieht nur seine eigenen Chats. Festnetz und Xplora bleiben gemeinsam.

- **Umsetzbar:** ja. WhatsApp und Signal können mehrere Konten in einer App führen. Das ist mit unverknüpften Konten getestet. Offen ist der Test mit zwei echten Handys.
- **Geschützt vor Mitbenutzern:** ja, auch vor anderen Admins, solange sie die Oberfläche von Home Assistant benutzen.
- **Nicht geschützt vor dem Betreiber:** Wer Zugriff auf Dateien, Backups oder die Messenger-Apps hat, kommt technisch an die Nachrichten. Das lässt sich nicht verhindern, und wir müssen es vor dem Verbinden sagen.
- **Weg:** Jeder Benutzer bekommt einen eigenen, abgetrennten Messenger-Bereich. Alles, was es heute gibt, kennt weiter nur die gemeinsamen Konten.
- **Bestehende Konten:** lassen sich ohne neues Verknüpfen und mit Archiv auf einen Benutzer umziehen.
- **Größter Haken:** Türklingel, Familiengruppe, Kindermessenger, Vorlesen und Sprachbefehle nutzen heute die gemeinsamen Konten. Zieht ein Konto um, verlieren sie es.

## Was heute im Code steht

| Baustein | Heute | Folge |
| --- | --- | --- |
| **Konten** | Ein `MessengerHub` mit `modules` nach Messenger-Name (`messenger/__init__.py`). | Ein Konto je Messenger fürs ganze Haus. |
| **Rechte** | `_admin_or_child` in `websocket_messenger.py`: Admins sehen alles, andere höchstens den Kindermessenger. `access.py` schränkt Admins nie ein. | Ein weiterer Admin liest heute alles mit. |
| **Live-Ereignisse** | Alle Karten hören auf dasselbe Signal `SIGNAL_MESSENGER_EVENT`. | Ein zweites Konto im selben Hub würde bei allen Admins erscheinen. |
| **Nutzer des Hubs** | 19 Python-Dateien, dazu 55 WebSocket-Befehle. | Jede Stelle einzeln abzusichern wäre fehleranfällig. |
| **Archiv** | Eine SQLite-Datei. Eindeutig ist eine Nachricht über Messenger, Chat und Nachricht, nicht über das Konto. | Zwei Konten in derselben Gruppe würden sich vermischen. |
| **Anmeldung** | Je Messenger genau ein Speicherplatz in `.storage` für Sitzung oder Verlauf. | Braucht einen Platz je Konto. |
| **WhatsApp** | Der Sitzungsname ist einstellbar. Die Karte hört per WebSocket auf genau diese Sitzung. | Gute Grundlage. |
| **Signal** | Ohne eingetragene Nummer nimmt `_find_account` das **erste** Konto der App. | Muss vor dem zweiten Konto behoben sein, sonst kann der Haushalt das falsche Konto öffnen. |

## Machbarkeit je Messenger

| Messenger | Mehrere Konten | Beleg |
| --- | --- | --- |
| **WhatsApp** | **Ja** | Getestet, siehe unten. Seit Version 2026.6.1 ist das [in WAHA kostenlos enthalten](https://waha.devlike.pro/blog/waha-2026-6/). Offen: zwei verknüpfte Konten im Alltag. |
| **Signal** | **Ja, sehr wahrscheinlich** | Mehrere QR-Codes gleichzeitig getestet. Im Quelltext der Version aus unserer App (0.102) liefert der Empfang je Nummer nur Nachrichten dieses Kontos. Offen: zwei verknüpfte Konten. |
| **Telegram** | **Ja, ungeprüft** | Jede Anmeldung ist eine eigene Sitzung ohne zusätzliche App. Die [API-Kennung](https://core.telegram.org/api/obtaining_api_id) gehört zur Anwendung und kann für alle gelten. Das Anmelden läuft heute nur über die Admin-Einstellungen. |
| **Matrix** | **Ja, ungeprüft** | Jede Anmeldung hat ein eigenes Token. Verschlüsselte Räume liest das Modul weiterhin nicht, und die sind bei privaten Chats üblich. |
| **Discord** | **Nur eingeschränkt** | Das Modul arbeitet mit einem Bot. Ein Bot sieht Server, in die er eingeladen wurde, aber nie die privaten Chats einer Person. Normale Benutzerkonten zu automatisieren [verbietet Discord](https://support.discord.com/hc/en-us/articles/115002192352-Automated-User-Accounts-Self-Bots). Empfehlung: Discord bleibt gemeinsam. |

**WhatsApp bleibt inoffiziell.** Das im Wiki beschriebene Sperrrisiko gilt für jedes Konto einzeln, auch für das der Partnerin, des Partners oder eines Kindes. Jeder muss das vor dem QR-Code lesen.

### Was getestet wurde

Am 25.12.2026 auf einem x86-Server, in befristeten Containern ohne echte Konten. Die Container und ihre Images sind wieder entfernt.

| Prüfung | WhatsApp (WAHA `gows-2026.11.1`, wie in unserer App) | Signal (`signal-cli-rest-api` 0.102, wie in unserer App) |
| --- | --- | --- |
| Gleichzeitig offen | 3 Sitzungen, alle warten auf den Scan | 3 QR-Codes parallel angefordert |
| Eigener QR-Code | ja, 3 verschiedene Bilder | ja, 3 verschiedene Bilder |
| Ereignisse getrennt | ja, jeder WebSocket bekam nur Statusmeldungen seiner Sitzung | nur im Quelltext geprüft |
| Schlüssel je Konto | ja. Mit dem Schlüssel für A: Konto A 200, Konto B 403, und auch der QR-Code von B ist gesperrt | gibt es nicht. Die App hat gar keine Anmeldung |
| Konto löschen | ja, die anderen Sitzungen blieben | nicht geprüft |
| Speicher leer | 431 MB | 169 MB |
| Speicher mit 3 unverknüpften Konten | 445 MB | 198 MB (nur offene QR-Codes) |

**Nicht getestet:** Speicher mit verknüpften Konten (dann kommen Verlauf und Medien dazu), echte Nachrichten, Neustart mit mehreren Konten, die ARM-Version und Webhooks. Webhooks nutzt ChatAssistant nicht, es empfängt über WebSocket.

## Der technische Weg

### Ein eigener Hub je Benutzer

| Weg | Vorteil | Nachteil |
| --- | --- | --- |
| **A. Eigener Hub je Benutzer (Empfehlung)** | Der heutige `messenger_hub` bleibt der gemeinsame. Türklingel, Dienste, Sensoren und Sprache kennen die privaten Hubs nicht und können nichts verraten. | Ein privates Konto je Messenger und Person. Etwas mehr Speicher je Benutzer. |
| **B. Alle Konten in einem Hub mit Besitzer-Feld** | Mehrere Konten je Messenger und Person möglich. | Alle 19 Dateien und 55 Befehle müssen den Besitzer prüfen. Eine vergessene Stelle ist ein Datenleck. |

Bei A gilt: **Neues sieht private Konten erst, wenn wir es ausdrücklich anschließen.** Ein Fehler führt dann zu einer fehlenden Funktion, nicht zu fremden Nachrichten.

So sieht A aus:

- **Eigenes Signal je Hub.** Die Ereignisse eines privaten Hubs laufen nicht über das gemeinsame Signal.
- **Eine einzige Tür.** Eine Funktion gibt den Hub heraus, und sie kennt nur den angemeldeten Benutzer der Verbindung. Die Karte sagt „gemeinsam“ oder „meins“, aber nie, wessen. Ohne Angabe gilt „gemeinsam“, damit alte Karten weiter funktionieren.
- **Admin zählt hier nicht.** Für private Hubs gibt es keine Ausnahme für Admins.
- **Bilder und Dateien** (`views.py`) gehen durch dieselbe Tür.
- **Eigener Speicher.** Kontoliste, Sitzungen, Verlauf, Lesemarken, Planung und Archiv liegen je Besitzer getrennt. Die Dateinamen enthalten eine zufällige Kennung, keinen Namen.
- **Zufällige Sitzungsnamen** bei WhatsApp, damit im WAHA-Dashboard keine Namen stehen.
- **Start im Hintergrund** wie heute. Ein gestörtes Konto hält die anderen nicht auf.

### Zwei Stolperstellen bei Signal

1. **Wer hat gescannt?** Der QR-Code von Signal sagt uns nicht, welches Konto daraus entstanden ist. Es taucht nur in der Kontoliste auf. Verknüpfen zwei Personen gleichzeitig, könnte jeder das Konto des anderen bekommen. Deshalb verknüpft immer nur **einer zur Zeit**. Danach zeigt die Karte die letzten drei Ziffern, und erst nach „Ja, das ist meine Nummer“ wird das Konto zugeordnet und sichtbar. Erscheinen zwei neue Konten, wird keines zugeordnet.
2. **Keine Anmeldung an der App.** Jede andere App im internen Netz von Home Assistant kann die Signal-App abfragen. Das ist heute schon so, wird mit fremden Konten aber wichtiger. Eine Sperre in unserer App-Hülle gehört vor die Freigabe von Signal.

Zusätzlich prüft unser Modul bei jeder Nachricht selbst, ob sie zum eigenen Konto gehört. Heute verlässt es sich auf das Gateway.

## Wer sieht was

| | Eigenes privates Konto | Privates Konto eines anderen | Gemeinsames Konto |
| --- | --- | --- | --- |
| **Benutzer ohne Adminrechte** | alles | nichts | nichts, wie heute |
| **Admin** | alles | nichts | alles, wie heute |
| **Kindermessenger** | – | – | nur freigegebene Kontakte, wie heute |
| **Festnetz und Xplora** | – | – | unverändert nach den Rechten je Benutzer |

Ein Admin legt fest, **wer** eigene Konten verbinden darf. Ab Werk darf es niemand. Er sieht danach, dass jemand Konten verbunden hat und ob die Apps laufen. Nummern, Kontakte, Chats und Zähler sieht er nicht.

### Was sich nicht schützen lässt

Die Messenger verschlüsseln bis zum verknüpften Gerät. Dieses Gerät ist hier der Rechner mit Home Assistant. Dort liegen die Nachrichten lesbar vor. Wer den Rechner verwaltet, kann sie lesen:

- **Dateien:** Sitzungen und Archiv liegen in `.storage` und in den Daten der Apps. Mit einer Sitzungsdatei könnte jemand sogar im Namen der Person schreiben.
- **Backups:** Sie enthalten dasselbe. Das gilt auch für Kopien in der Cloud.
- **WhatsApp-App:** Der Schlüssel steht in den App-Optionen. Damit öffnet sich das WAHA-Dashboard mit allen Sitzungen.
- **Signal-App:** siehe oben.
- **Fremde Anmeldung:** Der Eigentümer von Home Assistant darf Passwörter anderer Benutzer ändern und sich dann als sie anmelden.
- **Andere Integrationen** laufen im selben Programm und können technisch alles lesen.

Ein verschlüsseltes Archiv würde daran wenig ändern, weil der Schlüssel auf demselben Rechner liegen müsste. Wir versprechen es deshalb nicht.

So dürfen wir es beschreiben: „Andere Benutzer sehen deine Chats in Home Assistant nicht.“ Nicht: „Niemand kann mitlesen.“

**Text vor dem Verbinden**, mit Haken zum Bestätigen:

> Deine Chats sieht in Home Assistant nur dein Benutzer. Wer diesen Rechner oder seine Backups verwaltet, kann technisch trotzdem darauf zugreifen. Verbinde dein Konto nur, wenn du dieser Person vertraust. Am Handy kannst du die Verbindung jederzeit unter „Verknüpfte Geräte“ trennen.

## Verbinden, trennen, löschen

**Verbinden ohne Admin**

1. Der Admin richtet die Apps einmal ein und erlaubt es einzelnen Benutzern.
2. Der Benutzer öffnet die Karte, tippt **Mein Konto verbinden** und wählt den Messenger.
3. Er liest den Hinweis und bestätigt.
4. Er scannt den QR-Code. Am Handy selbst geht das schlecht, weil es sich nicht selbst scannen kann. Dafür braucht es ein zweites Gerät. Bei WhatsApp prüfen wir den Kopplungscode als zweiten Weg.
5. Bei Signal bestätigt er seine Nummer.

Der Code gilt nur in dieser Karte und verschwindet nach wenigen Minuten. Bricht jemand ab, wird die angefangene Sitzung gelöscht. Telegram und Matrix bekommen dafür ein Formular in der Karte. Passwort und Code werden nicht gespeichert.

**Trennen:** Der Besitzer wählt, ob nur die Verbindung endet oder auch Archiv und Verlauf gelöscht werden. Danach erinnert die Karte daran, am Handy unter „Verknüpfte Geräte“ nachzusehen. Antwortet die App gerade nicht, merkt sich Home Assistant das Trennen und holt es nach.

**Läuft eine Anmeldung ab,** sieht das nur der Besitzer. Heute startet der Hub in diesem Fall die erneute Anmeldung in den Einstellungen, und die sehen alle Admins. Private Hubs dürfen das nicht.

**Benutzer wird gelöscht:** Home Assistant meldet das mit einem Ereignis, das `access.py` schon nutzt. Dann wird sofort getrennt, die Sitzung in der App gelöscht und alles Gespeicherte entfernt. Beim Start gleichen wir zusätzlich mit der Benutzerliste ab, falls Home Assistant das Löschen verpasst hat. In alten Backups bleiben die Daten.

**Benutzer wird deaktiviert oder darf nicht mehr:** Die Verbindung ruht, gelöscht wird nichts.

## Wie private Inhalte privat bleiben

| Bereich | Regel für private Konten |
| --- | --- |
| **Archiv** | Eigene Datei je Besitzer, ab Werk aus. Nur er schaltet es ein, durchsucht und leert es. Der Import von WhatsApp-Verläufen geht in das eigene Archiv. |
| **Suche** | Sucht nur im eigenen und, wenn erlaubt, im gemeinsamen Bereich. Treffer zeigen, woher sie kommen. |
| **Push** | Für neue Messenger-Nachrichten gibt es heute keinen Push vom Server, das macht der Messenger am Handy. Dabei bleibt es. Meldungen zur Verbindung gehen nur an Handys, die auf den Besitzer angemeldet sind, und nennen keinen Inhalt. |
| **Mitteilungen in Home Assistant** | Keine. Die sehen alle Benutzer. |
| **Ungelesen-Zahl** | Nur in der Karte des Besitzers. |
| **Statistik** | Zählt nur gemeinsame Konten. |
| **Sensoren** | Keine. Zustände sind für alle sichtbar und landen im Verlauf. |
| **Ereignisse** | `chatassistant_messenger_call` enthält Name und Chat und ist für Admins und Automationen lesbar. Private Hubs lösen es nicht aus. |
| **Dienste und Automationen** | Kein Zugriff in den ersten Stufen. Auch Ausführungsprotokolle von Automationen würden Inhalte zeigen. |
| **Assist und Alexa** | Kein Zugriff. Ein Lautsprecher weiß nicht, wer spricht. |
| **Vorlesen** | Dienst und Ansage lesen nur gemeinsame Konten. Der Besitzer kann eine Nachricht später in seiner eigenen Karte vorlesen lassen. |
| **Abschrift und Übersetzung** | Nie automatisch. Tippt der Besitzer darauf, geht der Inhalt an den vom Admin gewählten Dienst. Das steht am Knopf. Das Ergebnis kommt nicht in den gemeinsamen Zwischenspeicher. |
| **Erinnerung, Kalender, Brainstorm** | Nur auf Tipp des Besitzers. Die Karte sagt vorher, wenn andere den Eintrag sehen. |
| **Markierte Nachrichten, Stummschalten** | Sind schon je Benutzer getrennt. Der Schlüssel muss zusätzlich zwischen gemeinsam und privat unterscheiden. |
| **Geplante Nachrichten** | Eigene Liste je Besitzer. |
| **Familiengruppe, Türklingel, Kindermessenger** | Nur gemeinsame Konten. Eine Freigabe durch den Besitzer kommt frühestens in Stufe 4. |
| **Backup** | Private Daten sind enthalten, sonst wären sie nach einer Wiederherstellung weg. `backup.py` muss alle Archive anhalten, nicht nur eins. Der Hinweis vor dem Verbinden nennt Backups. |
| **Diagnose und Fehlerbericht** | Höchstens die Anzahl privater Konten je Messenger. Keine Besitzer, Nummern, Chats oder Fehlertexte der Gateways. |
| **Protokoll** | Messenger und Fehlerart, ohne Besitzer. Ausfall und Rückkehr je einmal. |
| **Eigene Daten exportieren** | Der Export des Benutzers nennt seine Konten und Einstellungen. |

## Wandtablet und gemeinsame Geräte

Entscheidend ist, **wer am Tablet angemeldet ist**. Ist das Jan, zeigt es auch Jans private Chats.

- **Empfehlung:** Das Tablet bekommt einen eigenen Benutzer ohne Adminrechte. Er kann keine privaten Konten verbinden und sieht keine.
- **Folge heute:** Dieser Benutzer sieht auch gemeinsame Messenger nicht, weil sie Admins vorbehalten sind. Soll das Tablet sie zeigen, braucht es eine Freigabe je Benutzer (Entscheidung 4).
- **Zusätzlich** bekommt jedes Gerät den Schalter **Private Chats hier ausblenden**. Das hilft gegen neugierige Blicke, ist aber kein Schutz.
- **Benutzerwechsel im selben Browser:** Die Karte darf nichts vom vorigen Benutzer behalten. Das gehört in die Tests.

## Umzug eines bestehenden Kontos

Das gemeinsame Konto wird zum privaten Konto **eines** Benutzers. Neu verknüpfen muss er nicht, weil Sitzung und Nummer in der App gleich bleiben. Es wechselt nur, wer in Home Assistant darauf zugreift.

**Wer darf das?** Nur ein Admin, und nur für sich selbst. Sonst könnte jemand einem anderen ein fremdes Konto zuschieben.

**Vorher zeigt die Karte, was wegfällt.** Zum Beispiel: „Die Türklingel schickt über dieses Telegram. Danach geht das nicht mehr.“ Geprüft werden Türklingel, Familiengruppe, Kindermessenger, Vorlesen, Sprachbefehle und geplante Nachrichten. Automationen, die Dienste aufrufen, können wir nicht sicher finden. Darauf weisen wir hin.

**Ablauf**

1. Backup empfehlen und bestätigen lassen.
2. Das gemeinsame Modul anhalten. Dieselbe Telegram-Sitzung darf nie doppelt laufen.
3. Nachrichten und Löschvermerke dieses Messengers in das neue Archiv kopieren, auch importierte Chats.
4. Anzahl vergleichen. Stimmt sie nicht, bleibt alles beim Alten.
5. Sitzung, Verlauf, Lesemarken, Markierungen und geplante Nachrichten übernehmen.
6. Umschalten, mit einem einzigen gespeicherten Schritt.
7. Verbindung prüfen. Erst wenn sie steht, die alten Zeilen löschen.

Bricht etwas vor Schritt 6 ab, gilt der alte Stand. Danach macht der nächste Start dort weiter. **Zurück in den Haushalt** geht auf demselben Weg.

**Empfehlung für Jan:** WhatsApp und Signal umziehen. Telegram gemeinsam lassen, solange Türklingel oder Kindermessenger es brauchen.

Nach dem Umzug auf eine ältere Version zurückzugehen, ist nur mit dem Backup sicher. Die alte Version kennt private Konten nicht.

## Test mit zwei echten Konten

**Offen.** Dafür braucht es Handys und Konten der Beteiligten. Der Test prüft nur die Apps und kann vor dem Bauen laufen.

**Du brauchst:** zwei Handys mit eigenem WhatsApp, möglichst mit Zweitnummern wegen des Sperrrisikos. Für Signal genauso. Beide Personen müssen einverstanden sein.

1. Auf dem Testserver eine eigene WAHA-App starten, nicht die produktive. Vorher freien Speicher prüfen. 1 GB sollte übrig sein.
2. Im WAHA-Dashboard die Sitzungen `test-a` und `test-b` anlegen.
3. Handy A: **WhatsApp → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen**, QR-Code von `test-a` scannen. Handy B genauso mit `test-b`.
4. Je eine Nachricht von einem dritten Handy an A und an B schicken. Jede darf nur in ihrer Sitzung erscheinen.
5. Beide in dieselbe Gruppe aufnehmen und dort schreiben. Die Nachricht muss in beiden Sitzungen ankommen.
6. Speicher notieren: direkt danach und nach 24 Stunden.
7. App neu starten. Beide Sitzungen müssen ohne neuen QR-Code zurückkommen.
8. `test-a` abmelden. `test-b` muss weiterlaufen.
9. Am Ende beide Handys unter **Verknüpfte Geräte** trennen und die Test-App samt Daten löschen.

Für Signal gelten dieselben Schritte mit **Signal → Einstellungen → Gekoppelte Geräte**. Dort nacheinander scannen und nach jedem Scan prüfen, welche Nummer neu in der Kontoliste steht.

**Bestanden**, wenn keine Nachricht im falschen Konto erscheint, beide Konten den Neustart überstehen und der Speicher auch auf kleinen Geräten reicht.

## Qualitätsregeln

Es gilt die Quality Scale bis Platin:

- Netzwerk nur asynchron, gemeinsame Sitzung von Home Assistant, volle Typprüfung ohne neue Ausnahmen.
- App-Adressen und Erlaubnisse in den Einstellungen, Konten in einem privaten Speicher. Sie entstehen durch Benutzer ohne Adminrechte, und denen sind die Einstellungen von Integrationen verschlossen.
- Texte, Symbole und Fehlermeldungen übersetzt. Doku, `PRIVACY.md` und Wiki in Deutsch und Englisch.
- Abdeckung mindestens 95 %, für die gemeinsame Tür und den Umzug 100 %.

**Der wichtigste Test:** Benutzer A hat ein privates Konto mit erfundenen Nachrichten. Ein automatischer Test ruft dann **jeden** Messenger-Befehl, jede Datei-Adresse, jeden Dienst, die Diagnose und den Fehlerbericht als Benutzer B und als Admin auf. Nirgends darf etwas von A auftauchen, auch nicht in Zuständen, Ereignissen oder im Protokoll. Kommt ein neuer Befehl dazu und fehlt im Test, schlägt er fehl.

## Risiken

| Risiko | Gegenmittel |
| --- | --- |
| **Private Nachricht landet beim Falschen** | Eigener Hub je Benutzer, eine Tür, Test über alle Befehle. |
| **WhatsApp sperrt ein Konto** | Hinweis vor dem QR-Code, keine Massenfunktionen, Zweitnummer für Tests. Ausschließen lässt es sich nicht. |
| **Falsches Gefühl von Sicherheit** | Klarer Text vor dem Verbinden, keine Werbeaussage „privat vor allen“. |
| **Speicher reicht nicht** | Erst messen (Stufe 0). Anzahl der Konten begrenzen und in der Doku nennen. |
| **Ein Ausfall trifft alle** | Alle WhatsApp-Konten hängen an einer App, ebenso bei Signal. Je Person eine eigene App wäre stärker getrennt, kostet aber jedes Mal den Grundspeicher. |
| **Umzug verliert Daten** | Kopieren, zählen, umschalten, erst dann löschen. |
| **Druck in der Familie** | Niemand muss ein Konto verbinden. Bei Kindern entscheiden die Eltern mit dem Kind, der Kindermessenger bleibt der einfachere Weg. |

## Stufen

| Stufe | Inhalt | Umfang | Fertig, wenn |
| --- | --- | --- | --- |
| **0. Zwei echte Konten** | Test oben, nur mit den Apps. | klein, kein Code | Trennung, Neustart und Speicher sind belegt. |
| **1. Unterbau** | Eigener Hub je Benutzer, eine Tür, getrennter Speicher, Signal-Nummer fest zuordnen, Test über alle Befehle. Noch unsichtbar. | 2 PRs, groß | Alles Bestehende läuft unverändert. Der Test findet kein Leck. |
| **2. WhatsApp privat** | Erlaubnis je Benutzer, Verbinden per QR, Chats, Senden, Medien, Suche, Archiv, Trennen, Benutzer löschen. | 2 bis 3 PRs, groß | Zwei Personen nutzen ihr WhatsApp nebeneinander. Ein zweiter Admin sieht nichts. |
| **3. Umzug und Signal** | Bestehendes Konto übernehmen und zurückgeben. Signal mit Bestätigung der Nummer und Zugangssperre für die App. | 3 PRs, mittel bis groß | Umzug mit Archiv klappt, auch nach Abbruch an jeder Stelle. |
| **4. Telegram und Komfort** | Telegram in der Karte anmelden, Matrix bei Bedarf, einzelne Freigaben, zum Beispiel „Türklingel darf über mein Telegram schreiben“. | 2 bis 3 PRs, mittel | Jede Freigabe erteilt und widerruft nur der Besitzer. |

Das ist eines der größeren Vorhaben: etwa 9 bis 11 PRs. Es ändert die Grundlage aller Messenger und gehört deshalb nicht in eine Version, die kurz vor der Freigabe steht. Nach Stufe 2 lohnt eine Pause mit Alltagstest in der Familie.

## Empfehlung

**Bauen, aber erst nach dem Test mit zwei echten Konten.** Danach Unterbau und WhatsApp, denn das bringt der Familie am meisten. Discord bleibt gemeinsam.

Will die Familie Chats nur gelegentlich am Tablet lesen, reicht oft WhatsApp Web im Browser. Der eigene Weg lohnt sich, wenn alles in einer Karte liegen soll.

## Entscheidungen für Jan

| Nr. | Frage | Empfehlung | Andere Möglichkeit |
| --- | --- | --- | --- |
| 1 | Reicht der Schutz vor Mitbenutzern, wenn der Betreiber technisch weiter herankommt? | Ja, mit klarem Hinweis | Nicht bauen. Mehr Schutz ist auf einem gemeinsamen Rechner nicht ehrlich möglich |
| 2 | Wer testet mit zwei echten Konten (Stufe 0)? | Jan und eine zweite Person, mit Zweitnummern | Nur Jan mit zwei eigenen Nummern |
| 3 | Welche Messenger? | WhatsApp, dann Signal, dann Telegram | Nur WhatsApp |
| 4 | Wer sieht gemeinsame Messenger? | Weiter nur Admins | Freigabe je Benutzer, zum Beispiel fürs Wandtablet |
| 5 | Welche von Jans Konten ziehen um? | WhatsApp und Signal, Telegram bleibt gemeinsam | Alle, dann verlieren Türklingel und Kindermessenger ihr Telegram |
| 6 | Dürfen Kinder eigene Konten verbinden? | Ja, wenn ein Admin es einzeln erlaubt | Nur Kindermessenger |
| 7 | Was passiert, wenn ein Benutzer gelöscht wird? | Sofort trennen und alles löschen | 7 Tage aufheben. Lesen könnte es dann aber niemand mehr |

**Nächster Schritt:** Entscheidungen 1 und 2. Danach der Test mit zwei Handys.
