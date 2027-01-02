🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Dashboard-Karten-und-Bedienung)

All layout modes, YAML options, tabs, audio/video settings, and call controls of `custom:chatassistant-card`.

## Card YAML Options

| Option | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `type` | String | *(required)* | `custom:chatassistant-card` |
| `title` | String | `ChatAssistant` | Header title shown next to the version badge |
| `layout` | String | `detail` | `tile`, `detail`, `panel` or `kids` |
| `contacts` | List | empty | Up to 24 entries for the children's phone, in the order given |
| `station_name` | String | Device name | Default station name for devices without a manual name (`✏️`) |
| `station_id` | String | auto | Fixed station ID for this card |
| `door_entity` | String | – | Door opener entity (`lock.*`, `button.*`, `switch.*`) |
| `room_id` | String | – | Fixed room code for this card |
| `room_name` | String | – | Display name of the room partner |
| `transcription` | String | `auto` | Override caption mode for this card (`auto`, `ha`, `browser`, `off`) |
| `show_chats` | Boolean | `true` | Set `false` to hide all messenger tabs on this card |

## Layout Modes

### 1. Compact Tile (`layout: tile`)

Ideal for main dashboards. Occupies a single row with live status, quiet/DND badge, quick call, and expands in-place via `⛶` (or automatically on incoming call).

```yaml
type: custom:chatassistant-card
title: Front Door Intercom
station_name: Hallway Tablet
layout: tile
door_entity: lock.front_door
```

### 2. Full Intercom Console (`layout: detail`)

Default view with all available tabs.

```yaml
type: custom:chatassistant-card
title: ChatAssistant Intercom
station_name: Living Room Tablet
layout: detail
door_entity: switch.door_buzzer
```

### 3. Wall Kiosk Display (`layout: panel`)

Maximized view for dedicated wall tablets with permanently visible video and control bars.

### 4. Children's phone (`layout: kids`)

One tap on a photo starts a call. The card shows only the contacts you add. Tabs, settings, chat, screen sharing and the door opener stay hidden. During a landline call your child can mute the microphone and hang up.

The children's phone dismisses doorbell pop-ups and declines transcription requests, even if automatic captions are enabled. These limits stay in place when you leave the dashboard during a call and expand the floating window.

**Before handing over the tablet**, check that you see the photos or the empty contact list. Older cards ignore `kids` and show the regular tabs and other contacts. If you see tabs, update the card, clear the browser cache and reload the dashboard.

1. Choose `layout: kids` in the card's YAML editor. The default layout stays active until you select a layout.
2. Save the card without `contacts` first. Administrators can now copy a template listing known stations and friends. Other users see a prompt to ask a grown-up.
3. Paste the entries you want into the card configuration. Specify either `station` or `number` for each person. Check the selection using the tablet's account.

```yaml
type: custom:chatassistant-card
layout: kids
station_name: Kids room
contacts:
  - station: station_ab12cd
    name: Mum
    photo: person.mum
  - station: station_ef34gh
    name: Dad
    photo: /local/photos/dad.jpg
    mode: audio
  - number: "+1 202 555 0101"
    name: Grandma
```

| Option | Meaning |
| :--- | :--- |
| `station` | Station ID from the template. Include the `remote_f_` prefix for friends. |
| `number` | Phone number in quotes. The [landline](Landline-via-FRITZBox) must be set up and connected. |
| `name` | Label under the photo. If omitted, the card shows the station name, ID or phone number. |
| `photo` | Entity with a local `entity_picture` or an image path on this Home Assistant instance. Initials appear if the picture is missing, external or fails to load. |
| `mode` | For stations and friends, use `video` (default) or `audio`. Landline calls always use audio. |

Grey photos indicate unavailable contacts. Tapping one does not place a call. If someone is away, busy or does not answer, the screen says **… is not there right now**. The photos return after ten seconds or when you tap **Back**.

> **Limits of this view**
> The contact list only controls what this card displays. Other people can still call in. Use a separate non-administrator account and kiosk mode. In [Allowed areas per user](Settings#22--allowed-areas-per-user-user_access), grant only the areas needed, such as **Calls, video, conference, ring all and friends** or **Landline**. The children's phone is unsuitable for emergency calls.

### 5. Modal Pop-up with `custom:bubble-card`

```yaml
type: custom:bubble-card
card_type: pop-up
hash: '#intercom'
name: Intercom
icon: mdi:phone-in-talk
cards:
  - type: custom:chatassistant-card
    title: ChatAssistant
    station_name: Wall Station
    layout: detail
    door_entity: lock.front_door
```

## Card Tabs (`layout: detail`)

* **Chat:** Tiles for the [baby monitor](Baby-Monitor), **House conference** and **Broadcast** (with two or more other stations), plus **Start baby monitor** after the first start, latest transcript, online stations (with user name and status such as *Ready*, *Ready · silent*, *Ringing*, *On a call*), **Friends**, and the active **room code**.
* **Transcripts:** Saved call transcripts (searchable from five transcripts onwards), preview, export as `.txt`, `.md`, or `.vtt`, and AI assistant (see [Transcription, Transcripts & AI](Transcription-Transcripts-and-AI)). The count shows new transcripts since your last visit. Opening the tab clears it on every device using your HA profile.
* **Calls:** Household call log with status (answered, missed, declined), snapshot lightbox, and AI summary callout.
* **Statistics:** Talk time charts, answer rate, top contacts, weekday × hour heatmap, baby and sound monitor, and (for admins with counter enabled) messenger statistics. Can be hidden per device in card settings.
* **Phone:** Shown whenever [Landline via FRITZ!Box](Landline-via-FRITZBox) is enabled (dial pad, contact search, recent landline calls, `*43` echo test).
* **Messenger Tabs:** Dedicated tabs for each active module (**Telegram**, **WhatsApp**, **Signal**, **Matrix**, 🧪 **Discord**), visible to administrators only (and hidable per card via `show_chats: false`). The exception is the [child messenger](Messenger-Modules#child-messenger).
* **Shared inbox:** Prefer all chats in one place? Switch it on under *⚙️ Settings → Shared inbox*. One tab **Inbox** replaces the single messenger tabs, and the badge on the picture shows the messenger. Your reply always goes through the messenger of the chat. The choice applies to your user on all devices and appears with two or more active messengers.
* **⚙️ Settings:** Divided into **Device**, **Calls & sound**, **Friends & remote**, **Privacy**, **Doorbell** (administrators only) and **Help & contact**. This includes the station name, Do Not Disturb, Quiet mode, Microphone & sound, [🧪 On all HA pages → Doorbell](Doorbell), test transcription, room code and *Your addresses*.

* **Cameras:** A dedicated tab for each configured camera or doorbell. See [camera tabs](Doorbell#camera-tabs).
* **Xplora:** Chat and other views for each shared watch. See [Xplora watch](Xplora-Watch).
* **Automations:** For administrators, with links to the Home Assistant editor. See [automation examples](Automations-and-Examples).

## Language, keyboard and contrast

* **Language:** The card follows the language of your Home Assistant profile. German stays German, all other languages get English; date, time and call duration follow.
* **Keyboard:** All rows and tiles (chats, stations, friends, transcripts) can be reached with Tab and opened with Enter or Space. Focus is outlined visibly.
* **WCAG AA contrast** in light and dark themes; colors come from your theme (`--primary-color` etc.).

## Call list and own page

* The **Calls** tab shows the last 50 calls first; **"Show older calls"** loads more.
* Under *Configure → 🏠 Intercom & card → 🧩 Show the card* ChatAssistant adds its own page to the sidebar (address `/chatassistant-app`) or puts the card at the top of a view in one of your dashboards. A dashboard of your own at `/chatassistant` is left alone.

### Unread messages in the sidebar

The **ChatAssistant** page shows the number of unread messages in the sidebar. Turn the count on or off per device under **⚙️ Settings → Device → Unread messages in the sidebar**.

* It covers messengers (administrators only), Xplora and chats between your devices. Muted chats are not counted.
* Children only see the count for their own chats.
* WhatsApp does not report what you read on your phone, so the count can be off.

## Station Naming & User Names

* Without `station_name`, the card automatically chooses a device name (`iPhone`, `iPad`, `Windows-PC`, `Android-Tablet`, …) and adds a suffix on ties (`iPhone 2`).
* Tapping **✏️** in the top right changes the name **for that device only** and overrides `station_name`.
* When **Show user names next to device names** is enabled under *Configure → 🔔 Notifications & announcements → Echo announcements & user names*, the signed-in Home Assistant user appears in parentheses, e.g., `Windows-PC (Demo)`.

## Clean Call Bar (`⋯`) & Mute Detection

The primary in-call bar shows **Mute**, **Camera on/off**, **Flip camera** (front/rear on mobile, next camera on desktop; hidden when only one camera exists), **Door** (`🔓`, requires `door_entity`), **Chat**, and **Hang up**.

### Chat Without Voice or Video

Reachable stations, online friends, and connected room partners expose a third action button beside **Voice call** and **Video call**. It opens the same shared chat drawer with text, photos, videos, and voice notes, but never starts WebRTC or asks for camera/microphone permission. Incoming direct messages are grouped by contact, show an unread badge, and remain available while switching Home Assistant views or using the floating dock.

Standalone and 1:1 chat payloads are encrypted in the browser with P-256 ECDH plus AES-GCM. Each device keeps its private key in local browser storage; Home Assistant and the public room signaling broker only see public keys, encrypted envelopes, and encrypted media files. Unencrypted standalone messages are refused. Uploaded chat files are available for 24 hours. The next cleanup then deletes them (every 6 hours and at startup).

Tapping **`⋯`** opens a persistent second row above it:
* **Devices:** Switch microphone, camera, and speaker mid-call without hanging up. Plugging in a headset shows a quick-switch prompt.
* **Subtitles (`CC`):** Request or stop consent-based live captions.
* **Snapshot (`📸`):** Capture a manual visitor snapshot.
* **Invite friend (`👤+`):** Invite a Home Assistant friend as a guest into an active house conference.

### Back up and transfer the chat key

With strict encryption, you need the original device key to read the history on a new phone or after clearing browser data. Home Assistant backups do not include browser keys. Create the key file yourself while you still have access to the device. This requires HTTPS and a browser with Web Crypto.

1. On the old device, open **Settings → Privacy → Back up key**. Enter a strong password of at least 12 characters twice. Choose **Save file** and check your downloads for the JSON file.
2. On the new device, sign in to the same Home Assistant account. Open **Settings → Privacy → Import backup**, select the file and enter the password. If you mistype it, you can retry in the same dialog.
3. Reopen the chat. The card uses imported keys to read history still available in Home Assistant. The new device keeps its own key for new messages.

> **Keep the file and password separate.** A lost password cannot be reset. Anyone with both can read messages encrypted for the backed-up keys, including later messages. Copies cannot be revoked.

The file contains the current key and all previously imported keys for this account and station. It contains no messages. A device can hold 20 keys including its own. If an import would exceed that limit, nothing is added. Reimporting the same key takes no extra space.

Each account has a separate key in the browser. After the update, the first account to use the station takes over the previously shared key. Other accounts can still read their own older messages with it but cannot include it in a backup. Use separate browser profiles on shared devices.

If a backup is exposed, you can replace the active key on the original device under **Settings → Privacy → Privacy & transparency → Delete local device data (browser)**. This clears ChatAssistant data for **all accounts in this browser**, including imported keys. Check your backups first. This operation cannot protect messages already encrypted for the old key.

### Share your screen

During a video call or house conference, tap **Share screen** (monitor with arrow) in the call bar. Choose a screen, window or tab in the browser picker. The shared picture replaces your camera feed. Your microphone keeps its current setting. Stop sharing with the same button or the browser control. Your camera feed returns if it was on.

**🧪 Experimental** · You need an active video connection and a desktop browser over HTTPS. Phones and tablets can watch. **Share audio** is off by default and only available in Chrome on a PC. The button is hidden in voice-only calls. For video calls, check [device support and permissions](Settings#3-screen-sharing-screen_share) for your account and call type.

| You share your screen | What the other side sees |
|---|---|
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_screen_share_desktop.png" alt="Own view while sharing: highlighted button, shared picture in the small preview" width="400"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_screen_share_view_desktop.png" alt="The other side sees the shared screen large in the call" width="400"> |

While you share, the button is highlighted and your small preview shows the shared picture.

### Live face effects

During a video call or house conference, open **⋯ → Effects** to add a mask, hat or glasses to your camera feed. The effects run locally in your browser.

### Mute & `M` Key

* On a desktop browser, pressing **M** toggles mute during a call (ignored while typing in chat).
* Your own preview shows **“You are muted”**; others see **“… is muted”** or a red microphone badge on your conference tile.
* If you speak while muted, a local browser-only check displays a clickable reminder to unmute without sending any audio.

## Device Selection, Audio DSP & Ringtones

Under **⚙️ Settings → Calls & sound → Microphone & sound**:

* **Device choice (per device/browser):** Pick default microphone, camera, and speaker with live preview, level meter, and test tone. *(Note: speaker output selection works in Chrome, Edge, and Firefox; iOS/macOS Safari manages audio output at the OS level.)*
* **Audio DSP:** Acoustic Echo Cancellation (**AEC**), Noise Suppression (**NS**), Auto Gain Control (**AGC**), and a **4-second loopback test**.
* **Ringtones:** Choose independently per device for **Calls** and **Landline**, with preview (`▶`):
  * **8 built-in tones:** *Classic*, *Phone ring*, *Ding-dong*, *Marimba*, *Digital*, *Harp*, *Gentle*, *Retro*.
  * **Custom uploads:** MP3, M4A, WAV, OGG, FLAC, AAC, or WebM up to **3 MB** (max **40** stored in Home Assistant, selectable on every device; removable by uploader or admins).

### Voice message quality

Go to **Settings → Calls & sound → Microphone & sound**, choose a quality level and tap **Save settings & close**. This applies to new recordings in Signal, Telegram, WhatsApp, Matrix, Discord and in-call chat. Live call audio is unchanged. The card saves your choice for your HA account in this browser so you can use smaller files on mobile, for example.

| Level | Target bitrate | Approximate size per minute |
| --- | ---: | ---: |
| Economy | 24 kbit/s | 180 kB |
| Standard (default) | 32 kbit/s | 240 kB |
| High | 64 kbit/s | 480 kB |
| HD | 128 kbit/s | 960 kB |

Standard matches the previous Signal setting. Economy cuts data use by a quarter. High doubles the bitrate to capture more detail.

### Recording time and file size

The bar shows how much recording capacity you have used. It turns orange at **75%** and red at **88%**. Recording stops automatically when time or space runs low. The maximum is five minutes in messengers and three minutes in call, direct and room chats. Before sending a picture or file, compare its size with the limit. Remove oversized attachments and choose smaller ones.

The table estimates exclude container data. Initially the card uses the selected bitrate plus 5% for container overhead. Safari, particularly on iOS, may ignore or reject `audioBitsPerSecond` and use the browser default. The card requests a chunk every second and calculates the rate from all bytes received, including the container, and elapsed time. It reserves one more chunk and 1 KiB for finalization. Delayed chunks can cause jumps in the estimate. The card checks the finished file again before uploading. Messaging services may convert audio during delivery.

| Route | Limit and source |
| --- | --- |
| Signal, Telegram, WhatsApp | 15 MiB per file (`MESSENGER_UPLOAD_MAX_BYTES` in `const.py`, enforced by `views.py`). |
| Discord | 10 MiB per file (`UPLOAD_MAX` in `messenger/discord.py`), matching the [Discord default limit](https://docs.discord.com/developers/reference#uploading-files). |
| Matrix | The lower of 15 MiB and [`m.upload.size`](https://spec.matrix.org/latest/client-server-api/#get_matrixclientv1mediaconfig). `messenger/matrix.py` checks `/_matrix/client/v1/media/config`, then `/_matrix/media/v3/config` if needed. Results are cached for one hour. If unavailable, the last known value or initially 15 MiB applies, with a retry after five minutes. |
| Calls and direct chats | Audio and video up to 20 MiB locally or 8 MiB remotely (`CALL_MEDIA_MAX_BYTES` and `CALL_MEDIA_REMOTE_MAX_BYTES` in `call_media.py`). |
| Room chat via relay | 1.5 MiB for audio and video (`CA_CALL_MEDIA_MAX.room` in `chatassistant-card.js`). The card subtracts 16 bytes for the AES-GCM tag on all encrypted audio and video routes. |
| Photos in built-in chats | The preview counts the resized JPEG as a Base64 data URL. The card uses the 3 MiB cap from `remote_payload.py` (`_MAX_IMAGE_LENGTH`). |

A proxy or service may impose lower limits unknown to the card.

## Do Not Disturb, Quiet Mode & Your Addresses

* **Quiet mode (⚙️ → Quiet):** Calls still appear on screen without ringtone, Echo announcement, or push sound (`1h`, `8h`, `until 7 am`, `until turned off`). See [Call Log, Statistics & Push](Call-Log-Statistics-and-Push).
* **Do Not Disturb (DND):** Declines calls and skips the station during broadcasts — also supports timed durations (`1h`, `8h`, `until 7 am`, `until turned off`).
* **Your addresses (⚙️):** Lists all detected Home Assistant URLs with one-tap copy (Nabu Casa, Tailscale MagicDNS/100.x/serve/funnel, Cloudflare Tunnel, DuckDNS, HA network URLs, plus custom entries from *Configure → 🌍 Friends & remote access*). Only administrators can see this overview.

## Troubleshoot

- **Card missing.** Check the location selected under **Configure → 🏠 Intercom & card → Show the card**. If you use YAML, check the card type and the dashboard view. See [installation and setup](Installation-and-Setup).
- **Tab missing.** Check whether that feature is enabled and whether your Home Assistant user has access. An administrator can block [areas per user](Settings#22--allowed-areas-per-user-user_access). Camera tabs and statistics can be hidden on individual devices.
- **Call controls missing.** Check the browser's microphone and camera permissions. See [troubleshooting](Troubleshooting-and-FAQ).
