🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Fehlerbehebung-und-FAQ)

Solutions for common questions about WebRTC, HTTPS, Friends, Landline, Messengers, Transcription, and caching.

## Camera or Microphone Is Blocked / Not Found

* **Cause:** Modern browsers block camera and microphone access on unencrypted `http://` pages.
* **Fix:** Open Home Assistant over **HTTPS** (Nabu Casa, reverse proxy, Tailscale Serve/Funnel) or `http://localhost`. Without HTTPS, ChatAssistant automatically falls back to listen-only (`recvonly`) mode.
* Check **⚙️ Settings → Microphone & sound** to verify the selected device and run the 4-second loopback test.

## Do I Need to Forward Router Ports?

* **No, never!**
  * Local calls signal internally over Home Assistant's WebSocket.
  * Anonymous **Room-Codes** use `0.peerjs.com` and STUN.
  * **Friends** communicate over HTTPS between your external Home Assistant URLs.
  * **Landline** connects through `addon/telefon` and Home Assistant's WebSocket proxy (`/api/chatassistant/phone/ws`).

## No Audio/Video with Friends or on Cellular Networks (CGNAT / Firewall)

* When both networks sit behind strict symmetric NAT, firewalls block direct UDP media packets.
* **Fix:** Configure your own `coturn` **TURN server** under *Configure → 🌐 Remote connection & room code → TURN server & difficult networks* (preferably with `turn_secret` / `use-auth-secret`), and enable **Asymmetric signaling** if one side sits behind CGNAT.

## Landline: "Telefon" Tab Stuck on "Verbindet …" or Phone Book Errors

* **Add-on unreachable / wrong secret:** Check `binary_sensor.chatassistant_hub_landline_connected` and its attributes (`app_connected`, `registered`, `error`). The `secret` in the add-on options must match *ChatAssistant → Configure → ☎️ Landline* (at least 16 characters).
* **Phone book errors (`phonebook_error`):**
  * Enable **TR-064** on the FRITZ!Box (*Home Network → Network → Network Settings → Allow access for applications*).
  * Ensure the FRITZ!Box user has permission for *Voice messages, faxes, FRITZ!App Fon and call list* (or *FRITZ!Box settings*).
* **Away from home:** SIP registration succeeds remotely, while live cellular voice audio will require the upcoming TURN relay for `addon/telefon`.

## Live Captions Don't Appear or Firefox Doesn't Support Browser STT

* **Firefox:** Does not support the browser Web Speech API (`browser`). Set up a Home Assistant STT integration (e.g. Whisper or Home Assistant Cloud) and set transcription mode to `auto` or `ha`.
* **Consent:** Since v2.11.48, live captions only transcribe speakers who explicitly consented when **Mitschreiben (`CC`)** was requested.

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

* The card header shows the active version (e.g., `v2.34.0`). If an older version appears, clear the browser cache or reload the Companion app.
* When upgrading from v2.8.0 or older, remove the obsolete `/local/chatassistant/chatassistant-card.js` dashboard resource.
