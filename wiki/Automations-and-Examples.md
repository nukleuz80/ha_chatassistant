🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Automationen-und-Beispiele)

Ready-to-use YAML automations for doorbells, door release, bedtime quiet mode, landline calls, and voice transcription.

## ChatAssistant Automations Tab (v2.47.0)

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

## Xplora watch triggers

With **HA Xplora Watch** installed, **ChatAssistant → Automations → Start a new automation** offers four starters. Open a starter and add conditions and actions in the Home Assistant editor.

| Starter | Event | Filter |
| --- | --- | --- |
| Xplora SOS | `xplora_watch_sos` | |
| Missed Xplora call | `xplora_watch_call` | `missed: true` |
| Xplora battery low | `xplora_watch_low_power` | |
| Xplora watch powered off | `xplora_watch_power` | `state: "off"` |

Enable the corresponding notification category in **HA Xplora Watch**. The integration checks the notification feed on its configured schedule or through `xplora_watch.refresh_notifications`. The first check establishes a baseline. Automations respond to newly detected events on subsequent checks. Timing depends on how often the feed is checked. [Xplora documentation](https://github.com/distante/ha-xplora-watch/blob/main/docs/services.md#notifications)

If you have multiple watches, add your Home Assistant device ID as `device_id` in the event filter to target one watch. This example creates a Home Assistant notification for a missed call.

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
