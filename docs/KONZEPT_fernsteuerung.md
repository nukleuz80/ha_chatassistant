# G7 – Maus und Tastatur im Hausanruf

**Empfehlung für [#259](https://github.com/nukleuz80/ha_chatassistant/issues/259)**
ist ein lokaler Helfer auf dem geteilten Rechner. Die helfende Person klickt
direkt ins vorhandene Freigabebild. Ein eigener WebRTC-Datenkanal überträgt die
Eingaben. Ob sie wirksam werden, entscheidet der Helfer am Zielrechner.

Der erste Pilot beschränkt sich auf einen 1:1-Videoanruf innerhalb derselben
Home-Assistant-Instanz, zwei Desktop-Browser und einen einzelnen Monitor am Ziel.
Anders als im [weiter gefassten G7-Plan](PLAN_remote_desktop.md) bleiben Freunde,
Räume, Gäste und Konferenzen für diese Funktion ausgeschlossen. Die bisherige
Bildschirmfreigabe (G5) bleibt unabhängig davon nutzbar.

## Was der Browser leisten kann

In der [Karte](../custom_components/chatassistant/cards/chatassistant-card.js)
holt `toggleScreenShare()` nach lokaler Auswahl über
[`getDisplayMedia()`](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getDisplayMedia)
einen Videotrack, optional mit Ton. `_syncPeerVideo()` tauscht das Kamerabild
über `replaceTrack()` aus. Die Auswahl erteilt keinerlei Eingaberechte.
Der vorhandene Kanal `chatassistant-screen-share` signalisiert den Bildwechsel
und stimmt die Audioübertragung ab. Er bleibt unverändert.

Die Karte kann Maus- und Tastaturereignisse in ihrer fokussierten Videoansicht
erfassen. Manche Tastenkürzel behält das Betriebssystem oder der Browser.
Am anderen Ende erreichen synthetische DOM-Ereignisse keine fremde
Desktop-Anwendung. Dort muss ein lokales Programm oder ein eingerichteter
Fernzugriffsdienst Eingaben an das Betriebssystem übergeben.

## Wege und geschätzter Aufwand

Grobe Planwerte für eine Person einschließlich erster Tests auf einer
Zielplattform. Die Zeilen beschreiben unterschiedliche Ausbaustände.
Betrieb, laufende Sicherheitsupdates und zusätzliche Plattformen kommen hinzu.

| Weg | Was damit erreichbar ist | Aufwand und Grenze |
| --- | --- | --- |
| [WebRTC DataChannel](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Using_data_channels) allein | Zweiter Kanal auf derselben PeerConnection. Ein Zeiger im Bild zeigt, wo geklickt werden soll. | 3–5 Personentage für einen Prototyp. Die Person vor Ort klickt selbst. |
| Lokaler Agent mit DataChannel | Python für den Versuch oder Go für ein separat verteiltes Programm. Nur das Ziel braucht Helfer und Browser-Erweiterung. Beide Seiten sehen weiter G5. | 4–8 Personenwochen **einschließlich** Kanal, Windows-Paket, Freigabe und Abbruchtests. Eigene Pflege für Betriebssystem und Browser. |
| [RustDesk](https://rustdesk.com/docs/en/self-host/client-configuration/advanced-settings/) | Beide Personen wechseln für die Bedienung in eine eigene Sitzung mit lokaler Bestätigung. Für einen Vergleich nur selbst gehostet und ohne dauerhaften Zugang. | 1–2 Personenwochen für Einrichtung und begleiteten Wechsel. Ein Startlink garantiert weder die Identität des Anrufers noch ein Ende beim Auflegen. |
| [noVNC/VNC](https://github.com/novnc/noVNC) | noVNC zeigt ein zweites Bild im Browser. Ein VNC-Server muss den aktiven Desktop teilen. Ohne WebSocket-Unterstützung braucht er zusätzlich einen Proxy wie websockify. | 2–4 Personenwochen für ein vorbereitetes Ziel. Verschlüsselung, lokale Zustimmung und Sitzungsende müssen bis zum Server durchgesetzt werden. |
| [System-Remote-Desktop, etwa Windows RDP](https://learn.microsoft.com/en-us/windows-server/remote/remote-desktop-services/clients/remote-desktop-allow-access) | Vorhandenen Client und geeigneten Host separat nutzen. Windows Home scheidet als RDP-Host aus. Je nach System kann die lokale Ansicht gesperrt oder eine andere Sitzung geöffnet werden. | 2–5 Personentage für einen manuellen Versuch auf vorbereiteten Geräten. Gemeinsame Sicht und lokaler Stopp sind vorab zu prüfen. |

Für die drei separaten Sitzungen ist eine vollständige Anrufbindung erst
schätzbar, wenn der jeweilige Dienst Zustimmung und Widerruf erzwingbar macht.
Bis dahin eignen sie sich nur zum Vergleich. Kein automatischer Wechsel zu
einem anderen Dienst, keine öffentlich geöffneten Fernzugriffsports.

## Freigabe vom Anruf bis zum Stopp

1. **Hausanruf prüfen.** Der Admin-Schalter „Fernsteuerung in Hausanrufen“
   ist ab Werk aus. Das Backend prüft bei jeder Anfrage und Verlängerung den
   Schalter, zwei angemeldete Hausnutzer und ihre aktive 1:1-Verbindung.
   Ein lokaler Netzwerkpfad, ein Anzeigename oder ein Flag aus der Karte
   genügt dafür nicht. Bei fehlendem Nachweis bleibt es beim Zuschauen.
2. **Anfrage binden.** Erst bei laufender Monitorfreigabe kann das Gegenüber
   „Steuerung anfragen“ wählen. Vorgeschlagen ist eine kurzlebige, vom Backend
   signierte Bestätigung für Anruf, beide Teilnehmer mit Rollen, ausgehandelten
   Peer-Fingerabdruck, aktuelle Freigabe und eine einmalige Zufallszahl des
   Helfers. Der Helfer prüft sie gegen den bei lokaler Einrichtung hinterlegten
   Instanzschlüssel. Für den Pilot soll die Erweiterung die Steuerdaten
   erst nach Abgleich mit der bestätigten Signalisierung weiterreichen.
   Kann sie den tatsächlichen Peer nur anhand ungeprüfter Angaben der
   Webseite bestimmen, bleibt die Eingabe gesperrt. Die DTLS-Verschlüsselung des Kanals allein beweist keine
   Hausmitgliedschaft.
3. **Vor Ort entscheiden.** Der Helfer zeigt den geprüften Gesprächspartner,
   den Monitor und den Umfang „Maus und Tastatur“ an. Erst „Einmal erlauben“
   am Ziel aktiviert Eingaben. Ablehnung oder Zeitablauf verwirft die Anfrage.
   Während des Dialogs sind alle Ferneingaben gesperrt. Es gibt keine Option
   zum Merken. Der Dialog warnt, dass das Gegenüber im gesamten Benutzerdesktop
   auch Programme öffnen und Daten verändern kann.
4. **Jederzeit beenden.** Ein dauerhaft sichtbarer lokaler Stopp und eine
   vom Browser unabhängige lokale Tastenkombination müssen auch bei laufender
   Ferneingabe funktionieren. Der Helfer sperrt zuerst die Eingabe, verwirft
   Warteschlange und Freigabe und löst fern gedrückte Tasten und Maustasten.
   Der Anruf und auf Wunsch das Bild laufen weiter. Eine neue Anfrage braucht
   wieder eine Entscheidung vor Ort.

Derselbe Widerruf gilt bei ausgeschaltetem Admin-Schalter, Auflegen, Wechsel
der Teilnehmer oder Bildquelle, Ende der Freigabe, gesperrtem Desktop und
Abbruch von Kanal oder lokaler Brücke. Bekannte Abbrüche wirken sofort.
Bei stillem Ausfall muss die Berechtigung lokal verfallen. Als Testziel gilt
eine Erneuerung pro Sekunde mit höchstens drei Sekunden Gültigkeit ab
Ausstellung. Der Helfer verlangt zusätzlich ein aktuelles Lebenszeichen der
Steueransicht. Verspätete Pakete oder eine Wiederverbindung dürfen eine
abgelaufene Sitzung nie reaktivieren.

## Technische Grenzen des Piloten

- **Lokale Brücke.** Die Erweiterung nimmt Nachrichten nur im eingerichteten
  HA-Ursprung und freigegebenen Anruftab an. Über
  [Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging)
  spricht ausschließlich die zugelassene Erweiterung mit dem Helfer.
  Kein lokaler HTTP-Listener. Der Helfer läuft ohne erhöhte Rechte.
  [Windows SendInput](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput)
  unterliegt den Integritätsgrenzen von Windows. Bei Rechteerhöhung stoppen
  und den Schritt lokal erledigen.
- **Bild und Fokus.** Nur einen nachweislich vollständig geteilten Einzelmonitor
  zulassen. Aus dem sichtbaren Videorechteck ohne schwarze Ränder normierte
  Koordinaten bilden und am Ziel auf die Monitorpixel abbilden. Bei unklarer
  Zuordnung, Tab- oder Fensterfreigabe bleibt die Steuerung aus. Bei ausbleibenden Videoframes,
  Fokusverlust der Steueransicht oder Geometriewechsel stoppen.
- **Eingaben.** Nur definierte Maus- und Tastenereignisse mit gültiger Sitzung
  und aufsteigender Sequenz akzeptieren. Klicks und Tasten geordnet und
  zuverlässig übertragen, Bewegungen vor dem Senden zusammenfassen. Bei
  Rückstau abbrechen. Keine Zwischenablage, Dateiübertragung oder Befehls-API.
  Diese Beschränkungen verhindern keinen Missbrauch eines bedienbaren Desktops.
  Deshalb nur vertrauenswürdigen Personen Zugriff geben.
- **Datenschutz.** Bild und Eingaben bleiben im WebRTC-Pfad. HA prüft nur
  die Berechtigung. Keine Eingaben, Bildinhalte, Teilnehmerdaten oder
  Sitzungsnachweise in Logs, Bus oder Diagnosen. Fehlertexte über
  `privacy.redact_sensitive_text` bereinigen. Keine zusätzlichen Cloud-Dienste.

## Stufenplan und Abnahme

1. **Ohne echte Eingaben beginnen.** Im Hausanruf einen Zeiger übertragen.
   Skalierung, Bildränder und Fokus prüfen. Bei deaktiviertem Schalter,
   externem Anruf, drittem Teilnehmer oder wiederverwendeter Bestätigung
   darf keine Steuerung zustande kommen.
2. **Windows 11 und Chromium im Testaufbau.** Erst die Zuordnung zum Monitor,
   die Bindung an den tatsächlichen Peer und den unabhängigen Stopp nachweisen.
   Dann Maus, danach Tastatur freigeben. Lokalen Stopp während eines Ziehvorgangs
   und bei gedrückter Umschalttaste testen. Keine nachlaufenden Eingaben,
   keine hängenden Tasten. Kann die Gegenstelle den Stopp blockieren oder
   eine Folgeanfrage selbst bestätigen, bleibt der Pilot beim Zeiger.
3. **Begrenzter Hauspilot.** Admin-Schalter im Betrieb ausschalten, Browser
   schließen, Netz trennen und neu verbinden. Widerrufszeit messen, erneute
   Zustimmung erzwingen und Protokolle prüfen. Mit älteren Karten und ohne
   Helfer muss G5 weiter funktionieren. Erst nach bestandener Abnahme signierte
   Pakete verteilen und weitere Betriebssysteme separat bewerten.
