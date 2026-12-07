🏠 [Start](Home) · 🇬🇧 [English version](Friends-and-Remote-Connections)

Alle Möglichkeiten, über das eigene Heimnetz hinaus zu telefonieren: **Freunde** (andere Home Assistants), anonymer **Raum-Code** (ohne eigenes HA) und **Multi-Provider Federation**.

## Überblick: Welcher Weg passt zu wem?

| Verfahren | Voraussetzung Gegenseite | Erreichbarkeit / Status | Empfehlung |
| :--- | :--- | :--- | :--- |
| **🤝 Freunde** *(v2.14.0+)* | Eigenes Home Assistant + ChatAssistant + externer HTTPS-Zugang | Live-Erreichbarkeit, `binary_sensor.…_online`, Einladung in Hauskonferenzen | **Beste Wahl** zwischen zwei HA-Haushalten |
| **🔑 Anonymer Raum-Code** *(v1.3.0+)* | Nur Browser / ChatAssistant-Karte (kein eigenes HA zwingend, keine URL nötig) | `🟢 Raum Online` bei offenem Raum, als **Raum-Freund** speicherbar | **Beste Wahl** ohne URL-Austausch oder ohne zweites HA |
| **🌐 Partner-Federation** *(v1.1 / v2.1)* | Eigenes HA + feste URL + gemeinsames Secret | Dauerhafte Kopplung inkl. Cloudflare Access, Tailscale, TURN, Polling | Spezialfälle / Legacy-Kompatibilität |

---

## Freunde (andere Home Assistants)

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/ha_start_friends.png" alt="ChatAssistant Startansicht mit Hauskonferenz, Stationen und Freunden" width="760">
</div>

Auf der Startseite der Karte gibt es den Bereich **Freunde** (z. B. Oma, Familie oder Kumpel mit eigenem Home Assistant). Einmal verbunden, reicht ein Tipp für Sprach- oder Videoanrufe inklusive Chat, Medien und Transkription.

### Einladen & Verbinden

1. **Freunde → Hinzufügen → „Einladungscode erstellen“:**
   * **Nur für mich:** Nur du siehst diesen Freund auf allen deinen Geräten, und nur deine Geräte klingeln.
   * **Gemeinsame Kontakte:** Für alle Benutzer im Haus sichtbar.
2. Sende den erzeugten Code (`CAF2.…`) an deinen Freund (z. B. über Messenger) oder zeige den **QR-Code** (seit v2.16.0) und teile den **6-stelligen Einmal-PIN** getrennt mit (ältere `CAF1.`-Codes bleiben weiter nutzbar). Der Code gilt **24 Stunden und genau einmal**.
3. Dein Freund wählt bei sich **Freunde → Hinzufügen → „Einladungscode eingeben“** (auf Android mit Chrome direkt per **QR-Code scannen**, auf iOS über die Kamera-App als kopierbaren Text).

### Verwaltung & Online-Sensoren

* Über das **`⋮`**-Menü lässt sich ein Freund **umbenennen**, in die gemeinsamen Kontakte verschieben oder **entfernen** (löscht die Freundschaft auf beiden Seiten).
* Alle **5 Minuten** prüft Home Assistant die Erreichbarkeit und aktualisiert `binary_sensor.chatassistant_hub_<name>_online` (Attribute: `last_seen`, `last_talked`, `in_call`, `shared`).
* **Datenschutz bei Sensoren:** Da Home-Assistant-Entitäten für alle Haushaltsmitglieder sichtbar sind, starten Online-Sensoren **persönlicher Freunde** deaktiviert – der Besitzer kann sie bei Bedarf unter *Einstellungen → Entitäten* einschalten.
* **Freunde in der Hauskonferenz:** Über `⋯ → 👤+` lädst du bis zu drei Freunde gleichzeitig als Gäste in eine laufende Hauskonferenz ein (seit v2.17.0).

### Sicherheit bei Freunden

* Jede Freundschaft erhält beim Einlösen über HTTPS ein **eigenes, zufälliges 256-Bit-Geheimnis** (der Einladungscode enthält nur den Einmal-Schlüssel).
* Fehlerhafte Geheimnisse und ungültige Codes zählen für die Home-Assistant-IP-Sperre.
* Persönliche Freunde liefert der Server ausschließlich an ihren Besitzer aus; gemeinsame Kontakte dürfen nur Administratoren umbenennen oder entfernen.
* Voraussetzung auf beiden Seiten: Zugriff von außen über **Nabu Casa** oder eine eigene **externe HTTPS-URL**.

---

## Anonymer Raum-Code & Magic Invite

Der Raum-Code verbindet zwei Stationen global Peer-to-Peer, **ohne** persönliche Home-Assistant-URLs, IP-Adressen oder DynDNS-Namen preiszugeben und **ohne** Portweiterleitungen im Router.

1. Öffne **⚙️ Einstellungen → Raum-Code** (oder tippe auf der Startseite auf **„Raum-Code beitreten oder erstellen“**).
2. Vereinbare ein Codewort (z. B. `kumpel-chat-2026`) oder erzeuge per **`🎲 Neu`** einen Zufallscode (`ca-…`).
3. Wähle **Seite 1** bzw. **Seite 2** und sende per **`📋 Einladung kopieren`** den Text an deinen Partner. *(Haben beide dieselbe Seite, reicht ein Tipp auf **`🔄 Tauschen`**.)*
4. Sobald beide verbunden sind, leuchtet das Badge **`🟢 Raum Online`**. Das Signaling läuft anonym über `0.peerjs.com`, Medien fließen direkt DTLS-SRTP-verschlüsselt.

### Raum-Freunde speichern (seit v2.15.0)

Steht ein aktiver Raum-Partner auf der Startseite, speichert ein Klick auf **`☆`** den Raum als **Raum-Freund** (privat oder gemeinsam) im geschützten Home-Assistant-Speicher (`.storage/chatassistant.friends`). Auf jedem deiner Geräte genügt danach ein Tipp auf **`🔗 Verbinden`**, um sofort wieder in diesen Raum zu wechseln.

---

## Multi-Provider Federation & TURN-Relay (optional)

Für fortgeschrittene Setups oder ältere v1.1-Kopplungen steht unter *Einstellungen → Geräte & Dienste → ChatAssistant → Konfigurieren → 🌐 Fernverbindung & Raum-Code (für Fortgeschrittene)* die direkte Instanz-Federation (`/api/chatassistant/remote_signal`) bereit:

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
   * *Im selben Tailnet oder per Node-Sharing:* Die `https://<node>.<tailnet>.ts.net`-Adresse (Proxy auf `127.0.0.1:8123`) reicht direkt für Ende-zu-Ende-verschlüsselten Zugriff ohne öffentliches Internet.
   * *Für Freunde außerhalb deines Tailnets:* **Tailscale Funnel** für diesen Host freigeben – dann ist dein Home Assistant unter `https://<node>.<tailnet>.ts.net` auch per Freundes-Einladung (`CAF2.…`) erreichbar.
4. **Adresse in ChatAssistant prüfen:** Als Administrator in der Karte auf *Einstellungen → Deine Adressen* prüfen – die erkannte Tailscale-URL erscheint dort automatisch und kann mit einem Tipp kopiert werden (alternativ unter *Konfigurieren → 🌐 Fernverbindung & Raum-Code → Eigene Adressen* bei *Weitere eigene Adressen* eintragen).
5. **Freund per `CAF2.`-Code + PIN verbinden:** Unter *Freunde → Einladen* einen neuen verschlüsselten `CAF2.`-Code erzeugen und Code sowie 6-stelligen Einmal-PIN auf zwei getrennten Wegen weitergeben. ChatAssistant speichert die Adresse verschlüsselt und maskiert sie in allen Logs als `[tailscale#…]`.

---

## Anonymisierte Diagnose für Fehlerberichte (seit v2.35.4)

Für Support-Anfragen oder GitHub-Issues können Administratoren im Reiter *Einstellungen → 🛡️ Datenschutz & Transparenz* auf **Diagnose-Paket (anonymisiert) herunterladen** klicken (`chatassistant/privacy/diagnostics`). Das JSON-Dokument enthält Versionen, WebRTC-/STUN-/TURN-Modi, Präsenz- und Aufbewahrungseinstellungen sowie anonyme Zähler – **ohne** Klartext-URLs, Hostnamen, Tokens, Namen oder Gesprächsinhalte.
