import { caPlaybackSession } from '../audio/playback-session.js';
import { caLocalImagePath } from '../audio/ringtones.js';
import { caDoorbellDelays } from '../core/doorbell-status.js';
import { caT } from '../core/i18n.js';
import { caLoadWebRtcCamera } from '../phone/client.js';

export class CaCameraPlayer {
  constructor(root, event, getHass, nativeCamera = false) {
    this.shadowRoot = root;
    this._doorbell = event;
    this._getHass = getHass;
    this._nativeCamera = nativeCamera;
    this._muted = true;
    this._doorbellDelays = caDoorbellDelays(event.timeout_seconds);
    this._videos = new Map();
    this._playbackListeners = new AbortController();
    this._diagMounts = [];
    this._diagLogged = false;
  }

  start() {
    const media = this.shadowRoot.querySelector('.doorbell-media');
    const signal = this._playbackListeners.signal;
    media?.querySelector('.doorbell-play')?.addEventListener('click', () => {
      const state = this._videos.get(this._doorbellPlayer);
      if (state) this._resumeVideo(this._doorbellPlayer, state);
    }, { signal });
    media?.querySelector('.doorbell-status-text')?.addEventListener('click', () => {
      const diagEl = media.querySelector('.doorbell-diag');
      if (!diagEl) return;
      diagEl.hidden = !diagEl.hidden;
      if (!diagEl.hidden) diagEl.textContent = this.getDiagnosis().summary;
    }, { signal });
    media?.addEventListener('fullscreenchange', () => {
      const state = this._videos.get(this._doorbellPlayer);
      if (state && !media.getRootNode().fullscreenElement && !document.fullscreenElement) {
        this._resumeAfterFullscreen(this._doorbellPlayer, state);
      }
    }, { signal });
    this._setDoorbellStatus(caT('Verbindet …'));
    this._updateDoorbellPoster();
    this._doorbellPosterTimer = setInterval(() => this._updateDoorbellPoster(), 1800);
    this._doorbellWatch = setInterval(() => this._watchDoorbellPlayer(), 300);
    if (this._nativeCamera) {
      this._doorbellStarted = Date.now();
      if (!this._doorbell.stream) {
        this._mountDoorbellPlayer(false).catch(() => this._showCameraUnavailable());
        return;
      }
    }
    caLoadWebRtcCamera()
      .then(() => {
        if (this._doorbellHasPlayed) return;
        return this._mountDoorbellPlayer(false);
      })
      .catch(() => {
        if (this._nativeCamera && !this._doorbellCameraFallback && !this._stopped) {
          this._doorbellCameraFallback = true;
          return this._mountDoorbellPlayer(true).catch(() => this._showCameraUnavailable());
        }
        if (!this._nativeCamera) this._showCameraUnavailable();
      });
  }

  _showCameraUnavailable() {
    if (!this._stopped && !this._doorbellHasPlayed) {
      this._setDoorbellStatus(caT('Standbild · aktualisiert alle 2 s'));
    }
  }

  async _mountNativeCamera() {
    if (!customElements.get('ha-camera-stream')) {
      // On the sidebar panel, Lovelace may not have been loaded yet.
      if (!window.loadCardHelpers && customElements.get('partial-panel-resolver')) {
        const resolver = document.createElement('partial-panel-resolver');
        const routes = resolver._getRoutes?.([{ component_name: 'lovelace', url_path: 'lovelace' }]);
        await routes?.routes?.lovelace?.load?.();
      }
      // Loading HA's picture-entity card also registers its stream element.
      const helpers = await window.loadCardHelpers?.();
      await helpers?.createCardElement({ type: 'picture-entity', entity: this._doorbell.camera_entity });
    }
    const media = this.shadowRoot.querySelector('.doorbell-media');
    if (this._stopped || !media || this._doorbellHasPlayed) return;
    const hass = this._getHass();
    const state = hass?.states?.[this._doorbell.camera_entity];
    if (!state || !customElements.get('ha-camera-stream')) {
      this._showCameraUnavailable();
      return;
    }
    const player = document.createElement('ha-camera-stream');
    player.dataset.source = 'camera';
    player.hass = hass;
    player.stateObj = state;
    player.aspectRatio = 16 / 9;
    player.fitMode = 'contain';
    player.muted = true;
    player.controls = false;
    this._doorbellPlayers = [...(this._doorbellPlayers || []), player];
    this._diagMounts.push({ source: 'camera', element: 'ha-camera-stream', at: Date.now() });
    media.querySelector('.doorbell-player').appendChild(player);
    this._observeDoorbellVideo(player);
  }

  bindSound(stationId, eufy) {
    this._stationId = stationId;
    this._eufy = eufy;
    this._sound = this.shadowRoot.querySelector('#cameraSound');
    this._half = this.shadowRoot.querySelector('#cameraHalfDuplex');
    const options = { signal: this._playbackListeners.signal };
    window.addEventListener('pagehide', () => this._stopSound(), options);
    this._half?.addEventListener('change', () => this._syncSound(), options);
    this._sound.addEventListener('click', () => {
      if (this._listening) return this._stopSound();
      this._listening = true;
      caPlaybackSession(true);
      if (!this._hasAudioTrack()) void this._listenEufy();
      this._syncSound();
    }, options);
    this._syncSound();
  }

  _hasAudioTrack() {
    const video = this.video;
    const tracks = video?.srcObject?.getAudioTracks?.();
    if (tracks) return tracks.some(track => track.readyState !== 'ended');
    return !!(video?.audioTracks?.length || video?.mozHasAudio || video?.webkitAudioDecodedByteCount);
  }

  _syncSound() {
    if (!this._sound || this._stopped) return;
    const native = this._hasAudioTrack();
    this._nativeAudio = native;
    const available = native || (this._eufy && !!window.AudioContext);
    const blocked = this.speaking && this._half?.checked;
    if (!available || (!native && !this._monitor)) this._listening = false;
    const active = !!this._listening;
    const muted = !active || !!blocked || !!this._monitor || !native;
    if (this._muted !== muted) this.setMuted(muted);
    if (this._monitor) this._monitor.gain.gain.value = blocked ? 0 : 1;
    this._sound.hidden = !available;
    this._sound.disabled = !available;
    if (this._half) this._half.disabled = !available;
    this._sound.title = available ? '' : caT('Kamera liefert keinen Ton');
    this._sound.setAttribute('aria-pressed', String(active));
    this._sound.querySelector('ha-icon').setAttribute('icon', active && !blocked ? 'mdi:volume-high' : 'mdi:volume-off');
  }

  _stopSound() {
    const monitor = this._monitor;
    this._monitor = null;
    if (this._listening) caPlaybackSession(false);
    this._listening = false;
    if (monitor) {
      monitor.connection.removeEventListener?.('disconnected', monitor.failed);
      monitor.unsubscribe?.().catch(() => {});
      monitor.context.close().catch(() => {});
    }
    this._syncSound();
  }

  async _listenEufy() {
    let monitor;
    try {
      const connection = this._getHass().connection;
      const context = new AudioContext();
      const gain = context.createGain();
      // The Eufy microphone arrives very quiet (often below -50 dBFS):
      // boost it adaptively and let a limiter catch sudden loud sounds.
      const boost = context.createGain();
      const limiter = context.createDynamicsCompressor();
      limiter.threshold.value = -10;
      limiter.ratio.value = 20;
      boost.connect(limiter).connect(gain).connect(context.destination);
      let level = 0.01;
      const failed = () => {
        if (this._monitor !== monitor) return;
        this._eufy = false;
        this._stopSound();
      };
      this._monitor = monitor = { context, connection, gain, failed };
      connection.addEventListener?.('disconnected', failed);
      await context.resume();
      if (this._monitor !== monitor) return;
      let next = 0;
      const receive = ({ pcm }) => {
        if (this._monitor !== monitor) return;
        if (!pcm) return failed();
        if (!gain.gain.value || next > context.currentTime + 0.35) return;
        const samples = new Int16Array(Uint8Array.from(atob(pcm), c => c.charCodeAt(0)).buffer);
        const buffer = context.createBuffer(1, samples.length, 16000);
        const channel = buffer.getChannelData(0);
        let peak = 0;
        samples.forEach((value, i) => {
          channel[i] = value / 32768;
          peak = Math.max(peak, Math.abs(channel[i]));
        });
        level = Math.max(level * 0.97, peak, 0.002);
        boost.gain.setTargetAtTime(Math.min(24, Math.max(1, 0.4 / level)), context.currentTime, 0.3);
        const source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(boost);
        if (next <= context.currentTime) next = context.currentTime + 0.08;
        source.start(next);
        next += buffer.duration;
      };
      monitor.unsubscribe = await connection.subscribeMessage(receive, {
        type: 'chatassistant/camera_prepare', station_id: this._stationId,
        profile_id: this._doorbell.profile_id || this._doorbell.id, listen: true,
      });
      if (this._monitor !== monitor) await monitor.unsubscribe();
    } catch {
      if (monitor) monitor.failed();
      else {
        this._eufy = false;
        this._stopSound();
      }
    }
  }

  setMuted(muted) {
    this._muted = muted;
    const player = this._doorbellPlayer;
    if (!player) return;
    if (player.localName === 'ha-camera-stream') player.muted = muted;
    const video = this._doorbellVideo(player);
    if (video) video.muted = muted;
  }

  get video() {
    return this._doorbellVideo(this._doorbellPlayer);
  }

  updateHass(hass) {
    for (const player of this._doorbellPlayers || []) {
      if (player.localName === 'ha-camera-stream') {
        player.hass = hass;
        player.stateObj = hass.states?.[this._doorbell.camera_entity];
      }
    }
  }

  stop() {
    this._stopSound();
    this._stopped = true;
    this._playbackListeners.abort();
    const media = this.shadowRoot.querySelector('.doorbell-media');
    const video = this.video;
    if (media && media.getRootNode().fullscreenElement === media) document.exitFullscreen().catch(() => {});
    try {
      if (video?.webkitDisplayingFullscreen) video.webkitExitFullscreen?.();
    } catch { /* Safari may already be dismissing the video. */ }
    clearInterval(this._doorbellPosterTimer);
    clearInterval(this._doorbellWatch);
    for (const player of this._doorbellPlayers || []) {
      this._removeDoorbellPlayer(player);
    }
    this._doorbellPlayers = [];
    this._doorbellPlayer = null;
    const img = this.shadowRoot.querySelector('.doorbell-poster');
    if (img) img.onerror = null;
  }

  _doorbellPicture() {
    const hass = this._getHass();
    if (!hass || !this._doorbell) return '';
    const entities = [this._doorbell.image_entity, this._doorbell.camera_entity];
    for (const entity of entities) {
      const state = hass.states && hass.states[entity];
      if (!state || (
        entity === this._doorbell.image_entity
        && ['unknown', 'unavailable'].includes(state.state)
      )) continue;
      const picture = state.attributes?.entity_picture;
      const path = this._nativeCamera ? caLocalImagePath(picture) : picture;
      if (path) return hass.hassUrl ? hass.hassUrl(path) : path;
    }
    return '';
  }

  _updateDoorbellPoster() {
    if (!this._doorbell) return;
    const img = this.shadowRoot.querySelector('.doorbell-poster');
    const url = this._doorbellPicture();
    if (!img || !url) return;
    img.onerror = () => {
      const camera = this._doorbell && this._doorbell.camera_entity;
      const hass = this._getHass();
      const state = hass?.states?.[camera];
      const picture = state?.attributes?.entity_picture;
      const path = this._nativeCamera ? caLocalImagePath(picture) : picture;
      if (!path || img.dataset.cameraFallback === '1') return;
      img.dataset.cameraFallback = '1';
      img.src = hass.hassUrl ? hass.hassUrl(path) : path;
    };
    const sep = url.includes('?') ? '&' : '?';
    img.src = `${url}${sep}ca=${Date.now()}`;
  }

  async _mountDoorbellPlayer(useCameraFallback = false) {
    if (this._stopped || !this._doorbell) return;
    if (this._nativeCamera && (useCameraFallback || !this._doorbell.stream)) {
      await this._mountNativeCamera();
      return;
    }
    const host = this.shadowRoot.querySelector('.doorbell-player');
    if (!host) return;
    // The camera fallback joins the go2rtc player instead of replacing it:
    // some cameras (Eufy) need 6–10 s, and whichever shows a picture first
    // wins (v2.63.3)
    this._doorbellStarted ??= Date.now();
    const player = document.createElement('webrtc-camera');
    const streamConfig = this._doorbell.stream && !useCameraFallback
      ? { url: this._doorbell.stream }
      : { entity: this._doorbell.camera_entity };
    player.setConfig({
      ...streamConfig,
      mode: 'webrtc,mse',
      media: 'video,audio',
      muted: true,
      background: true,
      intersection: 0,
      ui: false,
      live_indicator: false,
      style: `
        .header, .status, .mode, .ui, .controls, .live-indicator { display: none !important; }
        video::-webkit-media-controls-start-playback-button { display: none !important; }
      `,
    });
    player.dataset.source = useCameraFallback ? 'camera' : 'stream';
    const hass = this._getHass?.();
    if (hass) player.hass = hass;
    this._doorbellPlayers = [...(this._doorbellPlayers || []), player];
    this._diagMounts.push({
      source: useCameraFallback ? 'camera' : 'stream',
      element: 'webrtc-camera',
      at: Date.now(),
    });
    if (!this._doorbellPlayer) this._doorbellPlayer = player;
    host.appendChild(player);
    this._observeDoorbellVideo(player);
  }

  _findVideoInTree(root, depth = 0) {
    if (!root || depth > 4) return null;
    const direct = root.querySelector?.('video');
    if (direct) return direct;
    const sr = root.shadowRoot;
    if (sr) {
      const inShadow = sr.querySelector?.('video');
      if (inShadow) return inShadow;
      for (const child of sr.children || []) {
        const found = this._findVideoInTree(child, depth + 1);
        if (found) return found;
      }
    }
    for (const child of root.children || []) {
      const found = this._findVideoInTree(child, depth + 1);
      if (found) return found;
    }
    return null;
  }

  _doorbellVideo(player) {
    if (!player) return null;
    if (player.localName === 'ha-camera-stream') {
      const native = player.shadowRoot?.querySelector('ha-web-rtc-player:not(.hidden), ha-hls-player:not(.hidden)');
      const foundNative = this._findVideoInTree(native);
      if (foundNative) return foundNative;
    }
    return this._findVideoInTree(player);
  }

  getDiagnosis() {
    const players = (this._doorbellPlayers || []).map((player) => {
      const video = this._doorbellVideo(player);
      const state = this._videos.get(player);
      const pc = player.pc || player._pc || null;
      return {
        source: player.dataset?.source || 'unknown',
        element: player.localName || 'unknown',
        hasVideo: Boolean(video),
        readyState: video ? video.readyState : null,
        paused: video ? video.paused : null,
        networkState: video ? video.networkState : null,
        currentTime: video ? Number(video.currentTime || 0) : null,
        error: video?.error ? (video.error.message || video.error.code || 'media_error') : null,
        pcState: pc ? (pc.connectionState || pc.iceConnectionState || null) : null,
        mode: player.mode || player.currentMode || null,
        playResult: state?.playResult || null,
      };
    });
    const summaryParts = players.map((p) => (
      `${p.source}(${p.element}): video=${p.hasVideo ? `rs=${p.readyState},paused=${p.paused},ns=${p.networkState}` : 'none'}`
      + `${p.pcState ? `,pc=${p.pcState}` : ''}`
      + `${p.mode ? `,mode=${p.mode}` : ''}`
      + `${p.playResult ? `,play=${p.playResult}` : ''}`
      + `${p.error ? `,err=${p.error}` : ''}`
    ));
    return {
      mounts: this._diagMounts,
      players,
      summary: summaryParts.join(' | ') || 'no players mounted',
    };
  }

  _watchDoorbellPlayer() {
    if (this._stopped || this._doorbellStarted == null) return;
    for (const player of this._doorbellPlayers || []) {
      if (!player.isConnected) continue;
      this._observeDoorbellVideo(player);
      const state = this._videos.get(player);
      if (state) this._checkVideoProgress(player, state);
    }
    if (this._doorbellHasPlayed) {
      if (this._sound && this._nativeAudio !== this._hasAudioTrack()) this._syncSound();
      return;
    }
    const waited = Date.now() - this._doorbellStarted;
    const delays = this._doorbellDelays;
    if (waited > delays.fallback && this._doorbell.stream && this._doorbell.camera_entity
        && !this._doorbellCameraFallback) {
      this._doorbellCameraFallback = true;
      this._mountDoorbellPlayer(true).catch(() => this._showCameraUnavailable());
      return;
    }
    if (waited > delays.giveUp && !this._doorbellGaveUp) {
      // Keep both players trying: a late picture still switches to live
      this._doorbellGaveUp = true;
      this._setDoorbellStatus(caT('Standbild · aktualisiert alle 2 s'));
      if (!this._diagLogged) {
        this._diagLogged = true;
        console.info('[ChatAssistant] Doorbell video diagnosis:', this.getDiagnosis());
      }
    }
  }

  _observeDoorbellVideo(player) {
    const video = this._doorbellVideo(player);
    if (video?.controls) video.controls = false;
    if (video && !video.playsInline) video.playsInline = true;
    const previous = this._videos.get(player);
    if (video === previous?.video || (!video && !previous)) return;
    previous?.listeners.abort();
    this._videos.delete(player);
    if (this._doorbellHasPlayed && this._doorbellPlayer === player) {
      this._setDoorbellStatus(caT('Verbindet …'));
    }
    if (!video) return;
    video.muted = this._muted;
    const listeners = new AbortController();
    const state = { video, listeners, time: video.currentTime, playResult: null };
    this._videos.set(player, state);
    const signal = listeners.signal;
    video.addEventListener('playing', () => this._doorbellLive(player, state), { signal });
    video.addEventListener('timeupdate', () => this._checkVideoProgress(player, state), { signal });
    video.addEventListener('pause', () => {
      if (this._doorbellPlayer !== player || !this._doorbellHasPlayed || !video.paused) return;
      this.shadowRoot.querySelector('.doorbell-media').dataset.phase = 'poster';
      this._setDoorbellStatus(caT('Pausiert – tippen zum Fortsetzen'), true);
      if (performance.now() < state.fullscreenExitUntil) this._resumeVideo(player, state);
    }, { signal });
    for (const type of ['waiting', 'stalled', 'emptied', 'ended', 'error']) {
      video.addEventListener(type, () => {
        state.time = video.currentTime;
        if (this._doorbellPlayer !== player || !this._doorbellHasPlayed) return;
        if (type === 'waiting' || type === 'stalled') {
          if (!video.paused) this._setDoorbellStatus(caT('Verbindet …'));
        } else {
          this.shadowRoot.querySelector('.doorbell-media').dataset.phase = 'poster';
          this._setDoorbellStatus(caT('Standbild · aktualisiert alle 2 s'));
        }
      }, { signal });
    }
    video.addEventListener('webkitendfullscreen', () => this._resumeAfterFullscreen(player, state), { signal });
    if (!video.paused && !video.ended && video.readyState >= 2) {
      state.playResult = 'already_playing';
      this._doorbellLive(player, state);
    } else if (video.paused && !this._stopped && typeof video.play === 'function') {
      Promise.resolve(video.play()).then(() => {
        state.playResult = 'ok';
      }).catch((err) => {
        state.playResult = err?.name || err?.message || 'play_error';
      });
    }
  }

  _checkVideoProgress(player, state) {
    const time = state.video.currentTime;
    const advanced = time > state.time;
    state.time = time;
    if (advanced) this._doorbellLive(player, state);
  }

  _resumeAfterFullscreen(player, state) {
    if (this._doorbellPlayer !== player || !this._doorbellHasPlayed) return;
    // iOS can dispatch pause shortly after the native fullscreen exit event.
    state.video.controls = false;
    state.fullscreenExitUntil = performance.now() + 1000;
    if (state.video.paused) this._resumeVideo(player, state);
  }

  async _resumeVideo(player, state) {
    const { video, listeners } = state;
    if (this._stopped || listeners.signal.aborted || state.resuming) return;
    state.fullscreenExitUntil = 0;
    state.resuming = true;
    try {
      await video.play();
    } catch {
      if (listeners.signal.aborted) return;
      if (!video.muted) {
        this.setMuted(true);
        this._stopSound();
        try {
          await video.play();
          return;
        } catch {
          if (listeners.signal.aborted) return;
        }
      }
      if (this._doorbellPlayer === player && video.paused) {
        this._setDoorbellStatus(caT('Pausiert – tippen zum Fortsetzen'), true);
      }
    } finally {
      state.resuming = false;
    }
  }

  _removeDoorbellPlayer(player) {
    this._videos.get(player)?.listeners.abort();
    this._videos.delete(player);
    player.remove();
    if (player.video) player.ondisconnect?.();
  }

  _doorbellLive(player, state) {
    const video = state.video;
    if (this._stopped || state.listeners.signal.aborted || video.paused || video.ended || video.readyState < 2) return;
    const media = this.shadowRoot.querySelector('.doorbell-media');
    if (!media) return;
    if (!this._doorbellHasPlayed) {
      this._doorbellHasPlayed = true;
      // Only one picture: drop the slower player and its connection.
      for (const other of this._doorbellPlayers) {
        if (other !== player) this._removeDoorbellPlayer(other);
      }
      this._doorbellPlayers = [player];
      this._doorbellPlayer = player;
      if (this._nativeCamera) clearInterval(this._doorbellPosterTimer);
      this._syncSound();
      if (this._doorbell.event_id) performance.mark?.(`chatassistant-doorbell-live-${this._doorbell.event_id}`);
    }
    if (media.dataset.phase !== 'live') media.dataset.phase = 'live';
    this._setDoorbellStatus(caT('Live'));
  }

  _setDoorbellStatus(text, paused = false) {
    const status = this.shadowRoot.querySelector('.doorbell-status-text');
    const button = this.shadowRoot.querySelector('.doorbell-play');
    if (!status || !button) return;
    if (status.textContent !== text) status.textContent = text;
    if (status.hidden !== paused) status.hidden = paused;
    if (button.hidden === paused) button.hidden = !paused;
  }

}

