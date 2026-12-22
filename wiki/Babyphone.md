🏠 [Start](Home) · 🇬🇧 [English version](Baby-Monitor)

Mit dem Babyphone wird ein Tablet oder Handy mit Kamera zum Babyphone. Du siehst und hörst von einem anderen Gerät aus zu und bekommst einen Alarm, wenn dein Kind weint.

**🧪 Experimentell** · Die Erkennung kann Weinen überhören oder andere Geräusche verwechseln. Verlasse dich zur Aufsicht nicht allein darauf.

## In vier Schritten starten

1. Öffne die Karte auf beiden Geräten über HTTPS.
2. Wähle auf dem Gerät im Kinderzimmer **Babyphone**. Markiere die Stationen, die zusehen und Alarme erhalten dürfen.
3. Tippe auf **Babyphone starten** und erlaube Kamera und Mikrofon.
4. Öffne auf dem Elterngerät **Babyphone → Ansehen und hören**.

Lass die Karte im Kinderzimmer im Vordergrund und das Gerät entsperrt. Teste Ton und Alarm, bevor du dich darauf verlässt. Manche Browser spielen Ton erst nach einem Tipp auf den Bildschirm ab.

Bild und Ton laufen direkt zwischen den Geräten. Nach Standby oder einem Neuladen verbindet sich das Elterngerät von selbst wieder, bis du das Babyphone stoppst. Ein Alarm-Push öffnet die Live-Ansicht.

## Geräusche wählen

Ab Werk achtet das Babyphone auf Babyweinen. Im Startdialog kannst du auch Hund, Katze, Maus, Alarm oder ein eigenes Geräusch antippen, einzeln oder zusammen. Unter **Feineinstellungen** hat jedes Geräusch eine eigene Schwelle, Mindestdauer und Alarmpause sowie auf Wunsch eigene Zielstationen.

Für jedes Geräusch gibt es einen Binärsensor für deine Automationen. Beispiele und alle Felder stehen unter [`chatassistant.babyphone`](Dienste-und-Ereignisse#chatassistantbabyphone).

## Bildschirmschoner und Einschlafmusik

Beides findest du im Startdialog unter **Feineinstellungen**.

- **Bildschirmschoner.** Nach der eingestellten Zeit zeigt das Gerät einen dunklen Sternenhimmel oder den Mond. Die Helligkeit ist einstellbar, 0 Sekunden schaltet ihn aus.
- **Einschlafmusik.** Spieluhr, rosa Rauschen oder Meeresrauschen mit einem Timer von 15, 30 oder 60 Minuten. Das Gerät erzeugt den Klang selbst und blendet ihn am Ende sanft aus. Auf Wunsch wird die Musik leiser, sobald Weinen erkannt wird.

## Erkennung an dein Kind anpassen

Bewerte einen Alarm mit **Stimmt** oder **Fehlalarm**. Hat das Babyphone nichts gemeldet, tippe auf **Weinen wurde übersehen**. Damit markierst du die letzten zehn Sekunden. Nach 40 neuen Beispielen trainiert Home Assistant die Erkennung neu. Ist das Ergebnis schlechter, bleibt die bisherige Erkennung aktiv. Das Lernen funktioniert nur, wenn ein Administrator das Babyphone gestartet hat.

Mit **Gelerntes zurücksetzen** löschst du alles Gelernte. Training und Zurücksetzen gibt es auch als [Dienste](Dienste-und-Ereignisse#chatassistantbabyphone_retrain).

## Ohne Tablet: die Babyphone-App

Hast du im Kinderzimmer schon eine Kamera mit Ton, brauchst du dort kein Tablet. Die optionale Home-Assistant-App **Babyphone (ChatAssistant)** hört eine oder mehrere Kameras ab und meldet Weinen über dieselben Wege. Zuhören dürfen nur die eingetragenen Empfänger. Für das Bild brauchen sie Leserechte auf die Kamera.

[App installieren](Installation-und-Einrichtung#5-optionale-apps-über-das-app-repository-installieren) · [Anleitung der App](https://github.com/nukleuz80/ha_chatassistant/blob/main/addon/babyphone/DOCS.md)

## Was wird gespeichert?

Tonaufnahmen speichert ChatAssistant nicht. Die Erkennung läuft im Browser des Kindergeräts oder in der App, ohne Cloud. Wenn du einen Alarm bewertest, speichert Home Assistant dazu abstrakte Klangmerkmale, höchstens 2.000 Beispiele. Push, Echo-Ansagen und Meldungen an eine Xplora-Uhr sind ab Werk aus und laufen über externe Dienste.

## Wenn etwas nicht klappt

- **Kein Ton auf dem Elterngerät.** Tippe auf **Ton an**. Browser geben Ton oft erst nach einem Tipp frei.
- **Kein Alarm.** Stelle unter **Feineinstellungen** die **Weinerkennung** auf **Hoch**.
- **Zu viele Alarme.** Stelle die **Weinerkennung** auf **Niedrig** oder verlängere Mindestdauer und Alarmpause.
- **Die Karte meldet den Lautstärkealarm.** Die Weinerkennung konnte nicht laden. Lade die Karte neu und starte das Babyphone noch einmal. Bis dahin löst jedes laute Geräusch aus.

Einen zusätzlichen Frigate-Sensor richtest du in den [Einstellungen](Einstellungen#-babyphone-experimentell-babyphone) ein.
