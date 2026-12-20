# Changelog: ChatAssistant

All notable changes to this project are documented in this file.

---

## [3.0.0-rc.7] - 2026-12-20

### 🚪 Door assistant
- **Understands "pardon?":** If a visitor says "wie bitte", "didn't understand" or speaks English, the assistant repeats the last sentence right away – in English if English was spoken (at most three times).
- **Nobody home?** Optionally the visitor can leave a message (up to 20 s). Selected phones get the text and a protected audio link (24 hours); quiet hours apply.
- More robust: streams stop cleanly, late audio and stuck flows are handled.
- New documentation in README and wiki.

### 🧭 Reorder the navigation
- Move card tabs by dragging (desktop) or long-press (phone); hide them under **Settings › Customize navigation**. Stored per HA user.

### ⚙️ Options
- The options menu lists only what is switched on per area, as calm text instead of many check marks.
- Fix: settings under **"Advanced"** (e.g. "Show transcript as HA notification") are now saved.
- Speech-to-text engines are marked **local** or **cloud**; new guide "Fully local transcription" (Whisper via Wyoming).

### 🧹 Cleanup
- Mute switches of devices offline for 30 days are removed automatically; devices with the same name get a short ID.
- The name changed at the top right now survives a restart.
- Matrix room **#chatassistant:matrix.org** under Help & contact.

---

## [3.0.0-rc.6] - 2026-12-19

### 🚪 Autonomous door assistant (new, preview)
- New **mode per door station**: off / assisted / **autonomous**. In autonomous mode the doorbell greets visitors itself, asks who is there and whom they want to see, and sends every answer right away to Echos, speakers and phones. Default is "off" – nothing changes for existing setups.
- **Fully customizable conversation**: in the new flow editor (door station settings) write every sentence and question yourself, set keyword rules (e.g. parcel services, cash on delivery, signature), time limits and retries. Use the **test run** to type a visitor answer and see which step follows.
- Built-in template: greeting, parcel services with drop-off hint (only if allowed), liability notice for leaving parcels at the door, otherwise "Please wait, I'll get someone."
- **The door is never opened automatically.** The decision stays with the residents.
- First support for **Eufy doorbells** (via eufy-security-ws, tested with T8200). Speech via your own Assist pipeline.
- Note: not yet field-tested – feedback welcome.

---

## [3.0.0-rc.5] - 2026-12-19

### 🆘 Help & contact
- New section **Settings › Help & contact**: “New issue on GitHub” link for everyone, **“Report a bug”** (preview with redaction) for admins. Matrix and Discord rows appear once the community links are set.
- The “Report a bug” links in logs, call lists and doorbell events have been removed again.

### 🎙️ Remaining-time bar calculates correctly
- The bar while recording voice now follows the **actually measured data rate** and shows the kbit/s. Before, Signal's 5-minute limit dominated, so Standard and HD looked the same.

### 🎨 Polish
- Close buttons in all dialogs are now perfectly round (min. 44 × 44 px); the focus ring only shows for keyboard use.

---

## [3.0.0-rc.4] - 2026-12-18

### 🐞 Report a bug
- New **“Report a bug”** button (admins only): report with an editable preview, personal data redacted, handed over as a prefilled GitHub issue only on your own click – no telemetry.
- In the logs (calls, landline, transcripts, doorbell events) each entry has **“Report this bug”** with up to two context lines before and after.

### ⚙️ Tidier settings
- **Calls & sound › “On all HA pages”** is now a row with a short status and an **“Open”** button; the individual options (doorbell, calls, landline, broadcast, messages, call on other pages) live in the dialog. Saved settings are kept.

---

## [3.0.0-rc.3] - 2026-12-18

### ✨ New
- **Message menu:** A ⋯ button next to each message bundles all actions – reply, forward, **copy**, transcript, use for arrival, delete. The bubble only shows the content.
- **Copy:** Copies the whole message (the transcript for voice messages) to the clipboard, confirmed with "Copied".
- **Remaining time while recording:** A bar shows how long you can keep talking – computed from the upload limit and quality level, orange from ~75 %, red near the end; recording stops cleanly at the limit.
- **Size before sending:** Images and files show their size relative to the limit.
- **Matrix:** The homeserver's upload limit is queried and respected.

### 🔧 Internal
- Wiki tests updated and added to CI; two missing links added to the wiki home page.

---

## [3.0.0-rc.2] - 2026-12-18

### ✨ New
- **Selectable voice quality:** Settings offer four levels for voice messages – Economy (24 kbit/s), Standard (32 kbit/s), High (64 kbit/s) and HD (128 kbit/s). Applies to all messengers and the call chat; the setting shows the approximate size per minute.
- **Doorbell live view:** Talk through the door station straight from the live view ("Talk"); camera sound is now labelled "Listen". The event log is a collapsible table that remembers whether it is open.

### 🔧 Internal
- Camera history test is now reliable (did not wait for the recorder).

---

## [3.0.0-rc.1] - 2026-12-18

### 🐛 Fixed
- **Long Signal voice messages:** Voice messages to Signal are now recorded compactly (32 kbit/s, 3 minutes ≈ 0.8 MB instead of over 4 MB). If a file is still too large, a clear message replaces the raw error code; HA logs the rejection with size and type.

### 🔧 Internal
- Release candidates (`-rc.N`) are always published as pre-releases, like betas.

---

## [3.0.0-beta.9] - 2026-12-18

### ✨ New
- **Multi-select in chats:** select several messages at once and delete or forward them.
- **Member tags:** group management lets you tag members.

### 🐛 Fixed
- An expired personal mute kept a chat silent. The chat notifies again as usual.

### 📚 Docs
- New wiki page "Assist extension" with a step-by-step test for `*44`.
- Wiki brought up to date: outdated notes corrected, features up to beta.8 added.

---

## [3.0.0-beta.8] - 2026-12-18

### ✨ New
- **Call HA and ask:** Via the internal extension `*44` you ask a local Assist (Ollama, its own pipeline named `*44`) a short question. The answer plays only on the handset, call content stays out of the log. Without a matching pipeline the echo test remains.
- **Keypad shortcuts:** `PIN*1#` announces the sun position (PIN in `secrets.yaml` as `chatassistant_sun_pin`). After repeated wrong entries the extension is locked for 5 minutes, across calls. Opening the door or other services is not possible this way.

---

## [3.0.0-beta.7] - 2026-12-18

### ✨ New
- **Door assistant complete:** optional 15-second timer before the AI takes over, camera snapshot of the visit, quick replies as Telegram buttons per visit type, groups as senders and talk-back for residents.
- **Kids watch "On my way":** When the watch reports "On my way", ChatAssistant remembers the travel time. If the child isn't home in time, the watch gets a gentle check-back and both parents get a notice.
- **Archive search with context:** A hit opens the chat with up to 20 messages before and after.
- **Telegram albums:** Photos sent together appear as one album.
- **Internal Assist extension `*44`** (phone app, off by default): its own secured SIP account, home network only, trunk lines stay blocked. First step with an echo test, voice dialogue follows.

### 🎨 Improved
- **Settings reorganised** into 8 areas like Brainstorm: every page has a "Back" toggle that saves, status lines and collapsible "Advanced" sections. Every menu entry now has an icon.

### 🧪 Tests & docs
- New tests for leaving a conference with two guests and muting per message type.
- Analyses of HA_SIP_Service and chat-server-addon in `docs/`.

---

## [3.0.0-beta.6] - 2026-12-17

### ✨ New
- **AI door assistant** (off by default), new "Doorbell" tab in the card: If nobody answers the door, tap "AI takes over". A local Assist agent announces that it is a digital assistant, answers questions from your "Info for the door" and notes everything else. It never opens the door and never reveals who is home. Transcript and quick replies are shown live. Approved Telegram contacts can reply, and their reply takes priority.
- **Visitor types** for the door assistant: appointment/physio (calendar), parcel, grocery delivery, private visit and unknown. Each has its own replies, quick texts and notification channels. They are matched automatically and can be corrected with one click. Frigate hints are optional and off by default.
- **Kids' watch arrival:** When the Xplora watch reports "I'm home", the Echo greets the child. It can also play stored texts or recorded voice messages from the parents, depending on conditions (who is home, time, weekday), once or recurring. The parents get a confirmation afterwards. Off by default.

### 🛠 Improved
- Integration Quality Scale Platinum: HTTP only through HA's shared session, strict typing (mypy --strict) for the whole integration, test coverage above 97 %. Two small bugs in friends and calendar replies were fixed along the way.

---

## [3.0.0-beta.5] - 2026-12-17

### 🛠 Improved
- If the address friends use to reach your Home Assistant is missing, HA shows a repair notice with steps to fix it. It disappears on its own once the address is valid.
- Many more automated tests (coverage now above 95 %).

### 📝 Docs
- The "Settings" wiki page now covers every option, including Xplora notifications and Echo announcement volumes.
- Integration Quality Scale: Silver fully met, Gold except typing topics.

---

## [3.0.0-beta.4] - 2026-12-17

### ✨ New
- Inviting friends by QR code now works in every browser: scan with the camera or upload a photo of the code. The QR code contains a link that opens the invitation directly.

### 🛠 Improved
- Diagnostic and configuration entities are now categorised properly; rarely used ones are hidden by default. Existing entity IDs stay the same.
- Integration error messages are translated into German and English.
- Backup: a disabled message archive is skipped. After a backup error the archive resumes writing immediately.
- WAHA app: update instructions added.

### 📝 Docs
- README and wiki fully describe all options, entities, examples and known limitations (Integration Quality Scale: Silver evidence, Gold docs).

---

## [3.0.0-beta.3] - 2026-12-17

### ✨ Changed
- If a device cannot share its screen (HA app, phones, no HTTPS) or you lack permission, the button now stays visible but greyed out. A hover hint and a small dialog on tap explain why, tell you what to do and link to the wiki. If screen sharing is turned off entirely in the options, the button stays hidden.

### 📝 Docs
- New overview of which devices and browsers can share their screen or only watch.
- Features that have only been tested automatically are marked 🧪 Experimental: screen sharing, scheduled Echo volume with its exceptions, passive stations and Discord.
- Call for feedback on devices, browsers and apps.

---

## [3.0.0-beta.2] - 2026-12-17

### ✨ New
- Echo volume exceptions (Options → "Announcements & names" → "Exceptions & Echo volume"): selected announcement types (audio and video calls, house conferences, Xplora messages) keep the daytime volume in the evening. Each Echo can get its own daytime and minimum values. Quiet hours still apply.

### 🐛 Fixed
- Revoking screen sharing now takes effect immediately in cards that are already open.
- Echo announcements keep the speaking pause even when the volume does not change.
- Passive stations pick up a renamed device; broadcast calls no longer count them as reachable.
- Turning reachability off on a page without a ChatAssistant card now really ends the station there.
- WhatsApp polls show up again from the archive after a restart.
- Messenger archive: deleted polls disappear, expired messages are no longer copied or shown, votes during a backup are no longer lost.
- Signal: view-once and expiry are kept, contacts and avatars are refreshed.

### 📝 Docs
- README, wiki and draft release notes for 3.0.0 updated; concept for remote control in house calls (docs/KONZEPT_fernsteuerung.md).

---

## [3.0.0-beta.1] - 2026-12-16

### ✨ New
- Quieter Echo announcements by time of day (Options → "Announcements & names" → "Schedule announcement volume"): a fixed day volume (default 6), then from a start time (default 6 pm) one step quieter per hour down to a minimum (default 3). ChatAssistant restores the previous volume afterwards. Off by default.
- Devices can appear as a station as soon as any Home Assistant page is open (Options → "Reachability on all HA pages", configurable). These stations are only shown: this does not make them reachable automatically and they do not access the microphone. Several tabs do not create duplicate stations.

### 🧪 Tests
- New checks for bugs in the messenger archive and in Signal (from the review), to be fixed in the next betas.

---

## [2.78.0-beta.3] - 2026-12-16

### ✨ New
- Configurable screen sharing (Options → "Screen sharing"): allow it separately for home calls and calls with friends, choose who may share (everyone, admins only, selected users), quality "Sharp" (up to 1080p, 15 fps) or "Smooth" (up to 720p, 30 fps), and optionally send audio (Chrome on desktop). Home Assistant checks permission before every share.
- Without audio sharing calls stay technically unchanged; the extra audio line is only added when sharing with sound.

---

## [2.78.0-beta.2] - 2026-12-16

### ✨ Changed
- The first tab with the stations is now called "Chat" instead of "Start".

---

## [2.78.0-beta.1] - 2026-12-16

### 🐛 Fixed
- Includes 2.75.12: Signal chats show the contact's profile picture.

---

## [2.77.0-beta.9] - 2026-12-16

### 🐛 Fixed
- Includes 2.75.11: "New chat" for Signal lists all contacts again.

---

## [2.77.0-beta.8] - 2026-12-16

### 🐛 Fixed
- Includes 2.75.10: "New chat" for Signal lists only contacts with a Signal account.

---

## [2.77.0-beta.7] - 2026-12-16

### 🐛 Fixed
- Includes 2.75.9: "New chat" for Signal lists the contacts of the linked phone, with search, instead of only asking for a number.

---

## [2.77.0-beta.6] - 2026-12-16

### ✨ New
- "Phone" tab: missed landline calls now show as a number on the handset icon, the tab is highlighted and pulses briefly on a new missed call – like the Xplora tab. Opening the tab clears the number; the read mark is shared across all of the user's devices. At most the last 7 days are counted.

---

## [2.77.0-beta.5] - 2026-12-16

### 🐛 Fixed
- Includes the fix from 2.75.8: in "Microphone & sound settings", the level bar now moves on iPhone too.

---

## [2.77.0-beta.4] - 2026-12-16

### 🐛 Fixed
- Includes the fix from 2.75.7: in the doorbell pop-up, the "Open the door?" prompt appears on top again instead of invisibly behind it, and confirming opens the door even after "Close".

---

## [2.77.0-beta.3] - 2026-12-16

### 🐛 Fixed
- Includes the fix from 2.75.6: "Call" → "Phone app on this device" now opens the phone app for Xplora watches, and the dialog then shows the number.

---

## [2.77.0-beta.2] - 2026-12-15

### 🐛 Fixed
- The "Transcripts" tab showed the number of all saved transcripts in brackets, so it never went away. It now counts only transcripts added since you last opened the tab; opening it clears the number. The read mark is stored in your HA profile and applies to all your devices.

---

## [2.77.0-beta.1] - 2026-12-15

### 🐛 Fixed
- Same content as 2.76.0-beta.10, only renumbered: GitHub and the Marketplace sort "beta.10" below "beta.9", so beta users were offered beta.9 instead of beta.10, or had it reinstalled.

---

## [2.76.0-beta.10] - 2026-12-15

### ✨ New
- Xplora: When a watch sends a new message, a banner such as "New voice message from Jonathan" appears at the top of the card. Tapping it opens that watch's chat. The banner disappears after 10 seconds, when closed, or once the chat is open.
- Xplora: While messages are unread, the Xplora tab is highlighted and briefly pulses when one arrives. A dot in the card header shows unread messages. With reduced motion, only the colour remains.

---

## [2.76.0-beta.9] - 2026-12-15

### ✨ New
- Xplora: Quick messages are no longer shown permanently below the chat. A button next to the message field opens them as a pop-up. Tapping a quick message sends it and closes the pop-up; a draft in the input field stays. Add or delete your own quick messages right in the pop-up. Escape or a tap outside closes it.

---

## [2.76.0-beta.8] - 2026-12-15

### ✨ New
- Xplora: Unread messages are now visible. The tab shows "Xplora (n)", each watch its own count. New messages appear at once, without reloading. The read state is kept per Home Assistant user.
- Xplora: Optional push notification to the phone with a direct link to the chat, a reply button and, for pictures, a protected preview. Also optional: Echos announce new text messages. Both are off by default and respect the quiet time (Settings → Announcements).

### 🐛 Bug fixes
- Xplora: Voice messages sent from the card now play on the watch. The card converts the recording to AMR, the format the watches play, before sending. Previously it went out as MP3, because FFmpeg in Home Assistant cannot encode AMR, and the watch showed "message type not supported".

---

## [2.76.0-beta.7] - 2026-12-15

### 🐛 Bug fixes
- Calls to friends and partner homes: when the other side declines or hangs up, the call now ends completely internally too. Before, diagnostics kept it listed as running.
- Voice input: the recording now stops exactly at the time limit. Before, the last chunk went a little past it.
- Voice message transcription: when it is cancelled (e.g. view closed), FFmpeg no longer keeps running in the background.
- Phone book: the limit of 5000 contacts now applies to FRITZ!Box and CardDAV together. Before, CardDAV could still add contacts beyond the limit.
- Telephony: if the phone app rejects the password right as Home Assistant starts, the reauthentication dialog now appears. Before, it was missing in this case.
- Signal: a sent contact card can no longer be edited through the action either. The card already blocked editing.

---

## [2.76.0-beta.6] - 2026-12-15

### ✨ Improvement
- Xplora: when the watch is charging, the header now says so: charging icon and “83 % · Charging”. In the statistics the charging tile shows a charging icon, “Not charging” is greyed out. The Xplora cloud never reports charging for some watches (e.g. X6S); the Xplora integration from v1.6.1-beta.5 therefore derives it from the battery trend (rising = charging; holding from 80 %, e.g. battery care = not charging).

---

## [2.76.0-beta.5] - 2026-12-15

### 🐛 Bug fix
- Xplora: a watch that is switched off now shows as offline once it stops answering. Before, it kept saying "online".
- Xplora: a battery level older than two hours is greyed out and shows its age, e.g. "3 % · 2 days ago". "Updated … ago" now shows the time of the last real location instead of the last poll. Most accurate with the Xplora integration v1.6.1-beta.3 or later (attribute `battery_time`).

---

## [2.76.0-beta.4] - 2026-12-15

### 🐛 Bug fix
- Dialogs now cover the whole screen instead of just the card. On phones the card was shorter than the screen, so "Privacy & transparency" was still cut off in beta.3.

---

## [2.76.0-beta.3] - 2026-12-14

### 🐛 Bug fix
- Long dialogs (e.g. "Privacy & transparency") were cut off at the bottom on phones, so the buttons below could not be reached. Dialogs now scroll inside.

---

## [2.76.0-beta.2] - 2026-12-14

### 💬 Messenger card
- Global search across all chats and a chat info panel with members, description and group management (add/remove members, make admin, edit description, create a group).
- Share contacts from the phone book, create and vote in polls, send stickers and GIFs.

### 🧩 More groundwork (card controls follow)
- Delete or forward several messages at once.
- Disappearing messages and "view once" where the network supports it.
- Member tags and group events (join, leave, rename).

### 🛡️ More reliable (Home Assistant quality tier Silver)
- When a messenger login expires (WhatsApp/WAHA, Signal, Matrix, Discord, phone app), Home Assistant asks you to sign in again instead of failing silently.
- Connection sensors turn "unavailable" when the service is gone; the log shows the outage once and the recovery once instead of a flood of errors.
- Unloading and reloading the integration stops all background work cleanly.
- Errors in ChatAssistant actions (scripts, automations) come back as clear Home Assistant messages.
- All settings documented in the wiki.

---

## [2.76.0-beta.1] - 2026-12-14

### 📞 Reachable in several tabs
- With Home Assistant open in several tabs, exactly one tab per device takes over the connection and rings. All other tabs still show the call and can answer, decline or reply.
- When a background tab rings, its title flashes ("📞 Call from …"). Optionally a browser notification is shown as well (button "Allow browser notifications").

### 💬 New messages on all HA pages
- New checkbox "New messages" under "On all HA pages", per device, off by default. When on, pages without the card show a small toast with sender and first line; tapping it opens the chat.
- New switch in the integration options ("Reachability"): turns ChatAssistant off entirely on pages without the card.
- On pages without the card ChatAssistant starts leaner: messengers, transcription and video load only when needed.

### 🧩 Groundwork for polls and groups
- Backend for polls (create, vote, archive) and for group management with permissions in chat info. The card UI follows.
- Internal: WebSocket commands are split by area. Nothing changes for users.
## [2.75.8] - 2026-12-16

### 🎙️ Microphone & sound: level meter moves on iPhone too
- In "Microphone & sound settings" on iPhone, the camera picture ran but the level bar stayed empty while speaking. Safari had paused the audio measurement because it only started after microphone permission. It now starts right when you tap "Preview".

---

## [2.75.7] - 2026-12-16

### 🔔 Doorbell: "Open door" works again in the doorbell pop-up
- The "Open the door?" prompt sat invisibly behind the doorbell pop-up. Tapping "Open door" seemed to do nothing, and the prompt only showed up after "Close". It now appears right on top.
- If you confirm the prompt, the door opens even when the pop-up has been closed in the meantime. Before, the confirmation was silently dropped.
- Messages like "Door buzzer triggered" are now visible above the pop-up too.

---

## [2.75.6] - 2026-12-16

### ⌚ Xplora: Call the watch with the phone app
- "Call" → "Phone app on this device" now opens the phone app with the watch's number. In the Home Assistant app on a phone, nothing happened before.
- The dialog then shows the number. If no phone app opens (e.g. on a PC), you can dial it from there.

---

## [2.75.5] - 2026-12-14

### 🔔 Doorbell: still image and live are easy to tell apart
- While no video plays, the card shows “Still image · refreshes every 2 s” instead of just “Still image”. The camera picture reloaded every two seconds can no longer be mistaken for live video.
- The card now finds the video even when it sits deeper inside the player and starts it itself (muted), so “Live” appears more often.
- Tapping the status shows a short diagnosis (which player, video state, connection). If the video does not start, the same diagnosis is logged once to the browser console.

---

## [2.75.4] - 2026-12-14

### 🔔 Eufy doorbell shows a picture reliably again
- If the Eufy doorbell stream is already running (e.g. for Frigate), ChatAssistant reuses it instead of starting a second one.
- A hung stream that delivers no picture is stopped and restarted once.
- If the link to the Eufy app breaks, ChatAssistant reloads the Eufy integration once and tries again, at most every 10 minutes.

---

## [2.75.3] - 2026-12-14

### 📞 Dialling from every card
- Fixes a bug from 2.75.2: with several ChatAssistant cards loaded in the same window, dialling failed in a card that wasn't registered itself, although it showed "Ready". Every card now hands dialling, answering, hanging up, mute, hold and tone dialling to the registered card.
- Incoming calls and the call state show up in every open card.

---

## [2.75.2] - 2026-12-13

### 📞 Landline registers reliably again
- Only one card per browser tab registers with the phone now. Before, several instances (popup, editor preview, a second card) could pile up registrations until the Phone app refused new ones and the card got stuck on "Connecting …". When the registered card is closed, another open card takes over.
- After a refused registration the card retries with a delay; ↻ in the Phone tab re-registers right away.
- If the Phone app is unreachable for more than 2 minutes, a repair notice appears. It clears itself once the app is back.
- Note for automations: the error code for an unreachable Phone app is now `ami_unreachable` instead of `unreachable`. New phone events: `ami_unreachable` and `ami_recovered`.
- Phone app 2026.12.7: old registrations are replaced instead of new ones being refused (`max_contacts = 5`, `remove_existing`); Asterisk package versions are pinned.

---

## [2.75.1] - 2026-12-13

### 🛠️ Quality: Bronze tier complete
- All rules of the Bronze tier of the Home Assistant quality scale are met.
- Actions, WebSocket commands and views now answer with a clear "not loaded" when the integration isn't loaded, instead of failing.
- Reloading the integration leaves nothing stale behind; starred messages are no longer overwritten by an outdated copy.
- All entities share a common base. Your entity names and IDs stay the same.
- The wiki now covers complete removal and the missing actions `weekly_review` and `doorbell_test`.

---

## [2.75.0] - 2026-12-13

### 🔗 Link previews in messenger chats
- The first link in a message now shows a small preview with image, title, site name and short description. Tapping opens the link in a new tab.
- While typing, the card shows the preview below the input; ✕ hides it for this message.
- Previews load only once the message is visible. Images come through Home Assistant only; the browser never contacts third-party sites. With **Fetch link previews locally** turned off, nothing is shown.

### 🛠️ Quality (Quality Scale Bronze, steps 2–4)
- The **weekly review** action is always registered and reports clearly when ChatAssistant is not loaded.
- If its own storage cannot be loaded at startup, Home Assistant retries the setup later. An unreachable messenger no longer blocks startup.
- Remote access: address and TURN server are validated on save (http(s) address, `turn:`/`turns:`).
- Cleaned-up brand files, dependency overview. Shorter README, full guide in the wiki.

---

## [2.74.2] - 2026-12-13

### 🔗 Link preview (groundwork)
- New option **Fetch local link previews** (default: on). Home Assistant fetches title, description and a small preview image for links itself, without a third-party preview service. Internal addresses in your home network are never fetched. Display in the card follows in an upcoming version.

### 🛠️ Quality
- Setup: help texts for choosing the sidebar and dashboard view.
- Full tests for setup and every options step (Quality Scale Bronze, step 1).

---

## [2.74.1] - 2026-12-13

### 🛠️ Fixed
- **Xplora: own quick texts** are now saved in your Home Assistant profile instead of only in the browser. They survive the app clearing its storage and appear on every device you are signed in on. Quick texts saved so far are taken over the first time the chat opens.

---

## [2.74.0] - 2026-12-13

### ⭐ Starred messages
- The message menu has **Star** and **Remove star**. Starred messages show a small star.
- The new **Starred** filter in the chat list shows all starred messages. Tapping one opens the chat at the right spot.
- Stars follow the configured message retention. When a HA user is deleted, their stars go too.

### 🛠️ Quality
- Hassfest is clean again: missing dependencies added, addresses in the setup texts are now placeholders.
- New: `quality_scale.yaml` with the status for Home Assistant's Integration Quality Scale (target Bronze).

---

## [2.73.0] - 2026-12-13

### 💬 Messenger: mentions, location, drafts, filters and emojis
- **@Mentions:** type `@` in a group chat and the card suggests members (arrow keys, Enter, Tab or tap). Mentioned names are highlighted; messages that mention you are marked in colour and the chat shows an `@` in the list.
- **Location:** received locations appear as a simple card with name, HA zone, address and coordinates, without external map images; a tap opens OpenStreetMap. Administrators can send their own location (after confirming) or an HA zone from the attachment menu.
- **Drafts:** unfinished text is kept per chat, even after switching or reloading, and shows as “Draft: …” in the chat list. Old drafts disappear after 30 days.
- **Chat list filters:** chips for All, Unread, Groups and Pinned.
- **Emoji picker** in the composer, with recently used emojis.

### ⭐ Starred messages (groundwork)
- The backend stores stars separately per HA user (up to 2000 each); deleted messages lose their star. The card controls follow.

---

## [2.72.0] - 2026-12-13

### 💡 Brainstorm suggestions from call transcripts
- New option (off by default): after each saved conversation the AI assistant looks for tasks, ideas, shopping items and appointments in the background.
- You get a push such as „3 suggestions found“ with a direct link. In the **Transcripts** tab you pick what goes to Brainstorm, or discard everything. Nothing is created without confirmation.
- Only participants and administrators see suggestions. Cloud AI only with consent; room calls with external partners are excluded.
- Existing entries (same text and same date) are not created twice.

### 📍 Location and @mentions (groundwork)
- Messengers now report locations and @mentions and can send them where the service allows. The card display follows in one of the next versions.

### 🩺 Diagnostics download
- Devices & services → ChatAssistant → **Download diagnostics** now provides a file for bug reports. Credentials, phone numbers and tokens are redacted.

### 🧩 Local apps Signal, WhatsApp (WAHA) and Phone
- Watchdog: if an app hangs, HA restarts it. Settings with German and English labels, own changelogs.

### 🛠️ Stability
- Broken timestamps in the chat archive and damaged scheduled-message entries no longer disturb startup.
- Many new automated tests (telephony, friends, conference, notifications, Xplora, helpers) and a check of every pull request on GitHub.
- Plan for an AI door assistant (docs/PLAN_tuerassistent_en.md).

---

## [2.71.0] - 2026-12-13

### 🖥️ Share your screen in calls
- New **Share screen** button in the call bar. It replaces the camera with your screen or a window; when sharing ends (button or browser bar) the call switches back to the camera.
- Works in direct calls, the house conference, rooms and with friends as guests.
- Sharing works in desktop browsers over HTTPS. Phones and tablets hide the button but can watch shared screens.
- Audio-only calls hide the button.

---

## [2.70.0] - 2026-12-13

### ↪️ Forward messages
- The message menu now has **Forward**. Pick a chat from all messengers, with search.
- WhatsApp, Telegram and Discord forward natively inside their own network, like the app.
- Signal, Matrix and forwarding between messengers send it as a **new message** (text and one attachment); the dialog shows which way is used before sending.
- Incoming forwarded messages are marked "Forwarded" where the messenger reports it.
- Admins only, like edit and delete.

---

## [2.69.0] - 2026-12-13

### ⌚ New Xplora triggers for automations
- Four new templates in the automations view: new chat message from the watch, battery below an adjustable threshold, charging starts, charging stops.
- New messages fire the `chatassistant_xplora_message` event when the history refreshes. It only contains watch, direction, media type and time, never the message text, and does not repeat after a restart.
- The wiki lists all ten Xplora triggers with YAML examples.

### 🔒 AI analysis without tools
- Summaries, call analysis and the weekly review now only run with an AI assistant that has Home Assistant control and provider tools (e.g. web search) turned off, so call content can never switch devices.
- Call text no longer ends up in debug logs or the Assist history.
- **Migration:** if ChatAssistant reports "This AI assistant cannot analyze transcripts without tools", pick an assistant without HA control in the ChatAssistant options (or turn control off for the current one).

---

## [2.68.0] - 2026-12-12

### 💬 Messengers like in the app
- **Reactions:** see emoji reactions and add your own (long press, right click or keyboard); tap again to remove yours. WhatsApp (WAHA), Telegram, Signal, Discord and Matrix.
- **"typing …" & online:** typing indicator in the chat header and chat list; online status or "last seen" in direct chats where the messenger provides it. Sending your own typing signal is an option and off by default; draft text is never sent.
- **Edit:** edited messages show "edited", and you can edit your own messages from the menu. History and search show the new text.
- **Delete for everyone:** delete your own messages for everyone after confirming; deleted messages show as "Message deleted", and their text and attachments are removed from the archive, search and media view.
- Only HA administrators can react, edit and delete.
- Under the hood: one shared message format for all messengers plus per-messenger capability flags. The card only offers what the messenger actually supports.

---

## [2.67.0] - 2026-12-12

### 🔴 Missed things stand out
- A contact's chat, voice and video buttons pulse subtly while unread messages or missed calls are pending; a badge shows how many.
- Calling the contact (or an answered call) clears the marker.
- The video button is no longer highlighted in colour: all three buttons look equally calm.
- With "reduce motion" enabled in the system, a steady red ring replaces the pulse.

---

## [2.66.0] - 2026-12-12

### ⌚ Control the Xplora watch and more in the chat
- Watch actions in the Xplora chat: locate, refresh, fetch notifications. Rebooting and switching off the watch is admin-only.
- Messages can be deleted; emoticons and short videos show in the chat, media has a download button.
- The overview shows safe zone, distance, XCoins and the last call.
- School times and reminders: delete entries, switch all on or off, weekday presets.
- Automations can react to the Xplora watch powering on and to calls.
- The movement map shows the day's track even when Xplora's "location history" sensor is disabled (its default).

---

## [2.65.13] - 2026-12-12

- Keep unsent direct-chat drafts, focus and text selection when the browser reconnects to Home Assistant.

---

## [2.65.12] - 2026-12-12

- Add school schedules for the selected Xplora watch with start time, end time and weekdays, including when its list is empty.

---

## [2.65.11] - 2026-12-12

- Restores the Add reminder button for the selected Xplora watch, including an empty list. Includes the existing Home Assistant direct chat history and consent-based encryption options.

---

## [2.65.9-beta.10] - 2026-12-12

- Add reminders for the selected Xplora watch directly from the Reminders tab, including when its list is empty.

---

## [2.65.9-beta.9] - 2026-12-12

- Xplora chat scrolls to the latest message on open, refresh and new messages. The green reachability dot is larger.
- Added a Reminders tab for existing Xplora alarms and editing for saved school times.

---

## [2.65.9-beta.8] - 2026-12-12

- Show battery percentage, reachability and elapsed time since the last update next to the Xplora watch selector.

---

## [2.65.9-beta.7] - 2026-12-12

- Make Xplora statistics cards more compact on narrow screens while keeping their details accessible.

---

## [2.65.9-beta.6] - 2026-12-12

- Add a School times tab to view and toggle the selected Xplora watch's saved schedules.
- Choose the device phone app or a configured ChatAssistant telephone line when calling the watch's SIM.

---

## [2.65.9-beta.5] - 2026-12-12

- Give personal Xplora quick messages their own row with visible add and edit controls. Keep the saved Xplora phrases and defaults under Suggestions.
- Redesign the message composer with attachment, microphone and send controls, and add an administrator link to the Xplora integration.

---

## [2.65.9-beta.4] - 2026-12-12

- Add a Map tab for the selected Xplora watch with day selection, a recorded track and a pulsing marker for the last reported position.

---

## [2.65.9-beta.3] - 2026-12-12

- Add Chat and Statistics tabs under the Xplora watch selector.
- Highlight battery, charging, connectivity and activity, and show every enabled entity the signed-in user can read for that watch.

---

## [2.65.9-beta.2] - 2026-12-12

- Show photos and play voice messages directly in the Xplora history.
- Keep the microphone control visible and offer an audio file when recording is unavailable.

---

## [2.65.9-beta.1] - 2026-12-12

### Xplora chat
- Send images and voice recordings and use saved or personal quick messages.
- Display the watch model and offer Xplora automation starters.

---

## [2.65.8] - 2026-12-11

### Matrix chat pictures
- The chat list and header show the Matrix room picture or the other person's profile picture for a direct chat.
- ChatAssistant loads images through the authenticated media endpoint and keeps the initials when an image is unavailable.

---

## [2.65.7] - 2026-12-11

### Open an Xplora chat directly
- Opening the Xplora tab as an administrator goes straight to the conversation when exactly one watch has an active message sensor.
- A saved selection still takes priority. Multiple watches remain selectable, and disabled sensors still need explicit activation.

---

## [2.65.6] - 2026-12-11

### Xplora chat sharing
- Administrators can share individual Xplora chats with selected Home Assistant users in the integration options.
- Shared users see only their assigned conversations in Chat Assistant. Home Assistant read and control permissions also apply to chat actions.
- Administrators can revoke a grant by removing the user from the watch's selection.

---

## [2.65.5] - 2026-12-11

### Xplora Watch chat
- Automatically offers watches connected through the optional HA Xplora Watch integration.
- The Xplora tab for Home Assistant administrators loads text history and sends replies through the selected Xplora account.
- Adding a watch can enable its default-disabled message sensor. Separate accounts keep separate conversations.

---

## [2.65.4] - 2026-12-11

### 🌐 Translations completed
- Remaining German texts in the backend and the card now have an English version.
- Quick replies and quotes show up in the recipient's language and with the correct sender instead of "You".
- English Echo announcement help and transcript status fixed.

---

## [2.65.3] - 2026-12-11

### 🧹 Quieter log
- Harmless, frequent messages of the integration no longer show up as warnings in the log.
- AI provider errors are logged filtered – without conversation text and without internal details in the reply to the card.

---

## [2.65.2] - 2026-12-11

### 🐛 More reliable camera tabs
- Live view, connections and timers are cleaned up properly on tab change, leaving the view and auto stop – no more duplicate streams.
- Stricter permission checks for the camera list, camera wake-up and door opening.
- Options step "Cameras": editing and removing fixed.
- Tab bar works better with keyboard and screen readers.

---

## [2.65.1] - 2026-12-10

### 🐛 Camera tabs: live view after fullscreen
- After leaving fullscreen (iPhone) the live view keeps playing; if that is blocked, a clear "Paused – tap to resume" is shown.
- One status indicator only (Connecting… / Live / Paused / Still image) – "Live" only while the picture is really playing. Also in the doorbell overlay.
- No more overlapping labels or duplicate icons on the picture.
- Ring events from earlier days show the date.

---

## [2.65.0] - 2026-12-09

### 📹 Camera tabs with live view
- Every doorbell and camera gets its own tab with a camera icon. Opening it shows the last picture at once, then the live view just like the doorbell overlay.
- New options step **"Cameras"**: add more cameras (optional go2rtc stream and name) – the tab appears right away.
- Doorbells: **open door** and the latest ring events right in the tab; fullscreen and sound on/off for all cameras.
- Battery protection: live view stops after 2 minutes ("Keep watching") and immediately on tab change; the camera is woken at most every 30 s.
- Camera tabs can be hidden per device in the card settings.

---

## [2.64.1] - 2026-12-09

### 🔔 Traceable rings
* Every ring is now listed in the logbook: on how many open ChatAssistant pages the doorbell appeared and which phones the push went to. Each phone gets its own entry saying whether Home Assistant accepted the push, whether it failed (with the reason) or whether the notify service is missing. That way you can tell afterwards why a ring showed up nowhere, for example because no page was open.
* New action `chatassistant.test_doorbell` (administrators only): rings once without the real button, shows the doorbell on all open pages and sends the push with "(Test)" in the title. The response lists the pages reached and the push result. Automations on the ring do not trigger; the Eufy camera is still woken up as for a real ring.
* Note for your own automations: the event `chatassistant_doorbell_event` now also arrives with `action: push` and `action: test_ring`. To react only to real rings, filter on `action: ring` (the prepared ChatAssistant automation already does).

---

## [2.64.0] - 2026-12-08

### 🗓️ Weekly review of call transcripts
* New and off by default: once a week (day and time selectable) an AI agent of your choice summarizes the saved call transcripts of the last seven days and lists what is still open. Open points are matched against Brainstorm so you see what is already there.
* Turn it on under *Integration → Options → Weekly review*. Pick your own agent without device control, because transcript text comes from the people you talk to.
* Run it right away with the action `chatassistant.weekly_review` (administrators only); the result comes back as the response and is stored.
* Long weeks are analysed in parts and then merged, so things completed later do not stay open. Daylight saving time does not shift the window. Transcript contents never go to the log. (Contributed by Codex, #14)

---

## [2.63.7] - 2026-12-08

### 🎨 Chat readable in light themes
* In light themes the chat partner's name and incoming messages were hard to read (dark text on a dark background). The chat window now brings its own light text. The new screenshot test found it.

### 🧪 Tests
* New UI tests with screenshot comparison (`tests/ui`): start, settings, ring card and chat, light and dark, desktop and phone – 16 tests, 28 comparisons (contributed by Codex, #13).

---

## [2.63.6] - 2026-12-08

### 🔒 Friends' addresses stay private
* A friend's Home Assistant address (e.g. the Nabu Casa URL) no longer appears in names, friend lists, diagnostics or log messages, including certificate and connection errors and alternative spellings (Punycode, IPv6). Stored friend names that contained an address are cleaned up on start (contributed by Codex, #12).
* Limit: if you enable WebSocket debug logging in Home Assistant itself, it still logs all input.

### 📚 Docs
* New overview `docs/MESSENGER_FEATURES.md`: which features WhatsApp, Telegram, Signal and the gateways really offer, with sources (contributed by Codex, #11).

---

## [2.63.5] - 2026-12-08

### 🔒 Profile pictures only for those allowed to see them
* A caller's profile picture only appears in the ring card if the called account may see that person in Home Assistant. The station list and the attributes of station and doorbell sensors no longer contain picture paths (contributed by Codex, #9).
* Errors while preparing the doorbell stream are redacted in the log in case a provider includes a signed stream address (#9).

### 🧪 Tests
* The read-aloud tests now pass reliably (20 of 20 runs green, contributed by Codex, #10).

---

## [2.63.4] - 2026-12-08

### 🔔 Ringing and calls: findings from the first Codex review
* Short ring windows (e.g. 12 s): the HA camera now joins in time (after 60 % of the window, at least 6 s, at most 15 s) instead of after the window has closed.
* Conference invites on pages without a card close again when they expire or another device answers, and new invites arrive afterwards.
* Full-screen ringing: if you tabbed to "Decline", you stay there even when a station's status changes meanwhile. Enter no longer accepts with camera by accident.
* Profile pictures in the ring card are only loaded from your own HA instance, never from other addresses.
* The ring card now follows the light and dark theme; "Minimise", quick replies and settings tabs are at least 44 px tall.

---

## [2.63.3] - 2026-12-08

### 🔔 Doorbell live view no longer gives up
* Slow go2rtc cameras (e.g. Eufy, 6–10 s) now get time: the live view is no longer dropped after 8 seconds.
* After 15 seconds the HA camera connects as well. Whichever shows a picture first is shown; the other connection is closed.
* Even after the "still image stays on" note, a late picture still switches to live.

---

## [2.63.2] - 2026-12-07

* Document the preliminary messenger feature research, gateway limitations and remaining verification; correct backlog claims about forwarding, reactions and polls.

---

## [2.63.1] - 2026-12-07

* Telephone, Signal and WAHA have their own icons and logos in Home Assistant's app store.

---

## [2.63.0] - 2026-12-07

### 📞 Calls on every HA page (G3)
* **Ring card:** with "Doorbell on all HA pages" on, a call shows on every Home Assistant page as a small card top right, and the page stays usable. It shows who is calling and how (video call, voice call, landline with number, room), with large buttons for video, answer and decline plus three quick replies.
* **Profile picture:** the avatar is the picture of the caller's HA person, otherwise the initials. Can be turned off per device under Settings → Calls & sound → "Profile picture on calls".
* **Full screen or card:** selectable per device under "Calls on other pages", e.g. full screen for a wall tablet.
* **Minimise:** Esc or "−" turns the card into the small window without declining the call.
* Initials leave out the user in brackets ("Kitchen (Jan)" → KI).

### ⚙️ Settings in tabs
* Settings are now split into the tabs **Device**, **Calls & sound**, **Friends & remote** and **Privacy**. The last tab is remembered per device; arrow keys switch tabs.
* New for admins: the **Integration settings** button leads straight to the options for all devices.

---

## [2.62.2] - 2026-12-07

### 🐛 Fix
* **Conference invitation on all HA pages:** with "Doorbell on all HA pages" turned on, an invitation to the house conference rang on pages without a ChatAssistant card, but the dialog to join stayed invisible. The same was true for notices such as "Quick reply sent". Both now show on every page.

---

## [2.62.1] - 2026-12-07

### 🐛 Fixes from the log review (D4)
* **Eufy doorbell:** if the live stream was already running because one of your own automations started it, every ring left a "Task exception was never retrieved" error in the log. The ring itself kept working; now the log stays clean too.
* **House conference with stations without camera:** the card showed "No picture received from this station" and wrote a warning to the log although the other side sends no picture at all (e.g. a PC without camera). That message is gone.

---

## [2.62.0] - 2026-12-07

### 🧪 Release candidate
* This version is the release candidate for market readiness. It now runs for a week in a real Home Assistant; if no bugs show up, it becomes the stable version without further changes.
* Until then it shows up as a beta (pre-release) in the Marketplace. No new features this week, only bug fixes.

---

## [2.61.19] - 2026-12-07

### 🗺️ Plan for the January rebuild
* New document `docs/PLAN_A0_modulzuschnitt.md` (German): how the large card file and the backend will be split into small parts from January, in which order, and how every step is checked. Nothing changes for users.

---

## [2.61.18] - 2026-12-07

### 🔔 Fewer update notices
* Small in-between versions now come out as betas (pre-releases). The Marketplace offers them only if you turned on **Show beta versions** for ChatAssistant. Everyone else gets bundled stable versions instead of a notice almost every day.
* An update always installs the newest version, so you never need to install versions one by one.

---

## [2.61.17] - 2026-12-07

### 🖼️ New pictures
* All pictures in the README and wiki are new and show sample data only. They come in German and English, plus two new ones: the phone view and the call list in the light theme.

### 🐞 Fixed
* Some card texts used the browser's language instead of Home Assistant's, for example Week/Month/Year in the statistics, ringtone names, the "Do not disturb" durations and the automation starters. They now follow the language in your HA profile, also when you change it.

---

## [2.61.16] - 2026-12-07

### 📖 Wiki up to date
* **Settings** now lists all 16 option areas in menu order, with the same texts as in Home Assistant. Card, doorbell, AI assistant, read aloud and privacy were missing before.
* New page **Doorbell**: overlay on every page, push to phones with "Open door", snapshot bridges.
* **Messengers:** read aloud (also on Echo), read state without read receipts, long press with copy and remember.
* **Transcripts & AI:** new defaults (captions only through Home Assistant, summaries off by default), transcript → Brainstorm, test transcription.
* **Card:** language, keyboard and contrast, call list in steps, own page `/chatassistant-app`. **Intercom:** switching between Wi-Fi and mobile data. **Landline:** CardDAV phone book.
* **Services:** `set_presence`, `read_unread` and the event `chatassistant_incoming_message` are documented. **Privacy:** table "What leaves your home?".
* Outdated menu names (e.g. "Calls, Remote Access & Notifications") are replaced everywhere.

### 🐛 Texts
* Telegram, WhatsApp and Signal setup still mentioned a "Chats" tab. Every messenger has had its own tab since v2.13.3; the texts now say so.

---

## [2.61.15] - 2026-12-07

### 📖 README reorganised
* The README now starts with what newcomers want to know: **What is ChatAssistant?**, **Who is it for?**, **Three reasons** (everything in one card, local not cloud, set up in minutes), **Screenshots**, **Installation** and **What leaves your home?**. The detailed feature description and the reference follow afterwards.
* All pictures are collected in one gallery; version numbers are gone from the feature texts.
* Two table-of-contents links led nowhere and work again. German and English have the same structure.

---

## [2.61.14] - 2026-12-07

### ♿ Accessibility
* **Open chats with the keyboard:** A chat in the list could not be opened with Enter. It now can, with Space too. This applies to all rows and tiles that act as buttons (search hits, archive, quotes, phone suggestions).
* **Visible keyboard focus** on these rows; in the chat list the whole row lights up.
* **Contrast to WCAG AA, light and dark:** The accent colour as text (active tab, links, "Add friend") and filled buttons are stronger; secondary text (times, subtitles, hints) is slightly darker or lighter. The call list's status labels ("Answered", "Missed" …) are easy to read. Colours still follow your theme.
* **Avatar colours** are equally dark for every name, so the white initials stay readable. Yellow-green avatars were hard to read before.
* Chat rows no longer contain nested buttons, so screen readers read them cleanly.
* Checked with axe-core in every tab, the messenger, an open chat and the gallery, light and dark: no findings left. Only the header of the own sidebar page remains; it deliberately uses Home Assistant's header colours.

---

## [2.61.13] - 2026-12-07

### ⚡ Faster chat list
* A new message no longer rebuilds every entry of the chat list. Only the affected chat is renewed and moved to the top. With 80 chats the time per message on a slow phone drops from about 180 ms to about 45 ms.
* Times in the list are cached and only recalculated when the day changes.

---

## [2.61.12] - 2026-12-07

### ⚡ Faster card on phones and tablets
* **Call list:** It shows the last 50 calls first; older ones come with "Show older calls". With 2,000 entries the tab opens in under 2 s on a slow phone instead of almost 10 s.
* **Less redrawing:** When another station goes online or a call ends, the card only redraws if something in the view changes. On the call list this used to cost several seconds every time. Data that arrives together on opening is drawn once.
* Dates are formatted faster.
* **Chats:** New messages are appended at the bottom instead of rebuilding the whole conversation. A voice message or video now keeps playing when a new message or a read receipt arrives; before, playback stopped.
* Remaining German words in the English card translated ("um" in the call list, "Du:" in the chat list, archive details, the "Text" button).

---

## [2.61.11] - 2026-12-07

### 🌍 What leaves your home?
* **New installs send nothing out by default**, except STUN for calls over the internet: the AI summary is off and subtitles only use Home Assistant's speech-to-text.
* **Existing installs stay as they are.** If you never changed these settings, the AI summary stays on and subtitles stay on “Automatic”. Both can be changed in the options.
* **“Home Assistant only” now really means only Home Assistant:** if speech-to-text was missing or failed during a call, the card used to switch silently to the browser's speech recognition. Chrome and Edge send the microphone audio to Google or Microsoft for that. This now only happens with “Automatic” or “Browser”.
* Every setting that sends data out now says in one sentence **🌍 Leaves your home** what goes where: AI assistant, speech-to-text, subtitles, push, Echo announcements, read aloud, STUN, read receipts, room code and visitor photos.
* README: new section “What leaves your home?” listing every feature and its default.

---

## [2.61.10] - 2026-12-07

### 🧭 Clearer setup
* **Remote connection tidied up:** the options step showed 28 fields in a row. Only the partner details are on top now; own addresses, room code, Cloudflare, TURN server and the older call alerts via notify services sit in collapsible sections with a short explanation. Saved settings stay as they are.
* The step is now called “Remote connection & room code (advanced)” and moved further down the menu. It points to the easy way: invite friends from the card.
* Menu in a sensible order: card, push, announcements, read aloud, doorbell, transcription, AI, statistics, messengers, landline, remote connection, privacy.
* Plain wording instead of jargon such as “Multi-Provider Federation” and “ICE/STUN”; consistent informal German. The first setup step explains what ChatAssistant does and what comes next.

---

## [2.61.9] - 2026-12-07

### 🌍 Card in English
* The card now follows the language of your Home Assistant profile: German stays German, every other language gets English. Until now the card was always German.
* About 1,200 texts are translated: tabs, buttons, dialogs, hints, error messages, messengers, phone, friends, transcripts and statistics.
* Dates, times, weekdays and call durations follow the language as well.
* Nothing changes for German.

---

## [2.61.8] - 2026-12-07

### 🌍 Error messages in your language
* Messages from the AI assistant, Brainstorm, Echo read-aloud and to-do lists now appear in the card in your Home Assistant's language. Some of them used to arrive in English even on a German system.
* The remaining backend error messages that were hard-coded in German are now translated (German and English), also for automations and action calls.

---

## [2.61.7] - 2026-12-06

### ⚙️ AI assistant has its own menu entry
* The AI assistant settings now live under **Options → 🤖 AI assistant** instead of hidden under "Calls, remote access & notifications".
* You pick the assistant from the list of installed assistants instead of typing its ID. The summary instruction has a multi-line field, and each setting is explained briefly, including what leaves your home when the assistant runs in the cloud.
* Existing settings are kept.

---

## [2.61.6] - 2026-12-06

### 🤖 AI assistant in the protocol dialog
* The dialog now preselects the AI assistant set in the ChatAssistant options and marks it "(Standard)". Before, simply the first in the list was used. A choice you made yourself is kept.
* When an assistant fails, the message now names it, gives the reason (e.g. "404") and says what to do. A removed assistant is reported as "no longer installed". Texts in German and English.

---

## [2.61.5] - 2026-12-06

### 🎨 Reply and read aloud side by side
* The reply and read-aloud buttons next to a messenger message were stacked and slipped below short bubbles. They now sit side by side, centred next to the message, and light up on hover.

---

## [2.61.4] - 2026-12-06

### 🔒 Remote link behind CGNAT checked
* In asymmetric mode (the side without a public address fetches the signals), fetched signals skipped the input checks. They now get the same limits as the remote endpoint: names and text trimmed, unknown provider and invalid address dropped, foreign image formats rejected.

---

## [2.61.3] - 2026-12-06

### 🐛 Round rename button
* The check button for renaming the device was an oval because the generic button rule added a minimum height and padding. It is round now and the name field has the same height.

---

## [2.61.2] - 2026-12-06

### 🐛 Device menu during calls
* The "microphone, camera, speaker" menu was hidden behind the second button row when "More" was open. It now always opens above and in front of the top button row.

---

## [2.61.1] - 2026-12-06

### 💡 Brainstorm in the AI choice
* "To Brainstorm" is now an option in the protocol dialog's choice list (next to Summary, Custom question …) instead of a separate button; "Analyse" opens the suggestions.
* The AI assistant only sets a category when it is sure. Unsure entries are set to **Inbox** with a highlighted selector ("category unsure – please check"); left as is, they go to the Inbox.

---

## [2.61.0] - 2026-12-06

### 💡 Protocol → Brainstorm
* The protocol dialog has a new **To Brainstorm** button next to "Analyse" (shown when Brainstorm and an AI assistant are installed).
* The AI assistant finds **tasks, shopping items, appointments and ideas** in the conversation and suggests one of your **existing Brainstorm categories** for each, plus due date, person and priority when the conversation mentions them.
* Suggestions are grouped by list with checkboxes: tick or untick whole lists, edit text and category per entry. **"n to Brainstorm"** creates all ticked entries in one go, with source "Protokoll: …" and the sentence from the conversation as description.
* Entries already open in Brainstorm are greyed out ("already open in …") and not ticked.
* The protocol list shows 💡 with the number of entries taken over from the conversation.

### 📝 Keep with category
* "Keep → Brainstorm note" in the message menu now asks for the category. **✨ Automatic** lets the AI assistant pick one; your last choice comes first.

---

## [2.60.0] - 2026-12-06

### 🧪 Test transcription
* New under **Settings → This device → Test transcription**: speak or type without calling anyone.
* Up to **three people** with their own names; tapping the icon sets who is speaking. This simulates a conversation.
* **Save as protocol** stores it under "Protocols" (title "Test conversation: …") and opens it right away so the AI evaluation can be tried. If saving protocols is turned off, the dialog says so.

### 🏠 Home
* "Last protocol" now sits at the very bottom, below stations and friends.

---

## [2.59.0] - 2026-12-06

### 📶 Calls survive switching between Wi-Fi and mobile data
* When the connection breaks because the phone leaves or rejoins the Wi-Fi, the card negotiates a new path over the new network (ICE restart) instead of hanging up. This covers one-to-one calls, the house conference, friends as guests and room calls.
* Meanwhile "Reconnecting …" is shown. The call only ends after 30 seconds without success (before: at once or after 8 seconds).
* In-house calls still start without STUN/TURN; when reconnecting the card adds the configured servers so the phone gets through from mobile data (not in privacy mode "local only").
* Home Assistant now keeps a running call open for 30 instead of 5 seconds while the phone reconnects, and delivers signals that arrived in between afterwards.
* Friends and remote homes need v2.59.0 as well for reconnecting; with older versions the call still ends after 30 seconds.

---

## [2.58.5] - 2026-12-06

### 📱 House conference and broadcast with icons on phones
* On narrow screens (iPhone) the **House conference** and **Broadcast** tiles had no icons. They now sit small above the title, which is no longer cut off.

---

## [2.58.4] - 2026-12-06

### ☎️ Landline: clearer events
* The `chatassistant_phone_event` events `fritz_unreachable` and `fritz_recovered` only name the line (`line`) when more than one landline is set up. With one line they look as they did before multiple lines, so existing automations matching the exact event data work again.

### 📋 Backlog
* Planned Alexa/Echo voice integration (custom skill, routines, technical limits) described in the backlog.

---

## [2.58.3] - 2026-12-06

### 🔊 Reading aloud no longer stops at once
* Reading aloud often only worked the first time; afterwards the reader bar flashed and vanished without any sound. Cause: the silent unlock clip the iPhone needs before playback was taken as "message finished" when it ended, before the speech had arrived.

---

## [2.58.2] - 2026-12-06

### 📋 Long press: menu with read aloud and copy
* Long pressing a message now opens a small menu with **🔊 Read aloud** and **📋 Copy**. Copy takes the whole message (the transcript for voice messages), also for your own messages.
* Messages can be copied on phones again, which 2.58.1 prevented. Reading directly still works through the large 🔊 next to the message.

---

## [2.58.1] - 2026-12-06

### 👆 Read aloud is easier to hit
* **Long press a received message** (half a second) to read it aloud. The message is highlighted briefly; releasing starts reading. Short taps and swipes work as before.
* On phones and tablets the 🔊 next to a message is now finger-sized (44 px) and easier to see.
* Note: on touch devices text in received messages can no longer be selected by long press.

---

## [2.58.0] - 2026-12-06

### 🔊 Read aloud on Echos and speakers
* New settings step **"🔊 Read aloud"**: voice (empty = Home Assistant Cloud / Nabu Casa, choose Piper for a local voice), from how many characters a message counts as long, name the sender in groups, skip muted chats, and which Echos and speakers are offered for reading.
* With speakers chosen, the "Read unread" button asks for the output: **This device** or an Echo/speaker. The choice is remembered per device. Echos speak through Alexa Media Player (Alexa voice), other speakers with the chosen voice.
* New service **`chatassistant.read_unread`** for automations, e.g. "read unread messages in the kitchen when I get home". Optionally only some messengers, include muted chats, at most N chats; afterwards they count as read (only locally without read receipts). Admins only.
* Echos and speakers follow the quiet time from "Announcements"; the service can override it with `ignore_quiet`.

---

## [2.57.0] - 2026-12-06

### 🔊 Messengers: read aloud
* New **"Read unread aloud"** button at the top of every messenger tab: ChatAssistant reads all unread chats one after another ("Burak, three new messages: …"). Muted chats are skipped. Every chat with unread messages also gets its own 🔊 in the chat list.
* Long messages are only started in the round-up ("… long message, listen separately"). Every received message has a 🔊 that reads it completely, long texts in parts. Voice messages are read from their transcript; photos, documents and links are named briefly.
* A bar shows what is being read, with pause, next chat and stop. A chat that has been read out counts as read. Without read receipts nothing reaches the sender.
* The voice is Home Assistant's own text-to-speech: Home Assistant Cloud (Nabu Casa) first, otherwise the first TTS service set up. It plays on your device and nothing is stored.

---

## [2.56.1] - 2026-12-06

### 💬 Messengers: read chats stay read, chats open at the end
* With read receipts off (privacy), every reload brought back the same unread counts, because nothing reached Telegram and the others. ChatAssistant now remembers what you read and counts only new messages. Reading on the phone resets the count as before. Senders still get no read receipt.
* Opening a messenger tab always shows the newest message. Before, a re-render left the chat at the top and loaded older messages; pictures loading late also pushed the end out of view.

---

## [2.56.0] - 2026-12-06

### 📲 Doorbell: push to phones
* Every doorbell profile can now notify phones with the Companion app. The push arrives even when the app is closed or no Home Assistant page is open, which is exactly when the overlay cannot appear.
* It shows the event picture, the live camera on a long press, and is time-sensitive on iPhone so it gets through Focus modes. "View" opens Home Assistant, where the overlay is still running.
* An optional "Open door" button needs a door opener script, asks to unlock the phone first and only works while it rings (at most 3 minutes). Off by default.
* Set it under ChatAssistant → Configure → Doorbell → profile: "Push to phones".

---

## [2.55.2] - 2026-12-06

### 🧭 Your own "chatassistant" dashboard stays in the sidebar
* Since v2.54.0 a dashboard you created at `/chatassistant` disappeared from the sidebar after a restart. The new own page used the same address and cleared it on start. It now lives at `/chatassistant-app` and only removes what it registered itself. Such a dashboard is offered again under "Show the card".
* If you were affected, the dashboard returns with the next restart, or right away by saving it once under Settings → Dashboards.

---

## [2.55.1] - 2026-12-06

### 🔔 Doorbell overlay: fixes
* The still image in the overlay stays current on pages without a ChatAssistant card. Before, it used outdated Home Assistant data whose camera keys expire after a few minutes.
* After opening ChatAssistant once, the overlay shows again after switching pages even without the new switch, as before. v2.55.0 had turned this off by mistake.

---

## [2.55.0] - 2026-12-06

### 🔔 Doorbell Overlay Across All Home Assistant Pages
* **Per-device opt-in:** Existing ChatAssistant stations can enable **Doorbell on all HA pages** in their device settings. After that, direct page loads and SPA navigation keep the doorbell runtime active outside the ChatAssistant dashboard.
* **One runtime, one station:** The global bootstrap reuses the existing dock, station subscription and camera player. Opening a ChatAssistant card later does not register a second station or create a duplicate overlay.
* **Direct camera fallback:** If an optional go2rtc stream returns an error, the player automatically retries the direct Home Assistant `camera.*` after a short poster-first wait.
* **Limits remain explicit:** A closed Companion App cannot show a live overlay; a native mobile push automation is still the correct delivery path. The doorbell target-station list and confirmed `script.*` unlock flow are unchanged.

---

## [2.54.1] - 2026-12-06

### 🐳 Apps without an app store, too
* New folder `docker/` with a ready `docker-compose.yml` for phone, Signal and WhatsApp (WAHA). The apps can run on a NAS, mini PC or server, for Home Assistant Container/Core without an app store or to take load off the HA machine. The integration connects by address and port as before.
* The wiki (installation & setup) explains the Docker way step by step and describes the card question at setup from v2.54.0.
* Reminder: the apps no longer need to be copied by hand. Since v2.41.0, adding the app repository `https://github.com/nukleuz80/ha_chatassistant` is enough, and updates arrive automatically.

---

## [2.54.0] - 2026-12-06

### 🧩 Show the card right at setup
* At the end of the installation ChatAssistant asks where the card should appear:
  * **an own "ChatAssistant" page in the sidebar**, with the card over the full width
  * **the top of a view of a dashboard**, dashboard and view selectable (as its own section in section views)
  * **nowhere**
* The same is available later under **Options → 🧩 Show the card**, where the sidebar page can also be removed again.
* If a view already contains the card, it is not added twice; panel views that already show a card stay unchanged.
* Only dashboards edited in the UI are offered; YAML dashboards, strategy dashboards and the automatic overview stay untouched.

---

## [2.53.0] - 2026-12-06

### 🏠 Message menu, stage 3: Home Assistant helps
* **Read aloud on Echo:** an Echo reads the message ("Nachricht von …"); all Echos from Alexa Media Player are offered, the last one first.
* **Keep:** turn the message into a Brainstorm note or an item on a Home Assistant to-do list. Long texts go into the description in full, together with the chat they came from.
* **AI assistant:** suggest a reply (with "insert into input"), translate or summarise, through the AI agent from the ChatAssistant options.
* The actions only appear when there is something to use: an Echo, a to-do list or Brainstorm, an AI agent. They apply to text messages only.
* **Privacy:** chats stay end-to-end encrypted. Only the one message you pick an action for goes to Home Assistant, and for the AI assistant also to its provider.

---

## [2.52.0] - 2026-12-06

### ✏️ Message menu, stage 2
* **Edit:** your own text messages can be changed for 15 minutes; "Edit message" shows above the input (✕ cancels), afterwards both sides see "edited".
* **Delete for everyone:** take back your own messages for up to 24 hours; both sides then see "Message deleted".
* **Pin:** one message per chat stays visible in a bar at the top; a tap jumps to it, "Unpin" removes it.
* **Safe:** only the author of a message can change or delete it; the other side's card checks that itself.
* **Backwards compatible:** the three actions only work when both run at least 2.52, otherwise a hint appears. Older versions get none of it and show no empty messages, in the conference chat too.

---

## [2.51.1] - 2026-12-06

### 📱 Slimmer chat header
* The chat without a call has a single top row like WhatsApp: ← to close, the name and "end-to-end encrypted" next to it. The empty area above the chat is gone, leaving more room for messages.

---

## [2.51.0] - 2026-12-06

### 💬 A menu for every message
* **Opens like WhatsApp:** long press a message, right click on a PC, or tap the small arrow next to the bubble. Reactions on top, actions below.
* **Reply:** the message shows as a quote above the input (✕ cancels) and then above the answer; tapping the quote jumps to the original.
* **Copy:** text to the clipboard, also where the browser blocks the modern clipboard.
* **Forward:** pick a contact; the message goes to them freshly encrypted and marked "Forwarded". Photos, videos and voice messages are forwarded too.
* **Save:** download photos, videos and voice messages to the device.
* **Info:** time, sender, typed or spoken, encryption, status and reactions.
* **Delete for me:** removes the message on this device only, after confirmation.
* Partners on an older version see replies as a normal message without the quote.

---

## [2.50.3] - 2026-12-06

### 💬 Input row like WhatsApp
* **Tidied up:** **+** on the left, a wide rounded input with an emoji button in the middle, the camera next to it and a large round button on the right.
* **One button for voice and send:** With an empty field the green button records a voice message; as soon as there is text it turns into the send arrow.
* **"+" menu:** photo, video or audio from the library and dictation (speech to text); during a call also a live camera photo. While dictating, a red microphone in the field stops it.

---

## [2.50.2] - 2026-12-06

### 🐛 Fixed
* **Mini window outside the card:** The floating window an open chat or call shows on other pages ignored every button: ✕ did not close the chat, hang up, mute and expand did nothing. A bug since 2.36.0 aborted building the window before the buttons were wired.

---

## [2.50.1] - 2026-12-05

### 📱 Tidied up for phones
* **Tabs in one row:** On narrow screens all tabs including settings sit side by side instead of wrapping into a second row.
* **One button per contact:** Stations, friends and room partners show a single ⋮ button on phones. A tap unfolds ring, chat, call and video below, ✕ folds them again. Names get the full width.

---

## [2.50.0] - 2026-12-05

### 💬 Chat like a Messenger
* **Emoji reactions:** Every chat bubble has a smiley button that opens a bar with 👍 ❤️ 😂 😮 😢 🙏; the reaction appears below the message. Tap again to remove it; several people are counted.
* **Emoji picker while typing:** The smiley button next to the input inserts emojis at the cursor.
* **Typed or spoken:** A small icon next to the time shows whether a message was typed (⌨) or dictated (🎤). Live camera pictures carry a camera icon.
* **Dictation:** The new microphone button in the input turns speech into text, via the Home Assistant speech-to-text engine or the browser's speech recognition. The text can still be edited before sending.
* **Live status:** "Anna is typing …" or "Anna is speaking …" appears above the input while the other side types, dictates or records a voice message.
* **Live camera pictures:** In a chat without a call, the camera button opens a live preview with shutter and front/back switch. The photo is end-to-end encrypted like all chat content.
* **Encrypted and backwards compatible:** Reactions and live status travel inside the encrypted chat envelope. Partners on a version before 2.50 do not get them, so they never see empty messages; the integration filters the conference chat the same way.

### 🐛 Fixed
* **Version notice (2.49.0):** The "Reload" line and the room partner's version chip did not appear because the values were not shared between the cards on a page.

---

## [2.49.0] - 2026-12-05

### 🏷️ Version Notice between Connection Partners
* **Subtle chip for a different version:** Friends, room partners, stations, conference tiles and the call header show a small grey chip (e.g. "v2.47.3") when they run another ChatAssistant version. Hover or tap explains what it means. Nothing changes when versions match.
* **Amber when the partner lacks something:** If the partner does not know a feature yet (e.g. media in the call chat), the chip turns amber and lists the missing features. Calls still work.
* **Red only when it really fails:** If the connection protocol does not match, the chip turns red, the call buttons are disabled and a one-time notice says who needs to update. A separate protocol number only rises on real breaks.
* **"Reload" when the page is outdated:** If a browser still shows an older card than the installed integration, a quiet line with a "Reload" button appears at the top.
* **Friend sensor:** A friend's online sensor gets the new attributes `version` and `version_status` (`same`, `info`, `warn`, `critical`, `unknown`).
* **Privacy:** Your version is only sent to friends allowed to see you (not in "invisible" mode) and to room partners. Friends on a version before 2.49 show as "older".

---

## [2.48.0] - 2026-12-05

### 🔒 Secure Chat without a Call
* **Third Contact Action:** A chat button now sits next to voice and video for local stations, online friends, and connected room partners.
* **One Shared Chat Everywhere:** Start view, direct chat, 1:1 call, conference drawer, and floating dock share the same contact-aware message state and media controls instead of separate implementations.
* **Browser-Side End-to-End Encryption:** Standalone and 1:1 contact messages, images, video, and voice notes are sealed in the browser with P-256 ECDH plus AES-GCM; private keys never leave the device and Home Assistant only forwards opaque envelopes/ciphertext files.
* **Safe Delivery & Privacy:** Direct messages require encryption, known visible contacts, and live recipient connections; they are not written into call transcripts. Uploaded encrypted chat media keeps the existing 24-hour expiry.

---

## [2.47.0] - 2026-12-05

### 🤖 Native Automation Workspace
* **Administrator Automations Tab:** ChatAssistant now shows related native Home Assistant automations with enabled state, last trigger, edit, toggle, mark and confirmed delete actions.
* **Exact Context Discovery:** Automations are found through the ChatAssistant label/category, HA relationships, and exact service/event/entity references. Fuzzy name matches are intentionally ignored.
* **Safe Quick Starts:** Call, landline, AI summary, transcript, doorbell and verified door-unlock starters create an empty-action native automation and open HA's editor without bypassing trigger semantics.
* **Universal Doorbell Event:** Every accepted doorbell ring now also fires `chatassistant_doorbell_event` with `profile_id`, profile name, adapter, trigger entity and camera entity.

---

## [2.46.0] - 2026-12-05

### 🔔 Universal Multi-Doorbell Profiles
* **Any Home Assistant Camera:** Doorbells are now independent profiles using `camera.*` as the default live source, with optional `image.*` poster and optional go2rtc override.
* **Guided Discovery:** A profile wizard scores cameras, same-device ring entities and event images, prefers `event.*`, and exposes the detected reason instead of silently guessing.
* **Provider Adapters:** Generic HA support and the Eufy P2P wake adapter are separated from the card. Future integrations only need a small matcher/prepare adapter.
* **Safe Multi-Ring Runtime:** Concurrent rings keep their own `profile_id`, queue, station target list and unlock script. The legacy v2.45.0 single doorbell migrates automatically.

---

## [2.45.0] - 2026-12-05

### 🔔 Instant Doorbell Camera Overlay
* **State-driven doorbell event:** One local ring-entity edge is broadcast immediately to every connected ChatAssistant station, with replay for stations reconnecting during the ring.
* **Poster → Live Video:** The event image or camera proxy is visible first; an idle Eufy stream is started in parallel and go2rtc WebRTC/MSE takes over only after actual video frames arrive. A failed live player leaves the poster and a visible status instead of a blank panel.
* **Safe Unlock:** One confirmation calls a configured dashboard-safe `script.*`; the raw relay/switch is never exposed to the card. Running intercom and landline calls continue in parallel.

---

## [2.44.8] - 2026-12-04

### 📝 Opt-In Landline Transcripts
* **FRITZ!Box & sipgate Calls:** Active telephone calls can be transcribed as text with separate local (`Ich`) and remote (`Gegenstelle`) speaker channels, without showing live captions.
* **Consent Guard:** Starting a transcript requires a dedicated confirmation dialog, GDPR-oriented notice text, and a suggested spoken consent request.
* **Private by Default:** No call audio is recorded or stored. Saved text uses the existing transcript retention, protocol tab, AI assistant, permissions, and deletion flow, and is linked to the Asterisk call-log record.

---

## [2.44.7] - 2026-12-04

### 📱 Friend menu on iPhone
* **Dialog focus:** Choice dialogs no longer automatically focus and open the native dropdown on iOS.

---

## [2.44.6] - 2026-12-04

### ☎️ Themed line selection
* **Line menu:** Replaced the system-native dropdown with a touch-friendly, keyboard-accessible menu matching the active theme.

---

## [2.44.5] - 2026-12-04

### 📱 Mobile tab navigation
* **Compact tabs:** Narrow cards show icons instead of labels, with count badges and wrapping when needed.

---

## [2.44.4] - 2026-12-04

### ☎️ Refined phone controls
* **Line selector:** A unified, touch-friendly control with theme-colored options and a visible keyboard focus.
* **Dial field:** Improved sizing and placeholder readability.

---

## [2.44.3] - 2026-12-04

### 📱 Compact Card Header
* **Consistent header actions:** Close, do-not-disturb, and station-name actions now use matching compact icon buttons.
* **Shorter title:** The Lovelace card title is now “ChatAssistant” instead of “ChatAssistant Station”.

---

## [2.44.2] - 2026-12-04

### 🔧 Dual-Line Startup Fixed
* **Reliable provider resolution:** SIP registrar, domain, and proxy values are now assigned directly instead of through a shell here-document/read sequence that exited with code 1.

---

## [2.44.1] - 2026-12-04

### 🔧 Dual-Line Add-on Start Diagnostics
* **Precise startup errors:** The Telefon add-on now reports the failing line and exit code in `addon/telefon/run.sh`, so dual-line configuration errors can be diagnosed without guessing.

---

## [2.44.0] - 2026-12-04

### ☎️ Dual-Line FRITZ!Box + SIP in the Telefon Tab
* **Parallel FRITZ!Box & SIP Line (`addon/telefon` 2026.12.3):** Run a direct SIP provider (`sip2_provider`: `sipgate`, `telekom`, `easybell`, `1und1`, `custom`) simultaneously alongside FRITZ!Box inside the single **Telefon** add-on — no extra tab needed.
* **Line Selector (`Leitung`) & Call Badge:** Whenever 2 lines are active, the **Telefon** tab automatically displays a **Leitung** selector (`FRITZ!Box` / `sipgate` / …), routes outgoing calls via `X-CA-Line`, tracks per-line AMI registration & health, and shows the active line on incoming and outgoing call overlays.

---

## [2.43.0] - 2026-12-04

### 🗄️ Local SQLite Message Archive & WhatsApp Export Import
* **Unlimited Local History (`archive.py`):** Optional privacy-by-default (`OFF` by default) SQLite archive stored locally in `.storage/chatassistant_archive.sqlite3` with configurable retention (`0` = unlimited or TTL days in *Configure → Privacy*, plus immediate *Clear archive* action).
* **Seamless Scrollback & Combined Search:** Scrolling past a live messenger's server limit automatically continues into archived SQLite history, and chat search combines live API results with the local archive.
* **WhatsApp Chat Export Import (`.txt` / `.zip`):** Import exported WhatsApp chats directly in the Messenger tab's Archive panel (`database-search-outline`), read-only with full search and deduplication across DE/EN/US/ISO timestamp formats.

---

## [2.42.0] - 2026-12-04

### 🌍 SIP Telephony Stage 3: sipgate & Custom SIP Trunks + Mobile TURN
* **sipgate, Telekom, easybell, 1&1 & Custom SIP Providers:** `addon/telefon` now supports `sip_provider` presets (`fritzbox`, `sipgate`, `telekom`, `easybell`, `1und1`, `custom`), `sip_auth_user`, `sip_domain`, `outbound_proxy`, UDP/TCP transport, and Opus codec support.
* **Landline Away from Home via TURN/ICE:** `chatassistant/phone/config` now passes configured HA/Nabu Casa/custom `ice_servers` to `CaPhoneClient`, paired with Asterisk WebRTC `ice_support`, `rtp_symmetric`, `force_rport`, and optional `external_ip` / `stun_server`.

---

## [2.41.0] - 2026-12-04

### 📦 Home Assistant Add-on Repository
* **Direct Store Installation via `repository.json`:** Added `repository.json` at the repository root and updated `addon/*/config.yaml` URLs, docs, and one-click My Home Assistant repository links so **Telefon (ChatAssistant)**, **WAHA WhatsApp**, and **Signal** can be installed straight from the Home Assistant App Store without copying folders into `/addons/`.

---

## [2.40.0] - 2026-12-04

### 🌐 FRITZ!Box IP Option & Unreachable Alerting
* **FRITZ!Box Reachability & Auth Alerts:** `PhoneManager` now tracks `Registry` failure causes (`fritz_auth` / `fritz_unreachable`) and SIP `ContactStatus` (`qualify_frequency = 30` in `addon/telefon`), exposing `fritz_reachable` and `fritz_error` on the landline binary sensor, firing `fritz_unreachable`/`fritz_recovered` bus events, and showing actionable IP guidance directly in the Telefon tab.
* **IP Default Over `fritz.box`:** Updated `addon/telefon/config.yaml` default to `192.168.178.1` and documented using the IP address across add-on docs and the wiki.

---

## [2.39.0] - 2026-12-04

### 📇 Contacts Without FRITZ!Box: Direct CardDAV & Browser Contact Picker
* **Direct CardDAV Sync:** Sync phone book contacts directly from iCloud, Nextcloud, Synology, or Google CardDAV endpoints without needing a FRITZ!Box (RFC 6352 `REPORT`/`PROPFIND` discovery and vCard 3.0/4.0 parser), or combine both sources seamlessly.
* **Android Browser Contact Picker:** On supported mobile browsers (`navigator.contacts.select`), the Telefon tab offers a direct contact picker button next to the dialer input.

---

## [2.38.0] - 2026-12-04

### 🎭 Kids Video Face Effects (100% Local MediaPipe Face Landmarker)
* **8 Live Face-Tracking Effects in the Browser:** Reindeer antlers & glowing nose, kitten mask, puppy mask (with mouth-open tongue reaction), retro sunglasses, golden crown, pirate hat & eyepatch, wizard hat, and butterfly mask smoothly follow head position and tilt across 1:1 video calls and house conferences (`⋯` → face effects).
* **100% Local & Cloud-Free:** MediaPipe `vision_bundle.mjs`, WASM runtime, and the `face_landmarker.task` float16 model are bundled locally under `cards/mediapipe/` with zero external CDN requests or cloud telemetry.
* **Seamless Camera Flip & View Persistence:** `WebRTCManager.setVideoFilterTrack()` swaps outgoing video via `replaceTrack()` without renegotiation and stays active across front/rear camera flips and Home Assistant view changes.

---

## [2.37.0] - 2026-12-04

### ☎️ SIP Telephony Stage 2: Call Hold & Transfer to Another Station
* **Hold & Resume Calls:** Active FRITZ!Box landline calls can be placed on hold and resumed directly from the phone call overlay or the floating dock (`<chatassistant-dock>`) via SIP re-INVITE (`session.hold()` / `session.unhold()`), synced via `chatassistant/phone/hold`.
* **Transfer to Any Local Station:** Tapping **Transfer** lists online local stations. Using AMI `Redirect` on the FRITZ!Box trunk channel (`chatassistant/phone/transfer` → `phone_transfer` event), only the selected target station rings and receives the push notification ("Transferred from …") while keeping the external call live.

---

## [2.36.0] - 2026-12-04

### 📞 Persistent Calls Across View & Page Changes
* **Global Call Runtime & Lazy Startup:** Active 1:1 calls, friend/room calls, house conferences, and FRITZ!Box landline SIP calls now stay connected inside a shared runtime (`ChatAssistantRuntime`) in the Home Assistant SPA session instead of dropping on navigation or dashboard editing. The runtime starts lazily only when a real `<chatassistant-card>` (never a card-picker preview) is opened.
* **Floating Dock (`<chatassistant-dock>`) & Expandable Overlay:** Whenever no full `<chatassistant-card>` is visible during a call, a draggable 4-corner-snap PiP dock appears with live video/audio, mute/speaker toggles, browser Picture-in-Picture, **Expand** (full floating conversation modal), **Back to Card** (`originPath`), and **Hang Up**. Audio-only P2P calls, conferences, and SIP landline streams stay active via persistent dock audio elements.
* **Tile Collapse & Seamless Re-Dock:** Tile cards (`layout: tile`) can now be collapsed back to compact tiles even mid-call while keeping the call live in the PiP dock, and returning to any view with a `<chatassistant-card>` re-docks the active stage seamlessly. If a browser reload interrupts a house conference, a 20-second one-tap **Rejoin** banner appears on the card.
* **Backend Reconnect Grace Window (`5s`):** `session_manager.py` and `chatassistant/register` (`resume: true`) hold active call/conference station state across brief WebSocket drops so neither side gets prematurely disconnected.

---

## [2.35.5] - 2026-12-04

### 🔕 Contact & Chat Muting + Conference Volume & Host "Mute All Others"
* **Per-User Mute for Contacts & Messenger Chats:** Contacts, friends, and messenger chats can be muted per user for **8 hours**, **1 week**, or **always** via `chatassistant/mutes/set` (persisted in `.storage/chatassistant.user_mutes`). Muted entries display 🔕 in lists, silence incoming call ringtones for that user's card, and deliver call pushes silently.
* **House Conference Per-Participant Audio Controls:** Each remote participant tile now includes a local-only mute toggle and `0–100%` volume slider (`_bindConfTileAudio`) without tearing down active streams.
* **House Conference Host "Mute All Others":** The active conference host (automatically handed over if the host leaves) sees **Mute all others** (`chatassistant/conference/mute_all`), prompting all other connected stations to mute their microphones (`conference_force_mute`).

---

## [2.35.4] - 2026-12-04

### 🩺 Anonymized Diagnostics Bundle & Tailscale 5-Step Guide
* **Anonymized Diagnostics Export:** New admin WebSocket command `chatassistant/privacy/diagnostics` with a matching download button inside the card's Privacy & Transparency modal. Exports environment, ICE/STUN/TURN, presence, retention, and module health counters with zero cleartext URLs, hostnames, tokens, names, or secrets.
* **Tailscale 5-Step Guide & Setup Cross-Links:** Added a dedicated 5-step Tailscale Serve/Funnel & Node-Sharing setup guide to the English and German wiki pages (*Friends & Remote Connections*, linked directly from *Installation & Setup*).

---

## [2.35.3] - 2026-12-04

### 🔒 Privacy-by-Default, Automatic Retention TTLs & GDPR Data Rights
* **WebRTC Without Google STUN by Default:** `ice_privacy_mode` defaults to `no_google` (omitting `stun.l.google.com` while retaining HA TURN and Cloudflare STUN). Purely local LAN calls pass `iceServers: []`, and `local_or_own_turn` avoids all public external STUN servers.
* **Automatic Retention TTLs & Privacy Options:** New **Privacy & data retention** (`privacy`) options step with configurable retention periods for visitor snapshots (`14` days), call transcripts (`30` days), and call log (`90` days default), background 6-hour pruning, and immediate wipe actions.
* **Privacy-Friendly Defaults:** Automatic snapshots on video call answer (`auto_snapshot_on_call`) and automatic messenger read receipts (`messenger_send_read_receipts`) are disabled by default.
* **Sensor & Notification Protection:** Optional `summary_sensor_privacy` hides caller names, transcripts, and summaries from the Home Assistant sensor; optional `anonymize_notifications` strips names from Echo announcements and mobile push banners.
* **GDPR Art. 15 & Art. 17 in the Card:** New **Privacy & Transparency** modal displaying live active services and retention rules, one-click GDPR JSON data export (`chatassistant/privacy/export_my_data`), local browser storage clear, and per-row deletion of own call log entries (`chatassistant/call_log/delete_own`).

---

## [2.35.2] - 2026-12-04

### 👻 Presence Privacy: Hide Online Status (`invisible`) & Away (`away`)
* **Four Presence Modes:** `online`, `away`, `dnd`, and `invisible` (hide online status), with optional durations (`1h`, `8h`, `morning`, `always`) per local station or hub-wide.
* **Invisible (`invisible`):** External `ping` checks report `offline`/`hidden`, and incoming friend/remote calls and conference invites are strictly refused; outgoing calls remain possible.
* **Minimized `ping` Responses:** `hass.config.location_name` and `remote_provider` are no longer exposed in external ping replies.
* **Per-Friend Visibility:** The **`⋮`** friend menu adds per-friend visibility (`follow_hub`, `hide`, `allow`), and `binary_sensor.…_online` suppresses `last_seen` when hidden while exposing `availability`.
* **HA Entity & Service:** New `select.chatassistant_hub_presence` entity and `chatassistant.set_presence` service for automations.
* **Console Hygiene:** Card browser console logs no longer print station, peer, or room IDs.

---

## [2.35.1] - 2026-12-04

### 🔐 PIN-Protected Friend Invite Codes (`CAF2.…`)
* **Encrypted Invites:** New friend invite codes (`CAF2.…`) are encrypted with a random 6-digit one-time PIN using PBKDF2-HMAC-SHA256 + AES-GCM. Neither the copied invite string nor its QR code contains a readable Nabu Casa, Cloudflare, or Tailscale URL.
* **Backwards Compatibility (`CAF1.`):** Existing friendships and legacy `CAF1.` invite codes continue to work unchanged.
* **Card UI:** The invite dialog displays the one-time PIN separately; redeeming or scanning a `CAF2.` code prompts for the PIN automatically.

---

## [2.35.0] - 2026-12-04

### 🛡️ GDPR Privacy Policy, URL Obfuscation & Log Hygiene
* **GDPR Privacy Policy:** Comprehensive privacy policy added in English ([PRIVACY.md](PRIVACY.md)), German ([PRIVACY_de.md](PRIVACY_de.md)), and the wiki (*Privacy & GDPR*).
* **URL Obfuscation in Logs & Exceptions:** External URLs (Nabu Casa `*.ui.nabu.casa`, Cloudflare Tunnels, Tailscale `*.ts.net` / `100.64.0.0/10`, DuckDNS, custom domains), invite codes, and auth headers are automatically masked with non-reversible short hashes (`[nabu_casa#…]`, `[tailscale#…]`) across all logs and exception texts.
* **Encrypted Storage & No Cleartext URLs in Sensors/Lists:** Saved friend URLs are encrypted at rest inside `.storage/chatassistant.friends` (`enc:v1:…`; existing entries migrate automatically on load). `remote_url` and `url` were removed from `StationInfo.to_dict()`, `Friend.public()`, WebSocket payloads, and Home Assistant sensors; `stations` and `ringing_stations` are excluded from Recorder history.
* **Minimized Signaling & Admin Restriction:** `sender_nabu_url` is no longer attached to friend or routine signals. *"Your addresses"* (`chatassistant/my_addresses`) and `my_nabu_url` are restricted to administrators.
* **Endpoint Hardening:** `/api/chatassistant/remote_signal` enforces per-IP sliding-window rate limiting (HTTP `429`) and uniform error responses without leaking internal configuration state.

---

## [2.34.2] - 2026-12-04

### 🐛 Calls with friends: transcript also when the other side hangs up
* In calls with friends, only the Home Assistant on whose side the call was ended saved the transcript. If your friend hung up, everything written along was lost on your side, and the other way round. Now both sides save it, no matter who hangs up. Your friend needs 2.34.2 as well for it to work on their side.

---

## [2.34.1] - 2026-12-04

### 🐛 Calls with friends: sound and picture get through
* Calls between two homes over the internet connected but carried no sound or picture. This happens when a connection has no public IPv4 address of its own (CGNAT, DS-Lite, common with cable and mobile). ChatAssistant now uses the TURN relays Home Assistant knows about. With Nabu Casa that is the Cloudflare relay, with no extra setup. A TURN server of your own from the options still comes first.
* The card fetches fresh relay credentials every 30 minutes and when you come back to the view, so they do not expire on wall tablets.

---

## [2.34.0] - 2026-12-03

### 🔔 Choice of ringtones and your own tones
* **Settings → Microphone & sound** now offers eight built-in ringtones: Classic, Phone bell, Ding-dong, Marimba, Digital, Harp, Soft and Retro. Press ▶ to preview them.
* Pick one tone for **calls** (stations, friends, conference invitations) and another for the **landline**, so you hear at once which one is ringing. The choice is per device.
* **Upload your own tones:** MP3, M4A, WAV, OGG or FLAC up to 3 MB. The file is stored in Home Assistant and can be chosen on every device. Only the uploader and admins can delete it. If a chosen tone is gone, the classic tone rings.
* The first ring now sounds right away instead of after about two seconds.

---

## [2.33.1] - 2026-12-03

### 🐛 Landline: the card reconnects again
* After a dropped connection (e.g. the iPhone app in the background) the **Telefon** tab stayed at "Verbindet …" and calling out no longer worked. The card kept retrying with an expired login. Now it fetches a fresh one when the app is back in the foreground, when the network returns, and otherwise within a minute.

---

## [2.33.0] - 2026-12-03

### 📒 FRITZ!Box phone book
* **Names instead of numbers:** incoming and outgoing landline calls show the name from the FRITZ!Box phone book: in the card, the push, the Echo announcement ("Anruf von Oma für das Festnetz") and the call log. A name the FRITZ!Box sends itself wins.
* **Search while dialling:** type a name or digits in the **Telefon** tab, matching contacts appear below with a call button. Enter or **Anrufen** takes the first hit. Below the number it says whose it is.
* **Smartphone contacts:** if the FRITZ!Box syncs Google or iCloud contacts, they are included.
* **Setup** in *Configure → ☎️ Landline → Phone book from*: pick the existing **FRITZ!Box Tools** entry (no new credentials needed) or ✏️ with your own address, user and password. The dialog checks access right away.
* The phone book is read every 6 hours and kept. If the FRITZ!Box does not answer the names stay, also after a restart. The sensor `…_landline_connected` shows `phonebook_contacts` and `phonebook_error`.

---

## [2.32.0] - 2026-12-03

### ☎️ Landline through the FRITZ!Box
* New app **Telefon (ChatAssistant)** in `addon/telefon`: a slim Asterisk that registers as **IP phone at the FRITZ!Box**. The cards register at the app through Home Assistant, which works over HTTPS and Nabu Casa too, without open ports.
* **Incoming calls:** every card rings with name and number. *Do not disturb* declines, *quiet mode* rings silently. Plus a push with **Open** and **Decline**, the Echo announcement (the number digit by digit) and an entry in the call log. Missed calls get a push with **Call back**.
* **New tab "Telefon"** with a dial pad, the recent landline calls to call back and an **echo test** that checks microphone and sound without the FRITZ!Box.
* **During the call:** mute, keypad for tone dialling (e.g. phone menus) and hang up.
* **Setup** under *Configure → ☎️ Landline*: address and secret of the app. The dialog checks the connection right away.
* **For automations:** `binary_sensor.chatassistant_hub_landline_connected` and the event `chatassistant_phone_event`.
* Note: away from home the registration works, but audio is only reliable on the home network so far. A TURN relay for the app will follow.

---

## [2.31.0] - 2026-12-03

### 🔕 Quiet mode per station
* New under **⚙️ → Quiet**: calls still arrive and can be answered, but **without ringtone**, **without Echo announcement** and with a **silent push**. Handy for the kids' tablet in the evening or the phone in a meeting.
* Pick a **duration**: 1 hour, 8 hours, until 7 am or until switched off. Afterwards the station rings again by itself, also after a restart.
* **Switch in Home Assistant** per station (`switch.chatassistant_hub_<station>_quiet`) and service **`chatassistant.set_quiet`** with a duration, for automations (e.g. "quiet from 8 pm"). Works while the device is off.
* On a ring-all call the Echo announcement is skipped only when every called station is quiet.
* Quiet stations show "Bereit · lautlos" in the station list.

### 😴 Do not disturb with a duration
* Switching on do not disturb now also asks for a duration (1 hour, 8 hours, until 7 am, until switched off) and ends by itself.

---

## [2.30.0] - 2026-12-03

### 📞 Tidier call bar with ⋯ and camera flip
* The call bar shows only the essentials: **mute, camera on/off, flip camera, door** (if set up), **chat, ⋯ and hang up**.
* **⋯** opens a second row above it with **devices** (microphone, camera, speaker), **subtitles**, **snapshot** and **invite friend** (conference). The row stays open until you close it.
* **Flip camera** switches between front and rear camera during a call (iPhone, iPad, Android). On a computer with several cameras it steps to the next one.
* What the device cannot do is not shown: "flip camera" only with at least two cameras and the camera switched on, speaker choice only in browsers that support it.

---

## [2.29.1] - 2026-12-03

### 📱 Call bar on phones
* With the new device button the call bar has seven buttons; on narrow phones the leftmost and rightmost were cut off. The bar now tightens its spacing and shrinks the buttons slightly when needed, so all stay visible.

---

## [2.29.0] - 2026-12-03

### 🎧 Device choice: microphone, camera, speaker
* Under **⚙️ → Mikrofon & Ton** you pick, per device, which **microphone**, **camera** and **speaker** is used by default, e.g. a headset instead of the built-in microphone or Bluetooth headphones instead of the speaker. The choice applies to this browser on this device.
* **Preview** with camera picture and level bar, **test tone** through the chosen speaker; the microphone test records with the chosen microphone.
* **Switch during a call**: the new button in the call bar opens the device list. Microphone, camera and speaker switch without hanging up; the other side only notices the swap.
* **Fallback**: if the chosen device is unplugged or busy, the card uses the default device and tells you. Unplugging a headset during a call continues with the default microphone.
* **New device plugged in**: during a call the card shows "… erkannt – wechseln" (detected – switch); one tap is enough.
* Speaker choice needs browser support (Chrome, Edge, Firefox); Safari on iPhone picks the output itself.

---

## [2.28.0] - 2026-12-03

### 🔗 Your addresses
* The card settings have a new section **"Deine Adressen"** (your addresses). It lists the addresses your Home Assistant can be reached at, each with **Copy**:
  * **Nabu Casa** (Home Assistant Cloud)
  * **Tailscale**: MagicDNS name or 100.x IP, plus the HTTPS address when the Tailscale app shares Home Assistant with "serve" or "funnel"
  * **Cloudflare tunnel** from the Cloudflared app and **DuckDNS** from the DuckDNS app
  * the external and internal URL from Home Assistant's network settings, otherwise the home network address
* More addresses, such as your own domain, can be added in the **Remote** options step under "Further own addresses", one per line.
* Only the users of your own Home Assistant see the list. Nothing of it goes to partners or friends.

---

## [2.27.0] - 2026-12-03

### 🔇 Mute in a call
* The microphone button in a call mutes you: you still hear everything, the others do not hear you. New: the others now **see** it. In a 1:1 call "… is muted" shows in the picture; in the house conference a red microphone icon appears on the tile. This also works in calls with the partner, friends (also as guests in the house conference) and in the room.
* Your own picture clearly shows **"Du bist stumm"** (you are muted).
* If you talk while muted, a hint says **"Du sprichst, bist aber stumm – tippen zum Einschalten"** (you are talking but muted, tap to unmute). The microphone is only checked inside your own browser; nothing goes to the others.
* On a PC the **M** key mutes and unmutes during a call (not while typing in the chat).

---

## [2.26.0] - 2026-12-03

### 🏷️ Version number in the card header
* The card header now shows the active version next to "ChatAssistant" (e.g. `v2.26.0`). You can see which version runs, and whether the browser already loaded the new card, without opening the settings. On narrow screens it sits small below the title.

---

## [2.25.0] - 2026-12-03

### 📱 Push to phones with reply buttons
* New options step **📱 Push to phones**: pick phones with the Home Assistant app and set the reply buttons (default: "Geht gerade nicht", "Bin einkaufen", "Bin unterwegs", "Rufe gleich zurück").
* A call sends a push; tapping it opens ChatAssistant. A reply button sends the caller "⚡ Schnellantwort: …" into the chat and declines, **reply …** takes your own text, **decline** declines without text. The card then stops ringing and shows "answered on the phone".
* By default the push only goes to the phone of the person called. Stations without a logged-in user and ring-all calls go to every chosen phone. Partner and friend calls trigger the push too.
* When the call is answered, the push disappears. An unanswered call turns it into **"Verpasster Anruf von …"** with **call back**; the button opens ChatAssistant and asks "call … back?" with voice or video (needs the call log).
* Setups that had a `notify.mobile_app_…` service get the new pushes on that phone automatically.
* Fix: quick replies now count as "declined" in the call log instead of "missed".

---

## [2.24.0] - 2026-12-03

### ⏰ Scheduled messages
* In a messenger chat a **clock** appears next to the send button as soon as there is text in the input field. It offers "In 1 Std.", "Heute 18:00", "Morgen 07:00", "Morgen 09:00" or any date and time. Shortly after midnight "Heute 07:00" is offered too.
* Home Assistant sends the message at the chosen time through the same messenger (Telegram, WhatsApp, Signal, Matrix, Discord), even with no card open.
* A bar above the input field shows the chat's scheduled messages. Expanded, each one can be **sent now** or **deleted**.
* Scheduled messages survive restarts. If HA was off at the send time, the message goes out after the start when it is at most 12 hours late. Otherwise it shows as "not sent".
* If the messenger is not connected, HA retries every minute for 10 minutes. After that it raises a notification.

---

## [2.23.0] - 2026-12-03

### 💬 Messenger counter and statistics sensors
* New under *Configure → Call log & statistics*: **count messenger messages** (default off). From switch-on, received and sent messages are counted per chat and day for Telegram, WhatsApp, Signal, Matrix and Discord. Only numbers and chat names are stored, no text.
* The **Statistik** tab then shows administrators a "Nachrichten" section: count compared with the previous period, received/sent, the most active chats and the share per messenger. With only the counter on and the call log off, the tab shows just the messages.
* New: **statistics sensors** (default off) on the hub device: talk time today, talk time this month, calls today, missed calls today (with the caller as attribute) and, with the counter, messages today. They go back to 0 at midnight and suit dashboards and automations. Switching them off removes them.
* "Delete all entries" deletes the message counts too.

---

## [2.22.0] - 2026-12-02

### 📊 Call log in Home Assistant and "Statistik" tab
* Home Assistant now writes down every call: who with whom, when, how long it rang and how long people talked, answered, missed or declined. This includes house conferences, ring-all calls, calls from friends and the remote partner, and room calls.
* The **Anrufe** tab shows this list on every device alike. Snapshots, transcripts and AI summaries of the device stay attached. Calls a browser already knew are taken over once.
* New **Statistik** tab: talk time (compared with the previous period), calls and average length, missed calls and answer rate, average time to answer, ranking "who you talk to" with a call button, talk time per day or month, "when you call" (weekday × hour), call types, devices, records (longest call, longest streak, biggest conference) and **"not talked for a while"** with one-tap call. Period week, month, year or all.
* New setting *Configure → Call log & statistics*: call log on/off (default on), retention (default 365 days), visibility (default: everyone sees only their own calls, administrators everything with a "me / household" switch) and "delete all entries". When off, nothing is saved and the tab disappears.
* Each device can hide the tab in the card settings (e.g. on a wall tablet).

---

## [2.21.0] - 2026-12-02

### ✨ Media, documents and links of a chat
* New button in the chat header (pictures icon) opens an overview like in WhatsApp: tabs **Media** (photos and videos as a grid), **Documents** (files and audio with size and date) and **Links** (page title, address, text snippet), grouped by month.
* Tapping a photo or video opens a full-screen viewer: swipe or arrow keys to browse, download, "Show in chat" jumps to the message. Documents and links have "Show in chat" too.
* Thumbnails load only when they scroll into view; older entries load while scrolling.
* Telegram filters on the server (whole history). WhatsApp, Signal, Matrix and Discord scan up to 1000 messages per step; "Search further" goes further back.

---

## [2.20.1] - 2026-12-02

### 🧹 Code tidied up
* `session_manager.py` (over 3000 lines) split: notifications over Telegram/WhatsApp/Signal now live in `notify_channels.py`, friend handling in `friend_manager.py`. Behaviour unchanged, all tests in real HA still pass.
* `ruff.toml` with Home Assistant's import order.

---

## [2.20.0] - 2026-12-02

### ✨ Online sensor per friend
* Every friend with their own Home Assistant gets a connectivity sensor "<name> online" – for automations like "tell me when grandma is reachable again" or for the dashboard.
* Attributes: last reachable, last talked, in a call right now, shared/personal. Address and secret are not in the attributes.
* Personal friends: the sensor starts disabled because entities are visible to all users.
* Sensors come and go with the friends, also when a friend was removed while Home Assistant was off. Renaming keeps the entity id.
* `strings.json` (English source) had German sensor names; fixed.

### 🧪 Tests
* New test in real HA: shared/personal/room friend, a check turns the sensor `on`, renaming, removing.

---

## [2.19.1] - 2026-12-02

### 🎨 Colours from the theme
* The card's accent colours (green for online, red, blue, purple for do-not-disturb, amber/orange for hints) now come from the Home Assistant theme (`--green-color`, `--red-color`, `--blue-color`, `--purple-color`, `--amber-color`, `--orange-color`, `--light-blue-color`, `--disabled-text-color`) – with the previous colours as fallback.
* The border of the online dot follows the card background, the hover tone of the main button the primary colour.
* Deliberately fixed: dark video areas with their captions, messenger brand colours and the white background of the QR code (otherwise not scannable).

---

## [2.19.0] - 2026-12-02

### ✨ Discord module through a bot of your own
* New **Discord** tab: text channels of the servers the bot is on and direct messages to it – with history, live messages, replies, photos, files and search.
* No extra library: Gateway websocket with heartbeat and resume after a dropped connection, REST for history and sending, waiting on Discord rate limits.
* Set up under **Configure → 🎮 Messenger: Discord**; the token is checked when saving and kept in private storage.
* Safe: no `@everyone` or role pings from Home Assistant, attachments only from Discord's CDN, channel ids are checked. A rejected token shows "not logged in" instead of reconnecting forever.
* Long texts are split into 2000-character parts; files up to 10 MB.

### 🧪 Tests
* New tests in real HA against a fake Discord (gateway and REST): login, chat list, live message, sending, splitting, search, CDN guard, wrong token, options step.

---

## [2.18.1] - 2026-12-02

### 🐛 Feedback on conference invites
* Whoever invites a friend into the conference now learns how it went: "declined", "did not answer" (after 90 seconds) or right away "no device of your friend is free" instead of the misleading "not reachable".
* When a device at the friend declines, all of its devices stop ringing; joining later is no longer possible.
* Open invites lapse when the conference ends; their timers run in Home Assistant's event loop and are cleaned up on unload.

### 🧪 Tests
* Two new tests in real HA: declined, no answer (time jump), busy, declining on the guest side.

---

## [2.18.0] - 2026-12-02

### ✨ Chat and subtitles for guests in the house conference
* Conference chat (text and photos) and subtitles now also reach friends taking part as guests, and come back from them; the host relays between guests from different homes.
* Subtitles: only finished sentences go outside (one request per sentence, not per word).
* Guests' sentences go into the host's conference transcript; the guest gets its own transcript "Konferenz bei …" when leaving or at the end.
* Videos and voice messages live only on the own Home Assistant: guests see a note instead.

### 🧪 Tests
* The conference guest tests now also cover chat, subtitles, transcript and rejecting foreign senders.

---

## [2.17.0] - 2026-12-02

### ✨ Invite friends into the house conference (stage 3 of the friends list)
* New **👤+** button in the conference: pick a friend, their devices ring, "Join" brings them in as a guest (at most three friends, the invite lasts 90 seconds).
* The Home Assistants relay offer, answer and ICE candidates between the devices (new module `friend_conference.py`); the host connects guests from different homes with each other. Picture and sound stay end-to-end between the devices.
* Whoever joins the conference later also connects to the guests automatically. When someone leaves or the conference ends, every side hears about it.
* Security: signals only with the friend's secret and only between devices really in this conference; joining only with an open invite; size limit for relayed signals; personal friends can only be invited by their owner, and only their devices ring.
* Not yet included: conference chat and subtitles for guests.

### 🧪 Tests
* Two new tests in real HA: host with two guests (invite, join, relay, relay between guests, rejecting foreign signals, leaving, end) and the guest side.

---

## [2.16.0] - 2026-12-02

### ✨ Invite by QR code (stage 4 of the friends list)
* The invite code is also shown as a QR code (made in Home Assistant with the `segno` library, in a worker thread).
* Where the browser supports it (Chrome on Android, secure connection), "Add friend" offers **Scan QR code**: camera on, code found, friend saved. The camera stops as soon as the dialog closes.
* Without camera scanning (e.g. iPhone) typing/pasting stays; the iPhone camera reads the QR code as text.

---

## [2.15.0] - 2026-12-02

### ✨ Room friends (stage 2 of the friends list)
* Room partners (room code, for friends without their own Home Assistant) can be saved as a friend with **☆**, just for me or shared.
* Saved rooms appear under Friends: **🔗 Connect** switches to the room, then a call is one tap away. The active room shows presence as before.
* The room code lives in Home Assistant's protected storage, no longer only in the browser; personal room friends are visible only to their owner, on all their devices. Changes appear on all devices right away.

### 🧪 Tests
* New test in real HA: saving a room friend, too short code refused, same room replaces, other users do not see personal room friends but do see shared ones, removing sends nothing outside.

---

## [2.14.0] - 2026-12-02

### ✨ Friends (stage 1 of the friends list)
* New **Friends** section on the start page: save other Home Assistants running ChatAssistant and call them with one tap (voice, video, call chat, media, transcription). Any number of friends instead of a single remote partner.
* **Invite code** (valid 24 hours, once only): one side creates it, the other enters it. Afterwards every friendship has its own random secret.
* **Just me or shared:** personal friends are visible only to their owner (on all their devices), and only their devices ring, without an Echo announcement across the house. Shared contacts are visible to everyone.
* Rename, move to the shared contacts, remove (on both sides). Online dot, checked every 5 minutes. A friend shows with the name saved here.
* The existing remote partner from the options keeps working unchanged.

### 🔒 Security
* Cloudflare Access keys are only sent to the configured partner, never to friends.
* When the other side refuses (401), ChatAssistant stops pinging it, so no IP ban builds up there.

### 🧪 Tests
* New tests in real HA: inviting, one-time redeeming, wrong secret, a personal friend rings only its owner, other users can neither see, call nor remove it, moving, removing on both sides, accepting an invite and calling.

---

## [2.13.3] - 2026-12-02

### ✨ One tab per messenger
* Instead of one shared "Chats" tab, every messenger has its own tab named after it: **Telegram**, **WhatsApp**, **Signal**, **Matrix**. Each shows only its chats and its own unread count; "New chat" starts directly in that messenger.

---

## [2.13.2] - 2026-12-02

### 🐛 Fixes
* The own name badge at the top of the card and the own conference tile now also show the user name, e.g. "iPhone (Alex)", as the other devices see it. Before, only the device name was shown.

---

## [2.13.1] - 2026-12-02

### 📝 Texts
* Example names in options, README and changelog made neutral.

---

## [2.13.0] - 2026-12-02

### ✨ User names and announcements on Echo devices
* **User name next to the device name**, e.g. "Windows-PC (Alex)": in the station list, on incoming calls, in conference and chat, in transcripts and for the room partner. The name is the logged-in Home Assistant user (taken on the server, cannot be faked). If device and user have the same name it shows once.
* **Announcement on Echo devices** for calls, ring-all, calls from the Nabu Casa partner and when the house conference starts, through Alexa Media Player.
* New options dialog **"📢 Echo announcements & user names"**: pick Echo devices, your own texts with the placeholders {anrufer}, {ziel} and {art}, quiet time (also past midnight), user names on/off.
* Answered or declined before the announcement: the Echo stays quiet.

### 🧪 Tests
* New real-HA tests: names with user, announcement through the per-device and the generic Alexa service, conference announced once, quiet time, options dialog.

---

## [2.12.0] - 2026-12-02

### ✨ Videos and voice messages in the call chat
* The chat during a call (intercom, house conference, Nabu Casa partner, room code) now takes **videos, audio files and voice messages** besides text and photos.
* New **microphone button** in the call chat: tap, speak, tap again to send (3 minutes at most).
* The **paper clip** opens the file picker for photos, videos and audio; in video calls the camera button still sends a photo of your own picture.
* Playback right in the bubble, with a **download link**.
* Limits: 20 MB within your own Home Assistant, 8 MB to a Nabu Casa partner, 1.5 MB in a room (the public relay lets no more through).
* Files are kept in `/config/chatassistant/call_media` and deleted after 24 hours. Fetching needs a login and a signed address.
* The call transcript gets a line such as "🎤 Sprachnachricht" or "🎬 Video".
* The Nabu Casa partner needs v2.12.0 to receive media.

### 🧪 Tests
* New real-HA tests: upload (refused without a call, wrong type, other station), forwarding in the conference, fetching, transcript line, sending and receiving through the Nabu Casa partner.

---

## [2.11.56] - 2026-12-02

### ✨ Transcription with external partners
* **Room-code calls** are now saved: when the call ends the card hands the transcript to Home Assistant; it shows up under Protokolle with preview and download (title "Raum-Anruf mit …").
* **Nabu Casa partners** can agree to transcription: request, accept, decline and stop now also travel to the paired Home Assistant. Both sides need v2.11.56.
* As in the house conference: either side can stop transcription.
* Room: consent messages are only accepted from the room partner.

### 🧪 Tests
* New real-HA test: saving a room transcript (including refusing other connections), consent with a Nabu Casa partner in both directions.

---

## [2.11.55] - 2026-12-02

### 🐛 Bug fixes
* **Room-code calls work again.** The public PeerJS server now only relays messages in its own format (up to about 17 KB) and drops everything else. The card wraps every room signal (presence, call, chat, transcription, hang-up) in valid messages and splits big content such as pictures into pieces. Both sides need v2.11.55.

### 🧪 Tests
* Checked against the real relay: two room clients with presence, call, 150 KB picture, hang-up; plus a real WebRTC call in Chromium (ICE connected).

---

## [2.11.54] - 2026-12-02

### 🐛 Bug fixes
* Service actions (`chatassistant.call`, `set_dnd`, `transcribe` …) refuse with a clear message while the integration entry is disabled or not loaded, instead of handing work to a stopped instance.

### 🧪 Tests
* New real-HA test: setup (single entry), every page of the options menu, entities with translation keys, service actions and their error cases.

---

## [2.11.53] - 2026-12-02

### 🐛 Bug fixes
* **Room code showed "connected" although nothing arrived:** the public broker 0.peerjs.com currently drops anyone who sends a message to the partner. The card now detects this after two attempts and shows "Vermittlung gestört" (start page and settings) with a notice instead of silently reconnecting every 10 seconds. The notice clears as soon as the partner is reachable again.

### 🧪 Tests
* Real Home Assistant tests in `tests/ha`: transcription over websockets, permissions, real speech through the streaming protocol (Vosk), WhatsApp (WAHA) and Signal against fake gateways.

---

## [2.11.52] - 2026-12-02

### 🐛 Bug fixes
* **Transcripts listed twice:** the very first transcript after the update showed up twice in the Protokolle tab.
* Older transcripts are no longer titled "Hauskonferenz hauskonferenz".

### 🧹 Cleanup
* Removed about 4 KB of styles left over from the old start page; shorter text on the *Rundruf* tile.
* New flow test `tests/test_transcript_flow.py`: conference of three stations, leaving early, chatting during the call, transcript list with permissions, AI processing.

---

## [2.11.51] - 2026-12-02

### 🎨 Design
* **New start page in the style of WashData:** Tabs **Start · Protokolle · Anrufe · Chats · ⚙** instead of one long page full of buttons. Start only shows the *Hauskonferenz* and *Rundruf* tiles, the latest transcript and the stations with one round button each for voice and video. Room code, remote check, cloud address, device name, do not disturb and microphone & sound moved to the ⚙ settings tab.
* While transcribing, a red dot **"Mitschrift"** at the top right shows everyone that the call is being transcribed; a tap opens the history.

### ✨ New
* **"Protokolle" tab:** All transcripts are kept in Home Assistant (new index `.storage/chatassistant.call_transcripts`, command `chatassistant/transcript/list`) and can be opened on every device that took part; administrators see all and can delete. Preview of the first sentences, duration, search. Older transcript files are picked up on first start.
* **Download in three formats:** text, Markdown or subtitles (WebVTT with speakers).

### 🐛 Bug fixes
* **Transcript lost when chatting during a call:** chat messages entered the transcript with a millisecond timestamp; formatting failed on save ("year out of range") and no file was written.
* **Nonsense AI summaries:** with the built-in Home Assistant agent the result read like "Kein Bereich mit dem Namen …". Without an AI agent no summary is made now (one warning in the log). The default prompt was written for door visitors only and now fits every conversation.
* Conference transcripts are titled "Hauskonferenz" instead of "Hauskonferenz hauskonferenz".

---

## [2.11.50] - 2026-12-02

### ✨ New
* **History while transcribing:** New **"Verlauf"** (history) button at the top of the call while transcribing. It shows everything written so far from every participant, with times, and keeps updating (new command `chatassistant/transcript/current`).
* **Transcript when leaving:** Whoever leaves a running conference immediately gets the part up to then ("Protokoll (Teil)"). The others keep going; when the last one leaves, the whole transcript replaces the part.
* **AI assistant for transcripts:** The transcript window can hand the conversation to an installed conversation agent: summary, tasks & dates, minutes with decisions, English translation or a question of your own. With several agents there is a picker; the built-in Home Assistant agent is left out because it cannot work on text. Result and transcript can be downloaded (new command `chatassistant/transcript/process`).

---

## [2.11.49] - 2026-12-02

### 🐛 Bug fixes
* **Transcribing on the iPhone:** iOS only runs the audio capture for subtitles when it starts right in the tap. The card asked the backend first and lost the tap; capture stayed suspended. It now starts when tapping "Mitschreiben" or "Zustimmen"; if it is still blocked, the browser's speech recognition takes over.
* **Visitor photo to Telegram:** The buttons under the photo used a format Home Assistant rejects ("too many values to unpack"); the photo never arrived. Send errors now show as a warning in the ChatAssistant log.

---

## [2.11.48] - 2026-12-02

### 🔒 Privacy
* **Transcription only with consent:** Subtitles and the call log no longer start by themselves. New **"Mitschreiben" (transcribe)** button (CC) in 1:1 calls, conferences and rooms: it asks the others, who see *Zustimmen* / *Ablehnen* (agree / decline). Each station transcribes only its own voice, and only after its user agreed. Pressing again ends it for everyone. Buddy calls over Nabu Casa, which cannot answer yet, are not transcribed. New command `chatassistant/transcript_consent`.

---

## [2.11.47] - 2026-12-02

### 🎨 Usability
* **Unique device names:** Every device used to be called "Wandstation". Now each device names itself after its kind (iPhone, iPad, Windows-PC, Mac, Android phone, Echo Show …) and gets a number when the name is taken.
* **Change the name on the card:** Tapping the name at the top right opens an input field; the name applies to this device only and reaches all stations at once (new command `chatassistant/rename`, no re-registration).

---

## [2.11.46] - 2026-12-02

### 🐛 Bug fixes
* **iPhone shows the other conference pictures:** On iOS the other station's video arrived and was decoded but stayed black. The tile was built through a `<template>`, whose video WebKit does not paint. Tiles are now created in the document itself and the videos sit absolutely in the tile. The diagnostics box only appears for black tiles.

---

## [2.11.45] - 2026-12-02

### 🔍 Diagnostics
* **Receive data right in the tile:** Every conference tile shows after 7 seconds what arrives (connection, tracks, received bytes and frames, codec, picture size) and refreshes it three times. This also works for non-admin users, who may not write to the HA log.

---

## [2.11.44] - 2026-12-02

### 🐛 Bug fixes
* **Own picture as a full tile in the conference:** The own picture stuck as a small preview in the top right of its tile (style of the 1:1 call). The action bar no longer covers the lower tile.
* **Diagnostics for black tiles:** If a station's picture stays black, the tile says so and the card writes connection and receive data to the HA log.

---

## [2.11.43] - 2026-12-02

### 🐛 Bug fixes
* **iPhone shows the other side's picture:** On iOS (Safari and the Companion app) the other station's video stayed black because iOS does not start videos with sound on its own; only the own picture was visible. The video now starts muted and a "Tap for sound" button turns the sound on. Tracks without a stream id are no longer dropped.

---

## [2.11.42] - 2026-12-02

### 🎨 Usability
* **Enlarge photos in the call chat:** tap (or Enter) opens the photo large. After a photo the chat now scrolls all the way down, even if the image loads later. Screen readers announce new chat messages.

---

## [2.11.41] - 2026-12-02

### 🎨 Usability
* **New chat messages visible during a call:** if the other side sent a message or photo during a call while the chat was closed, you never noticed. The chat button now shows a red counter (up to "9+"), read by screen readers as "2 neue Nachrichten"; it disappears when you open the chat.
* If the call view is rebuilt after all, an open chat now stays open (before, the button needed two clicks afterwards).

---

## [2.11.40] - 2026-12-02

### 🐛 Bug fixes
* **A short connection drop closed the call chat:** when the card reconnected to Home Assistant or to the room during a call (Wi-Fi switch, short drop), it rebuilt the call view. The call itself kept running, but the chat and draft were gone. The view now stays as it is.

---

## [2.11.39] - 2026-12-02

### 🐛 Bug fixes
* **House conference: chat closed whenever someone came or went:** when someone joined or left the conference, the card rebuilt the whole view (several times per participant, once each for audio and video) – the chat closed, drafts were lost and every video restarted. Now only the affected tiles are added or removed; counter and grid adjust.

---

## [2.11.38] - 2026-12-02

### 🐛 Bug fixes
* **A snapshot during a call closed the chat:** taking a snapshot during a call – or an AI summary of the previous call that only finished now – also rebuilt the whole call view. Both are now saved quietly in the history and shown after hanging up.

---

## [2.11.37] - 2026-12-02

### 🐛 Bug fixes
* **Call chat closed by itself:** when any other station went online or offline during a call, the card rebuilt the whole call view – the chat closed, a half-typed message was lost and the videos had to restart. During a call the station list is now updated quietly and drawn after hanging up.

---

## [2.11.36] - 2026-12-02

### 🐛 Bug fixes
* **Mute button showed "mic on" while muted:** when the station list changed during a call (e.g. another station came online), the card rebuilt the call view and the mute and camera buttons jumped back to "on" – while the mic stayed muted. Both buttons are now always drawn from the real state.

### 🎨 Usability
* Mute and camera buttons tell screen readers whether they are pressed ("Mikrofon ist stumm – einschalten").

---

## [2.11.35] - 2026-12-02

### 🎨 Usability
* **Incoming call for keyboard and screen readers:** the ringing window is now marked as an alert dialog, so screen readers announce "Eingehender Sprachanruf – von Flur" right away. Focus moves to "answer" (Enter picks up) – unless you are typing somewhere else on the dashboard.

---

## [2.11.34] - 2026-12-02

### 🐛 Bug fixes
* **Room call to someone who already left:** if the friend left the room while it was still ringing (tab closed, room left), it kept ringing until the time limit. The call now ends at once with "Kumpel ist nicht mehr im Raum." Ongoing calls are not affected.

---

## [2.11.33] - 2026-12-02

### 🐛 Bug fixes
* **Room-code call rang forever:** if the friend didn't answer (tablet off, tab in the background), both sides kept ringing – unlike calls inside the house there is no Home Assistant timer here. It now stops after 45 seconds like at home: the caller sees "Niemand hat abgenommen." and "Nicht erreicht" in the history, the friend gets "Verpasst".

---

## [2.11.32] - 2026-12-02

### 🐛 Bug fixes
* **Call stuck after the connection broke:** when the audio/video connection of a 1:1 call broke down for good (tablet crashed, Wi-Fi gone, router changed), the call view stayed open with a frozen picture – for room-code calls even forever, since no server notices the other side is gone. The card now ends the call after the grace time for short Wi-Fi hiccups (about 15 s) and says "Verbindung zu … abgebrochen."

---

## [2.11.31] - 2026-12-02

### 🎨 Usability
* **Notice when the other side hangs up:** the call used to just vanish. The card now says "Flur hat aufgelegt.", "Verbindung zu Flur verloren." (tablet crashed or offline) or "Verpasster Anruf von Flur." when the caller gives up before you answer.

### 🐛 Bug fixes
* When the other side ends the call, the card no longer sends a needless second hang-up back to Home Assistant or over the room.

---

## [2.11.30] - 2026-12-02

### 🐛 Bug fixes
* **History on phones:** when an entry had a transcript, the "Protokoll" button squeezed the name down to one letter and time and status overlapped. Name and time now keep their room; status and buttons move to their own line when needed.
* **Tabs on one line:** in narrow cards "Stationen (2)" wrapped onto two lines. Below 400 px card width the tabs drop their icons and stay on one line.

---

## [2.11.29] - 2026-12-02

### 🐛 Bug fixes
* **Station list on phones:** on narrow screens (e.g. 360 px) a station's video button and the house conference's "Starten/Beitreten" button were cut off at the edge. In narrow cards the call buttons now get their own full-width row.

---

## [2.11.28] - 2026-12-02

### 🐛 Bug fixes
* **Header on phones:** in narrow cards "Nicht stören aus" took three lines and the station name was cut off at the edge. The header now wraps cleanly; below 400 px card width the button shows just the bell (screen readers still hear "Nicht stören an/aus").
* **Consistent station name:** after toggling do-not-disturb the location icon in front of the station name turned into a 📍 emoji. It now stays the same icon.

---

## [2.11.27] - 2026-12-02

### 🐛 Bug fixes
* **Call chat on narrow screens:** on phones the send button stuck out of the chat panel and was only half visible. The panel now adapts to the width.
* **Enter during a keyboard suggestion:** on phone keyboards with suggestions, Enter sent the message before the word was taken over. The card now waits until input is finished – in the dialogs too.

### 🎨 Usability
* Bigger buttons in the call chat (close, photo, send: 40 × 40 px), visible focus in the input, keyboard shows "Send".
* On iPhone the page no longer zooms in when typing in chat and messenger fields.
* An empty chat shows a short hint instead of a blank area.

---

## [2.11.26] - 2026-12-02

### 🐛 Bug fixes
* **AI summary on the right entry:** if a house conference with the hallway ended shortly after a call with the hallway, the call's summary could land on the conference entry – and vice versa. Home Assistant now marks conference summaries too, and the card only files them under matching entries.

---

## [2.11.25] - 2026-12-02

### 🐛 Bug fixes
* **House conference transcript on the right entry:** after a house conference the card attached the transcript to the newest history entry without one – which could be an earlier call with one of the participants. Every conference now gets its own entry ("Hauskonferenz: Büro, Flur", with length and a group icon), and Home Assistant marks conference transcripts so they land exactly there.

---

## [2.11.24] - 2026-12-02

### 🎨 Usability
* **Friendlier texts while calling:** the outgoing call screen now reads (in German) "call to Flur … – it's ringing, wait until someone answers" instead of the stiff old wording. The chat fields in a call are simply labelled "Nachricht …" (message).

---

## [2.11.23] - 2026-12-02

### 🐛 Bug fixes
* **Length of answered calls:** the tablet that answered a call never showed a call length in its history, because the start time was only taken on the caller's side. Both sides now show how long the call lasted – in the snapshot dialog too, in the new format ("3:05 Min.").

---

## [2.11.22] - 2026-12-02

### 🎨 Design
* **Who and how long:** during a call the partner's name and a running clock are shown at the top right. Audio calls show a large avatar with initials instead of a black area.

---

## [2.11.21] - 2026-12-02

### 🎨 Usability
* **Clearer room code dialog:** instead of "own peer role: 1 (one station must be 1, the other 2)" it shows "you: side 1 · buddy: side 2". The invitation text, hints and room display also talk about "sides". Both input fields have the same height.
* **README:** the room code guide names the buttons as they are labelled in the card.

---

## [2.11.20] - 2026-12-02

### 🎨 Design
* **Checkboxes in the theme colour:** checkboxes and sliders in the card (e.g. "Microphone & sound settings") use the primary colour of the Home Assistant theme instead of the browser's blue.

---

## [2.11.19] - 2026-12-02

### 🎨 Usability
* **Easier to read history:** calls from today and yesterday show as "today" and "yesterday" (German labels), calls of the past week with the weekday. The length now reads "42 s" or "3:05 Min." instead of "185s".

---

## [2.11.18] - 2026-12-02

### 🎨 Design
* **Clearer station status:** the dot in front of a station in a call is now amber instead of red – red stays "do not disturb". Instead of always "in a call" the list shows "ringing" and "in the house conference".
* **"Test microphone & sound"** is properly aligned and has a large enough touch target.

---

## [2.11.17] - 2026-12-02

### 🔒 Security
* **Live captions only for the call partner:** like chat messages before 2.11.16, any station could send captions to any tablet, where they appeared as the call partner's words. They now go only to the other side of the call.

---

## [2.11.16] - 2026-12-02

### 🔒 Security
* **No outside messages in a call:** any station could send chat messages to any tablet, and the tablet showed them under the name of its current call partner. A third station could thus slip messages "from the kitchen" into a running call. Home Assistant now delivers chat messages only between the two sides of a call, for a call to all stations to the one that answered. House conferences are unchanged.

---

## [2.11.15] - 2026-12-02

### 🐛 Bug fixes
* **Photos in the call chat did not arrive:** a picture from the file picker was sent unchanged. Phone photos (several MB, often HEIC) and GIFs never showed on the other side, without notice. The picture is now shrunk to a JPEG of at most 1280 px first (usually under 300 KB). A format the browser cannot read is reported.

### 🔒 Security
* Chat messages between stations have the same limits as the partner's: text up to 4000 characters, pictures only as JPEG, PNG or WebP of sane size.
* Visitor snapshots are only stored when they really are JPEG data, and are served with `nosniff`.

---

## [2.11.14] - 2026-12-02

### 🐛 Bug fixes
* **Wall tablet stayed offline after a restart:** when the card connected while Home Assistant was still starting, the station's registration failed and was never tried again. The station could not be reached until the page was reloaded. It now tries again, with a growing pause of up to a minute.
* The same applied to the Chats tab: it now appears even if the first request came too early.

---

## [2.11.13] - 2026-12-02

### 🐛 Bug fixes
* **Call history got lost:** when a call ended before the visitor photo reached the server, the photo was also kept as a copy in browser storage, and that copy was never removed. After a few dozen calls the storage (about 5 MB) was full and new calls were missing after a reload, without any notice.
  * The copy is now dropped as soon as the server has the photo.
  * If the storage is full anyway, the card removes the oldest photo copies first so the history is kept.

---

## [2.11.12] - 2026-12-02

### 🔒 Privacy
* **No call text in the database any more:** the `chatassistant_ai_summary_ready` event carried the full transcript, and the recorder stores events permanently. The event now has only `summary`, `caller` and `timestamp`. The transcript is still in the `transcript` attribute of the summary sensor, which is not recorded.
  * **Migration:** automations that read `trigger.event.data.transcript` use `state_attr('sensor.chatassistant_hub_last_ai_call_summary', 'transcript')` instead.
* Very long calls reach the language model shortened (start and end, at most 20,000 characters).

### 📖 Docs
* The README lists the real entity IDs (for example `sensor.chatassistant_hub_last_ai_call_summary`, in German `…_hub_letzte_ki_gesprachszusammenfassung`) and no longer invents attributes.

---

## [2.11.11] - 2026-12-02

### 🎨 Light themes
* **Close button visible:** in the dialogs for room codes, microphone & sound and the visitor photo the X was white on white and therefore invisible. It now follows the theme, has a larger touch target and a screen reader label.
* The loopback test, the role row and the Nabu Casa address use the theme's surface colour instead of fixed dark boxes; the download button on the visitor photo is readable in light themes.
* The loopback status no longer uses emoji, and no empty space is left under the button.
* "Send" and "Close chat" in the call chat have screen reader labels.

---

## [2.11.10] - 2026-12-02

### 🌍 Usability
* **Services translated:** names and descriptions of the five actions (start call, do not disturb, message to the call chat, AI summary, transcribe) now come from the translations. Home Assistant in English no longer shows them in German.
* **Over-long messages:** the card says the message is too long (for example 4200 of at most 4096 characters) instead of showing a technical error, and the text stays in the field. A caption over 1024 characters used to be cut without notice; now the card warns first.

---

## [2.11.9] - 2026-12-02

### 🎨 Design & usability
* **Consistent icons:** voice messages, videos and files in the messenger, the room status and the house conference line now use MDI icons instead of emoji (🎤 ✅ ⏳ 🟢 ⬇).
* **"Check connection"** shows the result as a notice. The button keeps its icon and text; it used to be overwritten, and a partner name with "&" showed as "&amp;amp;".
* "1 station in the call" instead of "1 station(s)" (card texts are German).

---

## [2.11.8] - 2026-12-02

### 🔒 Privacy
* **AI summary only for the people in the call.** A call summary used to go to every tablet in the house. Uninvolved stations attached it to their own last call and even overwrote an existing summary. Now only the stations of the call get it, each with the other side's name.
* The card files a summary only under a call from the last 15 minutes that has none yet, never under an older one.

---

## [2.11.7] - 2026-12-02

### 🔒 Security
* **Secure room codes.** "New" now creates a random 12-character code from the browser's crypto source (e.g. `ca-k7mq-2xpt-9hvd`) instead of 6 characters from `Math.random`. Short self-chosen codes get a hint that strangers could guess them.
* **Only the room partner can ring.** The room client accepted call, hangup and chat signals from any peer on the relay; now only from the room's partner.

### 🐛 Fixes
* "Copy invite" and "Copy address" also work without HTTPS: instead of failing silently, the card shows the text to select. The buttons keep their icons.

---

## [2.11.6] - 2026-12-02

### 🎨 Usability
* **Plain words instead of jargon:** "Friends via room code" instead of "Anonymous room code & magic invite", "Whole house" instead of "WebRTC mesh", "Test microphone & sound" instead of "Audio DSP & microphone test" (card texts are German).
* The small hint pills ("no URL needed", room code) were unstyled and showed as large plain text. They now look consistent in light and dark themes.
* The divider above the quick replies is visible in the light theme too.

---

## [2.11.5] - 2026-12-02

### 🐛 Fixes
* **The Chats tab no longer stays empty when one messenger fails.** An unexpected error in one module (e.g. Telegram without network) used to hide WhatsApp and Signal too. The other chats now show, and the error line names the messenger.
* **The `chatassistant.call` action says why it does not dial:** "Station … is already on a call." or "A station cannot call itself." instead of silently doing nothing.

---

## [2.11.4] - 2026-12-02

### 🐛 Fixes
* **A call from the partner no longer rings forever.** When the partner Home Assistant's hangup got lost on the way, your stations kept ringing and stayed busy for other calls. After a minute it now stops, and the partner learns "nobody answered".
* **Clear notices instead of codes:** "Nobody answered.", "Busy – the station is on a call." or "All stations declined." instead of "Call declined (no_answer)". An unanswered call shows as "Not reached" in the history.

---

## [2.11.3] - 2026-12-02

### 🐛 Fixes
* **Transcripts only from the call.** Chat or subtitle lines outside a call were collected and later showed up in the next call's transcript. A ring-all call nobody answers now drops its lines.
* **Reserved station ids blocked.** A station could register as "all" or as the partner Home Assistant and disturb ring-all or the partner link. Station id, name and conference name are now limited in length.
* A station can no longer call itself; it used to stay "busy" until the timeout.
* Messages that automations send to the cards by event are limited to plain text.

---

## [2.11.2] - 2026-12-02

### 🐛 Fixes
* **History: "not reached" instead of "missed".** When you called and nobody answered, your own history said "missed" as if you had missed a call.
* **Ring-all:** the history now names the station that picked up instead of "all stations". The backend files subtitles sent to "all" after pick-up under the right call, so nothing is missing in the transcript.
* Only admins can delete saved transcripts.

---

## [2.11.1] - 2026-12-02

### 🐛 Fixes
* **Chat from the partner Home Assistant is checked.** Text and pictures were passed on to every station unchecked. Now only text up to 2000 characters and pictures (JPEG/PNG/WebP) up to 3 MB. The partner's chat lines now also appear in the call transcript, like your own.
* **"Clear history" asks first.** A mistap used to delete the whole call history with snapshots and summaries.
* **Consistent notices in the messenger too:** same look as the rest of the card, with a close button, above the message field.
* A custom card title with special characters is shown correctly.

---

## [2.11.0] - 2026-12-02

### 📝 Call transcripts
* **What was said in a call is kept.** When transcription is on, Home Assistant saves a transcript with time and speaker as a text file in `/config/chatassistant/transcripts` (the newest 200) at the end of every call and house conference. Until now the text was dropped after the AI summary.
* **In the call history** the call has a "Transcript" button (German UI: „Protokoll“): it shows the text and downloads it as `.txt`. Every station of the call can open it, also without AI summary.
* New option under transcription: **Save call transcripts** (on). Off: the text is only used for the AI summary.
* For automations: event `chatassistant_call_event` with `action: transcript_saved`.

### 🐛 Fixes
* **House conference: subtitles and chat were lost.** They were collected but never picked up: they stayed in memory until a restart and never reached a summary. Now they go into the transcript and the summary when the conference ends.
* The AI summary text in the history was hard to read in light themes (white on light).
* Last emojis in the call history replaced by icons.

---

## [2.10.0] - 2026-12-02

### 🎨 Consistent design
* **Modern icons instead of emojis.** All buttons and notices use Home Assistant's Material Design Icons (like the rest of the dashboard) instead of emojis that look different on every device.
* **Consistent buttons:** same rounded shape, at least 40 px high for touch, a visible focus ring for keyboard use, hover and disabled states.
* **Fits light and dark themes.** Surfaces, borders, inputs and dialogs take their colours from the Home Assistant theme instead of fixed white tints. Success, error and warning colours follow `--success-color`, `--error-color` and `--warning-color`. The call view over the video stays dark on purpose.
* Fixed steps for corner radius and font size instead of dozens of single values.

### 🐛 Fixes
* **Anonymous room: the partner was never shown as offline.** When the partner left, "partner online" stayed. Both sides now check every 15 seconds whether the other is still there, and leaving the room signs off at once.
* The "last call summary" sensor used an icon that does not exist and showed none. The actions (call, do not disturb, broadcast, summary, transcribe) now have their own icons.
* If your role in the room is already taken (second tab or device), a notice appears instead of endless silent reconnects.

### ✨ Usability
* **No more browser pop-ups.** Messages appear as a notice at the bottom that fades out by itself; questions (delete snapshot, leave room) and "New chat" use a proper dialog with a picker and an input field. Pop-ups blocked the whole page and partly did not work in kiosk browsers and the Companion app.
* "DND on/off" is now "Do not disturb on/off" (German UI); icon-only buttons have a label for screen readers.

---

## [2.9.4] - 2026-12-01

### 🐛 Fixes
* **v2.9.3 did not load – please update straight to 2.9.4.** v2.9.3 accidentally contained unfinished work on call transcripts: the integration did not start (missing constants) and a ring-all call failed. 2.9.4 builds on 2.9.2 and contains only the tested fixes from 2.9.3.
* **Chat during a call and in the house conference never reached the others.** The card sends the unused field empty (image with text, text with a photo) and Home Assistant rejected such messages, so you only saw your own. Text, photos and quick replies now arrive.
* If a chat message is still rejected, it shows "Not delivered" instead of pretending it arrived.

---

## [2.9.3] - 2026-12-01

### 🐛 Fixes
* **Calls between two Home Assistant instances only ring free stations.** A call from the partner also rang stations that were busy or in quiet mode, and they kept ringing when the partner hung up before anyone answered. Every ringing station now remembers the caller: hanging up, declining or answering elsewhere stops the ringing everywhere. If no station is free, the caller hears "busy" at once.
* If one station declines a partner call, the others keep ringing instead of the whole call being dropped.
* **Late clicks no longer disturb a running call.** A late "decline" after a ring-all call, an "accept" after the caller hung up or a stale "hang up" could end another call or accept a dead one. Home Assistant now checks this.
* **House conference with three or more stations:** the first station sometimes missed one participant's picture because the video stream was overwritten. Short Wi-Fi hiccups no longer drop anyone from the conference at once, and rejoining no longer removes the new connection.
* When another station answers a ring-all call, the card fully releases audio, transcription and the connection. If connecting fails while answering, the card hangs up cleanly instead of staying stuck in the call.

---

## [2.9.2] - 2026-12-01

### 🐛 Fixes
* **Listen only instead of an error without microphone or camera.** When Home Assistant is opened without HTTPS (e.g. `http://192.168.x.x:8123`) the browser does not allow microphone and camera, and joining the house conference failed with "navigator.mediaDevices is undefined". The station now joins anyway, shows the others' sound and picture and explains in a notice why it cannot send and what helps (HTTPS or the Companion app). The same applies to blocked permissions and missing microphones.
* If only the camera is missing or busy, the call continues with sound.
* The station list warns up front when the page is opened without HTTPS; the microphone test explains the reason.

---

## [2.9.1] - 2026-12-01

### 🐛 Fixes
* **A call or house conference stayed open when leaving the view.** The card neither hung up nor signed off when it was removed, so the other station stayed "in call" with disabled buttons and the conference kept showing participants. The card now hangs up or leaves the conference, and the station signs off.
* When a station reloads without saying goodbye (crash, page reload), Home Assistant cleans up the old call or conference when it registers again.

---

## [2.9.0] - 2026-12-01

### 🎙️ Transcription through Home Assistant
* **Live call captions through Home Assistant speech-to-text** (e.g. Home Assistant Cloud, Whisper or any other STT integration) instead of only the browser's speech recognition. Captions now work in Firefox, in the Companion app, on wall tablets and without Google servers.
* The card detects speech itself (adaptive voice activity detection that follows the noise level), sends each sentence as 16 kHz audio over the existing Home Assistant connection and shows a grey live line until the text arrives. Sentences always appear in the order they were spoken.
* Nothing is sent while muted. A sentence still running when you mute is transcribed up to that point.
* If Home Assistant speech-to-text is not available (no engine, repeated errors) the card switches to the browser automatically. A small status chip shows what is transcribing and whether there are problems.
* **Voice messages in Telegram, WhatsApp, Signal and Matrix are transcribed:** the text appears below the message. Incoming voice messages are transcribed automatically (can be turned off); everything else has a *📝 Text* button. Long messages are split at pauses so recordings of several minutes come through completely. Transcripts are cached and created only once.
* New options step **Transcription**: caption mode (automatic / Home Assistant / browser / off), speech-to-text engine, language and automatic transcription. By default ChatAssistant uses the engine and language of the Assist pipeline.
* Card option `transcription: auto | ha | browser | off`.
* New service **`chatassistant.transcribe`** (with response): transcribes an audio file or a voice message from a chat, e.g. for automations.

### 🐛 Fixes
* Captions: interim results now replace the live line instead of filling the history. At most four lines; old ones disappear after 15 seconds.
* Captions: browser recognition restarted in an endless loop after errors and kept running while muted. It now waits between restarts, stops cleanly on mute and says clearly when the microphone is denied.
* Captions in the remote room: interim results are no longer sent to the server, only finished sentences. These now also reach the AI summary.
* Caption texts are limited to 1000 characters and escaped.
* Conference: captions show the station's name instead of its ID.

---

## [2.8.1] - 2026-12-01

### 🔧 Card ships with the integration
* The integration now serves its card from `custom_components/chatassistant/cards/` and loads it on every page by itself. Marketplace installs need no dashboard resource and no files in `www/` any more, and updates bring the matching card along automatically.
* The header icon is served by the integration as well.
* README: installation via the Marketplace with the correct repository URL and an *Open in the Marketplace* button; manual installation from the release ZIP; note for upgrading from a manual card setup.

---

## [2.8.0] - 2026-11-30

### ✨ New: Matrix in the `💬 Chats` tab
* New messenger module **🟩 Matrix** for any homeserver (matrix.org or your own). Log in from the options with password or access token; the server address is discovered through `.well-known`. No extra app and no new dependency.
* Chat list with unread counters, history with paging, live messages, read receipts of others (✓✓), read state synced with Element & co.
* Send and receive photos, videos, files and voice messages, replies with quote, server-side search (with jump to the hit).
* Invitations show up at the top of the list; opening one accepts it. ✏️ starts a direct chat with a Matrix ID; with several messengers offering this, the card asks which one first.
* Rooms of bridges (Discord, Slack, IRC …) work like normal chats.
* 🔒 End-to-end encrypted rooms are shown with a lock but cannot be read; sending into them is blocked.

---

## [2.7.0] - 2026-11-30

### 🔒 Safer and more reliable remote connection
* **TURN with expiry:** New field "TURN shared secret" in the options (remote connection). With a secret (coturn `use-auth-secret`) every user gets their own TURN credentials that expire after 12 hours; username and password are no longer handed to the dashboard. Without a secret nothing changes.
* **Asymmetric mode (CGNAT):** The reachable side now notices that the partner polls it and queues call signals for it right away, instead of first trying a delivery that runs into a 12-second timeout. The partner shows up as a station even without a partner URL and counts as reachable. If the partner answers with an HTTP error (e.g. 502/530 from Cloudflare or Nabu Casa), the signal is buffered like on a network error.
* Connection type and sender URL from the partner are validated; unknown values are dropped.

### 🧹 Cleanup
* Removed unused imports and variables, replaced silent `except: pass` with targeted handling and logging.
* Removed unused card modules (`cards/modules`).
* `sync_to_ha.sh` finds the repo and config folder on its own and also works on network drives (`rsync --inplace`).

---

## [2.6.1] - 2026-11-30

### 🔧 Telegram ready for Home Assistant 2026.12
* Messages and visitor photos to Telegram now use `chat_id` instead of `target`. Home Assistant 2026.12 removes `target` from `telegram_bot`; without this change no message would arrive there, and the error would only show as a warning in the log. `chat_id` already works with current versions.

---

## [2.6.0] - 2026-11-30

### ✨ New: photos, voice messages, replies and search in the `💬 Chats` tab
For Telegram, WhatsApp and Signal alike:
* **📎 Send photos, videos and files** (up to 15 MB), also by pasting (Ctrl+V); the typed text becomes the caption.
* **🎤 Record voice messages:** with an empty input ➤ turns into a microphone (max. 5 minutes, 🗑️ discards). The recording is converted with ffmpeg to the messenger's format (Opus/Ogg for Telegram and WhatsApp, AAC for Signal) and shows up there as a real voice message with duration. Without ffmpeg it is sent as an audio file.
* **Play received voice messages, audio and videos** (▶) and **download files** (⬇, with name and size).
* **↩ Reply** to a message (button next to it, double-click on desktop); quotes are shown and jump to the original message when tapped, loading older messages if needed.
* **🔍 Search the history** of a chat with highlighted hits; a hit jumps to that point, "↓ Latest" goes back. Telegram searches on the server, WhatsApp the last 1000 messages, Signal the local history.
* Signal: sent photos and files stay visible (local copy of the last 200 in `.storage/chatassistant.signal_media`), quotes are recognised on receive too.

### 🔒 Security
* Attachments are shown inline only as image, audio or video; everything else (e.g. HTML files) is a download only, with `nosniff` and a sandbox CSP. Upload and media are admin-only.

---

## [2.5.1] - 2026-11-24

### 🐛 Fixes (Telegram in the Chats tab)
* **Link previews** were treated as photos (preview image shown like a picture) or as "📎 Attachment". They now appear as a link card with site, title, description and image below the text.
* **Hidden links** ("click here" with a URL behind it) are clickable now; only http(s) and mailto links are allowed.
* **Pictures sent as files** (uncompressed JPEG/PNG/WebP) are shown as images instead of "📎 File".
* Plain URLs no longer swallow trailing punctuation such as `).` or `,`.
* A photo that cannot be loaded shows "📷 Photo not available" instead of an empty frame.

---

## [2.5.0] - 2026-11-24

### ✨ New: Signal module
* **Signal in the `💬 Chats` tab:** chat list, history, photos, read receipts (✓✓ when read), sending, group chats; messages from a linked phone and "read on the phone" are synced.
* **Register a new number right in the options** (captcha from signalcaptchas.org, code by SMS or call, profile name, optional Signal PIN) – no phone app needed. Alternatively **link to the phone** by QR code in the Chats tab.
* **✏️ New chat** button: start a chat with any phone number that uses Signal (checked before).
* Signal keeps no server history, so ChatAssistant stores the chats locally (`.storage/chatassistant.signal_history`, 500 messages per chat). Disappearing messages are deleted here too; view-once media is not stored.
* **Signal app for Home Assistant** in `addon/signal` (signal-cli-rest-api 0.102, json-rpc mode, port closed, account data in the app data).

---

## [2.4.0] - 2026-11-24

### ✨ New: WhatsApp module
* **WhatsApp as a linked device** (like WhatsApp Web) in the `💬 Chats` tab: chat list with unread counters, history, photos, read receipts per message, sending, read sync with the phone.
* Connects to the local **WAHA** gateway (GOWS engine, no browser); events arrive live over WAHA's websocket and reconnect automatically.
* **Pairing in the card:** while WhatsApp is not linked, the Chats tab shows the QR code (renewed automatically) – scan it under *Linked devices* on the phone.
* Options menu: new item **🟢 Messenger: WhatsApp** (address, API key, connection test, log out).
* **WAHA app for Home Assistant** in `addon/waha`: API key from the app options, port closed by default, session stored in the app data (included in backups).

### 🧹 Other
* Messenger interface supports text message ids and cursors (needed for WhatsApp); the media endpoint accepts WhatsApp ids.

---

## [2.3.0] - 2026-11-24

### ✨ New: messenger modules – chats like in the app
* **New `💬 Chats` tab** in the card: chat list with unread counters, pinned and muted chats, search, conversation history with day separators, photos and stickers, read receipts (✓/✓✓), links, loading older messages by scrolling up, and sending. Two-pane layout on wide screens; unread total in the tab label.
* **Telegram module with your own account** (official Telegram API via Telethon, not a bot): log in from the options with API ID, API hash, phone number, login code and optional cloud password. Messages from your phone appear live, reading on the phone clears the counter, reading here marks the chat read everywhere.
* **Every messenger is a module** that can be switched on and off; the options are now a menu (calls/remote access, Telegram).
* Chats and photos are available to **administrators only** (websocket commands and the media endpoint).

### 🧹 Other
* Options keep the other sections when one section is saved.
* `strings.json` options are now in English (source language); new texts in German and English.

---

## [2.2.0] - 2026-11-24

### 🔒 Security & privacy
* **Visitor snapshots are private:** stored in `/config/chatassistant/snapshots/` with random file names and served only to logged-in users via `/api/chatassistant/snapshot/…` (the card uses signed links). Existing photos are moved out of the public `www` folder on start-up. Base64 is validated and limited to 5 MB.
* **No script injection in the card:** one escape function for text and attributes (including quotes); images are only shown from inline JPEG/PNG/WebP data or the snapshot endpoint. Covers chat, subtitles, station list and room/remote messages.
* **Remote endpoint hardened:** disabled when remote pairing is off, wrong secrets count towards Home Assistant's IP ban, secrets shorter than 12 characters are refused, non-string secrets no longer cause a 500, and incoming names/texts/images are validated.
* **Stations belong to their connection:** websocket commands may only act for a station registered on the same connection; a closing old tab no longer removes a newer registration.

### 🐛 Fixes
* **Stations could never register:** the register command called a non-existent `connection.on_close`; the disconnect callback now uses the connection's subscription cleanup.
* **House conference connects:** card and server agree on `peers` / `participants`; the joining station calls everyone already in the conference.
* **ICE candidates are buffered** until the peer and its remote description exist; ring-all calls switch to the station that answered.
* **Ring-all calls end cleanly:** hanging up releases every ringing station; unanswered calls end after 45 s; finished sessions are removed; the Telegram `/ca_end` button works.
* **Card lifecycle:** camera, sockets, ringtone and the subscription are released when the card is removed; after a Home Assistant restart the station registers again automatically.
* **Room client** no longer loops reconnecting after `disconnect()`.
* **No runtime module reloads** (blocking, swallowed errors); websocket commands, views and services are registered once.

### 🧹 Standards
* Service actions with schemas, registered in `async_setup`; `chatassistant.call` now asks a dashboard station to dial; unknown stations raise a translated `ServiceValidationError`.
* Manifest: correct code owner and URLs, `dependencies` / `after_dependencies`; device shows the real integration version; ringing sensor no longer uses the connectivity device class; summary sensor is unknown instead of a German placeholder and its transcript is not recorded; no message contents in logs; no unprompted import flow.

---

## [2.1.1] - 2026-11-24

### 🐛 Fixes (code review of v2.1.0)
* **Saving options no longer drops connected dashboards:** a config entry reload now keeps local stations, sessions and conferences (dashboards register only once per connection); only the remote partner station is rebuilt.
* **Asymmetric poll loop no longer delays Home Assistant start-up:** it now runs as a background task.
* **No more log flood when the partner is offline:** failed polls log one warning when the partner goes offline and one info line when it is back.
* **Bounded signal buffer for polling partners:** only used with asymmetric mode, at most 100 signals, expiring after 30 s, pings are not buffered, and a call's pending signals are dropped when it ends or is rejected.
* **Secrets masked in the options dialog:** shared secret, Cloudflare client secret and TURN password use password fields.
* **Provider selection translated:** dropdown with readable labels instead of raw values.
* Unload no longer swallows errors silently; card cache buster bumped (the tile card change after the v2.1.0 tag is now part of a version).

---

## [2.1.0] - 2026-11-24

### 🌐 Multi-Provider Remote Federation & TURN Relay Fallback
* **Multi-Provider Remote Intercom (Nabu Casa, Cloudflare Tunnels, Tailscale & Custom):**
  * Flexible inter-instance connection across disparate network architectures.
  * Supports official Nabu Casa Cloud Remote UI, Cloudflare Tunnels (including Cloudflare Zero Trust Service Token authentication via `CF-Access-Client-Id` and `CF-Access-Client-Secret` headers to bypass access protection gates), and Tailscale Funnel / MagicDNS (`.ts.net` or `100.x.y.z`).
  * Automatic interface and provider detection in `ConfigFlow` and `OptionsFlow` recommending optimal paths based on `external_url` and cloud connectivity.
* **Configurable STUN/TURN Relay Server Fallback:**
  * Optional configuration of custom TURN relay server credentials (`turn_server`, `turn_username`, `turn_password`) to guarantee traversal across symmetric NAT, CGNAT, and restrictive mobile or corporate firewalls.
  * Dynamic ICE server delivery to the client Lovelace card (`WebRTCManager`), routing audio and video streams through the TURN relay when direct P2P connections are blocked.
* **Asymmetric Reverse Signaling Mode (`asymmetric_reverse`):**
  * Resilient signaling handshake for instances operating behind strict CGNAT without public inbound ports, reverse proxy, or tunnels.
  * Background polling worker (`poll_signals`) pulling queued offers, answers, and candidates from the reachable remote instance.
* **Frontend Provider Badging (`chatassistant-card.js`):**
  * Dynamic station badges in the station list identifying the connection provider:
    * `🌐 Nabu Casa`
    * `☁️ Cloudflare`
    * `🛡️ Tailscale`
    * `🔗 Remote`
* **Clean Lifecycle Management & Unload Safety:**
  * `async_unload_entry` completely terminates background polling tasks (`_asymmetric_poll_task`), unregisters messenger listeners, and cleans up active stations.
* **Full Backward Compatibility:**
  * Multi-Party House Conference (`v2.0.0`), 1:1 P2P direct calls, Anonymous Room-Codes, Doorbell snapshot archiving, AI call summaries, and Messenger bridges remain 100% operational.

---

## [2.0.2] - 2026-11-24

### 🐛 Fixes
* **Options dialog works again:** the options flow no longer assigns `self.config_entry` (read-only property in current Home Assistant), which made "Configure" fail for remote, Telegram, WhatsApp, Signal and AI settings.
* **Stations can register again:** `chatassistant/register` now accepts the `dnd` field the card has been sending since v1.4.0 and passes it on; before, the card's registration was rejected and no station appeared.
* **Telegram door button hardened:** the `/ca_door` inline button only fires `chatassistant_door_unlock_requested` when a `telegram_chat_id` is configured; the event now carries `chat_id` and `user_id` so automations can check the sender.
* README installation snippet now references the current card version.

---

## [2.0.1] - 2026-11-24

### 🎨 Branding
* **Integration logo now visible in Home Assistant:** added `icon.png`, `icon@2x.png`, `logo.png` and `logo@2x.png` to `custom_components/chatassistant/brand/` (and `brand/`). Home Assistant only reads PNG files for local custom-integration brands, so the previous SVG-only folder showed no logo.

---

## [2.0.0] - 2026-11-23

### 👥 Multi-Party Intercom Conference (WebRTC Mesh & Multi-Video Grid)
* **WebRTC Full-Mesh House Conference:**
  * Multi-station group video and audio conference supporting 3+ wall tablets, smartphones, and dashboards simultaneously without external SFU or media servers.
  * Every station shares its single local camera/microphone media stream (`_localStream`) seamlessly across individual DTLS-SRTP E2EE peer connections with all conference participants.
* **Dynamic Responsive Multi-Video Grid:**
  * Adaptive CSS grid layout in `chatassistant-card.js` scaling fluidly based on active participant count:
    * 1 participant: 1x1 full-stage
    * 2 participants: 1x2 dual-column layout (responsive wrap on mobile screens)
    * 3–4 participants: 2x2 grid
    * 5–6 participants: 3x2 wide grid
  * Each participant features a sleek Pro Card tile (`.conf-tile`) with live video, station badges (`📍 Name`), and speaker indicators.
* **1-Click Conference Action Banner ("Hauskonferenz"):**
  * Prominent Pro Card action banner in the stations tab (`👥 Hauskonferenz`) displaying live participant counts (`🟢 X station(s) active`) and animated pulse indicators (`pulse-green`).
  * 1-click start or join without manual dialing.
* **Conference Signaling & WebSocket Protocol:**
  * New WebSocket commands: `chatassistant/conference_join`, `chatassistant/conference_leave`, and `chatassistant/get_conferences`.
  * Real-time participant state dispatching (`conference_peer_joined`, `conference_peer_left`, `conference_state_updated`).
  * Automatic multi-party broadcast of in-call chat messages and live transcriptions to all conference participants.
* **Full Backward Compatibility:**
  * 1:1 P2P direct calls, Anonymous Room-Codes, Doorbell snapshot archiving, AI summaries, and Messenger bridges remain 100% operational.

---

## [1.8.0] - 2026-11-23

### ✨ AI Conversation Summary via Home Assistant Assist & LLMs (P4)
* **Automatic AI Analysis of Calls & Voicemails:**
  * When a call ends or is rejected with a spoken message, ChatAssistant analyzes the recorded speech transcript via `conversation.process` to generate a concise 1–2 sentence summary.
  * Fully compatible with all configured conversation agents in Home Assistant (HA Assist, Google AI / Gemini, Anthropic Claude, Ollama, OpenRouter).
* **New Entity `sensor.chatassistant_last_call_summary`:**
  * Exposes the AI summary as sensor state with comprehensive metadata (`caller`, `transcript`, `agent_used`, `timestamp`) in attributes.
* **Pro Card Callout in Call History (`📜 History`):**
  * Calls with voice messages render a stylish, gradient-accented callout box (`✨ KI-Zusammenfassung`) directly beneath the call record.
* **Multi-Channel Summary Dispatch:**
  * Summaries are automatically mirrored to enabled messenger bridges (Telegram, WhatsApp, Signal) and mobile app notifications.
* **New Service `chatassistant.generate_summary`:**
  * Enables automations to generate AI summaries on demand for any text transcript.

---

## [1.7.0] - 2026-11-23

### 💬 Universal Messenger Bridges: WhatsApp & Signal (Bi-directional) (P2)
* **WhatsApp Chat Bridge:**
  * Seamless integration with Home Assistant WhatsApp services (`notify.whatsapp` or custom service).
  * Configurable recipient phone number and automated visitor doorbell snapshot delivery.
  * Inbound WhatsApp texts relayed live into the in-call chat drawer with an emerald `🟢 WhatsApp` Pro badge.
  * Outbound responses drafted in the chat drawer mirrored out to WhatsApp.
* **Signal Chat Bridge:**
  * E2EE messaging via Signal-CLI (`notify.signal` or custom service).
  * Configurable recipient phone number or group ID with automated doorbell photo delivery.
  * Inbound Signal texts displayed with a sleek signal-blue `🔵 Signal` Pro badge in the drawer.
  * Outbound responses mirrored to the Signal recipient.
* **New Service `chatassistant.send_broadcast_message`:**
  * Allows automations, scripts, or external webhook gateways to inject messages directly into active in-call drawers across all wall stations with platform badges (`whatsapp`, `signal`, `telegram`, `system`).
* **Enhanced Pro Card Drawer Badging:**
  * Sleek pill badges for all messenger platforms conforming to Pro Cards and Bubble Card styling guidelines.

---

## [1.6.0] - 2026-11-23

### ✈️ Telegram Chat Bridge (Bi-directional) (P1)
* **Native Home Assistant Telegram Integration:** Leverages the official `telegram_bot` service infrastructure without external gateways.
* **Visitor Snapshot Delivery with Interactive Inline Actions:** When a visitor rings or a snapshot is archived, ChatAssistant sends the photo via Telegram (`telegram_bot.send_photo`) featuring actionable inline buttons:
  * `[📦 Drop package]` – Instantly instructs courier through TTS.
  * `[⏳ Be right there]` – Informs visitor to wait.
  * `[🔓 Unlock door]` – Triggers configured door strike entity.
  * `[🚫 Hang up]` – Terminates call.
* **Bi-directional Text Messaging:** Incoming text from Telegram (`telegram_text`) is relayed in real time to all active intercom stations with a distinct blue `✈️ Telegram` badge. Chat drawer messages are mirrored to the Telegram chat.

### 🎨 WashData & Bubble Card Pro Layout System (P1)
* **Modular Card Layouts:** Selectable layout mode via card configuration `layout: 'tile' | 'detail' | 'panel'`.
* **Compact Tile Mode (`tile`):**
  * Tailored for modern Home Assistant grid dashboards in the aesthetic of `ha_washdata` and `custom:bubble-card`.
  * Slim, single-row tile featuring dynamic status avatar, online station metrics, 1-click DND toggle, call button, and history counter.
  * 1-Click Expansion: Tapping `⛶` reveals the full intercom console directly in place, with a quick `✕ Close` button to minimize back to tile mode.
* **Call Auto-Expansion:** Incoming calls expand the tile view into the full video intercom stage.

---

## [1.5.0] - 2026-11-23

### 📸 Visitor Snapshot Archive & Call History (P2)
* **Automatic Visitor Snapshot:** During video calls, a high-resolution snapshot frame of the visitor is captured automatically from the live WebRTC video feed.
* **Manual Snapshot Action Button:** Dedicated `📸` action button in the in-call bottom toolbar to take spontaneous snapshots with instant confirmation toast.
* **100% Local GDPR-Compliant Storage:** Snapshots are securely written to `/config/www/chatassistant/history/` via WebSocket endpoint `chatassistant/save_snapshot`, accessible at `/local/chatassistant/history/`.
* **Automatic Rolling Pruner:** Automatically limits local snapshot archive to 50 photos, discarding the oldest files to prevent storage bloat.
* **Interactive History Thumbnails:** The `📜 History` tab displays interactive thumbnails with hover-zoom and magnifier badges for every entry with an image.
* **Fullscreen Lightbox Modal Viewer:** Clicking the preview opens a modal with high-res photo, caller name, timestamp, duration, status, JPEG download (`⬇️ Save`), and delete action (`🗑️ Delete`).

---

## [1.4.2] - 2026-11-23

### 🐛 Bugfix Release
* **Fixed WebSocket Imports:** Restored missing `config_validation` import in `websocket.py`.
* **Fixed Options Parser:** Resolved argument count in `session_manager.py` when retrieving `notify_service`.

---

## [1.4.1] - 2026-11-23

### 🚀 GitHub Actions Release Automation & HACS Asset Packaging
* **Automated Release Workflow:** Added `.github/workflows/release.yml` to automatically publish GitHub Releases upon git tag push.
* **HACS Compliant ZIP Packaging:** Automatic packaging and attachment of `chatassistant.zip` release asset for seamless HACS installs and updates.
* **Synchronized Versions:** Consistent validation across integration manifest, lovelace resources, and Git tags.

---

## [1.4.0] - 2026-11-23

### 🌙 Do Not Disturb (DND) & Sleep Mode (P3)
* **1-Click DND Toggle in Header:** Instantly silence wall tablets and laptops directly via the card header.
* **Silent Incoming Calls:** Incoming call chimes are suppressed to prevent waking sleeping children or interrupting meetings.
* **DND Presence Indicator:** Stations in DND mode are marked with a distinct purple `🌙 Sleep Mode` badge across all stations.
* **Exclusion from Broadcasts:** Broadcast hunting calls (`Call All Stations`) automatically bypass stations in DND mode.
* **Dedicated Service:** `chatassistant.set_dnd` allows automated time-based schedules (e.g. night mode from 22:00 to 07:00).

### 📱 Mobile Companion Push Notifications (Actionable) (P2)
* **Real-time Mobile Alerts:** Forwards incoming calls to the Home Assistant Companion App using configurable `notify_service`.
* **Actionable Notification Buttons:** Direct action buttons in the phone lockscreen notification:
  * `[📹 Open Call]` (deep links directly into ChatAssistant dashboard)
  * `[📦 Drop Package]` (sends immediate canned response)
  * `[🚫 Decline]`
* **Automatic Dismissal:** Active notifications are automatically cleared once the call is claimed or ended.

### 🎛️ Audio DSP Calibration & 4-Second Loopback Test (P3)
* **Granular WebRTC Audio Constraints:** Toggle Acoustic Echo Cancellation (AEC), Noise Suppression, and Auto Gain Control (AGC).
* **Instant 4-Second Loopback Probe:** Records 4 seconds of microphone input and plays it back immediately to test voice quality.
* **Service Definitions (`services.yaml`):** Formal service schemas registered for Developer Tools and Automations.

---

## [1.3.0] - 2026-11-23

### 🔐 Anonymous P2P Room & Magic Invite Token (No Nabu Casa URL Needed)
* **Privacy-Preserving Remote Intercom:** Connect to friends and family without sharing personal Nabu Casa URLs, DuckDNS domains, or public IP addresses.
* **Global Anonymous WebRTC Signaling Broker:** Utilizes the global, secure WebRTC broker `0.peerjs.com` directly from the Lovelace card frontend.
* **Secret Room-Code Pairing:** Both parties enter the same room code (e.g. `secret-chat-2026` or a randomly generated `ca-7x4k9m`).
* **1-Click Magic Invite Copy:** Copies a pre-formatted invite text for messengers (WhatsApp, Signal, Telegram) with room ID and peer roles.
* **Role Switcher:** Dynamic `🔄 Switch Role` button resolves collisions if both parties join under the same default role.
* **Automated Partner Presence:** Continuous heartbeats and PING/PONG handshakes verify partner online status in real-time.
* **Full Feature Parity in Rooms:** Crystal-clear audio, HD video, live transcription subtitles, in-call chat, snapshots, and canned quick replies.
* **Dual Configuration Support:** Configure room codes either system-wide in Integration Options or directly in the card's interactive room modal.

---

## [1.2.0] - 2026-11-23

### 🚪 Door Strike & Quick Actions (P1)
* **In-Call Door Unlock:** Quick action button (`🔓`) in active call toolbar to trigger configured `lock.*`, `switch.*`, or `button.*` entities without leaving the video stream.
* **Visual Confirmation:** Animated overlay banner confirming unlock events.

### ⚡ Pre-Recorded Quick Replies (P1)
* **1-Click Canned Responses:** Selectable chips in the incoming call modal (📦 *Drop package*, ⏳ *Coming right down*, 🚫 *Later*) for couriers and visitors.
* **Instant Relay:** Canned messages are transmitted to the caller followed by clean call termination.

### 📢 Simultaneous Ringing & Call Hunting (P1)
* **House-Wide Broadcast:** `📢 Call All Stations` button rings all idle tablets simultaneously.
* **First-to-Answer Handshake:** First station to accept claims the call (`call_claimed_by_peer`); others stop ringing immediately.

### 📜 Call History & History Tab (P2)
* **Persistent Call Log:** Dedicated `📜 History` tab displaying past calls (Connected, Missed, Rejected, Quick Reply) with timestamps and durations.
* **Clear History:** 1-click purge button for stored call records.

---

## [1.1.0] - 2026-11-23

### 🌐 Remote Federation & Nabu Casa Cloud
* **Global Remote Federation:** Connect two separate Home Assistant instances directly via Nabu Casa Cloud without router port-forwarding.
* **Secure Signaling Endpoint:** Added `/api/chatassistant/remote_signal` HTTP view to route call offers, ICE candidates, transcriptions, and chat messages via HTTPS.
* **Pre-Shared Key Authentication (PSK):** Constant-time cryptographic digest verification prevents unauthorized signaling and timing attacks.
* **Automatic Nabu Casa URL Detection:** Own cloud URL is auto-discovered and displayed with a one-click copy button on the card.
* **STUN Server Expansion:** Added Google and Cloudflare STUN servers (`stun:stun.l.google.com:19302`, `stun:stun.cloudflare.com:3478`) for resilient NAT traversal.
* **Options Flow & UI Configuration:** Added interactive Options Flow under *Settings → Devices & Services → ChatAssistant → Configure*.
* **Live Connection Ping:** Added `chatassistant/ping_remote` WebSocket command and card button for instant partner status checks.

---

## [1.0.1] - 2026-11-23

### 🎨 Design & Branding
* **Vector Logo & Assets:** Added official vector graphics (`logo.svg`, `icon.svg`) across documentation and branding assets.
* **Card Header Branding:** Incorporated ChatAssistant icon into the Lovelace card header.
* **Auto-Import Flow:** Initialized automatic config entry import.

---

## [1.0.0] - 2026-11-23

### 🎉 Initial Release
* **🔒 End-to-End Encryption (E2EE):** WebRTC media with hardware-grade DTLS-SRTP encryption.
* **🤝 Mutual Consent:** Recipient must approve camera and microphone activation before streaming begins.
* **🎥 HD Video & Duplex Audio:** High-definition video with floating local camera preview and noise suppression.
* **🎙️ Live Transcription:** Real-time subtitle overlay for spoken dialogue.
* **💬 Text & Media Chat:** In-call drawer for instant messages and photo snapshots.
* **📊 Home Assistant Entities:** Sensors and binary sensors for call state and station monitoring.
