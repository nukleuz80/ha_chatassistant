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

## Grenzen

Mit reinen Leserechten kannst du den zuletzt geladenen Chatverlauf sehen. Für den Abruf neuer Chatnachrichten, den Versand und Änderungen an Schulzeiten oder Erinnerungen brauchst du Steuerungsrechte. Cloud-Kurztexte, Medienversand und das Anlegen von Schulzeiten oder Erinnerungen setzen entsprechende Funktionen in HA Xplora Watch voraus. Xplora erhält Nachrichten, Medien und mit der Uhr synchronisierte Änderungen über die Xplora-Anbindung.

## Fehlerbehebung

- **Uhr fehlt.** Prüfe zuerst die Uhr und ihr Konto in HA Xplora Watch. Kontrolliere dann Nachrichtensensor und Freigabe. Bei mehreren Konten kann dieselbe Uhr in getrennten Chats auftauchen.
- **Anhänge laden nicht.** Tippe am Anhang auf **Erneut laden**. Für eine Aufnahme öffne Home Assistant über HTTPS und erlaube den Mikrofonzugriff. Alternativ wähle eine kurze Audiodatei.
- **Standort oder Werte fehlen.** Prüfe, ob Tracker bzw. Sensoren aktiviert sind und Home Assistant Werte für die ausgewählte Uhr und den gewählten Tag hat.
- **Auf Nachrichten oder Akkuwarnungen reagieren.** Siehe [Xplora-Auslöser](Automationen-und-Beispiele#xplora-auslöser).
