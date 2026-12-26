🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Lokale-Gegensprechanlage-und-Hauskonferenz)

Local 1:1 intercom calls, ring-all, WebRTC Full-Mesh house conferences, door release, and visitor snapshots.

## 1:1 Calls & Mutual Consent

1. Open the **Chat** tab to see stations. An [automatically registered station](Settings#2-reachability-on-all-ha-pages-reachability) can appear even when it cannot receive calls. **🧪 Experimental** · Passive stations and reachability on all HA pages.
2. Tap **📹 Video** or **🎙️ Audio** on a station (or **Broadcast** to ring all stations at once — first-to-answer wins).
3. The target rings for up to **45 seconds** (`CALL_RING_TIMEOUT`). Camera and microphone stay off until the callee taps *Accept with Video* or *Accept Audio Only* (mutual consent).

> [!NOTE]
> Over plain **HTTP** (without HTTPS), browsers block camera and microphone access. ChatAssistant automatically falls back to listen-only mode (`recvonly`) so you can still hear incoming audio. Always use **HTTPS** or `localhost` for full two-way intercom.

When several HA tabs are open, one tab per device rings. You can also answer, decline or reply from the other tabs. The background tab title flashes. Select **Allow browser notifications** for an additional alert.

## Waiting call

If the other station is in a call, on do not disturb, away or not reachable, its row shows a phone with a clock. One tap keeps the call for later. After a call that was busy or not answered the card offers the same.

- **When it asks.** Only after both stations have been free for two minutes without a break. ChatAssistant does not ask during do not disturb or quiet mode.
- **What it asks.** A silent question appears on the other device with **Call now**, **In 10 minutes** and **Not today**. Only **Call now** starts a normal call. Until then microphone and camera stay off.
- **Without an answer.** The question disappears after one minute and comes back after ten minutes at the earliest.
- **What you see.** The row says "Call waiting". The waiting call does not show why the other person cannot talk right now. "Not today" also looks like the normal end to you.
- **When it ends.** At 10 pm, but not before two hours have passed, or as soon as you delete the call in the row. After "Not today" you can try again the next day.

Five calls can wait per station. They survive a restart of Home Assistant and work only between stations in your home, not for friends and rooms. The card must be open on both devices.

## Screen sharing

**🧪 Experimental** · In a video call or house conference, use the call bar to share if [screen sharing](Settings#3-screen-sharing-screen_share) is enabled for house calls.

| Device or app | Share your screen | Share audio |
| --- | --- | --- |
| Chrome on a PC over HTTPS | Yes | Optional, off by default |
| Desktop Edge, Firefox or Safari over HTTPS | Yes | No |
| HA app on iOS or Android, mobile browsers | View only | No |
| HA app on Mac | Untested | Untested |

When sharing is enabled, the button appears greyed out if permission is missing, the connection is insecure or the device is unsupported. Tap it for the reason and possible solutions. Disabling sharing entirely hides the button.

**Remote control (G7)** is an experimental concept and has not been implemented. Viewers cannot control your mouse or keyboard.

## Multi-Party House Conference (WebRTC Full-Mesh)

2 to 6+ stations inside your home connect directly via **WebRTC Full-Mesh** (DTLS-SRTP end-to-end encrypted) with no external MCU/SFU server:

| Participants | Grid Layout |
| :--- | :--- |
| **1** | Full-size single view |
| **2** | 1×2 two-column view (stacked on narrow mobile screens) |
| **3–4** | 2×2 tile grid |
| **5–6** | 3×2 widescreen grid |

* Each tile displays the station name, active speaker highlight, and mute badge (`🔇`).
* In-call chat messages and live captions are broadcast to all conference participants.
* Clicking **✕ Leave Conference** cleanly disconnects only your station while everyone else keeps talking.

### Inviting Friends into a House Conference

During an active conference, tap **`⋯ → 👤+ Invite friend`** to bring up to **3 friends** (other Home Assistants) in as guests:
* Both Home Assistants only relay signaling; audio and video still travel directly peer-to-peer between browsers.
* Guests also receive conference chat (text and photos) and live captions; their spoken sentences are saved in the transcript, and each guest receives their own `"Konferenz bei …"` transcript.
* Videos and voice messages stay within the household; guests see a placeholder notice instead.
* Personal friends can only be invited by their owner.

## Door Opener & Quick Responses (`door_entity`)

When `door_entity` is set in card YAML, the **🔓** unlock button appears on the call bar:

| Entity Domain | Service Called |
| :--- | :--- |
| `lock.*` | `lock.unlock` |
| `button.*` | `button.press` |
| `switch.*` | `switch.turn_on` |

The message **Front door unlocked! ✓** confirms the unlock. When a doorbell calls you, the incoming call window also offers the quick replies **Leave the parcel**, **Coming right away** and **Later**. They do not appear for calls between stations.

## Visitor Snapshots & GDPR Archive

* **Snapshots.** Use **`⋯ → 📸`** during a video call. If you also want a snapshot when you answer a video call, turn on automatic snapshots under **Configure → 🔒 Privacy & statistics → Privacy & data retention**. The option is off by default.
* **Protected storage:** Files live in `/config/chatassistant/snapshots/` (never exposed under `/config/www/`) and are served only to signed-in Home Assistant users via `/api/chatassistant/snapshot/<filename>`.
* **Auto-pruning:** Keeps at most **50 snapshots** (max 5 MB per image); files older than 14 days are removed by default. Change the retention period in the privacy options.
* **Lightbox in "Calls":** Tap any thumbnail for full-screen zoom, download (`⬇️`), or instant deletion (`🗑️`).

## In-Call Chat Media

During any call (intercom, house conference, friend/partner, or room code), the chat drawer supports **photos**, **videos**, and **voice messages (max 3 minutes)** via `📎`, `📷` (snap your camera), or `🎤`:

| Connection Type | Max File Size | Storage / Retention |
| :--- | :--- | :--- |
| **Own Home Assistant** | **20 MB** | `/config/chatassistant/call_media/`, available for **24 hours**, then the next cleanup deletes the file (every 6 hours and at startup) |
| **Partner / Friend (HA)** | **8 MB** | Sent inline over the paired HTTPS connection |
| **Room code** | **1.5 MB** | Sent encrypted through the public broker `0.peerjs.com` |

Videos and audio clips play right inside the chat bubble with an authenticated download link.

## Persistent Calls Across View Changes

* **Floating Call Dock:** Switching dashboards, opening Home Assistant pages (Settings, Media, Energy), or editing views never drops an active 1:1 call, house conference, room call, or FRITZ!Box landline call. A draggable 4-corner PiP dock appears automatically when no card is on screen, with quick buttons for **Mute**, **Speaker**, **Browser PiP**, **Expand** (full call modal), **Back to Card**, and **Hang Up**.
* **Tile Cards & Rejoin:** Tile cards (`layout: tile`) can be minimized mid-call while keeping audio/video running in the dock, and returning to any view with a ChatAssistant card seamlessly re-docks the stage. If a full browser reload interrupts a house conference, a 20-second one-tap **Rejoin** banner lets you hop right back in.

## Switching between Wi-Fi and mobile data

If the connection drops because the phone leaves or rejoins Wi-Fi, the card negotiates a new path over the new network (ICE restart) instead of hanging up. This applies to 1:1 calls, the house conference, friends as guests and room calls.

* Meanwhile "Reconnecting …" is shown. The call only ends after 30 seconds without success.
* Calls inside the home start without STUN/TURN; when reconnecting the card adds the configured servers (not in the "local only" privacy mode).
* Friends and remote homes need an up-to-date ChatAssistant version as well.

## Direct chat and message actions

Use the chat button next to a reachable station, friend or room partner to open a direct chat. Long-press or right-click a message to open its menu. Depending on the message, you can react, quote it in a reply, copy it, save it or forward it to another contact. You can edit your own text messages for up to 15 minutes and delete your own messages for everyone for up to 24 hours. Forwarding encrypts the message again for the selected contact. Expired attachments can no longer be sent.

Configure direct-chat history and the request for strict encrypted storage under **Privacy & data retention**. See [settings](Settings) and the [dashboard card guide](Dashboard-Card-and-Usage).

Use **Pin** to keep one message at the top of the chat. Depending on your integrations, the menu can also read a text message aloud on an Echo, save it to Brainstorm or a Home Assistant to-do list, or ask your AI assistant to suggest a reply, translate or summarize. Selecting one of these actions sends the selected text to Home Assistant and, if the action uses an external service, to that provider.

## Troubleshoot

If another station is missing, open the card on that device and check its connection. If it is visible but does not ring, check its presence and Do Not Disturb settings. If the call connects without camera or microphone, test the media permissions and chosen devices. See [troubleshooting](Troubleshooting-and-FAQ).
