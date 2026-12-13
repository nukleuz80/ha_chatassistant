🏠 [Start](Home) · 🇬🇧 [English version](Troubleshooting-and-FAQ)

Lösungen für häufige Fragen zu WebRTC, HTTPS, Freunden, Festnetz, Messengern, Transkription und Caching.

## Warum bietet der Marketplace eine ältere Version an?

Standardmäßig lädt der Marketplace die neueste stabile Version. Für einen Vorabstand öffne dort ChatAssistant und wähle **⋮ → Neu herunterladen → Beta-Versionen anzeigen**. Wähle die Version und starte Home Assistant neu. Bei manueller Installation öffne das gewünschte Release und verwende dessen `chatassistant.zip`. [GitHub-Releases](https://github.com/nukleuz80/ha_chatassistant/releases)

## Kamera oder Mikrofon wird nicht erkannt / blockiert

* **Ursache:** Moderne Browser blockieren Kamera- und Mikrofonzugriffe auf unverschlüsselten `http://`-Seiten.
* **Lösung:** Rufe Home Assistant über **HTTPS** (z. B. Nabu Casa, Reverse Proxy, Tailscale Serve/Funnel) oder `http://localhost` auf. Ohne HTTPS schaltet ChatAssistant automatisch in den Zuhören-Modus (`recvonly`).
* Prüfe unter **⚙️ Einstellungen → Anrufe & Ton → Mikrofon & Ton**, ob das gewünschte Gerät gewählt ist und der 4-Sekunden-Test funktioniert.

## Muss ich Ports im Router öffnen?

Lokale Anrufe brauchen keine Änderung am Router. Raum-Codes nutzen einen öffentlichen Broker. Für Freunde braucht ihr einen erreichbaren HTTPS-Weg zwischen den Haushalten, zum Beispiel Home Assistant Cloud oder einen passenden Tunnel. Die internen Ports der Telefon-App bleiben im lokalen Netz.

## Keine Bild-/Tonverbindung bei Freunden oder über Mobilfunk (CGNAT / Firewall)

* Wenn zwei Netze hinter striktem symmetrischem NAT liegen, blockieren Firewalls direkte UDP-Pakete.
* **Abhilfe:** Hinterlege unter *Konfigurieren → 🌐 Fernverbindung & Raum-Code → TURN-Server & schwierige Netze* einen eigenen `coturn` **TURN-Server** (empfohlen mit `turn_secret` / `use-auth-secret`) und aktiviere bei einseitigem CGNAT **Asymmetrische Signalisierung**.

## Festnetz: Reiter „Telefon“ zeigt „Verbindet …“ oder Telefonbuch lädt nicht

* **App läuft nicht / falsches Geheimnis:** Prüfe `binary_sensor.chatassistant_hub_festnetz_verbunden` und dessen Attribute (`app_connected`, `registered`, `error`). Das `secret` in den Add-on-Optionen muss exakt mit dem in *ChatAssistant → Konfigurieren → ☎️ Festnetz* übereinstimmen (mind. 16 Zeichen).
* **Telefonbuch-Fehler (`phonebook_error`):**
  * In der FRITZ!Box muss **TR-064** aktiv sein (*Heimnetz → Netzwerk → Netzwerkeinstellungen → Zugriff für Anwendungen zulassen*).
  * Der FRITZ!Box-Benutzer benötigt mindestens das Recht *Sprachnachrichten, Faxnachrichten, FRITZ!App Fon und Anrufliste* (oder *FRITZ!Box Einstellungen*).
* **Unterwegs:** Wenn das Telefon registriert ist, aber der Ton fehlt, prüfe die TURN-/ICE-Einstellungen und teste im Heim-WLAN, um das Verbindungsproblem einzugrenzen.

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

* Oben im Kartenkopf steht direkt die aktuell geladene Version. Falls dort eine ältere Version steht: Browser-Cache leeren bzw. die Companion-App neu laden.
* Bei sehr alten Setups (≤ v2.8.0) bitte die veraltete manuelle Ressource `/local/chatassistant/chatassistant-card.js` entfernen.

## Was gehört in einen Fehlerbericht?

Nenne die ChatAssistant-Version aus dem Kartenkopf, Browser oder Companion-App und die Schritte, mit denen sich der Fehler wiederholen lässt. Wenn er weiterhin auftritt, nutze den [Diagnose-Download](Datenschutz-und-DSGVO#diagnose-herunterladen).
