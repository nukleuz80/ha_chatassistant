🏠 [Start](Home) · 🇬🇧 [English version](Privacy-and-GDPR)

Alle Details zur **DSGVO-Datenschutzrichtlinie**, zur technischen **URL-Verschleierung** (Nabu Casa, Cloudflare Tunnel, Tailscale) sowie zu Speicherorten, Löschfristen und Betroffenenrechten.

> [!NOTE]
> Die vollständige rechtsverbindlich gegliederte Fassung liegt zusätzlich direkt im Repository unter [PRIVACY_de.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY_de.md).

## 🌍 Was verlässt das Haus?

ChatAssistant läuft lokal in deinem Home Assistant. Bild und Ton zwischen deinen Geräten bleiben im Heimnetz. Nach außen geht nur etwas, wenn du eine der folgenden Funktionen einschaltest. In den Optionen steht bei jeder davon ein Satz **🌍 Verlässt das Haus**.

| Funktion | Was das Haus verlässt | Ab Werk |
|---|---|---|
| Anrufe übers Internet (STUN) | Deine öffentliche IP-Adresse an Cloudflare (bei „Alle“ auch an Google) | an, abschaltbar unter Datenschutz |
| KI-Zusammenfassung | Die Mitschrift an deinen KI-Assistenten, wenn er ein Cloud-Dienst ist | aus |
| Untertitel „Automatisch“ / „Browser“ | Mikrofon-Audio an Google oder Microsoft (Spracherkennung von Chrome bzw. Edge) | aus („Nur Home Assistant“) |
| Spracherkennung / Vorlesen über Home Assistant Cloud | Audio bzw. Text an Nabu Casa (Whisper und Piper bleiben lokal) | je nach deiner Assist-Einrichtung |
| Push aufs Handy | Anrufer- und Gerätename über den Push-Dienst von Apple bzw. Google | aus |
| Ansagen und Vorlesen auf Echo | Ansagetext mit Namen an Amazon | aus |
| Messenger-Module | Deine Nachrichten an den jeweiligen Dienst (wie in der App) | aus |
| Lesebestätigungen | Dass du einen Chat geöffnet hast | aus |
| Raum-Code | Raum-Code und Verbindungsdaten an 0.peerjs.com | nur bei Nutzung |
| Freunde | Anrufe und Chat an das Home Assistant deines Freundes, Ende-zu-Ende verschlüsselt | nur bei Nutzung |

Namen in Push und Ansagen lassen sich unter *Datenschutz → anonymisieren* weglassen.

## Grundsätze (Privacy by Design & Default)

* **Selbst gehostet:** Alle Daten verbleiben in deiner Home-Assistant-Instanz; es gibt keine Entwickler-Telemetrie.
* **WebRTC Ende-zu-Ende (DTLS-SRTP):** Audio- und Videoströme fließen direkt zwischen den Endgeräten.
* **URL-Verschleierung & verschlüsselte Ablage:**
  * Nabu-Casa- (`*.ui.nabu.casa`), Cloudflare- und Tailscale-URLs (`*.ts.net` / `100.64.0.0/10`) werden niemals in Logs, Exceptions, Sensoren (`sensor.*`), Recorder-Datenbanken oder Dashboard-Listen im Klartext ausgegeben.
  * Gespeicherte Freundes-URLs liegen verschlüsselt (`enc:v1:…`) im privaten Speicher `.storage/chatassistant.friends`.
  * `sender_nabu_url` wird nicht bei Freundes- oder Routine-Signalen mitgeschickt; „Deine Adressen“ (`chatassistant/my_addresses`) ist auf Administratoren beschränkt.
* **Endpunkt-Schutz:** `/api/chatassistant/remote_signal` nutzt Per-IP Rate-Limiting (HTTP `429`), Home Assistants IP-Ban-Zähler (`process_wrong_login`) und einheitliche Fehlerantworten ohne Konfigurations-Lecks.

## Externe Dienste & Speicherorte

Siehe die vollständige Aufstellung in [PRIVACY_de.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY_de.md) sowie [Entitäten & Speicher](Entitäten-und-Speicher) und [Freunde & Remote-Verbindungen](Freunde-und-Remote-Verbindungen).
