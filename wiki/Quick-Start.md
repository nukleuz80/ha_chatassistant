🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Schnellstart)

From installation to your first encrypted video call or house conference in five steps.

## 1. Install & Add Integration

Install ChatAssistant via Marketplace (see [Installation & Setup](Installation-and-Setup)) and add the hub:

[![Add ChatAssistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)

## 2. Add the Card to a Dashboard

When setup asks where to show the card, select the dedicated **ChatAssistant** sidebar page or a dashboard view. To add it later, edit your dashboard, select **Add card** and search for **ChatAssistant**. For a dashboard managed in YAML, use:

```yaml
type: custom:chatassistant-card
title: ChatAssistant
layout: detail
```

Use `layout: tile` for a compact single-row card on main dashboards, or `layout: panel` for a wall kiosk display. Optionally set `door_entity: lock.front_door` to unlock your door directly from the call overlay.

## 3. Name Your Station & Test Audio

1. Open the dashboard on two devices (e.g., a wall tablet and a smartphone over HTTPS).
2. Each device automatically picks a name (`iPhone`, `Windows-PC`, etc.). Tap the **pencil icon (`✏️`)** in the top right next to your station name to customize it for that device (e.g., `Hallway Tablet`).
3. Open **⚙️ Settings → Microphone & sound**:
   * Select microphone, camera, and speaker.
   * Verify the live preview, audio level meter, test tone, and **4-second loopback test**.
   * Choose your ringtone separately for **Calls** and **Landline**.

## 4. Start Your First Call, Direct Chat or House Conference

<div align="center">

| Start view (Desktop) | Start view (Mobile) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_start_desktop.png" alt="Desktop start view showing house conference, stations, and chat, audio, and video actions per contact" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_start_mobile.png" alt="Mobile start view showing compact contact rows with action menu for chat and calls" width="240"> |
| <sub>Start a house conference, ring all stations, or tap to open a direct chat or call</sub> | <sub>Compact mobile layout: open ⋮ to start a chat, voice call, or video call</sub> |

| E2EE Direct Chat (Desktop) | E2EE Direct Chat (Mobile) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_direct_chat_desktop.png" alt="End-to-end encrypted direct chat on desktop with message input, media attachment, emoji, and voice message buttons" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_direct_chat_mobile.png" alt="End-to-end encrypted direct chat on mobile with message input and send button" width="240"> |
| <sub>Chat without a call: send encrypted text, photos/videos, voice messages, or emoji</sub> | <sub>Narrow mobile view: read messages, reply, and send attachments</sub> |

| Active Call / Conference (Desktop) | Active Call / Conference (Mobile) |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_call_desktop.png" alt="Active call on desktop with call bar to mute, toggle camera, open chat, switch options, and hang up" width="520"> | <img src="https://raw.githubusercontent.com/nukleuz80/ha_chatassistant/main/images/en/doc_call_mobile.png" alt="Active call on mobile with accessible controls to mute, toggle camera, and hang up" width="240"> |
| <sub>In call: mute, toggle camera, open in-call chat, switch devices, or hang up</sub> | <sub>All call controls remain reachable on narrow mobile screens</sub> |

</div>

* **1:1 Call:** On the **Start** tab, all connected stations appear with a green dot. Tap **📹 Video** or **🎙️ Audio**. The remote side chooses *Accept with Video* or *Accept Audio Only* (mutual consent).
* **Direct Chat without a Call:** Tap the **💬 Chat** icon next to a contact to exchange encrypted messages or media without requesting camera/microphone access.
* **House Conference:** Tap **👥 House Conference** — additional stations can join the same dynamic multi-video grid with one tap.
* **Ring-All:** Tap **📢 Ring All** to ring every available station (skipping stations in *Do Not Disturb*).

## 5. Connect Beyond Your Home (optional)

| Goal | Method | Guide |
| :--- | :--- | :--- |
| **Friends with Home Assistant** | **Friends → Add → Create invite code** (`CAF2.…` or QR code, plus a separate PIN) | [Friends & Remote Connections](Friends-and-Remote-Connections#friends-other-home-assistants) |
| **Connection by room code** | Agree on an anonymous **Room-Code** and share via **📋 Copy invite** | [Friends & Remote Connections](Friends-and-Remote-Connections#anonymous-room-code--magic-invite) |
| **FRITZ!Box Landline** | Install `addon/telefon` and dial from the **Telefon** tab | [Landline via FRITZ!Box](Landline-via-FRITZBox) |
| **Xplora watch** | Connect HA Xplora Watch and open **Xplora** | [Xplora watch](Xplora-Watch) |
| **Telegram / WhatsApp / Signal / Matrix / Discord** | Enable per module under **Configure** | [Messenger Modules](Messenger-Modules) |

## Next Steps

* 📱 All card options & controls: [Dashboard Card & Usage](Dashboard-Card-and-Usage)
* 🎙️ Live captions & AI summaries: [Transcription, Transcripts & AI](Transcription-Transcripts-and-AI)
* 🤖 Build doorbell automations: [Automations & Examples](Automations-and-Examples)
