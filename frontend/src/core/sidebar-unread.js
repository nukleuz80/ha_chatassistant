import { caT } from './i18n.js';
import { CA_CHAT_UNREAD_KEY, CA_SIDEBAR_PATH_KEY, CA_SIDEBAR_UNREAD_KEY } from './station.js';
import { safeGetStorage, safeSetStorage } from './storage.js';
import { caGlobalFrontendHass } from '../runtime/frontend-hass.js';

/**
 * Unread messages of all modules as a number on our entry in the HA sidebar.
 * HA has no API for this. The badge copies the markup of "Notifications"; if
 * HA changes the sidebar, only the badge disappears.
 */
class CaSidebarUnread {
  constructor() {
    this._counts = { messenger: 0, xplora: 0, chat: 0 };
    this._connection = null;
    this._unsubs = [];
    this._run = 0;
    this._tries = 0;
    this._onReady = () => this._subscribe();
  }

  get enabled() {
    return safeGetStorage(CA_SIDEBAR_UNREAD_KEY, '1') !== '0';
  }

  get total() {
    return Object.values(this._counts).reduce((sum, n) => sum + n, 0);
  }

  setEnabled(on) {
    safeSetStorage(CA_SIDEBAR_UNREAD_KEY, on ? '1' : '0');
    if (on) this.start(caGlobalFrontendHass());
    else this.stop();
  }

  start(hass) {
    if (!hass?.connection?.subscribeMessage || !this.enabled) return;
    this._hass = hass;
    if (this._connection !== hass.connection) {
      this.stop();
      this._connection = hass.connection;
      this._connection.addEventListener?.('ready', this._onReady);
      this._subscribe();
      this.savedChats(safeGetStorage('chatassistant_station_id', ''));
    }
    this.render();
  }

  stop() {
    this._run += 1;
    this._timers?.forEach((timer) => clearTimeout(timer));
    this._timers?.clear();
    this._connection?.removeEventListener?.('ready', this._onReady);
    this._connection = null;
    for (const unsub of this._unsubs.splice(0)) Promise.resolve(unsub()).catch(() => {});
    Object.assign(this._counts, { messenger: 0, xplora: 0 });
    this.render();
  }

  _later(fn, ms) {
    this._timers ||= new Set();
    const timer = setTimeout(() => {
      this._timers.delete(timer);
      fn();
    }, ms);
    this._timers.add(timer);
  }

  // Own resubscribe: after a HA restart the commands can be missing for a moment.
  _subscribe() {
    const run = ++this._run;
    this._unsubs = [];
    this._listen(run, 'chatassistant/messenger/subscribe_unread', ({ total }) => this.set('messenger', total));
    this._listen(run, 'chatassistant/xplora/subscribe_threads', () => this._loadXplora(run));
  }

  _listen(run, type, onEvent, attempt = 0) {
    if (this._run !== run) return;
    this._connection.subscribeMessage((event) => {
      if (this._run === run) onEvent(event || {});
    }, { type }, { resubscribe: false }).then((unsub) => {
      if (this._run === run) this._unsubs.push(unsub);
      else return unsub();
    }).catch((err) => {
      if (this._run !== run || err?.code === 'unauthorized' || attempt >= 5) return;
      this._later(() => this._listen(run, type, onEvent, attempt + 1), 30000);
    });
  }

  _loadXplora(run) {
    if (this._xploraRun === run) {
      this._xploraAgain = true;
      return;
    }
    this._xploraRun = run;
    this._xploraAgain = false;
    this._connection.sendMessagePromise({ type: 'chatassistant/xplora/threads' }).then(({ threads }) => {
      if (this._run === run) this.set('xplora', (threads || []).reduce((sum, t) => sum + (t.unread || 0), 0));
    }).catch(() => {}).finally(() => {
      if (this._xploraRun !== run) return;
      this._xploraRun = null;
      if (this._xploraAgain && this._run === run) this._loadXplora(run);
    });
  }

  set(module, count) {
    const next = Math.max(0, Number(count) || 0);
    if (this._counts[module] === next) return;
    this._counts[module] = next;
    this.render();
  }

  /** Conference and room threads end with the call, they have no list entry. */
  setChats(threads, stationId) {
    const open = [...threads].filter(([id]) => !['all', 'default', 'room_partner'].includes(id));
    try {
      window.sessionStorage.setItem(CA_CHAT_UNREAD_KEY, JSON.stringify({ stationId, open }));
    } catch {
      // Private mode: the number then starts at zero after a reload.
    }
    this.set('chat', open.reduce((sum, [, n]) => sum + n, 0));
  }

  savedChats(stationId) {
    try {
      const saved = JSON.parse(window.sessionStorage.getItem(CA_CHAT_UNREAD_KEY));
      if (saved?.stationId !== stationId) return [];
      const open = saved.open.filter(([id, n]) => typeof id === 'string' && n > 0);
      this.set('chat', open.reduce((sum, [, n]) => sum + n, 0));
      return open;
    } catch {
      return [];
    }
  }

  /** Remember the first dashboard with the card for homes without our own page. */
  notePage() {
    const path = window.location?.pathname?.split('/')[1];
    const known = safeGetStorage(CA_SIDEBAR_PATH_KEY, '');
    if (path && path !== known && !(known && this._item(known))) {
      safeSetStorage(CA_SIDEBAR_PATH_KEY, path);
      this.render();
    }
  }

  _sidebar() {
    if (typeof document === 'undefined') return null;
    return document.querySelector?.('home-assistant')?.shadowRoot
      ?.querySelector('home-assistant-main')?.shadowRoot?.querySelector('ha-sidebar')?.shadowRoot || null;
  }

  _item(path) {
    return this._sidebar()?.getElementById(`sidebar-panel-${path}`) || null;
  }

  render() {
    const count = this.enabled ? this.total : 0;
    const root = this._sidebar();
    if (!root) {
      this._observer?.disconnect();
      this._observed = null;
      // The sidebar can appear after the card script.
      if (count && this._tries < 60 && !this._waiting) {
        this._tries += 1;
        this._waiting = true;
        setTimeout(() => { this._waiting = false; this.render(); }, 1000);
      }
      return;
    }
    this._tries = 0;
    const paths = ['chatassistant-app', 'chatassistant', safeGetStorage(CA_SIDEBAR_PATH_KEY, '')];
    const item = count ? paths.map((path) => path && this._item(path)).find(Boolean) : null;
    // HA reuses entries for other pages when the order changes.
    for (const old of root.querySelectorAll('.ca-unread')) {
      if (old.parentNode !== item) old.remove();
    }
    // The Custom Sidebar plugin hides every badge on entries without this mark.
    if (this._marked && this._marked !== item) {
      if (!this._marked.querySelector('.badge[slot="end"]')) this._marked.removeAttribute('data-notification');
      this._marked = null;
    }
    if (item) {
      if (item.getAttribute('data-notification') !== 'true') {
        item.setAttribute('data-notification', 'true');
        this._marked = item;
      }
      const text = count > 99 ? '99+' : String(count);
      const label = count === 1 ? caT('1 ungelesene Nachricht') : caT('{0} ungelesene Nachrichten', count);
      for (const slot of ['start', 'end']) {
        let badge = item.querySelector(`.ca-unread[slot="${slot}"]`);
        if (!badge) {
          badge = document.createElement('span');
          badge.className = 'badge ca-unread';
          badge.slot = slot;
          if (slot === 'start') {
            // HA positions this one only next to its own ha-svg-icon.
            badge.setAttribute('aria-hidden', 'true');
            badge.style.cssText = 'position:absolute;top:var(--ha-space-1,4px);left:26px;padding:0 var(--ha-space-1,4px);'
              + 'font-size:.65em;line-height:var(--ha-line-height-expanded,2);border-radius:var(--ha-border-radius-md,8px)';
          } else badge.setAttribute('role', 'img');
          item.append(badge);
        }
        if (badge.textContent !== text) badge.textContent = text;
        if (slot === 'end' && badge.getAttribute('aria-label') !== label) badge.setAttribute('aria-label', label);
      }
    }
    if (!count) {
      this._observer?.disconnect();
      this._observed = null;
    } else if (this._observed !== root && typeof MutationObserver === 'function') {
      this._observer ||= new MutationObserver(() => this.render());
      this._observer.disconnect();
      this._observer.observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ['id', 'data-notification'] });
      this._observed = root;
    }
  }
}

export const caSidebarUnread = new CaSidebarUnread();

