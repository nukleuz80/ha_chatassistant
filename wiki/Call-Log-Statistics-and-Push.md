🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Anrufbuch-Statistik-und-Push)

Household call log, statistics tab, optional messenger counter, mobile push notifications with reply buttons, Echo announcements, and quiet mode.

## 1. Call Log & "Statistik" Tab

* **Stored centrally in Home Assistant:** Every call (intercom, ring-all, house conference, friends, room code, landline) is logged with participants, ring/talk duration, and status (answered, missed, declined) in `.storage/chatassistant.call_log` (max **10,000 records**).
* **Consistent across all devices:** The **Calls** tab uses the central history and follows the visibility you choose. The card imports the history your account has in this browser once (up to 200 entries).
* **Several people using one browser:** The call list in the browser is separate for each Home Assistant account, so everyone only sees their own calls there. Older entries without an account are no longer shown. The history in Home Assistant still follows the visibility you set below.
* **Retention & visibility:** Configure under *Configure → 🔒 Privacy & statistics → Call log & statistics* (default retention: **90 days**, `0` = keep forever; visibility: *Own calls only* or *All household calls* — administrators always see everything with a *Me / Household* toggle). **Everyone in the household always sees landline calls**, even with *Own calls only*.
* **Statistics tab:** Talk time vs. previous period, call counts, missed calls, answer rate, top contacts ranking (with call button), daily/monthly charts, weekday × hour heatmap, call types, devices, records, and "not talked for a while" (> 14 days). Can be hidden per device in **⚙️ Settings**.
* **Baby monitor and noise guard:** The tab shows running time, starts, alarms per sound and outages. They are always counted, even without the call log. Only counts, device ID and device name are stored, for as long as the call log. Administrators see all devices, others only baby monitors they started themselves or may currently view. **Delete all saved entries now** also removes these counters.
* **Count from today:** After a confirmation, a button in the tab moves the start of your statistics to midnight today. This applies to calls, the messenger counter and the baby monitor, only for you and on all your devices. Older numbers, records and the comparison with the previous period disappear from the view. Nothing is deleted, and the call list and sensors stay unchanged. **Show everything again** undoes it.

## 2. Messenger Counter & Statistics Sensors

Under *Configure → 🔒 Privacy & statistics → Call log & statistics*, two optional features can be enabled (both off by default):

* **Count messenger messages:** Counts received and sent messages per chat and day across all five messenger modules from the moment it is switched on. Only numbers and chat names are stored — **never message text** (`.storage/chatassistant.message_stats`). Visible to administrators in the **Statistics** tab.
* **Statistics sensors:** Exposes *Talk time today*, *Talk time this month*, *Calls today*, *Missed calls today* (`last_caller` attribute), and — when the counter is enabled — *Messages today* (`received`, `sent`) on the hub device. Daily sensors reset at midnight.

## 3. Mobile Push with Reply Buttons

Under *Configure → 🔔 Notifications & announcements → 📱 Push to phones*:
* **Targets (`push_targets`):** Select one or more Companion app devices.
* **Target called user (`push_own_user_only`):** Enabled by default — ringing a station associated with a Home Assistant user only notifies that user's phones. Wall tablets without a logged-in user and ring-all calls notify all selected phones. Works for partner, friend, and landline calls too.
* **Reply buttons (`push_replies`):** Up to **10 quick replies** (max 60 characters each; defaults: *Can’t talk right now*, *Out shopping*, *On my way*, *I’ll call you right back*).
  * Tapping the notification opens ChatAssistant.
  * Tapping a quick reply sends `⚡ Schnellantwort: …` into the caller's chat and declines the call (recorded as *declined* in the call log).
  * **Reply …** lets you type a custom message.
  * **Android vs. iOS:** Android shows at most **3 action buttons** (first quick reply, *Reply …*, *Decline*); on **iOS**, long-pressing the notification reveals up to 6 quick replies + text reply + decline.
* **Missed call:** When answered elsewhere, the push dismisses automatically. If unanswered, it updates to *"Missed call from …"* with a **Call back** button (requires the call log to be enabled).

## 4. Quiet Mode & Timed DND

* **Quiet mode (`⚙️ → Quiet`):** Calls still arrive visually on screen and can be answered, but **without ringtone**, **without Echo announcement**, and with a **silent push** (iOS `interruption-level: passive`, Android low-importance channel *"ChatAssistant lautlos"*).
  * During a ring-all call, the Echo announcement is only skipped if **all** target stations are quiet.
  * Durations: `1h`, `8h`, `until 7 am` (`morning`), `until turned off` (`always`). Persists across restarts (`.storage/chatassistant.quiet`).
  * Each local station gets a `switch.chatassistant_hub_<station>_quiet` entity and supports `chatassistant.set_quiet` even while offline.
* **Do Not Disturb (DND):** Actively declines calls and excludes the station from ring-all — now also supports timed durations (`1h`, `8h`, `morning`, `always`) in *⚙️ → Do Not Disturb*.

## 5. Echo Announcements

Under *Configure → 🔔 Notifications & announcements → 📢 Echo announcements & user names* (requires **Alexa Media Player**):
* Pick one or more Echo `media_player` entities.
* Customize templates separately for **calls** and **house conferences** using `{anrufer}`, `{ziel}`, and `{art}` (*Call* or *Video call*).
* **Quiet hours:** Optional time window (may cross midnight, e.g., `22:00` to `07:00`) during which no Echo announcements play.

🧪 **Scheduled volume** is experimental and off by default. With the [default settings](Settings), the volume drops from 6 by one level each hour starting at 6 pm until it reaches 3. After each announcement ChatAssistant restores the previous volume. Under **Exceptions & Echo volume**, set a daytime level and minimum per Echo. You can keep audio calls, video calls, house conferences and Xplora messages at daytime volume independently. Quiet hours still apply.

## Troubleshoot

- **Call or statistic missing.** Check that the call log is enabled, that the call is still within retention and that your visibility settings include it. Message counters start when enabled.
- **No push or Echo announcement.** Check the target devices and selected events. Check the station's Quiet and Do Not Disturb modes and the configured announcement quiet hours. Send a test notification from Home Assistant if you need to verify the notification target.
- **Set presence separately.** The card can set presence per station and administrators can set it for the hub. See [presence selector](Entities-and-Storage#presence-selector) and [`chatassistant.set_presence`](Services-and-Events#chatassistantset_presence).
