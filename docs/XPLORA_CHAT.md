# Xplora im ChatAssistant

Im **Xplora-Tab** wählst du die Uhr aus. Ist das Modell in Home Assistant hinterlegt, steht es neben dem Namen der Uhr.
Direkt neben **Xplora-Uhr** siehst du Akku in Prozent, die Erreichbarkeit als
Punkt und das Alter der letzten Aktualisierung. Die Angaben wechseln mit der
Uhr im Auswahlfeld. Der Punkt ist grün, wenn die Uhr erreichbar ist.
Als Administrator kannst du von dort direkt **Xplora-Integration öffnen**. Die
Integration öffnet sich in einem neuen Tab, sodass der Chatentwurf erhalten bleibt.

Unter der Uhrauswahl wechselst du zwischen **Chat**, **Statistik**, **Map**,
**Schulzeiten** und **Erinnerungen**. Der Chat springt beim Öffnen, beim
Aktualisieren und bei neuen Nachrichten zum neuesten Eintrag.

Die Statistik zeigt für die ausgewählte Uhr zuerst Akku, Ladestatus, Erreichbarkeit,
heutige Schritte und den letzten Abruf, soweit diese Entitäten aktiviert sind.
Darunter findest du alle weiteren aktiven Xplora-Entitäten dieser Uhr.
Auf schmalen Ansichten rücken Symbol, Name und Wert in kompaktere Karten zusammen.
Tippe auf eine Karte, um die Entitätsdetails in Home Assistant zu öffnen.
Die Werte stammen aus den aktuellen Home-Assistant-Zuständen. Beim Öffnen
und über **Aktualisieren** liest ChatAssistant diese Zustände erneut.
Es gelten die ChatAssistant-Freigabe der Uhr und die Home-Assistant-Leserechte
der jeweiligen Entität.

## Schulzeiten

Der eigene Reiter **Schulzeiten** lädt die in Xplora gespeicherten Zeitfenster
mit Uhrzeiten und Wochentagen. Mit **Schulzeit hinzufügen** legst du für die
ausgewählte Uhr ein Zeitfenster mit Beginn, Ende und Wochentagen an. Die
Schaltfläche erscheint auch bei leerer Liste, sofern deine Xplora-Integration
das Anlegen unterstützt und du die nötigen Steuerungsrechte hast.
Schalte jedes Zeitfenster einzeln an oder aus.
**An** aktiviert den gespeicherten Zeitplan. Die Uhr wechselt zu den angegebenen
Zeiten in den Schulmodus. Über **Bearbeiten** änderst du Beginn, Ende und
Wochentage eines vorhandenen Zeitfensters.

Der Reiter liest den **Silents**-Sensor der Xplora-Integration. Ab Werk ist er
ausgeschaltet. Administratoren schalten ihn im Reiter mit **Sensor einschalten**
ein. Änderungen aus der Xplora-App erscheinen nach der nächsten Abfrage der
Xplora-Integration. Ein Xplora-Verwaltungskonto und die
ChatAssistant-Freigabe der Uhr sind erforderlich. Mit Home-Assistant-Leserechten
kannst du die Zeitfenster sehen. Zum Anlegen, Umschalten und Bearbeiten
brauchst du Steuerungsrechte.

## Erinnerungen

Im Reiter **Erinnerungen** siehst du die für die ausgewählte Uhr gespeicherten
Xplora-Alarme. Mit **Erinnerung hinzufügen** legst du einen Alarm mit Uhrzeit,
optionalem Namen und Wochentagen an. Die Schaltfläche erscheint auch bei
leerer Liste, sofern du die Uhr steuern darfst und die Xplora-Integration
das Anlegen unterstützt. Über **Bearbeiten** änderst du einen vorhandenen Namen, die
Uhrzeit und die Wochentage. Jeder Eintrag lässt sich einzeln ein- oder
ausschalten. Dafür muss der **Alarms**-Sensor eingeschaltet sein. Es gelten
dieselben Lese- und Steuerungsrechte wie bei den Schulzeiten.

## Uhr anrufen

Trage zuerst die Telefonnummer der Uhr ein: **Einstellungen → Geräte & Dienste →
ChatAssistant → Konfigurieren → Messenger → Xplora-Freigaben**.

Über **Anrufen** wählst du den Anrufweg zur SIM der ausgewählten Uhr. Die
**Telefon-App auf diesem Gerät** öffnet die zum Telefonieren eingerichtete App.
Sind im ChatAssistant-Telefon FRITZ!Box- oder SIP-Leitungen eingerichtet,
sehen Administratoren diese einzeln zur Auswahl. Die gemeinsame Telefonanlage
bleibt Administratoren vorbehalten, wenn der Anruf im Xplora-Reiter gestartet
wird. Andere Benutzer können bei freigegebener Uhr und Steuerungsrechten
die Telefon-App auf ihrem eigenen Gerät nutzen.

## Map

**Map** zeichnet die aufgezeichneten Standortpunkte eines Tages als Linie auf
der Home-Assistant-Karte. Der pulsierende Punkt in der heutigen Ansicht ist
der zuletzt gemeldete Standort. Die Uhrzeit steht über der Karte. Frühere Tage
zeigen einen statischen Endpunkt. Die Linie verbindet gemeldete Positionen in
zeitlicher Reihenfolge.

Wähle einen der letzten drei Tage. Bereits archivierte Tage erscheinen, wenn der
Sensor **Location History** der Xplora-Integration eingeschaltet ist.
ChatAssistant ruft den Verlauf beim Öffnen, bei der Tagesauswahl und über
**Aktualisieren** ab. Dafür braucht die Uhr einen aktiven Xplora-Tracker. Es
gelten die ChatAssistant-Freigabe der Uhr sowie die Home-Assistant-Leserechte
für Tracker und Standortverlauf.

## Kurztexte

**Eigene Kurztexte** stehen als Schaltflächen über dem Eingabefeld. Tippe auf
einen Text, um ihn direkt zu senden. Ein angefangener Entwurf bleibt erhalten.
Über **Kurztext hinzufügen** oder **Kurztexte bearbeiten** kannst du bis zu zehn
Texte pro Uhr speichern und entfernen. Sie gehören zum Home-Assistant-Benutzer
und werden im aktuellen Browser gespeichert.

Unter **Vorschläge** stehen die mitgelieferten Standardtexte und die Phrasen,
die Xplora für diese Uhr zurückliefert. ChatAssistant liest die Xplora-Vorlagen
beim Öffnen und über **Aktualisieren**.

## Bilder und Sprachnachrichten

Bilder und Sprachnachrichten laden direkt im Verlauf, sobald sie sichtbar werden.
Sprachnachrichten haben einen Player. Sollte ein Anhang nicht laden, tippe auf
**Anhang erneut laden**.

1. **Bild auswählen** öffnet die Dateiauswahl. ChatAssistant verkleinert das Bild und zeigt die JPEG-Vorschau.
2. **Sprachnachricht aufnehmen** benötigt Mikrofonzugriff. Öffne Home Assistant über HTTPS. Die Aufnahme endet spätestens nach 15 Sekunden. Du kannst sie vor dem Versand anhören. Ist die Aufnahme blockiert, kannst du über **Audiodatei auswählen** eine kurze Aufnahme hinzufügen, etwa eine M4A-Datei aus den iPhone-Sprachmemos. Für den Versand werden die ersten 15 Sekunden verwendet.
3. **Senden** übermittelt den Anhang an die ausgewählte Uhr. **Anhang entfernen** verwirft die Vorschau.

Die beiden Medienfunktionen und der Abruf der Cloud-Vorlagen benötigen die passende Version der Xplora-Integration. Die bestehende Freigabe und die Home-Assistant-Berechtigungen gelten für die ausgewählte Uhr. Leseberechtigte Nutzer können den Verlauf lesen. Der Versand erfordert zusätzlich Steuerungsrechte.

Die Xplora-Integration wandelt Browseraufnahmen mit FFmpeg je nach verfügbaren Encodern in AMR-NB oder MP3 um. Das JPEG und der AMR-NB-Versand wurden auf einer Uhr bestätigt. Der MP3-Pfad stammt aus der Xplora-App und wurde lokal geprüft.
