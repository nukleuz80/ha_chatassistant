🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Babyphone)

Turn a tablet or phone with a camera into a baby monitor. Watch and listen from another device and get an alert when your child cries.

**🧪 Experimental** · Detection can miss crying or confuse it with other sounds. Do not rely on it as the sole means of supervision.

## Start in four steps

1. Open the card on both devices over HTTPS.
2. On the device in the nursery, select **Baby monitor**. Choose the stations that may watch and receive alerts.
3. Tap **Start baby monitor** and allow camera and microphone access.
4. On the parent device, open **Baby monitor → Watch and listen**.

Keep the card in the foreground in the nursery and the device unlocked. Test sound and alerts before you rely on them. Some browsers only play sound after you tap the screen.

Audio and video go directly between the devices. After standby or a reload, the parent device reconnects by itself until you stop the baby monitor. An alert push opens the live view.

## Choose sounds

By default, the baby monitor listens for a crying baby. In the start dialog you can also tap dog, cat, mouse, alarm or a custom sound, alone or together. Under **Fine-tuning**, each sound has its own threshold, minimum duration and alert interval, and its own target stations if you want.

Each sound has a binary sensor for your automations. Examples and all fields are listed under [`chatassistant.babyphone`](Services-and-Events#chatassistantbabyphone).

## Screensaver and sleep music

Find both under **Fine-tuning** in the start dialog.

- **Screensaver.** After the chosen time, the device shows a dark starry sky or the moon. Brightness is adjustable, and 0 seconds turns it off.
- **Sleep music.** Music box, pink noise or ocean waves with a timer of 15, 30 or 60 minutes. The device generates the sound itself and fades it out gently at the end. If you want, the music gets quieter when crying is detected.

## Adapt detection to your child

Rate an alert with **Correct** or **False alarm**. If the baby monitor missed something, tap **Crying was missed** to mark the last ten seconds. After 40 new examples, Home Assistant retrains the detection. If the result is worse, the previous detection stays active. Learning only works when an administrator started the baby monitor.

**Reset learning** deletes everything it has learned. Training and reset are also available as [actions](Services-and-Events#chatassistantbabyphone_retrain).

## Without a tablet: the baby monitor app

If the nursery already has a camera with sound, you do not need a tablet there. The optional Home Assistant app **Babyphone (ChatAssistant)** listens to one or more cameras and reports crying in the same ways. Only the recipients you enter may listen. To see the picture, they need read access to the camera.

[Install the app](Installation-and-Setup#5-install-optional-apps-via-app-repository) · [App guide (German)](https://github.com/nukleuz80/ha_chatassistant/blob/main/addon/babyphone/DOCS.md)

## What is stored?

ChatAssistant does not store audio recordings. Detection runs in the browser of the nursery device or in the app, without a cloud. When you rate an alert, Home Assistant stores abstract sound features for it, up to 2,000 examples. Push, Echo announcements and messages to an Xplora watch are off by default and use external services.

## If something does not work

- **No sound on the parent device.** Tap **Enable audio**. Browsers often allow sound only after a tap.
- **No alert.** Under **Fine-tuning**, set crying detection to high.
- **Too many alerts.** Set crying detection to low, or increase the minimum duration and alert interval.
- **The card reports volume alerts.** Crying detection could not load. Reload the card and start the baby monitor again. Until then, any loud sound triggers an alert.

You can add a Frigate sensor in the [settings](Settings#-baby-monitor-experimental-babyphone).
