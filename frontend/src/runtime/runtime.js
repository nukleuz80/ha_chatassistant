import { CA_RING_NOTIFICATION_KEY, caRingtonePref } from '../audio/ringtones.js';
import { caBabyMedia } from '../babyphone/lock-screen.js';
import { caDoorSign, caDoorSignMedia } from '../babyphone/media-helpers.js';
import { caAccess, caMay } from '../core/access.js';
import { caIsGerman, caT } from '../core/i18n.js';
import { caSidebarUnread } from '../core/sidebar-unread.js';
import { caGlobalReachability } from '../core/station.js';
import { safeGetStorage } from '../core/storage.js';
import { CA_GLOBAL_REACHABILITY_KEY, CA_XPLORA_DISCOVERY_INTERVAL } from '../header.js';
import { caGlobalFrontendHass } from './frontend-hass.js';
import { caStartGlobalDoorbellRuntime } from './global-start.js';
import { caMakeInitialState } from './state.js';
import { CaStationTabs } from './tabs.js';

class ChatAssistantRuntime {
  constructor() {
    this.state = caMakeInitialState();
    this.booted = false;
    this.cards = new Set();
    this.dock = null;
    this.engine = null;
    this._dockTimer = null;
    this._inBroadcast = false;
    this._shuttingDown = false;
    this._keepCardStation = false;
    this.cameras = [];
    this._cameraListRequest = 0;
  }

  hasActiveSession() {
    return Boolean(this.state._call || this.state._isConference || this.state._directChat || (this.state._phone && this.state._phone.call));
  }

  allowsIncoming(kind) {
    if (this.dashboardCards().length) return true;
    if (this.globalAllowed === false) return false;
    const prefs = caGlobalReachability(this.state._stationId);
    return prefs.enabled === true ? prefs[kind] === true : this._keepCardStation;
  }

  _needsStation() {
    return this.dashboardCards().length > 0 || (this.globalAllowed !== false
      && (this._keepCardStation || caGlobalReachability(this.state._stationId).enabled === true));
  }

  wantsMessageToasts() {
    const prefs = caGlobalReachability(this.state._stationId);
    return this.globalAllowed !== false && prefs.enabled === true && prefs.messages === true;
  }

  showMessage(sender, text, open) {
    if (!this.wantsMessageToasts() || this.dashboardCards().length || this.dock?.mode === 'expanded'
        || this.state._isDnd || this.state._quiet || (this.tabs && !this.tabs.leader)
        || this.state._call || this.state._phone?.call) return;
    this.dock?.showMessage(sender, text, () => {
      if (this.wantsMessageToasts() && !this.state._isDnd && !this.state._quiet) open();
    });
  }

  showDoorbell(event, mirrored = false) {
    if (!event?.event_id) return;
    if (!mirrored && this.tabs?.leader) this.tabs.post('doorbell', { event });
    if (!this.allowsIncoming('doorbell')) return;
    const cards = this.uiCards().filter((card) => card._showCameraRing(event));
    if (cards.length) {
      if (!mirrored && this._lastCameraRing !== event.event_id && !this.state._quiet && !this.state._isDnd) {
        this.state._audioSynth?.playRingChime(caRingtonePref('call'), true);
      }
      this._lastCameraRing = event.event_id;
      return;
    }
    // A page without a card never hands over new HA state (v2.55.1).
    this.refreshGlobalHass();
    if (this.dock) this.dock.showDoorbell({ ...event, received_at: Date.now() });
  }

  /** A visitor without an account rings by QR code. */
  async handleDoorSign(event) {
    // While the module loads, later events wait behind the ring in order.
    if (!this.doorSign && !this._doorSignLoading && event.action !== 'ringing') return;
    this._doorSignLoading ??= caDoorSign().then(({ DoorSignCalls }) => {
      this.doorSign = new DoorSignCalls({
        hass: () => this.state._hass,
        stationId: () => this.state._stationId,
        german: caIsGerman,
        blocked: () => this._shuttingDown || this.hasActiveSession() || this.state._isDnd || !this.allowsIncoming('doorbell'),
        ring: (on) => {
          if (!on) this.state._audioSynth?.stop();
          else if (!this.state._quiet) {
            this.engine._initCallModules();
            this.engine._playIncomingRing('call');
          }
        },
        media: caDoorSignMedia,
      });
    }).catch((err) => {
      this._doorSignLoading = null;
      console.warn('[ChatAssistant] QR doorbell could not be loaded:', err?.name);
    });
    await this._doorSignLoading;
    this.doorSign?.handle(event);
  }

  transferDoorbellToCamera(card, profileId) {
    const event = this.state._doorbell;
    if (event?.profile_id !== profileId || !card._showCameraRing(event)) return;
    this._lastCameraRing = event.event_id;
    this.dock?.closeDoorbell();
  }

  async refreshCameras() {
    const request = ++this._cameraListRequest;
    if (!caMay(this.state._hass, 'cameras')) {
      if (this.cameras.length) {
        this.cameras = [];
        this.broadcastUi('_syncCameraTabs');
      }
      return;
    }
    const connection = this.state._hass?.connection;
    if (!connection) return;
    try {
      const { cameras } = await connection.sendMessagePromise({
        type: 'chatassistant/cameras', station_id: this.state._stationId,
      });
      if (request !== this._cameraListRequest || !Array.isArray(cameras)) return;
      if (JSON.stringify(this.cameras) === JSON.stringify(cameras)) return;
      this.cameras = cameras;
      if (this.tabs?.leader) this.tabs.post('cameras', { cameras });
      this.broadcastUi('_syncCameraTabs');
    } catch (err) {
      if (err?.code !== 'unknown_command') {
        console.debug('[ChatAssistant] Camera tabs unavailable:', err?.code);
      }
    }
  }

  // Without a card on the page nobody calls setHass, so states and the
  // signed entity_picture URLs (tokens rotate every few minutes) go stale
  refreshGlobalHass() {
    if (this.uiCards().length) return;
    const hass = caGlobalFrontendHass();
    if (hass && hass !== this.state._hass) this.setHass(hass);
  }

  uiCards() {
    return [...this.cards].filter((c) => c.isConnected && !c._isPreview && !c._isEngineHost);
  }

  dashboardCards() {
    return this.uiCards().filter((card) => !card._isDockExpanded);
  }

  visibleCallCards() {
    return this.uiCards().filter((c) => {
      if (c._isDockExpanded) return true;
      if (c._layout !== 'tile') return true;
      if (c._tileCollapsedInCall) return false;
      return Boolean(c._isTileExpanded || this.state._call || this.state._directChat);
    });
  }

  primaryUiCard() {
    const visible = this.visibleCallCards();
    if (visible.length) return visible.find((c) => c._isDockExpanded) || visible[visible.length - 1];
    const all = this.uiCards();
    return all.length ? all[all.length - 1] : null;
  }

  activeUiRoot(fallbackHost = null) {
    if (this.dock && this.dock.mode === 'expanded' && this.dock.expandedCard && this.dock.expandedCard.shadowRoot) {
      return this.dock.expandedCard.shadowRoot;
    }
    const primary = this.primaryUiCard();
    if (primary && primary.shadowRoot) return primary.shadowRoot;
    if (this.dock && this.dock.mode !== 'hidden' && this.dock.shadowRoot) return this.dock.shadowRoot;
    // No card on this page (global runtime): the engine's own root sits in a
    // hidden slot, so dialogs and toasts (conference invite) go to the dock
    if (fallbackHost && typeof fallbackHost._isEngine === 'function' && fallbackHost._isEngine() && this.dock && this.dock.shadowRoot) return this.dock.shadowRoot;
    return (fallbackHost && fallbackHost.shadowRoot) || null;
  }

  _ensureDock() {
    if (!this.dock && typeof document !== 'undefined') {
      const dock = document.createElement('chatassistant-dock');
      dock._rt = this;
      this.dock = dock;
    }
    if (this.dock && !this.dock.isConnected) (document.body || document.documentElement).appendChild(this.dock);
    if (!this.engine && this.dock) {
      this.engine = this.dock.engineCard;
    }
  }

  boot(hass, config) {
    this._ensureDock();
    if (hass) this.setHass(hass);
    if (config) this.captureConfig(config, false);
    if (!this.booted) {
      this.booted = true;
      if (typeof window !== 'undefined' && !window.__caUnloadWired) {
        window.__caUnloadWired = true;
        window.addEventListener('pagehide', (ev) => {
          if (ev.persisted) return;
          this.shutdownOnTabClose();
        });
        window.addEventListener('beforeunload', () => this.shutdownOnTabClose());
        window.addEventListener('storage', (ev) => {
          if (ev.key === CA_GLOBAL_REACHABILITY_KEY) this.updateStationTabs();
          if (ev.key === CA_RING_NOTIFICATION_KEY) this.tabs?.syncRing();
          if (!this.tabs?.leader) return;
          if (ev.key === `chatassistant_dnd_${this.state._stationId}`
              || ev.key === `chatassistant_dnd_until_${this.state._stationId}`) {
            this.state._isDnd = safeGetStorage(`chatassistant_dnd_${this.state._stationId}`, '') === 'true';
            this.state._dndUntil = Number(safeGetStorage(`chatassistant_dnd_until_${this.state._stationId}`, '')) || null;
            this.engine._armDndTimer();
            this.state._signaling?.setDnd(this.state._isDnd).catch(() => {});
            this.engine._renderHeaderBadges();
          }
        });
        window.addEventListener('location-changed', () => {
          this.broadcastUi('_refreshXploraLink');
          this.broadcastUi('_refreshTranscriptLink');
          this.broadcastUi('_refreshNavLink');
          if (!this.engine) return;
          if (this.state._stations && this.state._stations.length) this.engine._handleCallbackLink();
          this.engine._handleDialLink();
        });
        window.addEventListener('focus', () => this.preferCardTab());
        window.addEventListener('keydown', (ev) => {
          if ((ev.key !== 'm' && ev.key !== 'M') || ev.ctrlKey || ev.metaKey || ev.altKey) return;
          const hasCall = this.state._call && this.state._call.state === 'connected';
          const hasPhone = this.state._phone && this.state._phone.call && this.state._phone.call.state === 'active';
          if (!hasCall && !hasPhone) return;
          const el = ev.composedPath()[0];
          if (el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName || ''))) return;
          ev.preventDefault();
          ev.stopImmediatePropagation();
          if (ev.repeat) return;
          if (hasPhone && !hasCall) {
            this.state._phone.toggleMute();
            this.syncDock(true);
            this.broadcastUi('_renderPhoneOverlay');
          } else if (this.engine) {
            this.engine._toggleMute();
          }
        }, true);
      }
      if (this.engine) {
        this.engine._armDndTimer();
        if (this.state._hass && this.state._hass.connection && !this.state._modulesReady) {
          this.engine._initModules();
        }
      }
    }
  }

  captureConfig(config, fromActiveCall = false) {
    if (!config) return;
    const isRealDashboardCard = !config._dockExpanded && !config._globalRuntime;
    const replacesGlobalBootstrap = Boolean(
      this.state._originConfig && this.state._originConfig._globalRuntime
    );
    if (
      isRealDashboardCard
      && (fromActiveCall || !this.state._originConfig || replacesGlobalBootstrap)
    ) {
      this.state._originConfig = { ...config };
      if (typeof window !== 'undefined') {
        this.state._originPath = `${window.location.pathname}${window.location.search}`;
      }
    }
  }

  setHass(hass) {
    if (!hass) return;
    this.state._hass = hass;
    if (this.uiCards().length) this._discoverXplora(hass);
    if (this.state._signaling) this.state._signaling._hass = hass;
    if (this.state._messengerEl) this.state._messengerEl.hass = hass;
    if (this.state._bridgeEl) this.state._bridgeEl.hass = hass;
    if (this.state._phone) this.state._phone.hass = hass;
    if (this.booted && this.engine && !this.state._modulesReady && hass.connection) {
      this.engine._initModules();
    }
  }

  updateStationTabs() {
    if (!this.state._modulesReady || this._shuttingDown) return;
    this.syncModuleNeeds();
    const globalEnabled = caGlobalReachability(this.state._stationId).enabled === true;
    // Keep a local card station across view changes, but never turn a global
    // station into a local one when opting out on a page without a card.
    if (globalEnabled) this._keepCardStation = false;
    else if (this.dashboardCards().length) this._keepCardStation = true;
    if (!this._needsStation()) {
      this.syncDock();
      return;
    }
    if (this._stationYield) {
      void this._stationYield.then(() => this.updateStationTabs());
      return;
    }
    const enabled = !this._stationTabsFailed && globalEnabled
      && typeof navigator.locks?.request === 'function'
      && typeof BroadcastChannel === 'function';
    if (enabled && this.tabs) return;
    if (enabled) {
      try {
        this.tabs = new CaStationTabs(this);
      } catch (err) {
        this.stationTabsUnavailable(null, err);
        return;
      }
      if (!this.hasActiveSession() && this.state._signaling) {
        const tabs = this.tabs;
        this._stationYield = Promise.resolve(this.engine._stopStation()).finally(() => {
          this._stationYield = null;
          if (this.tabs === tabs && (this.globalAllowed !== false || this.dashboardCards().length)
              && caGlobalReachability(this.state._stationId).enabled === true) tabs.start();
          else this.updateStationTabs();
        });
      } else {
        this.tabs.start();
      }
      return;
    }
    const tabs = this.tabs;
    this.tabs = null;
    tabs?.stop();
    void this.engine._startStation();
  }

  stationTabsUnavailable(tabs, err) {
    if (tabs && this.tabs !== tabs) return;
    console.debug('[ChatAssistant] Station tab coordination unavailable:', err?.name);
    this._stationTabsFailed = true;
    this.updateStationTabs();
  }

  preferCardTab() {
    if (this.tabs && !this.tabs.leader && !this.tabs.mirror
        && document.hasFocus() && this.uiCards().length) void this.tabs.take();
  }

  syncModuleNeeds() {
    if (!this.engine || !this.state._modulesReady) return;
    const hasCard = this.uiCards().length > 0;
    if (hasCard) {
      this.engine._initCallModules();
      this.engine._initPhoneTranscriber();
    }
    if (hasCard || this.wantsMessageToasts()) this.engine._initMessenger();
    else this.engine._stopMessenger();
    if (!this.wantsMessageToasts() || hasCard) this.dock.clearMessage();
  }

  /** Show, start and stop only what this user may use. */
  setAreas(areas) {
    const hass = this.state._hass;
    if (!caAccess.set(hass, areas)) return;
    if (this.tabs?.leader) this.tabs.post('access', { areas: caAccess.get(hass) });
    const engine = this.engine;
    if (!caMay(hass, 'phone')) engine._phoneStop();
    if (!caMay(hass, 'messenger')) engine._stopMessenger();
    if (!caMay(hass, 'cameras')) this.dock?.closeDoorbell();
    if (!caMay(hass, 'chat')) this.broadcastUi('_leaveDirectChat');
    if (!caMay(hass, 'history')) {
      this.state._transcripts = [];
      this.state._callLog = null;
    }
    if (!caMay(hass, 'calls') && this.state._roomClient) {
      this.state._roomClient.disconnect();
      this.state._roomClient = null;
    }
    this._xploraNextCheck = 0;
    if (this.uiCards().length) this._discoverXplora(hass);
    void this.refreshCameras();
    this.syncModuleNeeds();
    this.state._stationUiLoaded = false;
    engine._loadStationUi();
    this.broadcastUi('_updateView');
  }

  setGlobalAllowed(enabled) {
    if (this.globalAllowed === enabled) return;
    this.globalAllowed = enabled;
    this.updateStationTabs();
    this.broadcastUi('_updateView');
  }

  _discoverXplora(hass) {
    if (!hass) return;
    const owner = caMay(hass, 'xplora') ? hass.user?.id || null : null;
    if (this._xploraOwner !== owner || this._xploraConnection !== hass.connection) {
      void this._stopXploraSubscription();
      this._xploraOwner = owner;
      this._xploraConnection = hass.connection;
      this._xploraDiscovery = null;
      this._xploraNextCheck = 0;
      const wasAvailable = this.xploraAvailable;
      this.xploraAvailable = false;
      this.xploraUnread = new Map();
      this.broadcastUi('_clearXploraChat');
      if (wasAvailable) this.broadcastUi('_updateView');
    }
    if (!owner || !hass.connection || typeof hass.callWS !== 'function') return;
    if (!this._xploraSubscription && hass.connection.subscribeMessage) {
      const subscription = { changed: new Map() };
      this._xploraSubscription = subscription;
      void hass.connection.subscribeMessage(({ entity_id: entityId, refresh }) => {
        if (this._xploraSubscription !== subscription) return;
        if (refresh) {
          // A new or reconnected subscription starts with a silent snapshot.
          subscription.changed = new Map();
          subscription.snapshot = null;
        }
        if (entityId) subscription.changed.set(entityId, this.uiCards());
        if (entityId || refresh) this.broadcastUi('_refreshXploraHistory', entityId);
        this._xploraNextCheck = 0;
        this._discoverXplora(this.state._hass);
      }, { type: 'chatassistant/xplora/subscribe_threads' }).then((unsubscribe) => {
        if (this._xploraSubscription === subscription) subscription.unsubscribe = unsubscribe;
        else return unsubscribe();
      }).catch(() => {
        // Older backends only support periodic discovery.
      });
    }
    if (this._xploraDiscovery || Date.now() < this._xploraNextCheck) return;
    this._xploraNextCheck = Date.now() + CA_XPLORA_DISCOVERY_INTERVAL;
    const subscription = this._xploraSubscription;
    const changed = subscription?.changed;
    const requested = new Map(changed);
    const discovery = hass.callWS({ type: 'chatassistant/xplora/threads' });
    this._xploraDiscovery = discovery;
    void discovery.then(({ threads }) => {
      if (this._xploraDiscovery !== discovery) return;
      const available = Array.isArray(threads) && threads.length > 0;
      this.xploraUnread = new Map((available ? threads : []).map((thread) => [thread.entity_id, thread.unread || 0]));
      if (available === this.xploraAvailable) {
        this.broadcastUi('_updateXploraUnread');
      } else {
        this.xploraAvailable = available;
        if (!available) this.broadcastUi('_clearXploraChat');
        this.broadcastUi('_updateView');
      }
      if (subscription && subscription === this._xploraSubscription && changed === subscription.changed) {
        this._notifyXploraIncoming(subscription, requested, available ? threads : []);
      }
    }).catch(() => {
      // The card can be loaded on an older backend or during a reload.
    }).finally(() => {
      if (this._xploraDiscovery !== discovery) return;
      this._xploraDiscovery = null;
      if (this._xploraNextCheck === 0 && this.uiCards().length) this._discoverXplora(this.state._hass);
    });
  }

  _notifyXploraIncoming(subscription, requested, threads) {
    const previous = subscription.snapshot;
    const current = new Map(threads.map((thread) => [thread.entity_id, thread]));
    subscription.snapshot = current;
    const attached = this.uiCards();
    for (const [entityId, cards] of subscription.changed) {
      const before = previous?.get(entityId);
      const thread = current.get(entityId);
      const incoming = before?.status === 'ready' && thread?.unread > 0 && (
        thread.last_incoming_ms > before.last_incoming_ms ||
        (thread.last_incoming_ms === before.last_incoming_ms && thread.unread > (before.unread || 0))
      );
      // An event that raced the lookup can still be reflected in the next lookup.
      if (incoming || requested.get(entityId) === cards) subscription.changed.delete(entityId);
      if (incoming) {
        for (const card of cards) {
          if (attached.includes(card)) card._showXploraBanner(thread);
        }
      }
    }
  }

  async _stopXploraSubscription() {
    const unsubscribe = this._xploraSubscription?.unsubscribe;
    this._xploraSubscription = null;
    try {
      await unsubscribe?.();
    } catch {
      // The WebSocket may already be closed.
    }
  }

  attachCard(card, hass, config) {
    if (!card || card._isPreview || card._isEngineHost) return;
    const newCard = !this.cards.has(card) && !card._isDockExpanded;
    this.cards.add(card);
    if (newCard) caSidebarUnread.notePage();
    this.boot(hass, config);
    if (newCard) {
      this.updateStationTabs();
      this.preferCardTab();
      this.engine?._loadStationUi();
    }
    if (this.globalAllowed === undefined && hass?.connection && !card._isDockExpanded) {
      void caStartGlobalDoorbellRuntime(hass);
    }
    clearTimeout(this._dockTimer);
    this.syncDock(true);
    this.updateMediaSession();
  }

  detachCard(card) {
    this.cards.delete(card);
    if (!this.uiCards().length) void this._stopXploraSubscription();
    clearTimeout(this._dockTimer);
    // Short debounce prevents PiP flicker while HA reparents cards in edit/sections transitions
    this._dockTimer = setTimeout(() => {
      this.syncModuleNeeds();
      if (!this.dashboardCards().length) void caStartGlobalDoorbellRuntime();
      this.syncDock();
    }, 60);
  }

  broadcastUi(method, ...args) {
    if (this._inBroadcast) return;
    this._inBroadcast = true;
    try {
      for (const card of this.uiCards()) {
        if (typeof card[method] === 'function') {
          card[method](...args);
        }
      }
    } finally {
      this._inBroadcast = false;
    }
  }

  syncDock(immediate = false) {
    if (!this.dock?.isConnected || this._stoppingGlobal) return;
    if (immediate) clearTimeout(this._dockTimer);
    if (this.booted && !this.hasActiveSession() && !this.doorSign?.active && !this._needsStation()) {
      this._keepCardStation = false;
      this._stoppingGlobal = true;
      const tabs = this.tabs;
      this.tabs = null;
      tabs?.stop();
      this.externalChatOpen = false;
      this.dock.clearMessage();
      this.dock.closeDoorbell(true, true);
      this.dock.sync();
      this.dock.remove();
      this.booted = false;
      this._stoppingGlobal = false;
      return;
    }
    this.tabs?.syncRing();
    this.dock.sync();
    this.updateMediaSession();
  }

  updateMediaSession() {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return;
    try {
      const call = this.state._call;
      const phoneCall = this.state._phone && this.state._phone.call;
      if (!call && !phoneCall) {
        navigator.mediaSession.metadata = caBabyMedia;
        navigator.mediaSession.setActionHandler('stop', null);
        return;
      }
      const title = call
        ? (this.state._isConference ? caT('Hauskonferenz') : (call.peerName || 'ChatAssistant'))
        : (this.engine ? this.engine._phoneCallLabel(phoneCall) : caT('Festnetz'));
      if (typeof MediaMetadata !== 'undefined') {
        navigator.mediaSession.metadata = new MediaMetadata({
          title,
          artist: call ? (call.mode === 'video' ? 'ChatAssistant Video' : 'ChatAssistant Audio') : caT('ChatAssistant Festnetz'),
        });
      }
      navigator.mediaSession.setActionHandler('stop', () => {
        if (this.engine) {
          if (this.state._phone && this.state._phone.call) this.state._phone.hangup();
          else this.engine._terminateCall();
        }
      });
    } catch (_e) { /* optional browser API */ }
  }

  navigateToOrigin() {
    if (!this.state._originPath || typeof window === 'undefined') return;
    const current = `${window.location.pathname}${window.location.search}`;
    if (current !== this.state._originPath) {
      window.history.pushState(null, '', this.state._originPath);
      window.dispatchEvent(new Event('location-changed'));
    }
    if (this.dock && this.dock.mode === 'expanded') {
      this.dock.setMode('pip');
    }
  }

  shutdownOnTabClose() {
    if (this._shuttingDown) return;
    this._shuttingDown = true;
    if (this.doorSign?.active) this.doorSign.hangup();
    const tabs = this.tabs;
    this.tabs = null;
    tabs?.stop();
    try {
      if (this.state._isConference && typeof sessionStorage !== 'undefined') {
        sessionStorage.setItem(
          'chatassistant_rejoin_conf',
          JSON.stringify({ conferenceId: this.state._conferenceId || 'hauskonferenz', ts: Date.now() })
        );
      }
    } catch (_e) {}
    if (this.engine) {
      try { if (this.state._phone) this.state._phone.stop(); } catch (_e) {}
      try { if (this.state._call) this.engine._terminateCall(); } catch (_e) {}
      try { if (this.state._audioSynth) this.state._audioSynth.stop(); } catch (_e) {}
      try { if (this.state._transcription) this.state._transcription.stop(); } catch (_e) {}
      try { if (this.state._phoneTranscriber) this.state._phoneTranscriber.stop(); } catch (_e) {}
      try { if (this.dock) this.dock.closeDoorbell(true, true); } catch (_e) {}
      try { if (this.state._webrtc) this.state._webrtc.close(); } catch (_e) {}
      try { if (this.state._roomClient) this.state._roomClient.disconnect(); } catch (_e) {}
      try { if (this.state._signaling) this.state._signaling.destroy(); } catch (_e) {}
    }
  }
}

export function caGetRuntime() {
  if (typeof window === 'undefined') return null;
  if (!window.__caRuntime) {
    window.__caRuntime = new ChatAssistantRuntime();
  }
  return window.__caRuntime;
}

