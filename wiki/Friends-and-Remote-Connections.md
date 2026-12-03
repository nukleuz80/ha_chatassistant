🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Freunde-und-Remote-Verbindungen)

All ways to call beyond your local network: **Friends** (other Home Assistants), anonymous **Room-Code** (no HA URL needed), and **Multi-Provider Federation**.

## Comparison: Which Method Should You Use?

| Method | Remote Requirement | Presence / Status | Recommendation |
| :--- | :--- | :--- | :--- |
| **🤝 Friends** *(v2.14.0+)* | Own Home Assistant + ChatAssistant + external HTTPS URL | Live reachability, `binary_sensor.…_online`, invite into house conferences | **Best choice** between two Home Assistant homes |
| **🔑 Anonymous Room-Code** *(v1.3.0+)* | Browser / ChatAssistant card (no URL sharing required) | `🟢 Raum Online` while in room, savable as **Room friend** | **Best choice** without sharing URLs or without a second HA |
| **🌐 Partner Federation** *(v1.1 / v2.1)* | Own HA + fixed URL + shared secret | Permanent hook incl. Cloudflare Access, Tailscale, TURN, polling | Special setups / legacy compatibility |

---

## Friends (Other Home Assistants)

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/ha_start_friends.png" alt="ChatAssistant Start Tab with House Conference, Stations and Friends" width="760">
</div>

The card's **Start** tab includes a **Friends** section (e.g., grandma or a buddy running their own Home Assistant). Once paired, one tap starts a voice or video call including call chat, media, and transcription.

### Inviting & Pairing

1. **Friends → Add → "Create invite code":**
   * **Just me:** Only visible to you on all your devices, and only your devices ring.
   * **Shared contacts:** Visible to everyone in the house.
2. Send the generated code (`CAF1.…`) to your friend via messenger or show the **QR code** (since v2.16.0). The code is valid for **24 hours and single use**.
3. Your friend taps **Friends → Add → "Enter invite code"** (on Android Chrome, you can directly **Scan QR code** with the camera; on iOS, the Camera app copies the code text).

### Management & Online Sensors

* Use the **`⋮`** menu to **rename**, move to shared contacts, or **remove** a friend (removing deletes the friendship on both sides).
* Every **5 minutes**, Home Assistant checks reachability and updates `binary_sensor.chatassistant_hub_<name>_online` (attributes: `last_seen`, `last_talked`, `in_call`, `shared`).
* **Privacy for sensors:** Because Home Assistant entities are visible to all household users, sensors for **personal friends** start disabled — the owner can enable them under *Settings → Entities*.
* **Friends in House Conferences:** Tap `⋯ → 👤+` during a house conference to invite up to three friends simultaneously as guests (since v2.17.0).

### Security

* Every friendship generates its **own random 256-bit secret**, exchanged over HTTPS during code redemption (the invite code itself only carries a one-time key).
* Invalid secrets and codes count toward Home Assistant's IP ban protection.
* Personal friends are served exclusively to their owner; shared contacts can only be renamed or deleted by administrators.
* Both sides require external HTTPS access (Nabu Casa or custom external URL).

---

## Anonymous Room-Code & Magic Invite

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/screenshot_anonymous_room.svg" alt="Anonymous Room-Code and Magic Invite Dialog" width="760">
</div>

Room-Code connects two stations peer-to-peer globally **without** sharing personal Home Assistant URLs, IP addresses, or DynDNS domains and **without** router port forwarding.

1. Open **⚙️ Settings → Room-Code** (or tap **"Raum-Code beitreten oder erstellen"** on the start page).
2. Agree on a shared codeword (e.g., `buddy-chat-2026`) or tap **`🎲 Neu`** to generate a random code (`ca-…`).
3. Pick **Side 1** or **Side 2** and tap **`📋 Einladung kopieren`** to send the invite text. *(If both picked the same side, tap **`🔄 Tauschen`** to swap.)*
4. Once both join, the partner shows **`🟢 Raum Online`**. Signaling runs anonymously via `0.peerjs.com` while audio/video flows directly with DTLS-SRTP encryption.

### Saving Room Friends (since v2.15.0)

When a room partner is visible on the start page, tapping **`☆`** saves that room as a **room friend** (personal or shared) in Home Assistant's protected storage (`.storage/chatassistant.friends`). On any of your devices, tap **`🔗 Verbinden`** to jump back into that room with one click.

---

## Multi-Provider Federation & TURN Relay (optional)

For advanced setups or legacy v1.1 pairing, direct instance federation (`/api/chatassistant/remote_signal`) remains available under *Settings → Devices & services → ChatAssistant → Configure → 📞 Calls, Remote Access & Notifications*:

* **Providers:** `Nabu Casa`, `Cloudflare Tunnel` (with optional Access service tokens `CF-Access-Client-Id` / `CF-Access-Client-Secret`), `Tailscale`, or `Custom URL`.
* **Asymmetric Signaling (Polling Mode):** When one side sits behind strict CGNAT without a reachable incoming URL, it polls the remote partner actively (`POLL_QUEUE_MAX = 100`, `POLL_QUEUE_TTL = 30s`).
* **TURN Relay Fallback:** For symmetric NAT/restrictive firewalls, configure your own `coturn` server:
  * **Recommended:** `turn_secret` (matches `use-auth-secret` + `static-auth-secret` in `coturn`) automatically issues ephemeral credentials with a **12-hour TTL** (`TURN_CREDENTIAL_TTL`).
  * **Alternative:** Static `turn_server`, `turn_username`, and `turn_password`.
