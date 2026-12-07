🏠 [Start](Home) · 🇬🇧 [English version](Troubleshooting-and-FAQ)

Lösungen für häufige Fragen zu WebRTC, HTTPS, Freunden, Festnetz, Messengern, Transkription und Caching.

## Kamera oder Mikrofon wird nicht erkannt / blockiert

* **Ursache:** Moderne Browser blockieren Kamera- und Mikrofonzugriffe auf unverschlüsselten `http://`-Seiten.
* **Lösung:** Rufe Home Assistant über **HTTPS** (z. B. Nabu Casa, Reverse Proxy, Tailscale Serve/Funnel) oder `http://localhost` auf. Ohne HTTPS schaltet ChatAssistant automatisch in den Zuhören-Modus (`recvonly`).
* Prüfe unter **⚙️ Einstellungen → Mikrofon & Ton**, ob das gewünschte Gerät gewählt ist und der 4-Sekunden-Test funktioniert.

## Muss ich Ports im Router öffnen?

* **Nein, niemals!**
  * Lokale Gespräche signalisieren intern über das Home-Assistant-WebSocket.
  * Der anonyme **Raum-Code** nutzt den Broker `0.peerjs.com` und STUN.
  * **Freunde** nutzen HTTPS zwischen euren beiden externen HA-URLs.
  * **Festnetz** läuft über `addon/telefon` und Home Assistant per WebSocket (`/api/chatassistant/phone/ws`).

## Keine Bild-/Tonverbindung bei Freunden oder über Mobilfunk (CGNAT / Firewall)

* Wenn zwei Netze hinter striktem symmetrischem NAT liegen, blockieren Firewalls direkte UDP-Pakete.
* **Abhilfe:** Hinterlege unter *Konfigurieren → 🌐 Fernverbindung & Raum-Code → TURN-Server & schwierige Netze* einen eigenen `coturn` **TURN-Server** (empfohlen mit `turn_secret` / `use-auth-secret`) und aktiviere bei einseitigem CGNAT **Asymmetrische Signalisierung**.

## Festnetz: Reiter „Telefon“ zeigt „Verbindet …“ oder Telefonbuch lädt nicht

* **App läuft nicht / falsches Geheimnis:** Prüfe `binary_sensor.chatassistant_hub_festnetz_verbunden` und dessen Attribute (`app_connected`, `registered`, `error`). Das `secret` in den Add-on-Optionen muss exakt mit dem in *ChatAssistant → Konfigurieren → ☎️ Festnetz* übereinstimmen (mind. 16 Zeichen).
* **Telefonbuch-Fehler (`phonebook_error`):**
  * In der FRITZ!Box muss **TR-064** aktiv sein (*Heimnetz → Netzwerk → Netzwerkeinstellungen → Zugriff für Anwendungen zulassen*).
  * Der FRITZ!Box-Benutzer benötigt mindestens das Recht *Sprachnachrichten, Faxnachrichten, FRITZ!App Fon und Anrufliste* (oder *FRITZ!Box Einstellungen*).
* **Unterwegs (außerhalb des Heimnetzes):** Die SIP-Registrierung steht, aber Audio benötigt im Mobilfunk noch ein TURN-Relay (als nächste Ausbaustufe geplant).

## Live-Untertitel erscheinen nicht oder Firefox streikt

* **Firefox:** Unterstützt die Browser Web Speech API (`browser`) nicht. Richte in Home Assistant eine STT-Integration ein (z. B. Whisper oder Home Assistant Cloud) und stelle den Modus auf `auto` oder `ha`.
* **Zustimmung:** Seit v2.11.48 wird im Gespräch erst transkribiert, wenn die jeweilige Seite dem **Mitschreiben (`CC`)** zugestimmt hat.

## Discord: Nachrichten kommen leer an

* Im Discord Developer Portal muss unter **Bot → Privileged Gateway Intents** der **Message Content Intent** aktiviert sein.

## Telegram-Türklingel: Foto fehlt oder Türöffner (`/ca_door`) reagiert nicht

* **Foto fehlt:** Ergänze in `configuration.yaml`:
  ```yaml
  homeassistant:
    allowlist_external_dirs:
      - /config/chatassistant
  ```
* **`/ca_door` reagiert nicht:** Aus Sicherheitsgründen wird `chatassistant_door_unlock_requested` nur ausgelöst, wenn in den Optionen eine `telegram_chat_id` eingetragen ist.

## Android-Push zeigt nur drei Antwort-Knöpfe

* Das ist eine Systemgrenze von Android (erste Schnellantwort, *Antworten …* für eigenen Text und *Ablehnen*). Auf dem **iPhone** erscheinen durch langes Drücken auf die Mitteilung bis zu 6 Schnellantworten.

## Alte Karten-Version nach einem Update im Browser

* Oben im Kartenkopf steht direkt die aktuell geladene Version (z. B. `v2.34.0`). Falls dort eine ältere Version steht: Browser-Cache leeren bzw. die Companion-App neu laden.
* Bei sehr alten Setups (≤ v2.8.0) bitte die veraltete manuelle Ressource `/local/chatassistant/chatassistant-card.js` entfernen.
