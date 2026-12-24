# Entwurf: Systemcheck mit Vorschlägen

Stand 24.12.2026. Nur ein Entwurf, gebaut ist noch nichts.

## Ziel

ChatAssistant vergleicht die Einstellungen mit dem, was ein Gerät wirklich schafft, und
sagt in einfachen Worten, was sich verbessern lässt. Jeder Vorschlag nennt den Messwert
und die Folge. Wo es geht, gibt es einen Knopf „Übernehmen“. **Von selbst ändert sich nichts.**

| Handy hell | Handy dunkel |
|---|---|
| ![Systemcheck mit drei Vorschlägen, hell](konzept/systemcheck-handy-hell.png) | ![Systemcheck mit drei Vorschlägen, dunkel](konzept/systemcheck-handy-dunkel.png) |

![Systemcheck auf dem Desktop](konzept/systemcheck-desktop-hell.png)

Die Werte in den Bildern sind Beispiele.

## Bedienung

- **Einstellungen → Gerät → „Systemcheck“.** Er prüft das Gerät, auf dem er geöffnet ist.
- Oben stehen Vorschläge, darunter eingeklappt „In Ordnung“ und „Nicht messbar“.
- „Übernehmen“ ändert genau eine Einstellung auf diesem Gerät. Danach steht dort
  „Rückgängig“.
- „Ausblenden“ verbirgt einen Vorschlag, bis sich der Messwert deutlich verschlechtert.
- Kein Pop-up und keine Push-Nachricht. Höchstens ein Punkt am Eintrag in den Einstellungen.

## Was heute schon gemessen wird

| Messung | Wo | Reicht das? |
|---|---|---|
| Größe, Codec und verworfene Bilder des empfangenen Videos | Prüfung bei fehlendem Bild in der Konferenz | Nein, läuft nur bei Störungen und wird nicht ausgewertet |
| Verbindungsweg (direkt oder über Relay) | Babyphone, nur in der Browserkonsole | Nein |
| Tonpegel | Babyphone | Für den Check nicht nötig |
| Akkustand und Laden | Babyphone, über Browser oder HA-Sensor | Ja |
| Sicherer Kontext, Mikrofonfreigabe | beim Start eines Anrufs | Ja |
| Modulstatus und Fehlerzähler | Diagnose-Datei der Integration | Ja, für den Teil über Home Assistant |

Die Kamera wird heute mit 1280 × 720 angefragt, ohne Grenze für Bilder pro Sekunde. Eine
Einstellung dafür gibt es nicht. **Ohne sie hätte „Übernehmen“ beim Video nichts zu ändern.**
Sie gehört deshalb zu Stufe 1.

## Was neu dazukommt

Während eines Videoanrufs liest die Karte alle fünf Sekunden die Verbindungswerte des
Browsers. Sie hält nur Zwischensummen und speichert am Ende eine kurze Zusammenfassung.

| Messwert | Chrome, Edge, Android-App | Safari, iPhone-App | Firefox |
|---|---|---|---|
| Bildgröße, Bilder pro Sekunde, verworfene Bilder | ja | größtenteils | größtenteils |
| Laufzeit und Paketverlust | ja | ja | ja |
| Grund einer Drosselung (Gerät oder Leitung) | ja | nicht verlässlich | nicht verlässlich |
| Akku | ja | nur über HA-Sensor | nur über HA-Sensor |
| WLAN-Empfang | nein | nein | nein |

Die Tabelle stützt sich auf die Browser-Dokumentation und muss vor dem Bau an echten Geräten geprüft
werden. Fehlt ein Wert, steht er unter „Nicht messbar“. Er zählt nie als gut oder schlecht.

### WLAN-Empfang

Kein Browser verrät die Signalstärke. Es gibt zwei ehrliche Wege:

1. **Sensor in Home Assistant:** Die Android-App kann die Signalstärke melden, der Sensor muss
   dort meist erst eingeschaltet werden. Auch manche Router-Integrationen liefern sie. Der Benutzer
   ordnet den Sensor dem Gerät einmal zu. Die iPhone-App meldet Verbindungsart und Netzname, für
   die Signalstärke ist dort kein Sensor dokumentiert.
2. **Ohne Sensor:** Bei Paketverlust sagt der Check „Die Verbindung ist unzuverlässig, möglich
   ist schwaches WLAN“. Er behauptet nie, das WLAN gemessen zu haben.

## Vorschläge und Schwellen

Die Schwellen sind Startwerte. Bewertet wird erst ab 60 Sekunden Videoanruf, und nur, wenn
**zwei der letzten drei Anrufe** auffällig waren. Ein einzelner Aussetzer löst nichts aus.

| Prüfung | Auffällig ab | Warum dieser Wert | Vorschlag | Knopf |
|---|---|---|---|---|
| Gerät überlastet | 30 % der Zeit wegen Rechenleistung gedrosselt | kurze Drosselung beim Start ist normal | Kamera auf 640 × 360 und 15 Bilder | ja |
| Leitung zu schmal | 30 % der Zeit wegen Bandbreite gedrosselt | wie oben | Kamera auf 640 × 360, sonst näher an den Router | ja |
| Empfang ruckelt | mehr als 5 % verworfene Bilder | darunter fällt es kaum auf, Erfahrungswert | Gegenstelle soll kleiner senden | nein, Hinweis |
| Verbindung unzuverlässig | mehr als 3 % Paketverlust | Ton leidet hörbar, Erfahrungswert | WLAN oder Kabel prüfen | nein |
| Lange Verzögerung | über 300 ms hin und zurück | entspricht 150 ms je Richtung, Richtwert aus ITU-T G.114 | Verbindungsweg prüfen | nein |
| Umweg über Relay | beide Geräte im selben Zuhause, trotzdem Relay | lokal sollte es direkt gehen | Netztrennung (Gastnetz, VLAN) prüfen | nein |
| WLAN schwach | Sensor unter −75 dBm | darunter wird Video meist unzuverlässig, Erfahrungswert | Standort oder Repeater | nein |
| Akku beim Babyphone | unter 30 % und lädt nicht | reicht oft nicht für eine Nacht | Ladekabel anschließen | nein |
| Seite nicht sicher | kein HTTPS | Mikrofon und Kamera sind dann gesperrt | Anleitung öffnen | Link |
| Mikrofon, Kamera, Mitteilungen | vom Browser gesperrt | Anrufe bleiben stumm oder unbemerkt | Freigabe erklären | nur wenn der Browser noch fragen darf |

Umgekehrt gilt: Läuft alles gut, schlägt der Check **keine** höhere Auflösung vor. Ein
gutes Ergebnis von gestern belegt nicht, dass das Gerät mehr schafft.

### Kamerabilder aus Home Assistant

Ist ein Kamerastream viel größer als seine Anzeige und werden dabei Bilder verworfen, empfiehlt der Check
den kleineren Stream der Kamera. Beides muss zutreffen, denn ein großes Bild allein ist kein
Fehler. Die Karte kann das messen. Umstellen kann es nur ein Administrator, weil es die Kamera
für alle Geräte ändert. Deshalb erst Stufe 2.

## Datenschutz

- Die Messwerte bleiben **im Browser dieses Geräts**: höchstens zehn Zusammenfassungen,
  nach 30 Tagen gelöscht, mit Knopf „Messwerte löschen“.
- Gespeichert werden Datum, Dauer und Zahlen. Keine Namen, Gegenstellen, IP-Adressen,
  Netznamen und Inhalte.
- Es geht nichts an ChatAssistant, Entwickler oder andere Dienste.
- Ein Geschwindigkeitstest über fremde Server ist nicht vorgesehen.
- Auf gemeinsam genutzten Geräten sieht jeder am selben Browser dieselben Zahlen.

## Stufen

| Stufe | Inhalt |
|---|---|
| 1 | „Dieses Gerät“: Messung bei Videoanrufen, Freigaben, HTTPS, Akku. Neue Einstellung „Kamerabild: Standard oder sparsam“ mit Übernehmen und Rückgängig. |
| 2 | Kamerastreams, WLAN-Sensor zuordnen, Module von Home Assistant für Administratoren |
| 3 | Übersicht aller Geräte im Haus für Administratoren, nur mit Zustimmung am jeweiligen Gerät |

Stufe 1 braucht keine Änderung am Server und keine neue Berechtigung. Sie deckt Jans Beispiele
Auflösung und Bilder pro Sekunde ab. Schwaches WLAN erkennt sie nur als „Verbindung unzuverlässig“.

## Vor dem Bau zu prüfen

- Welche Werte liefern die iPhone-App, ein Android-Tablet und ein Fire-Tablet wirklich?
- Kostet die Messung auf einem schwachen Tablet spürbar Leistung?
- Hält sich jede Kamera an 640 × 360 und 15 Bilder? Browser dürfen abweichen, die Karte muss danach
  den echten Wert zeigen.

## Entscheidungen für Jan

1. Mit Stufe 1 beginnen? *Empfehlung: ja.*
2. Beim Kamerabild nur „Standard“ und „Sparsam“ statt freier Zahlen? *Empfehlung: ja.*
3. Hinweis nur als Punkt in den Einstellungen, nie als Nachricht? *Empfehlung: ja.*
4. Messwerte nur auf dem Gerät behalten? *Empfehlung: ja.*

## Quellen

- [Grund der Drosselung](https://developer.mozilla.org/en-US/docs/Web/API/RTCOutboundRtpStreamStats/qualityLimitationReason)
- [Netzwerkangaben im Browser](https://developer.mozilla.org/docs/Web/API/NetworkInformation)
- [Sensoren der Companion-App](https://companion.home-assistant.io/docs/core/sensors)
- [ITU-T G.114](https://www.itu.int/ITU-T/recommendations/rec.aspx?rec=G.114)
