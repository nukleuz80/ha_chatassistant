# Version history & changelog: ChatAssistant

All notable changes to this project are documented in this file.
History before 1.0.0 (private development) is in [docs/archive](docs/archive/README.md).

---

## [1.0.9] - 2026-12-31

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### 🔒 Security
- **Call history:** What a room partner sends as call type is now checked, and the history treats it as text only. Please update if you use rooms with others.

---

## [1.0.8] - 2026-12-30

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### 🔧 Fixed
- **Images in chats:** Photos appear as a bounded preview instead of their original size and open large on tap. The scroll position is kept while they load. This applies to home, friend, in-call, messenger and Xplora chats.

---

## [1.0.7] - 2026-12-30

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ⚠️ Please set up once if you use it
- **FRITZ!Box phone book:** ChatAssistant no longer takes over the password from **FRITZ!Box Tools**. Enter the FRITZ!Box address, user and password once under **Configure → Phone**. A notice under "Repairs" reminds you.

### 🔒 Privacy
- **Phone numbers:** For landline calls the missed calls sensor only names callers from the phone book. The AI summary no longer writes a number into the sensor and the event.

### 🔧 Fixed
- **Baby monitor:** Short connection gaps are waited out instead of rebuilding the connection. Returning to the app keeps a healthy connection.
- **Inviting friends on a phone:** The dialog scrolls. Code and PIN have their own copy buttons, and the dialog stays open.

### 📖 Docs
- Discord and Matrix contact links added.

---

## [1.0.6] - 2026-12-29

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices, including the one in the nursery.

### ⚠️ Please set up once if you use it
- **Calling an Xplora watch:** Enter the watch's phone number under **Configure → Messengers → Xplora sharing**. ChatAssistant no longer reads it from the Xplora account itself.
- **School times and reminders of the watch:** Both tabs now read the sensors of the Xplora integration. If they are disabled, administrators switch them on in the tab with **Switch on the sensor**.

### 🔄 Changed
- **Other integrations:** ChatAssistant now talks to the Xplora watch and Home Assistant's Telegram bot only through their public interfaces. Answers to a doorbell message are therefore also visible to your automations as normal Telegram events.
- **No automatic reload:** The page no longer reloads by itself. If a different user signs in, a notice with a button appears.
- **Apps:** Babyphone, Signal, Phone and WAHA share one look.

### 🔧 Fixed
- **WhatsApp:** The QR code appears reliably, an expired one can be requested again, and missing steps while linking are explained. There is only one chat per person, and the chat "None" no longer appears.
- **Signal:** A new phone can be linked on purpose, and PIN and SMS errors are named clearly. Each account has its own chat history. Editing, quoting and deleting hit the right message.
- **Matrix, Discord and Telegram:** Setup and sign-in are more reliable. Larger files from Discord arrive complete.
- **Messenger setup:** For WhatsApp and Signal the address of the installed app is suggested, and your input stays after an error. After a change of account the open chat closes, so nothing goes out through the wrong account.
- **Scheduled messages:** If it is unclear whether a message arrived, it is not sent several times. You are asked instead.
- **Baby monitor:** If the camera hangs at the start, it is tried again and the reason is named. **Stop** also works after a connection loss or reload, and an outage warning is lifted afterwards. A microphone muted in the system is no longer shown as active.
- **Door assistant:** It waits longer for a slow camera picture and shows when it could not answer.
- **Microphone:** ChatAssistant releases the sound when another page in Home Assistant needs the microphone.

---

## [1.0.5] - 2026-12-27

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🔧 Fixed
- **Writing along in conferences:** With three or more people in a call, each device now starts only after the person there has agreed. Before, the consent of one person could also start the device of another.
- **Hanging up while connecting:** If you hang up while the browser still asks for camera and microphone, no call is placed any more and the camera switches off again.
- **Declined calls:** A late refusal no longer ends the next call.
- **Ringing after a connection loss:** If the caller has hung up meanwhile, your device stops ringing as soon as it is connected again.
- **Baby monitor:** Remembered devices now show their name while they sleep, not an internal ID.

---

## [1.0.4] - 2026-12-27

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices, including the one in the nursery.

### 🔧 Fixed
- **Baby monitor without sound right after the start (mostly iPhone):** If no sound arrives from the microphone, the device in the nursery now tries to repair this itself. Picture, connection and sleep music keep running. If that does not help, the warning names the real reason and offers **Restart**.
- **Messenger chats:** A read receipt no longer removes the star and the "edited" mark.
- **Direct chat:** Line breaks are shown again.
- **Room chat:** A photo or voice message that could not be sent is now marked as failed.
- **Phone book:** Numbers written as "+49 (0)30 …" are recognised, so the name also appears for these calls.

---

## [1.0.3] - 2026-12-26

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices, including the one in the nursery. Check there that the baby monitor shows **Active** again.

### 🔧 Fixed
- **The baby monitor only shows "Active" while it really listens:** If the microphone is muted, the detection model has failed or the device is too slow, it now shows **Paused** with the reason. The parent devices get an outage warning. Once the device is fast enough again, it continues by itself. That is why the parent devices briefly show "Paused" at the start.
- **Baby monitor, outage warning:** It is no longer lost when the integration is reloading or the storage cannot be read for a moment.
- **Call history:** If several people use the same browser, each one only sees their own calls. The local list in the browser therefore starts empty once. The history in Home Assistant is kept.
- **Phone book:** ChatAssistant only sends the CardDAV login to the address you entered. If an `http://` address redirects to `https://`, please enter the `https://` address. Removing the last phone book also deletes the stored contacts.
- **Connected homes:** New addresses outside the home network need `https://`. Existing addresses and Tailscale keep working.
- **Landline:** If the phone app does not answer, signing in no longer hangs. An outage and its end are logged once each.
- **Reloading the integration:** Ringing calls end on time afterwards, **Do not disturb** and quiet time expire at the right moment, and messages you just starred stay starred.
- **Scheduled messages:** A message that is just being sent can no longer seemingly be edited or sent a second time.
- **Conference with friends:** A late invitation no longer applies to the next conference in the same room.

---

## [1.0.2] - 2026-12-26

**Please restart Home Assistant after the update.** Stop a running baby monitor first and start it again afterwards, because the old version does not reliably survive the restart. Then reload open dashboards once on all devices.

### 🔧 Fixed
- **Baby monitor after a restart:** The waiting time for the device in the nursery only begins once Home Assistant has finished starting, and is then five minutes.
- **Baby monitor, outage warning:** If it does not arrive, it is repeated, even after a restart. Until now it counted as sent before delivery.
- **Baby monitor, phone alerts:** The field **Mobile app alerts for this sender** on the parent device lists your phones again. Until now it was empty and you could not choose one.

### ✨ Changed
- **Baby monitor after an outage:** If the device in the nursery only reports back later, the same tab continues monitoring by itself and turns the camera and microphone back on. This works for up to 12 hours. A stopped baby monitor stays off.

---

## [1.0.1] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🔧 Fixed
- **Baby monitor:** The screensaver no longer closes when the sleep music starts and the browser briefly interrupts the audio. The overview with the button to activate sound detection only returns if detection stays paused for more than 5 seconds.
- **Door assistant understands short answers better:** Some speech engines write a German "Ja" as "Yeah" or "Ya". That now counts as yes, as do "Ja, bitte" and "Ja, gerne". "Ja, aber" (yes, but) still does not count as consent. It also recognizes spelled-out parcel carriers better.
- **WhatsApp, member tag:** You can now set your own tag in groups, even without admin rights in the group. It is no longer offered for other members because WhatsApp does not allow that.
- **WhatsApp, view once and disappearing messages:** The WhatsApp gateway supports neither. ChatAssistant now rejects such requests with a message. Before, a photo sent as "view once" by a custom client could stay in the chat permanently.
- **Xplora:** The surplus quick-select buttons for days no longer appear in the lists, only when editing.
- **Signing in again:** After you sign in to a messenger or the phone app again, ChatAssistant reloads only once instead of twice.

---

## [1.0.0] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload any open dashboards once.

### 🎉 The first version for everyone
- **Intercom and doorbell:** Call from room to room with video, chat and house conferences. When someone rings, the live view appears on your devices.
- **Messengers and landline:** WhatsApp, Telegram, Signal, Matrix, Discord (experimental) and the Xplora watch in one card. Plus landline calls through a FRITZ!Box or SIP.
- **Baby monitor (experimental):** A tablet, phone or camera listens in the nursery and alerts you when your child cries. Detection runs locally, with sleep music and a screensaver.
- **Door assistant, family group and live translation (experimental):** The assistant asks who is at the door and never opens it on its own. You can link chats from different messengers and translate messages in other languages.
- **Privacy:** Messages left at the door and media from calls are now deleted on their own once their 24 hours are over.
- **Moving from 2.x or 3.0.0-rc:** The old number is higher, so 1.0.0 is not offered as an update. In the Marketplace, open ChatAssistant, choose **Redownload** and select 1.0.0. Your settings and data are kept.

---

## [1.0.0-rc.37] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload any open dashboards once.

### ✨ New
- **Start sleep music with the screensaver:** Under **Start music automatically**, choose **Off**, **With the baby monitor** or **With the screensaver**. Your previous setting is kept.

### 🔧 Changed
- **It stays quiet after the timer:** Once the music has ended or you stopped it, it no longer starts by itself when the screensaver appears again. If you start the screensaver yourself, it plays again.
- **Running baby monitor:** Under **Technical details**, a colored dot shows whether the detection model is running. Microphone values are in plain text, and values the browser does not report are left out. The portrait preview no longer has black bars.

---

## [1.0.0-rc.36] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload any open dashboards once.

### ✨ New
- **Clearer view on the running baby monitor:** The top shows whether it is active or paused. A bar shows how loud the microphone hears the room. Switch the preview and camera right in the picture, see connected devices in a list, and stop with a round red button. Microphone values are under **Technical details**.

### 🐛 Fixed
- **Eufy doorbell:** If a stuck video stream had already ended by itself, ChatAssistant did not try to start it again. It now starts the live view once more.

---

## [1.0.0-rc.35] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload any open dashboards once.

### ✨ New
- **Start the baby monitor with one tap:** **Start baby monitor** now sits next to the baby monitor tile. One tap starts right away with the settings and receivers from last time. The tile appears on each device after the first regular start. The start dialog now also shows your last fine-tuning settings.
- **Battery warning for the device in the nursery:** If it is not plugged in or its battery drops below 20%, the parent device shows a notice and the phone gets a notification. Chrome and Edge report the battery level on their own. On iPhone and iPad, select the battery sensor of the Home Assistant app once. It does not work in Safari and Firefox.
- **Baby monitor in the statistics:** The **Statistics** tab shows running time, alarms per sound and outages.
- **Unread messages for children:** In the child messenger, the chats and the sidebar show how many messages are still unread. Telegram does not learn when your child reads them.

---

## [1.0.0-rc.34] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload any open dashboards once.

### 🐛 Fixed
- **False reports of invalid logins:** If ChatAssistant was open during a Home Assistant restart, it kept requesting pictures and media with old URLs. Home Assistant reported this as failed logins. With IP banning enabled, your own device could have been banned. ChatAssistant now gets new URLs after reconnecting.
- **Voice messages and videos in the call chat:** Playback no longer stops when a new message arrives.

---

## [1.0.0-rc.33] - 2026-12-23

**Please restart Home Assistant after the update.** Until then, the music bar and scene changes do not reach the parent device once your own pictures are selected.

### ✨ New
- **Your own pictures, videos and music for the baby monitor:** The start dialog has **Upload files**. You can also put them into the media folders `babyphone/pictures` and `babyphone/music` yourself. Suitable formats and sizes are shown next to the button and explained in the wiki.
- **Eight new screensaver scenes:** including a whale with jellyfish, a fox in the winter forest, a lighthouse and a sleigh ride.
- **Controls appear when the mouse moves:** No click needed in the screensaver. On tablets and phones, tap as before.

### 🐛 Fixed
- **Doorbell settings:** Saving failed when a selected device was offline, and an empty selection silently restored the old value. Saving had the same problem with the phones for Xplora messages.
- **Microphone on the iPhone:** Calls and voice messages now release an audio lock that the baby monitor or doorbell can leave behind.

### 📄 License
- ChatAssistant is available under the MIT License. Notices for the bundled libraries are included.

---

## [1.0.0-rc.32] - 2026-12-23

**Please restart Home Assistant after the update.**

### 🐛 Fixed
- **Unread messages in the sidebar:** The number was missing when the Custom Sidebar plugin is installed. It now shows there too.
- **Number too low:** If you read a chat in ChatAssistant first and on your phone afterwards, new messages were not fully counted. This affected installations without read receipts. WhatsApp does not report reading on the phone, so the number can still be too low there.
- **Room code chat:** Messages, pictures, videos and voice messages did not arrive. Both sides need this version. The header now correctly says that this chat is not saved.

---

## [1.0.0-rc.31] - 2026-12-23

**Please restart Home Assistant after the update.** Until then, the music controls do not appear on the parent device.

### ✨ New
- **Change music and screensaver while the baby monitor is running:** Tap the screensaver on the child's device and choose **Music** or **Scene**. On the parent device, the scene is in the expanded music bar.

### 🔒 Privacy texts corrected
- **Room code:** The card claimed that your IP address is not shared. That was wrong. The public server `0.peerjs.com` sees your IP address, name and Home Assistant address, among other things, and the other person can also learn your IP address. The behavior has not changed.
- **Call log:** Everyone in the household always sees landline calls, even with the setting for own calls. The option now says so.

### 🐛 Fixed
- **English texts:** Added four missing translations and improved several phrases.

---

## [1.0.0-rc.30] - 2026-12-23

**Please restart Home Assistant after the update.** Until then, the music controls do not appear on the parent device.

### ✨ New
- **Seven lullabies:** Including Brahms’ Lullaby and “Twinkle, Twinkle, Little Star”, played by music box, harp, glockenspiel, soft piano or kalimba. **All songs** plays them in order or shuffled. All melodies are in the public domain, and the device generates the sound itself.
- **Five nature sounds:** Rain, heartbeat, gentle wind, babbling brook and campfire.

### 🐛 Fixed
- **False alarms from sleep music:** If the baby monitor hears crying while a sound or your own music is playing, it fades the music out for up to four seconds. If the crying is still there, the alarm goes off at once. Otherwise it was the music. This does not apply to music on an external speaker.
- **Sensitivity:** Music that is playing no longer makes automatic cry detection less sensitive.

---

## [1.0.0-rc.29] - 2026-12-23

### ✨ New
- **Control the sleep music from the parent device:** A bar in the baby monitor view shows what is playing and for how long. Start and stop the music there, skip ahead and change volume, timer and source. Music on a speaker has no skip button.
- **Limit the volume:** Set the lowest and highest volume on the child's device. The remote control respects it too.
- **Song title in the screensaver:** It appears in the style of the scene. If the device is set to reduce motion, it stays still.

### 🐛 Fixed
- **One device, one entry:** The same device no longer appears several times when its address changes (at home and away) or the app storage was cleared. Existing duplicates are merged, and a name set by hand is kept. Signing in again in a browser can still create a new entry.
- **Old devices:** Devices nobody named disappear after 7 instead of 30 days.
- **Scheduled messages:** A message changed or deleted during sending is no longer sent by mistake, and retries after an error work reliably.
- **Matrix:** An empty server reply no longer disturbs fetching messages.
- **Log:** It no longer contains the WhatsApp access key or content of scheduled messages.

---

## [1.0.0-rc.28] - 2026-12-23

### ✨ New
- **Unread messages in the Home Assistant sidebar:** The ChatAssistant entry shows on every page how many messages are unread. It counts messengers, Xplora and chats between your devices, but not muted messenger chats. Only administrators see the messenger count. Turn it off under Settings → Device.
- **Five new baby monitor screensavers:** firefly meadow, counting sheep, mushroom forest, little dragon and cuddly toy cloud train. If the device is set to reduce motion, the picture stays still.

### 🐛 Fixed
- **"Only the phones of the called person":** If no phone is linked to that person, the call push no longer goes to everyone else's phones.
- **Anonymous notifications:** now also cover landline calls, without name, number and callback link.
- **Call log:** A damaged entry no longer affects the others.
- **Log:** Errors while sending call pushes no longer contain phone names or content.
- **Start after a storage error:** A retry no longer leaves parts of the first attempt behind.
- **Read in one tab:** lowers the number in other tabs and devices too, even without read receipts.

---

## [1.0.0-rc.27] - 2026-12-23

### 🎨 Improved
- **Baby monitor only lists relevant devices:** Devices that are online, already selected, named by you or assigned to a user come first. Offline devices with the same name appear once. Everything else is folded under "Older devices" and can still be selected.

### 🐛 Fixed
- **Baby monitor window on iPhone:** keeps clear of the Dynamic Island and the bottom edge.

---

## [1.0.0-rc.26] - 2026-12-23

### ✨ New
- **Baby monitor reports outages:** If the nursery device is gone for 30 seconds or sound detection is paused, the phones that receive the crying alert get a push. An all-clear follows when it returns; a normal stop sends nothing. The parent device sounds a warning after 20 seconds without a connection until you silence it.
- **Baby monitor survives a Home Assistant restart:** If the tab in the nursery stays open, it resumes on its own.
- **Crying and outages as urgent push:** gets through on silent if iOS allows critical alerts for the HA app. Administrators can turn this off for all baby monitors in the fine-tuning settings.
- **Remembered receivers:** Devices ticked once are preselected next time. Devices that are offline can be selected too and connect on their own later. The phone chosen for alerts is remembered as well.

### 🐛 Fixed
- **A failed report no longer ends the baby monitor:** The report is retried while video, audio and detection keep running.
- **Screen stays on:** even after switching apps on the sending device.
- **Quick replies for visitors** ("Leave parcel" …) only appear on doorbell calls, no longer between stations in the house.
- **Options → Show card:** If the page already exists, "keep" is preselected. A quick OK no longer removes it from the sidebar.
- **Options menu:** Status lines appear in the language of the user account.

### 🧩 App "Babyphone (ChatAssistant)" 0.2.1
- Signs off properly when switched off, so there is no false alarm.

---

## [1.0.0-rc.25] - 2026-12-22

### ✨ New
- **Door assistant in one place:** All door assistant settings now live in the integration options under "Door assistant": mode (classic AI at the station or the autonomous dialog at the Eufy doorbell), visit types, quick texts, Telegram target. Custom dialogs can be edited, played through and reset there. Existing settings are migrated. Admins see in the doorbell tab whether anything is missing, with a link to the setup.

### 🐛 Fixed
- **Baby monitor sleep music on iPhone:** If the browser's audio clock stalled, no sound played and "Stop music" stopped responding. The card now starts the sound inside the tap, checks that it really plays, retries once and otherwise shows "The browser is not playing any sound right now". "Stop music" always takes effect after one second.
- **Sleep music with the screensaver:** With "Start with the baby monitor" on, the music also starts when the screensaver appears, unless it was stopped by hand.
- **Hint when clearing the call log:** now says that all messenger counters are reset too.

### 📝 Docs
- Quick start corrected after a run on a fresh Home Assistant (README, wiki DE/EN).

---

## [1.0.0-rc.24] - 2026-12-22

### ✨ New
- **Baby monitor: your own sleep music:** Instead of the built-in sounds, the tablet plays music from a folder in the HA media library (e.g. your own MP3s), shuffled and repeated, or the music plays on an HA speaker, Spotify playlists included. Timer, volume and "lower when crying" apply here too.
- **Speaker music always ends:** Home Assistant now runs the timer itself. If the tablet drops out, the speaker still stops; afterwards the previous volume returns unless someone changed it by hand.
- **Baby monitor app 0.2.0:** pick the camera from HA instead of entering a stream address, recipients by name, starts automatically with HA. Camera credentials stay in HA.
- **Child messenger: notice to parents only:** When a child reaches the send limit, an optional push goes to selected parent phones – child and contact, no message text. Without a selection the HA notification stays as before.

### 💄 Interface
- **Red only for errors:** baby monitor status green, "Do not disturb" with 🌙 and a purple dot, "Close" in the doorbell pop-up and other buttons neutral, recording green, delete and open door orange. Red stays for errors, decline and hang up.
- **House conference:** header shows "(1 station)" / "(2 stations)".

### 📝 Docs
- New 1.0.0 features, README intro, privacy and threat model, baby monitor app and sleep music (DE/EN), all screenshots in the new design.

---

## [1.0.0-rc.23] - 2026-12-22

### ✨ New
- **Baby monitor: screensaver and sleep music:** After a set time, the nursery tablet shows a dark starry sky or moon. On request it plays a music box, pink noise or ocean waves with a timer and gentle fade-out – generated locally, no downloads. The music never reaches the parents' audio and does not trigger cry detection (echo cancellation). Settings in the start dialog under "Screensaver" and "Sleep music".
- **Baby monitor as its own app (version 0.1.0):** The new HA app "Babyphone (ChatAssistant)" listens to the audio of one or more cameras, detects crying with the same model and training as the card and reports it through the usual paths (popup, push, watch). No tablet in the nursery needed. Only the configured recipients with read access to the camera can listen.

### 🔒 Security
- **Child messenger limits sending:** Per child and contact at most 20 messages in 10 minutes and 200 in 24 hours (configurable, 0 = off). Beyond that, sending is blocked with a notice; Home Assistant shows one notification per period without the message text.

---

## [1.0.0-rc.22] - 2026-12-22

### ✨ New
- **Grandparents network alerts are loud:** help and smoke alerts from a friend arrive as critical phone notifications (iPhone: rings even in silent mode and Focus; Android: alarm channel) and can be announced on the Echos – even during quiet hours. Configure under the grandparents network options: "Deliver alerts with sound" (on by default), plus "Phones for critical alerts" and "Announce alerts on Echo devices" (empty/off at first).

### 💄 Interface
- **Baby monitor pop-up matches the doorbell:** same header with ✕, video without player bar, round buttons for sound, talk and full screen.
- **Baby monitor start dialog tidied up:** sounds as tappable chips, everything else under "Fine-tuning", "Start baby monitor" stays visible at the bottom. Fits a small phone without scrolling.

---

## [1.0.0-rc.21] - 2026-12-22

### ✨ New
- **Doorbell push shows what was said:** The door assistant's phone notification ("Visitor at the door.", "The visitor named a recipient." …) now carries the visitor's words on its second line, e.g. "Visitor: I'd like to see Ms Example" (up to 160 characters). Phones only, never Echo or speaker announcements; if the visitor declines the transcript, the text is left out.
- **Baby monitor remembers parent devices:** A parent device reconnects by itself after standby, reload or app restart until the sender is stopped. An alarm push opens the live view directly.

### 🐛 Fixed
- **No sound when listening at the doorbell or on the baby monitor on iPhone:** With the silent switch on, audio stayed muted despite full volume. The card now plays as media playback and can be heard with the silent switch on. Running calls are not affected.
- **Doorbell audio too quiet (Eufy):** The doorbell's audio arrived barely audible. The card now boosts it automatically (up to 24-fold) and limits peaks so nothing clips.
- The conversation name in the call tile is displayed safely; error texts are length-limited (CodeQL).

---

## [1.0.0-rc.20] - 2026-12-22

### 🔒 Security
- **Messengers by voice for admins only when typed:** A Home Assistant user without admin rights (e.g. a child account) could use typed Assist to read all messenger chats and write to any contact, bypassing the child messenger's grants. Assist now answers "Only administrators can use messengers by voice." Voice satellites (no sign-in) behave as configured. Pending questions ("send?") now only apply to the same user on the same device.

### 📝 Documentation
- **Threat model** ([docs/THREAT_MODEL.md](docs/THREAT_MODEL.md)): what ChatAssistant protects, whom it trusts, every rule with code and test, and the risks accepted by design.
- **Data flows** now cover messengers by voice, the child messenger, the grandparents network, house announcements and transcript search; SECURITY.md names the running scans (CodeQL, Bandit, pip-audit).

---

## [1.0.0-rc.19] - 2026-12-22

### ✨ New
- **Messengers by voice (Assist):** "Send a message to Anna on WhatsApp: on my way", "What did Anna write?", "Read my new messages" and "Reply: ok" – for all connected messengers. Assist asks before sending ("send" / "don't send", can be turned off). Off by default, enable under Options → Read aloud; then anyone at an Assist device can read and send messages.
- **Child messenger:** An HA user without admin rights (e.g. your child) only gets Telegram in the card, limited to the contacts you allow – plain text, no media, links or forwards. Changes apply immediately, even with the card open. The child writes through your Telegram account.
- **Grandparents network:** Help buttons and smoke detectors alert exactly one chosen friend household as a notification. Sending and receiving are enabled separately.
- **House announcement with replies:** `chatassistant.announce_with_replies` sends an announcement to selected phones (Companion app), optionally to stations and Echos. Phones get reply buttons (default "Coming", "5 minutes", "On my way"); a live event counts along and scripts get the result back.
- **House with a memory:** `chatassistant.search_transcripts` searches your conversation transcripts locally by keyword – everyone only sees what they are allowed to see.

### 🐛 Fixed
- **Baby monitor:** Video starts reliably when watching, and after a dropped connection the card reconnects by itself – as often as needed.

---

## [1.0.0-rc.18] - 2026-12-22

### ✨ New
- **Baby monitor as sound watcher:** Under "What should be detected?" choose freely what the baby monitor listens for: baby, dog, cat, mouse, alarm or a custom sound – one, two or all together. Each with its own threshold, duration, pause between alerts, recipients and optional Frigate sensor. The default stays baby only; cry detection is unchanged.
- **One sensor per sound:** Each of the six sounds has its own sensor showing when it was detected. Without a running baby monitor it stays "off".

### 🎨 Tidied up
- **Camera and doorbell view in groups:** Intercom (Listen and Talk as large tiles, half-duplex as a switch), quick replies as a grid, "Open door" set apart and recent doorbell events as their own list. Fullscreen is an icon in the image corner. Same layout in the doorbell popup. No change in function.

---

## [1.0.0-rc.17] - 2026-12-21

### ✨ New
- **Baby monitor learns:** After an alert, tap "Correct" or "False alarm" in the card or the push notification; "Crying was missed" marks the last ten seconds. Cry detection then adapts to your child and room. Only abstract features are stored, never audio, locally in Home Assistant (at most 2,000 examples).
- **Automatic or on-demand training:** ChatAssistant retrains after 40 new examples, or call `chatassistant.babyphone_retrain`. If the result validates worse, the previous model stays active. `chatassistant.babyphone_reset` or "Reset learning" deletes everything learned.
- **Permissions:** The shared model only applies to baby monitors started by an admin; approved viewers and configured phones may give feedback.

---

## [1.0.0-rc.16] - 2026-12-21

### ✨ Improved
- **Own cry detection in the baby monitor:** A bundled add-on trained specifically on baby crying (3.6 KB) complements YAMNet. In our measurement the hit rate rose from 90 % to 92.5 %, false alarms dropped from 3 to 2 out of 280 other sounds. If the add-on fails, the baby monitor falls back to the previous detection automatically.
- **Microphone without speech filters:** The baby monitor turns off the browser's echo cancellation, noise suppression and automatic gain control so crying is not filtered away. Devices that don't support this keep working as before; the baby monitor shows which filters are really off.
- **Automatic noise floor:** The pre-filter now defaults to "auto" and measures the room's background noise during the first 25 seconds. A fixed value (1–100) can still be set.

---

## [1.0.0-rc.15] - 2026-12-21

### ✨ Improved
- **Baby monitor detects crying more reliably:** short breathing pauses no longer reset detection, whimpering counts too, and audio windows overlap. In a test with 40 crying recordings the hit rate rose from 68 % to 90 %, still with 0 false alarms on 200 other sounds.
- **New settings:** cry detection sensitivity (low/medium/high) and a separate pre-filter threshold that wakes the detector, independent of the loudness alarm.

---

## [1.0.0-rc.14] - 2026-12-21

### ✨ New
- **Baby monitor (experimental):** A room with a camera or microphone can run as a baby monitor. A bundled cry detector (YAMNet, runs locally in the browser, no cloud) tells crying apart from other loud sounds; loudness stays as pre-filter and fallback. Optionally a Frigate sensor confirms or triggers the alarm. The notification and sensor show what triggered it. The package grows by about 5 MB.

---

## [1.0.0-rc.13] - 2026-12-21

### 🐛 Bug fixes
- **Listening at the Eufy doorbell:** "Listen" in the camera view and the doorbell popup now plays the sound from the door. ChatAssistant fetches it itself via eufy-security-ws, because the Eufy integration only provides video. Works while you talk too. Experimental, admins only.
- **Door announcements no longer cut off:** Every announcement and live talkback starts with 0.8 s of silence so the doorbell speaker is ready ("Coming" instead of just the last word). Adjustable with `lead_in_ms` in the `door_talkback_test` service.

---

## [1.0.0-rc.12] - 2026-12-21

### 🐛 Bug fixes
- The **"Open door"** button in the camera view is back when the door assistant runs in autonomous mode. AI and push notification still cannot open the door.
- **Talk** and **quick replies** now work directly with Eufy doorbells in the camera view and the ring window, without a separate door station. Talking takes over from the door assistant. Admins only.

---

## [1.0.0-rc.11] - 2026-12-21

### 🎨 Design
- **Ringing and incoming calls in the Home Assistant look:** The ring card, full screen, doorbell view and call popup now look like regular HA cards (theme colors, HA buttons) instead of the iPhone style. All functions stay the same.

---

## [1.0.0-rc.10] - 2026-12-21

### ✨ New
- **Xplora – arrival at home:** New switch "Respect school holidays and public holidays" with a state selector. No arrival is expected on public holidays and – with a chosen school holiday calendar – during school breaks. The form has a short intro, groups and consistent fields.

### 🎨 Design
- **Xplora header:** Watch picker, refresh, call and integration link sit in one row. On a narrow card the buttons show icons only.

---

## [1.0.0-rc.9] - 2026-12-21

### ✨ New
- **Family group:** A bridge links 2–8 chats across messengers (WhatsApp, Telegram, Signal, Discord, Matrix). Messages appear in the other chats as "Name: text", and every bridge gets its own tab in the card.
- **Joining only with consent:** Every member gets an invitation in their own messenger naming the inviter, the group and its members, and answers YES or NO. The invitation is valid for 7 days, and STOP leaves the group at any time. Nothing is mirrored before consent. Existing bridges ask all members again.
- **Live translation:** With an AI task (options → Transcription & translation), ChatAssistant translates foreign-language messages into the household language automatically and shows them below the original. Replies can be translated into the chat's language with one tap, and the other side's call captions also appear in the household language. Without an AI task everything stays off.
- **Live translation per chat:** Automatic translation can be turned off for individual chats in the chat info panel. Manual translation stays available.
- **Marked as experimental:** The AI door assistant, family group and live translation are marked "Experimental" in the options, the card and the README. They are new and may still change.

### 🐛 Bug fixes
- Door assistant: "Hello, here is …" (German "hier ist …") led to the parcel service question. "hier" no longer counts as a parcel keyword.
- Door assistant (Eufy): The announcement is sent slightly faster (pace 0.8, every 51.2 ms) – the winner of the listening test at the doorbell.

---

## [1.0.0-rc.8] - 2026-12-20

### 🐛 Bug fixes
- Door assistant (Eufy): the announcement at the doorbell sounds much smoother. New default from a listening test at the doorbell: stereo, 16 kbit/s, prebuffer and slightly faster sending. The previous default stays available as test variant `rc6`.

---

## [1.0.0-rc.7] - 2026-12-20

### ✨ New
- Test service `chatassistant.door_talkback_test` has six optional settings: bitrate, mono/stereo, sample rate, prebuffer, chunk size and send pace. You can compare door announcement settings right at the doorbell without a new release.
- Three new listening variants to compare: `fast`, `fast_buffer_4`, `mono_8000`.

---

## [1.0.0-rc.6] - 2026-12-20

### 🐛 Bug fixes
- AI door assistant (Eufy): speech output at the doorbell retuned (16 kHz stereo, lower bitrate, steady pacing) against choppy announcements.

### ✨ New
- Admin service `chatassistant.door_talkback_test`: plays a test sentence on the doorbell – no ring, push or log – with selectable sound variants to compare.
- Debug statistics per announcement (send duration, delays, gaps).

---

## [1.0.0-rc.5] - 2026-12-20

### 🐛 Bug fixes
- AI door assistant (Eufy): if the doorbell ends the talkback right after it starts, the assistant retries once; right after a previous conversation it waits until the talk channel is free.
- Smoother speech at the door (small pre-buffer, steady pacing) against choppy announcements.
- Wrapping up a conversation (saving, decision, notification indoors) has its own time limits; a timeout there no longer turns a successful conversation into an error.

---

## [1.0.0-rc.4] - 2026-12-20

### 🐛 Bug fixes
- AI door assistant (autonomous): on a real ring at a Eufy doorbell the conversation stopped after about a second without a greeting. Talkback now starts only once the live stream is up; a rejected stop no longer hides the actual error.
- More detailed debug logs for the door assistant (commands, doorbell replies, conversation step), without audio data or serial number.

### 🧪 Tests
- UI tests know the admin tab "Doorbell" again.

---

## [1.0.0-rc.3] - 2026-12-20

### 🎨 Usability
- "Customize navigation" in the settings is now a compact row with a "Customize" button (like "Do not disturb" and "Silent"). The tab list with ↑/↓, show and "Restore default" opens in a dialog; the row shows how many tabs are visible.

---

## [1.0.0-rc.2] - 2026-12-20

### 🛡️ Security
- The unlock button in the push notification now only works for that exact ring, for 3 minutes, and only for notification recipients or admins. The same applies to "Decline" for landline calls.
- Stricter permissions for non-admins: no taking over other users' stations, shared contacts only by admins, broadcast and transcription as admin services, no SIP password and phonebook only with an own station, rate-limited snapshots.
- Friends and remote media: storage limit for received media, friend requests only to public HTTPS addresses, the consent dialog always shows the stored name.
- New invite codes use a 12-digit PIN; older 6-digit codes keep working.
- The diagnostics file no longer contains credentials, only reviewed switches.
- Automatic security scans (CodeQL, Bandit, pip-audit) on every pull request.

### 📖 Docs
- README, SECURITY.md and the wiki explicitly invite everyone to review ChatAssistant – including with their own AI. Data-flow docs now cover shared contacts and diagnostics.

---

## [1.0.0-rc.1] - 2026-12-20

### 🎉 Version numbers restarted
- ChatAssistant launches to the community as **1.0.0**. The high numbers from private development are archived ([docs/archive](docs/archive/README.md)). If you already run a 2.x or 3.0.0-rc version, 1.0.0 is not offered automatically (the old number is higher): in the Marketplace open ChatAssistant, choose “Redownload” and pick the newest version. Settings and data are kept.

### 🛡️ Security & privacy
- **Reviews welcome:** New [SECURITY.md](SECURITY.md) with a private reporting channel for vulnerabilities. ChatAssistant is developed with AI assistance – feel free to review the code with your own AI too, every finding makes it better.
- **Where data goes:** New [data flows](docs/DATA_FLOWS.md) overview – every outbound connection with purpose, data and how to turn it off.

### 🚪 Door assistant
- **Quick replies in the push:** "Coming", "Please leave it", "Come back tomorrow" or "I'll take over" straight from the phone notification – spoken at the door immediately (German/English, configurable).

---
