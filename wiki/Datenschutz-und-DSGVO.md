🏠 [Start](Home) · 🇬🇧 [English version](Privacy-and-GDPR)

Alle Details zur **DSGVO-Datenschutzrichtlinie**, zur technischen **URL-Verschleierung** (Nabu Casa, Cloudflare Tunnel, Tailscale) sowie zu Speicherorten, Löschfristen und Betroffenenrechten.

> [!NOTE]
> Die vollständige rechtsverbindlich gegliederte Fassung liegt zusätzlich direkt im Repository unter [PRIVACY_de.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY_de.md).

## Grundsätze (Privacy by Design & Default)

* **Selbst gehostet:** Alle Daten verbleiben in deiner Home-Assistant-Instanz; es existiert keinerlei Entwickler-Telemetrie.
* **WebRTC Ende-zu-Ende (DTLS-SRTP):** Audio- und Videoströme fließen direkt zwischen den Endgeräten.
* **URL-Verschleierung & verschlüsselte Ablage:**
  * Nabu-Casa- (`*.ui.nabu.casa`), Cloudflare- und Tailscale-URLs (`*.ts.net` / `100.64.0.0/10`) werden niemals in Logs, Exceptions, Sensoren (`sensor.*`), Recorder-Datenbanken oder Dashboard-Listen im Klartext ausgegeben.
  * Gespeicherte Freundes-URLs liegen verschlüsselt (`enc:v1:…`) im privaten Speicher `.storage/chatassistant.friends`.
  * `sender_nabu_url` wird nicht bei Freundes- oder Routine-Signalen mitgeschickt; „Deine Adressen“ (`chatassistant/my_addresses`) ist auf Administratoren beschränkt.
* **Endpunkt-Schutz:** `/api/chatassistant/remote_signal` nutzt Per-IP Rate-Limiting (HTTP `429`), Home Assistants IP-Ban-Zähler (`process_wrong_login`) und einheitliche Fehlerantworten ohne Konfigurations-Lecks.

## Externe Dienste & Speicherorte

Siehe die vollständige Aufstellung in [PRIVACY_de.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY_de.md) sowie [Entitäten & Speicher](Entitäten-und-Speicher) und [Freunde & Remote-Verbindungen](Freunde-und-Remote-Verbindungen).
