import { CA_RING_NOTIFICATION_KEY } from '../audio/ringtones.js';
import { caAccess } from '../core/access.js';
import { caT } from '../core/i18n.js';
import { safeGetStorage, safeSetStorage } from '../core/storage.js';

class CaBackgroundRing {
  constructor() {
    this._visibility = () => this.update(this._ring, this._name);
    document.addEventListener('visibilitychange', this._visibility);
  }

  update(ring, name) {
    const changed = this._ring !== ring;
    this._ring = ring;
    this._name = name;
    if (changed || !document.hidden) this._clear();
    if (!ring || !document.hidden) return;

    const title = caT('📞 Anruf von {0}', name);
    if (!this._timer) {
      this._originalTitle = document.title;
      this._ringTitle = title;
      document.title = title;
      this._timer = setInterval(() => {
        // HA can change the title when the user changes pages while it rings.
        if (document.title !== title && document.title !== this._originalTitle) {
          this._originalTitle = document.title;
        }
        document.title = document.title === title ? this._originalTitle : title;
      }, 1000);
    }
    if (this._notified === ring || typeof Notification !== 'function' || Notification.permission !== 'granted'
        || safeGetStorage(CA_RING_NOTIFICATION_KEY, '') !== '1') return;
    try {
      this._notification = new Notification(title);
      this._notified = ring;
      this._notification.onclick = () => window.focus();
    } catch (err) {
      // Some mobile browsers expose the API but only allow service-worker notifications.
      console.debug('[ChatAssistant] Browser notification unavailable:', err?.name);
    }
  }

  _clear() {
    if (this._timer && document.title === this._ringTitle) document.title = this._originalTitle;
    clearInterval(this._timer);
    this._timer = null;
    this._notification?.close();
    this._notification = null;
  }

  stop() {
    this._clear();
    document.removeEventListener('visibilitychange', this._visibility);
  }
}

export class CaStationTabs {
  constructor(runtime) {
    this.rt = runtime;
    this.station = runtime.state._stationId;
    this.user = runtime.state._hass.user?.id;
    this.id = crypto.randomUUID();
    this.lock = `chatassistant-station-${this.station}`;
    this.reservation = `${this.lock}-handoff`;
    this.channel = new BroadcastChannel('chatassistant');
    this.channel.onmessage = ({ data }) => this.receive(data);
    this.abort = new AbortController();
    this.alert = new CaBackgroundRing();
  }

  post(type, data = {}) {
    if (!this.abort.signal.aborted) this.channel.postMessage({
      ...data, type, station: this.station, user: this.user, sender: this.id,
    });
  }

  start() {
    this.post('hello');
    void this._queue();
  }

  async _queue() {
    const signal = this.abort.signal;
    try {
      while (!signal.aborted) {
        const deferred = await navigator.locks.request(this.lock, { signal }, async () => {
          if (signal.aborted) return false;
          const [reservedFor, expires] = safeGetStorage(this.reservation, '').split(' ');
          if (Number(expires) > Date.now() && reservedFor !== this.id) return true;
          const released = new Promise((resolve) => { this.release = resolve; });
          this.leader = true;
          const pending = this.pending;
          if (reservedFor === this.id && pending) {
            const transfer = await pending.transfer;
            if (signal.aborted) return false;
            if (safeGetStorage(this.reservation, '').startsWith(`${this.id} `)) {
              safeSetStorage(this.reservation, '');
            }
            if (transfer?.offer) this._restoreOffer(transfer);
          } else if (reservedFor) {
            safeSetStorage(this.reservation, '');
          }
          this._showMirror(null);
          const ready = this.rt.engine._startStation();
          this.post('ring', { ring: this.ring || null });
          if (pending) {
            void ready.then((connected) => {
              const callStillRinging = !this.transferredCall || this.rt.state._call === this.transferredCall;
              this.transferredCall = null;
              if (!signal.aborted && this.leader) pending.finish(connected && callStillRinging);
            });
          }
          await released;
          this.leader = false;
          this.release = null;
          return false;
        });
        if (deferred) await new Promise((resolve) => setTimeout(resolve, 150));
      }
    } catch (err) {
      if (!signal.aborted) this.rt.stationTabsUnavailable(this, err);
    }
  }

  receive(message) {
    if (!message || message.station !== this.station || message.user !== this.user
        || this.abort.signal.aborted || (message.to && message.to !== this.id)) return;
    if (message.type === 'station-name') {
      // Only the leader owns the socket. Mirror the edit without relaying it again.
      if (typeof message.name !== 'string' || !message.name || typeof message.manual !== 'boolean') return;
      this.rt.engine._applyStationName(message.name, message.manual, 'tab');
      return;
    }
    if (message.type === 'hello' && this.leader && !this._yielding) {
      this.post('ring', { to: message.sender, ring: this.ring || null });
      if (this.stations) this.post('stations', { to: message.sender, event: this.stations });
      this.post('cameras', { to: message.sender, cameras: this.rt.cameras });
      this.post('phone', { to: message.sender, enabled: this.rt.engine._phoneEnabled() });
      this.post('access', { to: message.sender, areas: caAccess.get(this.rt.state._hass) });
      return;
    }
    if (message.type === 'handoff') {
      this.pending?.offer(message.transfer);
      return;
    }
    if (this.leader) {
      if (this._yielding) return;
      if (message.type === 'take') void this._yieldTo(message);
      if (message.type === 'ring-action' && this.ring?.id === message.ringId) this._act(message);
      return;
    }
    if (message.type === 'ring') this._showMirror(message.ring, message.sender);
    if (message.type === 'stations') {
      this.rt.engine._onSignalingEvent(message.event);
    }
    if (message.type === 'cameras') {
      this.rt.cameras = message.cameras;
      this.rt.broadcastUi('_syncCameraTabs');
    }
    if (message.type === 'phone' && this.phoneEnabled !== message.enabled) {
      this.phoneEnabled = message.enabled;
      this.rt.state._messengerEl?.updateContactCalls();
      this.rt.engine._updateView();
    }
    if (message.type === 'access' && message.areas !== undefined) this.rt.setAreas(message.areas);
    if (message.type === 'doorbell') this.rt.showDoorbell(message.event, true);
    if (message.type === 'reachability') this.rt.setGlobalAllowed(message.enabled);
  }

  _showMirror(ring, sender = null) {
    if (ring?.id === this.mirror?.id && sender === this.mirrorLeader) return;
    const previous = this.mirror;
    this.mirror = ring;
    this.mirrorLeader = sender;
    if (previous?.kind === 'conference') this.rt.engine._closeConferenceInvite(previous.event.friend_id);
    if (ring?.kind === 'conference') void this.rt.engine._onConferenceInvite(ring.event, true);
    this.rt.syncDock();
  }

  syncRing() {
    if (!this.leader || this._yielding) return;
    const st = this.rt.state;
    const call = st._call?.state === 'ringing' ? st._call : null;
    const phone = !st._call && st._phone?.call?.state === 'ringing' ? st._phone.call : null;
    const invite = !st._call && !phone ? this.rt.engine._confInvite : null;
    const source = call || phone || invite;
    if (source !== this._ringSource) {
      this._ringSource = source;
      this.ring = null;
      if (call) this.ring = { kind: 'call', call: { ...call } };
      if (phone) this.ring = {
        kind: 'phone', call: { state: 'ringing', number: phone.number, name: this.rt.engine._phoneCallLabel(phone) },
      };
      if (invite) this.ring = { kind: 'conference', event: invite.event };
      if (this.ring) this.ring.id = crypto.randomUUID();
      this.post('ring', { ring: this.ring });
    }
    const silent = st._isDnd || st._quiet || (call && this.rt.engine._isContactMuted(call.peerId));
    const name = call?.peerName || this.ring?.call?.name || invite?.event.inviter_name || caT('Anruf');
    this.alert.update(silent ? null : this.ring, name);
  }

  act(action, reply) {
    const ring = this.mirror;
    if (!ring) return;
    if ((action === 'audio' || action === 'video') && ring.kind === 'call' && !ring.call.is_room) {
      void this.take(ring.id).then((ok) => { if (ok) void this.rt.engine._acceptCall(action === 'video'); });
    } else if (action === 'audio' && ring.kind === 'conference') {
      void this.take(ring.id).then((ok) => {
        if (ok) void this.rt.engine._startConference('hauskonferenz', {
          friend_id: ring.event.friend_id, name: ring.event.friend_name,
        });
      });
    } else {
      // The SIP dialog and the room relay socket stay with the tab that received them.
      this.post('ring-action', { to: this.mirrorLeader, ringId: ring.id, action, reply });
    }
  }

  _act({ action, reply }) {
    const eng = this.rt.engine;
    const { kind } = this.ring;
    if (kind === 'conference') {
      eng._confInvite?.back?.querySelector('[data-act="cancel"]')?.click();
    } else if (kind === 'phone') {
      if (action === 'audio') { window.focus(); eng._answerPhone(); }
      if (action === 'reject') this.rt.state._phone?.hangup();
    } else if (action === 'audio' || action === 'video') {
      window.focus();
      void eng._acceptCall(action === 'video');
    } else if (action === 'reject') {
      void eng._rejectCall();
    } else if (action === 'reply') {
      eng._sendQuickReply(reply);
    }
  }

  take(ringId = null) {
    if (this.leader && !this._yielding) return this.rt.engine._startStation();
    if (this.pending || this.abort.signal.aborted) return Promise.resolve(false);
    return new Promise((resolve) => {
      let offer;
      const transfer = new Promise((accept) => { offer = accept; });
      const finish = (ok) => {
        clearTimeout(timeout);
        this.pending = null;
        offer(null);
        resolve(ok);
      };
      const timeout = setTimeout(() => finish(false), 6000);
      this.pending = { finish, offer, transfer };
      this.post('take', { ringId, expires: Date.now() + 5500 });
    });
  }

  async _yieldTo({ sender, ringId, expires }) {
    if (this.rt.engine?._babyphone?.session) return;
    const st = this.rt.state;
    const ring = this.ring;
    if (!Number.isFinite(expires) || expires <= Date.now() || (ringId
      ? ringId !== ring?.id || ring.kind === 'phone' || ring.call?.is_room
      : this.rt.hasActiveSession() || this.rt.doorSign?.visit || ring)) return;
    // Queued Web Locks requests are FIFO. Reserve the next turn for the
    // requesting tab, so other waiters skip it instead of registering.
    const reservation = `${sender} ${expires}`;
    safeSetStorage(this.reservation, reservation);
    if (safeGetStorage(this.reservation, '') !== reservation) return;

    this._yielding = true;
    const transfer = ring?.kind === 'call' ? {
      offer: st._pendingOffer, call: st._call, candidates: st._webrtc._pendingCandidates,
    } : null;
    if (transfer) {
      st._call = null;
      st._pendingOffer = null;
      st._webrtc._pendingCandidates = [];
    }
    if (ring?.kind === 'conference') this.rt.engine._closeConferenceInvite(ring.event.friend_id);
    st._audioSynth?.stop();
    this.alert.update(null);
    this.ring = null;
    this._ringSource = null;
    this.post('ring', { ring: null });
    this.rt.engine._updateView();
    try {
      await this.rt.engine._stopStation();
      this.post('handoff', { to: sender, transfer });
    } finally {
      this._yielding = false;
      this.leader = false;
      this.release?.();
    }
  }

  _restoreOffer({ offer, call, candidates }) {
    this.rt.engine._initCallModules();
    const st = this.rt.state;
    st._pendingOffer = offer;
    st._call = call;
    this.transferredCall = call;
    st._webrtc._pendingCandidates = candidates;
    st._chat.activate(call.peerId);
    st._isChatOpen = false;
  }

  stop() {
    if (this.leader && this.ring) this.post('ring', { ring: null });
    this.abort.abort();
    this.pending?.finish(false);
    this.release?.();
    this.channel.close();
    this.alert.stop();
    this._showMirror(null);
  }
}

