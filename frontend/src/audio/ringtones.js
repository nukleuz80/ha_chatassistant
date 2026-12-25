import { caK, caT, caTable } from '../core/i18n.js';
import { safeGetStorage, safeSetStorage } from '../core/storage.js';

export const CA_SETTINGS_TAB_KEY = 'chatassistant_settings_tab';
export const CA_COMMUNITY_LINKS = {
  github: 'https://github.com/nukleuz80/ha_chatassistant/issues/new/choose',
  matrix: 'https://matrix.to/#/#chatassistant:matrix.org',
  discord: '',
};

// G3: how an incoming call rings on a page without a ChatAssistant card,
// per device: small card top right (default) or full screen
const CA_RING_STYLE_KEY = 'chatassistant_ring_style';

export function caRingStyle() {
  return safeGetStorage(CA_RING_STYLE_KEY, 'card') === 'full' ? 'full' : 'card';
}

// Only pictures served by this HA instance: "//host/x.jpg" also starts with
// "/" and would make the browser fetch from elsewhere while it rings (v2.63.4)
export function caLocalImagePath(path) {
  return typeof path === 'string' && /^\/(?![\/\\])/.test(path) ? path : '';
}

// Caller's HA profile picture as avatar in the ring card, per device (G3)
export const CA_RING_PHOTO_KEY = 'chatassistant_ring_photo';
export const CA_RING_NOTIFICATION_KEY = 'chatassistant_ring_notification';

export function caRingPhotoEnabled() {
  return safeGetStorage(CA_RING_PHOTO_KEY, '1') !== '0';
}

export function caRingNotificationButton(rt) {
  if (!rt?.tabs || typeof Notification !== 'function' || Notification.permission === 'denied'
      || (Notification.permission === 'granted' && safeGetStorage(CA_RING_NOTIFICATION_KEY, '') === '1')) return '';
  return `<button type="button" class="ca-ring-notify">${caT('Browser-Benachrichtigungen erlauben')}</button>`;
}

export function caWireRingNotification(root, rt) {
  const button = root.querySelector('.ca-ring-notify');
  if (!button) return;
  button.onclick = async () => {
    button.disabled = true;
    try {
      const permission = Notification.permission === 'granted' ? 'granted' : await Notification.requestPermission();
      if (permission === 'granted') {
        safeSetStorage(CA_RING_NOTIFICATION_KEY, '1');
        rt.tabs?.syncRing();
      }
      button.hidden = permission !== 'default';
    } catch (err) {
      console.debug('[ChatAssistant] Browser notification permission unavailable:', err?.name);
    } finally {
      button.disabled = false;
    }
  };
}

export function caSetRingStyle(style) {
  safeSetStorage(CA_RING_STYLE_KEY, style === 'full' ? 'full' : 'card');
}

// Built-in ringtones, synthesised (v2.34.0)
function caNote(ctx, out, freq, start, dur, { type = 'sine', vol = 0.18, attack = 0.01 } = {}) {
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, start);
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(vol, start + attack);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + dur);
  osc.connect(gain);
  gain.connect(out);
  osc.start(start);
  osc.stop(start + dur + 0.05);
}

export const CA_RING_PATTERNS = caTable({
  classic: {
    name: caK('Klassisch'), every: 2200,
    play(ctx, out, t) {
      caNote(ctx, out, 440, t, 0.9);
      caNote(ctx, out, 480, t + 0.18, 0.72);
    },
  },
  bell: {
    name: caK('Telefonklingel'), every: 3000,
    play(ctx, out, t) {
      // Hammer between two bells: 25 strikes a second
      for (let i = 0; i < 25; i++) {
        caNote(ctx, out, i % 2 ? 1180 : 940, t + i * 0.04, 0.05, { type: 'triangle', vol: 0.12, attack: 0.003 });
      }
    },
  },
  dingdong: {
    name: caK('Ding-Dong'), every: 2600,
    play(ctx, out, t) {
      caNote(ctx, out, 659, t, 1.1, { type: 'triangle', vol: 0.22 });
      caNote(ctx, out, 523, t + 0.55, 1.4, { type: 'triangle', vol: 0.22 });
    },
  },
  marimba: {
    name: caK('Marimba'), every: 2000,
    play(ctx, out, t) {
      [523, 659, 784, 1047, 784, 1047].forEach((f, i) => caNote(ctx, out, f, t + i * 0.12, 0.35, { vol: 0.2, attack: 0.004 }));
    },
  },
  digital: {
    name: caK('Digital'), every: 1600,
    play(ctx, out, t) {
      for (let i = 0; i < 3; i++) caNote(ctx, out, 1400, t + i * 0.16, 0.09, { type: 'square', vol: 0.06, attack: 0.003 });
    },
  },
  harp: {
    name: caK('Harfe'), every: 3200,
    play(ctx, out, t) {
      [262, 330, 392, 523, 659, 784, 1047].forEach((f, i) => caNote(ctx, out, f, t + i * 0.09, 1.6, { vol: 0.13, attack: 0.005 }));
    },
  },
  soft: {
    name: caK('Sanft'), every: 3400,
    play(ctx, out, t) {
      caNote(ctx, out, 392, t, 1.4, { vol: 0.14, attack: 0.25 });
      caNote(ctx, out, 523, t + 0.6, 1.6, { vol: 0.14, attack: 0.25 });
    },
  },
  retro: {
    name: caK('Retro'), every: 2400,
    play(ctx, out, t) {
      [659, 784, 1319, 1047, 1175, 1568].forEach((f, i) => caNote(ctx, out, f, t + i * 0.1, 0.09, { type: 'square', vol: 0.05, attack: 0.003 }));
    },
  },
});

export const CA_RING_KEYS = { call: 'ca_ringtone_call', phone: 'ca_ringtone_phone' };

export function caRingtonePref(kind) {
  return safeGetStorage(CA_RING_KEYS[kind], '') || 'classic';
}

// ==========================================
// 1. AudioSynthesizer Module
// ==========================================
export class AudioSynthesizer {
  constructor() {
    this._audioCtx = null;
    this._ringInterval = null;
    this._ringNodes = [];
    this._ringToken = 0;
    this._toneCache = new Map();
    this.loadTone = null;
  }

  _getAudioContext() {
    if (!this._audioCtx || this._audioCtx.state === 'closed') {
      const AudioCtxClass = window.AudioContext || window.webkitAudioContext;
      this._audioCtx = new AudioCtxClass();
    }
    if (this._audioCtx.state === 'suspended') {
      this._audioCtx.resume().catch(() => {});
    }
    return this._audioCtx;
  }

  armUnlock() {
    if (!window.AudioContext && !window.webkitAudioContext) return;
    const listeners = new AbortController();
    this._unlockListeners = listeners;
    const done = () => {
      if (this._audioCtx.state === 'running') listeners.abort();
    };
    const unlock = () => {
      this._getAudioContext().addEventListener('statechange', done, { signal: listeners.signal });
      done();
    };
    const onGesture = (event) => {
      if (event.isTrusted && navigator.userActivation?.isActive !== false) unlock();
    };
    const options = { capture: true, passive: true, signal: listeners.signal };
    window.addEventListener('pointerdown', onGesture, options);
    // Touch enables user activation on release.
    window.addEventListener('pointerup', onGesture, options);
    window.addEventListener('keydown', onGesture, options);
    if (navigator.userActivation?.isActive) unlock();
  }

  dispose() {
    this._unlockListeners?.abort();
    this.stop();
    if (this._audioCtx && this._audioCtx.state !== 'closed') this._audioCtx.close().catch(() => {});
  }

  get ringBlocked() { return Boolean(this._resumeRing); }

  // Ringtone: a built-in id or 'custom:<id>' (uploaded in Home Assistant, v2.34.0)
  playRingChime(tone = 'classic', once = false) {
    this.stop();
    if (!window.AudioContext && !window.webkitAudioContext) return;
    const ctx = this._getAudioContext();
    if (ctx.state !== 'running') {
      // The audio clock is paused too. Wait before scheduling any notes.
      this._resumeRing = () => {
        if (ctx.state !== 'running') return;
        this.playRingChime(tone, once);
        this.onRingUnlocked?.();
      };
      ctx.addEventListener('statechange', this._resumeRing);
      return;
    }
    const token = ++this._ringToken;
    if (String(tone).startsWith('custom:')) {
      this._playCustom(ctx, tone.slice(7), token, once).catch((err) => {
        console.warn('[ChatAssistant] Eigener Klingelton nicht abspielbar:', err);
        if (token === this._ringToken) this.playRingChime('classic', once);
      });
      return;
    }
    const def = CA_RING_PATTERNS[tone] || CA_RING_PATTERNS.classic;
    const ring = () => {
      try {
        const out = ctx.createGain();
        out.gain.value = 1;
        out.connect(ctx.destination);
        this._ringNodes.push(out);
        def.play(ctx, out, ctx.currentTime + 0.02);
      } catch (err) {
        console.warn('[ChatAssistant] Audio error:', err);
      }
    };
    ring();
    if (!once) this._ringInterval = setInterval(ring, def.every);
  }

  async _playCustom(ctx, id, token, once) {
    let buffer = this._toneCache.get(id);
    if (!buffer) {
      if (!this.loadTone) throw new Error(caT('kein Zugriff'));
      const resp = await this.loadTone(id);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const bytes = await resp.arrayBuffer();
      buffer = await new Promise((resolve, reject) => {
        const p = ctx.decodeAudioData(bytes, resolve, reject);
        if (p && p.then) p.then(resolve, reject);
      });
      this._toneCache.set(id, buffer);
    }
    if (token !== this._ringToken) return;
    const src = ctx.createBufferSource();
    const gain = ctx.createGain();
    gain.gain.value = 0.8;
    src.buffer = buffer;
    src.loop = !once;
    src.connect(gain);
    gain.connect(ctx.destination);
    src.start();
    if (once) src.stop(ctx.currentTime + Math.min(buffer.duration, 6));
    this._ringNodes.push(src, gain);
  }

  playBusyTone() {
    this.stop();
    const ctx = this._getAudioContext();
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.frequency.setValueAtTime(400, now);
    gain.gain.setValueAtTime(0.2, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.4);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.4);
  }

  stop() {
    this._ringToken++;
    if (this._resumeRing) {
      this._audioCtx.removeEventListener('statechange', this._resumeRing);
      this._resumeRing = null;
    }
    if (this._ringInterval) {
      clearInterval(this._ringInterval);
      this._ringInterval = null;
    }
    for (const node of this._ringNodes.splice(0)) {
      try {
        if (node.stop) node.stop();
        node.disconnect();
      } catch (e) {}
    }
  }
}

