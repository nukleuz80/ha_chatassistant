🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Xplora-Uhr)

Use the Xplora tab to message a connected watch and check the watch data available in Home Assistant.

## Set up

1. Install and connect [HA Xplora Watch](https://github.com/distante/ha-xplora-watch) 1.6.0 or later. Check that the watch appears in Home Assistant.
2. As an administrator, open **Xplora** in the ChatAssistant card. Select the watch and add its chat. If its message sensor is disabled, choose **Enable message sensor and add chat**. Wait for Home Assistant to load the sensor.
3. If there is exactly one watch with an active message sensor, its chat opens automatically for administrators. A saved selection takes priority.
4. To share the watch, go to **Settings → Devices & services → ChatAssistant → Configure → 💬 Messengers → Xplora sharing**. Select the watch under the correct account, then select the Home Assistant users. Sharing applies to that watch and works alongside Home Assistant permissions. Save an empty selection to revoke all additional access to this watch.

## Use the tab

- **Quick messages.** Tap **Quick messages** beside the input field. Selecting a phrase sends it and closes the picker without clearing your draft. Under **My quick messages**, add or delete up to ten phrases per watch. Your HA profile makes them available across devices. **Suggestions** also includes phrases from Xplora.
- **Media.** Select **Refresh** to fetch new messages. Pick an image for a JPEG preview, record a voice message or choose an audio file. The card converts audio to AMR and sends up to 15 seconds.
- **Unread messages.** The tab counts unread messages for your HA profile. Each watch shows its own count. A dot in the card header and a banner indicate new messages. Tap the banner to open the chat. It disappears after ten seconds.
- **Notifications.** Under **Notifications & announcements**, separately enable push with a chat link, reply action and protected image preview, or Echo announcements for text messages. Both are off by default and respect quiet hours.
- **Statistics.** Battery level, charging, reachability, steps and other readings come from the watch's enabled entities in Home Assistant. Battery readings older than two hours appear in grey with their age. A charging icon appears in the header while the watch charges. Tap a reading to open its entity details.
- **Watch controls.** Depending on the watch and your permissions, you can locate it, refresh its functions or check notifications. Reboot and shutdown are available to administrators.
- **Map.** Pick one of the past three days to see reported locations joined by a line. Enable the **Location History** sensor to select archived days as well. The most recent point pulses on today's map. The watch needs an active Xplora tracker and you need permission to read its history.
- **School times and reminders.** With a supported Xplora management account, you can view, add, edit and toggle schedules or alarms by day of the week. School times require the **Silents** sensor and reminders require the **Alarms** sensor. Both are off by default. As an administrator, choose **Switch on the sensor** on the corresponding tab. Changes from the Xplora app appear the next time the integration polls the watch.
- **Call.** First, have an administrator enter the watch’s phone number under **Configure → 💬 Messengers → Xplora sharing**. To call, choose the phone app on your device. The dialog keeps the number visible for manual dialing. Administrators can also choose any configured FRITZ!Box or SIP line. The call goes to the watch's SIM.
- **Direct link.** Append `?ca_tab=xplora` to the URL of your ChatAssistant view (or `&ca_tab=xplora` if it already has a query). The card opens the tab if your user has access.

## Arrival at home

Arrivals are off by default for each watch. As an administrator, open the watch's **Xplora** chat and expand **Arrival at home** below the message composer.

1. Choose an Echo for greetings and text. If you choose another speaker for a recording, the first configured Echo handles the greeting. Enter text or record a voice message. In Messenger, **⋯ → Use for arrival** opens a voice message as a draft in the Xplora tab. Check the selected watch before saving.
2. Optionally select a person, a time window, weekdays and an expiry date. No weekday selection means every day. Windows include the start and exclude the end. Overnight windows use the current local weekday. The expiry date is inclusive. **Nobody home** requires at least one configured person and a known state away from home for every person.
3. Save up to 20 items per watch and move them into playback order. **Test playback** plays one saved item on the selected device even when automatic playback is off. It ignores item conditions, respects quiet hours and keeps one-time items.
4. Turn on **Play on “Bin da” or arrival at home**. A new incoming “Bin da” text or the matching Xplora tracker changing from a known away state to home triggers playback. Signals within two minutes count as one arrival per watch.

Alexa Media Player greets the child before the first matching item. Playback follows list order and respects quiet hours and the volume schedule. For feedback and alerts when an Echo is unavailable, enable Xplora push and select the parents' phones. Only authorized users receive notifications. Anonymized notifications use generic wording.

Home Assistant stores text and the first 15 seconds of each recording locally. During playback Alexa receives the watch name and announcement text. The speaker must be able to reach the Home Assistant URL and play WAV audio. A random link is valid only for the current fetch. One-time items are removed after Alexa accepts the announcement or the speaker fetches the recording. Neither confirms audible playback. Failed items remain available. Delete expired or unwanted items in the list.

### On the way and arrival checks

Open **Arrival at home → Check arrival**. This option starts off for each watch and works independently of the greeting. Choose two different parent accounts with watch access. Enter an arrival time for each relevant weekday in the Home Assistant time zone. Leave days off blank. With **Skip school breaks and public holidays** and your **Bundesland**, checks are suspended on public holidays. For school breaks, also choose a calendar with all-day events. Enable the check and save.

- **On the way** – Match the text to the watch’s quick message. Both parents see the departure time in the watch chat. If you enter a travel time, they also see the estimated arrival. The check moves to the message time plus travel time plus a buffer (15 minutes by default). A travel time of 0 keeps the scheduled time. An optional Echo announces the name via Alexa only when someone is home and quiet hours are inactive.
- **Check-in** – If “Bin da” is missing when the buffer expires, Xplora sends the configurable question to the watch. If the tracker already shows home, only the parents receive an arrival note. After another 10 minutes without an arrival, both parents see the latest available location, battery and report time subject to their read permissions. With control permission, **Call** opens the existing calling options.
- **Outside the schedule** – On days off, during an active calendar event or after the daily deadline, the quick message starts only the maximum wait (60 minutes by default). There is no announcement or question to the watch. Both parents receive a notice if the child has yet to check in.
- **Arrived** – “Bin da” or the tracker returning home ends the check even during quiet hours. If parents already received a late notice, they get an all-clear.

Checks run every 30 seconds and resume from the saved stage after a restart. Home Assistant stores the last 20 personal notices per watch locally across both accounts. Disabling checks or changing parent accounts clears these notices. For additional ordinary push notifications, configure both parents’ Xplora targets. Notification anonymization also applies here. If the watch has stopped reporting, details may be missing or out of date.

## Limits

Users with read-only permissions can see the last loaded chat history. Fetching new chat messages, sending messages and changing schedules or alarms require control permissions. Cloud phrases, media uploads and creating schedules or alarms require the corresponding features in HA Xplora Watch. Xplora receives messages, media and changes synced to the watch through the Xplora connection.

## Troubleshoot

- **Watch missing.** Check the watch and account in HA Xplora Watch first, then check the message sensor and sharing. The same watch can appear under separate chats if you have multiple accounts.
- **Attachment fails to load.** Use the retry button on the attachment. For recording, open Home Assistant over HTTPS and allow microphone access. You can also select a short audio file.
- **Location or readings missing.** Check that the tracker or sensors are enabled and Home Assistant has data for the selected watch and day.
- **React to messages or battery alerts.** See [Xplora triggers](Automations-and-Examples#xplora-triggers).
