🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Fehlerbehebung-und-FAQ)

## What can I do with ChatAssistant?

ChatAssistant is a video and voice intercom, doorbell console and messenger for Home Assistant. Call or chat from your dashboard, see who is at the door, and connect your landline, messenger accounts or an Xplora watch.

- **[Intercom & direct chat](Local-Intercom-and-House-Conference)**. Voice and video calls, ring all, house conferences with guest invites and participant audio controls. Encrypted direct chat with text, media, voice messages, reactions, replies, pinning, editing, deletion, forwarding, and saving to Brainstorm or to-do lists.
- **[Dashboard & call controls](Dashboard-Card-and-Usage)**. Sidebar or dashboard card with tile, detail and kiosk layouts, floating call dock, 🧪 screen sharing from a desktop browser, audio and camera controls, live face effects and custom ringtones.
- **[Doorbell & cameras](Doorbell)**. Doorbell for any camera, 🧪 QR doorbell for visitors without an app, live views and camera tabs, ring overlays, visitor snapshots, 🧪 door assistant, door opener, quick replies and mobile notifications.
- **[Baby monitor](Baby-Monitor)** 🧪. A tablet, phone or camera listens in the nursery and alerts you, with screensaver, sleep music, talkback, night light and room climate.
- **[Friends & room codes](Friends-and-Remote-Connections)**. Calls and chat between Home Assistant installations, PIN-protected friend invites, room codes with QR invitations, and optional TURN relay.
- **[Landline & SIP](Landline-via-FRITZBox)**. Incoming and outgoing calls via FRITZ!Box or a SIP provider, FRITZ!Box or CardDAV phone book sync, mobile contact picker in supported browsers, line selection, hold, transfer and 🧪 phone doorman for unanswered calls.
- **[Messenger accounts](Messenger-Modules)**. Telegram, WhatsApp (WAHA), Signal, 🧪 Discord and Matrix. Attachments, voice messages, search, media gallery, optional local archive, WhatsApp history import, scheduled messages, read-aloud, status updates and stories, and alerts for messenger calls.
- **[Messenger conversations](Messenger-Modules)**. Replies, reactions, editing, deletion, forwarding, read receipts, typing and online status, @mentions, sending and viewing locations, per-chat drafts, chat filters, emoji picker and starred messages. Availability varies by service and chat.
- **[Xplora watch](Xplora-Watch)**. Chat with media and voice messages, quick phrases saved in your Home Assistant profile across devices, watch sharing, calls, readings, location history, watch controls, school times and reminders.
- **[Captions, transcripts & AI](Transcription-Transcripts-and-AI)**. Live captions, transcription of voice messages and landline calls, searchable call transcripts with export, AI summaries and analysis, AI replies and translation in direct chats, Brainstorm suggestions and weekly reviews.
- **[Call log, statistics & alerts](Call-Log-Statistics-and-Push)**. Call history, call and messenger statistics, push with action buttons, Echo announcements, presence, muting individual contacts or chats, quiet hours, quiet mode and Do Not Disturb.
- **[Automations](Automations-and-Examples) · [Privacy and diagnostics](Privacy-and-GDPR)**. Automation templates and actions, events and sensors for your own automations, retention settings, personal data export and diagnostics downloads.

**Where do link previews appear?** In [messenger chats](Messenger-Modules#local-link-previews), the card previews the first public link as you type or read a message.

**Feature requests are welcome!** Is there something you’d like ChatAssistant to do? [Open a new issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) and tell us what would help.

**🧪 Experimental** · These features worked in tests but have yet to be tried on a wide range of real devices. This includes the baby monitor, door assistant, QR doorbell, phone doorman, family group and live translation, screen sharing with or without audio (also with friends), scheduled Echo volume and its exceptions, passive stations and reachability on all HA pages, and the Discord module.

**How did it work for you?** [Open a new issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) to tell us what worked and what went wrong. Include your device and browser or app. Reports on experimental features are especially helpful.

## Supported devices and known limitations

| Device or service | Requirements and limitations |
| --- | --- |
| Browser and HA app | House calls require WebRTC, HTTPS and microphone access. Video also requires a camera. CGNAT or restrictive firewalls may require a TURN relay. The [🧪 screen sharing device table](Local-Intercom-and-House-Conference#screen-sharing) shows who can share video and audio. |
| [Doorbell](Doorbell) | A button as `event.*`, `binary_sensor.*`, `button.*` or `input_button.*` or the [button in the card](Doorbell#ring-button-in-the-card) can ring. Live video needs an HA camera. Talking through the doorbell only works with Eufy. The Eufy T8200 supports P2P startup. For other models such as Reolink doorbells, first check which entities the HA integration provides. |
| [FRITZ!Box or SIP provider](Landline-via-FRITZBox) | Landline calls require the Asterisk phone app and a registered SIP line. |
| [Xplora watch](Xplora-Watch) | Requires HA Xplora Watch. Battery and charging sensors require a guardian account. |
| [Echo](Call-Log-Statistics-and-Push) | Announcements require Alexa Media Player. 🧪 Scheduled volume and its exceptions are experimental. |
| [Messengers](Messenger-Modules#the-five-messenger-modules) | WhatsApp requires WAHA and Signal requires the signal-cli REST API. Matrix has been tested with unencrypted rooms. Use your Matrix client for encrypted rooms. 🧪 Discord requires a bot. |

## My station is visible but does not ring

<details>
<summary>The station appears in the list but receives no calls</summary>

A 🧪 passive station can appear even when it cannot receive calls. Open the ChatAssistant card on the receiving device, turn off **Do not disturb** and call the station again from **Chat**.

</details>

<details>
<summary>The call appears without a ringtone</summary>

Check the station’s quiet mode switch and the device volume. If the switch turns back on every evening, check your automations for `chatassistant.set_quiet`.

</details>

## Why does the Marketplace offer an older version?

The default download is the latest stable release. You can try a pre-release by opening ChatAssistant in the Marketplace and choosing **⋮ → Redownload → Show beta versions**. Select the version and restart Home Assistant. For manual installation, choose the specific release and use its `chatassistant.zip`. [GitHub releases](https://github.com/nukleuz80/ha_chatassistant/releases)

## Camera or Microphone Is Blocked / Not Found

* **Cause:** Modern browsers block camera and microphone access on unencrypted `http://` pages.
* **Fix:** Open Home Assistant over **HTTPS** (Nabu Casa, reverse proxy, Tailscale Serve/Funnel) or `http://localhost`. Without HTTPS, ChatAssistant automatically falls back to listen-only (`recvonly`) mode.
* Check **⚙️ Settings → Calls & sound → Microphone & sound** to verify the selected device and run the 4-second loopback test.

## Do I need to forward router ports?

Local calls need no router changes. Room-code calls use a public signaling broker. Friends need an HTTPS route between homes, such as Home Assistant Cloud or a suitable tunnel. For the phone app, keep its internal ports on the local network.

## No Audio/Video with Friends or on Cellular Networks (CGNAT / Firewall)

* When both networks sit behind strict symmetric NAT, firewalls block direct UDP media packets.
* **Fix:** Configure your own `coturn` **TURN server** under *Configure → 🌍 Friends & remote access → TURN server & difficult networks* (preferably with `turn_secret` / `use-auth-secret`), and enable **Asymmetric signaling** if one side sits behind CGNAT.

## Landline: "Telefon" Tab Stuck on "Verbindet …" or Phone Book Errors

* **Add-on unreachable / wrong secret:** Check `binary_sensor.chatassistant_hub_landline_connected` and its attributes (`app_connected`, `registered`, `error`). The `secret` in the add-on options must match *ChatAssistant → Configure → 📞 Phone* (at least 16 characters).
* **Phone book errors (`phonebook_error`):**
  * Enable **TR-064** on the FRITZ!Box (*Home Network → Network → Network Settings → Allow access for applications*).
  * Ensure the FRITZ!Box user has permission for *Voice messages, faxes, FRITZ!App Fon and call list* (or *FRITZ!Box settings*).
* **Away from home:** If the phone registers but there is no audio, check the configured TURN/ICE settings and retry on your local Wi-Fi to narrow down the connection problem.

## Live Captions Don't Appear or Firefox Doesn't Support Browser STT

* **Firefox:** Does not support the browser Web Speech API (`browser`). Set up a Home Assistant STT integration (e.g. Whisper or Home Assistant Cloud) and set transcription mode to `auto` or `ha`.
* **Consent:** Live captions only transcribe speakers who explicitly consented when **Transcribe (captions)** was requested.

## Can WhatsApp or Signal ban or sign out my number?

* **Signal:** **Link to phone** leaves your account untouched; the phone stays the primary device. **Register new number** with a number that already runs on your phone signs the phone out. Use a secondary number for that.
* **WhatsApp:** Pairing creates a linked device like WhatsApp Web. WAHA is unofficial, though, so WhatsApp can ban the account (rare, often temporary, appeal possible). The phone number keeps working. Testing with a secondary number is safest. Details: [Messenger Modules](Messenger-Modules#setting-up-whatsapp).
* You can unlink at any time on the phone under *Linked devices*.

## Discord: Messages Arrive Without Text

* In the Discord Developer Portal under **Bot → Privileged Gateway Intents**, enable **Message Content Intent**.

## Telegram Doorbell: Missing Photo or `/ca_door` Ignored

* **Missing photo:** Add to `configuration.yaml`:
  ```yaml
  homeassistant:
    allowlist_external_dirs:
      - /config/chatassistant
  ```
* **`/ca_door` ignored:** For security, `chatassistant_door_unlock_requested` only fires when `telegram_chat_id` is configured in ChatAssistant options.

## Android Push Shows Only Three Action Buttons

* This is an Android notification limit (first quick reply, *Reply …* for custom text, and *Decline*). On **iOS**, long-pressing the notification reveals up to 6 quick replies.

## Browser Still Shows an Old Card Version After Updating

* The card header shows the active version (e.g., `the installed version`). If an older version appears, clear the browser cache or reload the Companion app.
* If it is still there, remove the obsolete `/local/chatassistant/chatassistant-card.js` dashboard resource.

### Reload stations remotely

After an update, an open page may still show the old card. **A reload requires an explicit request.**

1. Reload your own page and open **Stations** as an administrator. Both the list and the tiles flag outdated cards.
2. Select **Reload** for one station or **Reload all outdated** for several. You can also use the [administrator action](Services-and-Events#chatassistantreload_cards).
3. The station row shows the progress and any reason for waiting. Each connected tab of the station waits for five idle seconds. If tabs register separately, they also wait for a call or baby monitor session in the registered tab to end. Forwarding the request between tabs requires a browser that allows local communication through `BroadcastChannel`.

Tabs wait during ringing, calls, conferences, landline calls, baby monitoring (sending or watching), door and camera views and recordings. They also wait for open ChatAssistant dialogs, unsent text or attachments, Home Assistant settings and the dashboard editor. This includes Xplora recordings and attachments as well as media transfers in direct chats. In other cards, ChatAssistant only detects changes in the focused field. Save your work first.

- **No answer** appears after 15 seconds. Cards released before this feature need one manual reload on the device. For a temporary connection problem, choose **Try again**.
- **The older card is still active** means the tab could not reload safely or the update did not take effect. Each tab records one attempt per target version in session storage. If storage is blocked, the tab stays open. Reload on the device and clear the browser cache if needed.
- **Not reachable** means the station did not receive the request. Offline requests are never queued. Friends and passive pages are excluded.

## What should I include in a bug report?

Include the ChatAssistant version from the card header, the browser or Companion app, and the steps that reproduce the problem. If the problem persists, use the [diagnostics download](Privacy-and-GDPR#download-diagnostics).

## Why can I receive messages from a friend but cannot reply?

Incoming messages do not prove that the return route works. Check the friend menu or chat on both sides. If the name cannot be resolved or the private address is refused, use a room code or configure an external HTTPS address on the inviting side. For a LAN or Tailscale, [allow each other’s exact origins](Friends-and-Remote-Connections#friends-on-a-lan-or-tailscale). If the QR warning says the address is missing, set it and generate a new code before sharing.

For a certificate error, check the hostname, certificate chain and expiry. For no response, check the route, firewall and port. Re-enter the matching PIN or request a new invitation if the old one expired or was used. A missing ping response means unreachable. Only a successful reply without version information suggests an older version.
