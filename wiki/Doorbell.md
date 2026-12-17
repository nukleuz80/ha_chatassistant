🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Türklingel)

When the doorbell rings, every open ChatAssistant station shows the camera at once, on any Home Assistant page if you want. Phones with the Companion app get a push with a picture, even when the app is closed. The door only opens through a script you choose.

## Setup

Under **Settings → Devices & services → ChatAssistant → Configure → 🔔 Doorbell image & live view** you add one profile per doorbell. The wizard suggests cameras, matching ring entities and event images and says why. All fields are listed under [Settings → Doorbell](Settings#7--doorbell-image--live-view-doorbell).

## Overlay in the card and on every page

* Ring signals can be `event.*` or `binary_sensor.*`; `event.*` is preferred.
  Every selected connected local station opens the overlay immediately.
* The latest event image or camera proxy appears first; go2rtc WebRTC/MSE takes
  over after the first decoded video frame.
* For Eufy cameras, the P2P stream is started in parallel when the ring arrives
  and the camera is idle. The poster remains immediate while the T8200 wakes and
  delivers its first live frames.
* The default live source is the Home Assistant `camera.*`; go2rtc remains an
  optional advanced fast path.
* **Open door** asks for one confirmation and then calls only the configured
  `script.*`. The raw relay or `switch.*` is never exposed to the card.
* During an active house conference or landline call, the doorbell stays compact
  in the persistent dock and does not interrupt the call.
* Concurrent rings remain separate and show as profile tabs; unlock actions stay
  attached to the selected doorbell.
* Optionally, an already configured station can enable **ChatAssistant →
  Settings → Calls & sound → Doorbell on all HA pages**. The same ChatAssistant
  runtime then starts after a direct reload on `/history`, `/energy`, settings
  or any other Home Assistant page and displays the full-screen overlay.
* This is deliberately per device and off by default. Other signed-in HA users
  and new browsers are not turned into doorbell stations automatically.
* If an optional go2rtc stream fails, the player automatically retries the direct
  `camera.*` entity after a short poster-first wait.
* With the Companion App fully closed no live overlay can appear. Use
  [Push to phone](#push-to-phones-companion-app) in the profile for that case.
* No additional recording: poster and video stay on the Home Assistant/go2rtc
  path.

## Camera tabs

1. As an administrator, go to **Settings → Devices & services → ChatAssistant → Configure → Cameras**. Add a `camera.*` entity and give the tab a name. If you have go2rtc, you can enter its stream name. Use the same menu to edit or remove a camera.
2. Open the camera icon in the card. Doorbell profiles with a camera also appear here. A doorbell tab shows recent rings and push delivery status. Where configured, the door control asks before running the unlock script.
3. Use **Live**, the sound control or full screen in the player. The camera view pauses after two minutes or when you leave it. Use the play button to reopen the live view.
4. To hide a tab on one device, go to **Settings → Device → Cameras** in the card and choose **Hide** next to the camera.

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_camera_desktop.png" alt="Doorbell camera tab and recent rings on desktop" width="640">
<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_camera_mobile.png" alt="Doorbell camera and its controls on a phone" width="300">

## Push to phones (Companion app)

A profile can notify phones with the Home Assistant app. The push arrives even when the app is closed or no Home Assistant page is open, which is exactly when the overlay cannot appear.

* It shows the event image, the live camera on long press, and on iPhone it comes through as time-sensitive even in Focus mode.
* **View** opens Home Assistant, where the overlay is still running.
* Optionally there is an **Open door** button. It needs a door-opener script in the profile, the phone asks to unlock first, and it only works while it rings (3 minutes at most). Off by default.
* Set it in the profile: **Push to phones (Companion app)** and **"Open door" button in the push**.

> [!NOTE]
> 🌍 Leaves your home: the push goes through Apple or Google. To leave names out: *Privacy → Anonymize Echo announcements & push notifications*.

## Event for automations

Every accepted ring fires `chatassistant_doorbell_event` (`profile_id`, `profile_name`, `ring_entity`, `camera_entity` …), see [Services & Events](Services-and-Events#chatassistant_doorbell_event).

## Doorbell Snapshot Bridges (`telegram_bot` & `notify.*`)

Separate from the messenger tabs, *Configure → 🌐 Remote connection & room code → Call alerts via Home Assistant services* supports automatic visitor alerts:

* **Telegram Bridge (`telegram_bot`):** Sends a snapshot from `/config/chatassistant/snapshots/` on ring events (requires `allowlist_external_dirs: [/config/chatassistant]` in `configuration.yaml`) with inline buttons:
  * `[📦 Leave package]` / `[⏳ Coming soon]` → Sends quick replies into active station call chats
  * `[🔓 Open door]` → Fires `chatassistant_door_unlock_requested` *(requires `telegram_chat_id` to be configured for sender verification!)*
  * `[🚫 Dismiss]` → Cancels the call
  * Text replies in Telegram appear live in active call chats with a blue `✈️ Telegram` badge.
* **WhatsApp & Signal Bridges (`notify.whatsapp` / `notify.signal`):** Send visitor snapshots and notifications to configured recipients.

## Troubleshoot

If the view stays on a still image, try **Live** and check the same camera in Home Assistant. If you entered a go2rtc stream name, check the name and that the stream plays in go2rtc. The card can fall back to the Home Assistant camera.

If a ring does not appear, test an enabled profile with [`chatassistant.test_doorbell`](Services-and-Events#chatassistanttest_doorbell). If the test opens the overlay, check the profile’s trigger entity and conditions.
