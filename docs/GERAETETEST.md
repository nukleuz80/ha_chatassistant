# Gerätetest-Runde D3 (für Zug 1, Mo 14.12.2026)

**Testversion** `____` · **Datum** `____`

Die Kernprüfungen stammen aus der Runde für v2.63.x und haben bis zum 14.12.
Vorrang. Danach folgen Messenger und weitere Funktionen. Die Kamera-Reiter
sind ab v2.65.0 prüfbar. Für das Livebild nach dem Vollbild auf dem iPhone
v2.65.1 oder neuer verwenden.

Pro Punkt den Befund eintragen und abhaken, sobald der Punkt geprüft ist.
`✅` steht für das erwartete Ergebnis, `❌` für eine Abweichung. Kurz
notieren, was passiert ist. Fehlt ein Gerät, ein eingerichtetes Modul oder eine
andere Voraussetzung, «übersprungen» mit Grund eintragen und das Kästchen
frei lassen. Befunde im HA-Chat melden. Der Hauptentwickler trägt sie hier ein.

Für Anrufe zwei Geräte bereithalten, für die Konferenz drei. Für Hinweise
auf anderen HA-Seiten unter **Einstellungen → Anrufe & Ton**
**Türklingel auf allen HA-Seiten** und den Anrufstil **Kleine Karte**
verwenden. Die Messenger-Reiter mit einem HA-Administratorkonto und bereits
eingerichteten Modulen und Testchats prüfen. Für den Kameraton eine Kamera mit
Ton wählen. Den Türöffner nur mit einem dafür freigegebenen Testaufbau prüfen.
Push auf einem bereits eingerichteten Handy prüfen. Zugangsdaten, Adressen und
private Inhalte aus den Befunden weglassen.

## Android-App

Android-Version und HA-App-Version `____`

### Kernprüfungen bis 14.12.

- [ ] **Karte öffnen.** Sie lädt ohne Fehlermeldung und zeigt die oben eingetragene Testversion. **Befund** `____`
- [ ] **Sprachanruf annehmen und auflegen.** Das Zielgerät klingelt, beide hören einander. Das Gespräch endet auf beiden Seiten. **Befund** `____`
- [ ] **Videoanruf annehmen, Kamera wechseln und stummschalten.** Beide sehen einander. Der Kamerabildwechsel ist sichtbar, beim Stummschalten verstummt das eigene Mikrofon. **Befund** `____`
- [ ] **Anruf auf einer anderen HA-Seite.** Bei aktivem seitenübergreifendem Klingeln und eingestellter kleiner Karte erscheint sie oben rechts mit Profilbild, sofern hinterlegt. **Annehmen** öffnet den Anruf. **Befund** `____`
- [ ] **Einmal ablehnen und einmal ausklingeln lassen.** Das Klingeln endet jeweils, die anrufende Seite erhält eine Rückmeldung. **Befund** `____`
- [ ] **Hauskonferenz mit drei Geräten starten.** Die Einladung erscheint auch auf der anderen HA-Seite, wenn die seitenübergreifenden Hinweise aktiv sind. Alle drei hören einander. **Befund** `____`
- [ ] **Einstellungen prüfen.** Alle Einstellungsreiter lassen sich öffnen. Eine geänderte Geräteoption bleibt nach dem Neuladen gespeichert. Danach den ursprünglichen Wert wiederherstellen. **Befund** `____`

### Messenger und Transkription

- [ ] **Telegram.** Im eigenen Reiter eine Testnachricht senden, eine Antwort empfangen und ein Bild senden. Die Texte erscheinen auf beiden Seiten, das Bild lässt sich beim Empfänger öffnen. **Befund** `____`
- [ ] **WhatsApp (WAHA).** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Chat. **Befund** `____`
- [ ] **Signal.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Chat. **Befund** `____`
- [ ] **Matrix.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Raum. **Befund** `____`
- [ ] **Discord.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Kanal. **Befund** `____`
- [ ] **Anruf-Chat öffnen.** Text, Sprachnachricht und kurzes Video senden. Die Gegenseite kann den Text lesen und beide Medien abspielen. **Befund** `____`
- [ ] **Mitschreiben (CC) im Anruf einschalten und zustimmen.** Gesprochene Testwörter erscheinen als Untertitel. Nach dem Auflegen steht die Mitschrift unter **Protokolle**. **Befund** `____`

### Türklingel und Kamera-Reiter

- [ ] **Türklingel-Overlay.** Auf einer anderen HA-Seite bei aktivem **Türklingel auf allen HA-Seiten** und geschlossenem Kamera-Reiter klingeln lassen. Das Overlay erscheint mit Standbild, wechselt zu Livevideo und lässt sich schließen. **Befund** `____`
- [ ] **Standbild und Livebild.** Den Kamera-Reiter öffnen. Zuerst erscheint das letzte Bild, danach ein sichtbar bewegtes Livebild. **Befund** `____`
- [ ] **Vollbild an und aus.** Bei laufendem Livebild **Vollbild** wählen. Das Bild füllt den Bildschirm. Über die Android-Zurück-Geste oder die eingeblendete Steuerung das Vollbild verlassen. Der Kamera-Reiter ist wieder sichtbar und das Livebild läuft weiter. **Befund** `____`
- [ ] **Ton.** Bei laufendem Livebild auf **Ton** schalten, ein Geräusch an der Kamera erzeugen und **Ton** erneut antippen. Das Geräusch ist nur bei eingeschaltetem Ton zu hören. **Befund** `____`
- [ ] **Tür öffnen.** Im Türklingel-Reiter **Tür öffnen** wählen und den Dialog abbrechen. Danach erneut **Tür öffnen** wählen und bestätigen. Die Tür bleibt beim Abbruch zu und der Türöffner reagiert einmal auf die Bestätigung. **Befund** `____`
- [ ] **Auto-Stopp.** Ab Öffnen des Reiters etwa zwei Minuten ohne Reiterwechsel warten. Das Livebild hält an und **Weiter ansehen** erscheint. Bei Auswahl startet das Livebild erneut. **Befund** `____`
- [ ] **Reiter ausblenden.** Unter **Einstellungen → Gerät** bei der Kamera **Ausblenden** wählen und neu laden. Der Reiter bleibt auf diesem Gerät verborgen. **Anzeigen** bringt ihn zurück. **Befund** `____`

### Benachrichtigungen und weitere Prüfungen

- [ ] **Anruf-Push.** Die HA-App in den Hintergrund legen und das Handy anrufen lassen. Bei eingerichtetem Push erscheint eine Meldung mit den konfigurierten Aktionen. Nach einem unbeantworteten Anruf erscheint **Verpasster Anruf**. **Befund** `____`
- [ ] **Türklingel-Push.** Bei geschlossener HA-Ansicht und eingerichtetem Klingel-Push klingeln lassen. Die Meldung zur Türklingel erscheint auf dem Handy. **Befund** `____`
- [ ] **Unterwegs anrufen (mobil, WLAN aus).** Einen per Einladungscode verbundenen Freund oder einen Raum-Anruf über Nabu Casa testen. Der Ruf kommt an und beide hören einander. **Befund** `____`

## iPhone-App / Safari

iOS- und App-Version `____`. Die Liste einmal in der HA-App und einmal in Safari durchgehen. Befunde mit «App» bzw. «Safari» markieren und Häkchen erst setzen, wenn beide geprüft sind. Push-Punkte einmal für die HA-App prüfen.

### Kernprüfungen bis 14.12.

- [ ] **Karte öffnen.** Sie lädt ohne Fehlermeldung und zeigt die oben eingetragene Testversion. **Befund** `____`
- [ ] **Sprachanruf annehmen und auflegen.** Das Zielgerät klingelt, beide hören einander. Das Gespräch endet auf beiden Seiten. **Befund** `____`
- [ ] **Videoanruf annehmen, Kamera wechseln und stummschalten.** Beide sehen einander. Der Kamerabildwechsel ist sichtbar, beim Stummschalten verstummt das eigene Mikrofon. **Befund** `____`
- [ ] **Anruf auf einer anderen HA-Seite.** Bei aktivem seitenübergreifendem Klingeln und eingestellter kleiner Karte erscheint sie oben rechts mit Profilbild, sofern hinterlegt. **Annehmen** öffnet den Anruf. Für Klingelton die Seite vorher einmal antippen. **Befund** `____`
- [ ] **Einmal ablehnen und einmal ausklingeln lassen.** Das Klingeln endet jeweils, die anrufende Seite erhält eine Rückmeldung. **Befund** `____`
- [ ] **Hauskonferenz mit drei Geräten starten.** Die Einladung erscheint auch auf der anderen HA-Seite, wenn die seitenübergreifenden Hinweise aktiv sind. Alle drei hören einander. **Befund** `____`
- [ ] **Einstellungen prüfen.** Alle Einstellungsreiter lassen sich öffnen. Eine geänderte Geräteoption bleibt nach dem Neuladen gespeichert. Danach den ursprünglichen Wert wiederherstellen. **Befund** `____`

### Messenger und Transkription

- [ ] **Telegram.** Im eigenen Reiter eine Testnachricht senden, eine Antwort empfangen und ein Bild senden. Die Texte erscheinen auf beiden Seiten, das Bild lässt sich beim Empfänger öffnen. **Befund** `____`
- [ ] **WhatsApp (WAHA).** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Chat. **Befund** `____`
- [ ] **Signal.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Chat. **Befund** `____`
- [ ] **Matrix.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Raum. **Befund** `____`
- [ ] **Discord.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Kanal. **Befund** `____`
- [ ] **Anruf-Chat öffnen.** Text, Sprachnachricht und kurzes Video senden. Die Gegenseite kann den Text lesen und beide Medien abspielen. **Befund** `____`
- [ ] **Mitschreiben (CC) im Anruf einschalten und zustimmen.** Gesprochene Testwörter erscheinen als Untertitel. Nach dem Auflegen steht die Mitschrift unter **Protokolle**. **Befund** `____`

### Türklingel und Kamera-Reiter

- [ ] **Türklingel-Overlay.** Auf einer anderen HA-Seite bei aktivem **Türklingel auf allen HA-Seiten** und geschlossenem Kamera-Reiter klingeln lassen. Das Overlay erscheint mit Standbild, wechselt zu Livevideo und lässt sich schließen. **Befund** `____`
- [ ] **Standbild und Livebild.** Den Kamera-Reiter öffnen. Zuerst erscheint das letzte Bild, danach ein sichtbar bewegtes Livebild. **Befund** `____`
- [ ] **Vollbild an und aus.** Bei laufendem Livebild **Vollbild** wählen. Das Bild füllt den Bildschirm. Nach dem Schließen des Vollbilds läuft das Livebild im Reiter weiter oder lässt sich über **Pausiert – tippen zum Fortsetzen** wieder starten. **Befund** `____`
- [ ] **Ton.** Bei laufendem Livebild auf **Ton** schalten, ein Geräusch an der Kamera erzeugen und **Ton** erneut antippen. Das Geräusch ist nur bei eingeschaltetem Ton zu hören. **Befund** `____`
- [ ] **Tür öffnen.** Im Türklingel-Reiter **Tür öffnen** wählen und den Dialog abbrechen. Danach erneut **Tür öffnen** wählen und bestätigen. Die Tür bleibt beim Abbruch zu und der Türöffner reagiert einmal auf die Bestätigung. **Befund** `____`
- [ ] **Auto-Stopp.** Ab Öffnen des Reiters etwa zwei Minuten ohne Reiterwechsel warten. Das Livebild hält an und **Weiter ansehen** erscheint. Bei Auswahl startet das Livebild erneut. **Befund** `____`
- [ ] **Reiter ausblenden.** Unter **Einstellungen → Gerät** bei der Kamera **Ausblenden** wählen und neu laden. Der Reiter bleibt auf diesem Gerät verborgen. **Anzeigen** bringt ihn zurück. **Befund** `____`

### Benachrichtigungen und weitere Prüfungen

- [ ] **Anruf-Push.** Die HA-App in den Hintergrund legen und das Handy anrufen lassen. Bei eingerichtetem Push erscheint eine Meldung mit den konfigurierten Aktionen. Nach einem unbeantworteten Anruf erscheint **Verpasster Anruf**. **Befund** `____`
- [ ] **Türklingel-Push.** Bei geschlossener HA-Ansicht und eingerichtetem Klingel-Push klingeln lassen. Die Meldung zur Türklingel erscheint auf dem Handy. **Befund** `____`
- [ ] **Unterwegs anrufen (mobil, WLAN aus).** Einen per Einladungscode verbundenen Freund oder einen Raum-Anruf über Nabu Casa testen. Der Ruf kommt an und beide hören einander. **Befund** `____`

## Firefox Desktop

Betriebssystem und Firefox-Version `____`

### Kernprüfungen bis 14.12.

- [ ] **Karte öffnen.** Sie lädt ohne Fehlermeldung und zeigt die oben eingetragene Testversion. **Befund** `____`
- [ ] **Sprachanruf annehmen und auflegen.** Das Zielgerät klingelt, beide hören einander. Das Gespräch endet auf beiden Seiten. **Befund** `____`
- [ ] **Videoanruf annehmen, Kamera wechseln und stummschalten.** Beide sehen einander. Der Kamerabildwechsel ist sichtbar, beim Stummschalten verstummt das eigene Mikrofon. **Befund** `____`
- [ ] **Anruf auf einer anderen HA-Seite.** Bei aktivem seitenübergreifendem Klingeln und eingestellter kleiner Karte erscheint sie oben rechts mit Profilbild, sofern hinterlegt. **Annehmen** öffnet den Anruf. **Befund** `____`
- [ ] **Einmal ablehnen und einmal ausklingeln lassen.** Das Klingeln endet jeweils, die anrufende Seite erhält eine Rückmeldung. **Befund** `____`
- [ ] **Hauskonferenz mit drei Geräten starten.** Die Einladung erscheint auch auf der anderen HA-Seite, wenn die seitenübergreifenden Hinweise aktiv sind. Alle drei hören einander. **Befund** `____`
- [ ] **Einstellungen prüfen.** Alle Einstellungsreiter lassen sich öffnen. Eine geänderte Geräteoption bleibt nach dem Neuladen gespeichert. Danach den ursprünglichen Wert wiederherstellen. **Befund** `____`

### Messenger und Transkription

- [ ] **Telegram.** Im eigenen Reiter eine Testnachricht senden, eine Antwort empfangen und ein Bild senden. Die Texte erscheinen auf beiden Seiten, das Bild lässt sich beim Empfänger öffnen. **Befund** `____`
- [ ] **WhatsApp (WAHA).** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Chat. **Befund** `____`
- [ ] **Signal.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Chat. **Befund** `____`
- [ ] **Matrix.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Raum. **Befund** `____`
- [ ] **Discord.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Kanal. **Befund** `____`
- [ ] **Anruf-Chat öffnen.** Text, Sprachnachricht und kurzes Video senden. Die Gegenseite kann den Text lesen und beide Medien abspielen. **Befund** `____`
- [ ] **Mitschreiben (CC) im Anruf einschalten und zustimmen.** Gesprochene Testwörter erscheinen als Untertitel. Nach dem Auflegen steht die Mitschrift unter **Protokolle**. **Befund** `____`

### Türklingel und Kamera-Reiter

- [ ] **Türklingel-Overlay.** Auf einer anderen HA-Seite bei aktivem **Türklingel auf allen HA-Seiten** und geschlossenem Kamera-Reiter klingeln lassen. Das Overlay erscheint mit Standbild, wechselt zu Livevideo und lässt sich schließen. **Befund** `____`
- [ ] **Standbild und Livebild.** Den Kamera-Reiter öffnen. Zuerst erscheint das letzte Bild, danach ein sichtbar bewegtes Livebild. **Befund** `____`
- [ ] **Vollbild an und aus.** Bei laufendem Livebild **Vollbild** anklicken. Das Bild füllt den Bildschirm. Mit Esc das Vollbild verlassen. Das Livebild läuft im Reiter weiter. **Befund** `____`
- [ ] **Ton.** Bei laufendem Livebild auf **Ton** schalten, ein Geräusch an der Kamera erzeugen und **Ton** erneut antippen. Das Geräusch ist nur bei eingeschaltetem Ton zu hören. **Befund** `____`
- [ ] **Tür öffnen.** Im Türklingel-Reiter **Tür öffnen** wählen und den Dialog abbrechen. Danach erneut **Tür öffnen** wählen und bestätigen. Die Tür bleibt beim Abbruch zu und der Türöffner reagiert einmal auf die Bestätigung. **Befund** `____`
- [ ] **Auto-Stopp.** Ab Öffnen des Reiters etwa zwei Minuten ohne Reiterwechsel warten. Das Livebild hält an und **Weiter ansehen** erscheint. Bei Auswahl startet das Livebild erneut. **Befund** `____`
- [ ] **Reiter ausblenden.** Unter **Einstellungen → Gerät** bei der Kamera **Ausblenden** wählen und neu laden. Der Reiter bleibt auf diesem Gerät verborgen. **Anzeigen** bringt ihn zurück. **Befund** `____`

### Benachrichtigungen und weitere Prüfungen

- [ ] **Anruf-Benachrichtigung.** Bei geöffnetem Firefox einen Anruf einmal normal und einmal mit **Lautlos** empfangen. Beide Anrufe erscheinen. Nur der erste klingelt. Anschließend den ursprünglichen Zustand wiederherstellen. **Befund** `____`
- [ ] **Ohne HTTPS (lokale IP).** Falls ein lokaler HTTP-Zugang existiert, die Karte dort öffnen und einem Gespräch beitreten. Ein Hinweis zum reinen Zuhören erscheint und die Karte bleibt bedienbar. **Befund** `____`

## Wandtablet / Kiosk

Gerät, Betriebssystem und Kiosk-App `____`. Falls ein Echo Show als weitere Station vorhanden ist, die Liste dafür wiederholen.

### Kernprüfungen bis 14.12.

- [ ] **Karte öffnen.** Sie lädt ohne Fehlermeldung und zeigt die oben eingetragene Testversion. **Befund** `____`
- [ ] **Sprachanruf annehmen und auflegen.** Das Zielgerät klingelt, beide hören einander. Das Gespräch endet auf beiden Seiten. **Befund** `____`
- [ ] **Videoanruf annehmen, Kamera wechseln und stummschalten.** Beide sehen einander. Der Kamerabildwechsel ist sichtbar, beim Stummschalten verstummt das eigene Mikrofon. **Befund** `____`
- [ ] **Anruf auf einer anderen HA-Seite im Kiosk.** Bei aktivem seitenübergreifendem Klingeln und eingestellter kleiner Karte erscheint sie oben rechts mit Profilbild, sofern hinterlegt. **Annehmen** öffnet den Anruf. **Befund** `____`
- [ ] **Einmal ablehnen und einmal ausklingeln lassen.** Das Klingeln endet jeweils, die anrufende Seite erhält eine Rückmeldung. **Befund** `____`
- [ ] **Hauskonferenz mit drei Geräten starten.** Die Einladung erscheint auch auf der anderen HA-Seite, wenn die seitenübergreifenden Hinweise aktiv sind. Alle drei hören einander. **Befund** `____`
- [ ] **Einstellungen prüfen.** Alle Einstellungsreiter lassen sich öffnen. Eine geänderte Geräteoption bleibt nach dem Neuladen gespeichert. Danach den ursprünglichen Wert wiederherstellen. **Befund** `____`

### Messenger und Transkription

- [ ] **Telegram.** Im eigenen Reiter eine Testnachricht senden, eine Antwort empfangen und ein Bild senden. Die Texte erscheinen auf beiden Seiten, das Bild lässt sich beim Empfänger öffnen. **Befund** `____`
- [ ] **WhatsApp (WAHA).** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Chat. **Befund** `____`
- [ ] **Signal.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Chat. **Befund** `____`
- [ ] **Matrix.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Raum. **Befund** `____`
- [ ] **Discord.** Im eigenen Reiter eine Testnachricht senden und eine Antwort empfangen. Beide Texte erscheinen im richtigen Kanal. **Befund** `____`
- [ ] **Anruf-Chat öffnen.** Text, Sprachnachricht und kurzes Video senden. Die Gegenseite kann den Text lesen und beide Medien abspielen. **Befund** `____`
- [ ] **Mitschreiben (CC) im Anruf einschalten und zustimmen.** Gesprochene Testwörter erscheinen als Untertitel. Nach dem Auflegen steht die Mitschrift unter **Protokolle**. **Befund** `____`

### Türklingel und Kamera-Reiter

- [ ] **Türklingel-Overlay.** Auf einer anderen HA-Seite bei aktivem **Türklingel auf allen HA-Seiten** und geschlossenem Kamera-Reiter klingeln lassen. Das Overlay erscheint mit Standbild, wechselt zu Livevideo und lässt sich schließen. **Befund** `____`
- [ ] **Standbild und Livebild.** Den Kamera-Reiter öffnen. Zuerst erscheint das letzte Bild, danach ein sichtbar bewegtes Livebild. **Befund** `____`
- [ ] **Vollbild an und aus.** Bei laufendem Livebild **Vollbild** antippen. Das Bild füllt den Bildschirm. Danach das Vollbild verlassen. Das Livebild und die Bedienknöpfe im Kamera-Reiter sind wieder sichtbar. **Befund** `____`
- [ ] **Ton.** Bei laufendem Livebild auf **Ton** schalten, ein Geräusch an der Kamera erzeugen und **Ton** erneut antippen. Das Geräusch ist nur bei eingeschaltetem Ton zu hören. **Befund** `____`
- [ ] **Tür öffnen.** Im Türklingel-Reiter **Tür öffnen** wählen und den Dialog abbrechen. Danach erneut **Tür öffnen** wählen und bestätigen. Die Tür bleibt beim Abbruch zu und der Türöffner reagiert einmal auf die Bestätigung. **Befund** `____`
- [ ] **Auto-Stopp.** Ab Öffnen des Reiters etwa zwei Minuten ohne Reiterwechsel warten. Das Livebild hält an und **Weiter ansehen** erscheint. Bei Auswahl startet das Livebild erneut. **Befund** `____`
- [ ] **Reiter ausblenden.** Unter **Einstellungen → Gerät** bei der Kamera **Ausblenden** wählen und neu laden. Der Reiter bleibt auf diesem Gerät verborgen. **Anzeigen** bringt ihn zurück. **Befund** `____`

### Benachrichtigungen und weitere Prüfungen

- [ ] **Anruf-Benachrichtigung im Kiosk.** Bei geöffneter Kiosk-Ansicht und ausgeschaltetem **Lautlos** einen eingehenden Ruf ausklingeln lassen. Das Tablet klingelt, die Anzeige verschwindet nach dem Ruf und unter **Anrufe** steht ein verpasster Anruf. **Befund** `____`
- [ ] **Echo-Ansage (falls eingerichtet).** Einen Anruf außerhalb und während der konfigurierten Ruhezeit empfangen. Außerhalb der Ruhezeit sagt der Echo den Ruf an, während der Ruhezeit bleibt er stumm. **Befund** `____`

## Bekannte Grenzen

- iOS spielt den Klingelton auf anderen HA-Seiten erst nach einmaligem Tippen
  ab. Die Browser-Sperre ist als G1 für Zug 2 vorgesehen.
- QR-Scan ist auf Android beschränkt (BarcodeDetector).
- Für die Türklingel ist ein go2rtc-Abbruch nach etwa acht Sekunden bekannt
  (Kandidat für Zug 2). Im Befund den Abbruch und einen möglichen Wechsel auf
  das direkte Kamerabild vermerken. Die bekannte Grenze allein zählt nicht
  als neuer Fehler.
