# 📋 ChatAssistant – Product Backlog & Feature Roadmap

This backlog contains all planned enhancements, market must-haves (based on competitive analysis of systems like DoorBird, 2N, Ring, Nest, and Matrix), and architectural milestones for **ChatAssistant**.

---

## 🎯 Epics Overview & Prioritization

| Priority | Epic / Feature | Description | Target Version | Status |
| :--- | :--- | :--- | :--- | :--- |
| **P1 – Must-Have** | **Door Strike & Quick Actions** | Unlock front door or gate directly inside active video call | `v1.2.0` | ✅ Completed |
| **P1 – Messenger** | **Telegram Chat Bridge (Bi-directional)** | Send and receive messages between ChatAssistant & Telegram | `v1.6.0` | ✅ Completed |
| **P1 – Design** | **WashData / AI Session UI Redesign** | Modern card design (Tile, Detail & Panel layouts, Pro Card / Bubble Card style) | `v1.6.0` | ✅ Completed |
| **P2 – Messenger** | **WhatsApp Chat Bridge (Bi-directional)**| Connect via local Baileys/Web gateway or Meta Cloud API | `v1.7.0` | ✅ Completed |
| **P2 – Messenger** | **Signal Chat Bridge (Bi-directional)**  | E2EE messaging via Signal-CLI REST API | `v1.7.0` | ✅ Completed |
| **P1 – Privacy** | **Anonymous Room-Code & Magic Invite** | Connect to friends remotely without exposing Nabu Casa URLs or IP addresses | `v1.3.0` | ✅ Completed |
| **P1 – Must-Have** | **Pre-recorded TTS Quick Replies** | 1-click canned voice messages for couriers and visitors | `v1.2.0` | ✅ Completed |
| **P1 – Must-Have** | **Simultaneous Ringing (Call Hunting)**| Ring all wall tablets simultaneously ("first-to-answer" rule) | `v1.2.0` | ✅ Completed |
| **P2 – Security** | **Call History & Timeline** | Audit trail of all incoming and outgoing calls with durations | `v1.2.0` | ✅ Completed |
| **P2 – Mobile** | **Mobile Companion Push Wakeup** | Actionable push notifications with snapshot preview on iOS/Android | `v1.4.0` | ✅ Completed |
| **P3 – Comfort** | **Do Not Disturb (DND) & Sleep Mode** | Time-based muting of specific stations (nursery/bedroom) | `v1.4.0` | ✅ Completed |
| **P3 – Audio/DSP** | **Hardware Echo Cancellation (AEC)** | Tuned WebRTC audio constraints & calibration for tablets | `v1.4.0` | ✅ Completed |
| **P4 – Scale** | **Multi-Party Conference** | Group video calls with 3+ intercom stations | `v2.0.0` | ✅ Completed |
| **P4 – AI** | **AI Call Transcription Summary** | Local LLM summary of missed visitor voice messages via Assist | `v1.8.0` | ✅ Completed |
| **P3 – Network** | **Multi-Provider Remote Federation (Nabu Casa, Cloudflare, Tailscale)** | Asymmetric connection routing & provider mix (Cloudflare Tunnel Bypass, Tailscale Funnel/MagicDNS, TURN relay fallback) | `v2.1.0` | ✅ Completed |
| **P1 – Messenger** | **Messenger modules: chats like in the app** | "💬 Chats" tab with chat list, history, photos, read receipts; every module can be switched on/off | `v2.3.0` | ✅ Completed |
| **P1 – Messenger** | **Telegram with your own account (Telethon)** | Login with code in the options, live messages, read state synced with the phone | `v2.3.0` | ✅ Completed |
| **P1 – Messenger** | **WhatsApp as a linked device** | Like WhatsApp Web via local gateway (WAHA), pairing by QR code in the Chats tab | `v2.4.0` | ✅ Completed |
| **P1 – Messenger** | **Signal: new number or linked device** | Register in the options (captcha + code) or link by QR; local history; new chat by number | `v2.5.0` | ✅ Completed |
| **P1 – Stability** | **Phone app: Asterisk crash (illegal instruction)** | On 12/13 22:20 Asterisk 20.11.1 (Alpine) crashed with SIGILL shortly after several simultaneous WebSocket registrations from the card to AOR `ca`; the app stayed down because the watchdog was off in that install. Immediate fix: app started, watchdog on. Open: narrow down the cause (limit the card's duplicate registrations, `max_contacts`/`remove_existing`), integration raises a repair for a stopped app and restarts it | #153–#156 | ✅ Done `v2.75.3` |
| **P3 – Security** | **Signal app without API password** | signal-cli-rest-api has no auth; port is closed, but other apps in the internal network could reach it – add a small auth proxy. Blocked: the API cannot listen on localhost only (`PORT` takes only a number), so a proxy in front would leave port 8081 open next to it; needs iptables (NET_ADMIN) or an upstream bind option | – | ⛔ Blocked |
| **P3 – Maintenance** | **Pin the WAHA image** | `addon/waha/build.yaml` uses the floating tags `gows`/`gows-arm` while `config.yaml` says `2026.12.0`; pin a fixed version tag for reproducible builds (finding from R2, #150) | – | ✅ Done add-on `2026.12.1` (gows-2026.11.1) |
| **P2 – Messenger** | **Messenger: send photos/voice, replies, search in history** | 📎 attachments, 🎤 recording (ffmpeg), ▶ playback, ↩ replies, 🔍 search with jump | `v2.6.0` | ✅ Done |
| **P2 – Messenger** | **Matrix module** | Any homeserver, password or token, media, replies, search, invitations, bridges | `v2.8.0` | ✅ Done |
| **P1 – Distribution** | **Card ships with the integration** | Card served and loaded by the integration, Marketplace install without resources, public repository | `v2.8.1` | ✅ Done |
| **P1 – Transcription** | **Transcription through Home Assistant** | Live captions via the HA STT engine (sentence detection in the card, browser fallback), voice message transcripts (automatic + 📝, long messages in pieces), options step, `transcribe` service | `v2.9.0` | ✅ Done |
| **P1 – Bug** | **Call/conference stays open after leaving the view** | Card hangs up and signs off when removed; backend cleans up on re-register | `v2.9.1` | ✅ Done |
| **P1 – Bug** | **Joining the conference fails without HTTPS** | Listen-only mode (recvonly), notice with remedy, sound without camera | `v2.9.2` | ✅ Done |
| **P1 – Bug** | **Call races & partner calls** | Check late clicks, partner call only rings free stations, conference picture with 3+ stations | `v2.9.3` | ✅ Done |
| **P0 – Bug** | **v2.9.3 does not load · call chat never arrives** | Rebuilt on 2.9.2, chat fields may be empty, "Not delivered" | `v2.9.4` | ✅ Done |
| **P2 – Design** | **Consistent design & usability** | mdi icons, button system, theme colours, toasts & dialogs instead of pop-ups | `v2.10.0` | ✅ Done |
| **P1 – Transcription** | **Call transcripts** | Transcript as text file, history button with download, conference text no longer lost | `v2.11.0` | ✅ Done |
| **P1 – Security** | **Check partner chat, confirm clearing, consistent notices** | Bug hunt after 2.11.0 | `v2.11.1` | ✅ Done |
| **P2 – History** | **"Not reached", ring-all name, delete permission** | Bug hunt | `v2.11.2` | ✅ Done |
| **P1 – Security** | **Transcript only in calls, reserved station ids, no self-call** | Bug hunt | `v2.11.3` | ✅ Done |
| **P2 – Calls** | **Timeout for partner calls, readable decline reasons** | Bug hunt | `v2.11.4` | ✅ Done |
| **P2 – Messenger** | **Chat list despite a broken module, action errors for busy/self-call** | Bug hunt | `v2.11.5` | ✅ Done |
| **P3 – Design** | **Plain words instead of jargon, styled pills** | Bug hunt | `v2.11.6` | ✅ Done |
| **P1 – Security** | **Secure room codes, partner-only signals, copy without HTTPS** | Bug hunt | `v2.11.7` | ✅ Done |
| **P1 – Privacy** | **AI summary only to participants** | Bug hunt | `v2.11.8` | ✅ Done |
| **P3 – Design** | **MDI instead of emoji, connection check as notice** | Bug hunt | `v2.11.9` | ✅ Done |
| **P2 – Usability** | **Services translated, notice for over-long messages** | Bug hunt | `v2.11.10` | ✅ Done |
| **P2 – Design** | **Dialogs readable in light themes (close X, surfaces)** | Bug hunt | `v2.11.11` | ✅ Done |
| **P1 – Privacy** | **No transcript in the bus event (recorder), real entity IDs in the docs** | Bug hunt | `v2.11.12` | ✅ Done |
| **P1 – Bug** | **Call history survives a full browser storage** | Bug hunt | `v2.11.13` | ✅ Done |
| **P1 – Bug** | **Station registers again after an HA restart** | Bug hunt | `v2.11.14` | ✅ Done |
| **P1 – Bug** | **Picked photos arrive, limits for station chat** | Bug hunt | `v2.11.15` | ✅ Done |
| **P1 – Security** | **Chat only between call partners** | Bug hunt | `v2.11.16` | ✅ Done |
| **P1 – Security** | **Captions only between call partners** | Bug hunt | `v2.11.17` | ✅ Done |
| **P3 – Design** | **Clearer station status (colour, ringing, conference)** | Bug hunt | `v2.11.18` | ✅ Done |
| **P3 – Usability** | **History: today/yesterday and readable length** | Bug hunt | `v2.11.19` | ✅ Done |
| **P3 – Design** | **Checkboxes in the theme colour** | Bug hunt | `v2.11.20` | ✅ Done |
| **P3 – Usability** | **Room dialog: sides instead of roles, equal field height** | Bug hunt | `v2.11.21` | ✅ Done |
| **P2 – Design** | **Call view: name, clock, avatar for audio calls** | Bug hunt | `v2.11.22` | ✅ Done |
| **P2 – Bug** | **Length of answered calls in the history** | Bug hunt | `v2.11.23` | ✅ Done |
| **P3 – Usability** | **Friendlier texts while calling** | Bug hunt | `v2.11.24` | ✅ Done |
| **P2 – Bug** | **Conference in the history, transcript on the right entry** | Bug hunt | `v2.11.25` | ✅ Done |
| **P3 – Bug** | **AI summary: conference and call kept apart** | Bug hunt | `v2.11.26` | ✅ Done |
| **P2 – Bug** | **Call chat: overflow on phones, Enter during suggestion, bigger buttons** | Bug hunt | `v2.11.27` | ✅ Done |
| **P3 – Bug** | **Header on phones, consistent station name** | Bug hunt | `v2.11.28` | ✅ Done |
| **P2 – Bug** | **Station list and house conference cut off on phones** | Bug hunt | `v2.11.29` | ✅ Done |
| **P2 – Bug** | **History and tabs on phones** | Bug hunt | `v2.11.30` | ✅ Done |
| **P2 – Usability** | **Notice when the other side hangs up or drops** | Bug hunt | `v2.11.31` | ✅ Done |
| **P1 – Bug** | **Call stuck after the connection broke (room code especially)** | Bug hunt | `v2.11.32` | ✅ Done |
| **P2 – Bug** | **Room-code call rang forever** | Bug hunt | `v2.11.33` | ✅ Done |
| **P3 – Bug** | **Room call ends when the friend leaves the room** | Bug hunt | `v2.11.34` | ✅ Done |
| **P3 – Usability** | **Incoming call: alert dialog and focus on answer** | Accessibility | `v2.11.35` | ✅ Done |
| **P2 – Bug** | **Mute button showed "mic on" after a re-render** | Bug hunt | `v2.11.36` | ✅ Done |
| **P2 – Bug** | **Call view no longer rebuilt on every station change** | Bug hunt | `v2.11.37` | ✅ Done |
| **P3 – Bug** | **Snapshot and late summary no longer rebuild the call** | Bug hunt | `v2.11.38` | ✅ Done |
| **P2 – Bug** | **Conference tiles updated in place instead of a rebuild** | Bug hunt | `v2.11.39` | ✅ Done |
| **P3 – Bug** | **Reconnecting during a call no longer rebuilds the view** | Bug hunt | `v2.11.40` | ✅ Done |
| **P3 – Usability** | **Unread counter for chat messages during a call** | Usability | `v2.11.41` | ✅ Done |
| **P3 – Usability** | **Enlarge photos in the call chat** | Usability | `v2.11.42` | ✅ Done |
| **P2 – Bug** | **iPhone shows only its own picture** | Debugging | `v2.11.43` | ✅ Done |
| **P2 – Bug** | **Own conference picture as a full tile, black tile diagnostics** | Debugging | `v2.11.44` | ✅ Done |
| **P2 – Bug** | **Receive diagnostics in the conference tile** | Debugging | `v2.11.45` | ✅ Done |
| **P2 – Bug** | **iPhone does not paint conference video (template)** | Debugging | `v2.11.46` | ✅ Done |
| **P2 – Usability** | **Unique device names, rename on the card** | Usability | `v2.11.47` | ✅ Done |
| **P2 – Transcription** | **Consent before transcribing** | "Mitschreiben" button, each voice only with consent | `v2.11.48` | ✅ Done |
| **P2 – Bug** | **Transcribing on the iPhone, Telegram visitor photo** | Debugging | `v2.11.49` | ✅ Done |
| **P2 – Feature** | **Call history, partial transcript on leaving, AI processing** | Transcription | `v2.11.50` | ✅ Done |
| **P1 – Design** | **WashData-style start page, transcripts tab, download formats, transcript lost when chatting** | Design / Transcription | `v2.11.51` | ✅ Done |
| **P1 – Bug** | **Transcripts listed twice, doubled old titles, cleanup + flow test** | Transcription | `v2.11.52` | ✅ Done |
| **P1 – Bug** | **Room code: show broken broker honestly; real-HA tests** | Room / Tests | `v2.11.53` | ✅ Done |
| **P2 – Bug** | **Services refuse while the entry is not loaded; setup/options/services test** | Services / Tests | `v2.11.54` | ✅ Done |
| **P1 – Bug** | **Room code: signals in PeerJS format, big content in pieces** | Room | `v2.11.55` | ✅ Done |
| **P1 – Feature** | **Transcription with external partners: room transcripts saved, consent over Nabu Casa** | Transcription | `v2.11.56` | ✅ Done |
| **P1 – Feature** | **Videos and voice messages in the call chat (conference, intercom, Nabu Casa, room)** | Call chat | `v2.12.0` | ✅ Done |
| **P1 – Feature** | **User names next to device names, call announcement on Echo devices with own text and quiet time** | Calls | `v2.13.0` | ✅ Done |
| **P2 – Bug** | **Own name badge shows the user name (e.g. "iPhone (Alex)")** | Card | `v2.13.2` | ✅ Done |
| **P2 – Feature** | **Own tab per messenger (Telegram, WhatsApp, Signal, Matrix) instead of "Chats"** | Card | `v2.13.3` | ✅ Done |
| **P2 – Transcription** | **Test transcription on real devices** | Captions in the Android/iOS app, Firefox and on the wall tablet in a real call (echo, volume, latency) | – | 🔁 Moved into D3 (device test B4), incl. echo/volume/latency |
| **P3 – Feature** | **Online sensor per friend** | Connectivity sensor per friend for automations and dashboards (personal ones start disabled) | – | ✅ Done `v2.20.0` |
| **P3 – Messenger** | **Matrix: encrypted rooms** | E2EE with a crypto store (vodozemac/matrix-nio), device verification | – | ⏸ Deferred (12/2, on request) |
| **P2 – Messenger** | **Media history per chat (media, documents, links) like WhatsApp** | Messenger | – | ✅ Done `v2.21.0` |
| **P2 – Feature** | **Call log in Home Assistant and "Statistik" tab (ranking, timeline, weekday grid, records, "not talked for a while")** | Calls | – | ✅ Done `v2.22.0` |
| **P3 – Feature** | **Statistics stage 3: messenger counter (optional) and sensors "talk time today/month", "missed calls today"** | Count messages per chat from switch-on; sensors for dashboards/automations | – | ✅ Done `v2.23.0` |
| **P2 – Messenger** | **Scheduled messages (pick a time, quick choices, list per chat, send now/delete, all modules)** | Messenger | – | ✅ Done `v2.24.0` |
| **P1 – Calls** | **Push to phones with reply buttons (busy/shopping/on the way, own text, decline), missed call with call back** | Calls | – | ✅ Done `v2.25.0` |
| **P3 – Card** | **Version number next to "ChatAssistant" in the header** | Card | – | ✅ Done `v2.26.0` |
| **P1 – Calls** | **Mute in a call: others see 🔇, "you are muted" tag, hint when talking while muted, M key** | Calls | – | ✅ Done `v2.27.0` |
| **P2 – Remote** | **Own addresses in the card (Nabu Casa, Tailscale, Cloudflare, DuckDNS, network settings, own), only for your own users** | Remote | – | ✅ Done `v2.28.0` |
| **P1 – Calls** | **Device choice: microphone, camera and speaker (built-in, headset, Bluetooth) as default per device, switch during a call, test with the chosen device, fallback when missing** | Idea 12/3 | – | ✅ Done `v2.29.0` |
| **P1 – Calls** | **Call bar on narrow phones: leftmost and rightmost button cut off (7 buttons)** | Finding 12/3 (iPhone) | – | ✅ Done `v2.29.1` |
| **P1 – Calls** | **Call bar: ⋯ button opens a second row with more buttons (like FaceTime)** | Idea 12/3 | – | ✅ Done `v2.30.0` |
| **P1 – Calls** | **Switch front/rear camera during a call (iPhone, Android)** | Idea 12/3 | – | ✅ Done `v2.30.0` |
| **P1 – Calls** | **Hide device-specific features the device cannot do** | Idea 12/3 | – | ✅ Done `v2.30.0` (camera flip, speaker) |
| **P2 – Docs** | **Tailscale access: link to the installation + 5-step user guide** | Idea 12/3 | `v2.35.4` | ✅ Done `v2.35.4` |
| **P2 – Docs** | **Rework the documentation completely (public repo)** | README, wiki and images reworked in `v2.61.15`–`v2.61.17` and `v2.75.1`. Rest for Z2: walk through the DE/EN quick start from README and wiki on a fresh test HA, fix deviations | – | ✅ Done (24 Dec, DE/EN walked through on a fresh Home Assistant 2026.10) |
| **P2 – Support** | **Send diagnostics: anonymised connection and error data, sent on the user's request, to build fixes** | Idea 12/3 | `v2.35.4` | ✅ Done `v2.35.4` |
| **P2 – Telephony** | **SIP telephony stage 1: local app with Asterisk as IP phone on the FRITZ!Box, incoming and outgoing landline calls in the card (Phone tab), push, Echo announcement, quiet mode, history, tone dialling during the call** | Idea 12/3 | – | ✅ Done `v2.32.0` |
| **P1 – Telephony** | **Card stays unregistered after a dropped connection (iOS in background) and reuses expired signed paths (401), no outgoing calls** | Finding 12/3 | – | ✅ Done `v2.33.1` |
| **P2 – Calls** | **Call survives a view change: landline/call keeps running when switching dashboard view or HA page (global call window across all views) instead of hanging up** | Idea 12/3 | `v2.36.0` | ✅ Done `v2.36.0` |
| **P2 – Calls** | **Ringtones: 8 built-in to choose from, upload your own (stored in HA for every device), separate for calls and landline, preview** | Request 12/3 | `v2.34.0` | ✅ Done `v2.34.0` |
| **P1 – Bug** | **Remote call with a friend (Nabu Casa) without sound or picture: only STUN, no TURN → use Home Assistant/Nabu Casa TURN relay, refresh credentials in the card** | Live test 12/4 | `v2.34.1` | ✅ Done `v2.34.1` |
| **P1 – Bug** | **Friend call: transcript lost when the other side hung up (remote call_end did not save)** | Live test 12/4 | `v2.34.2` | ✅ Done `v2.34.2` |
| **P1 – Privacy** | **Hide the friend's Nabu Casa URL: never show it in the card/`friends/list`/diagnostics, never log it (warnings name the endpoint today), invite code without a readable URL (Base64 today), no `sender_nabu_url` on every signal, rate limit against guessing** | Request 12/4 | `v2.35.1` | ✅ Done (`v2.35.0`–`v2.35.1`) |
| **P2 – Telephony** | **FRITZ!Box phone book: names on calls (card, push, Echo, call log) and search while dialling, access via FRITZ!Box Tools or own login** | Telephony | – | ✅ Done `v2.33.0` |
| **P2 – Telephony** | **SIP telephony stage 2 (rest): hold, transfer to a station** | Telephony | `v2.37.0` | ✅ Done `v2.37.0` |
| **P2 – Telephony** | **Smartphone contacts through the FRITZ!Box phone book (the FRITZ!Box's Google/iCloud sync)** | Idea 12/3 | – | ✅ Done `v2.33.0` |
| **P3 – Telephony** | **Contacts without a FRITZ!Box: CardDAV directly (iCloud/Google), Android contact picker in the browser** | Idea 12/3 | `v2.39.0` | ✅ Done `v2.39.0` |
| **P3 – Telephony** | **Docs/option: FRITZ!Box by IP instead of fritz.box, app reports when the FRITZ!Box does not answer** | Finding 12/3 | `v2.40.0` | ✅ Done `v2.40.0` |
| **P3 – Apps** | **Make the local apps (Telefon, WAHA, Signal) installable as app repository instead of copying folders to /addons** | Finding v2.32.0 | `v2.41.0` | ✅ Done `v2.41.0` |
| **P3 – Telephony** | **SIP telephony stage 3: sipgate and other SIP providers, landline on the go (TURN for Asterisk)** | Telephony | `v2.42.0` | ✅ Done `v2.42.0` |
| **P2 – Telephony** | **Assist extension `*44`** (from analysis #315): internal extension with echo test (#331), call HA and ask local Assist (#332), DTMF shortcut with PIN lockout (#333) | Telephony, phone app | `v3.0.0-beta.8` | ✅ Done `v3.0.0-beta.8` |
| **P2 – Messenger** | **Multi-select (delete/forward) and group member tags in the card** (#347), fix expired mute (#346), wiki refresh (#342/#343) | Card, docs | `v3.0.0-beta.9` | ✅ Done `v3.0.0-beta.9` |
| **P2 – Messenger** | **Long Signal voice messages (413)**: recorded at 32 kbit/s, clear error message, logging (#351); rc tags as pre-release (#350) | Card, backend, CI | `v3.0.0-rc.1` | ✅ Done `v3.0.0-rc.1` |
| **P2 – Messenger** | **Selectable voice quality** (Economy/Standard/High/HD, #356/#357); **doorbell live view** talk, listen, collapsible event table (#354/#355) | Card, backend | `v3.0.0-rc.2` | ✅ Done `v3.0.0-rc.2` |
| **P3 – Messenger** | **Idea: remaining-time bar while recording voice** – computed from the messenger's exact upload limit and chosen quality level; orange from ~75 %, red at 10–15 % left. Same size indicator for images/files | Card | `v3.0.0-rc.3` | ✅ Done `v3.0.0-rc.3` |
| **P2 – Messenger** | **Message menu** (⋯, copy, transcript/arrival out of the bubble, #360/#362); **remaining-time bar + size indicator**, Matrix server limit, quality levels measured (#361/#364); wiki tests in CI (#363/#365) | Card, backend, CI | `v3.0.0-rc.3` | ✅ Done `v3.0.0-rc.3` |
| **P2 – Quality** | **“Report a bug”** with preview, redaction, GitHub handover, per log entry (#366/#367); **“On all HA pages”** as a dialog with “Open” (#368/#369) | Card, backend, wiki | `v3.0.0-rc.4` | ✅ Done `v3.0.0-rc.4` |
| **P2 – Quality** | iPhone test rc.4 (#370/#371): **Help & contact** instead of report links in logs; remaining-time bar from measured data rate; round close buttons | Card, wiki | `v3.0.0-rc.5` | ✅ Done `v3.0.0-rc.5` |
| **P1 – Doorbell** | **Autonomous door assistant**: mode off/assisted/autonomous, customizable conversation with flow editor and test run, notification after every answer, Eufy talkback (stereo 64k), never opens automatically (#373–#380) | Backend, card, concept | `v3.0.0-rc.6` | ✅ Done `v3.0.0-rc.6` |
| **P1 – Doorbell** | Door assistant: hardware acceptance on the T8200 (20 runs, go/no-go thresholds from the concept) | Test | after first releases | ⏳ Open |
| **P3 – Doorbell** | Door assistant idea: Presence: nobody home → “leave a message?”, voice message to phone (Top 3) | Idea | rc.7 | ✅ Done `v3.0.0-rc.7` |
| **P3 – Doorbell** | Door assistant idea: Quick replies in push (coming / please leave it / come back tomorrow) → spoken at once (Top 3) | Idea | after 1.0.0 | 💡 after 1.0.0 |
| **P3 – Doorbell** | Door assistant idea: Known faces (camera/Frigate) → personal greeting without “who is there?” (Top 3) | Idea | after 1.0.0 | ✅ Done `v1.1.0-beta.8` |
| **P3 – Doorbell** | Door assistant idea: Expected parcels from tracking → matching drop-off prompt, unknown ones more cautious | Idea | after 1.0.0 | 💡 after 1.0.0 |
| **P3 – Doorbell** | Door assistant idea: One-sentence visit summary in the log, optionally with photo | Idea | after 1.0.0 | 💡 after 1.0.0 |
| **P3 – Doorbell** | Door assistant idea: Politely decline door-to-door sales, warn about tradesmen without appointment | Idea | after 1.0.0 | 💡 after 1.0.0 |
| **P3 – Doorbell** | Door assistant idea: Night/quiet mode: no speech, light on, silent notice | Idea | after 1.0.0 | 💡 after 1.0.0 |
| **P3 – Doorbell** | Door assistant idea: More languages after English (FR, TR, PL …) depending on pipeline | Idea | after 1.0.0 | 💡 after 1.0.0 |
| **P3 – Doorbell** | Door assistant idea: Voice, formal/informal and greeting variants per flow | Idea | after 1.0.0 | 💡 after 1.0.0 |
| **P3 – Doorbell** | Door assistant idea: Optional AI free text instead of keywords (conversation pipeline picks the step, flow stays the limit) | Idea | after 1.0.0 | 💡 after 1.0.0 |
| **P3 – Calls** | Browser Mod optional: link a station to a Browser Mod browser → on call/doorbell/door-assistant prompt turn screen on + navigate to CA view, then back (no dependency). Done including the assignment in the card and the QR doorbell (#596), test on a real tablet pending | Claude | after #395 | ✅ Done `v1.1.0-beta.6` |
| **P2 – Doorbell** | Door assistant repeats the last sentence on “pardon?”/not understood, in English for English speakers (#382 ff.) | Codex | rc.7 | ✅ Done `v3.0.0-rc.7` |
| **P2 – Card** | Sort and hide navigation tabs via drag & drop/long press, per user (#395) | Codex | rc.7 | ✅ Done `v3.0.0-rc.7` |
| **P2 – Options** | Calmer options menu: only active parts as text (#398) | Codex | rc.7 | ✅ Done `v3.0.0-rc.7` |
| **P2 – Options** | Fix: options under “Advanced” were not saved (#399) | Codex | rc.7 | ✅ Done `v3.0.0-rc.7` |
| **P2 – Cleanup** | Removed stale/duplicate “mute” switches on the hub, duplicate names get a short ID (#401) | Codex | rc.7 | ✅ Done `v3.0.0-rc.7` |
| **P2 – Docs** | Local transcription (Whisper/Wyoming) documented, engines labelled local/cloud (#402) | Codex | rc.7 | ✅ Done `v3.0.0-rc.7` |
| **P1 – Security** | Security concept before 1.0.0: SECURITY.md (reporting), threat model, CI scans (CodeQL/Bandit/pip-audit), secret scanning+Dependabot, audit of all WS/HTTP endpoints, tests per finding | Codex | before 01.01. | ✅ Done `v1.0.0-rc.2` (#411, #415–#419; external review tracked separately) |
| **P1** | Version numbers restarted at 1.0.0 (old releases/tags backed up and removed, changelog in docs/archive) | Maintainer 20.12. | `v1.0.0-rc.1` | ✅ Done |
| **P2** | Quick replies in the doorbell push (#391) | Maintainer | `v1.0.0-rc.1` | ✅ Done |
| **P1 – Security** | External security check by a reviewer with their own AI (report findings privately) | Maintainer 20.12. | after 1.0.0 | ⏳ Open, to be done later |
| **P2 – Marketing** | Announcement "version numbers restarted at 1.0.0" (Discussion/pinned issue, note to fork @DIAZGZA: Sync fork is enough) – text ready | Maintainer 20.12. | Jan 1, 2027 with stable 1.0.0 | ⏳ Open |
| **P2 – Design** | All chats (messenger tabs + call chat) in a WhatsApp-like style: bubbles left/right, ticks, time inside the bubble, header with avatar, input bar at the bottom, chat list with preview – no third-party logo/name/pattern/colours, colours from the HA theme | Maintainer 20.12. | after the maintainer's screenshots, Codex (label karte) | ⏳ Waiting for screenshots |
| **P2 – Calls** | **Quiet mode per station (no ringtone/announcement/push sound) with duration, also for do-not-disturb; switch + service `chatassistant.set_quiet`** | Calls | – | ✅ Done `v2.31.0` |
| **P2 – Calls** | **Mute contacts and messenger chats (8 h/1 week/always), 🔕 in the list, per user** | Calls/Messenger | `v2.35.5` | ✅ Done `v2.35.5` |
| **P3 – Calls** | **House conference: turn down/mute a participant for me, host "mute everyone else"** | Conference | `v2.35.5` | ✅ Done `v2.35.5` |
| **P2 – Video** | **Face effects for kids like FaceTime (masks, reindeer antlers, hats, glasses that follow the head); local in the browser with MediaPipe Face Landmarker, no cloud** | Idea 12/3 | `v2.38.0` | ✅ Done `v2.38.0` |
| **P3 – Messenger** | **Message archive in its own SQLite database (unlimited history, search, WhatsApp export import)** | Optional under *Privacy* + WhatsApp `.txt`/`.zip` import | `v2.43.0` | ✅ Done `v2.43.0` |
| **P3 – Messenger** | **Discord bot module** | Own module through a Discord bot (alternative to the Matrix bridge) | – | ✅ Done `v2.19.0` |
| **P3 – Alexa** | **Alexa/Echo as a voice front end for ChatAssistant, later optionally an Echo Show picture** | Native request/response through an Alexa custom skill; Alexa routines/webhooks only for fixed actions. No access to the continuous Echo microphone or camera stream; Echo Show as a display is a separate stage. Details below | – | ⏸️ On hold |
| **P2 – Feature** | **Friends list: save external partners and call them again** | Stage 1 (friends by invite code, personal/shared, any number of remote partners), stage 2 (room friends), stage 3 (friends in the house conference), stage 4 (QR code), chat/subtitles for guests and invite feedback done (details section 12) | `v2.18.1` | ✅ Done |
| **P2 – Feature** | **Version notice between connection partners** | Subtle notice when a friend, room partner or station runs a different version; critical only when the protocol does not match. Plus “reload page” when the card in the browser is older than the integration. 12/05 | `v2.49.0` | ✅ Done `v2.49.0` |
| **P2 – Chat** | **Emoji reactions on messages (like WhatsApp)** | Tap/long-press a message → emoji bar, reaction below the bubble; emoji picker while typing. 12/05 | `v2.50.0` | ✅ Done `v2.50.0` |
| **P2 – Chat** | **Typed or spoken visible** | Icon on the bubble: typed or dictated/spoken. 12/05 | `v2.50.0` | ✅ Done `v2.50.0` |
| **P2 – Chat** | **Live status "typing …" / "speaking …"** | Typing indicator and notice while dictating or recording. 12/05 | `v2.50.0` | ✅ Done `v2.50.0` |
| **P2 – Chat** | **Live camera pictures in chat** | Take a photo with the camera and send it; optionally share an HA camera snapshot. 12/05 | `v2.50.0` | ✅ Done `v2.50.0` |
| **P2 – Design** | **Phone: tabs in one row, one ⋮ per contact row** | Tabs wrapped into two rows, contact rows had four buttons and cut names. | 12/05 | `v2.50.1` | ✅ Done `v2.50.1` |
| **P1 – Bug** | **Mini window: buttons did nothing** | ✕ did not close the chat, hang up/mute had no effect (bug since 2.36.0). | 12/06 | `v2.50.2` | ✅ Done `v2.50.2` |
| **P2 – Design** | **Chat input row like WhatsApp** | + menu, rounded field with emoji, camera, one mic/send button. | 12/06 | `v2.50.3` | ✅ Done `v2.50.3` |
| **P2 – Chat** | **Context menu per message** | Long press / right click: reactions, reply, copy, forward, save, info, delete; stage 2 edit/delete for everyone; stage 3 read aloud on Echo, save as to-do/note, translate. | 12/06 | `v2.51.0` | ✅ Done: stage 1 `v2.51.0`, stage 2 `v2.52.0`, stage 3 `v2.53.0` |
| **P2 – Design** | **Compact chat header** | Empty block above the chat and a separate title row with ✕ took much space; now one row ← name · encrypted. | 12/06 | `v2.51.1` | ✅ Done `v2.51.1` |
| **P2 – Design** | Settings: move "Customize navigation" behind a button (row like Do not disturb/Silent, list in a dialog) | Maintainer 20.12. | Codex | ✅ Done `v1.0.0-rc.3` |
| **P3 – Tests** | UI tests (Chromium): `assertSettingsTab` does not know the admin tab "Doorbell", 4 settings tests fail | PR #423 | Codex | ✅ Done `v1.0.0-rc.4` |
| **P1 – Bug** | Door assistant stops after ~1.3 s on a real (Eufy) ring: rejected talkback stop hid the cause | #424 / PR #425 | Codex | ✅ Done `v1.0.0-rc.4` (device test pending) |
| **P1 – Bug** | Door assistant (Eufy): talkback stops after <1 s, choppy speech, wrap-up timeout | #426 / PR #427 | Codex | ✅ Done `v1.0.0-rc.5` (device test pending) |
| **P1 – Bug** | Door assistant (Eufy): choppy speech – new audio default + test service without ringing | #428 / PR #429 | Codex | ✅ Done `v1.0.0-rc.6` (listening test pending) |
| **P1 – Bug** | Door assistant (Eufy): middle of announcement still choppy – configurable test service + 3 variants | #430 / PR #431 | Codex | ✅ Done `v1.0.0-rc.7` (listening test pending) |
| **P1 – Bug** | Door assistant (Eufy): new audio default from listening test (stereo, 16 kbit/s, prebuffer 6, pace 0.9) | #432 / PR #433 | Codex | ✅ Done `v1.0.0-rc.8` (fine-tuning pending) |
| **P2 – Setup** | **Add the card to a dashboard automatically** | During installation (and later in the options) ask whether the card should go into a dashboard: pick dashboard and view, or create an own "ChatAssistant" dashboard. UI-mode dashboards only. | 12/06 | `v2.54.0` | ✅ Done `v2.54.0` |
| **P2 – Setup** | **Apps via Docker on another machine** | `docker/docker-compose.yml` for phone, Signal, WAHA plus wiki guide. | 12/06 | `v2.54.1` | ✅ Done `v2.54.1` |
| **P2 – Doorbell** | **Overlay on all HA pages** | Per-device opt-in starts the station without a card; camera fallback (Copilot). | 12/06 | `v2.55.0` | ✅ Done `v2.55.0` |
| **P1 – Doorbell** | **Overlay without card: fresh HA data, page switch as before** | Review findings on v2.55.0. | 12/06 | `v2.55.1` | ✅ Done `v2.55.1` |
| **P1 – Setup** | **Own /chatassistant dashboard vanished from the sidebar** | Own page now /chatassistant-app, removes only its own panel. | 12/06 | `v2.55.2` | ✅ Done `v2.55.2` |
| **P2 – Doorbell** | **Push to phones when no HA page is open** | Per-profile Companion-app targets, event picture, live camera, time-sensitive, optional "Open door" with unlock. | 12/06 | `v2.56.0` | ✅ Done `v2.56.0` |
| **P1 – Messengers** | **Unread counts came back after reload, chat did not open at the end** | Local read markers without read receipts; tab jumps to newest message, scroll survives re-render. | 12/06 | `v2.56.1` | ✅ Done `v2.56.1` |
| **P2 – Messengers** | **Read aloud: unread chats and single long messages** | Button in header and per chat, 🔊 on long messages; HA TTS in browser or on Echo/speaker; marks read afterwards. Concept 12/06. | 12/06 | `v2.57.0` | ✅ Done `v2.57.0` |
| **P3 – Messengers** | **Read aloud on Echo/speakers, service for automations, local voice (Piper)** | Output choice in the reader, chatassistant.read_unread, settings (limit, sender, voice). | 12/06 | `v2.58.0` | ✅ Done `v2.58.0` |
| **P2 – Messengers** | **Read aloud easier to hit on phones** | Long press a message = read aloud, finger-sized 🔊 (44 px). Request 12/06. | 12/06 | `v2.58.1` | ✅ Done `v2.58.1` |
| **P2 – Messengers** | **Long press: menu read aloud + copy** | Copying was impossible on phones with 2.58.1; menu instead of reading directly. Request 12/06. | 12/06 | `v2.58.2` | ✅ Done `v2.58.2` |
| **P1 – Messengers** | **Reading aloud stops at once after the first time** | Silent iOS unlock clip fired "ended" and stopped reading. Report 12/06. | 12/06 | `v2.58.3` | ✅ Done `v2.58.3` |
| **P2 – Landline** | **Fritz events without `line` for a single line** | Same event format as before multiple lines; fritz_unreachable test stable again. | 12/06 | `v2.58.4` | ✅ Done `v2.58.4` |
| **P3 – Design** | **House conference/broadcast without icon on iPhone** | Icons small above the title instead of hidden when narrow. Report 12/06. | 12/06 | `v2.58.5` | ✅ Done `v2.58.5` |
| **P1 – Calls** | **Call survives Wi-Fi ↔ mobile switch** | Today: "failed" hangs up at once, no ICE restart, server grace only 5 s; the Companion app may reload on URL change. Plan: ICE restart with reconnect notice, 30 s grace, network change detection. Report 12/06. | 12/06 | `v2.59.0` | ✅ Done `v2.59.0` |
| **P3 – Design** | **Home: "Last protocol" at the very bottom** | Below stations and friends instead of in between. Request 12/06. | 12/06 | `v2.60.0` | ✅ Done `v2.60.0` |
| **P2 – Feature** | **Test transcription in the settings** | Speak or type, switch between up to 3 people, save as protocol and evaluate (ws transcript/save_test). Request 12/06. | 12/06 | `v2.60.0` | ✅ Done `v2.60.0` |
| **P2 – Feature** | **Protocol → Brainstorm** | AI extracts lists (tasks, ideas, shopping, appointments) from a protocol with a category suggestion from the real Brainstorm categories, due date, person, priority; pick with checkboxes, then send to Brainstorm in one go (add_idea, source = protocol). Plan 12/06; Keep asks for the category (✨ automatic). | 12/06 | 12/06 | ✅ Done `v2.61.0` |
| **P2 – Improvement** | **Brainstorm as option in the AI choice** | Option next to Summary/Custom question instead of a separate button; unsure categories → Inbox with highlighted selector. Requested 12/06. | 12/06 | 12/06 | ✅ Done `v2.61.1` |
| **P2 – Bug** | **Device menu behind button bar** | During calls the mic/camera/speaker menu sat behind the “More” row (fixed height, z-index 8 < 10); now above the top visible bar. Reported 12/06. | 12/06 | 12/06 | ✅ Done `v2.61.2` |
| **P3 – Bug** | **Rename button oval** | Check button next to the device name was oval (generic button rule: min-height 40px + padding); now 36×36, field same height. Reported 12/06. | 12/06 | 12/06 | ✅ Done `v2.61.3` |
| **P3 – Feature** | **Protocol → Brainstorm automatic** | Create suggestions in the background after each saved conversation and push “3 tasks found”; nothing is added before confirming. | 12/06 | – | ✅ Done `v2.72.0` |
| **P3 – Feature** | **Keep live during a call** | While a call is transcribed, show detected tasks/shopping items as chips; one tap sends them to Brainstorm. | 12/06 | – | ❌ Dropped (12/13, Maintainer) |
| **P3 – Feature** | **Weekly review from protocols** | Weekly AI summary of all conversations with open points, checked against Brainstorm (done, missing). | 12/06 | – | ✅ Done `v2.64.0` → C5 |

---

### Planned Alexa/Echo voice integration

**Goal:** Echo devices can serve as a voice interface without becoming a second
ChatAssistant station with its own live WebRTC.

1. **Alexa custom skill as the main entry**
   - Example: "Alexa, ask ChatAssistant …" or "Alexa, tell ChatAssistant …".
   - Alexa recognises the speech and passes the intent or recognised text to an
     authenticated ChatAssistant/HA endpoint.
   - ChatAssistant returns a short answer; Alexa speaks it.
   - Long answers are confirmed briefly and then delivered via HA push, chat or
     Echo announcement, so Alexa skill timeouts are not exceeded.
2. **Alexa routine for fixed commands**
   - Reliable alternative for actions like "Call living room", "Door status" or
     "Turn on do not disturb".
   - The routine calls Home Assistant or a narrowly scoped webhook; less flexible
     than the custom skill, but fast and without free AI conversation.
3. **Echo Show / picture**
   - Only as a later, separate stage. A call picture through an Alexa camera/display
     interface or APL is different from the voice skill and must not be confused
     with access to the Echo camera.

**Technical limits:**

- Amazon provides the Echo microphone stream neither for continuous
  transcription nor as a generic SIP/WebRTC input.
- Continuous "let the Echo listen in" or automatic transcription of arbitrary
  Echo conversations is therefore not a realistic integration goal.
- Amazon smart home skills suit device commands, custom skills real voice
  dialogues. Terms and permissions must be handled separately.
- Account linking, signature verification, user mapping, rate limits, data
  minimisation and a time-limited endpoint are mandatory.
- Sensitive content and personal data must not pass through Amazon and external
  AI services unchecked; the production flow needs a clear consent and data-path
  display.

---

## 💡 Unique selling ideas (2026-12-15)

Ideas for what makes ChatAssistant unique. Recommended for the marketing launch: 1 and 6.

| No. | Idea | Description | Status |
| :--- | :--- | :--- | :--- |
| 1 | **The house as a chat partner** | Ask in the family chat (WhatsApp/Signal/Telegram/Xplora watch) "Is the front door locked?" or "Kids' room light off", HA answers right there | 💡 Idea |
| 2 | **Kids' watch as a family member** | "I'm home" on the watch: Echo greets, parents get a chat message; if it doesn't arrive by the expected time, a gentle check-in | ✅ Done `v3.0.0-beta.6` |
| 3 | **One message, the right channel** | "Tell the kids dinner is ready" goes to Echo, watch, phone or Fire TV depending on presence and quiet hours | 💡 Idea |
| 4 | **Grow the house-to-house network** | Grandma's doorbell rings through, shared shopping lists across homes, emergency button for elderly relatives | 💡 Idea |
| 5 | **Conversation memory** | Ask about transcripts and chats ("What did the plumber say?"), send dates/tasks to Brainstorm or the calendar on request. Questions across all transcripts: answers link to the transcript, own ones only, off by default (Yogurt research 24 Dec) | 💡 Idea |
| 6 | **Voice message without a phone** | Say "Send Dad a voice message" to a LibreEcho/Assist speaker or wall tablet → real voice as a WhatsApp/Signal voice message; standard Echos send text only (Amazon does not release the recording); replies are read aloud. Also: optionally send text spoken to a standard Echo as a voice message with a synthetic voice; play received voice messages with the real voice on a HomePod or Google speaker (still to be tested). First a short trial whether the LibreEcho gives us the recording | 💡 Idea |
| 7 | **Family daily recap** | Evening summary in the chat: who was home when, missed calls, unread watch messages, doorbell rings | 💡 Idea |
| 8 | **Everything local (marketing)** | Chats, calls and transcripts stay in your own HA – highlight as a selling point for families | 💡 Idea |
| 9 | **Friend QR: scanner in every browser** | Bundled scan library (e.g. jsQR) as a fallback without BarcodeDetector, so "Scan QR code" also shows on iPhone/iPad/PC; also read the code from an uploaded image (photo/screenshot) (12/17, Maintainer) | ✅ Done `v3.0.0-beta.4` |
| 10 | **Friend QR as a link** | The QR code holds a link that opens the friend's HA app directly in "Accept invitation" with the code filled in (iPhone camera is enough) | ✅ Done `v3.0.0-beta.4` |

---

## 🤝 Second developer Codex (since 12/08/2026)

Split: Claude plans, builds the card, reviews, merges and releases. Codex builds packages from issues (label `codex`), tests, reviews and researches – in its own clone, branch `codex/<topic>`, delivered as PRs only. Rules: [`AGENTS.md`](AGENTS.md). Card only with label `karte` (at most one open). The quiet days before each train also apply to Codex merges.

| ID | Priority | When | Task | Description | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| C0 | **P1 – Process** | 12/08 | **Set up Codex** | AGENTS.md, clone, labels `codex`/`karte`, release skill checks open Codex PRs | ✅ Done |
| C1 | **P1 – Review** | Train 1 | **Review since v2.61.17** | [#1](https://github.com/nukleuz80/ha_chatassistant/issues/1), findings only | ✅ Done `v2.63.4` (card); backend → [#8](https://github.com/nukleuz80/ha_chatassistant/issues/8) |
| C2 | **P1 – Fix** | Train 1 | **Log review (D4)** | [#2](https://github.com/nukleuz80/ha_chatassistant/issues/2), findings only, no errors | ✅ Done |
| C3 | **P2 – Test** | Train 1 | **Stabilise read_aloud test** | [#3](https://github.com/nukleuz80/ha_chatassistant/issues/3) | ✅ Done `v2.63.5` |
| C4 | **P2 – Test** | Train 2 | **UI tests with image diff (E1h)** | [#4](https://github.com/nukleuz80/ha_chatassistant/issues/4), `tests/ui` | ✅ Done `v2.63.7` |
| C5 | **P3 – Feature** | Train 2 | **Weekly review from transcripts** | [#5](https://github.com/nukleuz80/ha_chatassistant/issues/5), backend + tests, off by default | ✅ Done `v2.64.0` |
| C6 | **P1 – Research** | Train 2 | **R1–R3 messenger research** | [#6](https://github.com/nukleuz80/ha_chatassistant/issues/6), `docs/MESSENGER_FEATURES.md` | ✅ Done `v2.63.6` |
| C7 | **P1 – Privacy** | Train 2 | **Never show/log friends' Nabu Casa URL** | [#7](https://github.com/nukleuz80/ha_chatassistant/issues/7), remaining check after v2.35.0 | ✅ Done `v2.63.6` |
| C8 | **P2 – Privacy** | Train 3 | **Harden AI analysis** | From the Codex review of PR #14: keep transcript text out of agent debug logs, enforce an agent without tools (Assist) – for summaries and the weekly review | ✅ Done `v2.69.0` |
| C9 | **P1 – Doorbell** | Train 2 | **Make rings traceable** | Trigger 12/09 17:48: no call because no station was connected; afterwards impossible to tell whether the push went out. Logbook entry per ring (push sent/failed, number of open stations) + service `chatassistant.test_doorbell` | ✅ Done `v2.64.1` |

## 🧭 Market readiness & messenger parity (plan 12/06/2026)

Goal: market-ready with the 01/11/2027 train (since 12/07 release trains instead of a feature freeze: changes any time as pre-release, stable every other Monday, three quiet days before with fixes only), from 2027 all known messenger features, locally. Local first; features that send data out stay off until enabled – each user is responsible for that. Full plan with gap analysis and architecture proposal: [`docs/PLAN_marktreife_messenger.md`](docs/PLAN_marktreife_messenger.md).

| ID | Priority | When | Task | Description | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Z1 | **P1 – Release** | 12/14 | **Train 1 stable** | Current state goes stable (candidate `v2.75.1`, Maintainer decides): G3, settings tabs, messenger features F8–F14, Bronze quality, December fixes; quiet from 12/11 | 🔵 Running |
| Z2 | **P1 – Release** | 12/28 | **Train 2 stable** | Small features chosen by Maintainer (G1 optional), docs quick-start walkthrough, R2 rest; go2rtc timeout (`v2.63.3`) and muting (`v2.35.5`) already shipped; quiet from 12/25 | 🟡 Planned |
| Z3 | **P1 – Release** | 01/11/2027 | **Train 3 stable + marketing start** | Publish marketing pack D18, D19 review, E1 on a branch; quiet from 01/08 | 🟡 Planned |
| Z4 | **P2 – Release** | 01/25/2027 | **Train 4 stable** | First E1 parts if green; quiet from 01/22 | 🟡 Planned |
| D1 | **P1 – Test** | KW50 | **Fix failing legacy tests** | Repair or justify removing archive, privacy_v3, mutes_conf, presence | ✅ Done (12/06: test bugs, all 127 green) |
| D1b | **P2 – Test** | KW50 | **Fix chat E2EE node test** | tests/test_chat_e2ee.js expects the old _chatDrawerHtml layout; repair or justify removal | ✅ Done (12/06: title changed in v2.51.1, node tests now run with pytest) |
| D2 | **P1 – Fix** | KW50 | **Close open review findings** | CGNAT buffering, time-limited TURN credentials, validate remote_provider | ✅ Done `v2.61.4` (old findings hold; gap: polled signals unchecked) |
| D3 | **P1 – Test** | KW50 | **Device test round** | Android/iPhone app, Firefox, wall tablet: call, conference, messenger, transcription; findings as rows; checklist: [`docs/GERAETETEST.md`](docs/GERAETETEST.md) | 🔵 Running (until 12/13; checklist in docs/GERAETETEST.md since 12/11) |
| D4 | **P2 – Fix** | KW50 | **Log review on live HA** | Collect and fix a week of integration warnings | 🔵 Running until 12/14; second round 12/11: log messages cleaned up (`v2.65.3`) |
| D4b | **P1 – Fix** | KW50 | **Conference invite invisible without card** | Found during G3: dialogs and notices of the call engine went to a hidden slot on pages without a card | ✅ Done `v2.62.2` |
| D5 | **P2 – Fix** | KW50 | **Preselect AI assistant** | Protocol dialog preselects the configured agent; explain dead agents clearly | ✅ Done `v2.61.6` |
| D6 | **P1 – Polish** | KW51 | **Check setup from scratch** | Fresh install on test HA, rename/explain every unclear step | ✅ Done `v2.61.10` |
| D6b | **P2 – Polish** | KW51 | **AI assistant in its own options step** | Picker sits under "Remote link" today; belongs with transcripts/AI (transcription or its own "AI assistant" step) | ✅ Done `v2.61.7` |
| D7 | **P2 – Polish** | KW51 | **Complete translations (backend)** | Translate hard-coded backend texts, card errors in system language | ✅ Done `v2.61.8` |
| D7b | **P2 – Polish** | KW51/2027 | **Translatable card** | The card (~19,000 lines) is German only with no translation system; move texts into a DE/EN table chosen by hass.locale; several hundred texts | ✅ Done `v2.61.9` (about 1,200 texts, caT() + caEnTexts table); remaining texts completed `v2.65.4` |
| D8 | **P1 – Privacy** | KW51 | **Explain privacy switches** | Every feature that sends data out: off by default, one sentence on what leaves the house | ✅ Done `v2.61.11` |
| D9 | **P2 – Fix** | KW51 | **Card performance** | Measure load time on tablet/phone, lighten chat list/gallery | ✅ Done `v2.61.12`, `v2.61.13` |
| D10 | **P3 – Polish** | KW51 | **Accessibility** | Keyboard, focus, aria labels, contrast light/dark | ✅ Done `v2.61.14` |
| D12 | **P1 – Docs** | KW52 | **Restructure README** | What, for whom, three key benefits, screenshots, install, privacy (DE/EN) | ✅ Done `v2.61.15` |
| D13 | **P2 – Docs** | KW52 | **Update wiki** | Messenger, protocols, friends, landline, doorbell up to v2.6x | ✅ Done `v2.61.16` |
| D14 | **P2 – Docs** | KW52 | **Screenshots & GIFs** | Light/dark, phone/tablet; videos only after asking | ✅ Done `v2.61.17` |
| D16 | **P2 – Plan** | KW52 | **A0: define module split** | Split for the refactor (plan section 5) as a document | ✅ Done `v2.61.19` |
| D17 | **P1 – Release** | Z1 | **Release candidate** | Tag RC, watch a week on live HA | 🔵 Belongs to Z1: candidate now `v2.75.1` (`v2.62.0` was the first RC); record version, watch period and open P1/P2 findings before going stable |
| D18 | **P1 – Marketing** | KW53 | **Marketing kit** | Short text, feature list, “local not cloud”, channels (forum, Reddit, simon42, YouTube) | ✅ Done (`docs/marketing.md`, copy page `/local/chatassistant_marketing/`) |
| D19 | **P2 – Plan** | KW53 | **Year review & January plan** | Carry open items into the January plan | 🟡 Planned |
| D21 | **P1 – Test** | KW51 | **CI green again** | Hassfest (after_dependencies, HTML in strings) and 7 failing HA tests on main; agent2 #114 | ✅ Done `v2.74.0` |
| Q1 | **P1 – Quality** | KW51 | **Plan the Integration Quality Scale** | Check Bronze/Silver/Gold/Platinum from https://www.home-assistant.io/docs/quality_scale/ against the code, `quality_scale.yaml`, order of work; plan by Codex | 🟠 Bronze plan `v2.74.0` (agent2 #122), full plan Codex #121 (merged); Bronze ✅ complete `v2.75.1`; Silver open |
| Q2 | **P1 – Quality** | KW51–KW52 | **Implement the Silver tier** | 7 open Silver rules in small pieces: Codex #193 measure coverage, #194 settings docs, #195 entities offline/unknown + `PARALLEL_UPDATES`, #196 action errors, then coverage packages; agent2 #197/#198 unloading, #199 log on outage/recovery, #200–#202 reauthentication per adapter; sign-off (yaml, 95 % gate in CI) by Claude | 🟠 12/14: #193–#202 merged (`v2.76.0-beta.2`); coverage packages #211–#216 merged, the 6 bugs they found fixed (`v2.76.0-beta.7`); open: sign-off |
| Q3 | **P2 – Quality** | KW51 | **Start Gold tier** | Silver evidence in quality_scale.yaml (#279), Gold docs (#280), entity categories/classes + translated errors (#281); plus backup archive (#282), pinned WAHA (#283), friend QR in every browser + image upload + link (#284) | ✅ Done `v3.0.0-beta.4` (95 % coverage open, #279) |
| X1 | **P2 – Independence** | from week 1 | **Xplora without a third-party integration** | Core Xplora features (read/send/delete chat, voice messages, location history, school times/alarms, contacts) built into ChatAssistant instead of going through `xplora_watch`; plan to follow | 🔵 Idea 12/14 (Maintainer), plan open |
| X2 | **P1 – Bug** | now | **Xplora voice messages arrive on the watch** | Watch plays only AMR, HA's FFmpeg cannot encode AMR → card converts the recording itself (opencore-amr worker) | ✅ Done `v2.76.0-beta.8` |
| X3 | **P1 – Feature** | week 51 | **Xplora: unread counter and notifications** | Counter on the tab and per watch, push to the phone with a reply action, optional Echo announcement (Codex #230, PR #232) | ✅ Done `v2.76.0-beta.8` |
| X4 | **P2 – Usability** | week 51 | **Xplora: quick texts as pop-up** | Quick texts no longer fixed below the chat but as a pop-up at the message field (Codex #231, after #230) | ✅ Done `v2.76.0-beta.9` (PR #234) |
| X5 | **P2 – Usability** | week 51 | **Xplora: banner and tab signal on new message** | Banner "New message from …" opens the chat, tab pulses, dot in the header (Codex #233, after #231) | ✅ Done `v2.76.0-beta.10` (PR #235) |
| X6 | **P2 – Bug** | week 51 | **Transcripts tab counts only new transcripts** | Number in brackets never went away (counted all); now only new since last visit, read mark in the HA profile | ✅ Done `v2.77.0-beta.2` |
| R1 | **P1 – Research** | KW51 | **Research WhatsApp** | Feature list from blog/help 2024–2026: we can / gateway can / impossible | ✅ Done `v2.63.6` → C6, [`docs/MESSENGER_FEATURES.md`](docs/MESSENGER_FEATURES.md) |
| R2 | **P1 – Research** | KW51 | **Research WAHA engines** | WEBJS/NOWEB/GOWS vs. the list; engine recommendation | ✅ Done (12/13, #150): recommend GOWS as default, WEBJS/NOWEB as fallback; reasoning, sources and test plan in `docs/MESSENGER_FEATURES.md`. Open: runtime proof on the test HA |
| R3 | **P1 – Research** | KW51 | **Research Telegram/Signal/Discord/Matrix** | One column each in docs/MESSENGER_FEATURES.md | ✅ Done `v2.63.6` → C6 |
| R4 | **P2 – Research** | KW52 | **Comparable projects** | Beeper/mautrix, Ferdium: approaches and positioning | ✅ Done (docs, 12/10) |
| R5 | **P1 – Research** | KW52 | **Rate the gaps** | Benefit, effort, privacy, feasibility per gateway → P1–P4 | ✅ Done (docs, 12/10) |
| R6 | **P2 – Research** | KW52 | **Tidy the backlog** | Merge duplicates, close stale items | ✅ Done 12/13 (proposal from docs/BACKLOG_AUFRAEUMEN.md applied) |
| E1a | **P1 – Architecture** | Jan 2027 | **Build step for the card** | frontend/src + esbuild → single cards/chatassistant-card.js, bundle committed, test checks sync | 🟡 Planned |
| E1b | **P1 – Architecture** | Jan 2027 | **Split the card (one class per version)** | WebRTC, signaling, transcription, phone, dock, messenger, panel, dialogs, styles; behaviour unchanged | 🟡 Planned |
| E1c | **P1 – Architecture** | Jan 2027 | **Messenger capability flags** | MessengerModule.capabilities (reactions, edit, delete_all, typing, polls, location …), card shows accordingly | ✅ Done `v2.68.0` |
| E1d | **P1 – Architecture** | Jan 2027 | **Shared message model** | dataclass in messenger/base.py with reactions, edited, deleted, reply, forward, media, location | ✅ Done `v2.68.0` |
| E1e | **P2 – Architecture** | Jan 2027 | **Split session_manager** | stations, calls, conference, transcript_manager, remote_link (composition) | 🟡 Planned |
| E1f | **P2 – Architecture** | Jan 2027 | **Split websocket.py by area** | ws_calls, ws_transcripts, ws_friends, ws_settings | ✅ Done `v2.76.0-beta.1` |
| E1g | **P3 – Architecture** | Jan 2027 | **Split config_flow** | Options steps by area, shared schemas | 🟡 Planned |
| E1h | **P2 – Test** | Jan 2027 | **UI tests in repo** | Chromium harness to tests/ui, Node tests for card logic | 🔵 Chromium part done `v2.63.7` (C4, tests/ui); open: Node tests for the card modules split out in E1b |
| F1 | **P1 – Messenger** | 2027 · E2 | **Reactions** | Show and set emoji reactions where supported by the gateway | ✅ Done `v2.68.0` |
| F2 | **P1 – Messenger** | 2027 · E2 | **Typing & online** | Typing indicator and online/last seen | ✅ Done `v2.68.0` |
| F3 | **P1 – Messenger** | 2027 · E2 | **Edit** | Show “edited”, edit own messages | ✅ Done `v2.68.0` |
| F4 | **P1 – Messenger** | 2027 · E2 | **Delete for everyone** | Delete for all + show deleted messages | ✅ Done `v2.68.0` |
| F5 | **P1 – Messenger** | 2027 · E2 | **Forward** | Native where supported; across messengers as a new send | ✅ Done `v2.70.0` |
| F6 | **P1 – Messenger** | 2027 · E3 | **Global search** | Across all chats and messengers, tabs messages/media/links/documents, term highlighted, jump to position. Single-chat and archive search exist; acceptance: one search returns hits from several chats and messengers, filters by type and jumps to the spot | ✅ Done `v2.76.0-beta.2` |
| F7 | **P1 – Messenger** | 2027 · E3 | **Chat info page** | Tabs info, media, documents, links, members; mute, pin. Acceptance: bundles existing galleries, mute and pin; members where the module provides them | ✅ Done `v2.76.0-beta.2` |
| F8 | **P2 – Messenger** | 2027 · E4 | **Emoji picker** | Emoji picker in the composer | ✅ Done `v2.73.0` |
| F9 | **P2 – Messenger** | 2027 · E4 | **@Mentions** | Mention in groups and highlight mentions | ✅ Done `v2.73.0` |
| F10 | **P2 – Messenger** | 2027 · E4 | **Drafts** | Keep a draft per chat | ✅ Done `v2.73.0` |
| F11 | **P2 – Messenger** | 2027 · E4 | **Chat list filters** | Unread, groups, favourites | ✅ Done `v2.73.0` |
| F12 | **P2 – Messenger** | 2027 · E3 | **Starred messages** | Star and list (stored locally where the network lacks it) | ✅ Done `v2.74.0` |
| F13 | **P2 – Messenger** | 2027 · E4 | **Link preview** | On send/receive, fetched locally, can be turned off | ✅ Done `v2.75.0` |
| F14 | **P2 – Messenger** | 2027 · E5 | **Location** | Send/show, HA zones (“I’m home”) | ✅ Done `v2.73.0` |
| F15 | **P3 – Messenger** | 2027 · E5 | **Share contact** | vCard from the phonebook | ✅ Done `v2.76.0-beta.2` |
| F16 | **P3 – Messenger** | 2027 · E5 | **Polls** | Create and vote where supported; Discord apps cannot vote | ✅ Done `v2.76.0-beta.2` |
| F17 | **P3 – Messenger** | 2027 · E5 | **Stickers & GIFs** | Send, not only display | ✅ Done `v2.76.0-beta.2` |
| F18 | **P3 – Messenger** | 2027 · E6 | **Manage groups** | Members, admin, description | ✅ Done `v2.76.0-beta.2` |
| F19 | **P3 – Messenger** | 2027 · E6 | **Multi-select** | Delete/forward/copy several messages | ✅ Done `v3.0.0-beta.9` |
| F20 | **P4 – Messenger** | 2027 · E7 | **Disappearing / view once** | Where the network supports it | ✅ Done `v1.1.0-rc.5` (Telegram, Signal; not possible with the WhatsApp gateway) |
| F21 | **P4 – Messenger** | 2027 · E7 | **Status/stories, channels** | Low value in a smart home | ✅ Done `v1.1.0-rc.5` (WhatsApp, Telegram; channels as a filter) |
| F22 | **P4 – Messenger** | 2027 · E6 | **Member tags & group events** | WhatsApp news Jan 2026 | ✅ Done `v3.0.0-beta.9`, WhatsApp tag fixed in `v1.1.0-rc.5` |
| F23 | **P4 – Messenger** | 2027 · E7 | **Calls via messengers** | Only where locally feasible | ✅ Done `v1.1.0-rc.5` (show and decline; no gateway allows answering) |
| G1 | **P2 – Calls** | Z2 optional | **Reachable on every HA page: basics** | Idea 12/07: doorbell switch becomes “On all HA pages” with checkboxes (doorbell/calls/landline/conference/messages), station without visiting the card, unlock ringtone on first tap. Concept [`docs/PLAN_ueberall_erreichbar.md`](docs/PLAN_ueberall_erreichbar.md) (German) | ✅ Done `v2.75.2` |
| G2 | **P2 – Calls** | 2027 | **Reachable: one tab takes over** | navigator.locks + BroadcastChannel against double ringing in several tabs; browser notification and tab title in the background | ✅ Done `v2.76.0-beta.1` |
| G3 | **P2 – Calls** | 2027 | **Ringing overlay like the doorbell** | Ring card in the dock (_renderRing) for call/landline/room, small card top right (default, Maintainer 12/07), full screen selectable per device, quick replies, Esc minimises, HA person picture as avatar (can be turned off per device); engine dialogs/toasts visible on pages without a card (conference invite) | ✅ Done `v2.63.0` |
| G4 | **P3 – Calls** | 2027 | **Reachable: messages, lightweight** | New messages as toast (optional, off by default), setting per device only (Maintainer 12/07), admin switch, only signalling without a card | ✅ Done `v2.76.0-beta.1` |
| G5 | **P3 – Calls** | 2027 | **Screen sharing in calls** | Idea 12/08: share the screen via getDisplayMedia, swap the video track with replaceTrack (check renegotiation for audio-only calls), then back to the camera. Sharing only in desktop browsers, Android/iOS can only view (hide the button there), HTTPS required. Test room, conference and friends too. No remote control of our own, at most a later button that opens RustDesk or similar | ✅ Done `v2.71.0` |
| G6 | **P2 – Doorbell** | Train 3 | **Camera tabs with live view** | Idea Maintainer 12/09: one tab per camera at the top with a camera icon that shows the picture right away like the doorbell overlay (still image first, then live, unlock for doorbells, battery protection via auto stop). Every doorbell and every camera added in the settings gets a tab automatically | ✅ Done `v2.65.0` |
| G7 | **P3 – Calls** | 2027 | **Remote control (remote desktop)** | Wish Maintainer 12/13: go beyond screen sharing (G5, `v2.71.0`) and also control the shared computer (mouse/keyboard), e.g. to help family. A browser cannot inject input into the OS, so this needs a small helper on the target PC (own tool or an existing one such as RustDesk) or an RDP/VNC gateway (e.g. a Guacamole app via ingress in the card). Write a plan, compare options | ⏸️ Deferred (12/13, Maintainer): plan in [`docs/PLAN_remote_desktop_en.md`](docs/PLAN_remote_desktop_en.md), revisit after market readiness |
| K1 | **P1 – Value** | 2027 | **AI door assistant („house secretary“)** | Idea 12/13: when the doorbell rings and nobody answers (or on „AI takes over“), a local HA Assist agent talks to the visitor (parcel? who? what for?), announcing „you are talking to an assistant“. Live transcript + photo as one message in the family messenger (Telegram/WhatsApp/Signal), replies typed in the chat are spoken at the door, take over into a real call any time. Rules: courier → tell drop-off place, known people (face recognition/calendar) → personal, strangers → never reveal whether anyone is home. Off by default, no audio recording without notice. Builds on doorbell, quick replies, transcription, messengers, transcripts | ✅ Done `v3.0.0-beta.7` |
| D20 | **P2 – Polish** | KW51 | **Settings in tabs** | Idea 12/07: card settings in tabs Device / Calls & sound / Friends & remote / Privacy (pill tabs, arrow keys, remembered per device), admin button “Integration settings” | ✅ Done `v2.63.0` |
| – | **P2 – Bug** | Train 2 | **Doorbell: don't drop the go2rtc live view after 8 s** | Eufy needs 6–10 s; HA camera joins after 15 s, first picture wins, a late picture still switches to live | ✅ Done `v2.63.3` |

---

## 🔍 Code review v2.0.1 (2026-11-24) – open findings

Fixed in v2.0.2: options dialog, `dnd` field on registration, sender check for the Telegram door button.

| Prio | Finding | Location | Status |
| :--- | :--- | :--- | :--- |
| **P1 – Security** | XSS: sender name and image URL from room/remote messages unescaped in `innerHTML`; `_escape` does not escape quotes | `chatassistant-card.js:836, 880, 2960` | ✅ Done (v2.2.0) |
| **P1 – Privacy** | Visitor snapshots under `/local/chatassistant/history/` reachable without login, file name = client timestamp | `websocket.py:369-399` | ✅ Done (v2.2.0) |
| **P1 – Security** | Remote endpoint: no IP ban on wrong secret, 500 on non-string secret, active even with `remote_enabled=False`, fields unvalidated | `views.py:26-60` | ✅ Done (v2.2.0) |
| **P1 – Security** | Foreign connection can unregister a station; WS commands trust client `sender_id`/`station_id`; `delete_snapshot` not admin-only | `session_manager.py:693-725`, `websocket.py` | ✅ Done (v2.2.0) |
| **P1 – Bug** | House conference: server/card field names mismatch (`peers`/`existing_peers`, `participants`/`participant_count`, list/dict) | `chatassistant-card.js:147, 1259, 1513`, `session_manager.py:744` | ✅ Done (v2.2.0) |
| **P2 – Bug** | ICE candidates not buffered before `setRemoteDescription`; ring-all call keeps `peerId='all'` | `chatassistant-card.js:642, 1344` | ✅ Done (v2.2.0) |
| **P2 – Bug** | Ring-all: stations stay busy; no ring timeout; `/ca_end` no-op; `_sessions` grows unbounded | `session_manager.py:1287-1304` | ✅ Done (v2.2.0) |
| **P2 – Bug** | `importlib.reload` of all modules on every setup (blocking, swallows errors) | `__init__.py:26-51` | ✅ Done (v2.2.0) |
| **P2 – Bug** | ~~Unload does not remove messenger listeners and stations~~ (v2.1.0/v2.1.1) | `__init__.py:118`, `session_manager.py:230-473` | ✅ Done |
| **P2 – Bug** | Card has no `disconnectedCallback`; no re-register after HA restart | `chatassistant-card.js` | ✅ Done (v2.2.0) |
| **P2 – Bug** | Room client reconnect loop via stale `onclose` | `chatassistant-card.js:326, 419` | ✅ Done (v2.2.0) |
| **P3 – Bug** | Services without schema, `call` service does nothing | `__init__.py:79-110` | ✅ Done (v2.2.0) |
| **P3 – Hygiene** | `sync_to_ha.sh` deletes visitor snapshots (`--delete` without `--exclude=history`) and overwrites deployed `const.py` | `sync_to_ha.sh:6-7` | ✅ Done (v2.2.0) |
| **P3 – Standards** | Translations (en.json missing `options`, German source, hardcoded texts), `except: pass`, no HA exceptions, hardcoded `sw_version`, doorbell sensor uses `CONNECTIVITY`, transcript in attributes, manifest (`codeowners`, URLs, `dependencies`), unprompted import flow, hardcoded colors, card not served by the integration, dead `cards/modules` | various | ✅ Done (v2.2.0: en.json options, exceptions, sw_version, device class, transcript, manifest, import flow; v2.7.0: `except: pass`, `cards/modules`; v2.8.1: card served by the integration; v2.19.1: hardcoded colors → theme variables) |

| **P2 – Bug** | Asymmetric mode in the CGNAT case: reachable side only buffers after a failed send, no partner station without `remote_url`; HTTP errors (502/530) are not buffered | `session_manager.py` (`async_send_to_remote`, `sync_remote_station`) | ✅ Done (v2.7.0) |
| **P2 – Security** | TURN credentials are static and go to every logged-in user; prefer time-limited credentials (coturn `use-auth-secret`) | `websocket.py:91`, `session_manager.py` (`get_ice_servers`) | ✅ Done (v2.7.0) |
| **P2 – Security** | **Compare safety numbers** | Show the key fingerprint (direct-chat ECDH + call DTLS fingerprint) as digits/QR on both devices to compare; warn when a contact's key changes. Protects against key swapping via the HA server | – | 🆕 New (13.12.) |
| **P2 – Security** | **Backup platform (`backup.py`)** | `async_pre_backup`: checkpoint the archive SQLite (WAL) and pause writes briefly, save stores; `async_post_backup` resumes. Otherwise an HA backup can contain a half-written archive. Test: backup during a running import | – | ✅ Done (12/13) |
| **P2 – Security** | **Back up/transfer device key** | The private chat key lives only in the browser; with strict E2EE the history is unreadable after a browser reset/new phone, even with an HA backup. Export as a password-encrypted file (like the HA emergency kit), import on a new device; hint when enabling strict E2EE | – | 🆕 New (13.12.) |
| **P3 – Standards** | Partner `remote_provider` accepted unvalidated; unused imports; `cards/` ends up in the deployment; commits as `root` instead of repo identity | `session_manager.py`, `config_flow.py`, `sync_to_ha.sh` | ✅ Done (v2.7.0; `cards/` was already excluded) |
| **P2 – Feature** | Xplora: watch actions, delete messages, emoticons/videos, zones/XCoins, schedule bulk actions, automation triggers (built live in HA, saved in PR #74) | `websocket_xplora.py`, `xplora-chat.js`, `automation_context.py` | ✅ Done `v2.66.0` |
| **P3 – Design** | Pulsing buttons for unread messages and missed calls, uniform button colour (#63, PR #67) | `chatassistant-card.js` | ✅ Done `v2.67.0` |
| **P2 – Bug** | Xplora: own quick texts got lost (stored only in the browser); now in the HA user profile, shared across devices, old texts are taken over | `chatassistant-card.js` | ✅ Done `v2.74.1` |
| **P2 – Bug** | Xplora: watch switched off, card still showed online and an old battery level (issue #222; integration fix in fork v1.6.1-beta.3) | `xplora-chat.js`, `websocket_xplora.py` | ✅ Done `v2.76.0-beta.5` |
| **P3 – Improvement** | Xplora: charging state in header and statistics; cloud never reports charging on X6S, integration derives it from the battery trend (fork v1.6.1-beta.4) | `xplora-chat.js`, `websocket_xplora.py` | ✅ Done `v2.76.0-beta.6` |
| **P2 – Release** | Community launch as `v1.0.0` on 2027-01-01: `beta` → `main` (replaces the earlier plan with `v3.0.0`) | `README.md`, `README_de.md`, `manifest.json` | 🔲 Open |
| **P2 – Bug** | Eufy doorbell: no picture after the link to the Eufy app broke or a P2P stream hung (12/14); reuse a running stream, restart a hung one, reload the Eufy integration once (#157, #158) | `doorbell.py` | ✅ Done `v2.75.4` |
| **P2 – Bug** | Doorbell view: still image looks live (poster refreshes every 1.8 s), video does not start on the device although go2rtc delivers (12/14); label the still image clearly, add player diagnosis, fix the cause (#159, #160) | Card | ✅ Done `v2.75.5` |
| **P2 – Improvement** | "Phone" tab: number of missed landline calls on the handset icon and highlight like the Xplora tab; read mark in the HA profile, opening clears it (12/16, Maintainer) | Card | ✅ Done `v2.77.0-beta.6` |
| **P3 – Idea** | Concept: volume of Echo announcements in the settings, time-based (e.g. 6/10 during the day, quieter every hour from 6 pm until quiet hours, never inaudible) – concept by Codex (12/16, Maintainer) | Announcements | ✅ Done `v3.0.0-beta.1` |
| **P2 – Bug** | Microphone & sound: level bar shows nothing on iPhone, picture runs (12/16, Maintainer) | Card | ✅ Done `v2.75.8` |
| **P2 – Bug** | Signal linked but no chats/contacts; new chat only by number (12/16, Maintainer) | Integration + card | ✅ Done `v2.75.9` |
| **P2 – Bug** | Signal contact picker also lists contacts without Signal (12/16, Maintainer) | Integration | ✅ Done `v2.75.10` |
| **P2 – Bug** | Contact picker hid Signal contacts without a known ID (12/16, Maintainer) | Integration | ✅ Done `v2.75.11` |
| **P2 – Bug** | Signal contacts without profile picture (12/16, Maintainer) | Integration + card | ✅ Done `v2.75.12` |
| **P3 – UI** | Tab "Start" renamed to "Chat" (12/16, Maintainer) | Card | ✅ Done `v2.78.0-beta.2` |
| **P2 – Feature** | Register the device as a station as soon as any HA page opens (configurable) – Codex #238, from 12/19 (12/16, Maintainer) | Integration + card | ✅ Done `v3.0.0-beta.1` |
| **P2 – Feature** | Echo volume stage 2: exceptions per announcement type and own values per Echo – Codex #258 (12/17) | Integration | ✅ Done `v3.0.0-beta.2` |
| **P3 – UI** | Screen sharing on unsupported devices (HA app, iPhone, phones): button greyed out instead of hidden, hint on hover, small popup with the reason on tap (12/17, Maintainer) | Card | ✅ Done `v3.0.0-beta.3` |
| **P2 – Docs** | Docs: screen sharing per device, call for real-world feedback, mark untested features as experimental (12/17, Maintainer) | Docs | ✅ Done `v3.0.0-beta.3` |
| **P1 – Bug** | Review 3.0.0-beta: revoked screen sharing stayed active in open cards, missing speaking pause, passive station names, broadcast counted passive stations – Codex #261–#265 (12/17) | Integration + card | ✅ Done `v3.0.0-beta.2` |
| **P2 – Bug** | G1 did not end the station when switched off on pages without a card; WhatsApp polls missing after restart – Codex #250/#247 (12/17) | Integration + card | ✅ Done `v3.0.0-beta.2` |
| **P2 – Feature** | Configurable screen sharing (on/off, who may, quality, audio) – Codex #239, from 12/19 after #238 (12/16, Maintainer) | Integration + card | ✅ Done `v2.78.0-beta.3` |
| **P1 – Bug** | Doorbell pop-up: "Open door" did nothing, the prompt sat behind the pop-up and dropped the confirmation after "Close" (12/16, Maintainer) | Card | ✅ Done `v2.75.7` |
| **P2 – Bug** | Xplora "Call" → "Phone app on this device" did nothing in the Companion app (12/16, Maintainer) | Card | ✅ Done `v2.75.6` |
---

## 🚀 Detailed Feature Specifications

### 1. Door Strike Relay & Quick Actions (P1)
* **Goal:** Enable users to buzz the door open directly during a call without navigating away from the stream.
* **Features:**
  * Prominent quick-action button in active call toolbar (key/door strike icon).
  * Configurable target entity (`lock.*`, `switch.*`, `button.*`).
  * Auto-release pulse duration (e.g. buzzer active for 3–5 seconds).
  * Optional PIN code or confirmation prompt to prevent accidental triggers.
  * Visual feedback banner ("Door unlocked ✓") overlaying video.

### 2. Pre-recorded TTS Quick Replies (P1)
* **Goal:** Swift responses to delivery couriers or visitors without requiring a full duplex conversation.
* **Features:**
  * Selectable quick-reply chips in incoming call modal or during call:
    * 📦 *"Please leave the parcel on the porch."*
    * ⏳ *"One moment please, coming right down."*
    * 🚫 *"Not available right now, please return later."*
  * Audio broadcast through Home Assistant TTS (`tts.speak`) to station media player.
  * Customizable templates in configuration.

### 3. Simultaneous Ringing / Call Hunting (P1)
* **Goal:** Ring all intercom stations across the house; the first station to answer receives the call.
* **Features:**
  * Broadcast call mode targeting all registered stations or an intercom group.
  * Simultaneous ringing chime and mutual consent modal.
  * As soon as Station A accepts, signaling sends `call_claimed_by_peer` cancellation to others.
  * Non-answering stations stop ringing immediately and display: *"Call answered by [Station A]"*.

### 4. Call History & Snapshot Archive (P2)
* **Goal:** Full audit trail of all ring events (including missed visitors) with locally stored photographic evidence.
* **Features:**
  * Automatic camera/WebRTC snapshot frame capture on call start.
  * 100% local GDPR-compliant storage in `/config/www/chatassistant/history/snap_<timestamp>.jpg`.
  * Dedicated "📜 History" tab in Lovelace card with thumbnail preview and interactive lightbox modal.
  * Automated rolling retention pruning keeping the latest 50 snapshots.
* **Status:** ✅ Completed (`v1.5.0`)

### 5. Mobile Companion Push Wakeup (P2)
* **Goal:** Notify mobile smartphones immediately on incoming rings with direct answer actions.
* **Features:**
  * High-priority notification dispatched via Home Assistant Companion App.
  * Action buttons: `[Accept with Video]`, `[Audio Only]`, `[Quick Reply: Drop Package]`, `[Decline]`.
  * Deep-link straight into `/chatassistant/home`.

### 6. Do Not Disturb (DND) & Quiet Hours (P3)
* **Goal:** Mute individual stations based on schedules or state.
* **Features:**
  * `switch.chatassistant_<station_id>_dnd` entity per station.
  * Automated schedules via HA Automations.
  * Moon/mute status badge in dashboard header.

### 7. Enhanced Audio DSP Calibration (P3)
* **Goal:** Eliminate echo and acoustic feedback on low-cost wall tablets.
* **Features:**
  * Fine-tuning of WebRTC `echoCancellation`, `noiseSuppression`, and `autoGainControl`.
  * Card slider for microphone sensitivity and playback volume.
  * Built-in loopback test tool.

### 8. Multi-Party Conferencing & AI Summaries (P4)
* **Goal:** Multi-station family calls and AI intelligence for missed messages.
* **Features:**
  * Full-mesh WebRTC or lightweight SFU for 3–6 concurrent stations.
  * Local LLM transcription summaries via HA Assist / Ollama.
---

### 9. Messenger Chat Bridges: Telegram, WhatsApp & Signal (P1 & P2)
* **Goal:** Bi-directional messaging between ChatAssistant intercom stations and external chat apps.
* **Telegram Bridge (P1 – Next Implementation Step):**
  * Direct integration with the existing Home Assistant `telegram_bot` service.
  * Inbound: Telegram messages are routed into ChatAssistant chat drawer with a blue Telegram badge.
  * Outbound: Messages typed in the drawer are delivered directly to the configured Telegram chat ID.
* **WhatsApp Bridge (P2):**
  * Connected via self-hosted Baileys / `whatsapp-http-api` gateway (QR-code pairing) or Meta Cloud API.
  * Supports bidirectional text, snapshots, and voice messages.
* **Signal Bridge (P2):**
  * Secure E2EE integration via local `signal-cli-rest-api` container.

---

### 10. WashData / AI Session Design & Layout System (P1)
* **Design Standard:** Seamless adoption of the modern, high-contrast UI style from `ha_washdata` and `agent_sessions`.
* **Key Components:**
  * **Modular Layout Modes:** Selectable `tile` (compact tile), `detail` (rich overview with tabs & history), and `panel` (full-page intercom).
  * **Visual Style:** Translucent frosted cards (`rgba(255, 255, 255, 0.04)`), crisp borders (`rgba(255, 255, 255, 0.08)`), pill badges, and smooth action buttons.
  * **Dashboard Alignment:** Adheres strictly to `custom:bubble-card` and Pro Cards (`custom:*-card-pro`) as required by project standards.

---

### 11. Multi-Provider Remote Federation: Nabu Casa, Cloudflare Tunnels & Tailscale (P3)
* **Goal:** Complete flexibility for remote intercom sessions between two independent Home Assistant instances across disparate access providers (Nabu Casa ↔ Cloudflare, Nabu Casa ↔ Tailscale, Cloudflare ↔ Tailscale, etc.).
* **Architecture & Feature Scope:**
  * **Provider-Agnostic Signaling:** Clean separation of signaling (`/api/chatassistant/remote_signal` authenticated via PSK `X-ChatAssistant-Key`) and direct WebRTC P2P media streaming (DTLS-SRTP).
  * **Cloudflare Tunnel & Zero Trust Integration:**
    * Full support for custom domain routing (`https://ha.mydomain.com`).
    * Clear documentation and header pass-through guidelines for Cloudflare Zero Trust Access (bypass rule for `/api/chatassistant/*`).
  * **Tailscale Funnel & Node Sharing Integration:**
    * Support for publicly accessible Tailscale Funnel endpoints (`https://<node>.<tailnet>.ts.net`) without requiring router port opening.
    * Direct internal routing via Tailscale MagicDNS (`http://<node>.<tailnet>.ts.net:8123`) or Tailscale IP (`100.x.y.z`) when instances share a Tailnet or node.
  * **Auto-Detection in Options Flow:**
    * Automatically probe and recommend detected external URLs (Nabu Casa Cloud URL, Cloudflare hostname, or Tailscale Funnel) in the UI configuration flow.
  * **Integrated TURN Relay Fallback:**
    * Automated relay fallback for symmetric NAT, restrictive enterprise firewalls, or carrier-grade NAT (CGNAT) where direct P2P STUN traversal is blocked.
  * **Asymmetric Signaling Handshake:**
    * Persistent WebSocket / HTTP long-polling bridge for topologies where only one side is publicly reachable and the other resides strictly behind private NAT without Funnel.

### 12. Friends list for external partners (P2)
* **Goal:** Anyone you have already talked to externally (Nabu Casa partner or room code) can be saved as a friend and called again with one tap, without exchanging URL, secret or room code again.
* **Adding:**
  * In history and the Transcripts tab, external calls get an "⭐ Add as friend" button; the name is suggested (the partner's display name, e.g. "Living room (Alex)") and can be changed.
  * Also manually: create an invite link or QR code for the other side to open.
* **Friend request instead of one-sided:** The other side gets "Alex wants to save you as a friend – accept?". Only when both accept is a secret per friend agreed on, so nobody can call later with an old room code or a copied link.
* **Kinds of friends:**
  * **Nabu Casa / remote partner:** today exactly one in the options; in future any number, each with its own URL and secret. The existing partner becomes the first friend on update.
  * **Room friend:** instead of a random room code, a permanent private room key for this pair only (over the existing broker).
  * Messenger contacts (Telegram, WhatsApp, Signal, Matrix) stay in the Chats tab; at most a star to pin them there.
* **Display:** "Friends" section on the start page in WashData style: avatar/emoji, name, online/away (remote: short ping, room: presence at the broker), last talked; buttons call, video, chat. Incoming calls show the saved friend name, the Echo announcement uses it too.
* **Personal or shared (decided 12/2):** Every HA user has **their own friends**; when adding, they choose "Just me" or "Shared contacts" (for everyone in the house). Personal friends are visible only to that user – on every device they are logged in on; shared ones to everyone. A personal friend can later be moved to the shared contacts.
* **Calls from personal friends:** When a personal friend calls, only that user's devices ring (Echo announcement only if wanted); shared contacts ring everywhere or at the chosen target as before.
* **Storage & rights:** In `.storage/chatassistant.friends` (Store) with an owner (HA user ID) or "shared"; the server only hands each user their own and the shared entries. Everyone manages their own friends; anyone may add shared contacts, renaming, removing and blocking there only for administrators (option "Everyone may manage"). Blocked friends are refused by the server.
* **House conference (decided 12/2):** Friends can be invited to a running house conference ("➕ Invite friend"); they get their own tile, with chat, media and transcription (consent as with the room partner). Technically: remote friend over the existing remote signalling, room friend over their permanent room key; the in-house conference relay adds them like another station. Personal friends can only be invited by their owner.
* **Stages:** (1) several remote partners + friends list (personal/shared) + adding from history, (2) room friends with friend request and permanent key, (3) invite friends to the house conference, (4) invite link/QR.

### Family group and live translation (1.0.0, experimental)

| Prio | Feature | Area | Status |
| :--- | :--- | :--- | :--- |
| **P1 – Feature** | Family group (#439): a bridge links 2–8 chats across messengers, one tab per bridge (12/20, Maintainer) | Integration + Card | 🧪 Testing `1.0.0-rc.9` |
| **P1 – Privacy** | Family group: joining requires consent – invitation with name, group and members in the member's messenger, yes/no, valid 7 days, leave anytime; nothing mirrored before – Codex #446 (12/21, Maintainer) | Integration + Card | 🧪 Testing `1.0.0-rc.9` |
| **P1 – Feature** | Live translation in chat (#440 extended): household language (default: HA language), foreign-language messages are translated automatically via an AI task and shown below the original; menu "Translate"/"Show original"; translate a reply into the chat's language with one tap (12/21, Maintainer) | Integration + Card | 🧪 Testing `1.0.0-rc.9` |
| **P1 – Feature** | Translate call captions live (#440): the other side's foreign-language lines also shown in the household language, the transcript keeps what was said | Card | 🧪 Testing `1.0.0-rc.9` |
| **P1 – Feature** | Live translation can be turned off per chat (#447, Jan's request 12/21) | Integration + Card | 🧪 Testing `1.0.0-rc.9` |
| **P1 – Bug** | Door assistant: "hier ist Tom" → parcel question, "hier" was a parcel keyword (#449) | Integration | 🧪 Testing `1.0.0-rc.9` |
| **P1 – Docs** | Door assistant, family group, translation marked experimental (#450) | Options + Card + README | ✅ Done `v1.0.0-rc.9` |
| **P2 – Design** | Xplora view: watch picker, refresh, call and integration link in one row, icons only when narrow (Jan 12/21) | Card | 🧪 Testing `1.0.0-rc.10` |
| **P2 – Feature** | Arrival at home: respect school holidays and public holidays per state, form with short intro, groups and HA-style fields (Jan 12/21) | Integration + Card | 🧪 Testing `1.0.0-rc.10` |
| **P2 – Design** | Doorbell popup and ring views in the standard HA look instead of the iPhone style; functions stay (Jan 12/21, #456) | Card | 🧪 Testing `1.0.0-rc.11` |
| **P1 – Bug** | Door unlock button missing in camera view with autonomous door assistant (#458) | Integration | 🧪 Test `1.0.0-rc.12` |
| **P1 – Bug** | Talk and quick replies missing in camera view for Eufy doorbell with door assistant (#459) | Integration/Card | 🧪 Test `1.0.0-rc.12` |
| **P1 – Bug** | Listening at the Eufy doorbell has no sound (integration only provides video) (#462) | Integration/Card | 🧪 Test `1.0.0-rc.13` |
| **P1 – Bug** | Door announcement start cut off (#463) | Integration | 🧪 Test `1.0.0-rc.13` |
| **P3 – Idea** | Local baby monitor with cry detection (bundled YAMNet, optional Frigate) (#441) | Integration/Card | ✅ Done `v1.0.0-rc.14` |
| **P2 – Important** | Baby monitor: improve cry detection (breathing pauses, classes, pre-filter threshold, measurement) (#471) | Card/Integration | ✅ Done `v1.0.0-rc.15` |
| **P2 – Important** | Baby monitor: own cry classifier on YAMNet embeddings (after #471) (#472) | Card/Integration | ✅ Done `v1.0.0-rc.16` |
| **P2 – Important** | Baby monitor: microphone without speech filters (NS/AGC/AEC off) + calibrate room noise floor (#474) | Card | ✅ Done `v1.0.0-rc.16` |
| **P2 – Important** | Baby monitor: retrain with own feedback (correct/false alarm/missed, embeddings only, local in HA) – after #472 (#475) | Integration + Card | ✅ Done `v1.0.0-rc.17` |
| **P2 – Important** | USP: Grandparents network (remote babysitting + inactivity watch with video call) – after baby monitor (#476) | Integration + Card | ✅ Done `v1.0.0-rc.19` (first stage) |
| **P2 – Important** | USP: Safe messenger for kids without a phone – after baby monitor (#477) | Integration + Card | ✅ Done `v1.0.0-rc.19` (first stage) |
| **P2 – Important** | USP: Messenger by voice (Assist/Alexa) – after baby monitor (#478) | Integration + Card | ✅ Done `v1.0.0-rc.19` (first stage) |
| **P2 – Important** | USP: House announcement with collected replies – after baby monitor (#479) | Integration + Card | ✅ Done `v1.0.0-rc.19` (first stage) |
| **P2 – Important** | USP: House with memory (searchable transcripts, Assist questions, evening summary) – after baby monitor (#480) | Integration + Card | ✅ Done `v1.0.0-rc.19` (first stage) |
| **P3 – Idea** | Baby monitor server mode: own app (ffmpeg + ai-edge-litert + YAMNet + classifier from #472) on the camera stream, no tablet needed; not inside the integration (no musl wheels for HA OS) | App/Integration | ✅ Done `v1.0.0-rc.23` |
| **P3 – Idea** | Service for landline calls: dial a number, selectable line (local FRITZ!Box or sipgate.de directly), optional TTS message, keypress answer as response/event (idea 12/21) | Integration/Phone app | 💡 Idea |
| **P3 – Idea** | Sound watcher: detect baby, dog, cat, alarm in parallel (#468) | Integration/Card | ✅ Done `v1.0.0-rc.18` |
| **P2 – UI** | Tidy up camera/doorbell view into groups (#469) | Card | ✅ Done `v1.0.0-rc.18` |
| **P3 – Idea** | Layout templates for ChatAssistant (scope open) | Card | 💡 Idea |
| **P3 – Idea** | Grandparents network: make help/smoke alerts loud at the receiver (critical push, Echo announcement) instead of only an HA notification (follow-up #476, #500) | Integration | ✅ Done `v1.0.0-rc.22` |
| **P2 – Feature** | Connected homes share selected entities with each other, view only at first; concept (German): docs/PLAN_entitaeten_teilen.md; target 1.2.0 | Integration | 🔵 In progress |
| **P2 – Idea** | Holiday cover for friends: the neighbor sees water sensors, windows, temperature and soil moisture, sharing ends by itself on the chosen day; later also control lights, covers and irrigation; builds on entity sharing (Jan 12/25) | Integration | 💡 Idea |
| **P3 – Idea** | File transfer between two HA instances while connected (see PLAN_entitaeten_teilen.md) | Integration + Card | 💡 Idea |
| **P3 – Idea** | Android and iPhone app for non-HA users (PWA based on the room first, native wrapper with push later) | App | 💡 Idea |
| **P3 – Tech** | House announcement: phone lookup reads Mobile App internals (hass.data["mobile_app"]) – check on HA updates, look for a public API | Integration | 📋 Planned |
| **P1 – Security** | Review of all interfaces since rc.2 + threat model (docs/THREAT_MODEL.md); finding: typed Assist bypassed the child restriction via messengers by voice | Claude 22.12. | ✅ Done `v1.0.0-rc.20` |
| **P3 – Security** | Child messenger: send rate limit (Codex #503) | Integration | ✅ Done `v1.0.0-rc.23` |
| **P2** | Baby monitor: screensaver (starry sky/moon) and locally generated sleep music on the nursery tablet (#505/PR #507) | Codex | ✅ Done `v1.0.0-rc.23` |
| **P3** | Baby monitor server mode: own HA app listens to camera streams, no tablet needed (#506/PR #508, app 0.1.0) | Codex | ✅ Done `v1.0.0-rc.23` |
| **P2** | Baby monitor status: green instead of red dot for "Camera and microphone active" (red only for errors), "Do not disturb" without red (22.12., after #509) | Card | ✅ Done `v1.0.0-rc.24` |
| **P3 – Idea** | Baby monitor sleep music via Music Assistant: playlist/radio/Spotify by search on an MA speaker in the nursery, timer, fade-out, duck on crying (concept docs/KONZEPT_einschlafmusik_music_assistant.md, only after 1.0.0) | Card + Integration | ✅ Done `v1.1.0-beta.8` |
| **P2** | Baby monitor: remember the parent device, reconnect automatically after standby, alarm push opens the live view (#493, device test 22.12.) | Codex | ✅ Done `v1.0.0-rc.21` |
| **P1** | No sound for doorbell "Listen" and baby monitor "Sound on" on iPhone: release the silent switch (audioSession playback), boost the quiet Eufy audio automatically (22.12.) | Claude | ✅ Done `v1.0.0-rc.21` |
| **P2** | Baby monitor pop-up in the style of the doorbell pop-up (#497) | Codex | ✅ Done `v1.0.0-rc.22` |
| **P2** | Simplify the baby monitor start dialog: sounds as chips, the rest under "Fine-tuning", sticky start button (#498, after #497) | Codex | ✅ Done `v1.0.0-rc.22` |
| **P2** | Doorbell push shows what the visitor said on line two ("Visitor: …", max. 160 characters, phone pushes only, not when the visitor declined the transcript) (22.12.) | Claude | ✅ Done `v1.0.0-rc.21` |
| **P2** | Sleep music on a speaker: if the tablet fails, the speaker keeps playing despite the timer; the previous volume is not restored at the end either (22.12.) | Card | ✅ Done `v1.0.0-rc.24` |
| **P3** | Call view on phones: header "House conference ( 1 stations)" wraps badly, singular missing (22.12., noticed with the new screenshots) | Card | ✅ Done `v1.0.0-rc.24` |
| **P3** | Doorbell pop-up: "Close" is red although red is meant for errors and hanging up; make it neutral (22.12.) | Card | ✅ Done `v1.0.0-rc.24` |
| **P2** | UI tests: reference pictures in `tests/ui/baseline` are outdated (start page differs by 4.8 %), renew them once the 1.0.0 design is final (22.12.) | Tests | ✅ Done `v1.0.0-rc.24` |
| **P2** | Baby monitor: your own sleep music from an HA media folder or on an HA speaker/Spotify (Codex #509/PR #511) | Codex | ✅ Done `v1.0.0-rc.24` |
| **P2** | Baby monitor app 0.2.0: camera entity instead of URL, recipients by name, autostart (Codex #510/PR #512) | Codex | ✅ Done `v1.0.0-rc.24` |
| **P3 – Security** | Child messenger: send-limit notice by push to parent phones only (Codex #516/PR #518) | Codex | ✅ Done `v1.0.0-rc.24` |
| **P3 – Feature** | Reset statistics ("Count from today"): a button in the "Statistics" tab only moves the starting point for call statistics and messenger counters, the call list is kept, can be undone, only for the person themselves; also covers the baby monitor numbers (22.12.) | Card, call log | ✅ Done `v1.1.0-beta.5` |
| **P2 – Feature** | QR doorbell (#437): visitors scan a sign and ring without an app or account, sound only or with picture, or leave a message. Page, answering, setup and printing are done, the test with real phones and a TURN server is still open | Integration + card | ✅ Done `v1.1.0-beta.5` |
| **P2 – Feature** | Phone doorman (#438): if nobody answers the landline, an assistant asks for name and reason and sends a summary. Backend, card and phone app 2026.12.10 are done, the test with a real call is pending (24.12.) | Integration + card + app | ✅ Done `v1.1.0-beta.6` |
| **P3** | Help text for "Delete all saved entries now" (`call_log_clear`) only mentions the call log, but the messenger counters are deleted too (22.12.) | Texts | ✅ Done `v1.0.0-rc.25` |
| **P1 – Usability** | Door assistant: all settings bundled in the integration options, status in the card (#524/#528) | Options + Card | ✅ Done `v1.0.0-rc.25` |
| **P1 – Bug** | iPhone: sleep music (sound/own music) stays silent while the button shows "Stop music" with no message. Suspected: output to the earpiece while the mic is on, or a suspended AudioContext without `resume()` in the tap. Changing the source only applies after restarting the baby monitor; auto-start with the screensaver too (Jan, 22.12.) | Card | ✅ Done `v1.0.0-rc.25` |
| **P1 – Bug** | Options → Show card: if the page already exists, "remove from sidebar" is preselected, so a quick OK removes it. Preselect nothing destructive; then remove the warning sentence from the wiki (Installation) (quick-start test #529, 22.12.) | `config_flow.py`, Wiki | ✅ Done `v1.0.0-rc.26` |
| **P3** | Location picker: "one of your 0 dashboards" / "1 dashboards" – singular and zero case (quick-start test #529, 22.12.) | Texts | ✅ Done `v1.0.0-rc.26` |
| **P2 – Bug** | "Send quick reply to visitor" with "Leave the parcel" also appears in calls between stations in the house – show only for doorbell calls (quick-start test #529, 22.12.) | Card | ✅ Done `v1.0.0-rc.26` |
| **P3** | Options menu: status lines follow the server language, the rest the account language (quick-start test #529, 22.12.) | `config_flow.py` | ✅ Done `v1.0.0-rc.26` |
| **P1 – Baby monitor** | Control the sleep music from the parent devices: player mirrored on every connected device (change music, volume, start/stop, live status), so nobody has to walk into the nursery; current title shown, woven into the screensaver (drifting down or a ticker, night-friendly); minimum/maximum volume on the nursery device (Jan 12/23, #533) | Card + `babyphone.py` | ✅ Done `v1.0.0-rc.29` |
| **P1 – Baby monitor** | Do not treat the nursery device's own sleep music as crying/noise: briefly fade the music out and listen again (Jan 12/23, #535) | Card | ✅ Done `v1.0.0-rc.30` |
| **P2 – Baby monitor** | More sleep songs (public-domain melodies as our own Web Audio arrangements, no royalties, no files; several timbres, nature sounds) and imaginative new screensavers (mockups, Jan picks) (Jan 12/23, #536) | Card | ✅ Done `v1.0.0-rc.30` |
| **P1 – Baby monitor** | Remember receiving devices: tick once, selectable while offline, devices joining later connect automatically (Jan 12/23, urgent, #537) | Card + backend | ✅ Done `v1.0.0-rc.26` |
| **P3 – Baby monitor** | Quick start: start the baby monitor with the saved settings in one tap (left over from #537) | Card | ✅ Done `v1.0.0-rc.35` |
| **P2 – Baby monitor** | Battery warning: notify the parent device when the sending device is not plugged in or drops below 20%; on iPhone/iPad via the selected battery sensor of the HA app | Card + backend | ✅ Done `v1.0.0-rc.35` |
| **P1 – Baby monitor (reliability)** | Code review 12/23: (1) no push when the sender fails/ends; (2) parent device shows connection loss as text only, no warning sound; (3) HA restart/reload ends the session and resume ends silently; (4) one failed sound report ends the monitor; (5) cry push has no urgency (iOS critical as in family alerts); (6) phone alerts must be chosen again per session; (7) wake lock not renewed after switching apps (#539) | Card + backend | ✅ Done `v1.0.0-rc.26` |
| **P1 – Usability** | Unread messages from all modules as a number on the ChatAssistant entry in the HA sidebar, like notifications (Jan 12/23, must have, #541) | Card + backend | ✅ Done `v1.0.0-rc.28` |
| **P2 – Baby monitor** | Talk back from the parent device to the nursery (receive-only today) + level meter on the parent device (code review 12/23) | Card + backend | ✅ Done `v1.1.0-beta.7` |
| **P1 – Bug** | Door assistant: the default model of the current Whisper app (German, "auto") hears a single "Ja" as "Yeah", "Ya" or "Я", so consent counts as not given; accept these spellings as yes in a German conversation without switching to English (measured 12/24 with a synthetic voice) | Integration | ✅ Done `v1.1.0-beta.9` |
| **P1 – Security** | Allowed areas per user: the administrator decides which tabs and features a user may use (e.g. only chat and Xplora), enforced on the server, not just hidden (Jan 12/24) | Integration, card | ✅ Done `v1.1.0-rc.1` |
| **P1 – Unique feature** | System check with suggestions: compares settings with device, network and HA system and says what to change (resolution, frame rate, Wi-Fi signal …), ideally with a button to apply it (Jan 12/24) | Integration, card | 🔵 In progress (stage 1 “this device” in `v1.1.0-rc.5`) |
| **P1 – Doorbell** | Reolink cameras plus Reolink and Ring doorbells: 1. ringing, live picture and talking through the HA camera (HA feature "Two-way audio"), 2. autonomous door assistant on Reolink, 3. evaluate Ring. Also create a doorbell from any camera with a separate button and an optional door opener (✅ in `v1.1.0-beta.9`; talking, Reolink and Ring to follow) (Jan 12/24) | Integration, card | 🔵 In progress |
| **P3 – Technical** | Quality Scale Platinum: fetch the FRITZ!Box phone book asynchronously instead of through fritzconnection, last open Platinum rule (async-dependency), Chat Assistant 2 (Jan 12/24) | Integration | ✅ Done `v1.1.0-rc.4` |
| **P1 – Unique feature** | Captioned calls for people who are hard of hearing: large text, light flash when ringing, typed answers are read aloud, also on the landline (Idea, Jan 12/24) | Integration, card | 🧪 Testing `1.1.0-rc.46` |
| **P1 – Unique feature** | The call that knows the house: during a call the card shows matching information from HA and buttons such as light or garage (Idea, Jan 12/24); concept and mockup ready (#611), on hold (Jan 12/25) | Integration, card | 💡 Idea |
| **P2 – Unique feature** | Reading from afar: shared book pages in a video call, then dim the light and start sleep music (Idea, Jan 12/24) | Integration, card | 💡 Idea |
| **P2 – Unique feature** | Emergency routine for smoke or water alarms: alarm on every device, live picture, "I am safe", whoever does not answer gets a call (does not replace an emergency call) (Idea, Jan 12/24) | Integration, card | 💡 Idea |
| **P2 – Unique feature** | Silent call for help: an agreed word or a button tells the family discreetly (Idea, Jan 12/24) | Integration, card | 💡 Idea |
| **P2 – Unique feature** | Time capsule: record video greetings, the tablet plays them on the chosen day (Idea, Jan 12/24) | Integration, card | 💡 Idea |
| **P2 – Baby monitor (iPhone)** | Ideas 12/23: picture-in-picture; critical cry alert with image + 10 s audio; action buttons (view/music/quieter/soothe); baby monitor as HA entities (widget, Siri, Watch); Watch haptics + talk back; start via Sleep focus; wake lock + Guided Access; battery warning; sleep log; room climate in screensaver | Card + backend | 💡 Idea |
| **P3 – Architecture (after 1.0.0)** | Split the card into modules (baby monitor, doorbell, chat … as separate files, loaded on demand); still one card, no separate cards (Jan 12/23) | Card | 💡 Idea |
| **P3 – Architecture (after modules)** | Separate cards for users: baby monitor, doorbell, chat cards placed freely in dashboards, on a shared core (station, calls, ring popup only once per device) (Jan 12/23, keep) | Card | 💡 Idea |
| **P1 – Baby monitor** | Tidy the device list: fold old browser IDs under "Older devices"; window keeps clear of the Dynamic Island (Jan 12/23) | Card + backend | ✅ Done `v1.0.0-rc.27` |
| **P2 – Baby monitor** | Five new screensavers (part B of #536) | Card | ✅ Done `v1.0.0-rc.28` |
| **P1 – Baby monitor** | Change the screensaver while the monitor is running, on the nursery device and from the parent device; also change the music right in the control bar of the nursery device (Jan 12/23) | Integration, card | ✅ Done `v1.0.0-rc.31` |
| **P1 – Idea** | Baby monitor: more screensaver scenes | Card | ✅ Done `v1.0.0-rc.33` |
| **P1 – Idea** | Baby monitor: upload your own pictures, videos and music or put them into a folder | Card | ✅ Done `v1.0.0-rc.33` |
| **P1 – Bug** | Doorbell settings and Xplora phones: saving failed when a selected device was offline | Options | ✅ Done `v1.0.0-rc.33` |
| **P1 – Bug** | iPhone: microphone blocked after the baby monitor or doorbell | Card | ✅ Done `v1.0.0-rc.33` |
| **P2 – Bug** | Two flaky CI tests: options menu by account language and phone transfer | Tests | ✅ Done `v1.0.0-rc.34` |
| **P2 – Idea** | After 1.0.0: SIP and ESP32 devices as stations (SIP doorbell, desk phone, ESP32 intercom), so that calls ring without an open dashboard. No PBX of our own | Telephony | 💡 Idea |
| **P1 – Bug** | After an HA restart, an open card keeps using old signed URLs (chat pictures, media, doorbell snapshots): HA reports invalid login attempts, and with IP banning enabled the user's own device could be banned. Drop the URLs on reconnect and after expiry; before 1.0.0 | Card | ✅ Done `v1.0.0-rc.34` |
| **P3 – Bug** | Remainder: a long song or single video in the baby monitor that is playing and not fully loaded during an HA restart can request the old URL once. Checked: does not happen, music and video already end when the connection is lost; covered by a test | Card | ✅ Done `v1.1.0-beta.5` |
| **P1 – Idea** | Baby monitor: camera picture-in-picture on the screensaver | Card | 📋 Planned |
| **P2 – Idea** | Baby monitor: show the screensaver controls as soon as the mouse moves | Card | ✅ Done `v1.0.0-rc.33` |
| **P1 – Bug** | Unread number is missing with the Custom Sidebar plugin and too low after reading on the phone (#562) | Card, messengers | ✅ Done `v1.0.0-rc.32` |
| **P1 – Bug** | Room code: chat does not work, the key is never sent (#561) | Card | ✅ Done `v1.0.0-rc.32` |
| **P1 – Docs** | Align the German and English wiki, fix English card texts and wrong privacy statements (room code, landline calls in the call log) (#560) | Card, docs | ✅ Done `v1.0.0-rc.31` |
| **P3 – Cleanup** | After 1.0.0: remove unused code from the card and the integration (Codex check 12/23) | Integration, card | 📋 Planned |
| **P1 – Bug** | Bug hunt before 1.0.0 (#545): push recipients, landline anonymization, log, damaged call log, cleanup after a failed start | Integration | ✅ Done `v1.0.0-rc.28` |
| **P2 – Usability** | Unread number in the sidebar for non-administrators with shared Telegram contacts too | Integration | ✅ Done `v1.0.0-rc.35` |
| **P3 – Technical** | Tests that vary under load: test_search_all (0.05 s limit), test_options_menu_account_language ("frozen router" in CI) | Tests | ✅ Done `v1.1.0-rc.10` |
| **P1 – Bug** | Recognize a device exactly once: same id at another address or with cleared browser storage, merge duplicates (#556) | Integration, card | ✅ Done `v1.0.0-rc.29` |
| **P1 – Bug** | Bug hunt before 1.0.0, round 2 (#551): scheduled messages, Matrix sync, private data in the log | Integration | ✅ Done `v1.0.0-rc.29` |
| **P2 – Statistics** | Baby monitor and sound guard in the statistics: running time, alarms per sound, outages (#554) | Integration, card | ✅ Done `v1.0.0-rc.35` |
| **P2 – Bug** | Eufy doorbell: if the stream has already ended by itself before it is stopped, the live view now still restarts | Integration | ✅ Done `v1.0.0-rc.36` |
| **P2 – Design** | Running baby monitor view in the style of doorbell and chats: status, preview, microphone level, device list, round stop button | Card | ✅ Done `v1.0.0-rc.36` |
| **P2 – Design** | Baby monitor view: detection model with a green dot and plain text instead of just "YAMNet", microphone values without question marks (Safari does not report all of them), portrait preview without black bars | Card | ✅ Done `v1.0.0-rc.37` |
| **P2 – Feature** | Baby monitor: start the music together with the screensaver, as a choice of "off / with the baby monitor / with the screensaver" | Card | ✅ Done `v1.0.0-rc.37` |
| **P2 – Idea** | Baby monitor: more screensaver scenes, proposal: night train, northern lights with polar bears, sleeping dinosaurs, tree house in the rain, sea turtle, lantern festival (24.12.) | Card | ✅ Done `v1.1.0-beta.5` |
| **P1 – Bug** | Baby monitor: the parent device does not keep its screen on, audio and video can stop when it sleeps; keep the live view awake and register it as media playback (Jan 12/24) | Card | ✅ Done `v1.1.0-beta.9` |
| **P2 – Idea** | Baby monitor: night light and room climate on the parent device: switch a lamp with a timer, see temperature and humidity, also on the screensaver, alert when too warm, too cold or too dry (Jan 12/23, 12/24) | Card + integration | ✅ Done `v1.1.0-rc.6` |
| **P2 – Idea** | Baby monitor: zoom and pan the live picture on the parent device and save it as a photo (Jan 12/24) | Card | ✅ Done `v1.1.0-rc.9` |
| **P3 – Idea** | Baby monitor: Philips Avent as a source for the baby monitor app through the ha-local-babyphone integration, test first (Jan 12/24) | App | 💡 Idea |
| **P2 – Idea** | Children's phone: large photos of approved people, one tap calls them; if nobody is there, a recorded greeting answers (Jan 12/24) | Card + integration | 💡 Idea |
| **P2 – Idea** | Baby monitor: second round of lullabies, sounds and screensaver scenes (Jan 12/24) | Card | ✅ Done `v1.1.0-rc.1` |
| **P1 – Design** | Direct chat follows light and dark themes instead of always being black (Jan 12/25) | Card | ✅ Done `v1.1.0-rc.2` |
| **P2 – Bug** | Xplora school times/reminders: day presets (every day, weekdays, weekend) also appear in every list entry and do nothing there | Card | ✅ Done `v1.1.0-rc.3` |
| **P3 – Fix** | Phone: after renewing the credentials the integration reloads twice, once is enough (harmless, but makes `test_ami_reauth_checks_secret_against_server` flaky; 24.12.) | Integration | ✅ Done `v1.1.0-beta.5` |
| **P3 – Fix** | For the next stable 1.0.x: reload only once after signing in again (bring #594 to main; 24.12.) | Integration | ✅ Done `v1.0.1` |
| **P2 – Feature** | Full-text search on the "Transcripts" tab: also finds what was said, shows the matching line and opens the transcript there; everyone only their own transcripts (Jan 24 Dec) | Integration + card | ✅ Done `v1.1.0-beta.4` |
| **P2 – Fix** | QR doorbell: a device that misses the end of a ring now stops by itself after the ring time, and at once when it is back online (12/25) | Card/Integration | ✅ Done `v1.1.0-rc.9` |
| **P2 – Fix** | Doorbell with an `event` entity: no longer rings when the entity returns from “unavailable” or only an attribute changes (12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P3 – Fix** | Set up doorbell: for a button with several kinds of events you can choose which one rings (12/25) | Card/Integration | ✅ Done `v1.1.0-rc.9` |
| **P1 – Launch** | Inclusion in the Marketplace: categories in the manifest, mandatory hassfest, license on main, HACS validation without exceptions, stable release, request at hacs/default | Repo | 🔵 In progress |
| **P1 – Privacy** | Expired door messages and call media are deleted on their own after 24 hours, not only when the next file is stored | Integration | ✅ Done `v1.0.0` |
| **P2 – Language** | Preset push replies, announcements, Telegram buttons and other backend texts in English unless Home Assistant is set to German (Jan 24 Dec) | Integration | ✅ Done `v1.1.0-beta.4` |
| **P2 – Feature** | Evaluate long conversations completely: parts are evaluated one by one and merged instead of dropping the middle; anything missing is named above the result (Jan 24 Dec) | Integration + card | ✅ Done `v1.1.0-beta.4` |
| **P3 – Idea** | Own keywords during a call: type them and the AI summary picks them up; visible only to their author (Yogurt research 24 Dec) | Integration + card | ✅ Done `v1.1.0-rc.9` |
| **P2 – Repo** | Tests that never run in CI: `tests/test_release_verification.py`, `addon/babyphone/test_server.py`, `tools/test_eufy_talkback_probe.py`, `tools/test_eufy_dialog_lab.py` (needs ffmpeg) and all browser tests `tests/ui/*.test.mjs`. Add them to CI once the workflow permission is there (12/25) | CI | ⏳ Open |
| **P2 – Repo** | The HA tests run in CI on Python 3.13 and therefore on Home Assistant 2026.2.3, but `hacs.json` requires at least 2026.11.0. Switch to Python 3.14 and a supported version once the workflow permission is there (12/25) | CI | ⏳ Open |
| **P3 – Repo** | `npm test` also starts the five browser tests of the baby monitor (12/25) | Tests | ✅ Done `v1.1.0-rc.9` |
| **P3 – Fix** | WhatsApp: a call with an internal ID (`@lid`) shows a row of digits instead of a name or “Unknown” (12/25) | Integration | ✅ Done `v1.1.0-rc.10` |
| **P3 – Idea** | Word list for names and terms so the AI evaluation spells misheard names correctly; the transcript itself stays unchanged (Yogurt research 24 Dec) | Integration | ✅ Done `v1.1.0-rc.5` |
| **P3 – Fix** | Settings → Friends & remote on phones: the heading “Your addresses” needs space above the box below it (12/25) | Card | ✅ Done `v1.1.0-rc.6` |
| **P1 – Fix** | Baby monitor: the screensaver closes right away when the sleep music starts (Jan 12/25) | Card | ✅ Done `v1.1.0-rc.7` |
| **P1 – Idea** | Guardian for the parents' phone: unknown callers reach the assistant before the phone rings, the family reads along live in the other house and taps put through, take over or hang up. Protects against shock calls and the grandchild scam. Builds on the phone doorman (#438), concept with legal check first (Jan 12/25) | Integration + card + phone app | 💡 Idea |
| **P1 – Fix** | Baby monitor screensaver: the room climate covers the song title. The title now always stays below it, in every scene, portrait and landscape (Jan 12/25) | Card | ✅ Done `v1.1.0-rc.8` |
| **P2 – Fix** | Allowed areas: with the services `call`, `set_presence`, `set_dnd` and `set_quiet`, restricted users now only control their own stations (12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P2 – Fix** | Doorbell with a ring button in the card: the server now also checks for the door opener whether somebody just rang and on which device (12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P2 – Feature** | Baby monitor night light: brightness and time left with a bar on the screensaver and the parent device, switch lamp and timer in the nursery too, fade out gently with the timer (Jan 12/25) | Card + integration | ✅ Done `v1.1.0-rc.8` |
| **P2 – Fix** | Baby monitor night light: if the lamp cannot be reached when the timer ends, it goes off as soon as it is back, even hours later and after a restart (Jan 12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P3 – Feature** | Sensor “Night light off at” with the end of the night light timer, disabled by default (Jan 12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P1 – Idea** | Own messenger accounts per user: everybody connects their own WhatsApp, Signal, Telegram, Matrix or Discord and sees only their own chats. Landline and Xplora stay shared. Concept done: docs/KONZEPT_messenger_konten.md (Jan 12/25) | Integration + card + apps | 💡 Idea |
| **P3 – Fix** | Signal: without a configured number the integration takes the first account of the Signal app. Pin the number when there are several accounts, required for own accounts per user (12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P2 – Fix** | Reloading the integration while a messenger call rings: cards and automations now learn that it is over (12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P2 – Fix** | Phone doorman: if the integration reloads during a message, the push still arrives, with the text recognized so far (12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P3 – Fix** | QR doorbell: if the station in the call is gone for more than 30 seconds or its page was reloaded, the visit ends and the door is free again (12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P3 – Fix** | Wall tablet: also returns to the previous page after the integration reloads (12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P3 – Fix** | Landline: a reload while it rings removes the call notification from the phone and sends the one for the missed call (12/25) | Integration | ✅ Done `v1.1.0-rc.9` |
| **P2 – Fix** | Status: large photos are reduced before publishing instead of failing with "HTTP 413" (12/25) | Card | ✅ Done `v1.1.0-rc.10` |
| **P2 – Fix** | View once: own entry in the paperclip menu, labeled button, also for HEIC photos; photos the server refuses as too large are reduced (12/25) | Card | ✅ Done `v1.1.0-rc.11` |
| **P4 – Idea** | PlayStation chat as a messenger module (text and images); unofficial interface, polling, sign-in about every 2 months (12/25, #766), test with a real account pending | – | Card + integration | ✅ Done `v1.1.0-rc.29` |
| **P1 – Fix** | The baby monitor survives a Home Assistant restart: deadlines start once HA is fully up, an undelivered outage warning is repeated, and a nursery device that reports back later keeps monitoring (Jan 12/25) | Integration + card | ✅ Done `v1.1.0-rc.12` |
| **P2 – Fix** | Baby monitor: battery and room climate warnings count as sent before delivery. If the push fails, they are not repeated (12/26) | Integration | ✅ Done `v1.1.0-rc.14` |
| **P1 – Fix** | Baby monitor on the parent device: the "Mobile app alert for this sender" field was empty, no phone could be chosen; the phone list ended up in the scene selection (Jan 12/26) | Card | ✅ Done `v1.1.0-rc.13` |
| **P2 – Fix** | Baby monitor on the parent device: the volume slider of the sleep music did nothing, its values ended up in the nursery sound meter (12/26) | Card | ✅ Done `v1.1.0-rc.13` |
| **P2 – Fix** | Baby monitor (sender): use the camera and microphone chosen in the settings and remember a switch made in the preview. Until now it always starts with the default devices of the browser (Jan 12/26) | Card | ✅ Done `v1.1.0-rc.14` |
| **P2 – Fix** | QR doorbell: answer a visitor with the chosen camera and microphone. Chrome always took the default devices (12/26) | Card | ✅ Done `v1.1.0-rc.14` |
| **P1 – Fix** | The local call history belongs to the signed-in account when several accounts use one browser (12/26) | Card | ✅ Done `v1.1.0-rc.14` |
| **P1 – Fix** | Baby monitor: an outage warning is no longer lost while the integration reloads or the storage cannot be read for a moment (12/26) | Integration | ✅ Done `v1.1.0-rc.14` |
| **P1 – Fix** | Baby monitor only shows "Active" while sound is analysed; a muted microphone and a failed or slow model report "Paused" (12/26) | Card | ✅ Done `v1.1.0-rc.14` |
| **P3 – Fix** | Baby monitor: if the chosen camera is gone, a button returns to the camera from the settings (12/26) | Card | ✅ Done `v1.1.0-rc.14` |
| **P2 – Fix** | Night light: reloading during a lamp command and damaged lamp data no longer disturb the baby monitor (12/26) | Integration | ✅ Done `v1.1.0-rc.14` |
| **P2 – Security** | Phone book, connected homes and phone app: login data only to the entered address, new external addresses only with HTTPS, time limit for signing in (12/26) | Integration | ✅ Done `v1.1.0-rc.14` |
| **P2 – Fix** | Reloading the integration: ring and reconnect deadlines, do not disturb, quiet time and starred messages are kept (12/26) | Integration | ✅ Done `v1.1.0-rc.14` |
| **P2 – Usability** | **Reload stations remotely** | Idea Jan (12/26): after a card update, reload all or single stations with a button or action instead of walking to each device. Never during a call, a baby monitor session or ringing, but right afterwards; also show the loaded card version per station | – | 💡 Idea |
| **P2 – Chat** | **Automatic reply while away** | Idea Jan (12/26): whoever writes while you are away gets a message of your choice back. Messengers and chat selectable, text and period configurable, once per contact and absence, groups off by default, no reply to automatic replies, optionally only for chosen contacts | – | 💡 Idea |
| **P3 – Bug** | Card compares pre-release versions as text: `rc.9` counts as newer than `rc.14`, so the outdated page notice is the wrong way round and has no button (12/26, beta only) | – | Card | ✅ Done `v1.1.0-rc.15` |
| **P2 – Bug** | Messenger chat: a read receipt removes the star and "edited" (12/26) | – | Card | ✅ Done `v1.1.0-rc.15` |
| **P3 – Bug** | Direct chat shows no line breaks (12/26) | – | Card | ✅ Done `v1.1.0-rc.15` |
| **P1 – Bug** | Baby monitor on the iPhone: no sound right after the start, message "Noise detection failed" although the model runs; now repairs itself (Jan 12/26) | – | Card | ✅ Done `v1.1.0-rc.15` |
| **P3 – Bug** | Room chat: mark photos and voice messages that could not be sent as failed (12/26) | – | Card | ✅ Done `v1.1.0-rc.15` |
| **P3 – Bug** | Phone book: recognise numbers with "+49 (0)30" (12/26) | – | Integration | ✅ Done `v1.1.0-rc.15` |
| **P3 – Chat** | Message info: show when a message was delivered, not only sent and read (12/26) | – | Card + Integration | 💡 Idea |
| **P2 – Chat** | Polish of the messenger chats: attachment menu with round icons, message field with camera button, "Read more", any emoji as reaction, forward button, message info, bubbles with a point (Jan 12/26) | – | Card + Integration | ✅ Done `v1.1.0-rc.16` |
| **P2 – Baby monitor** | Running baby monitor as a tile on the start page, one tap opens picture and sound (Jan 12/27, #704) | – | Card + Integration | ✅ Done `v1.1.0-rc.17` |
| **P2 – Baby monitor** | Remembered devices show their name while they sleep, not the internal ID (Jan 12/27) | – | Card + Integration | ✅ Done `v1.1.0-rc.17` |
| **P2 – Baby monitor** | Watch several baby monitors and sound monitors at once: shared view for up to four rooms, room name in push and announcement (Jan 12/27, planned for 1.2.0) | – | Card + Integration | 🧪 Testing `1.1.0-rc.44` |
| **P1 – Privacy** | Writing along in a conference of three or more people starts on each device only after its own consent (12/27, #707, also 1.0.x) | – | Card | ✅ Done `v1.1.0-rc.18` |
| **P2 – Calls** | Ringing card after a short connection loss: if the caller has hung up meanwhile, it keeps ringing (12/27, #709, also 1.0.x) | – | Card + Integration | ✅ Done `v1.1.0-rc.18` |
| **P2 – Baby monitor** | Room climate: show the current value in the selection and mark sensors without a value, so nobody picks a dead one (12/27) | – | Card | 💡 Idea |
| **P1 – Baby monitor** | A microphone muted in the system no longer counts as "Active", clear cases are reported to the parents (Jan 12/27, #710, also 1.0.x) | – | Card | ✅ Done `v1.1.0-rc.19` |
| **P1 – Sound** | After a popup the microphone in AI Sessions no longer works: the card releases its idle audio output (Jan 12/27, #711, also 1.0.x) | – | Card | ✅ Done `v1.1.0-rc.19` |
| **P3 – Baby monitor** | Adjustable volume of the parent's voice in the nursery (Jan 12/27) | – | Card | ✅ Done `v1.1.0-rc.19` |
| **P2 – Door** | Door assistant gives up when the doorbell streams slowly; the failure is now shown (Jan 12/27, #715, also 1.0.x) | – | Integration | ✅ Done `v1.1.0-rc.19` |
| **P2 – Baby monitor** | Five 3D screensavers: dream islands, dream jars, Stone Age night, night reef, snow globe (Jan 12/26, brought forward 12/27, #660, #693) | – | Card | ✅ Done `v1.1.0-rc.19` |
| **P3 – Security** | Per-user switch “Hide settings”, for example for children's accounts (Jan 12/27, target 1.2.0) | – | Integration, card | 💡 Idea |
| **P3 – Security** | Allowed areas: nothing is ticked when restricting a user for the first time, and the Xplora watch can be shared in the same step (12/27) | – | Integration | 💡 Idea |
| **P2 – Fix** | Users without the “Landline” area still see landline calls in the call log (Jan 12/27) | – | Integration | ✅ Done `v1.1.0-rc.20` |
| **P3 – Fix** | The card queries the children's messenger for users without shared contacts and causes “Unauthorized” in the log (12/27) | – | Integration, card | ✅ Done `v1.1.0-rc.20` |
| **P2 – Baby monitor** | A newly registered device of the same user does not see a running baby monitor and gets no hint why (Jan 12/27) | – | Integration, card | ❌ Rejected (Jan 12/28: selected devices only) |
| **P2 – Baby monitor** | Stop without a connection gets lost and counts as an outage (Jan 12/27, #720, also 1.0.x) | – | Card | ✅ Done `v1.1.0-rc.20` |
| **P2 – Baby monitor** | The outage warning stays without an all-clear after Stop (Jan 12/27, #718, also 1.0.x) | – | Integration | ✅ Done `v1.1.0-rc.20` |
| **P3 – Fix** | Discord tab without an icon (Jan 12/27, #719, also 1.0.x) | – | Card | ✅ Done `v1.1.0-rc.20` |
| **P2 – Baby monitor** | After saving the options the sender restarts its capture. If the camera hangs or fails, it needs a time limit and new attempts instead of giving up (12/27) | – | Integration, card | ⏳ Open |
| **P1 – Fix** | Linking WhatsApp: the QR code stays empty (Jan 12/27, #725, also 1.0.x) | – | Integration | ✅ Done `v1.1.0-rc.21` |
| **P1 – Fix** | Proposed address of the WAHA and Signal apps is wrong when installed from the repository (Jan 12/27, #724, also 1.0.x) | – | Integration | ✅ Done `v1.1.0-rc.21` |
| **P2 – Fix** | WhatsApp: button for a new QR code once the old one has expired (Jan 12/27, #726, also 1.0.x) | – | Integration, card | ✅ Done `v1.1.0-rc.22` |
| **P2 – Design** | Uniform icons for all ChatAssistant apps (Jan 12/27, #727) | – | Apps | ✅ Done `v1.1.0-rc.22` |
| **P4 – Idea** | PlayStation party: voice chat from ChatAssistant, as a separate app based on [chiaki-ng-core](https://github.com/chiaki-ng/chiaki-ng-core) (AGPL). According to its source it can join parties, receive voices and send the microphone without a running console; not tested by us. First a small trial with a second account. Risk: unofficial access, a ban is possible. After 1.3.0 at the earliest (Jan 12/27) | – | App, integration | 💡 Idea |
| **P2 – Chat** | Archived chats: archive and unarchive, own row above the list, per user (Jan 12/28, #732) | – | Integration, card | ✅ Done `v1.1.0-rc.22` |
| **P2 – Chat** | WhatsApp profile pictures in the chat list and chat (Jan 12/27, #730) | – | Integration, card | ✅ Done `v1.1.0-rc.22` |
| **P1 – Fix** | Matrix, Discord and Telegram: eleven setup and sign-in bugs (#731, also 1.0.x) | – | Integration | ✅ Done `v1.1.0-rc.22` |
| **P1 – Fix** | Signal: read the send answer correctly (#729, also 1.0.x) | – | Integration | ✅ Done `v1.1.0-rc.22` |
| **P1 – Fix** | Signal: the history belongs to the linked account, nothing mixes after an account change (#737, also 1.0.x) | – | Integration | 🔎 In review |
| **P2 – Fix** | Signal app: messages wait at the server while Home Assistant is not listening (#734, also 1.0.x) | – | App | 🔎 In review |
| **P2 – Fix** | Scheduled messages: an unknown result is not sent again, the card shows it (#735, #736, also 1.0.x) | – | Integration, card | ✅ Done `v1.1.0-rc.23` |
| **P2 – Fix** | Signal: linking, several accounts, PIN and SMS errors (#738, #739, #740, #750, also 1.0.x) | – | Integration, card | ✅ Done `v1.1.0-rc.23` |
| **P1 – Fix** | Baby monitor: time limit, retries and another camera when the camera hangs (#741, #748) | – | Card | ✅ Done `v1.1.0-rc.23` |
| **P2 – Fix** | WhatsApp: setup names passkey, wrong address and QR loading errors (#742, #749, also 1.0.x) | – | Integration, card | ✅ Done `v1.1.0-rc.23` |
| **P2 – Fix** | Discord: large attachments arrive complete (#733, also 1.0.x) | – | Integration | ✅ Done `v1.1.0-rc.23` |
| **P3 – Fix** | Messenger: send errors translated (#743), the first chat list is loaded again (#744) | – | Integration, card | ✅ Done `v1.1.0-rc.23` |
| **P1 – Fix** | Messenger: the open chat closes when the account changes (#745, also 1.0.x) | – | Integration, card | ✅ Done `v1.1.0-rc.23` |
| **P2 – Baby monitor** | Push “No longer listening” when the live view ends unintentionally and no other device is listening (#751) | – | Card, integration | ✅ Done `v1.1.0-rc.23` |
| **P1 – Fix** | Messenger: the message archive does not separate accounts after an account change (found in #737) | – | Integration | ⏳ Open |
| **P3 – Usability** | Messenger: on a PC an error message covers the paperclip for up to 4 seconds (found in #744) | – | Card | ⏳ Open |
| **P1 – Fix** | Baby monitor: if a phone returns under a new ID, tapping the push still opens the live view, and the tile appears again (12/28) | – | Integration | ✅ Done `v1.1.0-rc.24` |
| **P1 – Baby monitor** | Show a running baby monitor on all devices of the receiver accounts, alarms only on the selected ones; can be changed under Fine-tuning (12/28) | – | Integration, Card | ✅ Done `v1.1.0-rc.25` |
| **P2 – Baby monitor** | Rate alarms later: list on the start page (request 12/28, #754) | – | Card + integration | ✅ Done `v1.1.0-rc.26` |
| **P2 – Baby monitor** | Bark detection learns from the ratings (request 12/28, #755) | – | Card + integration | ✅ Done `v1.1.0-rc.26` |
| **P2 – Baby monitor** | Noise filter for listening, switchable in the live view (request 12/28, #753) | – | Card | ✅ Done `v1.1.0-rc.26` |
| **P1 – Fix** | WhatsApp: one conversation shows up as several chats, one called "None" (#756, also 1.0.x) | – | Integration | ✅ Done `v1.1.0-rc.26` |
| **P2 – Baby monitor** | Dream jar post: spoken greeting in a golden jar (#688), device test pending | – | Card + integration | ✅ Done `v1.1.0-rc.27` |
| **P2 – Doorbell** | Live translation at the door, e.g. for couriers (request 12/28, #759), test at the doorbell pending | – | Card + integration | ✅ Done `v1.1.0-rc.27` |
| **P2 – Chat** | One-time text for all messengers (request 12/28, #757) | – | Card + integration | 🔎 In review |
| **P2 – Chat** | "Invite to video call" button: invitation link to the chat partner (12/28, for 1.2.0) | – | Card + integration | ⏳ Open |
| **P3 – Fix** | WhatsApp, rare case: a message deleted right after a restart stays readable in the archive (found in #756) | – | Integration | ⏳ Open |
| **P3 – Friends** | Neighbourhood network: report a smoke alarm or parcel to chosen neighbours | – | Integration | 💡 Idea |
| **P3 – Phone** | Phone screening: take over a running call in the card | – | Card + integration | 💡 Idea |
| **P2 – Chat** | Answer messenger messages right from the push (request 12/29, #760), iPhone test pending | – | Card + integration | ✅ Done `v1.1.0-rc.28` |
| **P2 – Chat** | Optional shared inbox (request 12/29, #761) | – | Card | ✅ Done `v1.1.0-rc.28` |
| **P4 – Idea** | Receive and answer messages of one messenger in your favourite messenger (12/29); WhatsApp does not notify about own messages, needs a second number | – | Integration | 💡 Idea |
| **P1 – Architecture** | Only public interfaces of Xplora and the Telegram bot, no automatic reload (12/29, #762, #765) | – | Card + integration | ✅ Done `v1.1.0-rc.28` |
| **P1 – Bug** | PlayStation chat: the chat list did not load because the language was missing; failure reason in card and log (12/29, #767). History, sending and pictures with a real account still open | – | Integration + card | ✅ Done `v1.1.0-rc.30` |
| **P1 – Bug** | PlayStation chat: direct chats were missing because their ID contains `~` and a dot (12/29, #768). List and history checked with a real account, sending and pictures still open | – | Integration | ✅ Done `v1.1.0-rc.31` |
| **P2 – Fix** | Baby monitor: battery warnings count as sent before delivery. If the push fails, they are not repeated (12/26) | Integration | ⏳ Open |
| **P2 – Calls** | Cancelled calls release the camera, late refusals and stale ringing no longer disturb (12/27, #709) | Card + integration | ✅ Done `v1.0.5` |
| **P3 – Baby monitor** | Remembered devices show their name while they sleep (12/27, #706) | Card + integration | ✅ Done `v1.0.5` |
| **P2 – Messenger** | WhatsApp: one chat per person, request a new QR code (12/29, #725, #726, #742, #756) | Card + integration | ✅ Done `v1.0.6` |
| **P2 – Messenger** | Signal: own history per account, clear PIN and SMS errors (12/29, #729, #737–#739) | Integration | ✅ Done `v1.0.6` |
| **P2 – Baby monitor** | Camera hanging at the start, stop after a connection loss (12/29, #721, #722, #741) | Card + integration | ✅ Done `v1.0.6` |
| **P1 – Chat** | Chat images as a bounded preview instead of original size (30.12., #789) | Card | ✅ Done `v1.0.8` |
| **P1 – Marketplace** | Own FRITZ!Box login, no phone numbers in sensor attributes (30 Dec, #782) | Integration | ✅ Done `v1.0.7` |
| **P2 – Baby monitor** | Wait out short connection gaps (30 Dec, #777) | Card | ✅ Done `v1.0.7` |
| **P2 – Friends** | Invitation dialog scrolls on phones, code and PIN can be copied (30 Dec, #779) | Card | ✅ Done `v1.0.7` |
| **P2 – Messenger** | Facebook Messenger as an experiment through a separate bridge app, test with a real account open (30 Dec, #770) | – | Integration, card, app | ✅ Done `v1.1.0-rc.41` |
| **P2 – Automation** | Action "Send messenger message" with text and camera picture (30 Dec, #772) | – | Integration | ✅ Done `v1.1.0-rc.41` |
| **P2 – Messenger** | One-time text for passwords in all messengers (31 Dec, #757) | – | Integration, card | ✅ Done `v1.1.0-rc.41` |
| **P2 – Doorbell** | Store the doorbell picture privately and send it with a message to chosen chats (30 Dec, #775) | – | Integration, card | ✅ Done `v1.1.0-rc.41` |
| **P2 – Friends** | Share entities, optionally with control, tiles in the chat, share a personal friend with everyone (30 Dec, #781, #784, #787, #790) | – | Integration, card | ✅ Done `v1.1.0-rc.41` |
| **P2 – Friends** | Allow home network addresses one by one, check both directions (30 Dec, #778) | – | Integration, card | ✅ Done `v1.1.0-rc.41` |
| **P3 – Baby monitor** | The nursery device shows "Paused" while a parent talks (30 Dec, #793) | – | Card | ✅ Done `v1.1.0-rc.41` |
| **P2 – Camera** | Speak through Reolink cameras, live or as a typed sentence; test on the camera open (31 Dec, #799) | – | Integration, card | ✅ Done `v1.1.0-rc.42` |
| **P2 – Baby monitor** | Crying alert with buttons and camera picture, urgency per account (31 Dec, #696) | – | Integration, card | ✅ Done `v1.1.0-rc.43` |
| **P2 – Baby monitor** | Messages name the room, first part of watching several rooms (31 Dec, #705) | – | Integration | ✅ Done `v1.1.0-rc.43` |
| **P2 – Camera** | Typed sentences slower, larger audio buffer; listening test on the camera open (31 Dec, #801) | – | Integration | ✅ Done `v1.1.0-rc.43` |
| **P3 – Baby monitor** | Settings below the live view as one consistent list (31 Dec, #802) | – | Card | ✅ Done `v1.1.0-rc.43` |
| **P2 – Doorbell** | Ring button and door opener in the camera tab (31 Dec, #803) | – | Integration, card | 🧪 Testing `1.1.0-rc.46` |
| **P3 – Baby monitor** | Idea: announce the crying alert on HomePod, Google Nest and other speakers too; Echo sound detection as an extra detector (31 Dec) | – | Integration | 📋 Planned |
| **P1 – Doorbell** | Autonomous door assistant for every camera that can speak, as its own module (31 Dec, plan #809) | – | Integration, card | 🧪 Testing `1.1.0-rc.48` |
| **P2 – Doorbell** | Measure sound and echo of Reolink cameras (31 Dec, #807, #808) | – | Integration | 🧪 Testing `1.1.0-rc.44` |
| **P2 – Doorbell** | Smoother speech through Reolink cameras, door audio as its own package (31 Dec, #817, #818, #819) | – | Integration | 🧪 Testing `1.1.0-rc.47` |
| **P3 – Doorbell** | Camera speaker crackles slightly before speech (31 Dec, acceptable) | – | Integration | 💡 Idea |
| **P3 – Doorbell** | Speaking through the go2rtc backchannel: checked, not built, because Home Assistant has no official interface for it (31 Dec, #809) | – | Integration | ⏸️ Postponed |
| **P2 – Baby monitor** | Three screensavers (badger burrow, deep-sea porthole, hot-spring monkeys) and two dreams for the dream jars (red panda, carousel) (31 Dec, #824, #826) | – | Card | 🧪 Testing `1.1.0-rc.49` |
| **P2 – Cameras** | Duration of the live view can be set per device, time limit for a forgotten microphone at the doorbell (1 Jan, #827, #828) | – | Card | 🧪 Testing `1.1.0-rc.49` |
| **P3 – Doorbell** | Code of the door assistant moved into its own package, no change for users (31 Dec, #822) | – | Integration | 🧪 Testing `1.1.0-rc.49` |
| **P2 – Doorbell** | Take a picture by hand, send it by push or chat on request, manage pictures, also for cameras (1 Jan, #829) | – | Integration, card | 🔵 In progress |
| **P2 – Bug** | Talking through Reolink cameras crackles and is noisy (1 Jan, #834, #836) | – | Integration, card | 🧪 Testing `1.1.0-rc.50` |
| **P2 – Bug** | Door assistant does not recognise quiet camera microphones (1 Jan, #833, #835) | – | Integration | 🧪 Testing `1.1.0-rc.50` |
| **P2 – Bug** | Doorbell form without field names since rc.45 (1 Jan, #832) | – | Integration | 🧪 Testing `1.1.0-rc.50` |
| **P2 – Doorbell** | Door assistant: follow, take over or end a visit live, simpler setup, faster answers (31 Dec, #658, #702) | – | Integration, card | 🧪 Testing `1.1.0-rc.45` |
| **P1 – Bug** | Doorbell and camera stayed silent with Nabu Casa voices (31 Dec, #811, #812, also 1.0.x) | – | Integration | 🧪 Testing `1.1.0-rc.45` |
