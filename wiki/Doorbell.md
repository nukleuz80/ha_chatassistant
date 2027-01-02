🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Türklingel)

When the doorbell rings, every open ChatAssistant station shows the camera at once, on any Home Assistant page if you want. Phones with the Companion app get a push with a picture, even when the app is closed. You choose the door opener and confirm before opening.

## Doorbell pictures

**Take a picture when the doorbell rings** is off for each doorbell. Enable it only for your own entrance. ChatAssistant waits up to 15 seconds for an event image updated after the ring or a change in the camera picture. Home Assistant can return a cached picture without a timestamp. ChatAssistant uses the first camera picture only for comparison and skips unchanged pictures. Only administrators can open and delete thumbnails in ring history. Private storage holds up to 50 pictures across all doors. Snapshot retention days also apply here. Call snapshots have a separate limit.

**Ring message** stays off without recipients. Approve chats under **Configure → Messengers → Contacts for automations**. Then select them under **Messenger contacts for rings** in the doorbell profile. Repeat both steps after an account change. Use `{doorbell}` for the name, `{time}` for local time, `{person}` for the recognised form of address and `{visitor}` for the latest available visitor statement from a door dialogue with transcription consent. Missing values are blank. The cooldown starts when a ring qualifies for chat delivery and defaults to 60 seconds per doorbell. It survives an integration reload and applies even if delivery fails. ChatAssistant checks each selected person and group member at the ring and again before each send. A home or unknown status blocks delivery. Equal start and end times allow all day. Windows can span midnight.

**Add a sign-in link to the door view** is off for each doorbell. Save a door opener first, then reopen the profile. If you have approved messenger contacts, you can enable the link. This shares the external Home Assistant address and the door and ring IDs with the messenger and chat. Without an external URL the message omits the link. The link contains no token and grants no access. After sign-in, authorised users see the live picture. The history table opens with the matching ring highlighted while it is still listed. The usual door view rules still apply after the ring expires. Opening the door requires door permission and confirmation in the “Open door” dialog.

ChatAssistant makes one attempt per selected chat. With capture enabled, the text becomes the caption. If no picture arrives within 15 seconds or the service cannot send captions, only text is sent. Another ring at the same door ends the previous wait for a picture. Test rings skip capture and chat delivery. Chat conditions leave capture and phone notifications unchanged.

## Setup

### Use a camera and separate parts

1. Open **Configure → Intercom & card → Cameras**. Add or edit a camera and turn on **Use as doorbell**. The switch is off by default.
2. Select the ring button and optionally an opener, local stations and phones. Leaving stations empty reaches all local stations. Leave phones empty to keep push off. If a profile already uses the camera, check **Link existing profile**. When choosing another profile, review its settings before saving.
3. Save to activate the profile. The camera and doorbell share one tab. You can still speak through the configured camera and use the selected voice. Change event filters, messenger delivery and other advanced settings under **Door assistant**. Both forms edit the same profile.

Turning the option off keeps the camera tab and disables the profile without losing its settings. Removing the tab deletes only a profile created from that camera form. An existing profile you linked stays in place.

Switches and toggle helpers ring only when they change from off to on. They stay silent during startup, when restoring a state and when returning from unknown or unavailable. Buttons and button helpers ring on the first press from the unknown state.

**Door opener.** A button or helper button is pressed once. A switch turns on for 1–10 seconds (default 3). Another press leaves the timer unchanged. The server also tries to turn the switch off on disconnect, reload, unload, shutdown or a failed start. After three failed attempts, check the door immediately. **Set a hardware pulse on the device whenever possible. Home Assistant cannot turn the switch off after a crash.** Opening the door from a push notification requires a script. Never use an opener script to prepare a stream.

### Set up in the card

Every camera in Home Assistant can become a doorbell, even without a button of its own. As an administrator, open **Settings → Doorbell → Doorbell with camera → Set up** in the card:

1. **Camera.** Cameras with a detected doorbell button are at the top.
2. **Bell.** Use the detected button, another button from Home Assistant or only a button in the card. If a button reports several kinds of events, for example ringing and motion, choose the right one under **Rings on**.
3. **Door opener.** Choose a lock, a script or none.
4. **Test.** Enter a name, choose the devices and tap **Test ring**. Only **Done** saves. ChatAssistant then reloads briefly and running calls end.

A remote without an entity of its own rings through an automation: create a helper button (`input_button`) in Home Assistant, let the automation press it and choose it in step 2.

### Ring button in the card

The **Ring** button appears in the camera tab and is off by default. Every signed-in user who may see the camera and whose device shows this doorbell can ring, at most once every ten seconds. The device that rings does not show the ring window. The camera view of this doorbell has no door opener; on the other devices it is in the ring window. The door can only be opened after a ring, for up to three minutes or while the door assistant talks to the visitor. The device that rang last can never do it. If the ring duration is longer than three minutes, that applies.

> [!IMPORTANT]
> If a tablet hangs outside, use a separate account without permission to control the door opener and put the tablet in kiosk mode.

### Lock as door opener

A lock (`lock.*`) is unlocked. If it can also pull the door open, you set that in step 3. The card asks first and Home Assistant checks whether you may control the lock. The push notification has no button for it. Locks that ask for a code are not supported.

### All fields

You can also configure push, ring duration, Eufy and the door assistant in the full profile. Under **Settings → Devices & services → ChatAssistant → Configure → 🚪 Door assistant → 🔔 Doorbells and operating mode** you add one profile per doorbell. Check the suggested camera, button and event image under **Advanced**. All fields are listed under [Settings → Door assistant](Settings#7--doorbells-and-operating-mode-doorbell).

## Overlay in the card and on every page

* Ring signals can be `event.*`, `binary_sensor.*`, `button.*`, `input_button.*`, `switch.*` and `input_boolean.*`.
  Every selected connected local station opens the overlay immediately.
* The latest event image or camera proxy appears first; go2rtc WebRTC/MSE takes
  over after the first decoded video frame.
* ChatAssistant reuses an active Eufy stream. If the camera is idle, ringing starts the P2P stream. If a stream hangs, ChatAssistant restarts it once. If the connection to the Eufy app breaks, ChatAssistant tries to reload the integration at most once every ten minutes.
* The default live source is the Home Assistant `camera.*`; go2rtc remains an
  optional advanced fast path.
* **Open door** asks for one confirmation and then calls only the chosen
  opener. The raw relay or `switch.*` is never exposed to the card.
* During an active house conference or landline call, the doorbell stays compact
  in the persistent dock and does not interrupt the call.
* Concurrent rings remain separate and show as profile tabs; unlock actions stay
  attached to the selected doorbell.
* **🧪 Experimental** · In the card, open **Settings → Calls & sound → On all HA pages**. Select **Enable on this device** and **Doorbell**. The overlay then appears on HA pages without the card if the integration allows it. This setting is per device and off by default.
* If an optional go2rtc stream fails, the player automatically retries the direct
  `camera.*` entity after a short poster-first wait.
* With the Companion App fully closed no live overlay can appear. Use
  [Push to phone](#push-to-phones-companion-app) in the profile for that case.
* No additional recording: poster and video stay on the Home Assistant/go2rtc
  path.

**Still image · refreshes every 2 s** means the card is fetching individual images. **Live** indicates streaming video. Tap the status for a brief diagnostic report.

## AI door assistant

**🧪 Experimental** · Off by default. In the doorbell profile, **Who answers the doorbell?** sets who talks to the visitor:

* **Classic AI (station).** A station at the door talks using its microphone and speaker. The Assist pipeline, public answers and visit types are under **Configure → 🚪 Door assistant → 🤖 Classic AI (station)**. [Setup and visit types](Settings#visit-types)
* **The doorbell answers.** A Eufy doorbell asks what the visitor wants. [Autonomous door assistant](Autonomous-Door-Assistant)

With classic AI, tap **Let AI answer** on the station at the door when the bell rings. Or select a station in the options that takes over by itself after 15 seconds. Keep the card open there and allow microphone access and audio playback. The assistant introduces itself and never unlocks the door. You can correct the visit type above the transcript.

Approved residents can intervene via Telegram with a quick reply or their own text. A photo is optional. For two-way audio, tap **Answer** on a second eligible admin station during the AI conversation. This stops the assistant and transcription. Switch between **Speak** and **Listen**.

## Camera tabs

1. As an administrator, go to **Settings → Devices & services → ChatAssistant → Configure → 🏠 Intercom & card → Cameras**. Add a `camera.*` entity and give the tab a name. If you have go2rtc, you can enter its stream name. Use the same menu to edit or remove a camera.
2. Open the camera icon in the card. Doorbell profiles with a camera also appear here. A doorbell tab shows recent rings and push handoff status. Where configured, the door control asks before opening.
3. Use **Live**, **Listen** or full screen in the player. The camera view pauses after the time chosen under **Settings → Device → Live view runs for** (two minutes by default, ten minutes or while the view is open) or when you leave it. Use the play button to reopen the live view.
4. Administrators can tap **Take picture** in any camera tab, doorbell tab or ring window to save a picture privately, view it or send it to selected Home Assistant phones and released messenger contacts.
5. To hide a tab on one device, go to **Settings → Device → Cameras** in the card and choose **Hide** next to the camera.

**Listen** turns on camera audio. Tap **Speak** to talk to the door even before anyone rings. Tap **Stop** to turn off your microphone. Pausing or leaving the view also ends transmission.

Where your voice comes out depends on the doorbell. **Speak** only appears for administrators with microphone access.

* **Eufy doorbell.** In the doorbell profile, set the Eufy provider profile, the **Eufy WS URL** and the serial number. You then speak and listen directly through the doorbell, in the camera view and when it rings. You do not need a station at the door. Turn on **Half-duplex** if there is an echo. With an Assist pipeline in the profile you also get **Quick replies**, which the doorbell reads aloud.
* **Other doorbells.** The classic AI assistant must be enabled and the admin station selected for automatic takeover must be connected. You speak from a second admin station. Both must be allowed by the doorbell profile. Keep the card open at the door and allow audio playback. Speech plays through that station’s speaker and its microphone stays off. An existing door conversation takes priority.

**Recent doorbell events** initially shows only the count. Tap the heading to expand the table. The card remembers this choice per device and doorbell. Rings appear newest first, grouped by day, with all associated push results in the same row.

* **Stations** counts the open ChatAssistant stations that were sent the event. Passive directory entries and push destinations are excluded.
* **Push** shows the handoff to Home Assistant for each destination. **Handed over** can appear even with **0** stations. The card cannot confirm whether a phone displayed the notification. A dash means no matching push result is available.
* **Push and chats** also shows each chat result in profile order. As an administrator, tap the thumbnail to enlarge or delete the picture. Delivered copies remain available.

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_doorbell_popup_desktop.png" alt="Ring pop-up with the live view of the front door and a button to open the door" width="640">
<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_doorbell_popup_mobile.png" alt="Ring pop-up on a phone" width="300">

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_camera_desktop.png" alt="Doorbell camera tab and recent rings on desktop" width="640">
<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_camera_mobile.png" alt="Doorbell camera and its controls on a phone" width="300">

## Translate at the door

**🧪 Experimental** · Off by default, only for Eufy doorbells and administrators. If a courier does not speak your language, you read in your language what they say and answer in it too. They hear the answer in theirs.

**Turn it on:** Tick **Translate at the door** in the doorbell profile. The provider profile Eufy, the **Eufy WS URL**, the serial number and an Assist pipeline must be set.

**Use it:** Tap **Translate** in the doorbell window or the camera view and choose the language.

1. The door tells the visitor in their language that the conversation is translated automatically. Only then does it listen.
2. What they say appears large in your language, with the original below.
3. Answer with a ready-made sentence, type an answer, or tap **Speak English** (your language is shown) and then **Done, translate**. A recording is at most 15 seconds long.

Only one side speaks at a time. The door does not listen while it speaks. If the visitor says nothing for about a minute, listening pauses until you tap **Keep listening**. The conversation ends after five minutes. Only one device can translate at a time.

| What you need | Ready-made sentences | Free answers | Understand the visitor |
|---|---|---|---|
| Voice of the Assist pipeline in this language | yes | yes | yes |
| AI under **Translation** | no | yes | yes |
| Speech recognition of the pipeline in this language | no | no | yes |

Ready-made sentences are included in German, English, Polish, Turkish, Romanian, Ukrainian and Russian. With an AI, more languages are available. **(announcements only)** next to a language means the door can speak it but not understand it. The language is not detected automatically.

> [!NOTE]
> 🌍 With cloud services, sound and text leave your home: speech recognition and voice come from the Assist pipeline, the translation from the selected AI. ChatAssistant stores none of it. Automatic translations can be wrong. The visitor cannot trigger anything this way, only you open the door.

## Push to phones (Companion app)

A profile can notify phones with the Home Assistant app. The push arrives even when the app is closed or no Home Assistant page is open, which is exactly when the overlay cannot appear.

* With **Take a picture when the doorbell rings**, ChatAssistant sends the alert directly to the registered Companion app without a picture. Each phone needs a unique registration name. When the picture is ready, ChatAssistant requests a silent update of the same notification. The app needs administrator access to fetch the picture.
* With capture off, the alert shows the event image, the live camera on long press, and on iPhone it comes through as time-sensitive even in Focus mode.
* **View** opens Home Assistant, where the overlay is still running.
* Optionally there is an **Open door** button. It needs a door-opener script in the profile, the phone asks to unlock first, and it only works while it rings (3 minutes at most). Off by default.
* Set it in the profile: **Push to phones (Companion app)** and **"Open door" button in the push**.

> [!NOTE]
> 🌍 Leaves your home: the push goes through Apple or Google. To leave names out: *Privacy → Anonymize Echo announcements & push notifications*.

## QR doorbell: ring without a doorbell

You put up a sign with a QR code. Visitors scan it with their phone camera and ring without an app or account, with or without video. If nobody answers they can write or record a short message. The feature is off by default, and you do not need a doorbell for it.

> [!IMPORTANT]
> 🌍 The QR code contains the internet address of your Home Assistant. Whoever scans it can also find the login page. Turn on **two-factor authentication** for all accounts first (*Profile → Security*). A photo of the sign is enough to ring from anywhere.

**Create a sign** (administrators only):

1. Home Assistant must be reachable from the internet, preferably via `https`. Without `https` phones do not allow microphone and camera.
2. In the card open **Settings → Doorbell → QR doorbell → Set up**.
3. Enter a name strangers may see and choose which devices ring.
4. Read and confirm the notes, then tap **Create sign**. You can print it or save it as a picture.

**When it rings:** the card shows the name of the sign with **Accept**, **Accept with video** and **Decline**. Phones get a push if you have set up [push for calls](Call-Log-Statistics-and-Push). The "Doorbell" permission of the device applies. Do not disturb and quiet mode work as usual. There is no button to open the door on purpose, because the visitor can be anywhere.

**What visitors learn:** only the name on the sign. Nobody at home, declined and do not disturb all look the same to them. If you accept, they can see your public IP address. With your own TURN server they only see that server's address.

**Messages** are in the *Calls* tab under **Messages at the door** as soon as a visit is listed there, and for administrators always in the QR doorbell window. They are kept as long as the call log.

**If somebody is a nuisance:** **Pause** switches the sign off for a while. **New code** makes all printed signs invalid at once, then you print again. Each sign allows 10 rings per hour. When the limit is reached you get a notice in Home Assistant.

## Event for automations

Every accepted ring fires `chatassistant_doorbell_event` (`profile_id`, `profile_name`, `ring_entity`, `camera_entity` …), see [Services & Events](Services-and-Events#chatassistant_doorbell_event).

## Doorbell Snapshot Bridges (`telegram_bot` & `notify.*`)

Separate from the messenger tabs, *Configure → 🌍 Friends & remote access → Call alerts via Home Assistant services* supports automatic visitor alerts:

* **Telegram Bridge (`telegram_bot`):** Sends a snapshot from `/config/chatassistant/snapshots/` on ring events (requires `allowlist_external_dirs: [/config/chatassistant]` in `configuration.yaml`) with inline buttons:
  * `[📦 Leave parcel]` / `[⏳ Be right there]` → Sends quick replies into active station call chats
  * `[🔓 Open front door]` → Fires `chatassistant_door_unlock_requested` *(requires `telegram_chat_id` to be configured for sender verification!)*
  * `[🚫 Beenden]` (end) → Cancels the call
  * The buttons are labeled in German if Home Assistant is set to German, otherwise in English.
  * Text replies in Telegram appear live in active call chats with a blue `✈️ Telegram` badge.
* **WhatsApp & Signal Bridges (`notify.whatsapp` / `notify.signal`):** Send visitor snapshots and notifications to configured recipients.

## Troubleshoot

If the view stays on a still image, try **Live** and check the same camera in Home Assistant. If you entered a go2rtc stream name, check the name and that the stream plays in go2rtc. The card can fall back to the Home Assistant camera.

If a ring does not appear, test an enabled profile with [`chatassistant.test_doorbell`](Services-and-Events#chatassistanttest_doorbell). If the test opens the overlay, check the profile’s trigger entity and conditions.
