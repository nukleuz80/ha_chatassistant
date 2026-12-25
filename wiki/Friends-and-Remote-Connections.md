🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Freunde-und-Remote-Verbindungen)

All ways to call beyond your local network: **Friends** (other Home Assistants), **Room-Code** (no HA URL needed), and **Multi-Provider Federation**.

## Comparison: Which Method Should You Use?

| Method | Remote Requirement | Presence / Status | Recommendation |
| :--- | :--- | :--- | :--- |
| **🤝 Friends** | Own Home Assistant + ChatAssistant + external HTTPS URL | Live reachability, `binary_sensor.…_online`, invite into house conferences | **Best choice** between two Home Assistant homes |
| **🔑 Room code** | Access to a ChatAssistant card in a browser | **In the room and ready** once both are connected, savable as **Room friend** | Without exchanging Home Assistant URLs |
| **🌐 Partner Federation** | Own HA + fixed URL + shared secret | Permanent hook incl. Cloudflare Access, Tailscale, TURN, polling | Special setups / legacy compatibility |

---

## Friends (Other Home Assistants)

The card's **Chat** tab includes a **Friends** section (e.g., grandma or a buddy running their own Home Assistant). Once paired, one tap starts a voice or video call including call chat, media, and transcription.

### Screen sharing

**🧪 Experimental** · For video calls with friends, enable **Calls with external friends and guests** under [Screen sharing](Settings#3-screen-sharing-screen_share).

| Device or app | Share your screen | Share audio |
| --- | --- | --- |
| Chrome on a PC over HTTPS | Yes | Optional, off by default |
| Desktop Edge, Firefox or Safari over HTTPS | Yes | No |
| HA app on iOS or Android, mobile browsers | View only | No |
| HA app on Mac | Untested | Untested |

When sharing is enabled, the button appears greyed out if permission is missing, the connection is insecure or the device is unsupported. Tap it for the reason and possible solutions. Disabling sharing entirely hides the button.

### Inviting & Pairing

1. **Friends → Add → "Create invitation code":**
   * **Just me:** Only visible to you on all your devices, and only your devices ring.
   * **Shared contacts:** Visible to everyone in the house.
2. Send the generated code (`CAF2.…`) to your friend via messenger or show the **QR code** and share the **12-digit one-time PIN** separately (older codes remain supported). The code is valid for **24 hours and single use**.
3. In their own card, your friend selects **Friends → Add → Scan QR code**, then **Start camera** or **Choose image** for a photo or screenshot. The card reads the image locally. They can also paste the code or link under **Enter invite code**.

With an external HA URL, the QR code links to the sender’s card and opens **Accept invitation** with the code filled in. To connect two households, scan the QR code in your own card, since the link points to the other household. Without an external HA URL, the QR code contains just the code.

If you have saved HA friends but no valid return address, Home Assistant displays a warning under **Repairs**. Check your external address under **Configure → 🌍 Friends & remote access → Own addresses**. The warning clears when the address is valid.

### Management & Online Sensors

* Use the **`⋮`** menu to **rename**, move to shared contacts, or **remove** a friend (removing deletes the friendship on both sides).
* Every **5 minutes**, Home Assistant checks reachability and updates `binary_sensor.chatassistant_hub_<name>_online` (attributes: `last_seen`, `last_talked`, `in_call`, `shared`).
* **Privacy for sensors:** Because Home Assistant entities are visible to all household users, sensors for **personal friends** start disabled — the owner can enable them under *Settings → Entities*.
* **Friends in House Conferences:** Tap `⋯ → 👤+` during a house conference to invite up to three friends simultaneously as guests.

### Grandparents network (beta)

A help button or smoke detector in one household alerts a befriended household.

1. Connect both households as shared friends.
2. In the sending household, open **Configure → 🏠 Intercom & card → 🛟 Grandparents network**. Choose the friend and the binary sensor for the help button or smoke detector, then turn on **Send to this friend**.
3. In the receiving household, turn on **Receive from this friend** and choose the **Phones for critical alerts**.

Critical alerts ring even with the silent switch, a Focus or quiet hours. On an iPhone, critical alerts must be allowed. Echo devices can announce the alert as well. Only the type, help or smoke, is transmitted.

> ⚠️ The grandparents network does not replace emergency services or a certified alarm system. If delivery fails, only the sending household sees a notice. There is no second attempt.

### Share sensors with a friend's home

One home shows selected sensors to a befriended home, view only. Use it to check that all is well at the grandparents', or let a neighbor look after your home while you are on holiday.

1. Connect both households as shared friends.
2. Under **Configure → 🏠 Intercom & card → 🏡 Share sensors with a friend's home**, choose the friend and the sensors.
3. If you like, set the last day with **Share until**, then save.

The other home gets one device with the name under which the friend is saved there. The sensors can be used in dashboards and automations. To stop, clear the selection and save. They then disappear again.

* **Possible are** on/off sensors and sensors with a number, at most 50 per friend. Text, images and locations are never transmitted, and a friend's sensors are not passed on.
* **Speed:** On/off sensors arrive within a few seconds, measurements at most once a minute. A sensor that is on for only a few seconds can be missed.
* **Reachability:** The receiving home must be reachable from outside. If nothing arrives for 15 minutes, the sensors become unavailable there.
* **Voice assistants:** Shared sensors are not exposed to Assist, Alexa and Google in the other home at first. An administrator there can expose them one by one.
* **Visibility:** Every user in the other home can see the sensors with their display names. Fresh values also show that your home is online, even if you are invisible to the friend. Windows and motion also reveal whether someone is at home. Values already recorded stay in the history there.
* **Receive nothing:** Disable the friend's device under *Settings → Devices*.

If **Status** in the form says that the other home needs an update, ChatAssistant has to be updated there first.

> ⚠️ This is not an alarm system. If power or internet fails there, it only shows after up to 15 minutes. Never let doors, heating or alarms depend only on values from another home.

### Security

* Every friendship generates its **own random 256-bit secret**, exchanged over HTTPS during code redemption (the invite code itself only carries a one-time key).
* Invalid secrets and codes count toward Home Assistant's IP ban protection.
* Personal friends are served exclusively to their owner; shared contacts can only be renamed or deleted by administrators.
* Both sides require external HTTPS access (Nabu Casa or custom external URL).

---

## Room code & Magic Invite

A room code connects two ChatAssistant cards without exchanging Home Assistant URLs. Each person needs access to a card. The invitation includes a code and the side to select. The public broker and any STUN or TURN servers in use can see connection data such as your public IP address. The broker also sees the room code, names and the Home Assistant address you used to open the card. The other person can learn your IP address too.

1. Open **⚙️ Settings → Friends & remote → Room code**.
2. Agree on a shared codeword (e.g., `buddy-chat-2026`) or tap **New** to generate a random code (`ca-…`).
3. Pick **Side 1** or **Side 2** and tap **Copy invitation** to send the invite text. *(If both picked the same side, tap **Swap** to swap.)*
4. Once both join, the partner shows **In the room and ready** on the **Chat** tab. The connection is coordinated through `0.peerjs.com`. Audio and video stay encrypted with DTLS-SRTP even when sent through a TURN relay.

### Saving Room Friends

When a room partner is visible on the **Chat** tab, tapping **`☆`** saves that room as a **room friend** (personal or shared) in Home Assistant's protected storage (`.storage/chatassistant.friends`). On any of your devices, tap **Connect** to jump back into that room with one click.

---

## Multi-Provider Federation & TURN Relay (optional)

For advanced setups or legacy pairing, direct instance federation (`/api/chatassistant/remote_signal`) remains available under *Settings → Devices & services → ChatAssistant → Configure → 🌍 Friends & remote access*:

* **Providers:** `Nabu Casa`, `Cloudflare Tunnel` (with optional Access service tokens `CF-Access-Client-Id` / `CF-Access-Client-Secret`), `Tailscale`, or `Custom URL`.
* **Asymmetric Signaling (Polling Mode):** When one side sits behind strict CGNAT without a reachable incoming URL, it polls the remote partner actively (`POLL_QUEUE_MAX = 100`, `POLL_QUEUE_TTL = 30s`).
* **TURN Relay Fallback:** For symmetric NAT/restrictive firewalls, configure your own `coturn` server:
  * **Recommended:** `turn_secret` (matches `use-auth-secret` + `static-auth-secret` in `coturn`) automatically issues ephemeral credentials with a **12-hour TTL** (`TURN_CREDENTIAL_TTL`).
  * **Alternative:** Static `turn_server`, `turn_username`, and `turn_password`.

---

## Tailscale Access in 5 Steps

Connect two Home Assistant instances or your phone to ChatAssistant without a public domain or router port forwarding:

1. **Install Tailscale on Home Assistant:** Install and start the official Home Assistant **Tailscale** add-on via *Settings → Apps → App store* (see [Installation & Setup](Installation-and-Setup)).
2. **Sign in & enable Tailnet features:** Log in through the add-on Web UI and enable **MagicDNS** and **HTTPS certificates** in your Tailscale admin console.
3. **Expose Home Assistant (Serve / Funnel or shared Tailnet):**
   * *Same Tailnet or Node Sharing:* `https://<node>.<tailnet>.ts.net` (proxied to `localhost:8123`) connects directly over WireGuard without exposing a public endpoint.
   * *Friends outside your Tailnet:* Enable **Tailscale Funnel** on the node so your friend can pair with an encrypted `CAF2.…` invite code.
4. **Verify your address in ChatAssistant:** As an administrator, open *Settings → Your addresses* in the card — the detected Tailscale URL appears automatically for copying (or add it under *Configure → 🌍 Friends & remote access → Own addresses*).
5. **Pair via `CAF2.` code + PIN:** Generate an encrypted invite under *Friends → Add → Create invitation code* and share the code and 12-digit PIN over separate channels. ChatAssistant stores the friend URL encrypted at rest and masks it in logs as `[tailscale#…]`.

---

## Troubleshoot a connection

If pairing fails, check whether you can reach the other Home Assistant over HTTPS. If signaling works but audio or video does not, check TURN and test the connection on both Wi-Fi and cellular data. If a room stays offline, check the code and that the two cards use different sides. See [troubleshooting](Troubleshooting-and-FAQ) and [diagnostics downloads](Privacy-and-GDPR#download-diagnostics).
