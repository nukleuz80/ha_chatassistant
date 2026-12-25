  _conferenceCountLabel() {
    const count = this._remoteStreams.size + 1;
    return count === 1 ? caT('(1 Station)') : caT('({0} Stationen)', count);
  }

  _confTileHtml(pid, info) {
    const localMuted = Boolean(this._peerLocalMuted && this._peerLocalMuted.get(pid));
    const vol = this._peerVolumes && this._peerVolumes.has(pid) ? this._peerVolumes.get(pid) : 1;
    const volPct = Math.round((localMuted ? 0 : vol) * 100);
    return `
                <div class="conf-tile" id="tile-${this._escape(pid)}">
                  <video class="conf-video" id="video-${this._escape(pid)}" autoplay playsinline></video>
                  <div class="ca-screen-share-status" role="status"></div>
                  <div class="conf-tile-badge"><ha-icon class="ca-i" icon="mdi:account"></ha-icon> ${this._escape(info.peerName || pid)}${caVersionChip(this._peerVersionCompat(pid))}<ha-icon class="ca-i ca-tile-mute" icon="mdi:microphone-off"${this._peerMutes.get(pid) ? '' : ' hidden'} title="${caT('Stumm')}"></ha-icon></div>
                  <div class="conf-tile-audio" data-pid="${this._escape(pid)}">
                    <button type="button" class="conf-tile-vol-btn" data-pid="${this._escape(pid)}" title="${localMuted ? caT('Für mich laut schalten') : caT('Für mich stummschalten')}" aria-label="${caT('Teilnehmer stummschalten')}"><ha-icon icon="mdi:${localMuted ? 'volume-off' : 'volume-high'}"></ha-icon></button>
                    <input type="range" class="conf-tile-slider" data-pid="${this._escape(pid)}" min="0" max="100" value="${volPct}" aria-label="${caT('Lautstärke für {0}', this._escape(info.peerName || pid))}" />
                  </div>
                </div>`;
  }

  _bindConfTileAudio(peerId) {
    const tile = this.shadowRoot.getElementById(`tile-${peerId}`);
    if (!tile) return;
    const btn = tile.querySelector('.conf-tile-vol-btn');
    const slider = tile.querySelector('.conf-tile-slider');
    const apply = () => {
      const videoEl = this.shadowRoot.getElementById(`video-${peerId}`);
      const muted = Boolean(this._peerLocalMuted.get(peerId));
      const vol = this._peerVolumes.has(peerId) ? this._peerVolumes.get(peerId) : 1;
      if (videoEl) {
        videoEl.muted = muted;
        try { videoEl.volume = Math.max(0, Math.min(1, vol)); } catch (_e) { /* iOS locks volume */ }
      }
      if (btn) {
        btn.title = muted ? caT('Für mich laut schalten') : caT('Für mich stummschalten');
        const ic = btn.querySelector('ha-icon');
        if (ic) ic.setAttribute('icon', muted ? 'mdi:volume-off' : 'mdi:volume-high');
      }
      if (slider) slider.value = String(Math.round((muted ? 0 : vol) * 100));
    };
    if (btn) {
      btn.onclick = (e) => {
        e.stopPropagation();
        this._peerLocalMuted.set(peerId, !this._peerLocalMuted.get(peerId));
        apply();
      };
    }
    if (slider) {
      slider.oninput = (e) => {
        e.stopPropagation();
        const v = Math.max(0, Math.min(1, Number(slider.value) / 100));
        this._peerVolumes.set(peerId, v);
        this._peerLocalMuted.set(peerId, v === 0);
        apply();
      };
    }
    apply();
  }

  // Add/remove only the tiles that changed, so a peer joining or leaving
  // does not close the chat or restart every video (v2.11.39)
  _syncConferenceGrid() {
    if (this._broadcastSync('_syncConferenceGrid')) return;
    const grid = this.shadowRoot.getElementById('conferenceGrid');
    if (!grid) {
      this._updateView();
      this._bindMediaElements();
      return;
    }
    grid.querySelectorAll('.conf-tile:not(.conf-local-tile)').forEach((tile) => {
      if (!this._remoteStreams.has(tile.id.slice(5))) tile.remove();
    });
    this._remoteStreams.forEach((info, pid) => {
      if (this.shadowRoot.getElementById(`tile-${pid}`)) return;
      // Not through a <template>: its content lives in an inert document,
      // and iOS WebKit decodes such a video but never paints it (v2.11.46)
      grid.insertAdjacentHTML('beforeend', this._confTileHtml(pid, info).trim());
    });
    this._remoteStreams.forEach((info, pid) => this._scheduleVideoCheck(pid));
    grid.className = `conference-grid count-${Math.min(this._remoteStreams.size + 1, 6)}`;
    const count = this.shadowRoot.getElementById('confCount');
    if (count) count.textContent = this._conferenceCountLabel();
    this._bindMediaElements();
  }

  _onRemoteStream(arg1, arg2, arg3) {
    let peerId, stream, peerName;
    if (arg2) {
      peerId = arg1;
      stream = arg2;
      peerName = arg3;
    } else {
      peerId = this._call ? this._call.peerId : 'p2p_default';
      stream = arg1;
      peerName = this._call ? this._call.peerName : '';
    }
    if (this._isConference) {
      this._remoteStreams.set(peerId, { stream, peerName: peerName || peerId });
      if (this._confPeers) this._confPeers.add(peerName || peerId);
      this._syncConferenceGrid();
      if (this._isMuted) this._sendMuteState();
      this._scheduleVideoCheck(peerId);
    } else {
      this._remoteStream = stream;
      this._bindMediaElements();
    }
  }

  _bindMediaElements() {
    if (this._broadcastSync('_bindMediaElements')) return;
    this._applySink();
    if (this._isConference) {
      this._remoteStreams.forEach((info, peerId) => {
        const videoEl = this.shadowRoot.getElementById(`video-${peerId}`);
        if (videoEl && info.stream && videoEl.srcObject !== info.stream) {
          videoEl.srcObject = info.stream;
        }
        this._bindConfTileAudio(peerId);
        if (videoEl && info.stream) this._ensurePlaying(videoEl);
      });
      this._renderScreenShareUi();
      return;
    }

    const remoteVideo = this.shadowRoot.getElementById('remoteVideo');

    if (remoteVideo && this._remoteStream) {
      if (remoteVideo.srcObject !== this._remoteStream) remoteVideo.srcObject = this._remoteStream;
      this._ensurePlaying(remoteVideo);
      if (this._autoSnapshotOnCall && this._call && this._call.mode === 'video' && !this._currentCallSnapshot) {
        remoteVideo.onplaying = () => {
          setTimeout(() => {
            if (this._call && !this._currentCallSnapshot && remoteVideo.videoWidth > 0) {
              this._captureAndSaveSnapshot(remoteVideo, 'auto');
            }
          }, 1200);
        };
      }
    }
    this._renderScreenShareUi();
  }

  // iOS (Safari and the Companion app) refuses autoplay with sound:
  // the remote video then stays on its first black frame while the own,
  // muted picture runs. Start it muted and offer a tap for the sound (v2.11.43)
  _ensurePlaying(videoEl) {
    if (!videoEl || !videoEl.paused || videoEl._caPlayPending) return;
    videoEl._caPlayPending = true;
    const done = () => { videoEl._caPlayPending = false; };
    const p = videoEl.play();
    if (!p || typeof p.then !== 'function') { done(); return; }
    p.then(done).catch((err) => {
      if (!err || err.name !== 'NotAllowedError') { done(); return; }
      videoEl.muted = true;
      videoEl.play().then(() => {
        done();
        this._showUnmuteHint(videoEl);
      }).catch((err2) => {
        done();
        console.warn('[ChatAssistant] Remote video blocked:', err2);
        this._showUnmuteHint(videoEl);
      });
    });
  }

  // A remote tile that stays black: say so in the tile and write what the
  // browser actually receives to the HA log for debugging (v2.11.44)
  _scheduleVideoCheck(peerId, delay = 7000) {
    if (!this._videoChecks) this._videoChecks = new Set();
    if (this._videoChecks.has(peerId)) return;
    this._videoChecks.add(peerId);
    setTimeout(() => this._videoChecks.delete(peerId), delay + 100);
    setTimeout(() => this._checkRemoteVideo(peerId).catch((err) =>
      console.warn('[ChatAssistant] Video check failed:', err)), delay);
  }

  async _checkRemoteVideo(peerId, round = 0) {
    if (!this._isConference || !this._remoteStreams.has(peerId)) return;
    const videoEl = this.shadowRoot.getElementById(`video-${peerId}`);
    if (!videoEl) return;
    if (videoEl.videoWidth > 0 && !videoEl.paused) {
      const old = videoEl.parentElement.querySelector('.conf-diag');
      if (old) old.remove();
      return;
    }
    const info = this._remoteStreams.get(peerId) || {};
    const peer = this._webrtc && this._webrtc._peers.get(peerId);
    // A station without camera (or listen-only) negotiates video as sendonly
    // from our side: no picture is expected, so no overlay and no log warning
    // (v2.62.1, seen with a PC without camera)
    if (peer && peer.pc.signalingState === 'stable') {
      const receivesVideo = peer.pc.getTransceivers().some((t) => {
        const dir = t.currentDirection || t.direction;
        return t.receiver.track && t.receiver.track.kind === 'video'
          && (dir === 'recvonly' || dir === 'sendrecv');
      });
      if (!receivesVideo) {
        const old = videoEl.parentElement.querySelector('.conf-diag');
        if (old) old.remove();
        return;
      }
    }
    const diag = {
      version: CA_VERSION,
      videoSize: `${videoEl.videoWidth}x${videoEl.videoHeight}`,
      ua: navigator.userAgent,
      peer: info.peerName || peerId,
      hasStream: !!info.stream,
      tracks: info.stream ? info.stream.getTracks().map((t) =>
        `${t.kind}:${t.readyState}${t.muted ? ':muted' : ''}${t.enabled ? '' : ':disabled'}`) : [],
      srcObject: !!videoEl.srcObject,
      paused: videoEl.paused,
      readyState: videoEl.readyState,
      conn: peer ? peer.pc.connectionState : 'no-peer',
      ice: peer ? peer.pc.iceConnectionState : '',
      signaling: peer ? peer.pc.signalingState : '',
      transceivers: peer ? peer.pc.getTransceivers().map((t) =>
        `${t.receiver.track ? t.receiver.track.kind : '?'}:${t.currentDirection || t.direction}`) : [],
    };
    if (peer) {
      try {
        const stats = await peer.pc.getStats();
        const codecs = {};
        stats.forEach((r) => { if (r.type === 'codec') codecs[r.id] = r.mimeType; });
        stats.forEach((r) => {
          if (r.type === 'inbound-rtp' && (r.kind || r.mediaType) === 'video') {
            diag.inVideo = {
              bytes: r.bytesReceived, packets: r.packetsReceived,
              decoded: r.framesDecoded, dropped: r.framesDropped,
              codec: codecs[r.codecId] || '', w: r.frameWidth, h: r.frameHeight,
            };
          }
          if (r.type === 'outbound-rtp' && (r.kind || r.mediaType) === 'video') {
            diag.outVideoBytes = r.bytesSent;
          }
        });
      } catch (e) {
        diag.statsError = String(e);
      }
    }
    // Shown in the tile itself: the log write needs an admin user
    const tile = videoEl.parentElement;
    if (tile) {
      let el = tile.querySelector('.conf-diag');
      if (!el) {
        el = document.createElement('div');
        el.className = 'conf-diag';
        tile.appendChild(el);
      }
      const iv = diag.inVideo || {};
      const head = videoEl.videoWidth > 0
        ? caT('Bild {0} wird geliefert', diag.videoSize)
        : (iv.bytes > 0 ? caT('Bild kommt an, wird aber nicht angezeigt') : caT('Kein Bild von dieser Station empfangen'));
      el.textContent = `${head}\nv${diag.version} · ${diag.conn}/${diag.ice} · ${caT('Stream {0}', diag.hasStream ? caT('ja') : caT('nein'))}`
        + caT(' · Spuren {0} · Video ein: {1} B, {2} Bilder', diag.tracks.join(', ') || '–', iv.bytes || 0, iv.decoded || 0)
        + ` ${iv.codec || ''} ${iv.w ? `${iv.w}x${iv.h}` : ''}` + caT(' · aus: {0} B', diag.outVideoBytes || 0)
        + ` · ${diag.paused ? caT('pausiert') : caT('läuft')} rs${diag.readyState} · ${diag.transceivers.join(', ')}`;
    }
    // Look again: the numbers show whether data keeps coming
    if (round < 3) {
      setTimeout(() => this._checkRemoteVideo(peerId, round + 1).catch(() => {}), 7000);
    }
    if (round > 0) return;
    console.warn('[ChatAssistant] Remote video check:', diag);
    if (this._hass) {
      this._hass.callService('system_log', 'write', {
        message: `ChatAssistant: remote video check ${JSON.stringify(diag)}`,
        level: 'warning',
        logger: 'custom_components.chatassistant.card',
      }).catch(() => {});
    }
    if (videoEl.paused) this._ensurePlaying(videoEl);
  }

  _showUnmuteHint(videoEl) {
    const tile = videoEl.parentElement;
    if (!tile || tile.querySelector('.ca-unmute')) return;
    const btn = document.createElement('button');
    btn.className = 'ca-unmute';
    btn.type = 'button';
    btn.innerHTML = `<ha-icon icon="mdi:volume-high"></ha-icon> ${caT('Tippen für Ton')}`;
    btn.onclick = (ev) => {
      ev.stopPropagation();
      // One tap is a user gesture: unmute every remote video at once
      this.shadowRoot.querySelectorAll('video:not(#localVideo)').forEach((v) => {
        v.muted = false;
        v.play().catch(() => {});
      });
      this.shadowRoot.querySelectorAll('.ca-unmute').forEach((b) => b.remove());
    };
    tile.appendChild(btn);
  }

