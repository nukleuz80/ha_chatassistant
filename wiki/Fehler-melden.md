🏠 [Start](Home) · 🇬🇧 [English version](Report-a-bug)

# Fehler melden

Als Administrator öffnest du in der Karte **Einstellungen → Hilfe & Kontakt → Fehler melden**. Wenn das Senden einer Messenger-Textnachricht scheitert, findest du den Knopf auch direkt in der Fehlermeldung.

1. Prüfe den vollständigen Bericht in der Vorschau. Ergänze oben, was du getan hast, was du erwartet hast und was passiert ist. Entferne Angaben, die du nicht teilen möchtest.
2. **Kopieren** legt den bearbeiteten Text in die Zwischenablage. Du kannst die Vorschau auch einfach schließen.
3. **Auf GitHub öffnen** überträgt den Text als Teil der Adresse an GitHub. Diese Adresse kann im Browserverlauf stehen. Bei mehr als 2.000 Zeichen in der fertigen Adresse kopiert die Karte den Text und öffnet ein leeres Issue. Füge den Text dort ein und ergänze einen Titel.
4. Erst wenn du das Issue auf GitHub abschickst, wird es öffentlich. **Eigene Ergänzungen werden nicht geschwärzt.** Lass Namen, Nachrichten, Telefonnummern und Zugangsdaten weg.

## Hilfe & Kontakt

Unter **Einstellungen → Hilfe & Kontakt** kannst du mit **Idee / Frage auf GitHub** ein [neues Issue in ChatAssistant](https://github.com/nukleuz80/ha_chatassistant/issues/new/choose) in einem neuen Fenster öffnen. Dabei wird kein Fehlerbericht übertragen. Über **Matrix-Gruppe** kannst du dem öffentlichen Raum [#chatassistant:matrix.org](https://matrix.to/#/#chatassistant:matrix.org) beitreten. Fragen kannst du auch auf dem öffentlichen [Discord-Server](https://discord.gg/DEp8PMKRex) stellen.

Nur Administratoren sehen **Fehler melden**. Einträge aus Anruflisten, Gesprächsprotokollen und Klingel-Ereignissen werden nicht in den Bericht übernommen.

## Was enthält die Vorschau?

Die Karte erstellt den Bericht auf Anfrage lokal. Sie zeigt Versionen von Karte, Integration und Home Assistant, Browser oder Companion-App sowie ausgewählte Diagnosewerte zu Modulen, Verbindungen, Optionen und Anzahlen.

Aus dem HA-Systemprotokoll kommen bis zu zehn aktuelle ChatAssistant-Einträge. Statt Freitext erscheinen technische Angaben wie Schweregrad, Zeilennummer, Häufigkeit und erkannte Fehlerklasse. Erkannte Chat-IDs erhalten einen nur innerhalb dieses Berichts vergleichbaren Hash. Ohne Systemprotokoll bleibt die Liste leer.

Die letzten zehn erkannten JavaScript-Fehler der Karte bleiben bis zum Neuladen im Arbeitsspeicher. Gespeichert werden nur Skript, Zeile und Fehlerart. Es gibt keinen automatischen Versand.
