  async _startConference(conferenceId = 'hauskonferenz', friend = null) {
    const tabs = this._rt?.tabs;
    if (tabs && !tabs.leader && !await tabs.take()) return;
    if (this._call) {
      caToast(this.shadowRoot, caT('Bitte beende zuerst das aktuelle Gespräch.'));
      return;
    }
    this._initCallModules();
    if (!this._isDockExpanded && !this._isEngine() && !this._isPreviewMode() && this._rt) {
      this._rt.captureConfig(this._config, true);
      this._rt.uiCards().forEach((c) => { c._tileCollapsedInCall = false; });
    }
    try { sessionStorage.removeItem('chatassistant_rejoin_conf'); } catch (_e) {}
    this._directChat = null;
    this._chat.activate('all');
    this._isChatOpen = false;
    this._isConference = true;
    this._conferenceId = conferenceId;
    this._confHost = friend ? friend.name : null;
    this._isConfHost = false;
    this._remoteStreams.clear();
    this._peerVolumes.clear();
    this._peerLocalMuted.clear();
    // For the history entry when leaving (v2.11.25)
    this._confPeers = new Set();
    this._callStartTime = Date.now();

    this._call = {
      peerId: `conf_${conferenceId}`,
      peerName: friend ? caT('Konferenz bei {0}', friend.name) : caT('Hauskonferenz ({0})', conferenceId),
      mode: 'video',
      state: 'connected',
      is_room: false,
      is_conference: true,
    };
    this._updateView();

    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      await this._webrtc.acquireLocalStream('video', dspConfig);
      this._noteDeviceFallback();
      this._refreshMediaNotice();
      this._resetTranscriptConsent();
      this._bindMediaElements();

      if (this._signaling) {
        const res = friend
          ? await this._hass.callWS({ type: 'chatassistant/conference/join_friend', station_id: this._stationId, friend_id: friend.friend_id })
          : await this._signaling.joinConference(conferenceId);
        if (!friend && res) {
          this._isConfHost = Boolean(res.is_host);
        }
        // The joining station calls everyone already in the conference
        for (const peer of (res && res.peers) || []) {
          await this._initiateConferenceMeshPeer(peer.peer_id, peer.peer_name);
        }
      }
    } catch (err) {
      console.error('[ChatAssistant] Conference join error:', err);
      caToast(this.shadowRoot, caT('Beitritt zur Konferenz fehlgeschlagen: {0}', err.message), 'error');
      this._leaveConference();
    }
  }

  async _initiateConferenceMeshPeer(peerId, peerName) {
    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      const isLocalPeer = !caExternalPeer(peerId);
      await this._webrtc.initialize('video', dspConfig, peerId, peerName, isLocalPeer);
      const offer = await this._webrtc.createOffer(peerId, isLocalPeer);
      if (this._signaling) {
        await this._signaling.sendOffer(peerId, 'video', offer);
      }
    } catch (err) {
      console.warn(`[ChatAssistant] Could not mesh with peer ${peerId}:`, err);
    }
  }

  async _handleConferenceIncomingPeer(event) {
    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      const peerId = event.caller_id;
      const peerName = event.caller_name || peerId;
      const isLocalPeer = !caExternalPeer(peerId);
      await this._webrtc.acquireLocalStream('video', dspConfig);
      this._noteDeviceFallback();
      this._refreshMediaNotice();
      const answer = await this._webrtc.handleOfferAndCreateAnswer(peerId, event.sdp, peerName, isLocalPeer);
      if (this._signaling) {
        await this._signaling.sendAnswer(peerId, 'video', answer);
      }
      // ontrack usually fired already while the offer was applied: keep
      // that stream, only add a tile for peers without one yet
      if (!this._remoteStreams.has(peerId)) {
        this._remoteStreams.set(peerId, { stream: null, peerName });
      }
      this._syncConferenceGrid();
    } catch (err) {
      console.error('[ChatAssistant] Error accepting conference peer offer:', err);
    }
  }

  async _leaveConference() {
    this._audioSynth.stop();
    if (this._transcription) this._transcription.stop();
    if (this._webrtc) this._webrtc.close();
    if (this._faceFx) this._faceFx.stop();

    if (this._signaling) {
      try {
        await this._signaling.leaveConference();
      } catch (e) {}
    }

    // Chat threads belong to contacts and remain available after a call.
    this._faceEffect = 'none';
    this._isFaceFxOpen = false;
    this._faceFxLoading = false;

    // Own history entry, so the conference transcript that follows is not
    // filed under an earlier call (v2.11.25)
    if (this._isConference && this._confPeers && this._confPeers.size > 0) {
      const duration = this._callStartTime ? Math.round((Date.now() - this._callStartTime) / 1000) : 0;
      this._addCallHistory(
        caT('Hauskonferenz: {0}', [...this._confPeers].sort().join(', ')),
        'video',
        'connected',
        duration
      );
      this._callHistory[0].conference = true;
      this._persistHistory();
    }
    this._confPeers = null;
    this._callStartTime = 0;

    this._isConference = false;
    this._conferenceId = 'hauskonferenz';
    this._confHost = null;
    this._isConfHost = false;
    this._remoteStreams.clear();
    this._peerVolumes.clear();
    this._peerLocalMuted.clear();
    this._call = null;
    this._pendingOffer = null;
    this._remoteStream = null;
    this._isMuted = false;
    this._peerMutes = new Map();
    this._peerMuted = false;
    this._stopMuteWatch();
    this._isVideoDisabled = false;
    this._isChatOpen = false;
    this._chatUnread = 0;
    try { sessionStorage.removeItem('chatassistant_rejoin_conf'); } catch (_e) {}
    if (this._rt && !this._isPreviewMode()) {
      this._rt.uiCards().forEach((c) => { c._tileCollapsedInCall = false; });
    }
    this._updateView();
  }

  _onRemoteStreamEnded(peerId, why = 'closed') {
    if (this._isConference) {
      this._remoteStreams.delete(peerId);
      this._syncConferenceGrid();
      return;
    }
    // 1:1 call whose media connection broke down for good (after the grace
    // time for Wi-Fi hiccups): end it instead of leaving a frozen picture.
    // Matters most for room calls, where no server notices (v2.11.32)
    // Only a real breakdown – closing it ourselves reports 'closed'
    if (why === 'failed' && this._call && this._call.state === 'connected') {
      caToast(this.shadowRoot, caT('Verbindung zu {0} abgebrochen.', this._call.peerName || caT('der Gegenstelle')), 'error');
      this._terminateCall();
    }
  }

  /** Send an offer/answer for ICE restart or display audio. */
  _sendRenegotiation(peerId, desc) {
    if (this._isConference) {
      if (this._signaling) this._signaling.sendRenegotiate(peerId, desc).catch(() => {});
      return;
    }
    if (!this._call) return;
    if (this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('RENEGO', { sdp: desc });
    } else if (this._signaling) {
      this._signaling.sendRenegotiate(this._call.peerId, desc).catch(() => {});
    }
  }

  async _handleRenegotiate(event) {
    if (!this._webrtc || !event || !event.sdp || !(this._call || this._isConference)) return;
    const peerId = this._isConference ? event.sender_id : 'p2p_default';
    try {
      const answer = await this._webrtc.applyRenegotiation(peerId, event.sdp);
      if (answer) this._sendRenegotiation(peerId, answer);
    } catch (err) {
      console.warn('[ChatAssistant] Renegotiation failed:', err);
    }
  }

  _onPeerConnState(peerId, state) {
    if (!this._call && !this._isConference) return;
    const name = this._isConference
      ? ((this._remoteStreams && this._remoteStreams.get(peerId) && this._remoteStreams.get(peerId).peerName) || '')
      : (this._call.peerName || '');
    if (state === 'reconnecting') {
      caToast(this.shadowRoot, name
        ? caT('Verbindung zu {0} wird wiederhergestellt …', name)
        : caT('Verbindung wird wiederhergestellt …'), 'info', 6000);
    } else if (state === 'recovered') {
      caToast(this.shadowRoot, caT('Verbindung wiederhergestellt.'), 'success', 2500);
    }
  }

  _updateConferenceBanner() {
    if (this._broadcastSync('_updateConferenceBanner')) return;
    const n = this._activeConferenceParticipants || 0;
    const bannerSub = this.shadowRoot.getElementById('confBannerSub');
    if (bannerSub) bannerSub.textContent = n > 0 ? caT('{0} im Gespräch · beitreten', n) : caT('Alle Stationen zusammen');
    const bannerBtn = this.shadowRoot.getElementById('btnJoinHauskonferenz');
    if (bannerBtn) bannerBtn.classList.toggle('live', n > 0);
  }

