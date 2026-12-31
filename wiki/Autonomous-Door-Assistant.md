🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Autonomer-Türassistent)

## Autonomous door assistant (preview)

When someone presses the doorbell, ChatAssistant talks to them through the doorbell. The default flow asks who’s there and handles visitors and parcel deliveries differently. **The assistant never opens the door itself.** Autonomous mode also removes the **Open door** button from the push notification. If you chose an unlock script in the profile, you can still run it by hand in the card.

Audio was tested on the Eufy T8200. The conversation flow has yet to be tested in everyday use. ChatAssistant tries to share an existing Eufy live stream and leaves it running afterwards. Uninterrupted video during a conversation has yet to be verified on the device.

## Before you start

You need a doorbell that can play speech and stream audio through `eufy-security-ws`, its serial number and the server address. Keep the server on a trusted network without port forwarding. Home Assistant needs FFmpeg and a voice assistant that can both listen and speak. Choose local speech services to keep audio and text in your home.

## Set up a door station

1. Open **Settings → Devices & services → ChatAssistant → Configure → 🚪 Door assistant → 🔔 Doorbells and operating mode**. Choose a [doorbell](Doorbell) or add one. The first setup skips the profile list. If there is only one camera, the form uses it automatically. Select the doorbell button if Home Assistant could not find it.
2. Under **Who answers the doorbell?**, choose **The doorbell answers**. The default is **Off**. **Classic AI (station)** uses a separate station at the door and has [its own settings](Settings#visit-types).
3. Check the voice assistant. If only one can listen and speak, its name appears above the form. Otherwise select one. A previously saved choice stays available even if it is offline.
4. Choose who gets notified after each reply. Leave the field empty to keep alerts off. Phones can receive replies and messages. Speakers only announce categories when someone is home. Quiet hours apply.
5. Open **Advanced**. For Eufy doorbells, enter the **Eufy WS URL** (`ws://` or `wss://` without credentials) and the serial number. For other cameras, optionally select a **`media_player`** speaker and enable **Check camera audio and echo now** (speaks a short test sentence aloud at the door and stores the measured delay). Without a passed check, autonomous mode cannot be enabled for cameras. Leave the conversation flow on **Default** and parcel clearance empty until you have reviewed the location. Save. ChatAssistant reloads and may end active calls.

| Camera type | Hear | Speak | Tested on real hardware |
| --- | --- | --- | --- |
| Eufy | Eufy livestream | Eufy talkback | Yes (audio tested on Eufy T8200; daily conversation flow pending) |
| Reolink camera | HA camera stream (audio) | Reolink Baichuan | Partial (speaking & hearing tested on real camera; autonomous dialog pending) |
| Camera + `media_player` | HA camera stream (audio) | `media_player.play_media` | No (not yet tested on real hardware) |

You can change the camera, button, timeout, notification rules and other optional settings under **Advanced**. Listening for Eufy rings directly replaces the button signal in autonomous mode.

## Hear the greeting without ringing

Open **Settings → Doorbell** in the card as an administrator. **Not ready** shows the next step. Follow the link and reopen the tab after saving. **Ready** means the settings are complete. It does not check the speaker.

Tap **Play greeting at the doorbell** to play the standard greeting aloud in the card language. The test only runs on request and does not start a conversation. Check the result next to the button and listen at the door. If the button is missing, check that this station can see the doorbell, the profile name is unique and no conversation is running.

## During a visit

The ring window shows what the assistant is doing: **Assistant speaking**, **Assistant listening** or **Assistant thinking**. Tap **Take over** to speak through the doorbell when intercom is available. You may need to allow microphone access. Without intercom, taking over stops the assistant so you can answer in person. A **Quick reply** speaks the selected text. **End** stops the conversation. None of these actions opens the door.

If the visitor agreed to the transcript, their last sentence appears below. Without consent the sentence never reaches the card. It is not written to the log or to the event bus.

At the end the window briefly shows the result: **Parcel**, **Message** (a message when nobody is home was saved), **Visitor** or **Nobody answered**. If you take over, it shows **Conversation taken over**. A detected parcel or a message stays the result, otherwise it counts as a visitor. If the conversation is aborted or fails, the card shows what was detected until then, otherwise **Nobody answered**. Only administrators at the ringing station see this.

## Reply from your phone

If you select a phone with the Companion app under **Who gets notified after each reply?**, the notification shows what the visitor said and up to four buttons:

| Button | What happens |
| --- | --- |
| **I’ll be right there** | The doorbell speaks the text. |
| **Please leave it here** | The doorbell speaks the text. The button only appears when parcel drop-off is allowed. |
| **Please come back tomorrow** | The doorbell speaks the text. |
| **I’ll take over** | The assistant stops without an announcement so you can speak yourself. |

Each reply ends the conversation. Change the texts in the doorbell profile under **Advanced** using **Quick replies (German)** and **Quick replies (English)**. If the visitor declines the transcript, the notification leaves out what they said. Speakers never read it aloud.

## Message when nobody is home

1. In the doorbell profile, select people, switches or zones under **Presence entities**. `home`, `on` or an occupied zone means that someone is home. Without a selection, the flow stays as it is.
2. Select at least one phone under **Who gets notified after each reply?**.
3. Set **Close overlay after** long enough. This time limits the whole conversation.

If nobody is home, the assistant tells the visitor so and asks whether they would like to leave a message. After a “Yes”, the visitor has 20 seconds. The selected phones receive the text and a protected link to the audio. The message is available for 24 hours. Home Assistant then deletes the file at the next cleanup, every 6 hours and at startup. Quiet hours apply here too.

> [!NOTE]
> This tells the visitor that nobody is home. Leave the field empty if you do not want that.

## Greet known faces

If Home Assistant already has face recognition, the assistant can greet Grandma with “Hello Grandma, I will let them know.” instead of asking who is there. ChatAssistant does not recognize faces itself. It only reads the name reported by, for example, Frigate, Double Take, CompreFace or a Eufy camera.

1. In the doorbell profile, select the entity that provides the recognized name under **Known faces: source**. The fields only appear once there is a suitable entity.
2. Under **Known faces: names and form of address**, enter one line per person, for example `erika = Grandma`. The name from the face recognition goes on the left.
3. Leave the **time window** at 20 seconds, or extend it if your camera is slower.

The assistant then asks the house as usual. If nobody is home, it offers to take a message. The name only appears in the notification on your phone, while speakers announce **“Known visitor at the door.”** In this case, the assistant does not ask about the transcript. Unknown faces and unavailable sources do not change the flow.

> [!WARNING]
> A camera can be fooled with a photo. A recognized face therefore never opens the door and never clears a parcel drop-off. Check for yourself before you open.

Face recognition processes biometric data. Only train people who have agreed.

## Allow parcel drop-off

The default flow asks the carrier whether a signature is required. If the answer is yes, it requests help indoors. If the answer is no and the sensor grants clearance, it says **“You can leave the parcel behind the house.”** Check that this location suits your home.

Select a `sensor` entity in the profile. Have it report the carrier name, for example `DHL`, only for a delivery expected today. The state must match the detected carrier exactly, ignoring case. The default flow recognises DHL, DPD, GLS, Hermes, UPS and Amazon. The last update (`last_updated`) must be from today and at most 30 minutes old. Without clearance, the assistant does not name a drop-off location. Keep the drop-off location in the protected step only.

## Edit and test the flow

Open **Configure → 🚪 Door assistant → 💬 Autonomous (doorbell): conversation flow** and select the doorbell. The form starts with the default flow.

1. Under **Conversation steps**, open a step or add one. Each step needs its own **Step ID** made of lowercase letters, digits and underscores, for example `parcel_question`. Enter the **Prompt** and, if you like, the **English prompt**, each up to 300 characters.
2. Select the **Response type** and connect the steps using their IDs. **First step ID** sets the starting point.

| Response type | What you enter |
| --- | --- |
| **Free text** | **Next step ID** and, if needed, **Rules in evaluation order** |
| **Choice** | At least one rule and the **Next step ID** for anything else |
| **Yes or no** | **Step for yes** and **Step for no** |
| **Presence** | **Step for yes** and **Step for no**, without a prompt. The presence entities decide which way to go. |
| **Message** | Only the prompt. Offers to take a message and ends the conversation. |
| **End** | Only the prompt. Optionally **Ask a yes/no question indoors** |

3. A rule consists of **Keywords** and the **Next step ID**. The first matching rule wins. You can use 20 rules per step and 24 keywords per rule.
4. Give each question a **Wait in seconds** value from 1 to 30 and a **Timeout step**. A **Retry prompt** gives the visitor another chance to reply, for example after silence. Leave it blank to skip the retry.
5. If a step names the drop-off location, turn on **Require delivery clearance** and enter the **Step without delivery clearance**.
6. Under **Action on submit**, select **Test flow without devices**. Enter one answer per line under **Test answers**, for example “DHL” and “No” below it. An empty line stands for silence. After you submit, the form shows the IDs of the visited steps. The test uses text only, with no devices, notifications or real sensor data, and saves nothing.
7. Set the action to **Save** and submit. Then select **Custom** under **Conversation flow (experimental)** in the doorbell profile.

A flow can have 40 steps, not counting **Presence** and **Message**. Every step must be reachable and loops are not allowed. If something is wrong, the form shows the number of the step. **Delete custom flow and restore default** discards your changes. To switch temporarily, just select **Default** in the doorbell profile.

### Requests for repetition and switching to English

With **Repeat automatically and detect English** enabled, “Pardon?” or “Wie bitte?” repeats the current question without using the extra reply attempt. In a German conversation, “English please” repeats the question in English and switches the rest of the dialogue to English. After three repetitions in one step, another request calls for help and ends the dialogue. “Stop” cancels the conversation.

STT and TTS each switch languages only if the provider supports English. For custom steps without English text, the assistant uses standard English phrases. Check them in a test.

## Events and indoor decisions

`chatassistant_door_step` reports `session`, `step`, `number` (step counter) and `timestamp`. Examples of `step` include `K` (start), `known` (known face, without the name), `B` (first prompt), `repeat`, `language_en`, `failed` and `ended`. The event contains no conversation text.

Turn on **Ask a yes/no question indoors** on a step of type **End**. Wait for `chatassistant_door_decision` with `state: requested`. The admin service `chatassistant.door_decision` accepts one response for that `session`, either `answer: true` or `answer: false`, within at most 15 seconds. The resulting event reports `yes`, `no`, `expired` or `cancelled`. Even “Yes” leaves the lock untouched. Use `reply` instead of `answer` to speak one of the [phone replies](#reply-from-your-phone) from an automation. All fields are listed under [Services & Events](Services-and-Events#chatassistantdoor_decision).

This sample automation immediately answers **every** such request with “No”. Enable it only for testing.

```yaml
alias: Decline door assistant requests during testing
triggers:
  - trigger: event
    event_type: chatassistant_door_decision
    event_data:
      state: "requested"
actions:
  - action: chatassistant.door_decision
    data:
      session: "{{ trigger.event.data.session }}"
      answer: false
```

## Privacy

ChatAssistant stores no audio of the conversation. The only exception is the [message when nobody is home](#message-when-nobody-is-home), and only after an explicit “Yes”. For a text transcript, enable **Save call transcripts** in the integration options and **Ask for transcript consent** in the doorbell profile. Only an explicit “Yes” or “Ja” allows the subsequent dialogue to be saved for administrators. “No” continues the conversation without a transcript.

Speech recognition processes the visitor’s reply to the consent question itself. Choose local STT and TTS providers to keep speech and text in your home. Echo and mobile push use external services. Echo only receives the alert category, mobile push also what the visitor said and the message they left.

## Troubleshooting

* **No conversation** – Check the active profile, mode and ring signal. A simulated ring does not start an autonomous conversation. A second visit cannot start while one is in progress.
* **No sound or early cut-off** – Check the WebSocket address, serial number, talkback, FFmpeg and both speech services. The profile timeout limits the entire conversation. Try closing the live view first.
* **No indoor alert** – Check targets, quiet hours and presence. A `delivery_failed` step indicates a notification failure.
