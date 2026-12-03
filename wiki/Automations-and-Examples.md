🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Automationen-und-Beispiele)

Ready-to-use YAML automations for doorbells, door release, bedtime quiet mode, landline calls, and voice transcription.

## 1. Doorbell Triggers a Ring-All Video Call

Starts a video ring-all call from your entrance station whenever the doorbell button is pressed:

```yaml
alias: "Front Door: Ring-All Video Call"
trigger:
  - trigger: state
    entity_id: binary_sensor.front_door_bell
    to: "on"
action:
  - action: chatassistant.call
    data:
      caller_id: entrance_station
      target_id: all
      call_mode: video
```

## 2. Wake Wall Tablets on Incoming Call (`browser_mod`)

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

Verifies the Telegram `user_id` before unlocking the front door:

```yaml
alias: "Unlock Front Door via Telegram"
trigger:
  - trigger: event
    event_type: chatassistant_door_unlock_requested
condition:
  - condition: template
    value_template: "{{ trigger.event.data.user_id | int in [123456789] }}"
action:
  - action: lock.unlock
    target:
      entity_id: lock.front_door
```

## 4. Automatic Bedtime Quiet Mode

Switches the kids' room tablet into quiet mode every evening until 7:00 am (calls still appear silently on screen):

```yaml
alias: "Kids Room: Quiet Mode at Bedtime"
trigger:
  - trigger: time
    at: "20:00:00"
action:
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

## 6. Inject Parcel Alert into Active Call Chat

```yaml
alias: "Parcel Box: Notify Active Call"
trigger:
  - trigger: state
    entity_id: binary_sensor.parcel_box
    to: "on"
action:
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
