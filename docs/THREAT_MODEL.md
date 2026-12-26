# Threat model

[Deutsch](BEDROHUNGSMODELL.md) · [Data flows](DATA_FLOWS.md) · [Report a vulnerability privately](../SECURITY.md)

As of 1.0.0-rc.23. This document describes what ChatAssistant is meant to protect, whom it trusts and which risks remain by design. Each rule names the code and the test that checks it, so reviewers using their own AI can check that the claims match the code.

## What is protected

- **Conversation content:** audio, video, captions, chat and stored transcripts.
- **Messenger accounts:** Telegram, WhatsApp (WAHA), Signal, Matrix and Discord sessions. Anyone holding them can write on behalf of the household.
- **Secrets:** friend connection secrets, TURN keys, invitation codes, room codes.
- **Control of the home:** door openers, cameras, baby monitor, announcements.
- **Who is home when:** presence, call times, online status.

## Whom it trusts

| Role | May | May not |
|---|---|---|
| HA administrator | set up everything, see all shared data | see other accounts' private contacts |
| HA user without admin rights | their own stations, their own private friends, shared child contacts | messenger accounts, settings, other stations, other people's transcripts |
| Paired home (friend) | calls and signals with its own secret, chat, shared captions, grandparents alert codes | read the other home's settings, entities or data |
| Room partner (room code) | call and chat in the room | anything outside the room |
| Voice satellite (not signed in) | what Assist allows everyone, e.g. messengers by voice when turned on | typed Assist commands with another user's rights |
| Visitor with a QR doorbell sign | ring, talk after someone accepts, leave a message | open the door, trigger actions in HA, learn names or whether anyone is home |
| Strangers on the internet | nothing | any interface without a valid secret |

**Out of scope:** a compromised HA, an attacker with an admin account or file access, vulnerabilities in HA itself, the browser or messenger providers. Whoever owns HA can read everything HA stores. Strict chat encryption only protects one-to-one chats from a curious HA server.

## Trust boundaries and protection

| Boundary | Attack | Protection | Evidence |
|---|---|---|---|
| Internet → `/api/chatassistant/remote_signal` | forge signals, guess secrets | one secret per friend, constant-time comparison, HA's IP ban after failed attempts, validated fields, off while remote access is off | [views](../custom_components/chatassistant/views.py) · [test_view_errors](../tests/ha/test_view_errors.py) · [test_live_remote_payload](../tests/ha/test_live_remote_payload.py) |
| Friend → own actions | trigger actions only the own home may trigger | allow-list of actions per origin; grandparents alert only from the chosen friend and only known codes | [remote_link](../custom_components/chatassistant/session/remote_link.py) · [test_friend_boundaries](../tests/ha/test_friend_boundaries.py) · [test_family_alerts](../tests/ha/test_family_alerts.py) |
| Visitor → QR doorbell (`/api/chatassistant/door/…`, no account) | guess the code, ring constantly, find out whether anyone is home, inject content, explore the home network | Off by default. Random 128-bit code; wrong, paused and switched-off codes get the same answer. Fixed list of six actions, size and format checks, strict content policy. 3 rings in 10 minutes per address and 10 per hour and sign, with a notice to the household when the sign limit is reached. Until someone accepts, the visitor always sees the same, including do not disturb, quiet mode and declined. No door opener and no service call. Home network addresses are removed, with a TURN server the public one too, and the card then connects only through it. TURN credentials never go to visitors. | [door_view](../custom_components/chatassistant/door_view.py) · [door_sign](../custom_components/chatassistant/door_sign.py) · [card module](../custom_components/chatassistant/cards/door-sign.mjs) · [test_door_sign](../tests/ha/test_door_sign.py) |
| Tablet at the door → ring button in the card | Constant ringing, opening the door from the tablet outside | Off by default. Only signed-in users who may read the camera, one ring every ten seconds. The ringing device gets no ring window, and the server refuses to open the door for it while it rings. Script and lock always require control permission of the HA account. A tablet outside therefore needs its own account without it. | [calls](../custom_components/chatassistant/ws/calls.py) · [test_doorbell_setup](../tests/ha/test_doorbell_setup.py) |
| Caller → phone doorman | give the AI instructions, cause costs or block the line, pose as a contact, inject content | Off by default. Only an AI without device control or memory; what is said counts as content. Only fixed fields of its answer are used, shortened and without control characters. Only fixed sentences are spoken, never text from the AI. One call at a time, at most 20 in 24 hours, a little over 2 minutes per call. Audio only through `127.0.0.1` with a single-use key. It cannot take over a conversation. | [phone_guard](../custom_components/chatassistant/phone_guard.py) · [run.sh](../addon/telefon/run.sh) · [test_phone_guard](../tests/ha/test_phone_guard.py) |
| Card → WebSocket | unregister another station, forge `sender_id` | commands only for stations registered on the same connection; admin checks for settings and messengers | [websocket](../custom_components/chatassistant/websocket.py) · [test_station_permissions](../tests/ha/test_station_permissions.py) · [test_websocket_commands](../tests/ha/test_websocket_commands.py) |
| Parent device → baby monitor | take over a sleeping viewer, forward an alert link or silence cry detection by talking without end | Resume requires the same local station on the registered WebSocket and the same HA user. The card stores the viewer token locally. The link carries only a session identifier. Viewer push requires an explicitly selected, uniquely owned mobile app. Removing the device or stopping the sender revokes access. A sender that dropped out may continue for up to 12 hours, only with the same token and user; a stopped session never returns. HA grants and ends the turn to talk: only for a connected, authorized device, 60 seconds at most, then a 5-second break. | [babyphone](../custom_components/chatassistant/babyphone.py) · [test_babyphone](../tests/ha/test_babyphone.py) · [Node](../tests/test_babyphone.js) |
| Baby monitor app → WebSocket | pose as a camera, send false alerts, listen without permission | The `babyphone_server` command is limited to admin accounts (the app signs in through the Supervisor). A source belongs to the connection that registered it and ends with it. Fields and minimum values are validated, camera addresses are not accepted. Only the listed station with the listed HA account may listen. The picture requires read access to the camera. | [websocket](../custom_components/chatassistant/websocket.py) · [babyphone](../custom_components/chatassistant/babyphone.py) · [test_babyphone_server](../tests/ha/test_babyphone_server.py) |
| Non-admin → messengers | read or use the household's account | a separate, tightly limited child API; grants rechecked on every call | [websocket_messenger](../custom_components/chatassistant/websocket_messenger.py) · [test_child_messenger](../tests/ha/test_child_messenger.py) |
| Child → contact | flood contacts with messages | Limit per child and contact, 20 in 10 minutes and 200 in 24 hours by default. It also holds for simultaneous calls. The notice in HA contains no message text. | [messenger](../custom_components/chatassistant/messenger/__init__.py) · [test_child_messenger](../tests/ha/test_child_messenger.py) |
| Non-admin → Assist | bypass the child restriction through messengers by voice | typed input for admins only; pending questions kept apart per user and device | [voice_messenger](../custom_components/chatassistant/voice_messenger.py) · [test_voice_messenger](../tests/ha/test_voice_messenger.py) |
| User → transcripts | read other people's calls | search and display only for participants or admins | [services](../custom_components/chatassistant/services.py) · [test_search_transcripts](../tests/ha/test_search_transcripts.py) |
| Phone → announcement reply | answer for someone else | only the phone's owner counts, each person once | [services](../custom_components/chatassistant/services.py) · [test_announce_with_replies](../tests/ha/test_announce_with_replies.py) |
| Message → card | inject script through names, links or images | text is escaped, image URLs checked | [card](../custom_components/chatassistant/cards/chatassistant-card.js) · Node tests in `tests/*.js` |
| Media download | fetch files without signing in | signed, time-limited links | [views](../custom_components/chatassistant/views.py) · [test_live_call_media](../tests/ha/test_live_call_media.py) |
| Diagnostics file | leak secrets when sharing it | reviewed on/off switches only | [diagnostics](../custom_components/chatassistant/diagnostics.py) · [review](SECURITY_AUDIT.md) |

## Accepted by design

- **Voice satellites have no sign-in.** Turning on messengers by voice lets anyone in the room with the satellite read and send. That is why it is off by default and asks before sending.
- **Room signalling through `0.peerjs.com`.** Names, keys and connection data pass a third-party server, media do not.
- **House announcements use internal data of the Mobile App integration** to match phones to their owners. If HA changes it, matching stops working; it does not become more open.
- **The Signal app has no password of its own** (see BACKLOG): other apps on HA's internal network could reach it.
- **The child messenger counters live in memory.** They start again after a restart of HA. An admin can turn the limits off with 0.
- **Faces can be faked with a photo.** The door assistant then greets the wrong person by a known name and reports that name to the phones. It never opens the door or clears a drop-off because of a face; the residents still decide.
- **Phone numbers can be forged.** The phone doorman does not catch callers who fake the number of a contact; the phone rings as before. The daily limit lives in memory and starts again after a restart.
- **The QR doorbell reveals the HA address.** The QR code contains it, so anyone with the sign can also find the login page. Two-factor authentication is recommended for all accounts.
- **Without a TURN server the QR doorbell** shows the visitor the public IP address of the station once someone accepts. Behind some proxies and with Nabu Casa, HA does not see the visitor's address. Then only the limit per sign applies.

## Ongoing review

- CI on every push: CodeQL, Bandit, pip-audit (manifest), strict mypy, Ruff, Hassfest, HACS, Node and HA tests ([ci.yml](../.github/workflows/ci.yml)).
- Dependabot and secret scanning on GitHub.
- Before every version: check new WebSocket commands, HTTP views, actions and friend actions against this table. A new boundary gets a new row with a test.
- Last reviewed by the project itself: all interfaces up to 1.0.0-rc.19 (22.12.2026). One finding was fixed: typed Assist commands from non-admins.
- No external review has taken place yet. One is planned after 1.0.0.
