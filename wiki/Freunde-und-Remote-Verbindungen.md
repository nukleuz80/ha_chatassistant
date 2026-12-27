🏠 [Start](Home) · 🇬🇧 [English version](Friends-and-Remote-Connections)

Alle Möglichkeiten, über das eigene Heimnetz hinaus zu telefonieren: **Freunde** (andere Home Assistants), **Raum-Code** (ohne eigenes HA) und **Multi-Provider Federation**.

## Überblick: Welcher Weg passt zu wem?

| Verfahren | Voraussetzung Gegenseite | Erreichbarkeit / Status | Empfehlung |
| :--- | :--- | :--- | :--- |
| **🤝 Freunde** | Eigenes Home Assistant + ChatAssistant + externer HTTPS-Zugang | Live-Erreichbarkeit, `binary_sensor.…_online`, Einladung in Hauskonferenzen | **Beste Wahl** zwischen zwei HA-Haushalten |
| **🔑 Raum-Code** | Zugriff auf eine ChatAssistant-Karte im Browser | **Im Raum und bereit**, sobald beide verbunden sind, als **Raum-Freund** speicherbar | Ohne Austausch der Home-Assistant-Adressen |
| **🌐 Partner-Federation** | Eigenes HA + feste URL + gemeinsames Secret | Dauerhafte Kopplung inkl. Cloudflare Access, Tailscale, TURN, Polling | Spezialfälle / Legacy-Kompatibilität |

---

## Freunde (andere Home Assistants)

Im Reiter **Chat** der Karte gibt es den Bereich **Freunde** (z. B. Oma, Familie oder Kumpel mit eigenem Home Assistant). Einmal verbunden, reicht ein Tipp für Sprach- oder Videoanrufe inklusive Chat, Medien und Transkription.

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

### Verwaltung & Online-Sensoren

* Über das **`⋮`**-Menü lässt sich ein Freund **umbenennen**, in die gemeinsamen Kontakte verschieben oder **entfernen** (löscht die Freundschaft auf beiden Seiten).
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

### Sensoren mit einem befreundeten Haus teilen

Ein Haus zeigt einem befreundeten Haus einzelne Sensoren, nur zum Ansehen. Das hilft, bei den Großeltern nach dem Rechten zu sehen, oder dem Nachbarn als Urlaubsvertretung.

1. Verbindet beide Haushalte als gemeinsame Freunde.
2. Wähle unter **Konfigurieren → 🏠 Hausfunk & Karte → 🏡 Sensoren mit befreundetem Haus teilen** den Freund und die Sensoren aus.
3. Lege bei Bedarf mit **Freigeben bis** den letzten Tag fest und speichere.

Im anderen Haus erscheint ein Gerät mit dem Namen, unter dem der Freund dort gespeichert ist. Die Sensoren lassen sich dort in Dashboards und Automationen nutzen. Zum Beenden die Auswahl leeren und speichern, dann verschwinden sie wieder.

* **Möglich sind** Melder (an/aus) und Sensoren mit einem Zahlenwert, höchstens 50 je Freund. Texte, Bilder und Standorte werden nie übertragen, Sensoren eines Freundes nicht weitergereicht.
* **Tempo:** Melder kommen nach wenigen Sekunden an, Messwerte höchstens einmal pro Minute. Ein Melder, der nur wenige Sekunden an ist, kann dabei verloren gehen.
* **Erreichbarkeit:** Das empfangende Haus muss von außen erreichbar sein. Kommt 15 Minuten lang nichts an, sind die Sensoren dort nicht verfügbar.
* **Sprachassistent:** Geteilte Sensoren sind im anderen Haus zunächst nicht für Assist, Alexa und Google freigegeben. Ein Admin kann sie dort einzeln freigeben.
* **Sichtbarkeit:** Alle Benutzer im anderen Haus können die Sensoren mit ihrem Anzeigenamen sehen. Frische Werte zeigen auch, dass dein Haus online ist, selbst wenn du für den Freund unsichtbar bist. Auch Fenster und Bewegung verraten, ob jemand zu Hause ist. Bereits aufgezeichnete Werte bleiben dort im Verlauf.
* **Nichts empfangen:** Deaktiviere das Gerät des Freundes unter *Einstellungen → Geräte*.

Steht im Formular bei **Stand**, dass das andere Haus ein Update braucht, muss dort zuerst ChatAssistant aktualisiert werden.

> ⚠️ Das ist kein Alarmsystem. Fällt dort Strom oder Internet aus, zeigt sich das erst nach bis zu 15 Minuten. Mach Türen, Heizung oder Alarme nie allein von den Werten eines anderen Hauses abhängig.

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
