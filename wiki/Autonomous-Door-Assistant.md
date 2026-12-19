🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Autonomer-Türassistent)

## Autonomous door assistant (preview)

When someone presses the doorbell, ChatAssistant talks to them through the doorbell. The template asks who’s there and handles visitors and parcel deliveries differently. **The assistant never opens the door automatically.** Autonomous mode disables the unlock script and push unlocking for this profile.

Audio was tested on the Eufy T8200. The conversation flow has yet to be tested in everyday use. ChatAssistant tries to share an existing Eufy live stream and leaves it running afterwards. Uninterrupted video during a conversation has yet to be verified on the device.

## Set up a door station

1. Check that Home Assistant has access to FFmpeg and an Assist pipeline with speech-to-text (STT) and text-to-speech (TTS). The doorbell must support live streaming and talkback through `eufy-security-ws`. Use the WebSocket only on a trusted network without port forwarding.
2. Open **Settings → Devices & services → ChatAssistant → Configure → Doorbell → Doorbell image & live view**. Create or edit a [doorbell profile](Doorbell). Name it, select a ring entity and camera, and enable the profile.
3. Enter the WebSocket server address under **Eufy WS URL** using `ws://` or `wss://` without credentials. Enter the doorbell serial number and select the **Assist pipeline for autonomous mode**. Enabling **Listen for Eufy rings directly** replaces the entity trigger with the Eufy signal in autonomous mode.
4. Under **Indoor alerts after each reply**, optionally select mobile push, Echo or a media player. Alerts report categories such as a parcel delivery. Quiet hours apply to all targets. Speakers only announce alerts when at least one person in Home Assistant is `home`.
5. Leave **Parcel placement approval sensor** empty until you’ve reviewed the location below. Select the template for the conversation flow. Save the profile with the assistant **Off** if you want to try a text simulation first.
6. As an administrator, open **Settings → Doorbell** in the ChatAssistant card. Choose the mode for your station and select **Apply**. ChatAssistant reloads and active calls may end.

| Mode | When someone rings |
| --- | --- |
| Off | The door assistant stays off. |
| Assisted | A station handles the conversation through the existing AI door assistant. Enable it and select its pipeline under **Doorbell → AI door assistant** in the integration options. |
| Autonomous | The doorbell speaks and listens directly. Press the physical doorbell button to test the device. |

## Allow parcel drop-off

The template asks the carrier whether a signature is required. If the answer is yes, it requests help indoors. If the answer is no and the sensor grants clearance, it says **“You can leave the parcel behind the house.”** Check that this location suits your home.

Select a `sensor` entity in the profile. Have it report the carrier name, for example `DHL`, only for a delivery expected today. The state must match the detected carrier exactly, ignoring case. The template recognises DHL, DPD, GLS, Hermes, UPS and Amazon. The last update (`last_updated`) must be from today and at most 30 minutes old. Without clearance, the template routes to the help step. Keep the drop-off location in the protected step only.

## Edit and test the flow

Select **Edit flow** at the station. Start with the template.

1. Select a step or **Add step**. Enter the prompt and choose **Free text**, **Yes or no**, **Choice** or **Closing message**. Choose **Set as start** for the opening step. The arrows only reorder the list.
2. Pick a destination for each branch. Separate keywords within a rule with commas, for example `parcel, delivery`. The first matching rule wins. A choice needs at least one rule. Connect all steps without loops, with up to 40 steps per flow.
3. Give each question a time limit of 1 to 30 seconds and an **On timeout** destination. **Ask again once** gives the visitor another chance to reply, for example after silence. Leave it blank to skip the retry.
4. Select **Test run**. In the English template, enter “DHL” and then “No”. If the simulator repeats the question in English, enter “No” again. The template follows the branch without delivery clearance. Use **Start over** and **Silence** to check timeouts. The simulation uses text only, with no devices, notifications or real sensor data.
5. Return to **Edit** and select **Save**. If the template is still active, select **Custom flow → Apply** at the station. Confirming **Restore template** deletes the custom flow and unsaved edits. To switch temporarily, just select **Template** at the station and apply it.

### Requests for repetition and switching to English

With **Automatically respond to requests for repetition** enabled, “Pardon?” or “Wie bitte?” repeats the current question without using the extra reply attempt. In a German conversation, “English please” repeats the question in English and switches the rest of the dialogue to English. After three repetitions in one step, another request calls for help and ends the dialogue. “Stop” cancels the conversation.

STT and TTS each switch languages only if the provider supports English. For custom steps without English text, the assistant uses standard English phrases. Check them in a test run.

## Events and indoor decisions

`chatassistant_door_step` reports `session`, `step`, `number` (step counter) and `timestamp`. Examples of `step` include `K` (start), `B` (first prompt), `repeat`, `language_en`, `failed` and `ended`. The event contains no conversation text.

Enable **Ask inside (does not open the door)** on a closing message. Wait for `chatassistant_door_decision` with `state: requested`. The admin service `chatassistant.door_decision` accepts one response for that `session`, either `answer: true` or `answer: false`, within at most 15 seconds. The resulting event reports `yes`, `no`, `expired` or `cancelled`. Even “Yes” leaves the lock untouched.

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

ChatAssistant stores no conversation audio. For a text transcript, enable **Save call transcripts** in the integration options and **Ask for transcript consent** in the doorbell profile. Only an explicit “Yes” or “Ja” allows the subsequent dialogue to be saved for administrators. “No” continues the conversation without a transcript.

Speech recognition processes the visitor’s reply to the consent question itself. Choose local STT and TTS providers to keep speech and text in your home. Echo and mobile push send alert categories to external services.

## Troubleshooting

* **No conversation** – Check the active profile, mode and ring signal. A simulated ring does not start an autonomous conversation. A second visit cannot start while one is in progress.
* **No sound or early cut-off** – Check the WebSocket address, serial number, talkback, FFmpeg and both speech services. The profile timeout limits the entire conversation. Try closing the live view first.
* **No indoor alert** – Check targets, quiet hours and presence. A `delivery_failed` step indicates a notification failure.
