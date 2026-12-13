🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Xplora-Uhr)

Use the Xplora tab to message a connected watch and check the watch data available in Home Assistant.

## Set up

1. Install and connect [HA Xplora Watch](https://github.com/distante/ha-xplora-watch) 1.6.0 or later. Check that the watch appears in Home Assistant.
2. As an administrator, open **Xplora** in the ChatAssistant card. Select the watch and add its chat. If its message sensor is disabled, choose **Enable message sensor and add chat**. Wait for Home Assistant to load the sensor.
3. If there is exactly one watch with an active message sensor, its chat opens automatically for administrators. A saved selection takes priority.
4. To share the watch, go to **Settings → Devices & services → ChatAssistant → Configure → Xplora sharing**. Select the watch under the correct account, then select the Home Assistant users. Sharing applies to that watch and works alongside Home Assistant permissions.

## Use the tab

- **Chat.** Type a message or tap a quick phrase to send it immediately. Under **My quick messages**, you can save up to ten phrases per watch. From v2.74.1, your phrases are saved in your Home Assistant profile and are available on every device where you sign in with that profile. When you open the Xplora tab after updating, phrases saved in that browser are merged with the ones in your profile, up to ten per watch. **Suggestions** include built-in phrases and ones supplied by Xplora. Select **Refresh** to fetch new messages. Images and audio appear in the conversation. Pick a picture to see a JPEG preview or record a voice message. You can also pick an audio file. Only the first 15 seconds are sent.
- **Statistics.** Battery level, charging, reachability, steps and other readings come from the watch's enabled entities in Home Assistant. Tap a reading to open its entity details.
- **Watch controls.** Depending on the watch and your permissions, you can locate it, refresh its functions or check notifications. Reboot and shutdown are available to administrators.
- **Map.** Pick one of the past three days or an archived day to see reported locations joined by a line. The most recent point pulses on today's map. The watch needs an active Xplora tracker and you need permission to read its history.
- **School times and reminders.** With a supported Xplora management account, you can view, add, edit and toggle schedules or alarms by day of the week. These features may also work with the school times or alarm sensor disabled.
- **Call.** Choose the phone app on your device. Administrators can also choose any configured FRITZ!Box or SIP line. The call goes to the watch's SIM.
- **Direct link.** Append `?ca_tab=xplora` to the URL of your ChatAssistant view (or `&ca_tab=xplora` if it already has a query). The card opens the tab if your user has access.

## Limits

Users with read-only permissions can see the last loaded chat history. Fetching new chat messages, sending messages and changing schedules or alarms require control permissions. Cloud phrases, media uploads and creating schedules or alarms require the corresponding features in HA Xplora Watch. Xplora receives messages, media and changes synced to the watch through the Xplora connection.

## Troubleshoot

- **Watch missing.** Check the watch and account in HA Xplora Watch first, then check the message sensor and sharing. The same watch can appear under separate chats if you have multiple accounts.
- **Attachment fails to load.** Use the retry button on the attachment. For recording, open Home Assistant over HTTPS and allow microphone access. You can also select a short audio file.
- **Location or readings missing.** Check that the tracker or sensors are enabled and Home Assistant has data for the selected watch and day.
- **React to messages or battery alerts.** See [Xplora triggers](Automations-and-Examples#xplora-triggers).
