import { caCapture } from '../audio/capture.js';
import { caDevicePref } from '../audio/devices.js';
import { caLocalImagePath, caRingNotificationButton, caRingPhotoEnabled, caRingStyle, caWireRingNotification } from '../audio/ringtones.js';
import { CA_DOORBELL_CSS, caCameraActionsHtml, caCameraStatusHtml, caCameraTalkHtml, caConfirmDoorUnlock, caDoorbellHeadHtml } from '../camera/common.js';
import { CaCameraPlayer } from '../camera/player.js';
import { caVisitNames } from '../core/chat-format.js';
import { caEscape } from '../core/escape.js';
import { caT } from '../core/i18n.js';
import { caDuration } from '../core/statistics.js';
import { safeGetStorage, safeSetStorage } from '../core/storage.js';
import { caMsgAvatarColor, caMsgInitials } from '../messenger/format.js';
import { ConsentDialog } from '../transcription/consent.js';
import { caBytesToBase64, caUiStyle } from '../ui/bytes.js';
import { caToast } from '../ui/dialogs.js';
import { CA_TOKENS_CSS } from '../ui/styles.js';
import { CA_SCREEN_SHARE_CSS, caScreenShareButton, caSyncDisplaySound, caSyncRemoteScreen, caSyncScreenShareButton } from '../webrtc/screen-share.js';

class ChatAssistantDock extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this._rt = null;
    this.mode = 'hidden'; // 'hidden' | 'pip' | 'expanded'
    this.engineCard = null;
    this.expandedCard = null;
    this._corner = safeGetStorage('chatassistant_dock_corner', 'br');
    this._speakerMuted = false;
    this._timer = null;
    this._dragging = false;
    this._dragStart = null;
    this._renderSkeleton();
  }

  _renderSkeleton() {
    this.shadowRoot.innerHTML = `
      <style>
        :host {
          ${CA_TOKENS_CSS}
          position: fixed;
          inset: 0;
          z-index: 9999;
          pointer-events: none;
          font-family: var(--paper-font-body1_-_font-family, Roboto, system-ui, sans-serif);
        }
        [hidden] { display: none !important; }
        #dockAudioSlot, #dockEngineSlot { display: none; }
        .ca-dialog-backdrop, .ca-toasts { pointer-events: auto; }
        #dockMessage {
          position: fixed;
          right: max(12px, env(safe-area-inset-right));
          bottom: max(16px, env(safe-area-inset-bottom));
          width: min(320px, calc(100vw - 24px));
        }
        #dockMessage button {
          pointer-events: auto;
          display: grid;
          gap: 2px;
          width: 100%;
          min-height: 48px;
          padding: 8px 12px;
          text-align: start;
          font: inherit;
          color: var(--primary-text-color);
          background: var(--card-background-color);
          border: 1px solid var(--divider-color);
          border-radius: 12px;
          box-shadow: var(--ha-card-box-shadow, 0 4px 16px #0004);
          cursor: pointer;
        }
        #dockMessage button:focus-visible { outline: 2px solid var(--primary-color); }
        #dockMessage button > * { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
        #dockMessagePreview { color: var(--secondary-text-color); }
        .dock-pip {
          pointer-events: auto;
          position: fixed;
          z-index: 10000;
          width: min(268px, calc(100vw - 24px));
          border-radius: 16px;
          background: rgba(15, 23, 42, 0.94);
          color: #f8fafc;
          box-shadow: 0 14px 36px rgba(0, 0, 0, 0.45);
          border: 1px solid rgba(255, 255, 255, 0.14);
          backdrop-filter: blur(12px);
          overflow: hidden;
          user-select: none;
          touch-action: none;
        }
        .dock-pip.corner-br { right: 16px; bottom: max(16px, env(safe-area-inset-bottom)); }
        .dock-pip.corner-bl { left: 16px; bottom: max(16px, env(safe-area-inset-bottom)); }
        .dock-pip.corner-tr { right: 16px; top: max(64px, env(safe-area-inset-top)); }
        .dock-pip.corner-tl { left: 16px; top: max(64px, env(safe-area-inset-top)); }
        .dock-head {
          display: flex;
          align-items: center;
          gap: 8px;
          padding: 8px 10px;
          cursor: grab;
          background: rgba(255, 255, 255, 0.06);
        }
        .dock-head:active { cursor: grabbing; }
        .dock-dot {
          width: 8px; height: 8px; border-radius: 50%;
          background: #10b981; flex-shrink: 0;
        }
        .dock-dot.ring { background: var(--warning-color, var(--primary-color)); }
        .dock-title {
          flex: 1; min-width: 0; font-size: 0.82rem; font-weight: 600;
          white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
        }
        .dock-clock { font-size: 0.75rem; font-variant-numeric: tabular-nums; color: #cbd5e1; }
        .dock-video-wrap {
          position: relative;
          width: 100%;
          aspect-ratio: 16 / 9;
          background: #020617;
          overflow: hidden;
        }
        .dock-video-wrap video#dockRemoteVideo {
          width: 100%; height: 100%; object-fit: cover; display: block;
        }
        .dock-video-wrap video#dockLocalVideo {
          position: absolute; right: 6px; bottom: 6px;
          width: 64px; aspect-ratio: 4 / 3; object-fit: cover;
          border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.35);
          background: #0f172a;
        }
        .dock-actions {
          display: flex; align-items: center; justify-content: space-around;
          gap: 4px; padding: 8px;
        }
        .dock-btn {
          width: 36px; height: 36px; border: none; border-radius: 50%;
          display: inline-flex; align-items: center; justify-content: center;
          background: rgba(255, 255, 255, 0.12); color: #fff; cursor: pointer;
          --mdc-icon-size: 18px;
        }
        .dock-btn:hover { background: rgba(255, 255, 255, 0.22); }
        ${CA_SCREEN_SHARE_CSS}
        .dock-video-wrap video#dockRemoteVideo.ca-shared-screen,
        .dock-video-wrap video#dockLocalVideo.ca-shared-screen { object-fit: contain; }
        .dock-video-wrap .ca-screen-share-status { top: 6px; left: 6px; }
        #dockScreenShare, #dockScreenShareAudio { flex: 0 0 44px; height: 44px; }
        #dockScreenShare.on { background: var(--ca-primary-fill); color: var(--ca-on-accent); }
        .dock-btn.off { background: var(--ca-amber); color: #111; }
        .dock-pip:has(.dock-dot.ring) { backdrop-filter: none; }
        .dock-pip:has(.dock-dot.ring) .dock-clock { color: var(--secondary-text-color); }
        .dock-pip:has(.dock-dot.ring) .dock-head { background: transparent; border-bottom: 1px solid var(--divider-color); }
        .dock-pip:has(.dock-dot.ring) .dock-actions { flex-wrap: wrap; }
        .dock-btn.hangup { background: #ef4444; color: #fff; }
        .dock-doorbell-layer {
          pointer-events: auto;
          position: fixed;
          inset: 0;
          z-index: 10002;
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 18px;
          box-sizing: border-box;
          background: rgba(0, 0, 0, .5);
        }
        .dock-doorbell-layer.compact {
          pointer-events: none;
          align-items: flex-end;
          justify-content: flex-end;
          padding: 16px;
          background: transparent;
        }
        ${CA_DOORBELL_CSS}
        .dock-doorbell-layer.compact .doorbell-panel { width: min(360px, 100%); }
        .doorbell-tabs { display: flex; padding: 0 12px; overflow-x: auto; }
        .doorbell-tab {
          min-height: 44px; min-width: 44px; flex-shrink: 0; border: 0; border-bottom: 2px solid transparent;
          padding: 4px 12px; background: transparent; color: var(--secondary-text-color);
          cursor: pointer; font: inherit; font-size: var(--ca-fs-sm);
        }
        .doorbell-tab.active { border-color: var(--primary-color); color: var(--ca-primary-text); }
        #doorVisit:not(:empty), #ringTalkback:has(button:not([hidden])) { padding: 8px; }
        #ringTalkback .ca-camera-tiles button { flex-direction: row; min-height: 48px; }
        #doorVisit [role=log] {
          max-height: 20dvh; overflow: auto; white-space: pre-wrap; overflow-wrap: anywhere;
        }
        #doorVisit button {
          min-height: 44px; min-width: 44px; margin: 3px; border: 0; border-radius: var(--ca-r-sm); padding: 8px;
          color: var(--ca-on-accent); background: var(--ca-primary-fill); cursor: pointer; font: inherit;
        }
        .doorbell-btn:disabled { opacity: 0.55; cursor: default; }
        .dock-ring-layer {
          position: fixed;
          z-index: 10001;
          pointer-events: none;
          top: max(64px, env(safe-area-inset-top));
          right: 16px;
          width: min(340px, calc(100vw - 24px));
        }
        .dock-ring-layer.full {
          inset: 0;
          width: auto;
          pointer-events: auto;
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 18px;
          box-sizing: border-box;
          background: rgba(0, 0, 0, .5);
        }
        .ring-panel { pointer-events: auto; }
        .dock-ring-layer:not(.full) .ring-panel {
          max-height: calc(100dvh - max(64px, env(safe-area-inset-top)) - 16px);
        }
        .dock-ring-layer.full .ring-panel { width: min(440px, 100%); }
        .ring-top {
          display: flex; align-items: center; gap: 12px; padding: 12px;
          border-bottom: 1px solid var(--divider-color);
        }
        .ring-avatar {
          width: 44px; height: 44px; border-radius: 50%; flex-shrink: 0;
          display: inline-flex; align-items: center; justify-content: center;
          background: var(--ca-primary-fill); color: var(--ca-on-accent); font-weight: 500;
        }
        .ring-avatar.photo { overflow: hidden; }
        .ring-avatar.photo img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; display: block; }
        .ring-text { flex: 1; min-width: 0; }
        .ring-name { font-size: 1.1rem; font-weight: 500; }
        .ring-sub { font-size: var(--ca-fs-sm); color: var(--secondary-text-color); margin-top: 2px; }
        .ring-min {
          width: 44px; height: 44px; border: none; border-radius: var(--ca-r-sm); flex-shrink: 0;
          background: transparent; color: var(--secondary-text-color); cursor: pointer;
          display: inline-flex; align-items: center; justify-content: center; --mdc-icon-size: 20px;
        }
        .ring-min:hover, .ring-reply:hover, .ca-ring-notify:hover { background: var(--ca-surface-1); }
        .ring-act { flex: 1 1 124px; }
        .ring-round { display: inline-flex; }
        .ring-replies { display: grid; gap: 6px; padding: 0 12px 12px; }
        .ring-panel .ca-ring-notify { width: calc(100% - 24px); color: var(--ca-primary-text); }
        .ring-audio-hint { color: var(--secondary-text-color); font-size: 0.8rem; margin: 0 14px 12px; }
        .ca-dialog.ca-reachability-dialog .ca-dialog-actions button { min-height: 48px; }
        .dock-expanded-backdrop {
          pointer-events: auto;
          position: fixed;
          inset: 0;
          z-index: 10001;
          background: rgba(2, 6, 23, 0.72);
          backdrop-filter: blur(6px);
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 12px;
          box-sizing: border-box;
        }
        .dock-expanded-panel {
          width: min(760px, 100%);
          max-height: 92vh;
          display: flex;
          flex-direction: column;
          border-radius: 18px;
          overflow: hidden;
          background: var(--card-background-color, #111827);
          box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55);
        }
        .dock-expanded-bar {
          display: flex; align-items: center; justify-content: space-between;
          gap: 8px; padding: 8px 12px;
          background: rgba(15, 23, 42, 0.9); color: #f8fafc;
          font-size: 0.85rem; font-weight: 600;
        }
        .dock-expanded-bar-btns { display: flex; gap: 6px; }
        .dock-bar-chip {
          border: 1px solid rgba(255, 255, 255, 0.2);
          background: rgba(255, 255, 255, 0.1); color: #fff;
          border-radius: 999px; padding: 5px 10px; font-size: 0.75rem;
          cursor: pointer; display: inline-flex; align-items: center; gap: 4px;
          --mdc-icon-size: 16px;
        }
        .dock-expanded-body { overflow: auto; flex: 1; }
      </style>
      <div id="dockEngineSlot"></div>
      <div id="dockAudioSlot"><audio id="caPersistentPhoneAudio" autoplay playsinline></audio><div id="dockCallAudioPool"></div></div>
      <div id="dockMessage" aria-live="polite">
        <button type="button" aria-describedby="dockMessagePreview" hidden>
          <strong></strong><span id="dockMessagePreview"></span>
        </button>
      </div>
      <div id="dockDoorbell" class="dock-doorbell-layer" hidden role="alertdialog" aria-modal="true" aria-label="${caT('Türklingel')}"></div>
      <div class="dock-ring-layer" id="dockRing" hidden role="alertdialog" aria-label="${caT('Eingehender Anruf')}"></div>
      <div class="dock-pip corner-${this._corner}" id="dockPip" hidden role="region" aria-label="${caT('Aktives Gespräch')}"></div>
      <div class="dock-expanded-backdrop" id="dockExpanded" hidden role="dialog" aria-modal="true" aria-label="${caT('Gesprächsfenster')}">
        <div class="dock-expanded-panel">
          <div class="dock-expanded-bar">
            <span id="dockExpandedTitle">${caT('ChatAssistant · Aktives Gespräch')}</span>
            <div class="dock-expanded-bar-btns">
              <button type="button" class="dock-bar-chip" id="btnDockToOrigin"><ha-icon icon="mdi:home-outline"></ha-icon> ${caT('Zur Karte')}</button>
              <button type="button" class="dock-bar-chip" id="btnDockMinimize"><ha-icon icon="mdi:window-minimize"></ha-icon> ${caT('Minimieren')}</button>
            </div>
          </div>
          <div class="dock-expanded-body" id="dockExpandedSlot"></div>
        </div>
      </div>
    `;
    caUiStyle(this.shadowRoot);
    const eng = document.createElement('chatassistant-card');
    eng.dataset.caEngine = '1';
    this.engineCard = eng;
    this.shadowRoot.getElementById('dockEngineSlot').appendChild(eng);

    this.shadowRoot.getElementById('btnDockMinimize').onclick = () => this.setMode('pip');
    this.shadowRoot.getElementById('btnDockToOrigin').onclick = () => this._rt && this._rt.navigateToOrigin();
    this.shadowRoot.getElementById('dockExpanded').addEventListener('click', (ev) => {
      if (ev.target.id === 'dockExpanded') this.setMode('pip');
    });
    if (typeof window !== 'undefined') {
      window.addEventListener('keydown', (ev) => {
        if (ev.key !== 'Escape' || !this._ringKey) return;
        const ring = this.shadowRoot.getElementById('dockRing');
        if (!ring || ring.hidden) return;
        this._ringMinKey = this._ringKey;
        this.sync();
      });
    }
  }

  attachPhoneAudio(stream) {
    const audio = this.shadowRoot.getElementById('caPersistentPhoneAudio');
    if (!audio) return;
    if (stream && audio.srcObject !== stream) audio.srcObject = stream;
    const phoneCall = this._rt && this._rt.state && this._rt.state._phone && this._rt.state._phone.call;
    audio.muted = Boolean((phoneCall && phoneCall.held) || this._speakerMuted);
    const pref = caDevicePref('audiooutput');
    if (pref && pref.id && typeof audio.setSinkId === 'function') audio.setSinkId(pref.id).catch(() => {});
    if (audio.srcObject) audio.play().catch(() => {});
  }

  showMessage(sender, text, open) {
    this.clearMessage();
    const button = this.shadowRoot.querySelector('#dockMessage button');
    const preview = String(text || '').trimStart().split(/\r\n?|\n|\u2028|\u2029/, 1)[0].trim();
    button.querySelector('strong').textContent = sender;
    button.querySelector('span').textContent = preview.slice(0, 120) || caT('Neue Mediennachricht');
    button.setAttribute('aria-label', caT('Chat mit {0} öffnen', sender));
    button.hidden = false;
    button.onclick = () => {
      this.clearMessage();
      open();
    };
    button.onkeydown = (ev) => { if (ev.key === 'Escape') this.clearMessage(); };
    this._messageTimer = setTimeout(() => {
      if (this.shadowRoot.activeElement === button || button.matches(':hover')) {
        button.onblur = button.onmouseleave = () => this.clearMessage();
      } else {
        this.clearMessage();
      }
    }, 8000);
  }

  clearMessage() {
    const button = this.shadowRoot.querySelector('#dockMessage button');
    if (button.hidden) return;
    clearTimeout(this._messageTimer);
    button.hidden = true;
    button.onclick = button.onblur = button.onmouseleave = button.onkeydown = null;
    button.removeAttribute('aria-label');
    button.querySelector('strong').textContent = '';
    button.querySelector('span').textContent = '';
  }

  showDoorbell(event) {
    if (!event || !event.event_id) return;
    if (event.ongoing_visit && event.ongoing_visit === this._doorbell?.event_id) return;
    if (!this._doorbellEvents) this._doorbellEvents = new Map();
    const profileId = event.profile_id || event.event_id;
    const previous = this._doorbellEvents.get(profileId);
    if (previous && previous.event_id === event.event_id) return;
    this._doorbellEvents.set(profileId, { ...event });
    this._rt?.broadcastUi?.('_refreshTabBar');
    if (this._doorbell && this._doorbell.profile_id !== profileId
        && !this._doorbell.profile_id && this._doorbellEvents.size > 1) {
      this._renderDoorbellTabs();
      return;
    }
    this._activateDoorbell(profileId);
  }

  _activateDoorbell(profileId) {
    const event = this._doorbellEvents && this._doorbellEvents.get(profileId);
    if (!event) return;
    this._stopDoorbellPlayer();
    this._doorbell = { ...event };
    this._doorbellUnlocking = false;
    this._renderDoorbell();
    this._syncDoorbellLayout();
    this._doorbellVideoSession = new CaCameraPlayer(this.shadowRoot, event, () => {
      this._rt?.refreshGlobalHass();
      return this._rt?.state._hass;
    });
    this._doorbellVideoSession.bindSound(this._rt?.state._stationId, false);
    this._doorbellVideoSession.start();
    if (event.adapter === 'eufy' && !event.test) {
      void this._ringTalkback(this.shadowRoot.querySelector('#ringTalkback'), event.profile_id);
    }
    const timeout = Math.max(10, Number(event.timeout_seconds) || 45);
    this._doorbellTimer = setTimeout(() => this.closeDoorbell(), timeout * 1000);
    performance.mark?.(`chatassistant-doorbell-overlay-${event.event_id}`);
    if (this._rt) this._rt.state._doorbell = this._doorbell;
  }

  _bindTalkback(view, talk, quick) {
    const camera = view.camera;
    const start = index => {
      if (view.live) return view.live.dispose();
      const label = talk?.querySelector('span');
      const buttons = quick?.querySelectorAll('button') || [];
      const speaking = active => {
        if (!view.player) return;
        view.player.speaking = active;
        view.player._syncSound();
      };
      const reset = () => {
        speaking(false);
        view.live = null;
        if (talk) talk.setAttribute('aria-pressed', 'false');
        if (label) label.textContent = caT('Sprechen');
        buttons.forEach(btn => { btn.disabled = false; });
      };
      buttons.forEach(btn => { btn.disabled = true; });
      if (label) label.textContent = caT('Abbrechen');
      view.live = {
        profile_id: camera.id, talkback: camera.talkback, index,
        onAir: () => {
          speaking(true);
          talk.setAttribute('aria-pressed', 'true');
          label.textContent = caT('Stoppen');
        },
        onEnd: reset,
      };
      void this._watchVisit(null, view.live);
    };
    if (talk) talk.onclick = () => start();
    if (!quick) return;
    camera.quick?.forEach((text, index) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ca-quick-tile';
      btn.textContent = text;
      btn.onclick = () => start(index);
      quick.append(btn);
    });
  }

  async _ringTalkback(host, profileId) {
    if (!this._rt.state._hass?.user?.is_admin) return;
    if (!this._rt.cameras?.some(camera => camera.id === profileId)) {
      await this._rt.refreshCameras();
    }
    const camera = this._rt.cameras?.find(item => item.id === profileId);
    if (!host.isConnected || !camera?.talkback) return;
    const view = { camera, player: this._doorbellVideoSession };
    this._ringAudio = view;
    view.player._eufy = !!camera.listen;
    view.player._syncSound();
    const talk = host.querySelector('#cameraTalk');
    if (talk) talk.hidden = !camera.can_talk;
    this._bindTalkback(view, talk, host.querySelector('#cameraQuick'));
  }

  async _watchVisit(host, live = null) {
    const { _hass: hass, _stationId: station_id } = this._rt.state;
    const event_id = live ? live.event_id || '' : this._doorbell.event_id;
    if (!hass?.user?.is_admin) return live?.onEnd?.();
    const request = { type: 'chatassistant/door_visit', station_id, event_id };
    const send = (action, data = {}) => hass.callWS({ ...request, action, ...data });
    let disposed = false, unsubscribe, context, microphone, capture, source, phase;
    let player, nextAudio = 0, starting = false, transmitting = false;
    const silence = () => {
      if (player) {
        player.onended = null;
        player.stop();
        player = null;
      }
      capture?.disconnect();
      capture = null;
      source?.disconnect();
      source = null;
      if (microphone) microphone.getAudioTracks()[0].enabled = false;
    };
    const release = () => {
      silence();
      microphone?.getTracks().forEach(track => track.stop());
      microphone = null;
      context?.close().catch(() => {});
      context = null;
    };
    const dispose = () => {
      if (disposed) return;
      disposed = true;
      hass.connection.removeEventListener?.('disconnected', dispose);
      window.removeEventListener('pagehide', dispose);
      release();
      unsubscribe?.().catch(() => {});
      if (live) {
        clearTimeout(live.timer);
        live.onEnd?.();
      } else host.replaceChildren();
    };
    if (live) {
      live.dispose = dispose;
      live.timer = setTimeout(() => fail(), live.index == null ? 12000 : 45000);
    } else this._disposeVisit = dispose;
    hass.connection.addEventListener?.('disconnected', dispose);
    window.addEventListener('pagehide', dispose);
    const fail = () => {
      if (disposed) return;
      dispose();
      caToast(this.shadowRoot, caT('Türassistent nicht verfügbar'), 'error');
    };
    const openMicrophone = async expectedPhase => {
      const stream = await caCapture({
        audio: { echoCancellation: true, channelCount: 1 },
      });
      if (disposed || phase !== expectedPhase) {
        stream.getTracks().forEach(track => track.stop());
        release();
        return false;
      }
      microphone = stream;
      microphone.getAudioTracks()[0].addEventListener('ended', fail, { once: true });
      microphone.getAudioTracks()[0].enabled = false;
      return true;
    };
    const start = async (talk = false) => {
      // A manual tap can unlock audio if autoplay suspended the timer start.
      if (starting) {
        if (context?.state === 'suspended') await context.resume();
        return;
      }
      starting = true;
      try {
        context = new AudioContext({ sampleRate: 16000 });
        await Promise.all([context.resume(), talk ? send('talk') : undefined]);
        if (disposed) return;
        if (!await openMicrophone(talk ? 'intercom' : 'ready')) return;
        if (!talk) await send('start');
        else if (transmitting) listen(true);
      } catch { fail(); }
    };
    const listen = (relay = false) => {
      const samples = new Int16Array(relay ? 2048 : 16000 * 6);
      let offset = 0;
      microphone.getAudioTracks()[0].enabled = true;
      source = context.createMediaStreamSource(microphone);
      capture = context.createScriptProcessor(2048, 1, 1);
      source.connect(capture);
      capture.connect(context.destination);
      capture.onaudioprocess = event => {
        if (event.target !== capture || disposed) return;
        for (const sample of event.inputBuffer.getChannelData(0)) {
          samples[offset++] = Math.max(-32768, Math.min(32767, sample * 32768));
          if (offset === samples.length) {
            if (relay) {
              offset = 0;
              send('relay', { pcm: caBytesToBase64(new Uint8Array(samples.buffer)) })
                .catch(() => { if (transmitting) fail(); });
              break;
            }
            capture.disconnect();
            capture = null;
            source.disconnect();
            source = null;
            microphone.getAudioTracks()[0].enabled = false;
            send('audio', { pcm: caBytesToBase64(new Uint8Array(samples.buffer)) })
              .catch(() => { if (phase === 'listen') fail(); });
            break;
          }
        }
      };
    };
    const update = async state => {
      if (disposed) return;
      try {
        if (live && !state.pcm) {
          request.event_id = state.event_id;
          phase = state.phase;
          if (phase === 'connecting') return;
          if (phase === 'failed') return fail();
          if (phase !== 'intercom') return dispose();
          clearTimeout(live.timer);
          if (live.profile_id && state.speaking && !transmitting) {
            transmitting = true;
            if (!await openMicrophone('intercom')) return;
            listen(true);
            live.onAir();
          }
          return;
        }
        if (state.automatic) {
          if (phase === 'ready') await start();
          return;
        }
        if (state.pcm) {
          if (phase !== 'intercom' || transmitting || !context) return;
          const bytes = Uint8Array.from(atob(state.pcm), c => c.charCodeAt(0));
          const samples = new Int16Array(bytes.buffer);
          const buffer = context.createBuffer(1, samples.length, 16000);
          const channel = buffer.getChannelData(0);
          samples.forEach((value, i) => { channel[i] = value / 32768; });
          if (nextAudio > context.currentTime + 0.5) return;
          const chunk = context.createBufferSource();
          chunk.buffer = buffer;
          chunk.connect(context.destination);
          nextAudio = Math.max(nextAudio, context.currentTime);
          chunk.start(nextAudio);
          nextAudio += buffer.duration;
          return;
        }
        const previous = phase;
        phase = state.phase;
        if (['ended', 'accepted', 'failed'].includes(phase)) {
          if (phase === 'failed') fail();
          else dispose();
          if (phase === 'ended') this.closeDoorbell();
          else this._doorbellTimer = setTimeout(() => this.closeDoorbell(), 45000);
          return;
        }
        if (phase !== 'ready') {
          clearTimeout(this._doorbellTimer);
          if (!state.owner && !state.peer) release();
        }
        host.replaceChildren();
        const log = document.createElement('div');
        log.setAttribute('role', 'log');
        if (state.choices?.length) {
          const names = caVisitNames();
          const title = document.createElement('strong');
          title.textContent = caT('Besuchsart') + ' · ' + names[state.kind];
          host.append(title);
        }
        log.textContent = state.lines.join('\n');
        host.append(log);
        log.scrollTop = log.scrollHeight;
        const button = (label, action, container = host) => {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.textContent = label;
          btn.onclick = () => {
            btn.disabled = true;
            action().catch(fail);
          };
          container.append(btn);
        };
        if (phase === 'intercom') {
          if (previous !== phase || transmitting !== state.speaking) {
            silence();
            transmitting = state.speaking;
            if (transmitting && microphone) listen(true);
          }
          if (state.peer) button(transmitting ? caT('Zuhören') : caT('Sprechen'), () => send('switch'));
          button(caT('Stoppen'), () => send('stop'));
          return;
        }
        if (phase === 'ready') button(caT('KI übernimmt'), start);
        if (state.route_failed) host.append(document.createTextNode(caT('Benachrichtigung fehlgeschlagen')));
        if (state.choices?.length && ['listen', 'play'].includes(phase) && state.lines.length > 1) {
          const names = caVisitNames();
          const choices = document.createElement('div');
          choices.setAttribute('role', 'group');
          choices.setAttribute('aria-label', caT('Besuchsart ändern'));
          for (const kind of state.choices) {
            if (kind === state.kind) continue;
            button(names[kind], () => send('select', { kind }).catch(() => {
              if (!disposed) caToast(this.shadowRoot, caT('Besuchsart konnte nicht geändert werden.'), 'error');
            }), choices);
          }
          host.append(choices);
        }
        if (state.chat_failed) host.append(document.createTextNode(caT('Telegram nicht verfügbar')));
        if (phase !== 'ready') {
          state.quick.forEach((text, index) => button(text, () => send('quick', { index })));
        }
        button(caT('Annehmen'), () => state.can_talk ? start(true) : send('accept'));
        button(caT('Stoppen'), () => send('stop'));
        if (!state.owner) return;
        if (phase !== 'listen' && capture) {
          microphone.getAudioTracks()[0].enabled = false;
          capture.disconnect();
          source.disconnect();
          capture = source = null;
        }
        if (state.audio) {
          const bytes = Uint8Array.from(atob(state.audio), c => c.charCodeAt(0));
          const buffer = await context.decodeAudioData(bytes.buffer);
          if (disposed || phase !== 'play') return;
          player = context.createBufferSource();
          player.buffer = buffer;
          player.connect(context.destination);
          player.onended = () => { player = null; if (!disposed) send('played').catch(() => { if (phase === 'play') fail(); }); };
          player.start();
        } else if (phase === 'listen' && previous !== phase) listen();
      } catch { fail(); }
    };
    try {
      if (live && live.index == null) {
        context = new AudioContext({ sampleRate: 16000 });
        await context.resume();
        if (disposed) return;
      }
      const subscription = live?.talkback
        ? {
            type: 'chatassistant/camera_prepare', station_id, profile_id: live.profile_id,
            talkback: live.index == null ? 'live' : 'quick', index: live.index,
          }
        : { ...request, ...(live?.profile_id
            ? { action: 'live', profile_id: live.profile_id } : { action: 'watch' }) };
      unsubscribe = await hass.connection.subscribeMessage(update, subscription);
      if (disposed) await unsubscribe();
    } catch {
      if (live) fail();
      else dispose();
    }
  }

  _renderDoorbell() {
    const layer = this.shadowRoot.getElementById('dockDoorbell');
    if (!layer || !this._doorbell) return;
    layer.innerHTML = `
      <div class="doorbell-panel">
        ${caDoorbellHeadHtml('mdi:doorbell-video', this._doorbell.title || this._doorbellName(), caT('Es klingelt'))}
        <div class="doorbell-tabs" id="doorbellTabs"></div>
        <div class="doorbell-media" data-phase="poster">
          <img class="doorbell-poster" alt="${caT('Türklingel Kamera')}">
          <div class="doorbell-player"></div>
          ${caCameraStatusHtml()}
        </div>
        <div id="doorVisit"></div>
        ${caCameraActionsHtml({
          doorbell: true, popup: true, talk: caCameraTalkHtml(false),
          quick: true, unlock: this._doorbell.unlock_script
            || (this._doorbell.unlock_lock && !this._doorbell.test),
        })}
        <div class="doorbell-actions">
          <button type="button" class="doorbell-btn close" id="doorbellClose">
            <ha-icon icon="mdi:close"></ha-icon> ${caT('Schließen')}
          </button>
        </div>
      </div>`;
    layer.hidden = false;
    if (this._doorbell.door_assistant && !this._doorbell.test) {
      void this._watchVisit(layer.querySelector('#doorVisit'));
    }
    layer.querySelector('#doorbellClose').onclick = () => this.closeDoorbell();
    layer.querySelector('#doorbellOpen').onclick = () => this._unlockDoorbell();
    this._renderDoorbellTabs();
  }

  _renderDoorbellTabs() {
    const host = this.shadowRoot.getElementById('doorbellTabs');
    if (!host || !this._doorbellEvents) return;
    host.replaceChildren();
    if (this._doorbellEvents.size < 2) {
      host.hidden = true;
      return;
    }
    host.hidden = false;
    for (const [profileId, item] of this._doorbellEvents) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `doorbell-tab ${this._doorbell?.profile_id === profileId ? 'active' : ''}`;
      btn.textContent = item.title || item.camera_entity || caT('Türklingel');
      btn.onclick = () => this._activateDoorbell(profileId);
      host.appendChild(btn);
    }
  }

  _syncDoorbellLayout() {
    const layer = this.shadowRoot.getElementById('dockDoorbell');
    if (!layer || !this._doorbell) return;
    layer.classList.toggle('compact', Boolean(this._rt && this._rt.hasActiveSession()));
    layer.setAttribute('aria-modal', this._rt && this._rt.hasActiveSession() ? 'false' : 'true');
  }

  _doorbellName() {
    const hass = this._rt && this._rt.state && this._rt.state._hass;
    const entities = this._doorbell ? [this._doorbell.camera_entity, this._doorbell.image_entity] : [];
    for (const entity of entities) {
      const state = hass && hass.states && hass.states[entity];
      const name = state && state.attributes && state.attributes.friendly_name;
      if (name) return name;
    }
    return caT('Türklingel');
  }

  async _unlockDoorbell() {
    if (!this._doorbell || this._doorbellUnlocking) return;
    const event = this._doorbell;
    const confirmed = await caConfirmDoorUnlock(this.shadowRoot, event.unlock_lock);
    // Bestätigt ist bestätigt: auch wenn das Pop-up inzwischen zu ist, öffnet die Tür.
    if (!confirmed || this._doorbellUnlocking) return;
    const hass = this._rt && this._rt.state && this._rt.state._hass;
    if (!hass || !(event.unlock_script || event.unlock_lock)) {
      caToast(this.shadowRoot, caT('Türöffner-Skript ist nicht konfiguriert.'), 'error');
      return;
    }
    this._doorbellUnlocking = true;
    const btn = this.shadowRoot.getElementById('doorbellOpen');
    if (btn) btn.disabled = true;
    try {
      if (event.unlock_lock) {
        // The server checks the permission for the lock and knows how to open it.
        await hass.callWS({
          type: 'chatassistant/camera_unlock', station_id: this._rt.state._stationId, profile_id: event.profile_id,
        });
      } else {
        await hass.callService('script', 'turn_on', { entity_id: event.unlock_script });
      }
      caToast(this.shadowRoot, event.unlock_lock ? caT('Schloss geöffnet.') : caT('Türsummer ausgelöst.'), 'success');
      performance.mark?.(`chatassistant-doorbell-unlock-${event.event_id}`);
      setTimeout(() => {
        this._doorbellUnlocking = false;
        if (this._doorbell === event) this.closeDoorbell();
      }, 3500);
    } catch (err) {
      this._doorbellUnlocking = false;
      if (btn) btn.disabled = false;
      if (err?.code === 'not_ringing') caToast(this.shadowRoot, caT('Öffnen geht nur kurz nach dem Klingeln.'), 'info', 6500);
      else caToast(this.shadowRoot, caT('Türöffner hat nicht reagiert: {0}', err.message || err), 'error', 6500);
    }
  }

  closeDoorbell(clearState = true, closeAll = false) {
    const profileId = this._doorbell && (this._doorbell.profile_id || this._doorbell.event_id);
    if (profileId && this._doorbellEvents) this._doorbellEvents.delete(profileId);
    if (closeAll && this._doorbellEvents) this._doorbellEvents.clear();
    this._rt?.broadcastUi?.('_refreshTabBar');
    this._stopDoorbellPlayer();
    this._doorbell = null;
    const next = this._doorbellEvents && [...this._doorbellEvents.keys()][0];
    if (next) {
      this._activateDoorbell(next);
      return;
    }
    const layer = this.shadowRoot && this.shadowRoot.getElementById('dockDoorbell');
    if (layer) {
      layer.hidden = true;
      layer.replaceChildren();
    }
    if (clearState && this._rt) this._rt.state._doorbell = null;
  }

  _stopDoorbellPlayer() {
    this._ringAudio?.live?.dispose();
    this._ringAudio = null;
    this._disposeVisit?.();
    this._disposeVisit = null;
    clearTimeout(this._doorbellTimer);
    this._doorbellTimer = null;
    this._doorbellVideoSession?.stop();
    this._doorbellVideoSession = null;
  }

  setMode(mode) {
    if (mode !== 'expanded') this._rt.externalChatOpen = false;
    this.mode = mode;
    this.sync();
  }

  _firstRemoteVideoStream() {
    const st = this._rt && this._rt.state;
    if (!st) return null;
    if (!st._isConference) return st._remoteStream || null;
    for (const { stream } of st._remoteStreams.values()) {
      if (st._webrtc?.isRemoteScreen(stream)) return stream;
    }
    for (const info of st._remoteStreams.values()) {
      if (info && info.stream) return info.stream;
    }
    return null;
  }

  _wireDrag(pip) {
    const head = pip.querySelector('.dock-head');
    if (!head) return;
    head.onpointerdown = (ev) => {
      if (ev.target.closest('button')) return;
      this._dragging = true;
      const rect = pip.getBoundingClientRect();
      this._dragStart = { x: ev.clientX - rect.left, y: ev.clientY - rect.top };
      head.setPointerCapture(ev.pointerId);
    };
    head.onpointermove = (ev) => {
      if (!this._dragging || !this._dragStart) return;
      const x = Math.max(8, Math.min(window.innerWidth - pip.offsetWidth - 8, ev.clientX - this._dragStart.x));
      const y = Math.max(8, Math.min(window.innerHeight - pip.offsetHeight - 8, ev.clientY - this._dragStart.y));
      pip.style.left = `${x}px`;
      pip.style.top = `${y}px`;
      pip.style.right = 'auto';
      pip.style.bottom = 'auto';
    };
    const finish = (ev) => {
      if (!this._dragging) return;
      this._dragging = false;
      try { head.releasePointerCapture(ev.pointerId); } catch (_e) {}
      const rect = pip.getBoundingClientRect();
      const midX = rect.left + rect.width / 2;
      const midY = rect.top + rect.height / 2;
      const corner = `${midY < window.innerHeight / 2 ? 't' : 'b'}${midX < window.innerWidth / 2 ? 'l' : 'r'}`;
      this._corner = corner;
      safeSetStorage('chatassistant_dock_corner', corner);
      pip.style.left = '';
      pip.style.top = '';
      pip.style.right = '';
      pip.style.bottom = '';
      pip.className = `dock-pip corner-${corner}`;
    };
    head.onpointerup = finish;
    head.onpointercancel = finish;
  }

  _bindMedia() {
    const pip = this.shadowRoot.getElementById('dockPip');
    const st = this._rt && this._rt.state;
    if (!pip || pip.hidden || !st) return;
    const remoteEl = pip.querySelector('#dockRemoteVideo');
    const localEl = pip.querySelector('#dockLocalVideo');
    const rStream = this._firstRemoteVideoStream();
    if (remoteEl && rStream) {
      if (remoteEl.srcObject !== rStream) remoteEl.srcObject = rStream;
      remoteEl.muted = this._speakerMuted;
      remoteEl.play().catch(() => {});
    }
    const remoteInfo = st._isConference && [...st._remoteStreams.values()].find(({ stream }) => stream === rStream);
    caSyncRemoteScreen(remoteEl, st._webrtc, remoteInfo?.peerName || st._call?.peerName);
    if (localEl && st._webrtc?.previewStream) {
      if (localEl.srcObject !== st._webrtc.previewStream) localEl.srcObject = st._webrtc.previewStream;
      localEl.classList.toggle('ca-shared-screen', Boolean(st._webrtc.screenStream));
      localEl.play().catch(() => {});
    }
    // The video element already plays the first remote stream: no extra audio for it
    this._syncCallAudio(rStream, Boolean(remoteEl && rStream));
  }

  _syncCallAudio(primaryVideoStream = null, hasVideo = false) {
    const pool = this.shadowRoot.getElementById('dockCallAudioPool');
    const st = this._rt && this._rt.state;
    if (!pool) return;
    if (this.mode !== 'pip' || !st || !st._call) {
      for (const el of pool.querySelectorAll('audio')) {
        el.pause();
        el.srcObject = null;
      }
      pool.innerHTML = '';
      return;
    }
    const streams = [];
    if (st._isConference) {
      for (const [peerId, info] of st._remoteStreams.entries()) {
        if (!info || !info.stream) continue;
        if (hasVideo && info.stream === primaryVideoStream) continue;
        streams.push({ key: peerId, stream: info.stream });
      }
    } else if (st._remoteStream && (!hasVideo || st._remoteStream !== primaryVideoStream)) {
      streams.push({ key: st._call.peerId || 'peer', stream: st._remoteStream });
    }
    if (!streams.length) {
      for (const el of pool.querySelectorAll('audio')) {
        el.pause();
        el.srcObject = null;
      }
      pool.innerHTML = '';
      return;
    }
    const pref = caDevicePref('audiooutput');
    const keep = new Set(streams.map((s) => s.key));
    for (const el of [...pool.querySelectorAll('audio')]) {
      if (!keep.has(el.dataset.peerKey)) {
        el.pause();
        el.srcObject = null;
        el.remove();
      }
    }
    for (const { key, stream } of streams) {
      let el = [...pool.querySelectorAll('audio')].find((a) => a.dataset.peerKey === key);
      if (!el) {
        el = document.createElement('audio');
        el.dataset.peerKey = key;
        el.autoplay = true;
        el.playsInline = true;
        pool.appendChild(el);
      }
      if (el.srcObject !== stream) el.srcObject = stream;
      const peerMuted = st._peerLocalMuted && st._peerLocalMuted.get(key);
      const peerVol = st._peerVolumes && st._peerVolumes.get(key);
      el.muted = Boolean(this._speakerMuted || peerMuted);
      if (typeof peerVol === 'number') el.volume = Math.max(0, Math.min(1, peerVol));
      caSyncDisplaySound(el);
      if (pref && pref.id && typeof el.setSinkId === 'function') el.setSinkId(pref.id).catch(() => {});
      el.play().catch(() => {});
    }
  }

  updateRingAudioHint() {
    const blocked = !this._rt.uiCards().length && this._rt.state._audioSynth?.ringBlocked;
    this.shadowRoot.querySelectorAll('.ring-audio-hint').forEach((hint) => { hint.hidden = !blocked; });
  }

  showRinging(layer, { eng, call, phoneCall, isPhone, actOnRing }) {
    const full = caRingStyle() === 'full';
    // Station updates re-render this layer: remember which control had the
    // focus, so Tab → "Ablehnen" is not reset to "Video" (v2.63.4)
    if (!layer._caFocusWatch) {
      layer._caFocusWatch = true;
      layer.addEventListener('focusin', (ev) => {
        const el = ev.target && ev.target.closest && ev.target.closest('button');
        this._ringFocus = el ? { key: this._ringKey, id: el.id, reply: el.dataset.ringReply } : null;
      });
      // Focus moved somewhere else on the page: do not pull it back
      layer.addEventListener('focusout', (ev) => {
        if (ev.relatedTarget && !layer.contains(ev.relatedTarget)) this._ringFocus = null;
      });
    }
    const keepFocus = this._ringFocus && this._ringFocus.key === this._ringKey ? this._ringFocus : null;
    const name = isPhone ? (eng ? eng._phoneCallLabel(phoneCall) : caT('Festnetz')) : (call.peerName || caT('Anruf'));
    let sub;
    if (isPhone) {
      sub = phoneCall.number && phoneCall.number !== name ? caT('Festnetz · {0}', phoneCall.number) : caT('Festnetz');
    } else if (call.is_room) {
      sub = call.mode === 'video' ? caT('Video-Anruf über den Raum') : caT('Anruf über den Raum');
    } else {
      sub = call.mode === 'video' ? caT('Video-Anruf') : caT('Sprachanruf');
    }
    const photo = !isPhone && caRingPhotoEnabled() ? caLocalImagePath(call.picture) : '';
    const initials = `<span class="ring-avatar" style="background:${caMsgAvatarColor(name)}">${caEscape(caMsgInitials(name))}</span>`;
    const avatar = isPhone
      ? `<span class="ring-avatar"><ha-icon icon="mdi:phone-classic"></ha-icon></span>`
      : (photo
        ? `<span class="ring-avatar photo" style="background:${caMsgAvatarColor(name)}"><img src="${caEscape(photo)}" alt="" data-initials="${caEscape(caMsgInitials(name))}"></span>`
        : initials);
    const act = (id, cls, icon, label) => `<button type="button" class="ring-act ${cls}" id="${id}" aria-label="${caEscape(label)}"><span class="ring-round"><ha-icon icon="${icon}"></ha-icon></span>${caEscape(label)}</button>`;
    const replies = !isPhone && call.is_doorbell ? ConsentDialog.visitorReplies() : [];
    layer.className = `dock-ring-layer${full ? ' full' : ''}`;
    layer.setAttribute('aria-modal', full ? 'true' : 'false');
    layer.innerHTML = `
      <div class="ring-panel">
        <div class="ring-top">
          ${avatar}
          <div class="ring-text">
            <div class="ring-name">${caEscape(name)}</div>
            <div class="ring-sub">${caEscape(sub)} · ${caT('klingelt …')}</div>
          </div>
          <button type="button" class="ring-min" id="ringMin" title="${caT('Verkleinern (Esc)')}" aria-label="${caT('Verkleinern')}"><ha-icon icon="mdi:window-minimize"></ha-icon></button>
        </div>
        <div class="ring-actions">
          ${!isPhone && call.mode === 'video' ? act('ringVideo', 'accept', 'mdi:video', caT('Video')) : ''}
          ${act('ringAudio', 'accept', 'mdi:phone', caT('Annehmen'))}
          ${act('ringReject', 'hangup', 'mdi:phone-hangup', caT('Ablehnen'))}
        </div>
        ${replies.length ? `<div class="ring-replies">${replies.map((r, i) => `<button type="button" class="ring-reply" data-ring-reply="${i}">${caEscape(r.label)}</button>`).join('')}</div>` : ''}
        ${caRingNotificationButton(this._rt)}
        <p class="ring-audio-hint" role="status" hidden>${caT('🔇 Tippen für Klingelton')}</p>
      </div>`;
    layer.hidden = false;
    caWireRingNotification(layer, this._rt);
    this.updateRingAudioHint();
    const img = layer.querySelector('.ring-avatar.photo img');
    // Broken or deleted picture: fall back to the initials
    if (img) img.onerror = () => { const box = img.parentElement; box.classList.remove('photo'); box.textContent = img.dataset.initials || '?'; };
    const on = (id, fn) => { const el = layer.querySelector(`#${id}`); if (el) el.onclick = fn; };
    on('ringMin', () => { this._ringMinKey = this._ringKey; this.sync(); });
    on('ringVideo', () => actOnRing('video'));
    on('ringAudio', () => actOnRing('audio'));
    on('ringReject', () => actOnRing('reject'));
    layer.querySelectorAll('[data-ring-reply]').forEach((btn) => {
      btn.onclick = () => actOnRing('reply', replies[Number(btn.dataset.ringReply)].text);
    });
    // Full screen takes the focus; the small card must not steal it from
    // whatever the user is typing on the page
    if (keepFocus) {
      const again = keepFocus.id
        ? layer.querySelector(`#${keepFocus.id}`)
        : layer.querySelector(`[data-ring-reply="${keepFocus.reply}"]`);
      if (again) again.focus();
    } else if (full && this._ringFocusSet !== this._ringKey) {
      // Starting focus only once per call
      this._ringFocusSet = this._ringKey;
      const first = layer.querySelector('.ring-act.accept');
      if (first) first.focus();
    }
  }

  sync() {
    if (this._syncing) return;
    this._syncing = true;
    try {
      this._sync();
    } finally {
      this._syncing = false;
    }
  }

  _sync() {
    const rt = this._rt;
    if (!rt) return;
    this._syncDoorbellLayout();
    const pip = this.shadowRoot.getElementById('dockPip');
    const exp = this.shadowRoot.getElementById('dockExpanded');
    const slot = this.shadowRoot.getElementById('dockExpandedSlot');
    const mirror = rt.tabs?.mirror;
    const mirroredCall = mirror?.kind === 'call' || mirror?.kind === 'phone';
    const hasSession = rt.hasActiveSession() || mirroredCall || rt.externalChatOpen;
    const visibleCards = rt.visibleCallCards().filter((c) => !c._isDockExpanded);
    const ringLayer = this.shadowRoot.getElementById('dockRing');
    if (ringLayer && !ringLayer.hidden) {
      ringLayer.hidden = true;
      ringLayer.innerHTML = '';
    }

    if (!hasSession) {
      this.mode = 'hidden';
      if (this.expandedCard) {
        this.expandedCard.remove();
        this.expandedCard = null;
      }
      pip.hidden = true;
      pip.innerHTML = '';
      exp.hidden = true;
      this._syncCallAudio();
      clearInterval(this._timer);
      this._timer = null;
      return;
    }

    if (visibleCards.length > 0 && !mirroredCall) {
      // A visible dashboard card is already hosting the call stage
      if (this.mode === 'expanded' && this.expandedCard) {
        this.expandedCard.remove();
        this.expandedCard = null;
      }
      this.mode = 'hidden';
      pip.hidden = true;
      exp.hidden = true;
      this._syncCallAudio();
      clearInterval(this._timer);
      this._timer = null;
      return;
    }

    if (this.mode === 'hidden') this.mode = 'pip';

    if (this.mode === 'expanded') {
      pip.hidden = true;
      exp.hidden = false;
      this._syncCallAudio();
      const title = rt.externalChatOpen || rt.state._directChat
        ? caT('Chat') : caT('ChatAssistant · Aktives Gespräch');
      this.shadowRoot.getElementById('dockExpandedTitle').textContent = title;
      exp.setAttribute('aria-label', rt.externalChatOpen || rt.state._directChat ? title : caT('Gesprächsfenster'));
      if (!this.expandedCard) {
        const card = document.createElement('chatassistant-card');
        card.dataset.caDockExpanded = '1';
        card._isDockExpanded = true;
        const cfg = { ...(rt.state._originConfig || { title: 'ChatAssistant', layout: 'detail' }), layout: 'detail', _dockExpanded: true };
        card.setConfig(cfg);
        if (rt.state._hass) card.hass = rt.state._hass;
        slot.innerHTML = '';
        slot.appendChild(card);
        this.expandedCard = card;
      } else {
        this.expandedCard._updateView();
      }
      const btnOrigin = this.shadowRoot.getElementById('btnDockToOrigin');
      if (btnOrigin) btnOrigin.hidden = !rt.state._originPath;
      return;
    }

    // Floating PiP mode
    exp.hidden = true;
    if (this.expandedCard) {
      this.expandedCard.remove();
      this.expandedCard = null;
    }
    pip.hidden = false;

    const st = rt.state;
    const eng = rt.engine;
    const call = mirror?.kind === 'call' ? mirror.call : st._call;
    const phoneCall = mirror?.kind === 'phone' ? mirror.call : st._phone?.call;
    const isDirectChat = !call && !phoneCall && Boolean(st._directChat);
    const isPhone = !call && Boolean(phoneCall);
    const ringing = (call && call.state === 'ringing') || (phoneCall && phoneCall.state === 'ringing');
    const actOnRing = (action, reply) => {
      if (mirroredCall) {
        if (rt.tabs?.mirror === mirror) rt.tabs.act(action, reply);
      } else if (isPhone) {
        if (action === 'audio') eng?._answerPhone();
        if (action === 'reject') st._phone?.hangup();
      } else if (action === 'reply') {
        eng?._sendQuickReply(reply);
      } else if (action === 'reject') {
        void eng?._rejectCall();
      } else {
        void eng?._acceptCall(action === 'video');
      }
    };

    // G3: an incoming call shows the ring card until it is answered,
    // declined or minimised (then the usual small PiP takes over)
    // The call object itself is the key: every new ring is a new object,
    // so minimising one call never hides the next one from the same peer
    this._ringKey = ringing ? (call || phoneCall) : null;
    if (!ringing) this._ringMinKey = null;
    if (ringing && ringLayer && this._ringMinKey !== this._ringKey) {
      pip.hidden = true;
      pip.innerHTML = '';
      this.showRinging(ringLayer, { eng, call, phoneCall, isPhone, actOnRing });
      return;
    }
    const hasVideo = Boolean(call && call.state === 'connected'
      && (call.mode === 'video' || st._isConference || st._webrtc?.isRemoteScreen(st._remoteStream)));
    const muted = isPhone ? Boolean(phoneCall && phoneCall.muted) : Boolean(st._isMuted);
    const hasSpeakerMute = hasVideo || (!ringing && !isPhone && call);
    const title = call
      ? (st._isConference ? caT('Hauskonferenz ({0})', st._remoteStreams.size + 1) : (call.peerName || caT('Anruf')))
      : (isDirectChat ? `Chat · ${st._directChat.name || caT('Kontakt')}` : (eng ? eng._phoneCallLabel(phoneCall) : caT('Festnetz')));
    const timerText = isDirectChat
      ? 'E2EE'
      : (ringing
      ? caT('Klingelt …')
      : (call ? (call.state === 'calling' ? caT('Ruft …') : (eng ? eng._callClockText() : '0:00'))
        : `${phoneCall && phoneCall.held ? caT('Gehalten · ') : ''}${phoneCall && phoneCall.answered ? caDuration(Math.round((Date.now() - phoneCall.answered) / 1000)) : caT('Wählt …')}`));
    const held = Boolean(isPhone && phoneCall && phoneCall.held);
    const browserPipOk = hasVideo && typeof document !== 'undefined' && document.pictureInPictureEnabled;

    const shareHadFocus = this.shadowRoot.activeElement?.id === 'dockScreenShare';
    pip.className = `dock-pip corner-${this._corner}`;
    pip.innerHTML = `
      <div class="dock-head" title="${caT('Zum Verschieben ziehen')}">
        <span class="dock-dot ${ringing ? 'ring' : ''}"></span>
        <span class="dock-title">${caEscape(title)}</span>
        <span class="dock-clock" id="dockTimer">${caEscape(timerText)}</span>
      </div>
      ${hasVideo ? `
        <div class="dock-video-wrap">
          <video id="dockRemoteVideo" autoplay playsinline></video>
          <video id="dockLocalVideo" autoplay playsinline muted></video>
          <div class="ca-screen-share-status" role="status"></div>
        </div>` : ''}
      <div class="dock-actions">
        ${isDirectChat ? `
          <button type="button" class="dock-btn" id="dockExpand" title="${caT('Chat öffnen')}" aria-label="${caT('Chat öffnen')}"><ha-icon icon="mdi:message-lock-outline"></ha-icon></button>
          <button type="button" class="dock-btn" id="dockChatClose" title="${caT('Chat schließen')}" aria-label="${caT('Chat schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
        ` : ringing && !isPhone ? `
          ${call.mode === 'video' ? `<button type="button" class="dock-btn accept" id="dockAcceptVideo" title="${caT('Mit Video annehmen')}" aria-label="${caT('Mit Video annehmen')}"><ha-icon icon="mdi:video"></ha-icon></button>` : ''}
          <button type="button" class="dock-btn accept" id="dockAcceptAudio" title="${caT('Mit Ton annehmen')}" aria-label="${caT('Mit Ton annehmen')}"><ha-icon icon="mdi:phone"></ha-icon></button>
          <button type="button" class="dock-btn hangup" id="dockReject" title="${caT('Ablehnen')}" aria-label="${caT('Ablehnen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
        ` : ringing && isPhone ? `
          <button type="button" class="dock-btn accept" id="dockPhoneAnswer" title="${caT('Festnetz annehmen')}" aria-label="${caT('Annehmen')}"><ha-icon icon="mdi:phone"></ha-icon></button>
          <button type="button" class="dock-btn hangup" id="dockHangup" title="${caT('Ablehnen')}" aria-label="${caT('Ablehnen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
        ` : `
          <button type="button" class="dock-btn ${muted ? 'off' : ''}" id="dockMute" title="${muted ? caT('Mikrofon einschalten') : caT('Stummschalten')}" aria-label="${caT('Stummschalten')}"><ha-icon icon="mdi:${muted ? 'microphone-off' : 'microphone'}"></ha-icon></button>
          ${call?.state === 'connected' && (call.mode === 'video' || st._isConference) ? caScreenShareButton('dockScreenShare', 'dock-btn') : ''}
          ${isPhone && phoneCall.state === 'active' ? `<button type="button" class="dock-btn ${held ? 'off' : ''}" id="dockHold" title="${held ? caT('Gespräch fortsetzen') : caT('Halten')}" aria-label="${caT('Halten')}"><ha-icon icon="mdi:${held ? 'play' : 'pause'}"></ha-icon></button>` : ''}
          ${hasSpeakerMute ? `<button type="button" class="dock-btn ${this._speakerMuted ? 'off' : ''}" id="dockSpeaker" title="${this._speakerMuted ? caT('Ton einschalten') : caT('Ton stumm')}" aria-label="${caT('Ton')}"><ha-icon icon="mdi:${this._speakerMuted ? 'volume-off' : 'volume-high'}"></ha-icon></button>` : ''}
          ${browserPipOk ? `<button type="button" class="dock-btn" id="dockBrowserPip" title="${caT('Browser Picture-in-Picture')}" aria-label="${caT('Browser Picture-in-Picture')}"><ha-icon icon="mdi:picture-in-picture-bottom-right"></ha-icon></button>` : ''}
          <button type="button" class="dock-btn" id="dockExpand" title="${caT('Vergrößern')}" aria-label="${caT('Vergrößern')}"><ha-icon icon="mdi:arrow-expand"></ha-icon></button>
          ${st._originPath ? `<button type="button" class="dock-btn" id="dockOrigin" title="${caT('Zurück zur Karte')}" aria-label="${caT('Zur Karte')}"><ha-icon icon="mdi:home-outline"></ha-icon></button>` : ''}
          <button type="button" class="dock-btn hangup" id="dockHangup" title="${caT('Auflegen')}" aria-label="${caT('Auflegen')}"><ha-icon icon="mdi:phone-hangup"></ha-icon></button>
        `}
      </div>
    `;

    this._wireDrag(pip);
    this._bindMedia();
    const shareButton = pip.querySelector('#dockScreenShare');
    caSyncScreenShareButton(shareButton, st._webrtc);
    if (shareHadFocus && shareButton) shareButton.focus();

    const on = (id, fn) => { const el = pip.querySelector(`#${id}`); if (el) el.onclick = fn; };
    on('dockAcceptVideo', () => actOnRing('video'));
    on('dockAcceptAudio', () => actOnRing('audio'));
    on('dockReject', () => actOnRing('reject'));
    on('dockPhoneAnswer', () => actOnRing('audio'));
    on('dockMute', () => {
      if (isPhone && st._phone) st._phone.toggleMute();
      else if (eng) eng._toggleMute();
      this.sync();
    });
    on('dockHold', () => {
      if (eng) eng._phoneToggleHold();
      this.sync();
    });
    on('dockScreenShare', () => eng && eng._toggleScreenShare());
    on('dockSpeaker', () => {
      this._speakerMuted = !this._speakerMuted;
      this.sync();
    });
    on('dockBrowserPip', () => {
      const vid = pip.querySelector('#dockRemoteVideo');
      if (vid && vid.requestPictureInPicture) vid.requestPictureInPicture().catch(() => {});
    });
    on('dockExpand', () => this.setMode('expanded'));
    on('dockOrigin', () => rt.navigateToOrigin());
    on('dockChatClose', () => {
      if (eng) eng._closeDirectChat();
    });
    on('dockHangup', () => {
      if (ringing && isPhone) { actOnRing('reject'); return; }
      if (isPhone && st._phone) st._phone.hangup();
      else if (eng) eng._terminateCall();
    });

    if (!isDirectChat && !this._timer) {
      this._timer = setInterval(() => {
        const t = this.shadowRoot.getElementById('dockTimer');
        if (!t || !this._rt || !this._rt.hasActiveSession()) {
          clearInterval(this._timer);
          this._timer = null;
          return;
        }
        const c = this._rt.state._call;
        const p = this._rt.state._phone && this._rt.state._phone.call;
        if (c && c.state === 'connected' && this._rt.engine) {
          t.textContent = this._rt.engine._callClockText();
        } else if (p && p.answered) {
          t.textContent = caDuration(Math.round((Date.now() - p.answered) / 1000));
        }
      }, 1000);
    }
  }
}

if (!customElements.get('chatassistant-dock')) {
  customElements.define('chatassistant-dock', ChatAssistantDock);
}

