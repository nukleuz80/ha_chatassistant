🏠 [Start](Home) · 🇩🇪 [Deutsche Version](Datenschutz-und-DSGVO)

Full overview of ChatAssistant's **GDPR Privacy Policy**, technical **URL obfuscation** (Nabu Casa, Cloudflare Tunnel, Tailscale), storage locations, retention, and data subject rights.

> [!NOTE]
> The complete GDPR policy document is also stored in the repository root at [PRIVACY.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY.md).

## Core Principles (Privacy by Design & Default)

* **Self-Hosted:** All data remains on your Home Assistant instance; zero developer telemetry.
* **WebRTC End-to-End (DTLS-SRTP):** Audio and video streams flow directly peer-to-peer between devices.
* **URL Obfuscation & Encrypted Storage:**
  * Nabu Casa (`*.ui.nabu.casa`), Cloudflare, and Tailscale (`*.ts.net` / `100.64.0.0/10`) URLs are never written in cleartext to logs, exceptions, Home Assistant sensors (`sensor.*`), the Recorder database, or card station/friend lists.
  * Saved friend URLs are encrypted at rest (`enc:v1:…`) in `.storage/chatassistant.friends`.
  * `sender_nabu_url` is omitted from friend and routine signals; *"Your addresses"* (`chatassistant/my_addresses`) is restricted to administrators.
* **Endpoint Hardening:** `/api/chatassistant/remote_signal` enforces per-IP rate limiting (HTTP `429`), integrates `process_wrong_login`, and hides internal configuration state in error responses.

## External Services & Storage

See [PRIVACY.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY.md), [Entities & Storage](Entities-and-Storage), and [Friends & Remote Connections](Friends-and-Remote-Connections).
