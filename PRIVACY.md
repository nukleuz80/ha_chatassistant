# 🛡️ Privacy Policy (GDPR) – ChatAssistant

**Effective:** 2026-12-24

This Privacy Policy explains which personal data **ChatAssistant** processes inside Home Assistant, for which purposes and legal bases, how remote connections (Nabu Casa, Cloudflare Tunnel, Tailscale, STUN/TURN, messengers, AI) are protected, and which rights data subjects have under the **EU General Data Protection Regulation (GDPR)**.

---

## 1. Controller & Self-Hosted Architecture (Art. 4(7) GDPR)

**ChatAssistant** is a self-hosted, open-source Home Assistant integration.
* The **Controller** under GDPR is the operator/administrator of the respective Home Assistant instance.
* **Zero developer telemetry:** ChatAssistant never sends usage statistics, analytics, or crash reports to the developers or any central ChatAssistant server.
* All configuration, log, snapshot, transcript, and call-history data remain locally on the operator's Home Assistant instance unless optional third-party services are explicitly enabled.

---

## 2. Privacy Principles (Art. 5 & Art. 25 GDPR)

ChatAssistant implements **Privacy by Design** and **Privacy by Default**:

1. **End-to-End Encrypted Media (P2P):** Audio and video streams in local calls, house conferences, friend calls, and room-code calls are transmitted directly peer-to-peer using **WebRTC (DTLS-SRTP)**. If a direct connection fails, a TURN relay can carry the encrypted media. Home Assistant handles signaling for these calls.
2. **End-to-End Encrypted Contact & 1:1 Chat:** Standalone and one-to-one intercom text, images, videos, and voice notes are encrypted in the browser using P-256 ECDH and AES-GCM before transport. Each station keeps its private key in local browser storage; Home Assistant, paired instances, and the room broker only relay public keys, encrypted envelopes, and ciphertext media.
3. **URL Obfuscation & Log Hygiene:**
   * External access URLs (**Nabu Casa** `*.ui.nabu.casa`, **Cloudflare Tunnel**, **Tailscale** `*.ts.net`, DuckDNS, custom domains) are used strictly in memory where functionally indispensable for establishing outbound HTTPS signaling connections.
   * Across all logs (`_LOGGER`) and exception/error messages, URLs, sensitive hostnames, Tailnet IPs, invite codes, and authentication secrets are automatically redacted into non-reversible short hashes (e.g., `[nabu_casa#a3f8c1]`, `[tailscale#7b2e04]`).
   * **Optional home network access** is off by default. Home Assistant stores the exact HTTPS origins entered by administrators in integration options. The QR warning uses a local address check and normal DNS only. Each friend request checks the current list and pins the resolved addresses. Link previews get no exception. The return ping reports success or failure without the address or error details.
   * Saved friend URLs are encrypted at rest inside `.storage/chatassistant.friends` (`enc:v1:…` via a local key stored in `.storage/chatassistant.privacy_key`).
   * Friend and remote partner URLs are **never** exposed in Home Assistant entities (`sensor.*`), never persisted to the Recorder database, and never sent in WebSocket station/friend lists to dashboard cards.
   * `sender_nabu_url` is omitted from friend signals and routine signaling packets (`ping`, `ice_candidate`, `chat_message`, `mute_state`, `transcription`, etc.).
   * The *"Your addresses"* lookup (`chatassistant/my_addresses`) and `my_nabu_url` are restricted exclusively to Home Assistant administrators.
4. **Abuse Protection (Art. 32 GDPR):**
   * Every friend connection uses a dedicated 256-bit secret (`secrets.token_urlsafe`) verified in constant time (`secrets.compare_digest`).
   * The unauthenticated `/api/chatassistant/remote_signal` endpoint enforces per-IP sliding-window rate limiting (HTTP `429`), integrates Home Assistant's `process_wrong_login` IP ban counter, and returns uniform error responses without leaking internal configuration state.
5. **Mutual Consent:** Camera, microphone, and live call transcription (`CC`) require explicit mutual consent from call participants.

---

## 3. Purposes, Data Categories & Legal Bases (Art. 6 GDPR)

| Processing Activity | Data Categories | Purpose | Legal Basis |
| :--- | :--- | :--- | :--- |
| **Local Intercom & House Conference** | Station ID, device name, optional user name, state (`idle`/`dnd`/`ringing`/`connected`), WebRTC SDP/ICE, encrypted 1:1 chat/media | Real-time household communication | Art. 6(1)(b)/(f) (household communication) and Art. 6(1)(a) (consent for camera/mic) |
| **Friends (HA ↔ HA)** | Friend display name, encrypted target URL, 256-bit secret, `last_talked`, optional reachability status | Encrypted signaling between two authorized HA instances | Art. 6(1)(a) (consent via invite exchange) |
| **Room Code** | Temporary room/peer ID, WebRTC SDP/ICE | Remote calls without exchanging HA URLs with the other person or opening router ports | Art. 6(1)(a) (active participation in room) |
| **Visitor Snapshots** | JPEG still image from video stream | Recording answered/missed doorbell visitors | Art. 6(1)(f) (legitimate home security interest) or Art. 6(1)(a) |
| **Doorbell live overlay** | Ring timestamp plus existing Home Assistant camera/image states requested by connected stations | Immediate local viewing and optional confirmed unlock | Art. 6(1)(f) (legitimate security interest) / (a); no new audio/video archive is created |
| **AI Door Assistant** | The visitor's speech and replies, optionally a camera snapshot, text transcript and message left at the door (audio and text) | Clarifying the visitor's request and informing residents | Art. 6(1)(f) or (a). Off by default. In autonomous mode, the transcript and any message are saved only after an explicit yes. Greeting known faces only reads the name from your face recognition. Its biometric data requires the person's consent (Art. 9(2)(a)). |
| **QR doorbell** | Time of the ring, name of the sign, connection data, live sound and optionally picture, message left (text or sound) | Visitors without an account can ring, talk and leave a message | Art. 6(1)(f) (being reachable at the door) or (a) (allowing microphone and camera). Off by default. No recording and no transcript. The IP address is kept in memory only, for rate limits. |
| **Live Transcription & Transcripts (`CC`)** | Spoken/recognized text lines, timestamps, participant labels | Accessibility, call notes, optional AI summary | Art. 6(1)(a) (**explicit mutual consent**) |
| **Landline/SIP Text Transcripts** | Recognized lines with speaker role `Me`/`Other side` (`Ich`/`Gegenstelle` if Home Assistant is set to German), timestamps, phone number/line reference | Optional call notes after informing and obtaining the other party's consent | Art. 6(1)(a) (consent; the technical confirmation is not legal advice). **No audio recording by ChatAssistant.** |
| **Calls to read along** | Recognized words of the other side, typed answers | Accessibility for people with hearing loss | Art. 6(1)(a) (consent). Off by default. Station calls require consent. Typed replies can appear in an active transcript. If speech fails in a one-to-one station or room call, replies go to the call chat when permitted. Landline captions require an announcement or confirmation that you informed the other person. They are discarded when you stop reading or hang up. Cloud speech services receive audio or typed answers. |
| **Phone Doorman** | Speech of unknown callers (transient), phone number, short summary with the stated name and reason | Taking unanswered landline calls and informing the household | Art. 6(1)(f) or (a). Off by default. Fixed announcement before listening, no audio and no transcript stored, summary kept in the call log. The operator checks whether this is lawful (in Germany including § 201 StGB). |
| **Call Log & Statistics** | Participants, direction, status, start/end timestamps, duration | Household call overview | Art. 6(1)(f)/(a) |
| **FRITZ!Box Landline & Phonebook** | Phone numbers, call direction, phonebook contact names | Landline calling and caller identification | Art. 6(1)(b)/(f) |
| **Messenger Modules** | Account/bot session tokens, chat IDs, messages, media, optional counters | Integrating user-owned messenger accounts for admins | Art. 6(1)(a) (explicit configuration & login) |
| **Baby Monitor** | Live video and audio, abstract sound features after a rating | Watching over children or pets in the household | Art. 6(1)(a)/(f). ChatAssistant makes no audio recordings, except the greetings somebody records for the dream jar post. A music search with Music Assistant goes to the music services set up in it. Unless you enable anonymization, alerts include the sender’s device name or the room name configured in the server app, if known. |
| **Family Group** | Messages, media and display names of the connected chats | Shared conversation across messengers | Art. 6(1)(a) (each chat agrees with YES and withdraws with STOP) |
| **Child Messenger** | The child's HA user, approved contacts, text messages, number of unread messages per contact, send counters in memory | Limited messenger access for children | Art. 6(1)(a)/(f) (set up by the parents or guardians) |
| **Grandparents Network** | Alert type (help or smoke), household name, time received | Alerting a befriended household | Art. 6(1)(a)/(d) |

---

## 4. Third-Party Services & International Transfers (Art. 13(1)(e), Art. 44 ff. GDPR)

Depending on configuration, the following external services may be involved:

1. **Remote Access / Tunnels (operator-chosen):** Home Assistant Cloud (**Nabu Casa**), **Cloudflare Tunnel / Zero Trust**, or **Tailscale** (WireGuard mesh / Funnel). Cloudflare can optionally use the service tokens `CF-Access-Client-Id` / `CF-Access-Client-Secret`.
2. **WebRTC ICE / STUN / TURN:** STUN/TURN servers observe the public IP addresses of connecting browsers (IP addresses constitute personal data under GDPR). When using `stun:stun.l.google.com:19302` or `stun:stun.cloudflare.com:3478` (or Nabu Casa's Cloudflare TURN), requests traverse external infrastructure. Operators seeking full data sovereignty can deploy a self-hosted **`coturn`** server with 12-hour `use-auth-secret` credentials.
3. **Room Code (`0.peerjs.com`):** The public broker `wss://0.peerjs.com/peerjs` receives the room code, names, version, connection data (including IP addresses) and, through the browser, the Home Assistant address used to open the card. Quick replies and shared captions can pass through as readable text. The other side can learn the IP address too; media streams remain encrypted with WebRTC and may travel through TURN.
4. **Speech-to-Text (STT) & AI Summaries:** Local engines (e.g., **Whisper**, **Ollama**) keep all data on-premises; cloud STT/LLM integrations forward audio or text to the configured provider. Long transcripts are sent to the selected assistant in several requests, up to about 200,000 characters per evaluation. Entries under **Names and terms** go to the selected assistant in full with every evaluation. **Your keywords** for a transcript go to the selected assistant only when their author runs the evaluation. The autonomous door assistant sends speech and replies to the selected Assist pipeline, and the same rules apply. The phone doorman sends what callers say after the tone to the selected Assist pipeline; unless every part is known to be local, its announcement mentions the online service.
5. **Notifications & Echo Announcements:** Companion App push uses Apple APNs / Google FCM and, if phones for messenger messages are chosen (off by default), includes name and message text; `alexa_media` announcements transmit announcement text (including caller names) to Amazon servers. Baby monitor alerts use the sender’s name as the push title or as a prefix on Echo and Xplora. Anonymization hides device names on all three routes.
6. **Messenger Modules & Doorbell Bridges:** Telegram, WhatsApp (via local WAHA gateway), Signal (via local `signal-cli` container), Matrix, and Discord communicate with their respective messaging networks. Home Assistant loads WhatsApp profile pictures directly from WhatsApp's servers when a chat appears in the card, and keeps them only in memory. Your browser does not contact WhatsApp for this.

7. **Xplora watch:** The external Xplora integration supplies watch data and sends messages, media and synced changes to Xplora.
8. **Brainstorm suggestions and weekly review:** If enabled, ChatAssistant sends transcript text and, for suggestions, relevant context such as names and categories to the selected assistant. A cloud assistant sends this data to its provider. Confirmed suggestions are handed to Brainstorm.
9. **Messenger locations:** The selected messenger receives coordinates and, for a Home Assistant zone, its name. Opening a location card in a new tab passes the coordinates to OpenStreetMap.
10. **Live translation:** The selected AI task receives messages, replies and captions. With a cloud AI, the texts are sent to its provider. Without an AI task, the feature is off. **Translate at the door** (off by default) also sends what visitor and resident say to the speech recognition, and the answers to the speech synthesis, of the selected Assist pipeline. The visitor hears a notice first. ChatAssistant stores neither sound nor text of it.
11. **Family group:** Every messenger service involved receives the forwarded messages and media.

---

## 5. Storage Locations, Retention & Deletion (Art. 5(1)(e), Art. 17 GDPR)

| Dataset | Storage Location | Limits / Retention | Access Scope |
| :--- | :--- | :--- | :--- |
| **Friends & Invites** | `.storage/chatassistant.friends` + `.storage/chatassistant.privacy_key` | Max. 100 friends; URLs encrypted at rest (`enc:v1:…`); invites expire after 24 h | Personal friends: owner only; shared: household (no URL/secret exposed) |
| **Visitor Snapshots** | `/config/chatassistant/snapshots/` | Max. 50 files; outside `/www/`, auth-protected | Authenticated HA users (deletable by admin) |
| **Call Transcripts** | `/config/chatassistant/transcripts/` + `.storage/chatassistant.call_transcripts` | Max. 200 files, 30 days by default. The index may contain Brainstorm suggestions. | Participating users or stations and administrators |
| **Your keywords for a transcript** | Only in the author's browser or app, not in Home Assistant | Max. 1,000 characters per transcript. Removed with the transcript, for users no longer signed in after 30 days when transcripts next load. | The Home Assistant user who wrote them, on this device |
| **Voice Message Transcripts** | `.storage/chatassistant.transcripts` | Max. 3,000 cached entries | Admins only (messenger tab) |
| **Chat Media** | `/config/chatassistant/call_media/` | Direct-chat media is ciphertext. Automatically deleted after **24 hours** | Authenticated users via unguessable ID; encrypted media is decoded in the browser |
| **Direct Chat History (can be disabled)** | `.storage/chatassistant.direct_chats` | Max. 200 messages per thread; protected via `privacy_key` (or browser-only E2EE ciphertext after mutual consent) | Owning HA user only; clearable per thread or in Privacy options |
| **Call Log** | `.storage/chatassistant.call_log` | Max. 10,000 records; configurable retention (90 days by default) | Configurable (`own` / `all`); landline calls are always visible to every household user; admin clear |
| **Baby monitor recovery** | `.storage/chatassistant.babyphone_recovery` | Session settings, permissions and last verified sender and viewer device names. Stopping the monitor removes its session. After a prolonged outage the session can resume for up to 12 hours. | Private Home Assistant storage for restoring sessions |
| **Baby monitor counters** | `.storage/chatassistant.babyphone_stats` | Running time, starts, alarms and outages per day with device ID and device name, no audio. Same retention as the call log | Administrators see all, others only baby monitors they started or may view; admin clear |
| **Messenger Sessions & History** | `.storage/chatassistant.telegram_session`, `.matrix_session`, `.discord_session`, `.signal_history`, `.scheduled` | Signal cache max. 500 messages / 300 chats | Home Assistant admins only |
| **Weekly Review** | `.storage/chatassistant.weekly_review` | Latest review, including summary and open points | Administrators |
| **Optional Messenger Archive** | `.storage/chatassistant_archive.sqlite3` | Off by default. Retention can be configured or the archive cleared. | Administrators |
| **Archived Messenger Chats** | `.storage/chatassistant.archived_chats` | Up to 1,000 per user with chat ID and name, no messages. Removed with the user. | Associated Home Assistant user |
| **Starred Messenger Messages** | `.storage/chatassistant.starred` | Backend support, up to 2,000 entries per user with text previews | Associated Home Assistant user |
| **Messenger Drafts** | Browser storage, per Home Assistant user | Text per chat. Hidden after 30 days and pruned on the next save. | Current browser |
| **Quiet Mode** | `.storage/chatassistant.quiet` | Inactive stations pruned after 30 days | Household |
| **Dream jar post** | `.storage/chatassistant.dream_post`, `/config/chatassistant/dream_post` | Off by default. Up to 30 greetings of up to 60 seconds that people recorded themselves, with user ID, dream and times. Deleted 30 days after first being opened unless kept, otherwise by hand or together with the user | Administrators see all, senders their own, others with baby monitor access only after the release and without the sender |
| **Baby Monitor Training** | `.storage/chatassistant.babyphone` | Max. 2,000 rated examples per sound (crying, dog) as sound features and personal weights, no audio. Can be reset at any time. | Not displayed; reset by administrators |
| **Family Groups** | `.storage/chatassistant.bridges` | Names, members and approvals. Invitations expire after 7 days. | Administrators |
| **Door Assistant** | `.storage/chatassistant.door`, `.storage/chatassistant.door_flows`, messages left at the door in `/config/chatassistant/call_media/` | Settings and conversation flows until changed. Message audio available for **24 hours**, then the next cleanup deletes the file (every 6 hours and at startup) | Settings for administrators; messages for the selected phones |
| **QR doorbell** | `.storage/chatassistant.door_signs`, voice messages in `/config/chatassistant/door_messages/` | Signs until deleted. Max. 50 messages, same period as the call log. | Signs and codes administrators only; messages household users, deletion by administrators |
| **Browser Storage (Card)** | `window.localStorage` (`chatassistant_*`) | Device name, local ID, P-256 private chat key, audio device choices, fallback history (separate for each Home Assistant account) | Local browser only; private key is never uploaded |

Both participants confirm strict storage encryption for new direct-chat messages. Consent between two Home Assistant instances requires an acknowledged connection and the updated integration on both sides.

---

## 6. Data Subject Rights (Art. 15–21 GDPR)

* **Right of Access (Art. 15):** Users may request access to their stations, call records, transcripts, and personal friends from the instance administrator.
* **Rectification & Erasure (Art. 16, 17):** Snapshots, transcripts, and call logs can be deleted via the UI/WebSocket commands; removing a friend deletes the pairing on both sides.
* **Withdrawal of Consent (Art. 7(3)):** Camera/microphone and live transcription (`CC`) can be stopped at any time; messenger sessions can be logged out and purged in options.

---

## 7. Recommendations for Minimal Data Use

1. **Friends without exchanging addresses:** With the **room code**, the other person does not learn your instance URL. The public broker `0.peerjs.com` does see it.
2. **Prefer local processing:** For transcription and AI summaries, choose local engines (e.g., Whisper + Ollama) instead of cloud providers.
3. **Your own TURN server:** For remote calls behind CGNAT, run your own `coturn` with `turn_secret`.
4. **Enable Home Assistant security:** Turn on `http: ip_ban_enabled: true` in Home Assistant to block brute-force attempts permanently.

## Doorbell pictures

Capture, chat delivery and the sign-in link are off by default for each doorbell. Record only your own entrance. Private storage keeps up to 50 doorbell pictures (`door_…`) and up to 200 manually taken camera pictures (`cam_…`) separately from call snapshots under the same retention period, with metadata stored in `.storage/chatassistant_snapshots`. Only administrators can take, view, send and delete doorbell and manual camera pictures (served with `Cache-Control: no-store`). Deleting a picture locally leaves delivered copies intact.

Selected messengers and chats receive the text and any picture. Depending on the template, this can include the doorbell name, local time, approved form of address and a visitor statement already available from the matching door dialogue. Visitor speech requires consent to transcription. History shows outcomes in selection order without chat names or IDs.

The optional link shares the external Home Assistant address and the door and ring IDs. It carries no token and grants no access. Opening the door requires sign-in, door permission and confirmation.

Phone notifications go through Apple or Google. With capture enabled, the update includes a protected picture path. The Companion app needs administrator access to fetch it.
