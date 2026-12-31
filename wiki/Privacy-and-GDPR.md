🏠 [Start](Home) · 🇩🇪 [Deutsche Version](Datenschutz-und-DSGVO)

Full overview of ChatAssistant's **GDPR Privacy Policy**, technical **URL obfuscation** (Nabu Casa, Cloudflare Tunnel, Tailscale), storage locations, retention, and data subject rights.

> [!NOTE]
> The complete GDPR policy document is also stored in the repository root at [PRIVACY.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY.md).

## 🌍 What leaves your home?

[Where your data goes](https://github.com/nukleuz80/ha_chatassistant/blob/beta/docs/DATA_FLOWS.md) lists defaults, controls and code references for each connection. WebRTC can also route encrypted media through a TURN server.

| Feature | What leaves your home | Default |
|---|---|---|
| Call setup (STUN) | Your public IP address to Cloudflare (with “All” also to Google) | on, can be turned off under Privacy |
| AI summaries, Brainstorm suggestions and weekly review | Transcript text, your **Names and terms** list, your own keywords for the transcript and, for suggestions, details such as names and categories go to your AI assistant, which means outside your home with a cloud service | off |
| Subtitles “Automatic” / “Browser” | Microphone audio may reach a browser speech service. The provider depends on your browser. | off (“Home Assistant only”) |
| Speech-to-text / read aloud via Home Assistant Cloud | Audio or text to Nabu Casa (Whisper and Piper stay local) | depends on engine selection and available fallbacks |
| Push to phone | Caller and device name via the configured notification service | off |
| Push for messenger messages | Name, message text and messenger via Apple or Google. View-once content only as “New message” | off |
| Announcements and read aloud on Echo | Announcement text with names to Amazon | off |
| Messenger modules | Your messages to the respective service (as in the app) | off |
| Share location in a messenger | Coordinates and, for a zone, its name go to the messenger chat. Opening a location card passes coordinates to OpenStreetMap. | Only when used |
| [Local link previews](Messenger-Modules#local-link-previews) | Home Assistant contacts the public site directly while you type and when a message comes into view. Images also go through Home Assistant. Home network addresses are skipped. | on |
| Classic AI door assistant | With local processing, speech and replies stay in the home. Approved Telegram chats receive the transcript and optionally a photo. Push and Echo can share the visit type. | off |
| Autonomous door assistant | Speech and replies go to the selected Assist pipeline, which means outside your home with cloud services. Mobile push contains what the visitor said, the form of address for known faces and, after explicit consent, a message they left. | off |
| QR doorbell | Your Home Assistant address is in the QR code. After acceptance visitors can see the IP address of the station, with your own TURN server only that server's address. Mobile push contains the text of messages left. | off |
| Phone doorman | What unknown callers say after the tone goes to the selected Assist pipeline, which means outside your home with cloud services. Mobile push contains the summary. | off |
| Xplora watch | Messages, media and synced changes to Xplora | Only when used |
| Read receipts and typing indicators | Whether you have read a chat or are typing | off |
| Room code | Room code, name, IP address, the Home Assistant address you opened, quick replies and any shared captions to 0.peerjs.com. The other person can learn your IP address. | only when used |
| Friends | Signalling and chat to the other Home Assistant. Direct chat is encrypted in transit. Conference chat can be readable. | only when used |

Names in push and announcements can be left out under *Privacy → anonymize*.

## Fully local transcription

[Set up Whisper via Wyoming](Transcription-Transcripts-and-AI#fully-local-transcription) and choose **Home Assistant only** for captions. Cloud speech recognition (Nabu Casa, Google, OpenAI) sends audio to the provider. Even with local transcription, a cloud agent receives the transcript for AI summaries. Leave summaries off or use a local agent such as Ollama.

## Core Principles (Privacy by Design & Default)

* **Self-Hosted:** Local data stays on your Home Assistant instance unless a feature sends it to an external service. ChatAssistant has no developer telemetry.
* **WebRTC End-to-End (DTLS-SRTP):** Audio and video normally travel directly between devices. A TURN relay can carry the encrypted media if needed.
* **URL Obfuscation & Encrypted Storage:**
  * Nabu Casa (`*.ui.nabu.casa`), Cloudflare, and Tailscale (`*.ts.net`) URLs are never written in cleartext to logs, exceptions, Home Assistant sensors (`sensor.*`), the Recorder database, or card station/friend lists.
  * Saved friend URLs are encrypted at rest (`enc:v1:…`) in `.storage/chatassistant.friends`.
  * `sender_nabu_url` is omitted from friend and routine signals; *"Your addresses"* (`chatassistant/my_addresses`) is restricted to administrators.
* **Endpoint Hardening:** `/api/chatassistant/remote_signal` enforces per-IP rate limiting (HTTP `429`), integrates `process_wrong_login`, and hides internal configuration state in error responses.

## Download diagnostics

- **From the ChatAssistant card:** As an administrator, open **Settings → Privacy → Privacy & Transparency → Download diagnostics package (anonymised)**. The JSON file includes versions, connection modes, retention settings and counts. Addresses are masked.
- **From Home Assistant:** Go to **Settings → Devices & services → ChatAssistant**, then open the integration entry's three-dot menu and select **Download diagnostics**. This report includes redacted configuration, module status, counts and recent error categories. [Home Assistant diagnostics guide](https://www.home-assistant.io/integrations/diagnostics/)
- Before sharing a report in an issue, open the JSON and remove any private details still present. **Download my data** in the card is a separate export of your personal data.

## External Services & Storage

See [PRIVACY.md](https://github.com/nukleuz80/ha_chatassistant/blob/main/PRIVACY.md), [Entities & Storage](Entities-and-Storage), and [Friends & Remote Connections](Friends-and-Remote-Connections).
