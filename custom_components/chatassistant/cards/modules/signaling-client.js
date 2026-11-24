/**
 * Signaling Client for ChatAssistant
 * Manages Home Assistant WebSocket protocol and dispatching events.
 */
export class SignalingClient {
  constructor(hass, stationId, stationName, onEvent) {
    this._hass = hass;
    this._stationId = stationId;
    this._stationName = stationName;
    this._onEvent = onEvent;
    this._subscribed = false;
  }

  async init() {
    if (this._subscribed || !this._hass || !this._hass.connection) return;

    try {
      // 1. Register station
      await this._hass.connection.sendMessagePromise({
        type: 'chatassistant/register',
        station_id: this._stationId,
        name: this._stationName,
      });

      // 2. Subscribe to real-time events
      this._hass.connection.subscribeMessage((msg) => this._onEvent(msg), {
        type: 'chatassistant/subscribe_events',
        station_id: this._stationId,
      });

      this._subscribed = true;
      console.log(`[ChatAssistant] Station '${this._stationName}' (${this._stationId}) connected.`);
    } catch (err) {
      console.error('[ChatAssistant] Signaling init failed:', err);
      throw err;
    }
  }

  async sendOffer(targetId, callMode, sdp) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/call_offer',
      caller_id: this._stationId,
      target_id: targetId,
      call_mode: callMode,
      sdp,
    });
  }

  async sendAnswer(callerId, acceptedMode, sdp) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/call_answer',
      callee_id: this._stationId,
      target_id: callerId,
      accepted_mode: acceptedMode,
      sdp,
    });
  }

  async sendReject(callerId, reason = 'declined') {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/call_reject',
      callee_id: this._stationId,
      target_id: callerId,
      reason,
    });
  }

  async sendIceCandidate(targetId, candidate) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/ice_candidate',
      sender_id: this._stationId,
      target_id: targetId,
      candidate,
    });
  }

  async sendCallEnd(targetId) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/call_end',
      sender_id: this._stationId,
      target_id: targetId,
    });
  }

  async sendChatMessage(targetId, text, imageBase64) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/chat_message',
      sender_id: this._stationId,
      target_id: targetId,
      text: text || null,
      image: imageBase64 || null,
      timestamp: Date.now(),
    });
  }

  async sendTranscription(targetId, text, isFinal = true) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcription',
      sender_id: this._stationId,
      target_id: targetId,
      text,
      is_final: isFinal,
    });
  }
}
