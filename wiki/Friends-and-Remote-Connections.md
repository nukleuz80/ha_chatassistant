🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Freunde-und-Remote-Verbindungen)

All ways to call beyond your local network: **Friends** (other Home Assistants), **Room-Code** (no HA URL needed), and **Multi-Provider Federation**.

## Comparison: Which Method Should You Use?

| Method | Remote Requirement | Presence / Status | Recommendation |
| :--- | :--- | :--- | :--- |
| **🤝 Friends** | Own Home Assistant + ChatAssistant + reachable HTTPS URL | Live reachability, `binary_sensor.…_online`, invite into house conferences | **Best choice** between two Home Assistant homes |
| **🔑 Room code** | Access to a ChatAssistant card in a browser | **In the room and ready** once both are connected, savable as **Room friend** | Without exchanging Home Assistant URLs |
| **🌐 Partner Federation** | Own HA + fixed URL + shared secret | Permanent hook incl. Cloudflare Access, Tailscale, TURN, polling | Special setups / legacy compatibility |

---

## Friends (Other Home Assistants)

The card's **Chat** tab includes a **Friends** section (e.g., grandma or a buddy running their own Home Assistant). Once paired, one tap starts a voice or video call including call chat, media, and transcription.

### Friends on a LAN or Tailscale

Before sharing the QR code, read the address warning. Each administrator opens **Configure → Friends & remote access → Allow friends in the home network** and enters the other home’s exact HTTPS origin, for example `https://peer.example:8123`. Both homes must resolve the name, trust the certificate and reach the specified port. Send the PIN separately.

The contact starts offline. Current versions check both directions with a ping and a return ping. An older peer may only answer the outgoing ping. If the check fails, open the friend menu or chat for the reason. Removing an origin blocks further private requests, including removal notifications. To remove the contact on both sides, remove it before revoking access.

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

### Share a personal friend

Open **Friends** in the card and tap **Share with everyone** beside the contact. Only an administrator who owns the personal contact can do this. Check the name before confirming. Everyone in your home will see the contact and can receive new messages and calls. For a room friend, everyone also gets the room code. You cannot undo this change.

The change takes effect immediately in your home only. You do not need a new invitation. Access to earlier chats, call logs and transcripts stays the same. The shared contact’s timestamps start at conversion. The online sensor keeps its entity ID and stays enabled or disabled as before.

### Management & Online Sensors

* Use the **`⋮`** menu to **rename** or **remove** a friend (removing deletes the friendship on both sides). Administrators can also choose **Move to shared contacts** for their own personal friends.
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

### Share entities

Going away for a week? You can let a neighbour check a leak detector or the greenhouse temperature until you return. **Nothing is shared by default.** Both homes must have Home Assistant and save each other as shared friends. Personal contacts and room codes do not qualify.

If the household selector is missing, [share your personal HA friend](#share-a-personal-friend) or add a shared HA friend. Each household must do this separately. Sharing the contact alone sends no readings.

1. As an administrator, open **ChatAssistant → Configure → 🏠 Intercom & card → 📡 Share entities**. Choose the household. If prompted, ask the friend to update ChatAssistant.
2. Select up to 50 binary sensors, numeric sensors or devices listed below. Check the display names for personal information. Text sensors and readings received from another friend are excluded.
3. Optionally select the last day. Both homes enforce midnight after that day in the sender’s time zone, even across a restart. Leaving the date blank lets sharing continue indefinitely. Saving reloads ChatAssistant and ends active calls.

**Everyone in the other home can see the readings.** Window and motion sensors may reveal whether anyone is home. The friend gets a device with the locally saved household name and enabled entities. Sharing starts with read-only access. Disable that device in Home Assistant to stop using the readings. Assist, Alexa and Google Assistant start with access off. An administrator can expose individual sensors later. An AI assistant may then read names supplied by the other home.

The full list contains a short display name, current reading or unavailable status, unit, device and state classes, an opaque per-friend identifier, send time and expiry. It omits source entity IDs, device details, areas, other attributes and history. Renaming a registered source preserves its mirror ID. Removing a source or clearing the selection removes the corresponding mirrors on the next successful delivery. Revocations are retried while the friend is offline. Removing the friend or reaching the end date removes the device. Recorded history remains in the receiving home. Check automations for references to removed entities.

Only the receiving home needs to be reachable for delivery. Explicitly approved home network origins work too. Binary changes normally leave within a second, at most once every five seconds. Numeric changes are grouped by minute. A full refresh runs at least every five minutes. After a restart or 15 minutes without a list, readings are unavailable until the next list. The receiver limits new registry entries to 150 per friend per UTC day to prevent repeated replacements from filling the registry.

**This cannot replace an alarm system.** A lost connection can delay warnings and a compromised friend can send false readings. Never use these readings alone to unlock a door or control an alarm.

### View shared sensors in Chat

On the **Chat** tab, choose **List view** or **Tile view** next to **Stations**. The choice also applies to the friends below. Home Assistant remembers your view and sensor order for your account across devices.

* **List** – Open **More → Shared sensors → Next** for a friend. On a phone, tap **⋮** to expand the actions first. You can also tap the gauge there to go straight to the readings.
* **Tiles** – Each tile shows up to three live readings. Tap **All sensors** to see every reading and control from that friend.
* **Order** – With more than three sensors, use the arrow buttons or the ↑ and ↓ keys to move them. Select **Save** to show the first three on your tile. Sensors start in name order. New sensors go at the end and removed sensors disappear.

Values keep updating while the dialog is open. Only incoming sensors you have permission to read appear here. Missing readings show **Unavailable**. Friends without shared sensors have no sensor menu entry.

### Let a friend control a device

1. In **Share entities**, select a device under **Share states**. Then select it again under **Also allow control** for this one household. Leave the second field empty to share only the state. Only choose equipment that is safe to operate when nobody is there.
2. Registered lights, switches, input booleans and fans support **on/off**. Covers offer **open**, **stop** or **close** only when the device supports the action. Doors, garages, gates, locks, alarm panels, scripts, scenes, buttons, identifiable groups and incoming mirrors are excluded. Check that each selection operates just one device. Some integrations do not identify their groups. Both homes need the control feature and a working connection in both directions. Older versions with sharing support receive read-only states.
3. In the receiving home, open **Shared sensors** or use a tile. People with read and control permission can operate the device. The switch or cover shows the last reported state. If confirmation fails, check the device before trying again. A timeout can occur even if the device moved.
4. To allow HA actions or automations, a receiving administrator must choose the friend under **Share entities** and explicitly select the incoming devices under **Allow HA actions and automations**. If the entity type changes between switch and cover, approve it again. For voice control, also expose the corresponding switch or cover to the assistant in Home Assistant.

If a device goes offline, its grant remains in place across restarts. You can still remove the device from the selection. Commands remain blocked until the device reports a valid state again.

**Revoke control** by clearing the second selection and saving. The sharing home immediately rejects new commands, even while the other home still shows the controls. The next delivered list replaces each control with a binary sensor. Check dashboards and automations after a change of entity type. The sharing home records requests in its logbook under the local friend name. It accepts up to ten fresh requests per minute per friend. Keep both clocks synchronized within 30 seconds.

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
