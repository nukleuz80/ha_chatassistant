import { caAdoptStation, caCanAdopt } from '../core/station.js';
import { CA_PROTOCOL } from '../core/version.js';
import { CA_VERSION } from '../header.js';

// ==========================================
// 2. SignalingClient Module
// ==========================================
export class SignalingClient {
  constructor(hass, stationId, stationName, onEvent, dnd = false, hasActiveSession = null, publicKey = null) {
    this._hass = hass;
    this._stationId = stationId;
    this._stationName = stationName;
    this._onEvent = onEvent;
    this._dnd = dnd;
    this._hasActiveSession = hasActiveSession;
    this._publicKey = publicKey;
    this._subscribed = false;
  }

  init() {
    if (this._subscribed) return Promise.resolve(true);
    if (this._destroyed || !this._hass?.connection) return Promise.resolve(false);
    if (!this._connecting) {
      this._connecting = this._connect().finally(() => { this._connecting = null; });
    }
    return this._connecting;
  }

  async _connect() {
    try {
      const publicKey = this._publicKey ? await this._publicKey : null;
      if (this._destroyed) return false;
      const requestedName = this._stationName;
      const reg = await this._hass.connection.sendMessagePromise({
        type: 'chatassistant/register',
        station_id: this._stationId,
        name: requestedName,
        dnd: !!this._dnd,
        resume: Boolean(this._hasActiveSession && this._hasActiveSession()),
        ...(publicKey ? { public_key: publicKey } : {}),
        version: CA_VERSION,
        protocol: CA_PROTOCOL,
        ...(!this.pinned && caCanAdopt(this._stationId) ? { adopt: true } : {}),
      });
      if (reg.adopt) {
        caAdoptStation(this._stationId, reg.adopt);
        return false;
      }

      // Ignore a stale registration reply if the user just edited the badge.
      const manualName = requestedName === this._stationName ? reg.manual_name : undefined;
      if (manualName) this._stationName = manualName;
      if (!this._destroyed) this._onEvent({
        event_type: 'init_info',
        manual_name: manualName,
        my_nabu_url: reg.my_nabu_url,
        remote_enabled: reg.remote_enabled,
        remote_name: reg.remote_name,
        remote_provider: reg.remote_provider,
        ice_servers: reg.ice_servers,
        screen_share: reg.screen_share,
        phone_enabled: reg.phone_enabled,
        areas: reg.areas ?? null,
      auto_snapshot_on_call: reg.auto_snapshot_on_call,
      ice_privacy_mode: reg.ice_privacy_mode,
      mutes: reg.mutes,
        room_id: reg.room_id,
        room_name: reg.room_name,
        hub_presence: reg.hub_presence,
        hub_presence_until: reg.hub_presence_until,
        stations: reg.stations,
        my_label: reg.my_label,
        integration: reg.integration,
      });

      // No automatic resubscribe: after a reconnect the station must
      // register again first, which the 'ready' listener below does.
      this._unsubscribe = await this._hass.connection.subscribeMessage(
        (msg) => { if (!this._destroyed) this._onEvent(msg); },
        { type: 'chatassistant/subscribe_events', station_id: this._stationId },
        { resubscribe: false }
      );

      if (this._destroyed) return false;
      this._subscribed = true;
      this._retryDelay = 0;
      this._onEvent({ event_type: 'babyphone_ready' });
      this._onEvent({ event_type: 'cameras_updated' });
      if (this._registeredOnce && this._hasActiveSession && this._hasActiveSession()) {
        // Back after a lost connection mid-call: the network probably
        // changed, so the media path is negotiated again (v2.59.0)
        this._onEvent({ event_type: 'signaling_resumed' });
      }
      this._registeredOnce = true;
      if (!this._onReady) {
        this._connection = this._hass.connection;
        this._onReady = () => {
          this._subscribed = false;
          this._unsubscribe = null;
          this.init().catch((err) => console.error('[ChatAssistant] Re-register failed:', err));
        };
        this._connection.addEventListener('ready', this._onReady);
      }
      console.log('[ChatAssistant] Station verbunden.');
      this.getConferences().then((confs) => {
        const house = ((confs && confs.conferences) || []).find((c) => c.conference_id === 'hauskonferenz');
        if (house && !this._destroyed) {
          this._onEvent({
            event_type: 'conference_state_updated',
            conference_id: 'hauskonferenz',
            participants: house.participants,
          });
        }
      }).catch((e) => console.debug('[ChatAssistant] Could not load conference state:', e));
      return true;
    } catch (err) {
      if (this._destroyed) return false;
      console.error('[ChatAssistant] Signaling-Fehler:', err);
      this._scheduleRetry(err);
      throw err;
    }
  }

  // Registering can fail while Home Assistant is still starting after a
  // restart (the socket is up, the integration not yet): try again with a
  // growing pause of up to a minute instead of staying offline
  _scheduleRetry(err) {
    if (this._destroyed || this._retryTimer || (err && err.code === 'invalid_station')) return;
    this._retryDelay = Math.min((this._retryDelay || 2500) * 2, 60000);
    this._retryTimer = setTimeout(() => {
      this._retryTimer = null;
      if (!this._destroyed) this.init().catch(() => {});
    }, this._retryDelay);
  }

  async destroy() {
    this._destroyed = true;
    clearTimeout(this._retryTimer);
    this._retryTimer = null;
    if (this._connection && this._onReady) {
      this._connection.removeEventListener('ready', this._onReady);
    }
    this._onReady = null;
    if (this._connecting) await this._connecting.catch(() => {});
    const unsubscribe = this._unsubscribe;
    this._unsubscribe = null;
    this._subscribed = false;
    if (unsubscribe) {
      try {
        await unsubscribe();
      } catch (err) {
        console.debug('[ChatAssistant] Unsubscribe failed:', err?.code);
      }
    }
  }

  async rename(name, manual = true) {
    this._stationName = name;
    if (this._hass && this._hass.connection) {
      return this._hass.connection.sendMessagePromise({
        type: 'chatassistant/rename',
        station_id: this._stationId,
        name,
        manual,
      });
    }
  }

  async setDnd(enabled) {
    this._dnd = !!enabled;
    if (this._hass && this._hass.connection) {
      return this._hass.connection.sendMessagePromise({
        type: 'chatassistant/set_dnd',
        station_id: this._stationId,
        dnd: this._dnd,
      });
    }
  }

  async joinConference(conferenceId = 'hauskonferenz') {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/conference_join',
      station_id: this._stationId,
      conference_id: conferenceId,
    });
  }

  async leaveConference() {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/conference_leave',
      station_id: this._stationId,
    });
  }

  async getConferences() {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/get_conferences',
    });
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

  async sendRenegotiate(targetId, sdp) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/renegotiate',
      sender_id: this._stationId,
      target_id: targetId,
      sdp,
    });
  }

  async sendCallEnd(targetId) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/call_end',
      sender_id: this._stationId,
      target_id: targetId,
    });
  }

  async sendChatMessage(targetId, text, imageBase64, media = null, direct = false, encrypted = null, meta = null) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/chat_message',
      sender_id: this._stationId,
      target_id: targetId,
      text: text || null,
      image: imageBase64 || null,
      ...(media ? { media } : {}),
      ...(encrypted ? { encrypted } : {}),
      ...(meta ? { meta } : {}),
      direct,
      timestamp: Date.now(),
    });
  }

  async getChatKeys(targetId) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/chat_keys',
      sender_id: this._stationId,
      target_id: targetId,
    });
  }

  async getDirectChatHistory(threadId) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/direct_chat_history',
      station_id: this._stationId,
      thread_id: String(threadId),
    });
  }

  async saveDirectChatEntry(threadId, entry) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/direct_chat_save',
      station_id: this._stationId,
      thread_id: String(threadId),
      entry,
    });
  }

  async saveDirectChatMeta(threadId, meta, who = 'me') {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/direct_chat_meta',
      station_id: this._stationId,
      thread_id: String(threadId),
      meta,
      who: String(who || 'me'),
    });
  }

  async sendDirectChatConsent(targetId, action) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/direct_chat_consent',
      sender_id: this._stationId,
      target_id: String(targetId),
      action,
    });
  }

  async clearDirectChat(threadId) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/direct_chat_clear',
      station_id: this._stationId,
      thread_id: String(threadId),
    });
  }

  /** Upload a video or voice message for the call chat; returns {id, kind, mime, size}. */
  async uploadCallMedia(blob, voice, directTarget = null, encryptedMime = null) {
    const form = new FormData();
    form.append('station_id', this._stationId);
    if (directTarget) {
      form.append('target_id', directTarget);
      form.append('direct', '1');
    }
    if (encryptedMime) {
      form.append('encrypted', '1');
      form.append('original_mime', encryptedMime);
    }
    if (voice) form.append('voice', '1');
    form.append('file', blob, blob.name || (voice ? 'voice' : 'video'));
    const resp = await this._hass.fetchWithAuth('/api/chatassistant/call_media', { method: 'POST', body: form });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return resp.json();
  }

  async sendTranscriptConsent(action) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcript_consent',
      station_id: this._stationId,
      action,
      analysis_notice: true,
    });
  }

  async searchTranscripts(query) {
    return this._hass.connection.sendMessagePromise({ type: 'chatassistant/transcript/search', query });
  }

  async listTranscripts() {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcript/list',
      station_id: this._stationId,
    });
  }

  async currentTranscript() {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcript/current',
      station_id: this._stationId,
    });
  }

  async sendMuteState(targetId, muted) {
    return this._hass.connection.sendMessagePromise({
      type: 'chatassistant/mute_state',
      sender_id: this._stationId,
      target_id: targetId,
      muted,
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

