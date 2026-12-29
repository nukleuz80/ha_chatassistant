🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Automationen-und-Beispiele)

Ready-to-use YAML automations for doorbells, door release, bedtime quiet mode, landline calls, and voice transcription.

## ChatAssistant Automations Tab

Administrators get an **Automations** tab in the ChatAssistant card. It does not run
a second automation engine. It lists native Home Assistant automations that are
connected to ChatAssistant through:

1. the `ChatAssistant` label or automation category,
2. Home Assistant's related-item references, or
3. exact ChatAssistant service, event and entity references in the automation.

The tab provides a few safe starters for calls, landline, AI summaries,
transcripts, doorbells and verified door-release requests. A starter writes a
normal Home Assistant automation with an empty `actions:` list and opens the native
automation editor. ChatAssistant never executes an arbitrary automation from this
tab.

Newly created rules receive the `ChatAssistant` label and category. Existing rules
can be marked from the list. Removing the mark does not delete or modify the
automation itself.

## Xplora triggers

Find the **HA Xplora Watch** starters under **ChatAssistant → Automations → Start
a new automation**. Add conditions and actions in the Home Assistant editor.

### Notification events

Enable the corresponding notification category in **HA Xplora Watch**. The
integration checks the notification feed on its configured schedule or through
`xplora_watch.refresh_notifications`. The first check establishes a baseline.
Automations respond to newly detected events on subsequent checks. To target one
watch, add its Home Assistant device ID as `device_id` in the `event_data` filter.
[Xplora documentation](https://github.com/distante/ha-xplora-watch/blob/v1.6.0/docs/notifications.md)

#### SOS

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_sos
```

#### Call

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_call
```

#### Missed call

```yaml
alias: Missed Xplora call
mode: single
triggers:
  - trigger: event
    event_type: xplora_watch_call
    event_data:
      missed: true
actions:
  - action: persistent_notification.create
    data:
      title: Xplora
      message: The Xplora watch reported a missed call.
```

#### Xplora low battery warning

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_low_power
```

#### Watch powered on

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_power
    event_data:
      state: "on"
```

#### Watch powered off

```yaml
triggers:
  - trigger: event
    event_type: xplora_watch_power
    event_data:
      state: "off"
```

### New chat message from the watch

Enable the watch's message sensor in **HA Xplora Watch**. The first loaded
history establishes a baseline. The trigger fires when a later history refresh
returns a new message from the watch, such as when you refresh the Xplora chat.
The automation uses data from these existing refreshes.

`chatassistant_xplora_message` contains only the Home Assistant device ID
(`device_id`), the direction (`direction: incoming`), the media type
(`media_type`, such as `text` or `image`), and the Unix timestamp in
milliseconds (`timestamp_ms`). Use `event_data` to filter by device or media type.

```yaml
triggers:
  - trigger: event
    event_type: chatassistant_xplora_message
```

### Battery and charging

The starters open with an empty entity selection. Select your watch's battery or
charging entity in the editor, or replace the example entity ID in YAML. The
values update when the integration refreshes the watch status. Battery and
charging entities are available for watches with a
connected Xplora account that has guardian access.
[Xplora documentation](https://github.com/distante/ha-xplora-watch/blob/v1.6.0/docs/polling.md)

#### Battery level drops below a threshold

Adjust `below` in the editor. The trigger fires when the battery level crosses
below the threshold. In this example, a reading of exactly 20% does not fire it.

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.example_watch_battery
    below: 20
```

#### Charging starts

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.example_watch_charging
    from: "off"
    to: "on"
```

#### Charging stops

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.example_watch_charging
    from: "on"
    to: "off"
```

## Doorbell Event Starter

```yaml
alias: "Front Door: ChatAssistant Ring Notification"
triggers:
  - trigger: event
    event_type: chatassistant_doorbell_event
    event_data:
      action: ring
      profile_id: front
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "Doorbell"
      message: "Someone is at {{ trigger.event.data.profile_name }}."
```

You can preview the ring display using [`chatassistant.test_doorbell`](Services-and-Events#chatassistanttest_doorbell). The example responds only to real rings because it filters for `action: ring`. See [doorbell setup](Doorbell) for the profile and push options.

## Find the station ID

Open the card on the desired station. In **Developer tools → States**, find the ChatAssistant Hub’s **Online stations** sensor. Under `stations`, copy the `station_id` next to the matching name. In the YAML editor for a new automation, use it for `caller_id` (example 1) or `station_id` (example 4).

## 1. Doorbell Triggers a Ring-All Video Call

Replace `binary_sensor.front_door_bell` with your doorbell sensor and `entrance_station` with the entrance station ID. Keep the card open there and allow camera and microphone access. The station must be idle. When the sensor changes to `on`, Home Assistant asks the card to call all stations.

```yaml
alias: "Front Door: Ring-All Video Call"
triggers:
  - trigger: state
    entity_id: binary_sensor.front_door_bell
    to: "on"
actions:
  - action: chatassistant.call
    data:
      caller_id: entrance_station
      target_id: all
      call_mode: video
```

## 2. Wake Wall Tablets on Incoming Call (`browser_mod`)

For single stations this works without an automation: [Wake wall tablets](Settings#2-reachability-on-all-ha-pages-reachability). Use the automation to move all browsers at once.

Automatically navigates tablets to your intercom dashboard on `incoming_call` or `broadcast_incoming_call`:

```yaml
alias: "ChatAssistant: Open Intercom on Call"
trigger:
  - trigger: event
    event_type: chatassistant_call_event
condition:
  - condition: template
    value_template: >
      {{ trigger.event.data.action in ['incoming_call', 'broadcast_incoming_call'] }}
action:
  - action: browser_mod.navigate
    data:
      path: /dashboard-tablet/intercom
```

## 3. Authorized Door Unlock via Telegram (`/ca_door`)

Verifies the Telegram `user_id` before unlocking the front door.

Replace `TELEGRAM_USER_ID` with the authorized user ID and enter your own lock entity before enabling the automation.

```yaml
alias: "Unlock Front Door via Telegram"
trigger:
  - trigger: event
    event_type: chatassistant_door_unlock_requested
condition:
  - condition: template
    value_template: "{{ (trigger.event.data.user_id | string) == 'TELEGRAM_USER_ID' }}"
action:
  - action: lock.unlock
    target:
      entity_id: lock.front_door
```

## 4. Automatic Bedtime Quiet Mode

Replace `kids_tablet` with the station ID of a local tablet that has connected before. From 8 pm, calls appear without a ringtone. With `morning`, quiet mode ends at 7 am local time, even if the tablet was offline when the automation started.

```yaml
alias: "Kids Room: Quiet Mode at Bedtime"
triggers:
  - trigger: time
    at: "20:00:00"
actions:
  - action: chatassistant.set_quiet
    data:
      station_id: kids_tablet
      duration: morning
```

## 5. Pause TV on Incoming Landline Call

Uses `chatassistant_phone_event` to pause your living room TV when the landline rings:

```yaml
alias: "Landline: Pause TV on Incoming Call"
trigger:
  - trigger: event
    event_type: chatassistant_phone_event
    event_data:
      action: incoming
action:
  - action: media_player.media_pause
    target:
      entity_id: media_player.living_room_tv
```

## 6. Parcel alerts for all local stations

Replace `binary_sensor.parcel_box` with your parcel box contact sensor. When it changes to `on`, ChatAssistant sends the message to all connected local stations. Choose a message everyone in the house can read.

```yaml
alias: "Parcel Box: Notify All Stations"
triggers:
  - trigger: state
    entity_id: binary_sensor.parcel_box
    to: "on"
actions:
  - action: chatassistant.send_broadcast_message
    data:
      message: "The parcel box was just opened."
      sender: "Parcel Sensor"
      platform: system
```

## 7. Transcribe & Summarize an Audio Recording

```yaml
alias: "Transcribe and Summarize Voicemail"
trigger:
  - trigger: state
    entity_id: input_boolean.test_voicemail
    to: "on"
action:
  - action: chatassistant.transcribe
    data:
      file: /media/doorbell/message.ogg
      language: en-US
    response_variable: stt_result
  - action: chatassistant.generate_summary
    data:
      text: "{{ stt_result.text }}"
      caller: "Front Door Message"
```

## 8. Washing machine done as a messenger message

Writes to a chat when the washing machine has drawn almost no power for three minutes. Choose the chat under *Configure → 💬 Messengers → 🤖 Contacts for automations* to allow sending.

```yaml
alias: "Washing machine done"
triggers:
  - trigger: numeric_state
    entity_id: sensor.washing_machine_power
    below: 5
    for: "00:03:00"
actions:
  - action: chatassistant.send_messenger_message
    data:
      messenger: whatsapp
      contact: Family group
      message: "The washing machine is done ({{ now().strftime('%H:%M') }})."
```

## 9. Doorbell with camera picture

Sends a picture of the door camera with a caption to two previously approved chats when somebody rings.

```yaml
alias: "Doorbell picture to the messenger"
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.doorbell
    to: "on"
actions:
  - action: chatassistant.send_messenger_message
    data:
      messenger: telegram
      contact:
        - Family group
        - Neighbour
      message: "Somebody is at the door."
      camera_entity: camera.front_door
```
