import { caNightSettings } from './night-settings.js';
import { caT } from '../core/i18n.js';

export class CaBabyphoneController {
  constructor(card) {
    this.card = card;
    this.peers = new Map();
    this.alerts = new Map();
    this.disconnect = () => {
      const s = this.session;
      if (!s) return;
      if (s.source) {
        this.resetViewer(s);
        this.viewerStatus(s, caT('Verbinde wieder …'));
      } else {
        this.close(false, true);
        if (this.resumeToken) this.pauseSender();
      }
    };
    this.hide = () => this.close(!!this.session?.source, true);
    this.visible = () => {
      if (globalThis.document?.hidden) {
        if (this.session?.source) this.stopTalk(this.session);
        return;
      }
      if (this.session) this.wake(this.session);
      if (!this.session || this.session.source) void this.resumeViewer();
    };
    this.show = event => { if (event.persisted && !this.session) this.visible(); };
    this.navigate = () => { if (this.link()) this.visible(); };
    globalThis.document?.addEventListener?.('visibilitychange', this.visible);
    window.addEventListener('pageshow', this.show);
    window.addEventListener('location-changed', this.navigate);
    // Camera capture stays tab-scoped. Only the viewer survives an app restart.
    this.storageKey = 'chatassistant_babyphone_' + card._stationId;
    this.nightKey = this.storageKey + '_night';
    this.awakeKey = this.storageKey + '_awake';
    this.keepAwake = true;
    try { this.keepAwake = localStorage.getItem(this.awakeKey) !== '0'; } catch { /* use default */ }
    let night;
    try { night = JSON.parse(localStorage.getItem(this.nightKey)); } catch { /* use defaults */ }
    this.night = caNightSettings(night);
    try { this.resumeToken = sessionStorage.getItem(this.storageKey); } catch { /* memory only */ }
    this.viewerKey = this.storageKey + '_viewer_' + card._hass?.user?.id;
    try {
      const saved = JSON.parse(localStorage.getItem(this.viewerKey));
      if (typeof saved?.source === 'string' && saved.source && saved.source !== card._stationId &&
          typeof saved.token === 'string' && saved.token) this.viewer = saved;
    } catch { /* unavailable or invalid storage */ }
  }

  destroy() {
    this.destroyed = true;
    globalThis.document?.removeEventListener?.('visibilitychange', this.visible);
    window.removeEventListener('pageshow', this.show);
    window.removeEventListener('location-changed', this.navigate);
    clearTimeout(this.resumeRetry);
    this.close(!!this.session?.source, true);
    this.paused?.close();
    this.paused = null;
    for (const alert of this.alerts.values()) alert.dialog.close();
  }

  rememberViewer(viewer) {
    this.viewer = viewer;
    try {
      if (viewer) localStorage.setItem(this.viewerKey, JSON.stringify(viewer));
      else localStorage.removeItem(this.viewerKey);
    } catch { /* memory only */ }
  }

  link() {
    const search = window.location?.search;
    const link = search && new URLSearchParams(search).get('ca_babyphone');
    return /^[0-9a-f]{32}$/.test(link) ? link : null;
  }

  async resumeViewer() {
    const tabs = this.card._rt?.tabs;
    if (this.destroyed || globalThis.document?.hidden || this.resumeToken ||
        (tabs && !tabs.leader) || (this.session && !this.session.source)) return;
    const link = this.link();
    if (link) {
      const current = this.session;
      let sources;
      try {
        sources = await this.send('list', { link });
      } catch {
        return; // Station registration will retry the link.
      }
      if (this.destroyed || this.link() !== link || this.session !== current || globalThis.document?.hidden) return;
      const url = new URL(window.location.href);
      url.searchParams.delete('ca_babyphone');
      history.replaceState(history.state, '', url);
      const [item] = Object.entries(sources);
      if (!item) return;
      const [source, token] = item;
      if (this.session && this.session.token !== token) this.close();
      for (const alert of this.alerts.values()) alert.dialog.close();
      this.rememberViewer({ source, token });
    }
    const checkLate = this.checkLate;
    this.checkLate = false;
    const s = this.session;
    if (s?.source) {
      s.delay = 1000;
      s.picture.checked = false;
      await this.connectViewer(s);
    } else if (this.viewer) {
      await this.watch(this.viewer.source, this.viewer.token, true);
    }
    if (!checkLate || this.session || this.viewer || this.destroyed) return;
    try {
      // Only grants made while this station was offline, never a closed viewer.
      const sources = await this.send('list', { view: 'late' });
      const [item] = Object.entries(sources);
      if (item) return this.joinLate(...item);
    } catch { /* Retry after the next station registration. */ }
  }

  joinLate(source, token) {
    const tabs = this.card._rt?.tabs;
    if (this.destroyed || this.session || this.viewer || this.resumeToken ||
        this.link() || (tabs && !tabs.leader)) return;
    if (globalThis.document?.hidden) {
      this.checkLate = true;
      return;
    }
    return this.watch(source, token);
  }

  remember(token) {
    this.resumeToken = token;
    try {
      if (token) sessionStorage.setItem(this.storageKey, token);
      else sessionStorage.removeItem(this.storageKey);
    } catch { /* storage disabled */ }
  }

  saveNight() {
    try { localStorage.setItem(this.nightKey, JSON.stringify(this.night)); } catch { /* memory only */ }
  }

  pauseSender() {
    if (this.paused) return;
    const paused = this.paused = this.panel(
      `<p class="baby-body" role="alert">${caT('Sender getrennt')}</p>`, () => {
        if (this.paused !== paused) return;
        this.paused = null;
        clearTimeout(this.resumeRetry);
        const token = this.resumeToken;
        this.remember(null);
        void this.stopSender(token);
      }, { stop: true });
  }

  async stopSender(token, failed = false) {
    // A user can press Stop while the connection is still down.
    const request = this.pendingStop = { token, ...(failed ? { failed } : {}) };
    try {
      await this.send('stop', request);
      if (this.pendingStop === request) this.pendingStop = null;
    } catch { /* Retry after registration. The server also has a deadline. */ }
  }

  async reconnect() {
    clearTimeout(this.resumeRetry);
    if (this.destroyed) return;
    if (this.pendingStop) await this.stopSender(this.pendingStop.token, this.pendingStop.failed);
    if (!this.resumeToken) {
      this.checkLate = !this.link();
      return this.resumeViewer();
    }
    if (this.session) return;
    const token = this.resumeToken;
    const paused = this.paused;
    this.paused = null;
    paused?.close();
    try {
      if (!await this.send('resume', { token }) && this.resumeToken === token && !this.session) {
        this.remember(null);
        this.error();
        this.checkLate = !this.link();
        return this.resumeViewer();
      }
    } catch {
      if (this.resumeToken !== token || this.session || this.destroyed) return;
      this.resumeRetry = setTimeout(() => this.reconnect(), 5000);
      this.pauseSender();
    }
  }

  send(action, data = {}) {
    return this.card._hass.callWS({
      type: 'chatassistant/babyphone', station_id: this.card._stationId, action, ...data,
    });
  }

  name(id) {
    return this.card._stations.find(s => s.station_id === id)?.name || id;
  }
}

