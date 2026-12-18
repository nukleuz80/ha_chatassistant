🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Assist-Nebenstelle) · [Landline](Landline-via-FRITZBox)

# Set up and test the `*44` Assist extension

Start with an audio check, then ask a local voice assistant a question and finally use the keypad to check the sun’s position. You can stop after any stage. The ChatAssistant card can stay closed.

## Before you start

This guide covers **ChatAssistant 3.0.0-beta.8** and **Telefon (ChatAssistant) 2026.12.9** on the same Home Assistant system. If needed, install the phone app as described in [step 2 of the landline guide](Landline-via-FRITZBox). You can leave both provider lines unconfigured for this test.

The extension is off by default. Only a SIP phone registered directly with the app can call it. Your FRITZ!Box can provide Wi-Fi. Calls to `*44` through its phone system or either provider line are blocked because internal and external callers can look identical there.

Use a trusted private IPv4 network (`10.0.0.0/8`, `172.16.0.0/12` or `192.168.0.0/16`). SIP and RTP audio are unencrypted. Anyone who can monitor the traffic can also read keypad digits. Keep ports closed to the internet and disable any incoming call forwarding to this account.

## Connect the phone app to ChatAssistant

1. Open **Settings → Apps → Telefon (ChatAssistant) → Configuration**. Keep your existing `secret` or generate a random shared secret of at least 16 characters. Letters and digits are a simple choice.
2. Enable **Internal Assist extension (\*44)** (`assist_enabled`). For **Separate password for caassist** (`assist_password`), generate at least 20 random characters using only `A–Z`, `a–z`, `0–9`, `_` and `-`.
3. This password must differ from `secret`, `sip_password`, `sip2_password` and the card’s SIP password derived from `secret`. Leave `listen_lan` and `debug` off. If the password fails any check or either switch is on, the app silently disables the extension.
4. Save, restart the app and open **Log**. Look for `Manager 127.0.0.1:5038` in the `Asterisk startet` line. With both provider lines unconfigured, `nur der Echo-Test (*43) geht` means only the card’s echo test is available and `*44` is off. There is no positive status message. With a provider line configured, even this warning is absent. Confirm the extension works in stage 1.
5. Go to **Settings → Devices & services → ChatAssistant → Configure → Landline**. Enable **Use landline**. Enter exactly `127.0.0.1` as the app address and the same `secret` as in step 1. Keep the default ports AMI `5038` and WebSocket `8188`. Save to test the connection.

The **Landline connected** sensor tracks provider registration. If you have no provider line, check its attributes for `app_connected` set to `true`. This confirms that ChatAssistant is connected to the app.

## Register a SIP phone

Choose **one** device. A second registration can replace the first. The `listen_lan` switch controls access to the app’s management interface. The phone can reach the SIP port with this switch off.

| Phone setting | Value |
| --- | --- |
| Server / registrar / domain | Private IPv4 address of the HA host on your network. On the phone, `127.0.0.1` points back to the phone itself. |
| Server port and transport | `5070` over UDP. The app’s `sip_port` setting is for the provider line. |
| Username and authentication ID | `caassist` |
| Password | The app’s `assist_password` |
| Audio | G.711 A-law (PCMA) or µ-law (PCMU) |
| Keypad tones (DTMF) | RFC 4733 over RTP |

- **Mobile softphone such as Linphone:** Join your home Wi-Fi, allow microphone access and add an existing SIP account using the table above. If there is a single server field, append `:5070` to the address.
- **IP desk phone:** Open the phone’s account settings, add a separate SIP line using the table above and enable registration. Select that line before dialing.

## Stage 1 – Listen for an echo

1. Under **Settings → Voice assistants**, make sure no assistant is named exactly `*44`. Temporarily rename it if needed.
2. Wait until the phone shows the account as registered. Dial `*44` on that account, say “Testing, one, two” and pause.
3. You should hear your own voice played back. Hang up. The card has a separate echo test on `*43`.

## Stage 2 – Ask a local voice assistant

1. Download a model on your local Ollama server and disable cloud features. Under **Settings → Devices & services → Add integration**, add **Ollama** using its local server address. Create a conversation agent with that model. Leave tools and Home Assistant control disabled. The extension rejects models with `cloud` in the name, remote models and models without architecture information.
2. Set up local speech-to-text (STT, e.g. Whisper) and text-to-speech (TTS, e.g. Piper). Connect both to Home Assistant through **Wyoming Protocol**. STT must accept 16 kHz, 16-bit mono WAV/PCM. TTS must return 16-bit mono WAV.
3. Use private IP addresses or loopback addresses such as `localhost` for services reachable there. Wyoming apps can also use `core-whisper`, `core-speech-to-phrase` and `core-piper`. Choose services that do not store or forward content. There is no cloud fallback.
4. Under **Settings → Voice assistants**, create exactly one assistant (pipeline) named `*44`. Select the Ollama agent, both Wyoming services and matching languages, e.g. English. Save and dial `*44` again. The name enables the dialog on the next call.
5. Wait for the full notice. In English you’ll hear “Local voice assistant. Your speech is processed locally. Please ask a short question.”
6. Ask “What is three plus four?” and pause for at least 0.6 seconds. Listen for the answer on the handset. You can interrupt it with another question. Each question starts without conversation history. Hang up to finish, even during an answer.

Each call has a **30-second** limit including setup and processing. Each question can last up to **8 seconds**. Answers are limited to the first 300 characters, and each audio response plays for up to 15 seconds.

## Stage 3 – Check the sun’s position with the keypad

1. Keep the stage 2 pipeline active. The shortcut is off by default. Open `secrets.yaml` in the Home Assistant configuration folder and add the following line at the top level. Replace the example digits with six random digits of your own. Keep the quotes and use this PIN only here.

   ```yaml
   chatassistant_sun_pin: "047295"
   ```

2. Save the file. Changes apply on the next call. Remove the entry to disable the shortcut.
3. Dial `*44`. Wait for the notice to finish and open the keypad. Before asking any voice question, enter your PIN immediately followed by `*1#`, e.g. `047295*1#`. You have **one attempt per call** and **10 seconds from the first key**.
4. You’ll hear “The sun is above the horizon.”, “The sun is below the horizon.” or “The position of the sun is unknown.” Hang up afterwards. The shortcut only reads `sun.sun` and cannot control devices.

Wrong, late or incomplete entries produce no announcement. Hang up and call again. Three wrong PINs entered in the complete format lock the shortcut for **5 minutes** across all calls to the extension, including simultaneous calls. A correct PIN before the third failure resets the count. The lock ends when the timer expires or the integration reloads. Voice questions still work on a fresh call.

## Troubleshooting

| Symptom | Possible cause | What to do |
| --- | --- | --- |
| Cannot connect or call ends immediately | Wrong server, manager disconnected or two sessions already active | Check the HA address and UDP 5070 on the phone. Check `127.0.0.1` and `secret` in ChatAssistant. End other test calls. |
| Registration fails | Account disabled or password mismatch | Check app options and network range, restart the app and register `caassist` with `assist_password`. |
| Silence | Microphone blocked, wrong codec or RTP blocked | Allow microphone access, select G.711 and check the audio path to the app on your private network (UDP 10000–10200). |
| Echo instead of Assist | No matching pipeline loaded | Set the name to exactly `*44`, save and redial. |
| Call ends before the notice | Duplicate pipeline name or incompatible service | Keep one matching pipeline and check local addresses, model, tools, languages and audio formats. |
| PIN has no effect | Wrong format, too early, too late or after a question | Check for six quoted digits and RFC 4733. Redial and enter `PIN*1#` just after the notice. |
| Even the correct PIN gets no response | Possible lock after three failures | Wait five minutes from the third failure and call again. |

For targeted diagnostics, add `custom_components.chatassistant.assist_media: debug` under `logger` → `logs` in the Home Assistant logger configuration. This logger records no conversation content or PINs. `AudioSocket unavailable` indicates a connection problem, `Local Assist call ended` a general interruption and `Phone shortcut unavailable` an error reading the secrets file. Some interruptions produce no log entry. Keep app debug and verbose provider logging off.

## Test checklist

- [ ] Stage 1 – I hear my own voice on `*44`.
- [ ] Stage 2 – I hear the notice and a relevant answer.
- [ ] Hanging up during an answer stops playback. A new call starts with the notice.
- [ ] Stage 3 – The correct PIN followed by `*1#` plays the sun announcement.
- [ ] Lockout test – On three separate calls I enter a wrong six-digit PIN followed by `*1#`. On the fourth call the correct entry gets no response. After five minutes a fresh call with the correct entry plays the announcement again.
