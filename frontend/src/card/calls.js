  _initRoomClient() {
    if (!this._may('calls')) return;
    if (this._rt?.tabs && !this._rt.tabs.leader) return;
    if (this._roomClient) {
      this._roomClient.disconnect();
      this._roomClient = null;
    }
    if (!this._roomId) return;
    this._roomClient = new RoomSignalingClient(
      this._roomId,
      this._stationName,
      (event) => this._onRoomSignalingEvent(event),
      this._chatCrypto
        ? this._chatCrypto.publicKey().catch(() => null)
        : null
    );
    this._roomClient.connect();
  }

  _onRoomSignalingEvent(event) {
    switch (event.event_type) {
      case 'room_chat_key':
        if (!this._call) this._updateView();
        break;

      case 'room_connected':
        if (!this._call) this._updateView();
        break;

      case 'room_partner_online': {
        // Presence pings arrive every 15 s: only re-render on a change
        const verKey = JSON.stringify(event.partnerVersion || null);
        const changed = !this._roomPartnerOnline
          || (event.partnerName && event.partnerName !== this._roomPartnerName)
          || verKey !== this._roomPartnerVersionKey;
        this._roomPartnerOnline = true;
        if (event.partnerName) this._roomPartnerName = event.partnerName;
        this._roomPartnerVersion = event.partnerVersion || null;
        this._roomPartnerVersionKey = verKey;
        this._warnCriticalVersion(this._roomVersionCompat(), 'room');
        const wasBroken = this._roomRelayBroken;
        this._roomRelayBroken = false;
        if ((changed || wasBroken) && !this._call) this._updateView();
        break;
      }

      case 'room_partner_offline':
        // A room call still ringing cannot be answered any more (v2.11.34)
        if (this._call && this._call.is_room && this._call.state !== 'connected') {
          caToast(this.shadowRoot, caT('{0} ist nicht mehr im Raum.', this._call.peerName || caT('Dein Kumpel')), 'info');
          this._audioSynth.stop();
          this._terminateCall(true);
        }
        if (!this._roomPartnerOnline) break;
        this._roomPartnerOnline = false;
        if (!this._call) this._updateView();
        break;

      case 'room_error':
        if (event.reason === 'id_taken') {
          caToast(this.shadowRoot, caT('Diese Seite ist im Raum schon belegt (anderer Tab oder anderes Gerät). Schließe den anderen oder tausche in den Raum-Optionen die Seite.'), 'error', 9000);
        } else if (event.reason === 'relay_broken' && !this._roomRelayBroken) {
          this._roomRelayBroken = true;
          this._roomPartnerOnline = false;
          caToast(this.shadowRoot, caT('Die Raum-Vermittlung (0.peerjs.com) leitet gerade keine Nachrichten weiter. Anrufe über den Raum-Code sind im Moment nicht möglich.'), 'error', 9000);
          if (!this._call) this._updateView();
        }
        break;

      case 'incoming_call':
        this._handleIncomingCall(event);
        break;

      case 'call_answered':
        this._handleCallAnswered(event);
        break;

      case 'call_rejected':
        this._handleCallRejected(event);
        break;

      case 'ice_candidate':
        if (this._webrtc) this._webrtc.addIceCandidate(event.candidate);
        break;

      case 'renegotiate':
        this._handleRenegotiate(event);
        break;

      case 'call_ended':
        this._onCallEndedByPeer(event);
        break;

      case 'chat_message':
        this._receiveChatMessage(event);
        break;

      case 'transcript_consent':
        this._onTranscriptConsent(event);
        break;

      case 'chat_e2ee_consent':
        this._onChatE2eeConsent(event);
        break;

      case 'peer_muted':
        this._onPeerMuted(event);
        break;

      case 'transcription':
        if (this._transcription && this._call?.is_room && this._txState === 'on') {
          this._transcription.addSubtitle(
            this._call ? this._call.peerName : (this._roomName || caT('Kumpel (Raum)')),
            event.text,
            event.is_final !== false
          );
          this._updateSubtitles();
        }
        break;
    }
  }

  _applyScreenSettings(settings) {
    if (!settings || Object.keys(settings).every((key) => settings[key] === this._screenSettings?.[key])) return;
    this._screenSettings = settings;
    const rtc = this._webrtc;
    if (!rtc) return;
    rtc.screenSettings = settings;
    rtc.screenAudio = settings.audio;
    if (rtc.screenStream || rtc.screenSharePending) {
      rtc.stopScreenShare().catch(rtc.onScreenShareError);
    } else if (this._call) this._renderScreenShareUi();
  }

  _may(...areas) {
    return this._isPreviewMode?.() || caMay(this._hass, ...areas);
  }

  _babyphoneController() {
    const engine = this._rt?.engine || this;
    return engine._babyphone ??= new CaBabyphone(engine);
  }

  _onSignalingEvent(event) {
    switch (event.event_type) {
      case 'babyphone_ready':
        if (!this._may('babyphone')) break;
        void this._babyphoneController().reconnect();
        break;
      case 'babyphone':
        void this._babyphoneController().event(event);
        break;

      case 'screen_share_updated':
        this._applyScreenSettings(event.screen_share);
        break;

      case 'access_updated':
        if (event.ice_servers) {
          this._initialIceServers = event.ice_servers;
          this._webrtc?.setIceServers(event.ice_servers);
        }
        if (event.room_id && !this._roomId) {
          this._roomId = event.room_id;
          safeSetStorage('chatassistant_room_id', this._roomId);
        }
        this._rt?.setAreas(event.areas);
        if (this._roomId && !this._roomClient) this._initRoomClient();
        if (event.phone_enabled) this._phoneInit();
        break;

      case 'init_info':
        this._rt?.setAreas(event.areas);
        // Device name with the Home Assistant user, e.g. "Windows-PC (Alex)" (v2.13.0)
        this._myLabel = event.my_label || '';
        this._restoreStationName(event.manual_name);
        // Integration version: an older card in the browser cache asks for a reload (v2.49.0)
        this._integrationInfo = caCleanPeerVersion(event.integration);
        this._myNabuUrl = event.my_nabu_url || '';
        this._remoteEnabled = !!event.remote_enabled;
        this._remoteName = event.remote_name || '';
        this._remoteProvider = event.remote_provider || 'nabu_casa';
        this._hubPresence = event.hub_presence || 'online';
        this._hubPresenceUntil = event.hub_presence_until ? event.hub_presence_until * 1000 : null;
        this._autoSnapshotOnCall = Boolean(event.auto_snapshot_on_call);
        this._icePrivacyMode = event.ice_privacy_mode || 'no_google';
        this._userMutes = event.mutes || { contacts: {}, chats: {} };
        this._applyScreenSettings(event.screen_share);
        this._initialIceServers = event.ice_servers;
        if (event.ice_servers) this._webrtc?.setIceServers(event.ice_servers);
        if (event.room_id && !this._roomId) {
          this._roomId = event.room_id;
          safeSetStorage('chatassistant_room_id', this._roomId);
        }
        if (event.room_name && !this._config.room_name) {
          this._roomName = event.room_name;
          safeSetStorage('chatassistant_room_name', this._roomName);
        }
        if (this._roomId && !this._roomClient) {
          this._initRoomClient();
        }
        if (event.stations) {
          const mine = event.stations.find((s) => s.station_id === this._stationId);
          if (this._rt?.tabs?.transferredCall === this._call && mine
              && 'current_peer_id' in mine && mine.current_peer_id !== this._call?.peerId) {
            this._call = null;
            this._pendingOffer = null;
            if (this._webrtc) this._webrtc._pendingCandidates = [];
          }
          if (mine && mine.name) this._myLabel = mine.name;
          this._takeQuiet(mine);
          this._renderHeaderBadges();
          this._stations = event.stations.filter((s) => s.station_id !== this._stationId);
          this._ensureUniqueName();
        }
        this._loadStationUi(true);
        // Also sent after a reconnect, possibly mid-call: keep the call view (v2.11.40)
        if (!this._call) this._updateView();
        this._handleCallbackLink();
        if (event.phone_enabled !== false || this._rt?.uiCards().length) this._phoneInit();
        this._handleDialLink();
        break;

      case 'conference_invite':
        this._onConferenceInvite(event);
        break;

      case 'conference_invite_answered':
        caToast(
          this.shadowRoot,
          event.outcome === 'declined'
            ? caT('{0} hat die Einladung abgelehnt.', event.friend_name)
            : caT('{0} hat nicht geantwortet.', event.friend_name),
          'info'
        );
        break;

      case 'conference_invite_closed':
        this._closeConferenceInvite(event.friend_id);
        break;

      case 'conference_ended':
        if (this._isConference && this._confHost) {
          caToast(this.shadowRoot, caT('Die Konferenz bei {0} ist zu Ende.', event.host || this._confHost), 'info');
          this._leaveConference();
        }
        break;

      case 'friends_changed':
        if (this._rt?.uiCards().length) this._loadFriends();
        break;

      case 'mutes_updated':
        this._userMutes = event.mutes || { contacts: {}, chats: {} };
        // Refresh the badge and unread counts, retaining any provider mute.
        if (this._messengerEl?._chats?.some((chat) =>
          chat.ca_muted && !this._isMutedTarget('chats', `${chat.module}:${chat.id}`))) {
          void this._messengerEl._loadChats();
        }
        if (!this._call) this._updateView();
        else this._rt?.tabs?.syncRing();
        break;

      case 'global_reachability':
        if (typeof event.enabled !== 'boolean') break;
        if (this._rt?.tabs?.leader) this._rt.tabs.post('reachability', { enabled: event.enabled });
        this._rt?.setGlobalAllowed(event.enabled);
        break;

      case 'conference_force_mute':
        if (this._isConference && !this._isMuted) {
          this._toggleMute();
          caToast(this.shadowRoot, caT('{0} hat alle anderen stummgeschaltet.', event.by || caT('Gastgeber')), 'info', 4000);
        }
        break;

      case 'friend_added':
        caToast(this.shadowRoot, caT('{0} hat deine Einladung angenommen.', event.name || caT('Ein Freund')), 'success', 6000);
        break;

      case 'phone_transfer':
        this._phoneTransferHint = { ...event, expires: Date.now() + 45000 };
        if (event.target_station_id === this._stationId && !this._isDnd && !this._call && !this._isConference
            && (!this._rt || this._rt.allowsIncoming('phone'))) {
          caToast(this.shadowRoot, caT('Anruf wird von {0} weitergeleitet …', event.from_name || caT('einer Station')), 'info', 5000);
        }
        break;

      case 'door_speaker':
        // Playback only. The door microphone is never opened by a live request.
        if (this._rt?.allowsIncoming('doorbell') && !this._call && !this._isDnd && !this._quiet) {
          void this._rt.dock?._watchVisit(null, { event_id: event.event_id });
        }
        break;

      case 'visit_ring':
        if (this._rt?.allowsIncoming('doorbell') && !this._quiet && !this._isDnd) {
          this._audioSynth?.playRingChime(caRingtonePref('call'), true);
        }
        break;

      case 'door_sign':
        void this._rt?.handleDoorSign(event);
        break;

      case 'doorbell_incoming':
        if (this._rt) {
          this._rt.showDoorbell(event);
          performance.mark?.(`chatassistant-doorbell-event-${event.event_id}`);
        }
        break;

      case 'cameras_updated':
        if (this._rt?.uiCards().length) this._rt.refreshCameras();
        break;

      case 'stations_updated':
        if (this._rt?.tabs?.leader) {
          this._rt.tabs.stations = event;
          this._rt.tabs.post('stations', { event });
        }
        const mine = (event.stations || []).find((s) => s.station_id === this._stationId);
        if (mine && mine.name) this._myLabel = mine.name;
        this._takeQuiet(mine);
        this._renderHeaderBadges();
        const stationsKey = JSON.stringify(event.stations || []);
        const stationsChanged = stationsKey !== this._stationsKey;
        this._stationsKey = stationsKey;
        const previousCount = this._stations.length;
        this._stations = (event.stations || []).filter((s) => s.station_id !== this._stationId);
        if (previousCount !== this._stations.length
            && this._rt?.uiCards().some(card => card._cameraView?.camera.kind === 'doorbell')) {
          this._rt.refreshCameras();
        }
        this._ensureUniqueName();
        this._stations.filter((s) => s.friend_id).forEach((s) => this._warnCriticalVersion(this._stationVersionCompat(s), s.station_id));
        // The call views do not show the station list; rebuilding them would
        // close the chat, drop a half-typed message and blank the videos.
        // The list is redrawn when the call ends (v2.11.37)
        // Lists without stations (calls, statistics, transcripts) skip the
        // redraw: on a phone it cost seconds per presence change (D9)
        if (!this._call && stationsChanged && !['history', 'stats', 'transcripts'].includes(this._currentTab)) this._queueView();
        break;

      case 'incoming_call':
        if (this._isConference) {
          this._handleConferenceIncomingPeer(event);
          return;
        }
        this._handleIncomingCall(event);
        break;

      case 'call_answered':
        if (this._isConference) {
          const peerId = event.callee_id || event.sender_id || event.target_id;
          if (peerId) {
            this._webrtc.handleAnswer(peerId, event.sdp).then(() => {
              this._bindMediaElements();
            }).catch((err) => console.warn('[ChatAssistant] Conference answer error:', err));
          }
          return;
        }
        this._handleCallAnswered(event);
        break;

      case 'call_rejected':
        this._handleCallRejected(event);
        break;

      case 'dial_request': {
        // Triggered by the chatassistant.call service action
        if (this._call || this._isConference) break;
        const target = event.target_id === 'all'
          ? null
          : (this._stations || []).find((st) => st.station_id === event.target_id);
        const targetName = target ? target.name : caT('Alle Stationen (Rundumruf)');
        this._startCall(event.target_id, targetName, event.call_mode === 'audio' ? 'audio' : 'video');
        break;
      }

      case 'call_claimed_by_peer':
        // Another station took the ring-all call: release everything that
        // may already have started here (no hangup: it is not our call)
        if (this._rt?.tabs && (this._call?.state !== 'ringing'
          || (event.caller_id && event.caller_id !== this._call.peerId))) break;
        this._audioSynth.stop();
        if (this._transcription) this._transcription.stop();
        if (this._webrtc) this._webrtc.close();
        this._call = null;
        this._pendingOffer = null;
        this._updateView();
        if (event.claimed_by === 'push') {
          // Answered on the phone (v2.25.0)
          caToast(this.shadowRoot, event.text
            ? caT('Am Handy beantwortet:\n„{0}“', event.text)
            : caT('Am Handy abgelehnt.'));
        } else {
          caToast(this.shadowRoot, caT('Anruf wurde von {0} entgegengenommen.', event.claimed_by_name || caT('einer anderen Station')));
        }
        break;

      case 'ice_candidate':
        if (this._isConference) {
          const peerId = event.sender_id || event.caller_id;
          if (this._webrtc && peerId) {
            this._webrtc.addIceCandidate(peerId, event.candidate);
          }
        } else if (this._webrtc) {
          this._webrtc.addIceCandidate(event.candidate);
        }
        break;

      case 'renegotiate':
        this._handleRenegotiate(event);
        break;

      case 'signaling_resumed':
        if (this._webrtc && (this._call || this._isConference)) this._webrtc.restartAll();
        break;

      case 'conference_peer_joined':
        console.log('[ChatAssistant] Conference peer joined');
        if (event.guest && this._isConference) caToast(this.shadowRoot, caT('{0} ist als Gast dabei.', event.peer_name), 'success');
        break;

      case 'conference_peer_left':
        console.log('[ChatAssistant] Conference peer left');
        if (this._isConference) {
          if (this._webrtc) this._webrtc.closePeer(event.peer_id);
          this._remoteStreams.delete(event.peer_id);
          this._syncConferenceGrid();
        }
        break;

      case 'conference_state_updated':
        if (event.conference_id === 'hauskonferenz' || !this._conferenceId || event.conference_id === this._conferenceId) {
          this._activeConferenceParticipants = Number(event.participants) || 0;
          if (this._isConference && !this._confHost && event.host_id) {
            const nextHost = event.host_id === this._stationId;
            if (nextHost !== this._isConfHost) {
              this._isConfHost = nextHost;
              this._updateView();
            }
          }
          this._updateConferenceBanner();
        }
        break;

      case 'call_ended':
        this._onCallEndedByPeer(event);
        break;

      case 'chat_message':
        this._receiveChatMessage(event);
        break;

      case 'transcript_consent':
        this._onTranscriptConsent(event);
        break;

      case 'chat_e2ee_consent':
        this._onChatE2eeConsent(event);
        break;

      case 'peer_muted':
        this._onPeerMuted(event);
        break;

      case 'transcription':
        if (this._transcription) {
          this._transcription.addSubtitle(
            this._conferenceName(event.sender_id) || (this._call ? this._call.peerName : caT('Partner')),
            event.text,
            event.is_final !== false
          );
          this._updateSubtitles();
        }
        break;

      case 'call_transcript':
        this._attachTranscript(event);
        if (this._rt?.uiCards().length) this._loadTranscripts();
        break;

      case 'transcript_suggestions':
        if (this._rt?.uiCards().length) this._loadTranscripts();
        break;

      case 'ai_summary_ready':
        if (event.summary && event.for_call !== false && this._callHistory && this._callHistory.length > 0) {
          // Newest call of the last 15 minutes without a summary, the same
          // peer preferred; never overwrite the summary of another call
          const recent = this._callHistory.filter((h) => !h.summary && Date.now() - (h.timestamp || 0) < 15 * 60 * 1000);
          const caller = String(event.caller || '');
          // Conference summaries only on the conference entry and vice versa (v2.11.26)
          const pool = recent.filter((h) => Boolean(h.conference) === Boolean(event.is_conference));
          const targetCall = pool.find((h) => h.peerName && (h.peerName === caller || caller.includes(h.peerName) || h.peerName.includes(caller))) || pool[0];
          if (targetCall) {
            targetCall.summary = event.summary;
            this._persistHistory();
            if (!this._call) this._updateView();
          }
        }
        break;
    }
  }

  // Room calls have no Home Assistant ring timer: stop ringing after the
  // same 45 s on both sides (v2.11.33)
  _armRoomRingGuard(state) {
    clearTimeout(this._roomRingGuard);
    this._roomRingGuard = setTimeout(() => {
      if (!this._call || !this._call.is_room || this._call.state !== state) return;
      if (state === 'calling') caToast(this.shadowRoot, caRejectText('no_answer'), 'info');
      else this._audioSynth.stop();
      this._terminateCall();
    }, CA_ROOM_RING_TIMEOUT_MS);
  }

  /** "Zurückrufen" in the missed-call push opens ?ca_call=<station> (v2.25.0). */
  _handleCallbackLink() {
    let params;
    try {
      params = new URLSearchParams(window.location.search);
    } catch (_err) {
      return;
    }
    const target = params.get('ca_call');
    if (!target || window.__caCallbackLink === target || !this._may('calls')) return;
    // Several cards on one page: only one offers the call back
    window.__caCallbackLink = target;
    setTimeout(() => { if (window.__caCallbackLink === target) window.__caCallbackLink = null; }, 3000);
    params.delete('ca_call');
    const rest = params.toString();
    try {
      window.history.replaceState(window.history.state, '', window.location.pathname + (rest ? `?${rest}` : '') + window.location.hash);
    } catch (_err) { /* keep the link, harmless */ }
    if (this._call || this._isConference) return;
    const station = (this._stations || []).find((st) => st.station_id === target);
    if (!station) {
      caToast(this.shadowRoot, caT('Zurückrufen geht gerade nicht: die Station ist nicht erreichbar.'), 'error');
      return;
    }
    // Camera and microphone need a tap in most browsers: ask instead of dialing
    const old = this.shadowRoot.querySelector('.ca-callback');
    if (old) old.remove();
    const bar = document.createElement('div');
    bar.className = 'ca-callback';
    bar.innerHTML = `
      <span class="ca-callback-text">${caT('{0} zurückrufen?', caEscape(station.name || target))}</span>
      <button class="ca-callback-btn" data-mode="audio" title="${caT('Sprachanruf')}"><ha-icon icon="mdi:phone"></ha-icon></button>
      <button class="ca-callback-btn" data-mode="video" title="${caT('Videoanruf')}"><ha-icon icon="mdi:video"></ha-icon></button>
      <button class="ca-callback-close" title="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
    bar.addEventListener('click', (ev) => {
      const btn = ev.target.closest('button');
      if (!btn) return;
      bar.remove();
      if (btn.dataset.mode) this._startCall(station.station_id, station.name || target, btn.dataset.mode);
    });
    const style = document.createElement('style');
    style.textContent = `
      .ca-callback { position: fixed; left: 50%; bottom: max(16px, env(safe-area-inset-bottom)); transform: translateX(-50%);
        z-index: 20; display: flex; align-items: center; gap: 8px; max-width: calc(100vw - 24px); box-sizing: border-box;
        padding: 8px 8px 8px 16px; border-radius: 28px; background: var(--card-background-color, #fff);
        color: var(--primary-text-color); box-shadow: 0 4px 18px rgba(0,0,0,.25); }
      .ca-callback-text { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; }
      .ca-callback button { width: 44px; height: 44px; flex: none; border: none; border-radius: 50%; cursor: pointer;
        display: flex; align-items: center; justify-content: center; }
      .ca-callback-btn { background: var(--success-color, #43a047); color: #fff; }
      .ca-callback-close { background: transparent; color: var(--secondary-text-color); }`;
    bar.appendChild(style);
    this.shadowRoot.appendChild(bar);
  }

  async _startCall(targetId, targetName, callMode) {
    if (this._call || !this._may('calls')) return;
    if (this._rt?.doorSign?.active) {
      caToast(this.shadowRoot, caT('Beende zuerst das Gespräch an der QR-Klingel.'), 'info');
      return;
    }
    this._initCallModules();
    const tabs = this._rt?.tabs;
    if (tabs && !tabs.leader && !await tabs.take()) return;
    if (this._call) return;
    this._clearMissedCalls(targetId, callMode);
    this._directChat = null;
    if (!this._isDockExpanded && !this._isEngine() && !this._isPreviewMode() && this._rt) {
      this._rt.captureConfig(this._config, true);
      this._rt.uiCards().forEach((c) => { c._tileCollapsedInCall = false; });
    }
    const isRoom = targetId === 'room_partner';
    this._call = {
      peerId: targetId,
      peerName: targetName,
      mode: callMode,
      state: 'calling',
      is_room: isRoom,
    };
    this._chat.activate(targetId);
    this._isChatOpen = false;
    if (isRoom) this._armRoomRingGuard('calling');
    this._updateView();

    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      const isLocalPeer = !isRoom && !caExternalPeer(targetId);
      await this._webrtc.initialize(callMode, dspConfig, 'p2p_default', '', isLocalPeer);
      this._refreshMediaNotice();
      this._noteDeviceFallback();
      const offer = await this._webrtc.createOffer();
      if (isRoom) {
        if (!this._roomClient) throw new Error(caT('Raum-Verbindung nicht aktiv'));
        this._roomClient.sendSignal('OFFER', {
          sdp: offer,
          call_mode: callMode,
          caller_name: this._myLabel || this._stationName,
        });
      } else {
        await this._signaling.sendOffer(targetId, callMode, offer);
      }
    } catch (err) {
      caToast(this.shadowRoot, caT('Anruf konnte nicht aufgebaut werden: {0}', err.message), 'error');
      this._terminateCall();
    }
  }

  _handleIncomingCall(event) {
    const kind = event.is_broadcast || event.is_conference ? 'conference' : 'call';
    const allowed = !this._rt || this._rt.allowsIncoming(kind);
    if (!allowed && (kind === 'conference' || /^(remote_|friend_)/.test(event.caller_id))) {
      // These offers can reach multiple stations. A reject can affect the shared call.
      return;
    }
    if (this._call || this._rt?.doorSign?.active || !allowed) {
      if (event.is_room) {
        this._roomClient?.sendSignal('REJECT', { reason: 'busy' });
      } else if (this._signaling) {
        this._signaling.sendReject(event.caller_id, 'busy').catch(() => {});
      }
      return;
    }

    this._initCallModules();
    if (!this._isDnd && !this._quiet && !this._isContactMuted(event.caller_id)) {
      this._playIncomingRing('call');
    }
    this._directChat = null;
    this._pendingOffer = event.sdp;
    this._call = {
      peerId: event.caller_id,
      peerName: event.caller_name || event.caller_id,
      mode: event.call_mode,
      state: 'ringing',
      is_room: !!event.is_room,
      // Only the offer identifies the caller. A separate doorbell popup can ring concurrently.
      is_doorbell: !event.is_room && !event.is_broadcast && !event.is_conference
        && !caExternalPeer(event.caller_id)
        && (event.source === 'doorbell' || (typeof event.profile_id === 'string' && !!event.profile_id.trim())),
      // Only sent when this user may read the caller's person entity (v2.63.5)
      picture: caLocalImagePath(event.caller_picture),
    };
    this._chat.activate(event.caller_id);
    this._isChatOpen = false;
    if (event.is_room) this._armRoomRingGuard('ringing');
    this._updateView();
  }

  _playIncomingRing(kind) {
    this._audioSynth.playRingChime(caRingtonePref(kind));
    if (this._audioSynth.ringBlocked && this._rt?.uiCards().length === 0) {
      navigator.vibrate?.(200);
    }
  }

  async _acceptCall(withVideo) {
    this._audioSynth.stop();
    if (!this._call || !this._pendingOffer) return;
    if (!this._isDockExpanded && !this._isEngine() && !this._isPreviewMode() && this._rt) {
      this._rt.captureConfig(this._config, true);
      this._rt.uiCards().forEach((c) => { c._tileCollapsedInCall = false; });
    }

    const acceptedMode = withVideo ? 'video' : 'audio';
    this._call.mode = acceptedMode;
    this._call.state = 'connected';
    // The answering side also needs the start time, or its history shows 0 s
    this._callStartTime = Date.now();
    this._updateView();

    try {
      const dspConfig = {
        echoCancellation: this._audioEchoCancellation,
        noiseSuppression: this._audioNoiseSuppression,
        autoGainControl: this._audioAutoGain,
      };
      const isLocalPeer = !this._call.is_room && !caExternalPeer(this._call.peerId);
      await this._webrtc.initialize(acceptedMode, dspConfig, 'p2p_default', '', isLocalPeer);
      this._refreshMediaNotice();
      this._noteDeviceFallback();
      const answer = await this._webrtc.handleOfferAndCreateAnswer(this._pendingOffer, isLocalPeer);
      if (this._call.is_room && this._roomClient) {
        this._roomClient.sendSignal('ANSWER', {
          sdp: answer,
          accepted_mode: acceptedMode,
        });
      } else if (this._signaling) {
        await this._signaling.sendAnswer(this._call.peerId, acceptedMode, answer);
      }

      this._resetTranscriptConsent();
      this._bindMediaElements();
    } catch (err) {
      console.error('[ChatAssistant] Accept error:', err);
      this._terminateCall();
    }
  }

  async _rejectCall() {
    this._audioSynth.stop();
    if (this._call) {
      if (this._call.is_room && this._roomClient) {
        this._roomClient.sendSignal('REJECT', { reason: 'declined' });
      } else if (this._signaling) {
        try {
          await this._signaling.sendReject(this._call.peerId, 'declined');
        } catch (err) {
          console.warn('[ChatAssistant] Reject failed:', err);
        }
      }
    }
    this._terminateCall();
  }

  async _handleCallAnswered(event) {
    if (!this._call) return;
    this._callStartTime = Date.now();
    if (event.callee_id && this._call.peerId === 'all') {
      // Ring-all call: talk to the station that picked up from now on
      this._call.peerId = event.callee_id;
      const picked = (this._stations || []).find((st) => st.station_id === event.callee_id);
      if (picked && picked.name) this._call.peerName = picked.name;
    }
    try {
      await this._webrtc.handleAnswer(event.sdp);
      this._call.state = 'connected';
      this._call.mode = event.accepted_mode;
      this._updateView();
      this._resetTranscriptConsent();
      this._bindMediaElements();
    } catch (err) {
      // Without a working answer the call would hang in "calling" forever
      console.error('[ChatAssistant] Handshake error:', err);
      this._terminateCall();
    }
  }

  _handleCallRejected(event) {
    this._audioSynth.playBusyTone();
    const reason = typeof event.reason === 'string' ? event.reason : '';
    if (this._call) {
      this._addCallHistory(
        this._call.peerName,
        this._call.mode,
        reason === 'no_answer' ? 'no_answer' : 'rejected',
        0,
        this._currentCallSnapshotUrl,
        this._currentCallSnapshot
      );
    }
    caToast(this.shadowRoot, caRejectText(reason), 'info');
    this._terminateCall();
  }

  _mediaNoticeHtml() {
    const issue = this._webrtc && this._webrtc.mediaIssue;
    if (!issue) return '';
    const texts = {
      insecure: caT('🔇 Nur Zuhören: Diese Seite ist ohne HTTPS geöffnet, deshalb gibt der Browser Mikrofon und Kamera nicht frei. Öffne Home Assistant über HTTPS (z. B. die Nabu-Casa-Adresse) oder in der Companion-App.'),
      denied: caT('🔇 Nur Zuhören: Mikrofon und Kamera sind im Browser blockiert. Über das Symbol links in der Adresszeile erlauben und erneut beitreten.'),
      unavailable: caT('🔇 Nur Zuhören: Kein Mikrofon gefunden oder es wird gerade von einer anderen App benutzt.'),
      unsupported: caT('🔇 Nur Zuhören: Dieser Browser unterstützt keinen Mikrofonzugriff.'),
      camera: caT('📷 Kamera nicht verfügbar – du bist nur mit Ton dabei.'),
    };
    return `<div class="media-notice">${caEscape(texts[issue] || texts.unavailable)}</div>`;
  }

  // The call view is drawn before the microphone is asked for: add the
  // notice afterwards without re-rendering the videos
  _refreshMediaNotice() {
    if (this._broadcastSync('_refreshMediaNotice')) return;
    const root = this.shadowRoot;
    if (!root) return;
    const tag = root.querySelector('.stage .e2ee-tag');
    const old = root.querySelector('.media-notice');
    if (old) old.remove();
    const html = this._mediaNoticeHtml();
    if (tag && html) tag.insertAdjacentHTML('afterend', html);
  }

  // The other side hung up, cancelled or lost its connection (v2.11.31)
  _onCallEndedByPeer(event) {
    const call = this._call;
    if (call && !this._isConference) {
      const name = call.peerName || caT('Die Gegenstelle');
      const reason = event && event.reason;
      let text = '';
      if (reason === 'peer_disconnected') text = caT('Verbindung zu {0} verloren.', name);
      else if (call.state === 'connected') text = `${name} hat aufgelegt.`;
      else if (call.state === 'ringing') text = caT('Verpasster Anruf von {0}.', name);
      if (text) caToast(this.shadowRoot, text, reason === 'peer_disconnected' ? 'error' : 'info');
    }
    this._terminateCall(true);
  }

  _terminateCall(endedByPeer = false) {
    clearTimeout(this._roomRingGuard);
    this._stopDictation();
    if (this._isConference) {
      this._leaveConference();
      return;
    }

    this._audioSynth.stop();
    if (this._transcription) this._transcription.stop();
    if (this._call && this._call.is_room) this._saveRoomTranscript(this._call.peerName);

    if (this._call) {
      const duration = this._callStartTime ? Math.round((Date.now() - this._callStartTime) / 1000) : 0;
      const callStatus = this._call.state === 'connected' ? 'connected'
        : (this._call.state === 'calling' ? 'no_answer' : 'missed');
      if (callStatus === 'missed' && this._call.peerId) {
        this._noteMissedCall(this._call.peerId, this._call.mode === 'video' ? 'video' : 'audio');
      } else if (callStatus === 'connected' && this._call.peerId) {
        this._clearMissedCalls(this._call.peerId);
      }
      this._addCallHistory(
        this._call.peerName || caT('Station'),
        this._call.mode,
        // Unanswered: missed when it rang here, "not reached" when we called
        callStatus,
        duration,
        this._currentCallSnapshotUrl,
        this._currentCallSnapshot
      );
    }
    this._callStartTime = 0;

    // Only tell the other side when we hang up, not when it already did
    if (this._call && !endedByPeer) {
      if (this._call.is_room && this._roomClient) {
        this._roomClient.sendSignal('BYE', { reason: 'hangup' });
      } else if (this._signaling) {
        this._signaling.sendCallEnd(this._call.peerId).catch(() => {});
      }
    }
    if (this._webrtc) this._webrtc.close();
    if (this._faceFx) this._faceFx.stop();
    // Chat threads belong to contacts and remain available after a call.
    this._faceEffect = 'none';
    this._isFaceFxOpen = false;
    this._faceFxLoading = false;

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

  // Room-code calls run browser to browser: Home Assistant never sees the
  // lines, so the card hands them over at the end. They then show up under
  // Protokolle with preview and download like every other call (v2.11.56)
  _saveRoomTranscript(partnerName) {
    if (!this._transcription || !this._hass) return;
    const me = this._myLabel || this._stationName || caT('Ich');
    const lines = this._transcription.log.map((l) => ({
      sender: l.sender === 'Ich' ? me : l.sender,
      text: l.text,
      time: l.time,
    }));
    this._transcription.clearLog();
    if (!lines.length) return;
    this._hass.connection.sendMessagePromise({
      type: 'chatassistant/transcript/save_external',
      station_id: this._signaling?._stationId || '',
      partner_name: partnerName || caT('Kumpel'),
      lines,
    }).catch(() => {
      caToast(this.shadowRoot, caT('Das Protokoll des Raum-Anrufs konnte nicht gespeichert werden.'), 'error');
    });
  }

