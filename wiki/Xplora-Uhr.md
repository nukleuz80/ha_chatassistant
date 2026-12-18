🏠 [Start](Home) · 🇬🇧 [English version](Xplora-Watch)

Mit dem Xplora-Reiter kannst du Nachrichten an eine verbundene Uhr senden und die in Home Assistant verfügbaren Daten der Uhr ansehen.

## Einrichten

1. Installiere und verbinde [HA Xplora Watch](https://github.com/distante/ha-xplora-watch) ab 1.6.0. Prüfe, ob die Uhr in Home Assistant erscheint.
2. Öffne als Administrator **Xplora** in der ChatAssistant-Karte. Wähle die Uhr aus und füge ihren Chat hinzu. Wenn der Nachrichtensensor deaktiviert ist, wähle **Nachrichtensensor aktivieren und Chat hinzufügen**. Warte, bis Home Assistant den Sensor geladen hat.
3. Ist genau eine Uhr mit aktivem Nachrichtensensor verfügbar, öffnet sich ihr Chat für Administratoren automatisch. Eine gespeicherte Auswahl hat Vorrang.
4. Zum Teilen öffne **Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → Xplora-Freigaben**. Wähle die Uhr mit dem passenden Konto und die berechtigten Home-Assistant-Benutzer aus. Die Freigabe gilt für diese Uhr und ergänzt die Home-Assistant-Rechte.

## Bedienen

- **Chat.** Schreibe Text oder tippe einen Kurztext an, um ihn sofort zu senden. Unter **Eigene Kurztexte** kannst du bis zu zehn Texte je Uhr speichern. Ab v2.74.1 liegen sie in deinem Home-Assistant-Profil und sind auf allen Geräten verfügbar, auf denen du mit diesem Profil angemeldet bist. Wenn du den Xplora-Reiter nach dem Update öffnest, werden die im Browser und im Profil gespeicherten Kurztexte zusammengeführt, bis zu zehn je Uhr. Unter **Vorschläge** stehen eingebaute und von Xplora geladene Texte. **Aktualisieren** ruft neue Nachrichten ab. Bilder und Audio erscheinen im Verlauf. Wähle ein Bild für eine JPEG-Vorschau oder nimm eine Sprachnachricht auf. Alternativ kannst du eine Audiodatei auswählen. Gesendet werden höchstens die ersten 15 Sekunden.
- **Statistik.** Akku, Ladestatus, Erreichbarkeit, Schritte und weitere Werte stammen aus den aktiven Home-Assistant-Entitäten der gewählten Uhr. Tippe auf einen Wert, um seine Entitätsdetails zu öffnen.
- **Uhr steuern.** Je nach Uhr und Berechtigung kannst du sie orten, ihre Funktionen aktualisieren oder Meldungen abrufen. Administratoren können die Uhr neu starten oder ausschalten.
- **Karte.** Wähle einen der letzten drei Tage oder einen archivierten Tag, um gemeldete Standorte als Linie zu sehen. Für heute pulsiert der zuletzt gemeldete Punkt. Dafür braucht die Uhr einen aktiven Xplora-Tracker und du brauchst Leserechte für den Verlauf.
- **Schulzeiten und Erinnerungen.** Bei einem unterstützten Xplora-Verwaltungskonto kannst du Zeiten bzw. Alarme mit Wochentagen ansehen, hinzufügen, bearbeiten und einzeln schalten. Die Funktionen können auch bei deaktiviertem Schulzeiten- bzw. Alarm-Sensor verfügbar sein.
- **Anrufen.** Wähle die Telefon-App des Geräts. Administratoren sehen zusätzlich die eingerichteten FRITZ!Box- oder SIP-Leitungen. Der Anruf geht an die SIM der Uhr.
- **Direktlink.** Ergänze die URL deiner ChatAssistant-Ansicht um `?ca_tab=xplora` (bei bestehenden Parametern `&ca_tab=xplora`). Die Karte öffnet den Reiter, wenn dein Benutzer Zugriff hat.

## Ankunft zu Hause

Die Funktion ist für jede Uhr zunächst aus. Öffne als Administrator im **Xplora**-Chat der gewünschten Uhr **Ankunft zu Hause** unter dem Eingabefeld.

1. Wähle einen Echo für Begrüßung und Texte. Für eine Aufnahme kannst du auch einen anderen Lautsprecher wählen. Dann übernimmt der erste konfigurierte Echo die Begrüßung. Gib einen Text ein oder nimm eine Sprachnachricht auf. Im Messenger öffnet **Für Ankunft übernehmen** eine Sprachnachricht als Entwurf im Xplora-Reiter. Prüfe vor dem Speichern die ausgewählte Uhr.
2. Lege bei Bedarf eine Person, ein Zeitfenster, Wochentage und ein Ablaufdatum fest. Ohne Tagesauswahl gilt jeder Tag. Der Beginn zählt mit, das Ende ist ausgeschlossen. Auch über Mitternacht zählt der aktuelle lokale Wochentag. Das Ablaufdatum zählt mit. **Niemand zu Hause** setzt voraus, dass mindestens eine Person eingerichtet ist und alle Personen einen bekannten Status außerhalb von Zuhause haben.
3. Speichere bis zu 20 Einträge pro Uhr. Verschiebe sie in die gewünschte Reihenfolge. **Testabspielen** spielt einen gespeicherten Eintrag am gewählten Gerät auch bei ausgeschalteter Automatik und unabhängig von seinen Bedingungen ab. Die Ruhezeit gilt weiterhin. Der Test verbraucht keinen Eintrag.
4. Aktiviere **Bei „Bin da“ oder Ankunft zu Hause abspielen**. Auslöser sind eine neue eingehende Textnachricht „Bin da“ oder der Wechsel des zugehörigen Xplora-Trackers von einem bekannten anderen Ort nach Hause. Beide Meldungen innerhalb von zwei Minuten zählen pro Uhr als eine Ankunft.

Für die erste passende Nachricht spricht Alexa Media Player die Begrüßung. Die Wiedergabe folgt der Liste und berücksichtigt Ruhezeit und Lautstärkeplan. Für Rückmeldungen und Fehlerhinweise bei fehlendem Echo aktiviere Xplora-Push und wähle die Elterntelefone aus. Nur berechtigte Nutzer erhalten die Meldung. Bei anonymisierten Benachrichtigungen bleibt sie allgemein.

Home Assistant speichert Texte und die ersten 15 Sekunden jeder Aufnahme lokal. Beim Abspielen erhält Alexa den Uhrnamen und die Ansagetexte. Der Lautsprecher muss die Home-Assistant-Adresse erreichen und WAV abspielen können. Der zufällige Abruflink gilt nur für den aktuellen Abruf. Eine erfolgreiche Alexa-Übergabe bzw. der Abruf der Aufnahme entfernt einmalige Einträge. Das bestätigt keine hörbare Wiedergabe. Bei Fehlern bleiben die Einträge erhalten. Lösche abgelaufene oder nicht mehr benötigte Einträge in der Liste.

### „Bin unterwegs“ und Rückfrage

Öffne **Ankunft zu Hause → Ankunft prüfen**. Diese Funktion ist pro Uhr ausgeschaltet und unabhängig von der Begrüßung. Wähle zwei verschiedene Elternkonten mit Zugriff auf diese Uhr. Trage für jeden gewünschten Wochentag eine Ankunftszeit in der Home-Assistant-Zeitzone ein. Lass freie Tage leer. Ein optionaler Ferienkalender setzt die planmäßige Prüfung aus, solange er aktiv ist. Aktiviere die Prüfung und speichere.

- **Unterwegs** – Stelle den Text passend zur Schnellnachricht der Uhr ein. Beide Eltern sehen die Abfahrtszeit im Uhrenchat. Bei eingestellter Wegzeit sehen sie auch die voraussichtliche Ankunft. Die Prüfung verschiebt sich auf Meldezeit plus Wegzeit plus Puffer (standardmäßig 15 Minuten). Mit Wegzeit 0 bleibt der Tagesplan maßgeblich. Ein optionaler Echo sagt den Namen über Alexa nur an, wenn mindestens eine Person zu Hause ist und keine Ruhezeit gilt.
- **Rückfrage** – Fehlt „Bin da“ bei Ablauf des Puffers, erhält die Uhr den einstellbaren Fragetext über Xplora. Meldet der Tracker bereits Zuhause, erhalten nur die Eltern einen Hinweis zur Ankunft. Nach weiteren 10 Minuten ohne Ankunft sehen beide Eltern den letzten verfügbaren Standort, Akkustand und Meldezeitpunkt gemäß ihren Leserechten. Über **Anrufen** öffnest du mit Steuerberechtigung die vorhandenen Anrufoptionen.
- **Ohne Zeitplan** – An freien Tagen, bei aktivem Kalender oder nach der Tagesfrist startet „Bin unterwegs“ nur die Höchstdauer (standardmäßig 60 Minuten). Es gibt keine Ansage und keine Frage an die Uhr. Bleibt die Ankunft aus, erhalten beide Eltern den Hinweis.
- **Angekommen** – „Bin da“ oder die Heimkehr des Trackers beendet den Ablauf auch während der Ruhezeit. Nach einem Elternhinweis folgt die Entwarnung.

Die Prüfung läuft alle 30 Sekunden und setzt nach einem Neustart an der gespeicherten Stufe fort. Die letzten 20 persönlichen Hinweise je Uhr bleiben zusammen lokal gespeichert. Ausschalten oder Wechsel der Elternkonten löscht diese Hinweise. Für zusätzliche normale Push-Mitteilungen richte die Xplora-Ziele beider Eltern ein. Die Anonymisierung gilt auch hier. Ohne aktuelle Uhrdaten können Angaben fehlen oder veraltet sein.

## Grenzen

Mit reinen Leserechten kannst du den zuletzt geladenen Chatverlauf sehen. Für den Abruf neuer Chatnachrichten, den Versand und Änderungen an Schulzeiten oder Erinnerungen brauchst du Steuerungsrechte. Cloud-Kurztexte, Medienversand und das Anlegen von Schulzeiten oder Erinnerungen setzen entsprechende Funktionen in HA Xplora Watch voraus. Xplora erhält Nachrichten, Medien und mit der Uhr synchronisierte Änderungen über die Xplora-Anbindung.

## Fehlerbehebung

- **Uhr fehlt.** Prüfe zuerst die Uhr und ihr Konto in HA Xplora Watch. Kontrolliere dann Nachrichtensensor und Freigabe. Bei mehreren Konten kann dieselbe Uhr in getrennten Chats auftauchen.
- **Anhänge laden nicht.** Tippe am Anhang auf **Erneut laden**. Für eine Aufnahme öffne Home Assistant über HTTPS und erlaube den Mikrofonzugriff. Alternativ wähle eine kurze Audiodatei.
- **Standort oder Werte fehlen.** Prüfe, ob Tracker bzw. Sensoren aktiviert sind und Home Assistant Werte für die ausgewählte Uhr und den gewählten Tag hat.
- **Auf Nachrichten oder Akkuwarnungen reagieren.** Siehe [Xplora-Auslöser](Automationen-und-Beispiele#xplora-auslöser).
