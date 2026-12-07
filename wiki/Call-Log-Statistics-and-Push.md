🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Anrufbuch-Statistik-und-Push)

Household call log, statistics tab, optional messenger counter, mobile push notifications with reply buttons, Echo announcements, and quiet mode.

## 1. Call Log & "Statistik" Tab (since v2.22.0)

<div align="center">
  <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/ha_statistik.png" alt="Statistics Tab in Home Assistant" width="760">
</div>

* **Stored centrally in Home Assistant:** Every call (intercom, ring-all, house conference, friends, room code, landline) is logged with participants, ring/talk duration, and status (answered, missed, declined) in `.storage/chatassistant.call_log` (max **10,000 records**).
* **Consistent across all devices:** The **Anrufe** tab stays identical across every tablet, phone, and browser; existing browser histories are migrated once automatically.
* **Retention & visibility:** Configure under *Configure → Call log & statistics* (default retention: **365 days**, `0` = keep forever; visibility: *Own calls only* or *All household calls* — administrators always see everything with an *Me / Household* toggle).
* **Statistik tab:** Talk time vs. previous period, call counts, missed calls, answer rate, top contacts ranking (with call button), daily/monthly charts, weekday × hour heatmap, call types, devices, records, and "not talked for a while" (> 14 days). Can be hidden per device in **⚙️ Settings**.

## 2. Messenger Counter & Statistics Sensors (since v2.23.0)

Under *Configure → Call log & statistics*, two optional features can be enabled (both off by default):

* **Count messenger messages:** Counts received and sent messages per chat and day across all five messenger modules from the moment it is switched on. Only numbers and chat names are stored — **never message text** (`.storage/chatassistant.message_stats`). Visible to administrators in the **Statistik** tab.
* **Statistics sensors:** Exposes *Talk time today*, *Talk time this month*, *Calls today*, *Missed calls today* (`last_caller` attribute), and — when the counter is enabled — *Messages today* (`received`, `sent`) on the hub device. Daily sensors reset at midnight.

## 3. Mobile Push with Reply Buttons (since v2.25.0)

Under *Configure → 📱 Push to phones*:
* **Targets (`push_targets`):** Select one or more Companion app devices.
* **Target called user (`push_own_user_only`):** Enabled by default — ringing a station associated with a Home Assistant user only notifies that user's phones. Wall tablets without a logged-in user and ring-all calls notify all selected phones. Works for partner, friend, and landline calls too.
* **Reply buttons (`push_replies`):** Up to **10 quick replies** (max 60 characters each; defaults: *Geht gerade nicht*, *Bin einkaufen*, *Bin unterwegs*, *Rufe gleich zurück*).
  * Tapping the notification opens ChatAssistant.
  * Tapping a quick reply sends `⚡ Schnellantwort: …` into the caller's chat and declines the call (recorded as *declined* in the call log).
  * **Reply …** lets you type a custom message.
  * **Android vs. iOS:** Android shows at most **3 action buttons** (first quick reply, *Reply …*, *Decline*); on **iOS**, long-pressing the notification reveals up to 6 quick replies + text reply + decline.
* **Missed call:** When answered elsewhere, the push dismisses automatically. If unanswered, it updates to *"Missed call from …"* with a **Call back** button (requires the call log to be enabled).

## 4. Quiet Mode & Timed DND (since v2.31.0)

* **Quiet mode (`⚙️ → Quiet`):** Calls still arrive visually on screen and can be answered, but **without ringtone**, **without Echo announcement**, and with a **silent push** (iOS `interruption-level: passive`, Android low-importance channel *"ChatAssistant lautlos"*).
  * During a ring-all call, the Echo announcement is only skipped if **all** target stations are quiet.
  * Durations: `1h`, `8h`, `until 7 am` (`morning`), `until turned off` (`always`). Persists across restarts (`.storage/chatassistant.quiet`).
  * Each local station gets a `switch.chatassistant_hub_<station>_quiet` entity and supports `chatassistant.set_quiet` even while offline.
* **Do Not Disturb (DND):** Actively declines calls and excludes the station from ring-all — now also supports timed durations (`1h`, `8h`, `morning`, `always`) in *⚙️ → Do Not Disturb*.

## 5. Echo Announcements (since v2.13.0)

Under *Configure → 📢 Echo announcements & user names* (requires **Alexa Media Player**):
* Pick one or more Echo `media_player` entities.
* Customize templates separately for **calls** and **house conferences** using `{anrufer}`, `{ziel}`, and `{art}` (*„Anruf“* or *„Videoanruf“*).
* **Quiet hours:** Optional time window (may cross midnight, e.g., `22:00` to `07:00`) during which no Echo announcements play.
