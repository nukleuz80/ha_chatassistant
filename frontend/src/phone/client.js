// ==========================================
// 7. ChatAssistantCard (Main Lovelace Element)
// ==========================================
// ==========================================
// Landline through the app "Telefon (ChatAssistant)" (v2.32.0)
// ==========================================
const CA_JSSIP_URL = '/chatassistant_card/jssip.min.js';
export const CA_PHONE_NUMBER_RE = /^[0-9+*#]{1,32}$/;
const CA_PHONE_ICE_WAIT_MS = 1500;
const CA_PHONE_RETRY_MS = [3000, 10000, 30000, 60000];

function caLoadJsSip(version) {
  if (window.JsSIP) return Promise.resolve(window.JsSIP);
  if (!window.__caJsSipLoading) {
    window.__caJsSipLoading = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = `${CA_JSSIP_URL}?v=${encodeURIComponent(version || '')}`;
      script.async = true;
      script.onload = () => (window.JsSIP ? resolve(window.JsSIP) : reject(new Error('JsSIP missing')));
      script.onerror = () => { window.__caJsSipLoading = null; reject(new Error('JsSIP not loaded')); };
      document.head.appendChild(script);
    });
  }
  return window.__caJsSipLoading;
}

export function caLoadWebRtcCamera() {
  if (customElements.get('webrtc-camera')) return Promise.resolve();
  if (window.__caWebRtcLoading) return window.__caWebRtcLoading;
  window.__caWebRtcLoading = new Promise((resolve, reject) => {
    const existing = document.querySelector('script[data-ca-webrtc]');
    if (existing) {
      existing.addEventListener('load', resolve, { once: true });
      existing.addEventListener('error', reject, { once: true });
      return;
    }
    const script = document.createElement('script');
    script.type = 'module';
    script.dataset.caWebrtc = '1';
    script.src = '/webrtc/webrtc-camera.js';
    script.onload = () => (customElements.get('webrtc-camera') ? resolve() : reject(new Error('WebRTC player missing')));
    script.onerror = () => {
      window.__caWebRtcLoading = null;
      script.remove();
      reject(new Error('WebRTC player not loaded'));
    };
    document.head.appendChild(script);
  });
  return window.__caWebRtcLoading;
}

/** Clean what the user typed: digits, +, *, #; spaces, dashes, slashes go. */
export function caPhoneNumber(value) {
  return String(value || '').replace(/[\s\-/().]/g, '');
}

/** Number in national digits for phone book matching, as phonebook.py does (v2.33.0). */
export function caPhoneKey(value, country = '49') {
  const text = String(value || '').trim();
  let digits = text.replace(/\D/g, '');
  if (text.startsWith('+')) digits = `00${digits}`;
  if (digits.startsWith(`00${country}`)) digits = `0${digits.slice(2 + country.length)}`;
  return digits;
}

/**
 * One SIP registration of this card at the Asterisk app, tunnelled through
 * Home Assistant. Holds at most one call. Events go to the callbacks:
 * onState(status) and onCall(call | null), call = { direction, number, name,
 * state: 'ringing' | 'calling' | 'active', started, answered, muted }.
 */
export class CaPhoneClient {
  constructor(hass, { onState, onCall, onRemoteStream, shouldAcceptTransfer, canRing }) {
    this._hass = hass;
    this._onState = onState;
    this._onCall = onCall;
    this._onRemoteStream = onRemoteStream;
    this._shouldAcceptTransfer = shouldAcceptTransfer || null;
    this._canRing = canRing;
    this._ua = null;
    this._session = null;
    this._remoteStream = null;
    this._ownCall = null;
    this.config = null;
    this._ownRegistered = false;
    this._standby = false;
    this._stopped = false;
    this._retry = 0;
    this._retryTimer = null;
  }

  get call() {
    const target = this._activeTarget();
    return target ? target.call : this._ownCall;
  }

  set call(value) {
    this._ownCall = value || null;
  }

  _activeTarget() {
    if (this._standby && window.__caPhoneActive && window.__caPhoneActive !== this) {
      return window.__caPhoneActive;
    }
    return null;
  }

  get registered() {
    if (this._standby && window.__caPhoneActive && window.__caPhoneActive !== this) {
      return window.__caPhoneActive.registered;
    }
    return this._ownRegistered;
  }

  set registered(value) {
    this._ownRegistered = Boolean(value);
  }

  _notifyState() {
    this._onState();
    const set = window.__caPhoneInstances;
    if (window.__caPhoneActive === this && set) {
      for (const inst of set) {
        if (inst !== this && inst._standby && !inst._stopped) {
          inst.config = this.config;
          inst._onState();
        }
      }
    }
  }

  _notifyCall(call, ended) {
    this._onCall(call, ended);
    const set = window.__caPhoneInstances;
    if (window.__caPhoneActive === this && set) {
      for (const inst of set) {
        if (inst !== this && inst._standby && !inst._stopped) {
          inst._onCall(call, ended);
        }
      }
    }
  }

  _suspend() {
    this._standby = true;
    clearTimeout(this._retryTimer);
    this._retryTimer = null;
    if (this._ua) {
      try { if (this._ua.isRegistered && this._ua.isRegistered()) this._ua.unregister(); } catch (_err) { /* gone */ }
      try { this._ua.stop(); } catch (_err) { /* already down */ }
      this._ua = null;
    }
    this._ownRegistered = false;
    if (window.__caPhoneActive === this) window.__caPhoneActive = null;
  }

  set hass(hass) { this._hass = hass; }

  reconnect() {
    if (this._stopped || this._session) return;
    clearTimeout(this._retryTimer);
    this._retryTimer = null;
    this._retry = 0;
    this._standby = false;
    return this.start(this._version, true);
  }

  async start(version, force = false) {
    if (!window.__caPhoneInstances) window.__caPhoneInstances = new Set();
    window.__caPhoneInstances.add(this);
    this._version = version;
    this._stopped = false;
    if (force && this._ua) {
      const old = this._ua;
      this._ua = null;
      try { old.stop(); } catch (_err) { /* gone */ }
      try { if (old._transport) old._transport.disconnect(); } catch (_err) { /* gone */ }
    }
    if (this._starting || (!force && this._ua)) return;
    const prev = window.__caPhoneActive;
    if (prev && prev !== this && !prev._stopped) {
      if (prev._session) {
        // Active call on existing instance: stay in standby until handover
        this._standby = true;
        this.config = prev.config;
        this._onState();
        return;
      }
      prev._suspend();
    }
    this._standby = false;
    window.__caPhoneActive = this;
    clearTimeout(this._retryTimer);
    this._retryTimer = null;
    this._watch();
    let config;
    this._starting = true;
    try {
      config = await this._hass.callWS({ type: 'chatassistant/phone/config' });
    } catch (err) {
      // Older backend: no landline, stop asking. No connection: _watch() tries again
      if (err && err.code === 'unknown_command') this.config = { enabled: false };
      return;
    } finally {
      this._starting = false;
    }
    this.config = config;
    this._notifyState();
    if (!config || !config.enabled || !config.ws_path || this._stopped || this._standby) return;
    let JsSIP;
    try {
      JsSIP = await caLoadJsSip(version);
    } catch (err) {
      console.warn('[ChatAssistant] Telefon:', err);
      return;
    }
    if (this._stopped || this._standby) return;
    const base = new URL(config.ws_path, window.location.href);
    base.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = new JsSIP.WebSocketInterface(base.href);
    // The signed path is short-lived: JsSIP must not reconnect with it
    socket.via_transport = 'WSS';
    const ua = new JsSIP.UA({
      sockets: [socket],
      uri: config.uri,
      authorization_user: config.user,
      password: config.password,
      register: true,
      register_expires: 300,
      session_timers: false,
      // JsSIP must never reconnect on its own: it would reuse the expired
      // signed path (401 in a loop, v2.33.1). _restartLater() fetches a new one.
      connection_recovery_min_interval: 86400,
      connection_recovery_max_interval: 86400,
      user_agent: 'ChatAssistant',
    });
    this._ua = ua;
    ua.on('registered', () => { this._retry = 0; this.registered = true; this._notifyState(); });
    ua.on('unregistered', () => { this.registered = false; this._notifyState(); });
    ua.on('registrationFailed', () => { this.registered = false; this._notifyState(); this._restartLater(); });
    ua.on('disconnected', () => { this.registered = false; this._notifyState(); this._restartLater(); });
    ua.on('newRTCSession', (ev) => this._newSession(ev));
    ua.start();
  }

  /**
   * Back in the foreground (iOS app, sleeping tablet) or every minute: not
   * registered and nothing pending -> log in again with a fresh path (v2.33.1).
   */
  _watch() {
    if (this._watchTimer) return;
    const check = () => {
      if (this._stopped || this._standby || this._session || this.registered || this._starting || this._ua) return;
      if (this._retryTimer) return;
      if (this.config && !this.config.enabled) return;
      this.start(this._version);
    };
    this._onVisible = () => { if (document.visibilityState === 'visible') setTimeout(check, 1500); };
    this._onUnload = () => { this.stop(); };
    document.addEventListener('visibilitychange', this._onVisible);
    window.addEventListener('online', this._onVisible);
    window.addEventListener('pagehide', this._onUnload);
    window.addEventListener('beforeunload', this._onUnload);
    this._watchTimer = setInterval(check, 60000);
  }

  stop() {
    this._stopped = true;
    this._standby = false;
    if (window.__caPhoneInstances) window.__caPhoneInstances.delete(this);
    clearInterval(this._watchTimer);
    this._watchTimer = null;
    if (this._onVisible) {
      document.removeEventListener('visibilitychange', this._onVisible);
      window.removeEventListener('online', this._onVisible);
      this._onVisible = null;
    }
    if (this._onUnload) {
      window.removeEventListener('pagehide', this._onUnload);
      window.removeEventListener('beforeunload', this._onUnload);
      this._onUnload = null;
    }
    clearTimeout(this._retryTimer);
    this._retryTimer = null;
    if (this._session) this.hangup();
    if (this._ua) {
      try { if (this._ua.isRegistered && this._ua.isRegistered()) this._ua.unregister(); } catch (_err) { /* gone */ }
      try { this._ua.stop(); } catch (_err) { /* already down */ }
      this._ua = null;
    }
    const wasActive = window.__caPhoneActive === this;
    if (wasActive) window.__caPhoneActive = null;
    this.registered = false;
    if (wasActive && window.__caPhoneInstances) {
      for (const next of window.__caPhoneInstances) {
        if (next !== this && !next._stopped) {
          next._standby = false;
          next.start(next._version);
          break;
        }
      }
    }
  }

  /** Signed path expired or the app restarted: new config, new UA. */
  _restartLater() {
    if (this._stopped || this._retryTimer) return;
    if (this._session) return; // never during a call; _watch() picks it up afterwards
    const ua = this._ua;
    this._ua = null;
    if (ua) {
      try { ua.stop(); } catch (_err) { /* gone */ }
      // stop() waits for the un-REGISTER, which cannot leave anymore: close now
      try { if (ua._transport) ua._transport.disconnect(); } catch (_err) { /* gone */ }
    }
    const wait = CA_PHONE_RETRY_MS[Math.min(this._retry, CA_PHONE_RETRY_MS.length - 1)];
    this._retry += 1;
    this._retryTimer = setTimeout(() => { this._retryTimer = null; this.start(this._version); }, wait);
  }

  _pcConfig() {
    const servers = (this.config && Array.isArray(this.config.ice_servers)) ? this.config.ice_servers : [];
    return { iceServers: servers, rtcpMuxPolicy: 'require' };
  }

  _options() {
    return {
      mediaConstraints: { audio: true, video: false },
      pcConfig: this._pcConfig(),
      rtcOfferConstraints: { offerToReceiveAudio: true, offerToReceiveVideo: false },
    };
  }

  _newSession(ev) {
    const session = ev.session;
    const remote = ev.originator === 'remote';
    if (remote && this._shouldAcceptTransfer && !this._shouldAcceptTransfer(ev)) {
      // Targeted transfer meant for another station: do not ring or reject Asterisk Dial
      return;
    }
    if (this._session || (remote && this._canRing && !this._canRing())) {
      // Decline just this SIP leg before exposing it as a ringing call.
      if (remote) session.terminate({ status_code: 486, reason_phrase: 'Busy Here' });
      return;
    }
    this._session = session;
    const identity = session.remote_identity || {};
    const uri = identity.uri || {};
    const raw = remote ? String(uri.user || '') : this._dialing || '';
    const number = ['anonymous', 'unknown', 's'].includes(raw.toLowerCase()) ? '' : raw;
    const display = String(identity.display_name || '');
    const incomingLine = remote && ev.request && typeof ev.request.getHeader === 'function'
      ? (ev.request.getHeader('X-CA-Line') || '')
      : '';
    this.call = {
      direction: remote ? 'in' : 'out',
      number,
      name: remote && display && display !== number && !['anonymous', 'unknown'].includes(display.toLowerCase()) ? display : '',
      line: remote ? incomingLine : (this._dialingLine || ''),
      state: remote ? 'ringing' : 'calling',
      started: Date.now(),
      answered: null,
      muted: false,
      held: false,
      remoteHeld: false,
    };
    // Wait for srflx/relay candidates briefly, or timeout to keep local calls snappy (v2.42.0)
    const hasTurn = Boolean(this.config && Array.isArray(this.config.ice_servers) && this.config.ice_servers.some((s) => JSON.stringify(s.urls || '').includes('turn')));
    session.on('icecandidate', (e) => {
      if (!this._iceTimer) this._iceTimer = setTimeout(() => { this._iceTimer = null; e.ready(); }, hasTurn ? Math.max(CA_PHONE_ICE_WAIT_MS, 900) : CA_PHONE_ICE_WAIT_MS);
      const t = e.candidate && e.candidate.type;
      if (t === 'relay' || (!hasTurn && t === 'srflx')) { clearTimeout(this._iceTimer); this._iceTimer = null; e.ready(); }
    });
    session.on('peerconnection', (e) => this._watchTracks(e.peerconnection));
    if (session.connection) this._watchTracks(session.connection);
    session.on('accepted', () => { this.call.state = 'active'; this.call.answered = Date.now(); this._notifyCall(this.call); });
    session.on('confirmed', () => { if (this.call && this.call.state !== 'active') { this.call.state = 'active'; this.call.answered = Date.now(); this._notifyCall(this.call); } });
    session.on('hold', (e) => {
      if (this._session !== session || !this.call) return;
      if (e && e.originator === 'remote') this.call.remoteHeld = true;
      else this.call.held = true;
      this._notifyCall(this.call);
    });
    session.on('unhold', (e) => {
      if (this._session !== session || !this.call) return;
      if (e && e.originator === 'remote') this.call.remoteHeld = false;
      else {
        this.call.held = false;
        if (this.call.muted) {
          try { session.mute({ audio: true }); } catch (_err) { /* ignore */ }
        }
      }
      this._notifyCall(this.call);
    });
    const end = (e) => {
      if (this._session !== session) return;
      const call = this.call;
      this._session = null;
      this.call = null;
      this._remoteStream = null;
      clearTimeout(this._iceTimer);
      this._iceTimer = null;
      this._notifyCall(null, { ...call, cause: e && e.cause, originator: e && e.originator });
    };
    session.on('ended', end);
    session.on('failed', end);
    this._notifyCall(this.call);
  }

  _watchTracks(pc) {
    if (!pc || pc.__caWatched) return;
    pc.__caWatched = true;
    pc.addEventListener('track', (e) => {
      const stream = (e.streams && e.streams[0]) || new MediaStream([e.track]);
      if (stream.getAudioTracks().length) this._remoteStream = stream;
      this._onRemoteStream(stream);
    });
  }

  audioStreams() {
    const target = this._activeTarget();
    if (target) return target.audioStreams();
    const pc = this._session && this._session.connection;
    const local = new MediaStream();
    if (pc && typeof pc.getSenders === 'function') {
      pc.getSenders().forEach((sender) => {
        if (sender.track && sender.track.kind === 'audio' && !local.getTracks().includes(sender.track)) {
          local.addTrack(sender.track);
        }
      });
    }
    return {
      local: local.getAudioTracks().length ? local : null,
      remote: this._remoteStream,
    };
  }

  dial(number, line = '') {
    const target = this._activeTarget();
    if (target) return target.dial(number, line);
    const clean = caPhoneNumber(number);
    if (!CA_PHONE_NUMBER_RE.test(clean)) throw new Error('number');
    if (!this._ua || !this.registered) throw new Error('offline');
    if (this._session) throw new Error('busy');
    this._dialing = clean;
    this._dialingLine = line || '';
    try {
      const opts = this._options();
      if (line) opts.extraHeaders = [`X-CA-Line: ${line}`];
      this._ua.call(`sip:${clean}@${(this.config && this.config.uri || 'sip:ca@chatassistant').split('@')[1]}`, opts);
    } finally {
      this._dialing = '';
      this._dialingLine = '';
    }
    return clean;
  }

  answer() {
    const target = this._activeTarget();
    if (target) return target.answer();
    if (this._session && this.call && this.call.state === 'ringing') this._session.answer(this._options());
  }

  /** Decline (ringing; busy when dnd) or hang up. */
  hangup(busy = false) {
    const target = this._activeTarget();
    if (target) return target.hangup(busy);
    const session = this._session;
    if (!session) return;
    try {
      if (this.call && this.call.state === 'ringing' && this.call.direction === 'in') {
        session.terminate(busy ? { status_code: 486, reason_phrase: 'Busy Here' } : { status_code: 603, reason_phrase: 'Decline' });
      } else {
        session.terminate();
      }
    } catch (_err) { /* already over */ }
  }

  toggleMute() {
    const target = this._activeTarget();
    if (target) return target.toggleMute();
    if (!this._session || !this.call) return false;
    if (this.call.muted) this._session.unmute({ audio: true });
    else this._session.mute({ audio: true });
    this.call.muted = !this.call.muted;
    this._notifyCall(this.call);
    return this.call.muted;
  }

  toggleHold() {
    const target = this._activeTarget();
    if (target) return target.toggleHold();
    if (!this._session || !this.call || this.call.state !== 'active') return false;
    const next = !this.call.held;
    let started = false;
    try {
      started = Boolean(next ? this._session.hold() : this._session.unhold());
    } catch (_err) {
      started = false;
    }
    this.call.held = next;
    if (!started) {
      this._setHoldTracks(next);
    }
    this._notifyCall(this.call);
    return this.call.held;
  }

  _setHoldTracks(held) {
    const pc = this._session && this._session.connection;
    if (!pc) return;
    pc.getSenders().forEach((s) => {
      if (s.track && s.track.kind === 'audio') {
        s.track.enabled = held ? false : !this.call.muted;
      }
    });
    pc.getReceivers().forEach((r) => {
      if (r.track && r.track.kind === 'audio') {
        r.track.enabled = !held;
      }
    });
  }

  dtmf(tone) {
    const target = this._activeTarget();
    if (target) return target.dtmf(tone);
    if (this._session && this.call && this.call.state === 'active' && /^[0-9*#]$/.test(tone)) {
      try { this._session.sendDTMF(tone, { transportType: 'RFC2833' }); } catch (_err) { /* ignore */ }
    }
  }
}

