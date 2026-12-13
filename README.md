<div align="center">

<img src="brand/logo.svg?v=2" alt="ChatAssistant Logo" width="560">

**[🇩🇪 Deutsch](README_de.md)** &nbsp;|&nbsp; **[🇬🇧 English](README.md)** &nbsp;|&nbsp; **[📚 Wiki](https://github.com/nukleuz80/ha_chatassistant/wiki)**

[![Open in the Marketplace](https://img.shields.io/badge/Marketplace-Open%20Repository-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nukleuz80&repository=ha_chatassistant&category=integration)
[![Add Integration](https://img.shields.io/badge/Home%20Assistant-Add%20Integration-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/config_flow_start/?domain=chatassistant)
[![Release](https://img.shields.io/badge/Release-v2.74.2-blue.svg?style=flat-square)](CHANGELOG.md)
[![Privacy](https://img.shields.io/badge/GDPR-Privacy%20Policy-green.svg?style=flat-square)](PRIVACY.md)
[![Wiki](https://img.shields.io/badge/Docs-Wiki-6f42c1.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki)
[![E2EE](https://img.shields.io/badge/Security-DTLS--SRTP%20E2EE-green.svg?style=flat-square)](https://github.com/nukleuz80/ha_chatassistant/wiki/Friends-and-Remote-Connections)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)
![Vibe Coded](https://img.shields.io/badge/Built%20with-Vibe%20Coding-ff69b4?style=flat-square)

</div>

## What is ChatAssistant?

ChatAssistant turns your Home Assistant dashboards into a video and voice intercom. The same card lets you chat with other stations, check who rang the doorbell and connect optional messenger accounts or a landline. Start with two devices on your home network, then add the features you want.

## Highlights

<img src="images/en/doc_start_desktop.png" alt="Start screen with stations and buttons for chat, voice and video calls" width="650">

- **Talk from room to room.** Call a station, ring all nearby stations or meet in the house conference. You can also chat without starting a call. [Intercom and house conference](https://github.com/nukleuz80/ha_chatassistant/wiki/Local-Intercom-and-House-Conference)
- **See who is at the door.** Open a camera tab or show the live view when someone rings. [Doorbell guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Doorbell)
- **Bring your conversations together.** Connect Telegram, WhatsApp, Signal, Matrix or Discord, chat with an Xplora watch or make landline calls through your FRITZ!Box. [Messenger guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Messenger-Modules) · [Landline guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Landline-via-FRITZBox)

<img src="images/en/doc_direct_chat_mobile.png" alt="Direct chat with a demo message and controls for text, attachments and voice messages" width="300">

## Install

You need Home Assistant 2026.11.0 or later. Open your dashboard over HTTPS to use the microphone or camera.

- **Marketplace.** Use the button above or add `https://github.com/nukleuz80/ha_chatassistant` as a custom repository of type **Integration**. Download ChatAssistant and restart Home Assistant.
- **Manually.** Download `chatassistant.zip` from the [latest stable release](https://github.com/nukleuz80/ha_chatassistant/releases/latest), extract its contents into `/config/custom_components/chatassistant/` and restart Home Assistant.

The [installation guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Installation-and-Setup) covers updates and optional apps.

## Get started in five minutes

1. Open **Settings → Devices & services → Add integration** and choose **ChatAssistant**.
2. Select a dedicated sidebar page or add the card to an existing dashboard view.
3. Open the card on two devices. Give each station a name and allow microphone access when prompted.
4. Choose the other station on **Start**, place a voice call and accept it on the second device. Use the chat button if you want to send a message first.

See the [quick start](https://github.com/nukleuz80/ha_chatassistant/wiki/Quick-Start) for screenshots and audio checks.

## What leaves your home?

Audio and video for calls between local stations normally travel directly between your devices over encrypted WebRTC. The default connection settings can contact Cloudflare STUN to discover your public IP address. Choose **Local / Own TURN** in the privacy options to disable the built-in public STUN servers. When you use friends, room codes, messenger accounts, Xplora or cloud services for speech, AI, push or Echo announcements, the relevant connection data or content goes to the other household or provider. [Privacy guide](https://github.com/nukleuz80/ha_chatassistant/wiki/Privacy-and-GDPR)

## More in the wiki

[Dashboard card and controls](https://github.com/nukleuz80/ha_chatassistant/wiki/Dashboard-Card-and-Usage) · [Friends and room codes](https://github.com/nukleuz80/ha_chatassistant/wiki/Friends-and-Remote-Connections) · [Transcripts and AI](https://github.com/nukleuz80/ha_chatassistant/wiki/Transcription-Transcripts-and-AI) · [FAQ and troubleshooting](https://github.com/nukleuz80/ha_chatassistant/wiki/Troubleshooting-and-FAQ)
