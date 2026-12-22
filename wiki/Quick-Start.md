🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Schnellstart)

From installation to your first encrypted video call or house conference in five steps.

## 1. Install & Add Integration

Install ChatAssistant via Marketplace (see [Installation & Setup](Installation-and-Setup)) and start setup using the button below or **Settings → Devices & services → Add integration → ChatAssistant**.

[![Add ChatAssistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)

## 2. Add the Card to a Dashboard

Under **Place**, choose the dedicated **ChatAssistant** sidebar page or a dashboard. If you choose a dashboard, select the **View** next. At the end, Home Assistant asks for a name and area, which you can skip.

A new Home Assistant has no dashboard to choose yet, because the automatic overview stays unchanged. Use the sidebar page in that case.

To place the card manually, select **No, I will add the card myself**. Then edit your dashboard, tap **+** in a section and open the **By card** tab. Search for **ChatAssistant Card** there. For a dashboard managed in YAML, use:

```yaml
type: custom:chatassistant-card
title: ChatAssistant
layout: detail
```

Use `layout: tile` for a compact single-row card on main dashboards, or `layout: panel` for a wall kiosk display. Optionally set `door_entity: lock.front_door` to unlock your door directly from the call overlay.

## 3. Name Your Station & Test Audio

1. Open the card on two devices over HTTPS, such as a tablet and a smartphone.
2. Tap the location pin at the top of the card or go to **⚙️ Settings → Device → Name → Change**. Enter a distinctive name such as “Hallway tablet” and tap the checkmark (**Save name**).
3. In the card, go to **⚙️ Settings → Calls & sound**. Next to **Microphone & sound**, tap **Open**.
4. Tap **Preview** and allow microphone and camera access. Choose your microphone, camera and, if your browser supports it, speaker. Check the level meter and play the **Test sound**.
5. Tap **Start microphone test**. Speak for four seconds and listen to the recording. You can also choose separate ringtones for **Calls** and **Landline**.
6. At the very bottom, tap **Save settings & close**.

## 4. Start Your First Call, Direct Chat or House Conference

<div align="center">

| Chat tab (Desktop) | Chat tab (Mobile) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_start_desktop.png" alt="Desktop Chat tab showing house conference, stations, and chat, audio, and video actions per contact" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_start_mobile.png" alt="Mobile Chat tab showing compact contact rows with action menu for chat and calls" width="240"> |
| <sub>Start a house conference, ring all stations, or tap to open a direct chat or call</sub> | <sub>Compact mobile layout: open ⋮ to start a chat, voice call, or video call</sub> |

| Direct Chat (Desktop) | Direct Chat (Mobile) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_direct_chat_desktop.png" alt="Direct chat on desktop with message input, media attachment, emoji, and voice message buttons" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_direct_chat_mobile.png" alt="Direct chat on mobile with message input and send button" width="240"> |
| <sub>Chat without a call: send text, photos/videos, voice messages, or emoji</sub> | <sub>Narrow mobile view: read messages, reply, and send attachments</sub> |

| Incoming Call (Desktop) | Incoming Call (Mobile) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_incoming_call_desktop.png" alt="Incoming video call on desktop with buttons to answer and decline" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_incoming_call_mobile.png" alt="Incoming video call on a phone" width="240"> |
| <sub>Answer with video or audio only, decline, or send a quick reply</sub> | <sub>The same buttons stacked within easy reach of your thumb</sub> |

| Active Call / Conference (Desktop) | Active Call / Conference (Mobile) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_call_desktop.png" alt="Active call on desktop with call bar to mute, toggle camera, open chat, switch options, and hang up" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_call_mobile.png" alt="Active call on mobile with accessible controls to mute, toggle camera, and hang up" width="240"> |
| <sub>In call: mute, toggle camera, open in-call chat, switch devices, or hang up</sub> | <sub>All call controls remain reachable on narrow mobile screens</sub> |

</div>

Open **Chat**. On narrow screens, tap **⋮ Actions** to reveal the buttons next to a station.

* **Call** – Choose **Voice call** or **Video call**. In the incoming call dialog on the second device, tap **Answer audio only**. For a video call, you can also choose **Answer with video**.
* **Direct chat** – Tap the **Chat with …** speech bubble to write without a call. Messages are encrypted in transit. By default, Home Assistant stores the history, which [you can turn off](Privacy-and-GDPR).
* **House conference** – Tap **House conference**. Other stations join using the same button.
* **Broadcast** – Once at least two other local stations are listed, tap **Broadcast** to ring all available stations at once. Stations with **Do not disturb** enabled are skipped.

## 5. Connect Beyond Your Home (optional)

Find optional modules under **Settings → Devices & services → ChatAssistant → Configure**.

| Goal | Method | Guide |
| :--- | :--- | :--- |
| **Friends with Home Assistant** | **Chat → Friends → Add → Create invitation code**. Choose visibility under **For whom?** and share the one-time PIN separately from the code or QR code. | [Friends & Remote Connections](Friends-and-Remote-Connections#friends-other-home-assistants) |
| **Connection by room code** | **⚙️ Settings → Friends & remote → Room code → Set up**. Tap **New** to generate a code, then select **Copy invitation** and **Save & connect**. | [Friends & Remote Connections](Friends-and-Remote-Connections#anonymous-room-code--magic-invite) |
| **FRITZ!Box Landline** | Set up and start **Telefon (ChatAssistant)**. Under **Configure → 📞 Phone**, enable **Use the landline** and enter the secret. Then open **Phone**. | [Landline via FRITZ!Box](Landline-via-FRITZBox) |
| **Xplora watch** | Connect HA Xplora Watch and open **Xplora** as an administrator. Manage access under **Configure → 💬 Messengers → Xplora sharing**. | [Xplora watch](Xplora-Watch) |
| **Telegram / WhatsApp / Signal / Matrix / Discord** | Under **Configure**, select the corresponding entry under **💬 Messengers** and enable the module. | [Messenger Modules](Messenger-Modules) |

## Next Steps

* 📱 All card options & controls: [Dashboard Card & Usage](Dashboard-Card-and-Usage)
* 🎙️ Live captions & AI summaries: [Transcription, Transcripts & AI](Transcription-Transcripts-and-AI)
* 🤖 Build doorbell automations: [Automations & Examples](Automations-and-Examples)
