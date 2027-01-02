# Version history & changelog: ChatAssistant

All notable changes to this project are documented in this file.
History before 1.0.0 (private development) is in [docs/archive](docs/archive/README.md).

---

## [1.1.0-rc.51] - 2027-01-02

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ✨ New
- **Chat wallpapers:** Choose a picture behind your chats, for all chats or for each chat separately, and set how strong it shows. Under **Settings → Chats → Wallpaper** or in the chat info. The pictures are private per user.
- **Message notifications show the messenger:** Each notification carries a small symbol of the messenger it comes from. Facebook and PlayStation can now be chosen for notifications too.

### 🐛 Fixed
- **Messenger tabs no longer disappear** after a reconnect or when the first list of messengers arrives empty.
- **Announcements through Reolink cameras:** Crackling, stutter and delay of spoken sentences should be gone.
- **Autonomous door assistant:** Without a door opener it no longer asks whether to open the door.

---

## [1.1.0-rc.50] - 2027-01-01

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### 🐛 Fixed
- **Talking through Reolink cameras:** Crackling and noise during live talk should be gone. Audio packets no longer wait for the camera one by one, the phone records in its own quality, and the voice is prepared for the small speaker.
- **Quiet camera microphones:** In quiet surroundings the door assistant now also recognises quiet voices. A short click does not count as speech.
- **Doorbell form:** Nine fields under “Advanced” have their names and help texts again, among them **Take a picture on a ring** (since rc.45).

---

## [1.1.0-rc.49] - 2027-01-01

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ✨ New
- **Three new screensavers for the baby monitor:** A badger and a mouse sleep by the warm stove in the **badger burrow**, fish and jellyfish drift past the **deep-sea porthole**, and two monkeys doze in the **hot spring**. Every one to two minutes there is something small to discover.
- **Two new dreams for the dream jars:** red panda and carousel, also for the dream jar post.
- **Watch the live view for longer:** Under **Settings → Device → Live view runs for** you choose per device whether the live view in the camera tab pauses after 2 minutes, after 10 minutes, or not at all while the view is open. The default is still 2 minutes.

### 🔧 Improved
- **Talk without interruption:** The live view no longer pauses while you talk through the camera. A forgotten microphone at the doorbell closes after five minutes.

---

## [1.1.0-rc.48] - 2026-12-31

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ✨ New
- 🧪 **Autonomous door assistant for cameras:** The assistant can now also talk to visitors through Reolink cameras, not only through Eufy doorbells. Cameras with sound but without their own speaker talk through a `media_player` nearby. Open **Configure → Door assistant**, edit the doorbell and turn on **Check camera audio and echo now** under **Advanced**. A short test sentence plays at the door. Autonomous mode can only be turned on after the check has passed. Off by default. A complete conversation through a real Reolink camera has not been tested yet.
- **Ringing comes first:** If the microphone or speaker fails, the doorbell rings as usual.

---

## [1.1.0-rc.47] - 2026-12-31

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### 🔧 Improved
- **Smoother speech through Reolink cameras:** Spoken sentences should sound stretched or choppy less often on slow Wi-Fi.
- **Measure camera sound:** Quiet voices are detected even after a loud noise. The measurement also shows how long the camera takes to answer and how long the sentence should last.

---

## [1.1.0-rc.46] - 2026-12-31

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ✨ New
- 🧪 **Any configured camera as a doorbell:** Turn on **Use as doorbell** for the camera under **Configure → Intercom & card → Cameras**. Then choose the ring button, door opener, stations and phones. Camera and doorbell share one tab. Off by default.
- **More ring buttons and door openers:** Switches and toggle helpers can ring too. Switches, buttons and button helpers now also work as door openers. A switch turns itself off after 1 to 10 seconds. If possible, set the pulse in the device itself, because Home Assistant cannot turn the switch off after a crash.
- 🧪 **Calls to read along:** For people with hearing loss, the card shows large captions and a light signal when it rings. Typed answers are read aloud. Turn it on under **Settings → Calls & sound** for each account and browser. Other participants are asked for consent first. Cloud speech services receive audio or text.

### 🔧 Improved
- **Measure camera sound:** The measurement now also shows how loud the camera microphone is and copes better with quiet microphones.

---

## [1.1.0-rc.45] - 2026-12-31

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ✨ New
- 🧪 **Follow a visit live:** While the autonomous door assistant talks to a visitor, the doorbell window shows administrators whether it is speaking, listening or thinking. You can take over or end the conversation there. The visitor's words appear only if they agreed to the transcript.
- **Try the greeting:** Under **Settings → Doorbell** you can play the greeting at the doorbell without ringing.

### 🔧 Improved
- **Set up a doorbell:** Only the most important questions come first, everything else is under **Advanced**. Your settings are kept.
- **Door assistant status:** Doorbells are grouped by mode. If one is not ready, you see the next step it needs.
- **Answers at the door** are prepared in advance on Eufy doorbells and should come faster.
- **Visitor's message:** If you take over the conversation, a message that was just left is kept.

### 🐛 Fixed
- **Nabu Casa voices:** With a voice assistant that uses Home Assistant Cloud, the doorbell and camera stayed silent when they should speak.

---

## [1.1.0-rc.44] - 2026-12-31

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ✨ New
- 🧪 **Several baby monitor rooms at once:** One device can watch and hear up to four rooms together. Each room has its own sound, status and failure warning. Add more rooms in the live view. This has not been widely tested on the iPhone yet.
- **Measure camera sound:** The new action **Test camera door audio** shows administrators how quickly a Reolink camera speaks, how delayed its sound is and how long the echo lasts. Nothing is recorded. It prepares the autonomous door assistant for cameras.

---

## [1.1.0-rc.43] - 2026-12-31

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ✨ New
- **Crying alert with buttons and picture:** Watch, start the music box or turn it down right from the notification, with a camera picture if you like. Turn it on in the live view under **Buttons and camera image in crying alerts**, per phone and baby monitor. Off by default.
- **Crying alert through silent mode and Focus:** Each account decides whether detected crying breaks through a silenced phone. On the iPhone you can also choose the volume.
- **Baby monitor messages name the room,** as a push and as an announcement on Echo or the Xplora watch. The name is left out if notifications are anonymized.

### 🔒 Security
- **Call history:** What a room partner sends as call type is now checked, and the history treats it as text only. Please update if you use rooms with others.

### 🔧 Improved
- **Speak through the camera:** Typed sentences are spoken a little slower. A larger audio buffer bridges short Wi-Fi gaps.
- **Baby monitor:** The settings below the live view are now one consistent list.

---

## [1.1.0-rc.42] - 2026-12-31

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ✨ New
- **Speak through the camera:** In the camera tab, **Speak** starts the microphone and another tap ends it. Or you type a sentence and the camera reads it out. This works with Reolink cameras with a speaker that are set up in Home Assistant with the **Reolink** integration. If the picture comes from another integration, choose the Reolink camera under **Speak through**. You can choose the voice for typed sentences.

---

## [1.1.0-rc.41] - 2026-12-31

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ✨ New
- **Facebook Messenger (experimental):** Read and answer personal Facebook chats in a tab of their own, including photos. This needs the separate bridge app. Off by default.
- **Messages from automations:** The action `chatassistant.send_messenger_message` sends text, a camera picture or both to WhatsApp, Telegram, Signal, Matrix, Discord and PlayStation. Only to chats you allow under **Configure → Messengers → Contacts for automations**.
- **One-time text:** Send passwords and the like with **Plus → One-time text**. Depending on the messenger, the text can be viewed only once or is deleted for everyone after 1 to 60 minutes. The recipient can still copy it.
- **Doorbell:** Each doorbell can take a picture and send it with a message to chosen chats, at most one message per ring and chat. The last 50 pictures stay private in the doorbell history. All of it is off by default.
- **Friends, share entities:** Share single sensors with a friend's Home Assistant, until a date if you like. You can also let them control chosen lights, switches, fans and covers. Doors and gates are excluded.
- **Friends as tiles:** Switch between list and tiles in the chat. Tiles show the shared values.
- **Friend for everyone:** Administrators turn a personal friend into a shared contact without a new invitation.
- **Friends in the home network:** Private addresses can be allowed one by one. If a friend is reachable in one direction only, this is now shown.

### 🔧 Fixed
- **Baby monitor:** The device in the nursery shows "Paused" while a parent talks.
- **Pictures in chats:** Photos appear as a bounded preview and open in full size with a tap.
- All fixes from 1.0.6, 1.0.7 and 1.0.8 are included. **Please note:** the FRITZ!Box phone book needs its own login under **Configure → Phone**, and you enter the number of the Xplora watch under **Configure → Messengers → Xplora permissions**.

---

## [1.1.0-rc.31] - 2026-12-29

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🐛 Fixed
- **PlayStation chat:** Direct chats with friends now appear. Before, the list stayed empty although the connection was up.

---

## [1.1.0-rc.30] - 2026-12-29

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🐛 Fixed
- **PlayStation chat:** The chat list now loads. Before, signing in worked but was followed by "connection failed". You do not need to sign in again.
- **Messenger errors:** If the connection to PlayStation fails, the card and the log show the reason.

---

## [1.1.0-rc.29] - 2026-12-29

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **PlayStation chat (experimental):** Read and answer your existing friend and group chats from the PlayStation Network, with text and pictures (JPEG or PNG up to 1 MB). It is off by default, set it up under **Configure → Messengers → PlayStation**. New messages arrive with a delay: after about 20 seconds in the open chat, otherwise after about three minutes.
- ⚠️ This access is unofficial. Sony may block it or restrict your account, we recommend a separate account. The module has not been tested with a real account yet.

---

## [1.1.0-rc.28] - 2026-12-29

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Answer messenger messages in the push:** When somebody writes to you on WhatsApp, Telegram, Signal, Matrix or Discord, your phone notifies you. You answer right in the notification, and the reply goes back through the same messenger. A tap opens the chat. Switch it on under **Configure → Notifications & announcements → Push to phones → Phones for messenger messages**, only for phones of administrators. 🌍 Name and text go through Apple or Google.
- **Shared inbox:** If you like, the chats of all messengers appear in one tab. The switch is in the card settings and applies to your user on all devices.

### ⚠️ Please set up once if you use it
- **Calling an Xplora watch:** Enter the watch's phone number under **Configure → Messengers → Xplora sharing**.
- **School times and reminders of the watch:** If the sensors of the Xplora integration are disabled, administrators switch them on in the tab with **Switch on the sensor**.

### 🔄 Changed (as in 1.0.6)
- **Other integrations:** ChatAssistant now talks to the Xplora watch and Home Assistant's Telegram bot only through their public interfaces.
- **No automatic reload:** The page no longer reloads by itself. After a change of user, a notice with a button appears.

---

## [1.1.0-rc.27] - 2026-12-28

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Dream jar post:** A grandparent or a parent on a trip speaks a greeting into a dream jar. A golden jar then glows in the screensaver **Dream jars (3D)**. When your child taps it, the voice and the dream come out. An administrator switches it on under **Baby monitor → Dream jar post** and releases recordings by other users first.
- **Translate at the door (experimental):** If a courier does not speak your language, you read their words in yours and answer in it too. They hear the answer in their language. Ready-made sentences come in seven languages and need no AI. Only for Eufy doorbells and administrators, switched on in the doorbell profile. 🌍 Cloud services receive speech and text.

---

## [1.1.0-rc.26] - 2026-12-28

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Rate baby monitor alarms:** Open alarms are collected on the start page under **Rate alarms**. There you say in your own time whether it really was crying or barking, one by one or with **All correct**. Several alarms in quick succession count as one. They stay there until Home Assistant restarts.
- **Dog barking learns too:** Your ratings now also improve bark detection. It adapts once enough right and wrong alarms are rated and the result is measurably better. Crying and barking can be reset separately.
- **Noise filter for listening:** A filter with the levels **Light** and **Strong** reduces background noise on the parent device. Turn it on or off in the live view at any time. Sound detection is not affected.

### 🐛 Fixed
- **WhatsApp:** One conversation no longer shows up as several chats. Messages written on the phone went to a chat called "None", and some replies to a second chat with the profile name. Pictures, editing, deleting and forwarding now work for such messages too.

---

## [1.1.0-rc.25] - 2026-12-28

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Running baby monitor on all your devices:** The **Baby monitor running** tile now appears on every device signed in with one of the receiver accounts, including a new phone. Tap it to watch and listen. Alarms still go to the selected devices only, and other accounts see nothing.
- **Your choice:** To show the tile on the selected devices only, an administrator turns off **Show running baby monitors on all devices of the receiver accounts** under **Baby monitor → Fine-tuning**. This applies at once, also to running baby monitors.

---

## [1.1.0-rc.24] - 2026-12-28

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🐛 Fixed
- **Baby monitor push:** Tapping an alert also opens the live view directly if your phone now reports under a new ID, for example after the browser storage was cleared. The start page then shows the **Baby monitor running** tile again. This only applies to accounts that are allowed for the baby monitor and have chosen a phone for its alarms. Devices disconnected at the sender stay out.

---

## [1.1.0-rc.23] - 2026-12-28

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Baby monitor “No longer listening”:** If the live view on the parent device drops and no other device is listening, you get a notification after about a minute on the phone you chose under **Alarm via mobile app**. One tap opens the view again. If no phone is chosen, the note appears on the device in the nursery. Nothing is sent when you close the view yourself. You can turn this off in the start dialog.

### 🐛 Fixed
- **Baby monitor camera:** If the camera hangs at the start, the device gives up after 15 seconds, tries again and otherwise uses another camera instead of getting stuck without a message.
- **Changing accounts:** When you sign in to a messenger with another account, the open chat closes, so no message goes out through the wrong account by accident.
- **Scheduled messages:** If it is unclear whether a message arrived, ChatAssistant does not send it again. The card says so and asks before sending once more.
- **Chat list:** If the first load fails, the card tries again on its own.
- **Setting up WhatsApp:** The setup explains the passkey step, notices a wrong address and says why a QR code does not appear.
- **Setting up Signal:** If the Signal app has several accounts, ChatAssistant asks instead of guessing. You link a new phone on purpose. PIN and SMS errors are explained clearly.
- **Discord:** Large attachments arrive complete.
- **Send errors:** Messages about unclear sends appear in your language.

---

## [1.1.0-rc.22] - 2026-12-28

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Archived chats:** Put a chat aside with **Archive** in the chat info. It then sits above the list under **Archived** and stays there, even when new messages arrive. This works for all messengers, only in ChatAssistant and separately for each user. Nothing changes on your phone.
- **WhatsApp profile pictures:** The chat list and the chat show the pictures of your contacts and groups. Home Assistant loads them directly from WhatsApp.
- **New icons:** The ChatAssistant apps share one look.

### 🐛 Fixed
- **Linking WhatsApp:** If the QR code has expired, **Show a new QR code** gets you a fresh one.
- **Sending with Signal:** ChatAssistant now notices when Signal could not deliver a message and assigns edits to the right message. If the connection drops while a photo is being forwarded, its caption no longer arrives twice.
- **Signing out of Matrix:** If you signed in with an access token from another app, that app stays signed in when you sign out in ChatAssistant.
- **Sending with Matrix:** While it is unclear whether a room is encrypted, ChatAssistant asks the server before sending instead of accidentally sending without encryption.
- **Setting up Matrix:** If the server does not answer like a Matrix server, the form says so. Changing the account or server requires a new sign-in.
- **Discord:** Direct messages stay in the list after a restart. If a required switch in the Discord developer portal is off, the message names it.
- **Telegram:** After a failed start ChatAssistant reconnects on its own. **Log out** also ends the session at Telegram.

---

## [1.1.0-rc.21] - 2026-12-27

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🐛 Fixed
- **Linking WhatsApp:** The QR code appears again. With the current WAHA app the box stayed empty.
- **Address of the WAHA and Signal apps:** ChatAssistant proposes the right address if you installed the app from our repository. A saved address stays as it is.
- **Setting up WhatsApp:** After an error message the form keeps what you entered.

---

## [1.1.0-rc.20] - 2026-12-27

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices, including the one in the nursery.

### 🐛 Fixed
- **Baby monitor, Stop no longer gets lost:** If the connection is down when you press Stop, it is sent later, even if you reload the page or close it and open it again. Before, this counted as an outage.
- **Baby monitor, all-clear after Stop:** If an outage warning was already sent and the baby monitor is stopped afterwards, a second message says that the warning no longer applies.
- **Allowed areas, call log:** Only users with the **Landline** area see landline calls, and visits at the QR doorbell need **Cameras and doorbell**.
- **Discord:** The tab has an icon again.
- **Log:** Users without shared contacts in the children's messenger no longer cause an error when they open the card.

---

## [1.1.0-rc.19] - 2026-12-27

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices, including the one in the nursery.

### ✨ New
- **Five 3D screensavers for the baby monitor:** floating dream islands, dream jars, Stone Age night, night reef and a snow globe. Devices that are too slow for them show a flat picture instead.
- **Volume of your voice:** The slider below the talk button sets how loud your voice is in the room. Your device remembers the value for each room.

### 🐛 Fixed
- **Door assistant:** It no longer gives up when the doorbell needs longer until its live stream runs. If it still cannot take over, the doorbell view says so.
- **Baby monitor, muted microphone:** If the microphone is muted in Windows or with the microphone key, the device no longer shows **Active** after 30 seconds, but **Paused** or **No sound**. If it is clearly muted, the parent devices are warned too.
- **Microphone in other pages:** When a page inside Home Assistant opens the microphone, ChatAssistant releases its idle audio output for it. Ringing and warning tones always play to the end.
- **Room climate:** The warnings now speak of the room instead of the nursery.

---

## [1.1.0-rc.18] - 2026-12-27

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🐛 Fixed
- **Writing along in conferences:** With three or more people in a call, each device now starts only after the person there has agreed. Before, the consent of one person could also start the device of another.
- **Hanging up while connecting:** If you hang up while the browser still asks for camera and microphone, no call is placed any more and the camera switches off again.
- **Declined calls:** A late refusal no longer ends the next call.
- **Ringing after a connection loss:** If the caller has hung up meanwhile, your device stops ringing as soon as it is connected again.

---

## [1.1.0-rc.17] - 2026-12-27

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Running baby monitor on the start page:** While a baby monitor or sound monitor you may watch is running, a **Baby monitor running** tile with the device name appears at the top. Tap it to watch and listen. It also shows when the sender loses its connection. The list of stations shows which device is sending.

### 🐛 Fixed
- **Baby monitor:** Remembered devices now show their name while they sleep, not an internal ID.

---

## [1.1.0-rc.16] - 2026-12-27

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Attachment menu:** You now choose photos, files and everything else with large round icons. Only what the messenger supports is offered.
- **Message field:** The plus is on the left, emoji are inside the field, and phones and tablets have their own camera button. On narrow screens, **Send later** and **Translate** are in the plus menu.
- **Long messages** are collapsed and open with **Read more**, also in the direct chat.
- **Reactions:** In WhatsApp, Signal, Matrix and Discord you can react with any emoji. Telegram only allows a fixed set.
- **Forward:** Photos and links now have their own button next to them.
- **Info in the message menu:** It shows the sender, the time, whether the message was edited and whether it was read.
- **Bubbles** have a small point, and **Newest** is a round button.

---

## [1.1.0-rc.15] - 2026-12-27

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices, including the one in the nursery.

### 🐛 Fixed
- **Baby monitor without sound right after the start (mostly iPhone):** If no sound arrives from the microphone, the device in the nursery now tries to repair this itself. Picture, connection and sleep music keep running. If that does not help, the warning names the real reason and offers **Restart**.
- **Messenger chats:** A read receipt no longer removes the star and the "edited" mark.
- **Direct chat:** Line breaks are shown again.
- **Room chat:** A photo or voice message that could not be sent is now marked as failed.
- **Phone book:** Numbers written as "+49 (0)30 …" are recognised, so the name also appears for these calls.
- **Outdated page notice:** It now compares pre-release versions correctly and shows the reload button again.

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

## [1.1.0-rc.14] - 2026-12-26

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices, including the one in the nursery. Check there that the baby monitor shows **Active** again.

### 🐛 Fixed
- **The baby monitor only shows "Active" while it really listens:** If the microphone is muted, the detection model has failed or the device is too slow, it now shows **Paused** with the reason. The parent devices get an outage warning. Once the device is fast enough again, it continues by itself. That is why the parent devices briefly show "Paused" at the start.
- **Baby monitor, outage warning:** It is no longer lost when the integration is reloading or the storage cannot be read for a moment.
- **Baby monitor, battery and room climate:** If sending a warning fails, it is repeated. It always states the current value.
- **Baby monitor, camera and microphone:** The device in the nursery now uses the devices from the settings and remembers a camera you choose in the preview. If it is missing later, one button takes you back.
- **QR doorbell:** Answering now uses the chosen camera and microphone.
- **Night light:** Reloading during a lamp command and damaged lamp data no longer disturb the baby monitor.
- **Call history:** If several people use the same browser, each one only sees their own calls. The local list in the browser therefore starts empty once. The history in Home Assistant is kept.
- **Phone book:** ChatAssistant only sends the CardDAV login to the address you entered. If an `http://` address redirects to `https://`, please enter the `https://` address. Removing the last phone book also deletes the stored contacts.
- **Connected homes:** New addresses outside the home network need `https://`. Existing addresses and Tailscale keep working.
- **Landline:** If the phone app does not answer, signing in no longer hangs. An outage and its end are logged once each.
- **Reloading the integration:** Ringing calls end on time afterwards, **Do not disturb** and quiet time expire at the right moment, and messages you just starred stay starred.
- **Scheduled messages:** A message that is just being sent can no longer seemingly be edited or sent a second time.
- **Conference with friends:** A late invitation no longer applies to the next conference in the same room.

---

## [1.1.0-rc.13] - 2026-12-26

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### 🐛 Fixed
- **Baby monitor on the parent device, phone alerts:** The field **Mobile app alerts for this sender** lists your phones again. Until now it was empty and you could not choose one.
- **Baby monitor on the parent device, sleep music:** The volume slider works again.

---

## [1.1.0-rc.12] - 2026-12-26

**Please restart Home Assistant after the update.** Stop a running baby monitor first and start it again afterwards, because the old version does not reliably survive the restart. Then reload open dashboards once on every device.

### 🐛 Fixed
- **Baby monitor after a restart:** The waiting time for the device in the nursery only begins once Home Assistant has finished starting, and is then five minutes.
- **Outage warning:** If it does not arrive, it is repeated, even after a restart. Until now it counted as sent before delivery.

### ✨ Changed
- **Baby monitor after an outage:** If the device in the nursery only reports back later, the same tab continues monitoring by itself and turns the camera and microphone back on. This works for up to 12 hours. A stopped baby monitor stays off.

---

## [1.1.0-rc.11] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### 🐛 Fixed
- **View once (Signal and Telegram private chats):** The paperclip menu now has the entry **Photo or video to view once**. For a photo you have already picked, the button is labeled **View once**. It also works with HEIC photos from an iPhone.
- **Photos in chats:** If a server in front of Home Assistant refuses a photo as too large, ChatAssistant automatically sends a smaller one.

---

## [1.1.0-rc.10] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### 🐛 Fixed
- **Publishing a status:** Large photos are reduced before sending instead of failing with "HTTP 413". If the server still refuses a photo or it cannot be opened, the dialog says so in plain words.
- **WhatsApp:** For calls with an internal ID, ChatAssistant looks up the phone number and no longer shows an unrelated row of digits.

---

## [1.1.0-rc.9] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on every device.

### ⚠️ What changes
- **Door opener:** If a doorbell has the ring button in the card, the card only opens the door until about 3 minutes after a ring, or longer while the door assistant is talking. The device that rang can never open it. The limit does not apply to opener scripts in the ring window. The lock in Home Assistant itself is unchanged.
- **Signal:** ChatAssistant remembers your account and never switches to another one by itself. If your Signal app has several accounts and no number is configured, choose the one to use once after the update. After unlinking on the phone, link again under **Configure → Signal → Link to phone**.
- **Allowed areas:** With the actions `call`, `set_presence`, `set_dnd` and `set_quiet`, restricted users now only control their own devices. Automations work as before.

### ✨ New
- **Baby monitor, live picture:** Enlarge the picture on the parent device up to five times with two fingers, a double tap or the magnifier, move it and save the visible part as a photo. The photo is created on your device only.
- **Own keywords during a call:** Note keywords in the transcript window or during a phone call. When you evaluate the transcript with the AI, it pays special attention to them. Only you see the keywords, and they stay on this device. When you run the evaluation, they go to the selected AI assistant.
- **Sensor “Night light off at”** with the end of the night light timer, disabled by default.
- **Set up doorbell:** If a button reports several kinds of events, you choose which one rings.

### 🐛 Fixed
- **Baby monitor, night light:** If the lamp cannot be reached when the timer ends, it goes off as soon as it is back, up to 12 hours later and also after a restart.
- **Doorbell:** It no longer rings just because an `event` entity returns after an outage or an attribute changes.
- **QR doorbell:** The sound stops after the ring time even if the connection was lost. If you reload the page during the conversation, the door is free again at once.
- **Saving settings during a call:** Automations and cards now learn that a messenger call is over. The phone doorman still sends its message, missed landline calls are reported, and the wall tablet returns to the previous page.
- **Set up Signal:** “Register new number (code by call)” can be selected again.
- **Dialogs:** Esc only closes the topmost window, not the one behind it as well.

---

## [1.1.0-rc.8] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Baby monitor, night light on the screensaver:** You see the brightness, the time left and a bar that runs down with the timer. The parent device shows the same. You can now also switch the lamp and its timer in the nursery, from the control bar.
- **Baby monitor, gentle fade-out:** With a timer, a dimmable lamp slowly gets darker until it goes off. Home Assistant controls this, also after a restart. If you change the brightness by hand, it continues from there. You can turn this off under **Night light and room climate → Fade out gently with the timer**.

### 🐛 Fixed
- **Baby monitor:** Room climate and song title no longer overlap on the screensaver, in portrait and landscape.

### ⚠️ Good to know
- Some lamps remember their last, very dark level and come on that dark the next time you switch them on elsewhere.

---

## [1.1.0-rc.7] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🐛 Fixed
- **Baby monitor:** The screensaver no longer closes when the sleep music starts and the browser briefly interrupts the audio. The overview with the button to activate sound detection only returns if detection stays paused for more than 5 seconds.

---

## [1.1.0-rc.6] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Baby monitor, night light:** Switch a lamp or smart plug in the nursery from the parent device, without a timer or for 15, 30 or 60 minutes. Home Assistant runs the timer, which continues after stopping the baby monitor and after a restart. Only users who may control the lamp in Home Assistant see it.
- **Baby monitor, room climate:** Temperature and humidity appear on the parent device and on the screensaver in the nursery. If you like, the baby monitor notifies you when it gets too warm, too cold or too dry.
- Select both on the device in the nursery under **Baby monitor → Fine-tuning → Night light and room climate**. They are not available with the baby monitor app as the source.

### 🔧 Improved
- **Baby monitor:** "Enable video" and "Keep screen on" are now switches.

### 🐛 Fixed
- **Settings:** The heading "Your addresses" has enough space around it again.

---

## [1.1.0-rc.5] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Status in WhatsApp and Telegram:** View status updates and stories, publish your own and delete them again. The card asks before publishing. Telegram needs a photo for this.
- **Incoming messenger calls:** The card shows calls from WhatsApp, Telegram and Signal. You can reject them in WhatsApp and Telegram, but only answer them on your phone. Automations can use the event `chatassistant_messenger_call`.
- **Disappearing messages** in Telegram and Signal, set in the chat info. For Signal, you can only turn them off again in the Signal app.
- **View once** for photos and videos in Signal and in Telegram direct chats.
- **Channels** have their own filter in the chat list.
- **Names and terms for the AI:** Under **Configure → AI & transcription → AI assistant**, enter words that are often misheard. The AI spells them correctly in summaries, transcript evaluations, Brainstorm suggestions and the weekly review. The saved transcript stays unchanged. With a cloud AI, the list goes to the provider with every evaluation.
- **System check:** Under **Settings → Device**, ChatAssistant checks this device's camera, connection and permissions and suggests what helps. Measurements stay in the browser, and nothing changes by itself.
- **Economical camera picture** for weak devices and slow connections: 640 × 360 at 15 frames per second. Off by default.

### 🐛 Fixed
- **WhatsApp:** Disappearing messages and "View once" are no longer offered because the WhatsApp gateway supports neither. You can now set your own member tag in groups.

---

## [1.1.0-rc.4] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🔧 Improved
- **FRITZ!Box phone book:** ChatAssistant now reads the phone book itself and no longer needs the `fritzconnection` library. Settings and displayed names stay the same.
- **Quality Scale:** By our own assessment, ChatAssistant now also meets all Platinum rules of Home Assistant.

### 🔒 Security
- The phone book link contains a FRITZ!Box session ID and never appears in the log. With the encrypted connection turned on, the phone book itself is now only loaded encrypted, too.

---

## [1.1.0-rc.3] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🐛 Fixed
- **Xplora, school times and reminders:** The day preset buttons for every day, weekdays and weekend also appeared in every list entry, where they did nothing or changed the days of another entry that was open for editing. They now only appear when adding or editing.

---

## [1.1.0-rc.2] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### 🎨 Design
- **Direct chat in light themes:** The chat with a device was black even in a light theme, with glaring white buttons. It now follows your theme, light or dark.
- The chat next to a running video call stays dark.

---

## [1.1.0-rc.1] - 2026-12-25

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Allowed areas per user:** As an administrator, decide what a user may use in ChatAssistant, for example only chat and Xplora. Everything else disappears from the card and is also refused by Home Assistant. Find it under **Configure → Privacy & statistics → Allowed areas per user**. Without an entry, everything stays as it was.
- **New scenes and lullabies for the baby monitor:** Six screensavers (hedgehog family, kitten, koalas, sailboat, penguins, unicorn), five songs and the sounds crickets, purring cat and train ride.

### ⚠️ Good to know
- The areas only apply to ChatAssistant, not to entities, cameras and dashboards of Home Assistant itself.
- Notifications from the baby monitor and from doorbells with a camera still go to all phones you selected there.

---

## [1.1.0-beta.9] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload open dashboards once on all devices.

### ✨ New
- **Doorbell for any camera:** As an administrator, set up a doorbell in four steps in the card under **Settings → Doorbell**, even for cameras without a doorbell button. The camera's own button, another button from Home Assistant or a button in the card can ring. You can test it before saving. Existing doorbells stay as they are.
- **Lock as door opener:** Besides a script, you can now choose a lock directly. The card always asks before opening, and Home Assistant checks whether you may control the lock. A lock never opens from the push notification.
- **Baby monitor keeps the screen on:** The parent device no longer falls asleep while the live view is open. Turn this off with **Keep screen on**. The pause key on a headset no longer mutes the baby monitor.

### 🔧 Fixed
- **Door assistant understands short answers better:** Some speech engines write a German "Ja" as "Yeah" or "Ya". That now counts as yes, as do "Ja, bitte" and "Ja, gerne". "Ja, aber" (yes, but) still does not count as consent. It also recognizes spelled-out parcel carriers better.

### ⚠️ Good to know
- If a tablet with the ring button hangs outside, give it its own user account that may control neither lock nor script.
- The new setup has not been tested with real locks or with Reolink and Ring doorbells yet. Talking through these doorbells is not possible yet.

---

## [1.1.0-beta.8] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload open dashboards once.

### ✨ New
- **Sleep music via Music Assistant:** If you choose a Music Assistant speaker for the baby monitor, you can simply search for music by name. It finds playlists, radio stations, albums and tracks. If you like, similar music keeps playing afterwards.
- **Known faces at the door (experimental):** The autonomous door assistant greets people by name when your face recognition reports them, for example Frigate or Double Take. A recognized face never opens the door. Off by default, set it up in the doorbell profile.

### 🔧 Changed
- **Sleep timer on a speaker:** The music fades out during the last minute. Before, it stopped abruptly.

---

## [1.1.0-beta.7] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload open dashboards once on both baby monitor devices.

### ✨ New
- **Talk to the nursery:** Hold the new button on the parent device and talk, your voice is played in the nursery. Sleep music gets quieter meanwhile. Only one device can talk at a time, for up to 60 seconds in a row.
- **Sound level in the nursery:** A bar on the parent device shows how loud it is there.

### ⚠️ Good to know
- While somebody talks, the baby monitor raises no alarm. Detection continues two seconds after release at the latest.
- The button is not available when the baby monitor app is the source.

---

## [1.1.0-beta.6] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload open dashboards once.

### ✨ New
- **Phone doorman (experimental):** If nobody answers the landline, an assistant takes the call. It says that it is one, asks for name and reason and sends you a short summary, which is also in the call log. It never takes calls from numbers in the phone book, and no sound is stored. You need the phone app version 2026.12.10 or later. It is off by default; check yourself whether you may use it where you live before you switch it on. It has not been tested with real calls yet.
- **Wake a wall tablet:** With Browser Mod the screen switches on for calls, the doorbell and the QR doorbell, and ChatAssistant opens. Afterwards the previous page returns. Set it up on the tablet under **Settings → Device**.

---

## [1.1.0-beta.5] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload open dashboards once.

### ✨ New
- **QR doorbell (experimental):** Visitors scan a sign with their phone and ring without an app or account. You talk to them, with video if you like, or they leave a message. Set it up under **Settings → Doorbell → QR doorbell** and print the sign there. The QR code contains the address of your Home Assistant, so it is off by default. Turn on two-factor authentication for all accounts first. It has had little testing with real phones so far.
- **Six new screensavers for the baby monitor:** night train, northern lights with polar bears, sleeping dinosaurs, tree house in the rain, sea turtles and lantern festival.
- **Restart the statistics:** In the **Statistics** tab you can start counting again from today. The call list is kept, and you can undo it. It only applies to you.

### 🐛 Fixed
- **Signing in again:** After signing in again to phone, WhatsApp, Signal, Matrix or Telegram, devices disconnect briefly only once instead of twice.

---

## [1.1.0-beta.4] - 2026-12-24

**Please restart Home Assistant after the update.** Then reload any open dashboards once.

### ✨ New
- **Search your transcripts:** The search under **Transcripts** now also finds what was said. It shows the passage and opens the transcript there. You only find transcripts you are allowed to open.

### 🔧 Changed
- **Long conversations are evaluated completely:** Until now, the middle of long conversations was left out. The AI assistant now works through them in parts and merges the results. If something is still missing, it says so above the result. This takes longer and needs more AI requests. With a cloud assistant, the whole text goes to its provider.
- **Texts in the language of Home Assistant:** Preset push replies and announcements, Telegram buttons and error messages appear in English unless Home Assistant is set to German. Your own texts stay as they are.
- **Only for languages other than German:** Android phones get new notification channels, so set their sound and importance again once. AI summaries appear in English. After changing the language, reload the integration.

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
