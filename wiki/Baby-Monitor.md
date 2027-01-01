🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Babyphone)

Turn a tablet or phone with a camera into a baby monitor. Watch and listen from another device and get an alert when your child cries.

**🧪 Experimental** · Detection can miss crying or confuse it with other sounds. Do not rely on it as the sole means of supervision.

## Start in four steps

1. Open the card on both devices over HTTPS.
2. On the device in the nursery, select **Baby monitor**. Choose the stations that may watch and receive alerts.
3. Tap **Start baby monitor** and allow camera and microphone access.
4. On the parent device, open **Baby monitor → Watch and listen**.

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_babyphone_mobile.png" alt="Baby monitor start dialog with stations, sounds and start button" width="300">

Keep the card in the foreground in the nursery and the device unlocked. Test sound and alerts before you rely on them. Some browsers only play sound after you tap the screen.

The parent device keeps its screen on while the live view is open, so audio and video do not stop. If the light bothers you, turn off **Keep screen on** in the live view. Whether the sound then continues on a locked device depends on the browser. In that case, also choose the [mobile app alerts](#outage-and-crying-alerts).

While you are listening, the baby monitor registers as media playback on devices that support it. The pause key on a headset or the lock screen does not mute it. Only **Mute audio** in the view does.

Audio and video go directly between the devices. The parent device tries to reconnect after standby or a reload.

### The view on the baby monitor

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_babyphone_sender_mobile.png" alt="Running baby monitor with preview, microphone level, remembered device and stop button" width="300">

- **Active** at the top right means that camera and microphone are running and noise detection is analyzing sound. Until then it says **Starting …**. If it says **Paused**, the reason is shown below: tap **Enable noise detection**, free the microphone or restart the baby monitor.
- **The bar** shows how loud the microphone hears the room right now. Below it are the sounds the baby monitor listens for.
- **The eye** in the picture only hides the preview. The camera keeps running for the parent devices.
- **Several cameras.** Choose the camera in the field inside the picture. The baby monitor remembers it for this device, calls keep their own. Without a choice of its own, it uses the camera from **⚙️ Settings → Calls & sound → Microphone & sound**, and the microphone always comes from there. If a device is not plugged in or is in use by another program, or if the chosen camera does not respond, it uses the default device of the browser instead and shows a note. If the chosen camera is gone for good, tap **Use the camera from the settings**. The baby monitor then forgets its own choice.
- **Technical details** shows with a colored dot whether the detection model is running: green is running, yellow is loading or paused, red is unavailable. Below it are the microphone settings, as far as the browser reports them.

### Reduce noise

The louder you set your parent device, the more you hear the background noise of the microphone and the room. The nursery device therefore lowers it before sending the sound. Under **Baby monitor → Fine-tuning → Reduce noise on the parent device** you choose **Off**, **Light** or **Strong**. The default is **Light**. The choice applies to this device from the next start. While you listen, you turn the **noise filter** on or off instantly in the live view. This applies to everyone who is listening and is saved.

- **Detection stays the same.** It keeps listening to the unchanged microphone sound.
- **It never goes silent.** Quiet sounds stay audible, **Strong** makes very quiet ones such as breathing quieter. Steady sounds such as a fan also get quieter, including soft noise from the sleep music.
- **If the filter fails,** you hear the unchanged sound again at once. **Technical details** on the nursery device shows whether it is running.

Close to the bed and away from a fan or heater there is less noise in the first place. The baby monitor app without a tablet does not use this filter.

### Zoom in and save a photo

Turn on **Enable video** on the parent device. Once the live picture is running, you can take a closer look:

- **Zoom in.** Spread two fingers, double-tap a spot or use the magnifier. Up to five times.
- **Move.** Drag the enlarged picture with one finger. It stops at the edge of the picture. While the whole picture is visible, one finger scrolls as usual.
- **Reset.** Double-tap again or tap the number in the picture, for example **2.5×**.
- **Mouse and keyboard.** Double-click or Ctrl and the mouse wheel zoom, dragging moves. With the picture selected, **+** and **−** zoom, the arrow keys move and **0** resets.
- **Save photo.** The camera icon captures exactly the part you see. On a phone the share menu opens; on an iPhone choose **Save Image** there. If your browser cannot share, the photo appears: press and hold it or download it. On a computer it is downloaded right away.

The photo is created only on your device. Home Assistant does not store it. Zooming only changes your own view. Sound, alerts and the other parent devices carry on unchanged.

### Talk to the nursery

Press and hold **Hold to talk** on the parent device and speak. Your voice comes out of the device in the nursery. Release to listen again. The first time, the browser asks for the microphone.

> ⚠️ **While someone is talking, the baby monitor does not trigger alerts.** Otherwise your own voice would trigger one. Sound detection continues no later than two seconds after you release. Until then the sender shows “Paused”. Talking ends by itself after 60 seconds, and you have to press again. An additional Frigate sensor still reports during that time.

- **Who can talk.** Every device that may listen. Only one talks at a time.
- **Volume of your voice.** The slider below the button sets how loud your voice is in the room. It cannot be fully muted. Your device remembers the value for each room. It applies from the next press. The device in the room sets the overall volume.
- **Music.** Sleep music gets quieter and then returns to its previous volume.
- **No echo.** While you talk, the sound from the nursery is muted on your device.
- **Microphone.** It is only on while you hold the button.
- **The bar** on the parent device shows how loud the nursery is and, while you talk, how loud you are.
- **No button?** Then the source is the baby monitor app, your browser does not allow the microphone (this needs HTTPS), or one of the devices still runs an older card. Reload the card on both.

### Several rooms at once

On the parent device, you can open up to four baby monitors or noise monitors you have access to in one window. Each room starts with audio only. Tap its camera icon to turn on video.

- **Open rooms.** If two to four monitors are available, tap **Baby monitor → Watch and listen to all**. If there are more, choose one first, then tap **Add room** in the live view.
- **Add another room.** Tap the start page tile, a push notification or **Add to view** in an alert to open the corresponding room. A room you were invited to while offline can also join when you reconnect. If four rooms are already open, close one first.
- **Controls.** Each row shows the name, connection and, if available, sound level. Tap the name to show the controls for that room. You can also rate alarms and select a phone for notifications there. Your phone selection is off by default and applies to that sender. Urgency applies to your whole account.
- **Sound and talking.** Tap the speaker icon to mute one room. When you talk, only the selected room hears you. All rooms go quiet on your device while you hold the button. Release it to restore each room’s previous sound setting.
- **Alerts.** The room moves to the top. The reason and time stay in the row until you tap the name. Muted rooms still report alerts and outages.
- **Outages.** Each room warns you after 20 seconds without a connection. **Silence warning** applies only to that outage. If several rooms lose their connection at about the same time, you hear one tone and see each warning separately.
- **Close rooms.** Expand a room and tap **Close room**. The others stay connected. **End all** closes the entire view on this device. The monitors keep running.

After a reload, the parent device tries to reconnect to all open rooms with audio only. Each device can have only one role at a time, either sender or parent device.

If you switch back to an older card that supports only one room, it can reopen only the first saved room. Check which room you can hear after switching back.

### Running baby monitors on the start page

While a baby monitor you may watch is running, the start page shows a **Baby monitor running** tile with the name of the device at the top. Tap it to open the live view with audio. The list of stations shows it too. If the sender loses its connection, the tile says **Connection lost**.

You can watch it on every device signed in with one of the receiver accounts, even if you did not select that device at the start. This way you also find it on a new phone. Alarms still go to the selected devices only. Other accounts see nothing, and a device you disconnect at the sender stays out for this session.

To show it on the selected devices only, an administrator turns off **Show running baby monitors on all devices of the receiver accounts** under **Baby monitor → Fine-tuning**. This applies to all baby monitors at once: an open view on a device that was not selected ends. The switch does not apply to the server app, where you set the receivers in the app.

### Next time: a single tap

After the first successful start, this device shows a **Start baby monitor** tile next to **Baby monitor**. Tap it to start right away with the settings and receivers from last time. Receivers that are offline join later.

- **Change something.** Tap **Baby monitor** as before. The dialog shows your last settings, including sensitivity, minimum duration, alert cooldown, pre-filter and **Dim screen**. The next successful start remembers the change.
- **The dialog opens instead of starting.** The camera or microphone is blocked, or a receiver no longer exists or now belongs to another account. The reason is shown at the top of the dialog.
- **The tile is missing.** It applies to this device and your account. Start the baby monitor there once from the dialog. A start by a Home Assistant action does not count.

### Which devices you can select

- **At the top** are devices that are online, already selected, named by you or assigned to a user. Your selection is ticked again the next time you start.
- **Offline** devices can be selected too. They may watch and listen as soon as they are back online.
- **Older devices** holds everything else, folded away. Home Assistant recognizes a device by its login, even at another address with the same login or with cleared app storage. If you sign in again or use another browser, a new entry can appear. Devices without a name of their own and without quiet hours disappear after 7 days without a connection, all others after 30 days.

Give your devices [a name](Quick-Start#3-name-your-station--test-audio) to recognize them in the list right away.

## Outage and crying alerts

**Which room triggered the alert?** Give each sender a distinct name, such as “Nursery”. Your phone shows the name in the push notification title. Echo and Xplora put it before the alert text. The server app uses the room name from its configuration. If the sender is offline, ChatAssistant uses its last known name. If no name is available, the alert arrives without one.

- **On the parent device**, a warning appears after 20 seconds without a connection. A tone repeats every 10 seconds. Tap **Silence warning** to mute it for this outage. The warning clears when the connection returns. Keep the viewer open and allow the browser to play sound.
- **Phone alerts** are off by default. In the live view, choose one of your phones under **Mobile app alerts for this sender**. Home Assistant remembers your choice for your account and this sender, even with the viewer closed and in later sessions. Choose **Off** to forget it. The `phones` configured in the action or server app are independent of this choice.
- If the sender is offline or noise detection pauses for 30 seconds, the phones selected for crying alerts receive one outage notification. If the session fails permanently, the notification comes immediately. Audio and video continue while **Noise detection paused** is shown. If the microphone is muted in the system, for example in Windows or with the microphone key, **Paused** appears with this reason after 30 seconds. If the device itself filters out noise, the two cannot be told apart reliably: then only that device shows **No sound**, without an outage notification. It also counts as a pause if the browser reports the microphone as muted for more than 5 seconds, if no analysis arrives anymore, or if the detection model fails and no volume alarm for the baby can take over. If the device is too slow for the model, detection pauses and continues by itself as soon as it is fast enough again. After a minute the volume alarm takes over for the baby. The sender shows the reason and what to do. The all-clear comes only once detection is analyzing sound again. If the microphone delivers complete silence for a minute, the sender only shows a hint, because some devices filter a quiet room that way.
- Brief interruptions and tapping **Stop** in the card do not trigger outage notifications. Shutting down the server app directly in Supervisor also avoids a notification if the app can deliver its stop signal to Home Assistant.
- With push enabled, **crying** and **outage** alerts are urgent by default. Allow critical alerts on iOS and check the `alarm_stream` channel on Android. An administrator can turn off urgency for all senders and the app under **Baby monitor → Fine-tuning → Urgent push for crying and outages on all baby monitors**. Outages then use ordinary notifications. Crying uses the same time-sensitive delivery as other sounds and volume alerts.

### Crying alerts on your own phone

In the live view you can set urgency for your account even if you have not selected a phone for this sender. Choose a phone to enable buttons and camera images for that device. Both settings apply only to detected crying.

**Buttons and camera image in crying alerts** is off by default, including for previously selected phones. Turn it on for this phone and sender. If you switch phones, turn it on again for the new phone.

- **Watch** opens the running monitor just like tapping the notification. Older alerts still open the monitor while you have access.
- **Play lullaby** starts the music selected on the sender. If music is playing, **Quieter** lowers the current volume by 15 percentage points down to the configured minimum. This button appears only if the sender card supports it. For external speakers, Home Assistant checks the last reported volume. If the level is unknown or already below the minimum, the volume stays unchanged. Only the first person to press the music button on the latest crying alert triggers it. The button expires after an outage or when monitoring ends.
- The **server app** only offers **Watch**. If a Home Assistant camera is configured, the Companion app fetches the image using your login. The image may appear on the lock screen. Your account needs read access to the camera and access to **Baby monitor and noise guard** to receive these extras.

**Crying alert through silent mode and Focus** applies to your whole account. **Like the main switch** follows the administrator’s setting. **On** makes crying alerts critical even when the main switch is off. On iPhone, allow critical alerts under **Settings → Notifications → Home Assistant**. The 30–100% volume slider only affects iPhone. **Off** still delivers time-sensitive alerts. If Home Assistant cannot read the account settings, phones configured by an administrator receive time-sensitive crying alerts until access is restored.

If your phone also appears under `phones` in the action or server app, it receives a single notification. Your account’s urgency setting still applies. The rating buttons remain available, and the notification omits the image and new buttons.

### When nobody listens any more

If the live view on the last parent device closes unintentionally, for example because the connection drops and does not come back or the phone ends the app in the background, Home Assistant reports it after about a minute. The push names the device and the baby monitor, and a tap opens the view again.

Tapping the push also opens the live view if your phone now reports under a new ID, for example because the browser storage was cleared. Your account must be allowed for this baby monitor and must have chosen a phone under **Mobile app alerts for this sender**. The phone then stays in the list of receivers. A device you disconnected at the sender does not come back this way. This does not apply to the server app.

- **Who gets the message.** The phone chosen for your account under **Mobile app alerts for this sender**. Phones from the `phones` of the action or server app only get alerts, not this message. If no phone is chosen, the device in the nursery shows **No device is listening right now.** A hint in the live view then reminds you to choose one.
- **When there is none.** You closed the view yourself, the baby monitor was stopped, another device is still listening or your device came back in time. If the sender itself fails, the outage notification applies. If it returns and your device does not, the waiting time starts again. After a restart of Home Assistant it is two minutes.
- **Once per outage.** When the device listens again or the baby monitor ends, the message disappears from the phone.
- **Urgency.** The message is time-sensitive, but not a critical alert. A muted phone does not necessarily wake you.
- **Turning it off.** If you lock your phone on purpose in the evening and rely on the alerts, turn off **Warn when nobody listens any more** under **Fine-tuning** in the start dialog. This applies to all parent devices of this baby monitor.

### After a restart

Home Assistant saves the active session in private storage and checks accounts and permissions again after a restart or reload. Leave the sender tab open. Keep it in the foreground if you can, because Home Assistant only reconnects a hidden tab once it is visible. As soon as Home Assistant has finished starting, it waits for the sender. If the sender is still missing after 90 seconds, the phones receive the outage notification, and after five minutes the session ends. If sending fails, Home Assistant repeats it for about half an hour. If the same tab reports back later, it continues monitoring by itself and turns the camera and microphone back on. This works for up to 12 hours. **Stop** ends the session for good. If the sender does not return, check browser permissions and restart the monitor. Home Assistant cannot send push notifications while it is down.

### When the device in the nursery runs on battery

If the device is not plugged in or its battery drops below 20%, the live view on the parent device shows a notice with the battery level. The phones that receive outage alerts also get a normal notification, not an urgent alert. It arrives once per cause. If sending fails, Home Assistant repeats it for about half an hour as long as the cause persists. For the battery level, the baby monitor only reports again after it has risen to 25% in between, for the charger only after at least five minutes on power.

| Device in the nursery | Where the battery level comes from |
| --- | --- |
| **Chrome, Edge and other Chromium browsers** | From the browser, no setup needed |
| **iPhone and iPad in the Home Assistant app** | From the app's battery sensor. Select it once under **Baby monitor → Fine-tuning → Battery sensor of this device**, then start the baby monitor. The option only appears if the sensor is enabled in the app |
| **Safari and Firefox** | Not available. There is no notice and no notification |

So a missing notice does not mean that the device is charging. Check that the charger is plugged in before the night.

## Choose sounds

By default, the baby monitor listens for a crying baby. In the start dialog you can also tap dog, cat, mouse, alarm or a custom sound, alone or together. Under **Fine-tuning**, each sound has its own threshold, minimum duration and alert interval, and its own target stations if you want.

Each sound has a binary sensor for your automations. Examples and all fields are listed under [`chatassistant.babyphone`](Services-and-Events#chatassistantbabyphone).

## Screensaver

Under **Fine-tuning → Screensaver**, choose what the device in the nursery shows. After the chosen time, a dark, calm scene appears: starry sky, moon, firefly meadow, counting sheep, mushroom forest, little dragon, cuddly toy cloud train, whale and jellyfish, fox in the winter forest, lighthouse, space journey, sleigh ride, owl family, hot-air balloons, water lily pond, night train, northern lights with polar bears, sleeping dinosaurs, tree house in the rain, sea turtles, lantern festival, hedgehog family in autumn leaves, kitten at the window, sleeping koalas, sailboat in the moonlight, penguins on an ice floe, unicorn on a cloud, badger burrow, deep-sea porthole or hot-spring monkeys. Three scenes are drawn in 3D: in **Floating dream islands (3D)** the camera glides around a small world above the clouds, in **Dream jars (3D)** a jar opens now and then and lets its dream out, and in **Stone Age night (3D)** a Stone Age family sleeps by the campfire with its sabre-toothed cat. They need WebGL 2 with a graphics chip; otherwise a simpler picture appears. All three use more power than the other scenes, so keep the device on its charger. If the device is set to reduce motion, the picture stays still. Brightness is adjustable, and 0 seconds turns it off.

While the screensaver is running, tap the picture to open the controls. With a mouse, just move it. There you change **Music** and **Scene** and switch the [night light](#night-light-and-room-climate) without stopping the baby monitor. You can do both from the parent device too, see [Control it from the parent device](#control-it-from-the-parent-device).

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_babyphone_screensaver_mobile.png" alt="Screensaver with a dragon asleep on a cloud and the controls shown" width="300">

### Dream jar post: a voice in a golden jar

A grandparent or a parent on a trip speaks a greeting into a dream jar. A golden jar then glows in the scene **Dream jars (3D)**. When your child taps it, the voice and the dream come out.

1. An administrator opens **Baby monitor → Dream jar post** and switches it on. It is off by default.
2. Anyone who wants to say something opens the same window, chooses a dream and records up to 60 seconds. Every user who may use the baby monitor can do this.
3. An administrator listens to the recording and releases it. Until then, it can be neither seen nor heard in the nursery. Home Assistant shows a notification while a jar is waiting. An administrator's own recordings are ready at once.
4. In the nursery, the baby monitor has to run with **Dream jars (3D)** as its screensaver. A new jar appears there within a minute.

* **Opening:** a tap opens the jar, another tap closes it. A new jar also opens when the sleep music starts. At night (9 pm to 6 am by default), only a tap counts.
* **Volume:** the slider of the sleep music applies. The music gets quieter while the voice speaks.
* **Cry detection:** it keeps running. If it reacts, the voice pauses briefly. If your child is really crying, the alert comes as usual.
* **Listening again:** an opened jar glows more softly and can be tapped again. It disappears 30 days after it was first opened, unless you choose **Keep**. There are never more than 30 jars.

All baby monitors in the home show the same jars. Without WebGL 2, the jar glows in the simpler picture.

### Your own pictures and videos

1. Under **Fine-tuning → Screensaver**, select the scene **My pictures**.
2. Tap **Upload files** and choose pictures or short videos. They go to the folder `babyphone/pictures` in your Home Assistant media and are selected right away.

You can also put files into this folder yourself, for example through the `media` network share. The baby monitor finds it as long as nothing else is selected. Use **Browse media** to pick another folder or a single file.

Only administrators can upload. Everyone signed in to Home Assistant can see the files under **Media**.

#### Which files work

| | Pictures | Videos |
| --- | --- | --- |
| **Format** | JPEG, PNG, WebP, GIF | MP4 with H.264, WebM |
| **Size per file** | 20 MB at most, ideally below 2 MB | 20 MB at most |
| **Resolution** | Ideally 1920 pixels on the long side | Ideally Full HD (1920 × 1080) at most |
| **Display time** | 30 seconds | Until the end. A single video loops |
| **Sound** | – | Not played |

- **Orientation.** Use portrait if the device in the nursery stands upright, otherwise landscape. Nothing is cropped. If the aspect ratio does not match, dark borders remain.
- **Brightness.** Dark, calm pictures disturb the least. You can also dim the screensaver with **Brightness**.
- **Not possible.** HEIC, SVG and MOV. Convert such files first, for example to JPEG or MP4.
- **Photos from an iPhone.** The iPhone usually converts HEIC to JPEG while uploading. If the baby monitor refuses a photo, export it as JPEG.
- **An MP4 stays black or is missing.** It usually contains H.265 (HEVC), which many browsers cannot play. Convert the video to H.264.
- **Order.** The files run in the order in which Home Assistant lists the folder. Subfolders are not shown.
- **New files.** They appear in the next round. Files the browser cannot show are skipped.
- **Same name.** Uploading never overwrites a file. The new file gets a number, for example `picture-2.jpg`.
- **Larger files.** The 20 MB only apply to uploads. You can put larger files into the folder yourself.
- **Deleting.** Remove files in Home Assistant under **Media** or directly in the folder.

If a file cannot be uploaded, the start dialog tells you why.

## Sleep music

Under **Fine-tuning → Sleep music**, choose one of three sources:

| Source | What plays | Where it plays |
| --- | --- | --- |
| **Sound** | Lullabies, music box, noise and nature sounds, generated by the device itself | Device in the nursery |
| **My music** | A track or a folder from your Home Assistant media | Device in the nursery |
| **Speaker** | Anything the speaker can play in Home Assistant, such as a Spotify playlist | Selected speaker |

Under **Start music automatically**, choose whether it begins **with the baby monitor** or only **with the screensaver**. It keeps playing when you tap the screen. Once the timer has ended or you stopped the music, it stays off until you start the screensaver yourself. With **Off**, tap **Start music** while the baby monitor is running. The device remembers your selection.

### Lullabies and sounds

With **Sound** as the source, you can choose from:

- **Songs:** Brahms’ Lullaby, Do You Know How Many Stars, Sleep, Baby, Sleep, The Moon Has Risen, The Little Sandman, Sleep, My Little Prince, Twinkle, Twinkle, Little Star, Weary Now, I Go to Rest, Brother John, Au clair de la lune, No Fairer Land and Schubert’s Lullaby
- **Sounds:** music box, pink noise, ocean waves, rain, heartbeat, gentle wind, babbling brook, campfire, crickets on a summer night, purring cat and train ride

For songs, choose an **Instrument**: music box, harp, glockenspiel, soft piano or kalimba. **All songs** plays one after the other, with **Shuffle** if you like. A single song repeats until the timer ends or you stop it.

Songs and sounds need no internet connection and no music files. The melodies are in the public domain, and their origins are in the [song list](https://github.com/nukleuz80/ha_chatassistant/blob/main/custom_components/chatassistant/cards/babyphone/SONGS.md).

### Control it from the parent device

While you watch the baby monitor, your device shows a bar with the current title and the time left. Start and stop the music there or skip ahead. The arrow opens volume, timer, source and the screensaver scene. **My music** and **Speaker** are only offered if you set them up on the device in the nursery. With a speaker, there is no skip button.

On the device in the nursery, **Minimum volume** and **Maximum volume** limit what the parent devices can set.

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_babyphone_remote_mobile.png" alt="Music bar on the parent device with title, time left, volume, timer and source" width="300">

### Your own music from a media folder

1. In the start dialog, select **My music** as the source.
2. Tap **Upload files** (administrators only). The tracks go to the folder `babyphone/music` in your Home Assistant media and are selected right away. The baby monitor also finds tracks you put there yourself.
3. For other music, tap **Browse media**, then tap a single track, or open a folder and tap **Select this folder**.
4. Turn on **Shuffle** and **Repeat** if you like. Without **Repeat**, the music ends after the last track.

Only audio files directly in the folder are played, not those in subfolders. New tracks are included the next time you start the music.

**Suitable music files:**

- **Format.** MP3 and M4A (AAC) work on practically every device. WAV, FLAC and OGG depend on the browser in the nursery.
- **Size.** 20 MB per file at most when uploading. For MP3 at 128 kbit/s, that is a good 20 minutes. Put larger files into the folder yourself.
- **Copy protection.** Protected tracks from streaming services do not play. For Spotify, use the source **Speaker**.
- **Title.** The file name is shown without its extension, so name the file the way the song should appear.

<img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_babyphone_music_mobile.png" alt="Sleep music with your own folder, shuffle, volume and timer" width="300">

### Speakers and Spotify

1. Select **Speaker** as the source, then the device. It must be turned on and show its volume in Home Assistant.
2. Find the music with **Browse media** or enter the **Media ID**, for Spotify for example `spotify:playlist:…`. The **Media type** is usually `music` or `playlist` and can stay empty.

For Spotify, the speaker must be able to play Spotify links in Home Assistant. If that does not work there, it will not work here either.

During playback, the volume set in the baby monitor applies. Afterwards, Home Assistant restores the previous volume. If someone has changed the volume by hand in the meantime, it stays that way.

Set up the speaker on the device in the nursery. That device's Home Assistant account must be allowed to operate it. You can then control the music [from the parent device](#control-it-from-the-parent-device) too. A speaker only ever plays for one baby monitor.

Unlike with the other two sources, the microphone can pick up music from a speaker. Do not place it right next to the baby monitor, and test beforehand that crying is still detected.

### Music with Music Assistant

If you use [Music Assistant](https://www.music-assistant.io/), you can find music by name, without a media ID:

1. Select **Speaker** as the source, then a device that is connected through Music Assistant. The search field appears below it.
2. Enter a name under **Search for music**, such as “lullabies”, and tap **Search**. With an empty field, you see your playlists. The search finds playlists, radio stations, albums and single tracks from every service Music Assistant knows.
3. Tap a result. If you like, turn on **Shuffle** or **Then endless similar music**. Similar music is only available if the music service offers it.

If your speaker is listed twice, use the entry from Music Assistant. Playback replaces whatever is playing on the device.

### Timer and lower volume when crying

- **Sleep timer.** The music ends after 15, 30 or 60 minutes. With **Off**, it plays until you stop the music or the baby monitor. The music gets quieter gently at the end, on a speaker during the last minute.
- **If the tablet fails.** Home Assistant runs the timer for the speaker, so the music still ends at the set time. Without a timer, the speaker stops if the device does not reconnect within two minutes.
- **Lower volume when crying is detected.** When the baby monitor detects crying, the music drops to a fifth of its volume. It gets louder again about ten seconds after crying was last detected.
- **Short pause to check.** If the baby monitor hears crying while a sound or your own music is playing, it fades the music out for up to four seconds. If the crying is still there, the alarm goes off at once. Otherwise it was the music, which continues without an alarm.

## Night light and room climate

You can switch the night light from the parent device or right in the nursery, and see how warm and humid it is there. On the device in the nursery, open **Baby monitor → Fine-tuning → Night light and room climate** and select a lamp or smart plug, a temperature sensor and a humidity sensor from Home Assistant. Each of them is optional.

- **Night light with a timer.** Tap the lamp in the live view. In the nursery, tap the screensaver to open its controls. The lamp switches off after 15, 30 or 60 minutes, with **No timer** it stays on. Home Assistant runs the timer. It continues if you close the view, stop the baby monitor or restart Home Assistant. Dimmable lamps switch on at the brightness you set.
- **If the lamp cannot be reached.** If it has no power or Wi-Fi when the timer ends, Home Assistant switches it off as soon as it is back. This also applies if it comes on by itself after a power cut, and after a restart of Home Assistant. This stops twelve hours after the end of the timer, so the lamp does not go off unexpectedly the next evening. If somebody has switched it through Home Assistant in the meantime, it stays as it is. Home Assistant cannot tell a wall switch from a power cut: if one cut the power before the timer ended, the lamp goes off once after you switch it on. Just switch it on again.
- **See the time left.** The live view and the screensaver show how bright the lamp is right now, for example **Night light 32%**. The bar below runs down with the timer. For a smart plug or a lamp without brightness, you only see that it is on. For dashboards and automations, there is the sensor **Night light off at**, see [Sensors](Entities-and-Storage#sensors). It is disabled by default.
- **Fade out gently.** With a timer, a dimmable lamp gets evenly darker until the end and then switches off. This happens in small steps, at most every 30 seconds. If you change the brightness yourself in the meantime, the lamp continues from there and still switches off at the same time. If you select a new time, fading starts again from the current brightness. To keep the lamp equally bright until the end, switch off **Fade out gently with the timer**. Some lamps remember their last, very dark setting. If you then switch them on without the baby monitor, they may start dark.
- **Room climate.** The values appear in the live view, on the device in the nursery and on its screensaver.
- **Notification.** Enter when it is too cold, too warm or too dry. Empty fields never raise a warning. When a limit is crossed, the live view shows a notice and the phones that receive outage alerts get a normal notification. It arrives once per cause and only repeats after the value has clearly recovered in between (0.5 °C, 1 °F or 3% humidity). If sending fails, Home Assistant repeats it for about half an hour as long as the cause persists.
- **Who may do what.** All approved parent devices see the values. The lamp only appears for users who may also control it in Home Assistant. This also applies to the device in the nursery.

If a sensor has no value, you see a dash and get no notification, so do not rely on it alone. With the [baby monitor app](#without-a-tablet-the-baby-monitor-app) as the source, night light and room climate are not available.

## Adapt detection to your child

Rate an alert with **Correct** or **False alarm**. There is no rush: open alerts collect under **Rate alarms**, on the start page, on the baby monitor and in the live view. Each entry shows the sound, when it began and roughly how long it lasted. Longer crying is one entry, and a new one only begins after two quiet minutes. What you rate on one device disappears on all of them.

- **Only rate what you know for sure.** The detection learns wrong answers too. **I do not know** and **Clear list** remove entries without counting them.
- **Rate both kinds.** Reporting only false alarms makes the detection more cautious.
- **The list stays** after you stop, until the same device starts again or Home Assistant restarts. It holds 50 entries. There is no sound to play back, because the baby monitor does not store any.
- **Barking dogs** are rated the same way. Dogs learn separately from crying and start with what the model already knows about dogs. It needs at least three confirmed alerts and three false alarms. It mainly makes false alarms rarer.

Your dog barks just once and there is no alert? Set the **minimum duration** under **Settings · Dog** to 1 second. A single bark is then enough. False alarms may become a little more frequent, and rating them reduces them again.

If the baby monitor missed something, tap **Crying was missed** on the parent device or **Crying missed** on the baby monitor to mark the last ten seconds. After 40 new examples, Home Assistant retrains the detection. If the result is worse, the previous detection stays active. Learning only works when an administrator started the baby monitor.

**Reset what it learned about crying** and **Reset what it learned about dogs** delete what it learned separately. Training and reset are also available as [actions](Services-and-Events#chatassistantbabyphone_retrain).

## Without a tablet: the baby monitor app

If the nursery already has a camera with sound, you do not need a tablet there. The optional Home Assistant app **Babyphone (ChatAssistant)** listens to one or more cameras and reports crying in the same ways.

1. [Install the app](Installation-and-Setup#5-install-optional-apps-via-app-repository).
2. Under **Configuration**, enter a name, the camera entity and the recipients for each room:

   ```yaml
   streams:
     - name: Nursery
       camera: camera.example_nursery
       targets:
         - name: example_account
       phones: []
   ```

3. Start the app. On the permitted stations, the source **Server · Nursery** appears under **Baby monitor**.

- **Camera entity.** The app gets the stream through Home Assistant, so you normally do not need an RTSP address. The camera must provide audio. If it does not, you can add your own address with `url`.
- **Recipients by name.** Enter the username or display name of the Home Assistant account. This covers all stations of that account, including those added later. Without recipients, nobody has access. Each account also needs read access to the camera.
- **Automatic startup.** The app starts with Home Assistant and reconnects by itself after an interruption. After an update, check that **Start on boot** is turned on.

All options: [app guide](https://github.com/nukleuz80/ha_chatassistant/blob/main/addon/babyphone/DOCS.md#english)

## What is stored?

ChatAssistant stores no audio recordings from the baby monitor itself. Only the [dream jar post](#dream-jar-post-a-voice-in-a-golden-jar) keeps what somebody records for it, in Home Assistant. Detection runs in the browser of the nursery device or in the app, without a cloud. For open alerts, Home Assistant keeps abstract sound features in memory only. It stores them once you rate an alert, up to 2,000 examples for crying and 2,000 for dogs. Push notifications, Echo announcements and Xplora watch messages are off by default. If you enable them, the external service also receives the sender’s name. Turn on **Anonymize Echo announcements & push notifications** under **Privacy** to omit device names on all three routes. This also hides the parent device’s name when nobody is listening.

## If something does not work

- **No sound on the parent device.** Tap **Enable audio**. Browsers often allow sound only after a tap.
- **No alert.** Under **Fine-tuning**, set crying detection to high.
- **No music.** Read the message in the running baby monitor. For sounds and your own music, the browser must be able to turn on echo cancellation. A speaker must be on and reachable, and must not already be playing for another baby monitor.
- **The app source is missing.** Check the app log to see whether a recipient was skipped. Usually the name is misspelled or not unique.
- **Too many alerts.** Set crying detection to low, or increase the minimum duration and alert interval.
- **The card reports volume alerts.** Crying detection could not load. Reload the card and start the baby monitor again. Until then, any loud sound triggers an alert.

You can add a Frigate sensor in the [settings](Settings#-baby-monitor-experimental-babyphone).
