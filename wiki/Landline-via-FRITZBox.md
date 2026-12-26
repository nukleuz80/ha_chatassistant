🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Festnetz-ueber-die-FRITZBox)

Your ChatAssistant card doubles as a landline phone on your FRITZ!Box — complete with **phone book sync** and **custom ringtones**.

## Architecture & Benefits

```
[ Browser / HA App ] <--- WebSocket (/api/chatassistant/phone/ws) ---> [ Home Assistant ]
                                                                               |
                                                                    AMI (5038) + WS (8188)
                                                                               |
[ FRITZ!Box ] <---------- SIP (5070/UDP) + RTP (10000-10200) --------> [ addon/telefon (Asterisk) ]
```

* The lightweight add-on **Telefon (ChatAssistant)** (`addon/telefon`) registers at the FRITZ!Box as an IP telephone.
* ChatAssistant cards register with the add-on via Home Assistant (JsSIP over `/api/chatassistant/phone/ws`). This works over **HTTPS** and **Nabu Casa** with no open router ports.

> [!TIP]
> **Mobile & Direct SIP Providers:** The Telefon app supports `sipgate`, `telekom`, `easybell`, `1und1`, and `custom` SIP trunks in addition to FRITZ!Box, and cards receive configured TURN/ICE relays so landline calls work away from home.

## Step-by-Step Setup

### 1. Create an IP Telephone on the FRITZ!Box

1. Open the FRITZ!Box web UI: **Telephony → Telephony Devices → Configure New Device**.
2. Choose **Telephone (with and without answering machine) → LAN/WLAN (IP telephone)**.
3. Enter a device name (e.g. `ChatAssistant`), set a **user name** and **password**, and select the phone numbers for incoming and outgoing calls.

### 2. Install the `Telefon (ChatAssistant)` Add-on

1. Add the ChatAssistant add-on repository in Home Assistant ([one-click link](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnukleuz80%2Fha_chatassistant) or **Settings → Apps → App store → ⋮ → Repositories** → `https://github.com/nukleuz80/ha_chatassistant`).
2. Install **Telefon (ChatAssistant)** from the store (or copy `addon/telefon` locally if desired).
3. Configure the **add-on options**:
   * `fritzbox_host`: **recommended to use the IP address directly** instead of `fritz.box`, as Home Assistant containers often cannot resolve `fritz.box` via DNS. (If the FRITZ!Box stops responding, the Telefon tab and binary sensor flag it immediately.)
   * `sip_username` / `sip_password`: credentials from step 1
   * `secret`: a random string of **at least 16 characters** (no spaces or quotes)
   * `listen_lan`: `false` by default (only enable if ChatAssistant runs on a separate machine)
   * `debug`: `false` (`true` writes verbose SIP traces to the add-on log)
4. Start the add-on.

### 3. Enable in ChatAssistant

1. Go to **Settings → Devices & services → ChatAssistant → Configure → 📞 Phone**.
2. Toggle **Use landline** on.
3. Keep the prefilled local **App address** when the app is on the same host, or enter its address on your home network and the exact same **secret**. Default ports: AMI `5038`, WebSocket `8188`.
4. Saving immediately verifies connectivity to the add-on.

### 4. Connect the FRITZ!Box Phone Book (optional)

In the same configuration step under **Phone book from**:
* **Recommended:** Pick your existing **FRITZ!Box Tools** integration entry — no extra credentials needed.
* **Or `✏️` (custom login):** Enter `FRITZ!Box address`, `FRITZ!Box user`, and `FRITZ!Box password`.
  * Required FRITZ!Box permission: *FRITZ!Box settings* or *Voice messages, faxes, FRITZ!App Fon and call list*.
  * Allow TR-064 on the FRITZ!Box (*Home Network → Network → Network Settings → Allow access for applications*).
* Contacts sync every **6 hours** and are cached in `.storage/chatassistant.phonebook`, so names persist across restarts even if the FRITZ!Box is temporarily unreachable.
* Google or iCloud contacts synced by your FRITZ!Box are included automatically.
* **Without a FRITZ!Box phone book:** Enter a **CardDAV URL** with user and password, e.g. `https://contacts.icloud.com` (iCloud with an app password) or a Nextcloud or Synology CardDAV link. Use the address with `https://`: the credentials only go to the server you enter, so a redirect from `http://` to `https://` is refused. With iCloud, the lookup may move on to other iCloud servers.

FRITZ!Box and CardDAV share a limit of 5,000 contacts.

## Everyday Usage

* **Incoming calls:** All open cards show the caller’s name and number. One card per browser tab registers with the phone app. You can control the call from any card. *Do Not Disturb* declines; *Quiet mode* rings silently. Mobile push notifications (*Open* / *Decline*), optional Echo announcements and a call log entry follow. Unanswered calls emit a *Missed call* push with **Call back**.
* **Outgoing calls ("Phone" tab):** Dial pad, instant search by name or digits in the phone book (Enter / *Call* dials the top match), recent landline history for one-tap redial, plus the **`*43` echo test** to test audio without involving the FRITZ!Box.
* **During a call:** Mute, **DTMF keypad** for tone dialing (IVR menus), hang up, and optionally **Transcript**. Landline transcription stores only text labelled `Me`/`Other side` (`Ich`/`Gegenstelle` if Home Assistant is set to German); the required prompt asks whether the other party was informed and consented. No call audio is stored.
* **Dedicated ringtone:** Under **⚙️ Settings → Calls & sound → Microphone & sound**, pick a separate ringtone for **Landline** (including custom uploaded audio files).
* **Auto-reconnect:** Returning the Companion app from background automatically refreshes credentials.
- **Hold or transfer a call.** Use **Hold** to pause the call or **Transfer** to send it to another available local station. The target station must have access to the phone app.
- **Two lines.** Configure an optional second SIP provider with the `sip2_*` app options. The **Line** control in the phone tab lets you choose which line to dial from.

- **Missed calls.** The **Phone** tab counts missed calls from the last seven days at most. Opening it clears the count across all devices using your profile.

## Phone doorman

If nobody answers, an assistant can take the call. It asks the caller for their name and reason and sends you a short summary. It is off by default.

> ⚖️ **Before you switch it on, check yourself whether you may use this where you live.** In Germany, secretly recording calls is a crime (§ 201 StGB). That is why the doorman always says first what happens, and ChatAssistant stores no sound. We cannot judge whether that is enough in your case. This page is not legal advice.

**How a call works**

1. First, all cards and phones ring as usual.
2. After 25 seconds without an answer, the assistant takes the call. It says that it is an automatic assistant, that what is said is turned into text and passed on, and that callers can simply hang up.
3. It listens only after the tone. Anything said earlier is not processed.
4. If the name or reason is missing, it asks once more. The call ends after a little over two minutes at the latest.
5. You get a push with the summary and a button to call back. The call log shows the call as missed, together with the summary. If ChatAssistant is reloaded during the conversation, for example because you save settings, it may contain the text recognized so far instead, at most 200 characters.

Obvious advertising is ended politely. It appears only in the call log, without a push. When in doubt, you get the message. The AI can be wrong, so do not rely on the summary alone for important calls.

**Setup**

1. Install the current version of the app **Telefon (ChatAssistant)**. It must run on the same Home Assistant (address `127.0.0.1`).
2. Under **Settings → Voice assistants**, create an assistant in German or English with speech recognition, a voice and an AI. The AI must **not control devices**.
3. Open the ChatAssistant options, then **🤵 Phone doorman**. Choose the assistant, read the notes and confirm them.
4. Call yourself once from a number that is not in the phone book and listen to the announcement.

**Good to know**

- Numbers from the phone book always just ring. A name sent by a SIP provider does not count, because callers can choose it freely.
- If speech recognition, voice or AI are not known to run in your home, what callers say goes to that service. The announcement then says so.
- Once the assistant takes the call, all other phones stop ringing. The caller pays as with an answering machine.
- If the FRITZ!Box has its own answering machine, set it to a longer time. Otherwise it is faster.
- It takes one call at a time and at most 20 in 24 hours. If no voice is available, the phone simply keeps ringing.
- You only get the push if phones are selected and missed calls are enabled under **📱 Push to phones**. With anonymous notifications, it contains neither number nor reason.

## Internal Assist extension (`*44`)

[Set up and test the extension step by step](Assist-Extension) with SIP account settings, troubleshooting and a checklist.

The extension is off by default and works without an open card. Once enabled, it echoes your audio. Assign a dedicated Assist pipeline to ask short questions instead. Each call lasts up to 30 seconds.

**Assist stays blocked on FRITZ!Box and both provider lines.** Internal and external calls can look identical there. Caller ID cannot prove their origin. Both lines keep ringing as usual.

1. Run the phone app on the same HA system. Set the app address in ChatAssistant to `127.0.0.1`. Leave `listen_lan` and `debug` off.
2. Enable `assist_enabled` in the app. Set `assist_password` to a separate random password of at least 20 characters from `A–Z a–z 0–9 _ -`. Invalid passwords, LAN access to AMI or debug mode keep the extension locked. Restart the app to apply the options.
3. Register an internal SIP phone directly with the app at its local address using `caassist` and that password (UDP 5070, G.711). Use a trusted private IPv4 network without port forwarding. SIP and RTP are unencrypted here. Keep external call forwarding away from this account.
4. Dial `*44` on this account and play a test tone. Hanging up or reloading ends the session. For each call ChatAssistant briefly opens a separate loopback port and passes a single-use AudioSocket identifier to Asterisk over the authenticated AMI connection.

### Local questions on the handset

1. Under **Settings → Voice assistants**, create exactly one assistant named `*44`. This name enables questions on the next call. Rename the assistant to restore the echo test.
2. Choose local Wyoming services for speech recognition and synthesis (for example Whisper and Piper) and a local Ollama conversation agent with no tools or Home Assistant control. Use a downloaded model and disable cloud features on the server. Use private IP addresses, loopback or the Wyoming app names `core-whisper`, `core-speech-to-phrase` and `core-piper`. Use only trusted local services that do not forward or log content themselves.
3. Dial `*44` and wait for the spoken notice to finish. Ask a question (up to eight seconds), then pause briefly. Only the handset plays the answer. You can interrupt it by asking the next question. Each question is processed independently without conversation history.

If the name is ambiguous, a local engine is missing or the model is unsuitable, the call ends without a cloud fallback. ChatAssistant does not store the conversation or include questions or replies in phone events or logs. Hanging up stops processing.

### Check the sun position from the keypad

This shortcut is off by default. It only reads `sun.sun`. The handset announces whether the sun is above or below the horizon or its position is unknown. The keypad cannot unlock doors, query other entities or call services.

1. Set up the local `*44` pipeline above and use the phone app with DTMF support. Select RFC 4733 for DTMF on your SIP phone.
2. In Home Assistant’s `secrets.yaml`, set `chatassistant_sun_pin` to a random six-digit PIN in quotes. Use a unique PIN. Anyone who can monitor unencrypted RTP traffic on the network can also see the keys. Remove the key to disable the shortcut. Changes apply from the next call.
3. Dial `*44` and wait for the notice to finish. Before asking a voice question, enter the six digits followed immediately by `*1#`. You have ten seconds from the first key and one attempt per call. Hang up after the announcement.

Incomplete, invalid or late entries receive no response. Three incorrect PINs block the shortcut for five minutes across the entire extension, including concurrent and new calls. The block ends when the timer expires or the integration reloads. Voice questions remain available on a new call.

## Sensors & Automations

* **`binary_sensor.chatassistant_hub_landline_connected`** (`phone_connected`): `on` when the app is connected and at least one SIP line (FRITZ!Box or provider) is registered. Attributes: `app_connected`, `registered`, `error`, `calls`, `phonebook_contacts`, `phonebook_error`.
* **`chatassistant_phone_event`:** Bus event for automations (e.g., mute TV on incoming call) — see [Services & Events](Services-and-Events#chatassistant_phone_event).

## Security & Ports

The add-on uses `host_network: true`, but binds SIP (`5070/UDP`), WebSocket (`8188`), AMI (`5038`), and RTP (`10000–10200`) to the loopback interface while `listen_lan` is `false`. Never expose these ports to the internet. Cards only receive ephemeral credentials derived from `secret`; the secret itself never leaves Home Assistant.

## Troubleshoot

Select **↻** on the **Phone** tab to retry registration immediately. If the app rejects the secret, follow the Home Assistant prompt to sign in again.

If **Phone** stays on **Connecting**, check the app status, address, ports and shared secret. If the app connects but a line fails to register, check its provider settings and credentials. If calls connect but have no audio from outside your home network, check TURN in the [troubleshooting guide](Troubleshooting-and-FAQ).
