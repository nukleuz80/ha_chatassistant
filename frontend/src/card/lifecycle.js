class ChatAssistantCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    caKeyActivate(this.shadowRoot);
    // Tooltips do not exist on touch screens: a tap on a version chip
    // shows its explanation instead (v2.49.0)
    this.shadowRoot.addEventListener('click', (ev) => {
      const more = ev.target && ev.target.closest ? ev.target.closest('[data-row-more]') : null;
      if (more) {
        ev.stopPropagation();
        const key = more.getAttribute('data-row-more');
        this._openRow = this._openRow === key ? null : key;
        this.shadowRoot.querySelectorAll('.ca-row-actions.collapsible').forEach((box) => {
          const btn = box.querySelector(':scope > [data-row-more]');
          const open = Boolean(btn) && btn.getAttribute('data-row-more') === this._openRow;
          box.classList.toggle('open', open);
          if (btn) {
            btn.setAttribute('aria-expanded', String(open));
            const icon = btn.querySelector('ha-icon');
            if (icon) icon.setAttribute('icon', open ? 'mdi:close' : 'mdi:dots-vertical');
          }
        });
        return;
      }
      const chip = ev.target && ev.target.closest ? ev.target.closest('.ca-ver-chip') : null;
      if (!chip) return;
      ev.stopPropagation();
      caToast(this.shadowRoot, chip.getAttribute('title') || '', chip.classList.contains('critical') ? 'error' : 'info', 8000);
    });

    this._rt = caGetRuntime();
    this._localState = null;
    this._cardHass = null;
    this._isPreview = false;
    this._isEngineHost = false;
    this._isDockExpanded = false;
    this._config = {};
    this._rendered = false;
    this._currentTab = 'stations';
    this._cameraPaused = false;
    this._onCameraVisibility = () => {
      if (document.hidden) this._pauseCameraView();
    };
    this._onCameraPagehide = () => this._pauseCameraView();
    this._layout = 'detail';
    this._isTileExpanded = false;
    this._tileCollapsedInCall = false;
    this._loopback = new AudioLoopbackTester();
    this._loopbackStatus = '';
  }

  _isPreviewMode() {
    return Boolean(this._isPreview || caIsPreviewCard(this));
  }

  _isEngine() {
    return Boolean(this._isEngineHost || (this.dataset && this.dataset.caEngine === '1'));
  }

  _stateBag() {
    if (this._isPreviewMode() || !this._rt) {
      if (!this._localState) this._localState = caMakeInitialState();
      return this._localState;
    }
    return this._rt.state;
  }

  _uiRoot() {
    if (this._isPreviewMode()) return this.shadowRoot;
    if (this._rt) return this._rt.activeUiRoot(this);
    return this.shadowRoot;
  }

  _broadcastSync(method, ...args) {
    if (this._isEngine()) {
      if (this._rt) {
        this._rt.broadcastUi(method, ...args);
        this._rt.syncDock();
      }
      return true;
    }
    if (this._rt && !this._rt._inBroadcast && !this._isPreviewMode()) {
      this._rt.broadcastUi(method, ...args);
      this._rt.syncDock();
      return true;
    }
    return false;
  }

  static getStubConfig(hass) {
    return {
      title: 'ChatAssistant',
      layout: 'detail',
    };
  }

  getCardSize() {
    if (this._layout === 'tile') return 1;
    if (this._layout === 'panel') return 8;
    return 4;
  }

  setConfig(config) {
    if (!config) throw new Error(caT('Ungültige Konfiguration'));
    this._config = {
      title: 'ChatAssistant',
      layout: 'detail',
      ...config,
    };
    this._layout = this._config.layout || 'detail';
    this._isDockExpanded = Boolean(this._config._dockExpanded || (this.dataset && this.dataset.caDockExpanded === '1'));
    if (caIsPreviewCard({ _config: this._config }) || caIsPreviewCard(this)) {
      this._isPreview = true;
    }

    if (!this._isPreviewMode() && !this._isEngine()) {
      if (this._config.station_id) this._stationId = this._config.station_id;
      // A name in the card setup applies to every device showing this
      // dashboard: a name set by hand on the device wins over it
      if (this._config.station_name && this._config.station_name !== 'Wandstation' && !this._stationNameManual) {
        this._stationName = this._config.station_name;
        this._stationNameAuto = false;
      }
      if (this._transcription) this._transcription.configure(this._config.transcription || 'auto');

      safeSetStorage('chatassistant_station_id', this._stationId);
      safeSetStorage('chatassistant_station_name', this._stationName);
      safeSetStorage('chatassistant_station_name_auto', this._stationNameAuto ? '1' : '');

      if (this._config.room_id) {
        this._roomId = this._config.room_id;
        safeSetStorage('chatassistant_room_id', this._roomId);
      }
      if (this._config.room_name) {
        this._roomName = this._config.room_name;
        safeSetStorage('chatassistant_room_name', this._roomName);
      }
      if (this._rt) this._rt.captureConfig(this._config, false);
    }

    this._render();
  }

  set hass(hass) {
    caSetLang(hass);
    const bannerEntity = this._xploraBanner?.entity_id;
    const previousWatch = this._cardHass?.states?.[bannerEntity];
    this._cardHass = hass;
    if (this.isConnected && this._onInviteLink && window.location.hash) this._onInviteLink();
    if (this._xploraChat?.isConnected) this._xploraChat.updateWatchSummary?.();
    if (hass) this._cameraView?.player?.updateHass(hass);
    if (this._isPreviewMode()) {
      this._stateBag()._hass = hass;
      return;
    }
    if (this._rt && (this._rt.booted || this.isConnected)) {
      this._rt.setHass(hass);
      if (bannerEntity && previousWatch !== hass?.states?.[bannerEntity]) this._renderXploraBanner();
      if (this.isConnected && !this._isEngine()) {
        this._rt.attachCard(this, hass, this._config);
      }
    }
  }

  connectedCallback() {
    if (this._isEngine()) {
      this._isEngineHost = true;
      return;
    }
    if (caIsPreviewCard(this)) {
      this._isPreview = true;
      if (this._cardHass) this._stateBag()._hass = this._cardHass;
      this._render();
      return;
    }
    if (this.dataset && this.dataset.caDockExpanded === '1') {
      this._isDockExpanded = true;
    }
    this._onInviteLink ??= () => this._openInviteLink();
    window.addEventListener('hashchange', this._onInviteLink);
    queueMicrotask(this._onInviteLink);
    document.addEventListener('visibilitychange', this._onCameraVisibility);
    window.addEventListener('pagehide', this._onCameraPagehide);
    if (this._rt) {
      this._rt.attachCard(this, this._cardHass || this._hass, this._config);
    }
    if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
      if (!this._onDeviceChange) this._onDeviceChange = () => this._handleDeviceChange();
      navigator.mediaDevices.addEventListener('devicechange', this._onDeviceChange);
      this._snapshotDevices();
    }
    if (this._rendered) {
      this._updateView();
    } else {
      this._render();
    }
  }

  // TURN relay credentials (Nabu Casa) expire: fetch fresh ones regularly (v2.34.1)
  _startIceRefresh() {
    if (this._iceTimer) return;
    this._iceTimer = setInterval(() => this._refreshIce(), 30 * 60 * 1000);
  }

  async _refreshIce() {
    if (!this._hass || !this._hass.connection || !this._webrtc) return;
    try {
      const res = await this._hass.connection.sendMessagePromise({ type: 'chatassistant/ice_servers' });
      if (res && res.ice_servers) this._webrtc.setIceServers(res.ice_servers);
    } catch (err) {
      if (err && err.code === 'unknown_command') {
        clearInterval(this._iceTimer);
        this._iceTimer = null;
      }
    }
  }

  disconnectedCallback() {
    this._cancelNavDrag?.();
    clearTimeout(this._txSearchTimer);
    if (this._hass) caSignedUrls(this._hass).unwatch(this._onSnapshotUrlsReset);
    window.removeEventListener('hashchange', this._onInviteLink);
    this._dismissXploraBanner();
    this._xploraTabPulse?.cancel();
    document.removeEventListener('visibilitychange', this._onCameraVisibility);
    window.removeEventListener('pagehide', this._onCameraPagehide);
    this._disposeCameraView();
    if (this._onDeviceChange && navigator.mediaDevices && navigator.mediaDevices.removeEventListener) {
      navigator.mediaDevices.removeEventListener('devicechange', this._onDeviceChange);
    }
    this._stopDevicePreview();
    if (this._loopback) {
      try { this._loopback.stop(); } catch (_e) {}
    }

    if (this._isPreviewMode()) return;

    // Only the hidden persistent engine card (on tab/window close) tears down active calls & sockets.
    if (this._isEngine()) {
      clearInterval(this._iceTimer);
      this._iceTimer = null;
      clearTimeout(this._dndTimer);
      this._dndTimer = null;
      this._phoneStop();
      if (!this._modulesReady) return;
      if (this._call) {
        try {
          this._terminateCall();
        } catch (err) {
          console.warn('[ChatAssistant] Hangup on leave failed:', err);
        }
      }
      this._modulesReady = false;
      this._audioSynth?.dispose();
      this._audioSynth = null;
      if (this._transcription) this._transcription.stop();
      this._transcription = null;
      if (this._webrtc) this._webrtc.close();
      this._webrtc = null;
      this._phoneTranscriber = null;
      if (this._roomClient) {
        this._roomClient.disconnect();
        this._roomClient = null;
      }
      if (this._signaling) {
        this._signaling.destroy();
        this._signaling = null;
      }
      this._stopMessenger();
      this._stationUiLoaded = false;
      this._call = null;
      this._isConference = false;
      return;
    }

    // Normal dashboard/popup/dock card leaving DOM: hand UI back to runtime dock without dropping active calls.
    if (this._rt) this._rt.detachCard(this);
  }

  _initModules() {
    if (this._modulesReady) return;
    this._modulesReady = true;
    if (!this._audioSynth) {
      this._audioSynth = new AudioSynthesizer();
      this._audioSynth.loadTone = (id) => this._hass.fetchWithAuth(`/api/chatassistant/ringtones/${encodeURIComponent(id)}`);
      this._audioSynth.onRingUnlocked = () => this._rt?.dock?.updateRingAudioHint();
      this._audioSynth.armUnlock();
    }
    if (!this._chatCrypto) this._chatCrypto = new CaChatE2ee(this._stationId);
    this._rt.updateStationTabs();
  }

  _initCallModules() {
    if (this._webrtc) {
      this._startIceRefresh();
      return;
    }
    this._webrtc = new WebRTCManager(
      (peerId, remoteStream, peerName) => this._onRemoteStream(peerId, remoteStream, peerName),
      (peerId, candidate) => {
        if (this._isConference) {
          if (this._signaling) {
            this._signaling.sendIceCandidate(peerId, candidate).catch(() => {});
          }
        } else if (this._call) {
          if (this._call.is_room && this._roomClient) {
            this._roomClient.sendSignal('CANDIDATE', { candidate });
          } else if (this._signaling) {
            this._signaling.sendIceCandidate(this._call.peerId, candidate).catch(() => {});
          }
        }
      },
      (peerId, why) => this._onRemoteStreamEnded(peerId, why)
    );
    this._webrtc.onRenegotiate = (peerId, desc) => this._sendRenegotiation(peerId, desc);
    this._webrtc.onPeerState = (peerId, state) => this._onPeerConnState(peerId, state);
    if (this._screenSettings) {
      this._webrtc.screenSettings = this._screenSettings;
      this._webrtc.screenAudio = this._screenSettings.audio;
    }
    this._webrtc.authorizeScreenShare = () => {
      // Room calls signal directly. Older integrations have no policy endpoint.
      if (this._call?.is_room || !this._screenSettings) return this._webrtc.screenSettings;
      return this._hass.callWS({ type: 'chatassistant/screen_share', station_id: this._stationId });
    };
    this._webrtc.onScreenShareChange = () => this._renderScreenShareUi();
    this._webrtc.onScreenShareError = () => caToast(this._uiRoot(), caT('Bildschirmfreigabe fehlgeschlagen.'), 'error');
    if (this._initialIceServers) this._webrtc.setIceServers(this._initialIceServers);
    this._faceFx = new CaFaceFxEngine((state) => {
      this._faceFxLoading = state === 'loading';
      this._renderFaceFxUi();
    });
    this._webrtc._onRawVideoChange = (rawTrack) => {
      if (this._faceFx && this._faceEffect !== 'none') {
        this._faceFx.updateSourceTrack(rawTrack);
      }
    };

    this._transcription = new TranscriptionEngine({
      getHass: () => this._hass,
      onChange: () => this._rt && this._rt.broadcastUi('_updateSubtitles'),
      onLocal: (text, isFinal) => {
        if (!this._call) return;
        if (this._call.is_room && this._roomClient) {
          this._roomClient.sendSignal('TRANSCRIPTION', { text, is_final: isFinal });
        } else if (this._signaling) {
          this._signaling.sendTranscription(this._call.peerId, text, isFinal).catch(() => {});
        }
      },
    });
    this._transcription.configure((this._originConfig && this._originConfig.transcription) || this._config.transcription || 'auto');
    this._initChat();
    this._startIceRefresh();
  }

  _initPhoneTranscriber() {
    if (this._phoneTranscriber) return;
    this._phoneTranscriber = new CaPhoneTranscriber({
      getHass: () => this._hass,
      onChange: () => this._renderPhoneOverlay(),
    });
  }

  _initChat() {
    if (this._chat) return;
    this._chat = new ChatOverlay();
    this._chat.restoreUnread(caSidebarUnread.savedChats(this._stationId));
    this._chat.onUnreadChange = (threads) => caSidebarUnread.setChats(threads, this._stationId);
    this._chat.onReact = (mid, emoji) => this._sendChatReaction(mid, emoji);
    this._chat.onAction = (act, message) => this._chatMessageAction(act, message);
    this._chat.canReply = () => Boolean(this._chatTarget());
    this._chat.extraActs = (m) => this._homeActs(m);
    if (!this._directChatE2ee) this._directChatE2ee = new Map();
    if (!this._directChatLoaded) this._directChatLoaded = new Set();
  }

  _startStation() {
    if (!this._signaling) {
      this._signaling = new SignalingClient(
        this._hass,
        this._stationId,
        this._stationName,
        (event) => this._onSignalingEvent(event),
        this._isDnd,
        () => Boolean(this._rt && (this._rt.hasActiveSession() || this._rt.doorSign?.active)),
        this._chatCrypto.publicKey().catch((err) => {
          console.warn('[ChatAssistant] E2EE chat unavailable:', err);
          return null;
        })
      );
      this._signaling.pinned = Boolean(this._config?.station_id); // set in the card setup
      if (this._roomId) this._initRoomClient();
    }
    return this._signaling.init().catch((err) => {
      console.error('[ChatAssistant] Connect error:', err);
      return false;
    });
  }

  _stopStation() {
    this._babyphone?.destroy();
    this._babyphone = null;
    const signaling = this._signaling;
    this._signaling = null;
    this._roomClient?.disconnect();
    this._roomClient = null;
    this._stationUiLoaded = false;
    this._phoneStop();
    return signaling?.destroy();
  }

