🏠 [Start](Home) · 🇩🇪 [Deutsche Version](Datenschutz-und-DSGVO)

Full overview of ChatAssistant's **GDPR Privacy Policy**, technical **URL obfuscation** (Nabu Casa, Cloudflare Tunnel, Tailscale), storage locations, retention, and data subject rights.

> [!NOTE]
> The complete GDPR policy document is also stored in the repository root at [PRIVACY.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY.md).

## 🌍 What leaves your home?

ChatAssistant runs locally in your Home Assistant. Audio and video between your devices stay in your home network. Something only goes out when you turn on one of the following features. In the options each of them carries a sentence **🌍 Leaves your home**.

| Feature | What leaves your home | Default |
|---|---|---|
| Calls over the internet (STUN) | Your public IP address to Cloudflare (with “All” also to Google) | on, can be turned off under Privacy |
| AI summary | The transcript to your AI assistant, if it is a cloud service | off |
| Subtitles “Automatic” / “Browser” | Microphone audio to Google or Microsoft (speech recognition of Chrome or Edge) | off (“Home Assistant only”) |
| Speech-to-text / read aloud via Home Assistant Cloud | Audio or text to Nabu Casa (Whisper and Piper stay local) | depends on your Assist setup |
| Push to phone | Caller and device name through Apple's or Google's push service | off |
| Announcements and read aloud on Echo | Announcement text with names to Amazon | off |
| Messenger modules | Your messages to the respective service (as in the app) | off |
| Read receipts | That you opened a chat | off |
| Room code | Room code and connection details to 0.peerjs.com | only when used |
| Friends | Calls and chat to your friend's Home Assistant, end-to-end encrypted | only when used |

Names in push and announcements can be left out under *Privacy → anonymize*.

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
