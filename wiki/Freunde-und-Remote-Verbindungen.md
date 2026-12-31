🏠 [Start](Home) · 🇬🇧 [English version](Friends-and-Remote-Connections)

Alle Möglichkeiten, über das eigene Heimnetz hinaus zu telefonieren: **Freunde** (andere Home Assistants), **Raum-Code** (ohne eigenes HA) und **Multi-Provider Federation**.

## Überblick: Welcher Weg passt zu wem?

| Verfahren | Voraussetzung Gegenseite | Erreichbarkeit / Status | Empfehlung |
| :--- | :--- | :--- | :--- |
| **🤝 Freunde** | Eigenes Home Assistant + ChatAssistant + erreichbarer HTTPS-Zugang | Live-Erreichbarkeit, `binary_sensor.…_online`, Einladung in Hauskonferenzen | **Beste Wahl** zwischen zwei HA-Haushalten |
| **🔑 Raum-Code** | Zugriff auf eine ChatAssistant-Karte im Browser | **Im Raum und bereit**, sobald beide verbunden sind, als **Raum-Freund** speicherbar | Ohne Austausch der Home-Assistant-Adressen |
| **🌐 Partner-Federation** | Eigenes HA + feste URL + gemeinsames Secret | Dauerhafte Kopplung inkl. Cloudflare Access, Tailscale, TURN, Polling | Spezialfälle / Legacy-Kompatibilität |

---

## Freunde (andere Home Assistants)

Im Reiter **Chat** der Karte gibt es den Bereich **Freunde** (z. B. Oma, Familie oder Kumpel mit eigenem Home Assistant). Einmal verbunden, reicht ein Tipp für Sprach- oder Videoanrufe inklusive Chat, Medien und Transkription.

### Freunde im Heimnetz oder über Tailscale

Lies vor dem Teilen den Hinweis am QR-Code. Auf beiden Seiten trägt ein Administrator unter **Konfigurieren → Freunde & Fernzugriff → Freunde im Heimnetz erlauben** die genaue HTTPS-Adresse der Gegenseite ein, etwa `https://peer.example:8123`. Beide Haushalte müssen den Namen auflösen, dem Zertifikat vertrauen und den angegebenen Port erreichen können. Teile die PIN getrennt mit.

Der Kontakt startet offline. Aktuelle Versionen prüfen Hin- und Rückweg per Ping. Ältere Gegenstellen beantworten eventuell nur den ausgehenden Ping. Bei Fehlern zeigen Freundemenü und Chat den Grund. Das Entfernen der Freigabe sperrt weitere private Anfragen, auch die Benachrichtigung beim Löschen. Lösche den Kontakt vor der Freigabe, wenn er auf beiden Seiten verschwinden soll.

### Bildschirmfreigabe

**🧪 Experimentell** · Aktiviere unter [Bildschirmfreigabe](Einstellungen#3-bildschirmfreigabe-screen_share) die Option **Gespräche mit externen Freunden und Gästen** für Videoanrufe mit Freunden.

| Gerät oder App | Bildschirm teilen | Ton mitschicken |
| --- | --- | --- |
| Chrome am PC über HTTPS | Ja | Optional, ab Werk aus |
| Edge, Firefox oder Safari am Desktop über HTTPS | Ja | Nein |
| HA-App für iOS oder Android, Handy-Browser | Nur zuschauen | Nein |
| HA-App am Mac | Ungetestet | Ungetestet |

Ist die Freigabe eingeschaltet, bleibt der Knopf bei fehlender Berechtigung, unsicherer Verbindung oder ungeeignetem Gerät ausgegraut. Tippe darauf, um den Grund und Hinweise zur Abhilfe zu sehen. Bei vollständig ausgeschalteter Freigabe ist der Knopf ausgeblendet.

### Einladen & Verbinden

1. **Freunde → Hinzufügen → „Einladungscode erstellen“:**
   * **Nur für mich:** Nur du siehst diesen Freund auf allen deinen Geräten, und nur deine Geräte klingeln.
   * **Gemeinsame Kontakte:** Für alle Benutzer im Haus sichtbar.
2. Sende den erzeugten Code (`CAF2.…`) an deinen Freund (z. B. über Messenger) oder zeige den **QR-Code** und teile den **12-stelligen Einmal-PIN** getrennt mit (ältere Codes bleiben weiter nutzbar). Der Code gilt **24 Stunden und genau einmal**.
3. Dein Freund wählt in seiner eigenen Karte **Freunde → Hinzufügen → QR-Code scannen** und dann **Kamera starten** oder **Bild auswählen** für ein Foto oder einen Screenshot. Die Karte liest das Bild lokal. Unter **Einladungscode eingeben** kann er auch den Code oder Link einfügen.

Mit externer HA-URL enthält der QR-Code einen Link zur Karte des Einladenden. Dort öffnet sich **Einladung annehmen** mit vorausgefülltem Code. Für die Verbindung zwischen zwei Haushalten den QR-Code in der eigenen Karte scannen, da der Link zum anderen Haushalt führt. Ohne externe HA-URL enthält der QR-Code nur den Code.

Fehlt bei gespeicherten HA-Freunden deine eigene Rückadresse, zeigt Home Assistant unter **Reparaturen** einen Hinweis. Prüfe die externe Adresse unter **Konfigurieren → 🌍 Freunde & Fernzugriff → Eigene Adressen**. Sobald die Adresse gültig ist, verschwindet der Hinweis.

### Einen persönlichen Freund freigeben

Öffne in der Karte **Freunde** und tippe beim gewünschten Kontakt auf **Für alle freigeben**. Das geht nur, wenn du den Kontakt selbst gespeichert hast und Admin bist. Prüfe den Namen vor der Bestätigung. Danach sehen ihn alle im Haus und können neue Nachrichten und Anrufe empfangen. Bei einem Raum-Freund erhalten alle auch den Raum-Code. Die Umstellung lässt sich nicht rückgängig machen.

Die Freigabe gilt sofort und nur in deinem Haushalt. Ihr braucht keine neue Einladung. Die bisherigen Zugriffsrechte für Chats, Anruflisten und Gesprächsprotokolle bleiben bestehen. Die Zeitangaben am gemeinsamen Kontakt beginnen mit der Freigabe. Der Online-Sensor behält seine Entitäts-ID und bleibt wie bisher aktiviert oder deaktiviert.

### Verwaltung & Online-Sensoren

* Über das **`⋮`**-Menü lässt sich ein Freund **umbenennen** oder **entfernen** (löscht die Freundschaft auf beiden Seiten). Bei eigenen persönlichen Kontakten können Admins auch **In gemeinsame Kontakte verschieben** wählen.
* Alle **5 Minuten** prüft Home Assistant die Erreichbarkeit und aktualisiert `binary_sensor.chatassistant_hub_<name>_online` (Attribute: `last_seen`, `last_talked`, `in_call`, `shared`).
* **Datenschutz bei Sensoren:** Da Home-Assistant-Entitäten für alle Haushaltsmitglieder sichtbar sind, starten Online-Sensoren **persönlicher Freunde** deaktiviert – der Besitzer kann sie bei Bedarf unter *Einstellungen → Entitäten* einschalten.
* **Freunde in der Hauskonferenz:** Über `⋯ → 👤+` lädst du bis zu drei Freunde gleichzeitig als Gäste in eine laufende Hauskonferenz ein.

### Großeltern-Netz (Beta)

Ein Hilfe-Knopf oder Rauchmelder in einem Haushalt meldet sich bei einem befreundeten Haushalt.

1. Verbindet beide Haushalte als gemeinsame Freunde.
2. Wähle im sendenden Haushalt unter **Konfigurieren → 🏠 Hausfunk & Karte → 🛟 Großeltern-Netz** den Freund und den Binärsensor für Hilfe-Knopf oder Rauchmelder. Schalte **An diesen Freund senden** ein.
3. Schaltet im empfangenden Haushalt **Von diesem Freund empfangen** ein und wählt die **Handys für kritische Meldungen**.

Kritische Meldungen klingeln auch bei Stummschalter, Fokus und in der Ruhezeit. Auf dem iPhone müssen kritische Mitteilungen erlaubt sein. Echos können den Alarm zusätzlich ansagen. Übertragen wird nur, ob es um Hilfe oder Rauch geht.

> ⚠️ Das Großeltern-Netz ersetzt keinen Notruf und keine zugelassene Alarmanlage. Schlägt die Zustellung fehl, erscheint nur im sendenden Haushalt ein Hinweis. Es gibt keinen zweiten Versuch.

### Entitäten teilen

Du fährst eine Woche weg? Bis zu deiner Rückkehr kann ein Nachbar den Wassermelder oder die Temperatur im Gewächshaus im Blick behalten. **Ab Werk ist nichts freigegeben.** Beide Haushalte brauchen Home Assistant und müssen einander als gemeinsame Freunde speichern. Persönliche Kontakte und Raum-Codes sind ausgeschlossen.

Fehlt die Haushaltsauswahl, [gib deinen persönlichen HA-Freund frei](#einen-persönlichen-freund-freigeben) oder füge einen gemeinsamen HA-Freund hinzu. Jeder Haushalt erledigt das für sich. Die Kontaktfreigabe allein überträgt keine Messwerte.

1. Öffne als Admin **ChatAssistant → Konfigurieren → 🏠 Hausfunk & Karte → 📡 Entitäten teilen**. Wähle den Haushalt. Erscheint ein Update-Hinweis, muss der Freund ChatAssistant aktualisieren.
2. Wähle bis zu 50 Binärsensoren, Zahlensensoren oder die unten genannten Geräte. Prüfe, ob die Anzeigenamen private Informationen enthalten. Textsensoren und von Freunden empfangene Werte sind ausgeschlossen.
3. Wähle bei Bedarf den letzten Tag. Beide Häuser beenden die Freigabe um Mitternacht nach diesem Tag in der Zeitzone des sendenden Hauses, auch nach einem Neustart. Ohne Datum gilt die Freigabe unbefristet. Speichern lädt ChatAssistant neu und beendet laufende Gespräche.

**Alle im anderen Haus sehen die Werte.** Fenster und Bewegung können verraten, ob jemand zu Hause ist. Beim Freund erscheint ein Gerät unter dem dort gespeicherten Namen des Haushalts. Die Entitäten sind sofort aktiv. Zunächst lassen sich nur ihre Zustände lesen. Wer keine Werte empfangen möchte, deaktiviert das Gerät in Home Assistant. Assist, Alexa und Google Assistant haben anfangs keinen Zugriff. Ein Admin kann einzelne Sensoren später freigeben. Ein KI-Assistent könnte dann Namen aus dem anderen Haus mitlesen.

Die vollständige Liste enthält kurze Anzeigenamen, Messwerte oder den Status „nicht verfügbar“, Einheit, Geräte- und Zustandsklasse, eine eigene Kennung je Freund, Sendezeit und Ablaufdatum. Entitäts-IDs, Gerätedaten, Bereiche, weitere Attribute und der Verlauf bleiben zu Hause. Beim Umbenennen einer registrierten Quelle bleibt die ID des Spiegels erhalten. Lösche die Quelle oder leere die Auswahl und speichere, um die Freigabe zu widerrufen. Die Spiegel verschwinden bei der nächsten erfolgreichen Zustellung. Ist der Freund offline, wird der Widerruf erneut gesendet. Beim Entfernen des Freundes und am Ende der Freigabe verschwindet das Gerät. Aufgezeichnete Werte bleiben im anderen Haus. Prüfe Automationen, die entfernte Entitäten verwenden.

Für die Übertragung muss nur das empfangende Haus erreichbar sein. Ausdrücklich erlaubte Heimnetz-Adressen funktionieren ebenfalls. Änderungen an Meldern gehen meist innerhalb einer Sekunde raus, höchstens alle fünf Sekunden. Messwerte werden minutenweise gebündelt. Spätestens alle fünf Minuten kommt eine vollständige Liste. Nach einem Neustart oder 15 Minuten Funkstille sind die Werte bis zur nächsten Liste nicht verfügbar. Damit ständiger Austausch von Sensoren die Registrierung nicht füllt, legt der Empfänger pro Freund und UTC-Tag höchstens 150 neue Entitäten an.

**Das ersetzt keine Alarmanlage.** Bei Verbindungsproblemen können Warnungen ausbleiben. Ein kompromittiertes Haus kann falsche Werte senden. Lass Türen und Alarmanlagen nie allein von diesen Werten abhängen.

### Geteilte Sensoren im Chat ansehen

Im Reiter **Chat** wechselst du neben **Stationen** zwischen **Listenansicht** und **Kachelansicht**. Das gilt auch für die Freunde darunter. Home Assistant merkt sich die Ansicht und die Reihenfolge der Sensoren für dein Konto auf allen Geräten.

* **Liste** – Öffne beim Freund **Mehr → Geteilte Sensoren → Weiter**. Auf dem Handy öffnest du zuerst mit **⋮** die Aktionen und kannst dort auch direkt auf das Messinstrument tippen.
* **Kacheln** – Bis zu drei Werte stehen direkt auf der Kachel. Tippe auf **Alle Sensoren**, um alle Werte und Bedienelemente dieses Freundes zu sehen.
* **Reihenfolge** – Bei mehr als drei Sensoren verschiebst du sie mit den Pfeilknöpfen oder den Pfeiltasten ↑ und ↓. Wähle **Speichern**. Die ersten drei stehen jetzt auf deiner Kachel. Anfangs sind die Sensoren nach Namen sortiert. Neue kommen ans Ende, entfernte fallen weg.

Die Werte aktualisieren sich auch im offenen Fenster. Du siehst nur empfangene Sensoren, die du lesen darfst. Fehlende Messwerte erscheinen als **Nicht verfügbar**. Ohne empfangene Sensoren entfällt der Menüpunkt.

### Einen Freund schalten lassen

1. Wähle unter **Entitäten teilen → Zustände teilen** ein Gerät aus. Wähle es unter **Zusätzlich hier schalten lassen** für genau diesen Haushalt erneut aus. Bleibt das zweite Feld leer, ist nur der Zustand sichtbar. Gib nur Geräte frei, die sich auch bei Abwesenheit gefahrlos bedienen lassen.
2. Registrierte Lichter, Schalter, boolesche Helfer und Ventilatoren lassen sich **ein- und ausschalten**, Abdeckungen je nach Gerät **öffnen, stoppen und schließen**. Türen, Garagen, Tore, Schlösser, Alarmanlagen, Skripte, Szenen, Tasten, erkennbare Gruppen und empfangene Spiegel sind ausgeschlossen. Prüfe, dass jede Auswahl nur ein Gerät bedient. Manche Integrationen kennzeichnen Gruppen nicht. Beide Häuser brauchen die Schaltfunktion und eine Verbindung in beide Richtungen. Ältere Versionen mit Entitätsfreigabe erhalten nur Zustände.
3. Öffne im empfangenden Haus **Geteilte Sensoren** oder nutze eine Kachel. Wer Lese- und Schaltrechte hat, kann das Gerät bedienen. Schalter und Abdeckungen zeigen den zuletzt gemeldeten Zustand. Fehlt die Bestätigung, prüfe das Gerät vor einem neuen Versuch. Auch bei einer Zeitüberschreitung kann es sich bewegt haben.
4. Für HA-Aktionen und Automationen wählt ein Admin im empfangenden Haus unter **Entitäten teilen** den Freund und gibt die empfangenen Geräte dafür einzeln frei. Wechselt der Typ zwischen Schalter und Abdeckung, ist eine neue Freigabe nötig. Für Sprachsteuerung muss er den jeweiligen Schalter oder die Abdeckung zusätzlich in Home Assistant für den Sprachassistenten freigeben.

Bei einem vorübergehenden Ausfall bleibt das Gerät auch nach einem Neustart freigegeben. Du kannst es währenddessen aus der Auswahl entfernen. Befehle sind erst wieder möglich, wenn es einen gültigen Zustand meldet.

**Schaltrecht widerrufen** – Leere die zweite Auswahl und speichere. Das freigebende Haus lehnt neue Befehle sofort ab, auch wenn die Knöpfe drüben noch zu sehen sind. Die nächste zugestellte Liste ersetzt die Bedienelemente durch Binärsensoren. Prüfe danach Dashboards und Automationen. Das Logbuch im freigebenden Haus zeigt Anfragen unter dem dort gespeicherten Freundesnamen. Pro Freund sind höchstens zehn neue Anfragen pro Minute erlaubt. Die Uhren beider Häuser dürfen höchstens 30 Sekunden voneinander abweichen.

### Sicherheit bei Freunden

* Jede Freundschaft erhält beim Einlösen über HTTPS ein **eigenes, zufälliges 256-Bit-Geheimnis** (der Einladungscode enthält nur den Einmal-Schlüssel).
* Fehlerhafte Geheimnisse und ungültige Codes zählen für die Home-Assistant-IP-Sperre.
* Persönliche Freunde liefert der Server ausschließlich an ihren Besitzer aus; gemeinsame Kontakte dürfen nur Administratoren umbenennen oder entfernen.
* Voraussetzung auf beiden Seiten: Zugriff von außen über **Nabu Casa** oder eine eigene **externe HTTPS-URL**.

---

## Raum-Code & Magic Invite

Mit dem Raum-Code verbindet ihr zwei ChatAssistant-Karten, ohne eure Home-Assistant-Adressen auszutauschen. Beide Seiten brauchen Zugriff auf eine Karte. Die Einladung enthält einen Code und die passende Seite. Der öffentliche Broker sowie verwendete STUN- und TURN-Server können Verbindungsdaten wie die öffentliche IP-Adresse sehen. Der Broker sieht außerdem Raum-Code, Namen und die Home-Assistant-Adresse, über die du die Karte geöffnet hast. Auch dein Gegenüber kann deine IP-Adresse erfahren.

1. Öffne **⚙️ Einstellungen → Freunde & Remote → Raum-Code**.
2. Vereinbare ein Codewort (z. B. `kumpel-chat-2026`) oder erzeuge per **Neu** einen Zufallscode (`ca-…`).
3. Wähle **Seite 1** bzw. **Seite 2** und sende per **Einladung kopieren** den Text an deinen Partner. *(Haben beide dieselbe Seite, reicht ein Tipp auf **Tauschen**.)*
4. Sobald beide verbunden sind, steht beim Partner im Reiter **Chat** **Im Raum und bereit**. Die Verbindung wird über `0.peerjs.com` vermittelt. Bild und Ton bleiben per DTLS-SRTP verschlüsselt, auch wenn ein TURN-Relay vermittelt.

### Raum-Freunde speichern

Steht ein aktiver Raum-Partner im Reiter **Chat**, speichert ein Klick auf **`☆`** den Raum als **Raum-Freund** (privat oder gemeinsam) im geschützten Home-Assistant-Speicher (`.storage/chatassistant.friends`). Auf jedem deiner Geräte genügt danach ein Tipp auf **Verbinden**, um sofort wieder in diesen Raum zu wechseln.

---

## Multi-Provider Federation & TURN-Relay (optional)

Für fortgeschrittene Setups oder ältere Kopplungen steht unter *Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → 🌍 Freunde & Fernzugriff* die direkte Instanz-Federation (`/api/chatassistant/remote_signal`) bereit:

* **Provider:** `Nabu Casa`, `Cloudflare Tunnel` (mit optionalem Access Service Token `CF-Access-Client-Id` / `CF-Access-Client-Secret`), `Tailscale` oder `Eigene URL`.
* **Asymmetrische Signalisierung (Polling-Modus):** Wenn eine Seite hinter striktem CGNAT ohne eingehende URL sitzt, pollt sie aktiv die Gegenseite (`POLL_QUEUE_MAX = 100`, `POLL_QUEUE_TTL = 30s`).
* **TURN-Relay-Fallback:** Für Netze mit symmetrischem NAT/Firewall kann ein eigener `coturn`-Server hinterlegt werden:
  * **Empfohlen:** `turn_secret` (entspricht `use-auth-secret` + `static-auth-secret` in `coturn`) erzeugt automatisch zeitlich begrenzte Zugangsdaten mit **12 Stunden** Gültigkeit (`TURN_CREDENTIAL_TTL`).
  * **Alternativ:** Statische Kombination aus `turn_server`, `turn_username` und `turn_password`.

---

## Tailscale-Zugang in 5 Schritten

Ohne eigene Domain und ohne Router-Portfreigabe verbindet Tailscale zwei Home-Assistant-Instanzen oder ein Smartphone mit ChatAssistant:

1. **Tailscale auf Home Assistant installieren:** Offizielles Home-Assistant-Add-on **Tailscale** unter *Einstellungen → Apps → App-Store* installieren und starten (Details zur Ersteinrichtung siehe [Installation & Einrichtung](Installation-und-Einrichtung)).
2. **Mit Konto anmelden & Tailnet aktivieren:** In der Add-on-Web-UI anmelden und in den Tailscale-Einstellungen **MagicDNS** sowie **HTTPS-Zertifikate** aktivieren.
3. **Endpunkt freigeben (Serve / Funnel oder geteiltes Tailnet):**
   * *Im selben Tailnet oder per Node-Sharing:* Die `https://<node>.<tailnet>.ts.net`-Adresse (Proxy auf `localhost:8123`) reicht direkt für Ende-zu-Ende-verschlüsselten Zugriff ohne öffentliches Internet.
   * *Für Freunde außerhalb deines Tailnets:* **Tailscale Funnel** für diesen Host freigeben – dann ist dein Home Assistant unter `https://<node>.<tailnet>.ts.net` auch per Freundes-Einladung (`CAF2.…`) erreichbar.
4. **Adresse in ChatAssistant prüfen:** Als Administrator in der Karte auf *Einstellungen → Deine Adressen* prüfen – die erkannte Tailscale-URL erscheint dort automatisch und kann mit einem Tipp kopiert werden (alternativ unter *Konfigurieren → 🌍 Freunde & Fernzugriff → Eigene Adressen* bei *Weitere eigene Adressen* eintragen).
5. **Freund per `CAF2.`-Code + PIN verbinden:** Unter *Freunde → Hinzufügen → Einladungscode erstellen* einen neuen verschlüsselten `CAF2.`-Code erzeugen und Code sowie 12-stelligen Einmal-PIN auf zwei getrennten Wegen weitergeben. ChatAssistant speichert die Adresse verschlüsselt und maskiert sie in allen Logs als `[tailscale#…]`.

---

## Verbindungsprobleme beheben

Wenn das Koppeln scheitert, prüfe, ob ihr das andere Home Assistant per HTTPS erreicht. Wenn der Ruf ankommt, aber Bild oder Ton fehlen, prüfe TURN und teste im WLAN und im Mobilfunk. Bleibt ein Raum offline, prüfe den Code und ob beide Karten unterschiedliche Seiten verwenden. Siehe [Fehlerbehebung](Fehlerbehebung-und-FAQ) und [Diagnose-Download](Datenschutz-und-DSGVO#diagnose-herunterladen).
