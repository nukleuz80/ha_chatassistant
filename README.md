<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="560">

# ChatAssistant: video intercom, doorbell and baby monitor for Home Assistant

ChatAssistant is a video intercom, doorbell console, baby monitor and messenger for Home Assistant. Call or chat between dashboards, see who is at the door, and connect your landline (SIP or FRITZ!Box), WhatsApp, Telegram, Signal, Matrix, Discord or an Xplora watch.

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)** &nbsp;|&nbsp; **[📚 Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki)**

[![Open in the Marketplace](https://img.shields.io/badge/Marketplace-Open%20Repository-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)
[![Add Integration](https://img.shields.io/badge/Home%20Assistant-Add%20Integration-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)
[![Release](https://img.shields.io/github/v/release/nukleuz80/ha_chatassistant?include_prereleases&label=Release&style=flat-square)](CHANGELOG.md)
[![Privacy](https://img.shields.io/badge/GDPR-Privacy%20Policy-green.svg?style=flat-square)](PRIVACY.md)
[![Wiki](https://img.shields.io/badge/Docs-Wiki-6f42c1.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki)
[![Calls: WebRTC encrypted](https://img.shields.io/badge/Calls-WebRTC%20encrypted-green.svg?style=flat-square)](docs/DATA_FLOWS.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](LICENSE)
![Vibe Coded](https://img.shields.io/badge/Built%20with-Vibe%20Coding-ff69b4?style=flat-square)

</div>

## At a glance

- **Call from room to room.** Every tablet, phone and PC that shows your dashboard becomes an intercom station with video and chat.
- **See who is at the door.** The live view of your doorbell appears in the card, and on all other HA pages if you want.
- **Baby monitor.** 🧪 A tablet, phone or camera listens in the nursery and alerts you when your child cries. Detection runs locally.
- **All messengers in one place.** Telegram, WhatsApp, Signal, Matrix and 🧪 Discord in the same card.
- **Landline in your dashboard.** Make calls through a FRITZ!Box or SIP provider.
- **Local first.** Calls inside your home go directly between your devices, encrypted. Cloud services are optional.

**Get started:** Click **Open in the Marketplace** above, download ChatAssistant and restart Home Assistant. Then [continue here](#get-started-in-five-minutes).

## What ChatAssistant can do

| Feature | What you can do |
| --- | --- |
| [Intercom & direct chat](https://github.com/nukleuz80/ha_chatassistant/wiki/Local-Intercom-and-House-Conference) | Voice and video calls, ring all, house conferences with guest invites and participant audio controls. Encrypted direct chat with text, media, voice messages, reactions, replies, pinning, editing, deletion, forwarding, and saving to Brainstorm or to-do lists. |
| [Dashboard & call controls](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Card-and-Usage) | Sidebar or dashboard card with tile, detail and kiosk layouts, floating call dock, 🧪 screen sharing in video calls (share from a desktop browser, view on any device), audio and camera controls, live face effects and custom ringtones. |
| [Doorbell & cameras](https://github.com/nukleuz80/ha_chatassistant/wiki/Doorbell) | Live views and camera tabs, ring overlays, visitor snapshots, door opener, quick replies and mobile notifications. |
| [Baby monitor](https://github.com/nukleuz80/ha_chatassistant/wiki/Baby-Monitor) | 🧪 Use a tablet, phone or camera as a baby monitor with local cry detection, alerts and sleep music. Can also listen for dogs, cats or smoke alarms. |
| [Friends & room codes](https://github.com/nukleuz80/ha_chatassistant/wiki/Friends-and-Remote-Connections) | Optionally [share selected sensor readings](https://github.com/nukleuz80/ha_chatassistant/wiki/Friends-and-Remote-Connections#share-entities) with another household, with an optional end date. Calls and chat between Home Assistant installations, PIN-protected friend invites, room codes with QR invitations, and optional TURN relay. |
| [Landline & SIP](https://github.com/nukleuz80/ha_chatassistant/wiki/Landline-via-FRITZBox) | Incoming and outgoing calls via FRITZ!Box or a SIP provider, FRITZ!Box or CardDAV phone book sync, mobile contact picker in supported browsers, line selection, hold and transfer. |
| [Messenger accounts](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Modules) | Telegram, WhatsApp (WAHA), Signal, 🧪 Discord and Matrix. Attachments, voice messages, search, media gallery, optional local archive, WhatsApp history import, scheduled messages, read-aloud and 🧪 messengers by voice through Assist (“Send a message to Anna …”, “What did Anna write?”, “Reply …”; switch on under Read aloud; typed input for admins only, at a voice satellite for anyone in the room). |
| [Messenger conversations](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Modules) | Replies, reactions, editing, deletion, forwarding, read receipts, typing and online status, @mentions, sending and viewing locations, per-chat drafts, chat filters, emoji picker and starred messages. Availability varies by service and chat. |
| [Family & children](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Modules#family-group-experimental) | 🧪 Connect chats from different messengers into a family group, 🧪 translate messages live, [child messenger](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Modules#child-messenger) with approved contacts, and the [grandparents network](https://github.com/nukleuz80/ha_chatassistant/wiki/Friends-and-Remote-Connections#grandparents-network-beta) (beta) for help and smoke alerts. |
| [Xplora watch](https://github.com/nukleuz80/ha_chatassistant/wiki/Xplora-Watch) | Chat with media and voice messages, quick phrases saved in your Home Assistant profile across devices, watch sharing, calls, readings, location history, watch controls, school times and reminders. |
| [Captions, transcripts & AI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transcription-Transcripts-and-AI) | Live captions, transcription of voice messages and landline calls, searchable call transcripts with export, AI summaries and analysis, AI replies and translation in direct chats, Brainstorm suggestions and weekly reviews. |
| [Call log, statistics & alerts](https://github.com/nukleuz80/ha_chatassistant/wiki/Call-Log-Statistics-and-Push) | Call history, call and messenger statistics, push with action buttons, Echo announcements, presence, muting individual contacts or chats, quiet hours, quiet mode and Do Not Disturb. |
| [Automations](https://github.com/nukleuz80/ha_chatassistant/wiki/Automations-and-Examples) · [Privacy and diagnostics](https://github.com/nukleuz80/ha_chatassistant/wiki/Privacy-and-GDPR) | Automation templates and actions, events and sensors for your own automations, retention settings, personal data export and diagnostics downloads. |

Home Assistant fetches link previews in messenger chats directly from the linked page. You can turn this off under **Privacy & retention → Fetch local link previews**.

**Feature requests are welcome!** Is there something you’d like ChatAssistant to do? [Open a new issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) and tell us what would help.

**🧪 Experimental** · These features worked in tests but have yet to be tried on a wide range of real devices. This includes screen sharing with or without audio (also with friends), scheduled Echo volume and its exceptions, passive stations and reachability on all HA pages, and the Discord module.

**How did it work for you?** [Open a new issue](https://github.com/nukleuz80/ha_chatassistant/issues/new) to tell us what worked and what went wrong. Include your device and browser or app. Reports on experimental features are especially helpful.

## Baby monitor (experimental)

A tablet, phone or camera in the nursery becomes a baby monitor. Watch and listen on another device and get an alert when your child cries. Detection runs locally, and ChatAssistant does not store audio recordings. A screensaver and sleep music are included.

Detection can miss crying or confuse it with other sounds. Do not rely on it as the sole means of supervision. [Set up the baby monitor](https://github.com/nukleuz80/ha_chatassistant/wiki/Baby-Monitor)

## Speak through a Reolink camera

Set up a camera with a speaker in Home Assistant’s Reolink integration. In the ChatAssistant options, open **Intercom & card → Cameras**. Leave **Speak through** blank if the Reolink camera already provides the picture. If the picture comes from another integration such as Frigate, select the matching Reolink camera under **Speak through**. **Voice for typed sentences** sets whose speech output reads them. You need permission to control both cameras.

In the camera tab, tap **Speak**, allow microphone access and tap **Stop** when you finish. Turn on **Half-duplex** to mute the camera sound while you speak. Only one person can use a camera speaker at a time. Pausing the view ends the transmission.

Under **Speak typed text**, enter up to 300 characters and tap **Send**. This requires FFmpeg and uses the voice from the selected door pipeline or Home Assistant’s default Assist pipeline. If you use a cloud voice, the provider receives the text you send. Choose a local voice to keep the text at home.

## Autonomous door assistant

**🧪 Experimental** · This feature is new and its behavior may change. We welcome [feedback via GitHub Issues](https://github.com/nukleuz80/ha_chatassistant/issues/new).

When someone rings, the assistant asks who’s there and can let you know when a parcel arrives. **It never opens the door itself.**

For each doorbell, choose **Off**, **Classic AI (station)** or **Autonomous (doorbell)** with a conversation directly at the doorbell. Autonomous mode requires an Eufy doorbell with two-way audio via `eufy-security-ws`, FFmpeg and an Assist pipeline with speech-to-text (STT) and text-to-speech (TTS). Audio was tested on the Eufy T8200. Everyday use remains untested.

[Set up a station and test the conversation flow](https://github.com/nukleuz80/ha_chatassistant/wiki/Autonomous-Door-Assistant)

## Family group

**🧪 Experimental** · This feature is new and its behavior may change. We welcome [feedback via GitHub Issues](https://github.com/nukleuz80/ha_chatassistant/issues/new).

A bridge connects two to eight existing chats, even across different messengers. Set up the messengers, then select **Create bridge** in the card as an administrator. Messages from each participating chat are forwarded to the others.

Each invited chat has seven days to reply **YES** (JA) to join or **NO** (NEIN) to decline. Forwarding starts only after consent. Send **STOP** (STOPP) to leave at any time.

## Live translation

**🧪 Experimental** · This feature is new and its behavior may change. We welcome [feedback via GitHub Issues](https://github.com/nukleuz80/ha_chatassistant/issues/new).

In the integration options, open **🤖 AI & transcription → 📝 Transcription** and select an **AI task for translation** and the **Household language**. Translation stays off until you select an AI task. If you use cloud AI, the provider receives the text.

ChatAssistant then translates foreign-language messages automatically. If you turn that off, choose **Translate** from the message menu. With automatic translation on, you also see translations below other speakers’ foreign-language captions once everyone agrees to transcription.

## Screenshots

<img src="images/en/doc_start_desktop.png" alt="Start screen with stations and buttons for chat, voice and video calls" width="650">

<img src="images/en/doc_doorbell_popup_desktop.png" alt="Ring pop-up with the live view of the front door and a button to open the door" width="650">

<img src="images/en/doc_direct_chat_mobile.png" alt="Direct chat with a demo message and controls for text, attachments and voice messages" width="300">

<img src="images/en/doc_screen_share_view_desktop.png" alt="Video call where the other side shares a screen showing a chart" width="650">

## Install

You need Home Assistant 2026.11.0 or later. Open your dashboard over HTTPS to use the microphone or camera.

[![Open in the Marketplace](https://img.shields.io/badge/Marketplace-Open%20Repository-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)

- **Marketplace.** Use the button above or add `https://github.com/nukleuz80/ha_chatassistant` as a custom repository of type **Integration**. Download ChatAssistant and restart Home Assistant.
- **Manually.** Download `chatassistant.zip` from the [latest stable release](https://github.com/nukleuz80/ha_chatassistant/releases/latest), extract its contents into `/config/custom_components/chatassistant/` and restart Home Assistant.

The [installation guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-and-Setup) covers updates, optional apps and [removal](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-and-Setup#7-removing-chatassistant).

## Get started in five minutes

1. Open **Settings → Devices & services → Add integration**, choose **ChatAssistant** and confirm the first dialogs with **OK** and **Submit**.
2. Under **Place**, choose the dedicated **ChatAssistant** sidebar page or a dashboard. If you choose a dashboard, select the **View** next. At the end, Home Assistant asks for a name and area, which you can skip.
3. Open the card on two devices over HTTPS. Tap the location pin at the top of the card to change the device name.
4. Open **Chat** and tap **Voice call** (phone icon) next to the other station. On narrow screens, open **⋮ Actions** first. Choose **Answer audio only** on the second device. Allow microphone access on both devices when prompted.

Find optional modules under **Settings → Devices & services → ChatAssistant → Configure** (gear icon).

See the [quick start](https://github.com/nukleuz80/ha_chatassistant/wiki/Quick-Start) for screenshots and audio checks.

## Everyday examples

- **At the front door**, a [video call to all stations](https://github.com/nukleuz80/ha_chatassistant/wiki/Automations-and-Examples#1-doorbell-triggers-a-ring-all-video-call) lets anyone available answer the doorbell.
- **In a child’s room**, the tablet [shows calls silently from 8 pm](https://github.com/nukleuz80/ha_chatassistant/wiki/Automations-and-Examples#4-automatic-bedtime-quiet-mode). The ringtone returns in the morning.
- **When a delivery arrives**, a [parcel box contact sensor](https://github.com/nukleuz80/ha_chatassistant/wiki/Automations-and-Examples#6-parcel-alerts-for-all-local-stations) tells all local stations when the box opens.
- **On a wall tablet**, read and reply to messages in an unencrypted [Matrix room](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Modules#setting-up-matrix).

## Devices and troubleshooting

Before setup, check the [supported devices and known limitations](https://github.com/nukleuz80/ha_chatassistant/wiki/Troubleshooting-and-FAQ#supported-devices-and-known-limitations). The [entity reference](https://github.com/nukleuz80/ha_chatassistant/wiki/Entities-and-Storage#data-updates) explains when values change. [Is your station visible but silent?](https://github.com/nukleuz80/ha_chatassistant/wiki/Troubleshooting-and-FAQ#my-station-is-visible-but-does-not-ring)

## What leaves your home?

Audio and video for calls between local stations normally travel directly between your devices over encrypted WebRTC. The default connection settings can contact Cloudflare STUN to discover your public IP address. Choose **Local / Own TURN** in the privacy options to disable the built-in public STUN servers. When you use friends, room codes, messenger accounts, Xplora or cloud services for speech, AI, push or Echo announcements, the relevant connection data or content goes to the other household or provider. [Privacy guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Privacy-and-GDPR)

[See where your data goes and how to disable each connection](docs/DATA_FLOWS.md)

## Why ChatAssistant exists – and why you should test it

I built ChatAssistant for my own home. I wanted an intercom, a doorbell and a messenger in one integration that could run without the cloud. I use it every day, and I’m sharing it freely in case you find it useful too. Whether you use it as it is, adapt it to your home or give it a pass is up to you.

I use AI to help me develop ChatAssistant, and I’d love a second pair of eyes. **Bring your own AI tools to this repository.** Ask them to review the code, check it against the documented [data flows](docs/DATA_FLOWS.md) and look for vulnerabilities. Every finding helps me improve ChatAssistant for everyone.

- Found a bug, have an idea or want to ask a question? [Open an issue](https://github.com/nukleuz80/ha_chatassistant/issues/new/choose).
- Spotted a possible vulnerability? Please [report it privately](https://github.com/nukleuz80/ha_chatassistant/security/advisories/new) so users stay safe while I work on a fix. I’ll reply within 7 days and credit you in the changelog if you’d like. [How to report a vulnerability](SECURITY.md)

## Fully local transcription

ChatAssistant uses Home Assistant speech-to-text (STT). The engine you select determines whether audio leaves your home. Cloud engines such as Nabu Casa, Google and OpenAI send audio to the provider.

1. Install the **Whisper** app in Home Assistant. For German, select `de` and the `small` or `medium-int8` model. Start the app.
2. Under **Settings → Devices & services**, configure the discovered **Wyoming** integration for Whisper.
3. In **ChatAssistant → Configure → AI & transcription → Transcription**, select **Whisper** explicitly and set captions to **Home Assistant only**. This prevents a fallback to browser speech recognition if Whisper fails.

**Vosk** uses fewer resources but is generally less accurate for free speech. **Speech-to-Phrase** only handles predefined commands. **AI summaries** process the transcript separately. Leave them disabled or choose a local conversation agent such as Ollama running a local model.

## Support and community

Ask questions and share tips here:

- **Discord:** [ChatAssistant server](https://discord.gg/DEp8PMKRex)
- **Matrix:** [#chatassistant:matrix.org](https://matrix.to/#/#chatassistant:matrix.org)

Both are public. Don't share credentials, phone numbers or private messages there.

## More in the wiki

[Dashboard card and controls](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Card-and-Usage) · [Actions and events](https://github.com/nukleuz80/ha_chatassistant/wiki/Services-and-Events) · [Friends and room codes](https://github.com/nukleuz80/ha_chatassistant/wiki/Friends-and-Remote-Connections) · [Transcripts and AI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transcription-Transcripts-and-AI) · [FAQ and troubleshooting](https://github.com/nukleuz80/ha_chatassistant/wiki/Troubleshooting-and-FAQ)

