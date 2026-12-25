  _showMutedSpeakingHint() {
    const box = this.shadowRoot && this.shadowRoot.querySelector('.ca-mute-tags');
    if (!box || box.querySelector('.ca-speak-hint')) return;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'ca-speak-hint';
    btn.innerHTML = `<ha-icon icon="mdi:microphone-off"></ha-icon> ${caT('Du sprichst, bist aber stumm – tippen zum Einschalten')}`;
    btn.onclick = (ev) => {
      ev.stopPropagation();
      btn.remove();
      if (this._isMuted) this._toggleMute();
    };
    box.appendChild(btn);
    setTimeout(() => btn.remove(), 6000);
  }

  _toggleVideo() {
    this._isVideoDisabled = !this._isVideoDisabled;
    if (this._webrtc) this._webrtc.toggleCamera(this._isVideoDisabled);
    if (this._faceFx) this._faceFx.setPaused(this._isVideoDisabled);
    if (this._isVideoDisabled) this._isFaceFxOpen = false;
    this._renderVideoUi();
    this._renderFaceFxUi();
  }

  _renderVideoUi() {
    if (this._broadcastSync('_renderVideoUi')) return;
    this._swapCallButton('btnCamera', this._cameraBtnHtml());
    this._refreshFlipBtn();
  }

  _toggleScreenShare() {
    if (this._call?.state === 'connected' && this._webrtc) {
      const rtc = this._webrtc;
      if (!rtc.screenStream && !rtc.screenSharePending) {
        const hint = caScreenShareHint(rtc.screenShareBlockReason());
        if (hint) {
          caDialog(this._uiRoot(), {
            title: hint[0], message: hint[1], cancelText: '', confirmText: caT('Schließen'),
            wikiPage: caIsGerman() ? 'Einstellungen#3-bildschirmfreigabe-screen_share' : 'Settings#3-screen-sharing-screen_share',
          });
          return;
        }
      }
      rtc.toggleScreenShare().catch(rtc.onScreenShareError);
    }
  }

  _renderScreenShareUi() {
    if (this._broadcastSync('_renderScreenShareUi')) return;
    const root = this.shadowRoot;
    const rtc = this._webrtc;
    caSyncScreenShareButton(root.getElementById('btnScreenShare'), rtc);
    const localVideo = root.getElementById('localVideo');
    if (localVideo) {
      const preview = rtc?.previewStream || null;
      if (localVideo.srcObject !== preview) localVideo.srcObject = preview;
      localVideo.classList.toggle('ca-shared-screen', Boolean(rtc?.screenStream));
    }
    if (this._isConference) {
      for (const [peerId, info] of this._remoteStreams) {
        caSyncRemoteScreen(root.getElementById(`video-${peerId}`), rtc, info.peerName);
      }
    } else {
      caSyncRemoteScreen(root.getElementById('remoteVideo'), rtc, this._call?.peerName);
    }
  }

  _faceFxBtnHtml() {
    const active = this._faceEffect && this._faceEffect !== 'none';
    const label = active ? caT('Gesichtseffekt wechseln oder ausschalten') : caT('Gesichtseffekte (Masken, Geweih, Hüte, Brillen)');
    return `<button class="circle-btn${active ? ' on' : ''}" id="btnFaceFx" title="${label}" aria-label="${label}" aria-pressed="${Boolean(active)}"><ha-icon icon="mdi:emoticon-excited-outline"></ha-icon></button>`;
  }

  _faceFxTrayHtml() {
    return `
      <div class="ca-facefx-tray" id="faceFxTray"${this._isFaceFxOpen ? '' : ' hidden'} role="toolbar" aria-label="${caT('Gesichtseffekte')}">
        ${CA_FACE_EFFECTS.map((fx) => {
          const on = (this._faceEffect || 'none') === fx.id;
          const busy = this._faceFxLoading && on;
          return `<button type="button" class="ca-facefx-pill${on ? ' on' : ''}" data-fx="${fx.id}" title="${this._escape(fx.label)}" aria-pressed="${on}"><span>${busy ? '⏳' : fx.icon}</span><small>${this._escape(fx.label)}</small></button>`;
        }).join('')}
        <button type="button" class="ca-facefx-close" id="btnCloseFaceFx" title="${caT('Schließen')}" aria-label="${caT('Effektleiste schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
      </div>`;
  }

  _toggleFaceFxTray(open = !this._isFaceFxOpen) {
    if (open && this._isVideoDisabled) {
      caToast(this.shadowRoot, caT('Bitte erst die Kamera einschalten.'), 'info', 2500);
      return;
    }
    this._isFaceFxOpen = open;
    if (open) {
      this._moreOpen = false;
    }
    this._renderFaceFxUi();
  }

  async _selectFaceFx(effectId) {
    if (!this._webrtc || !this._faceFx) return;
    const rawTrack = this._webrtc._rawVideoTrack || (this._webrtc._localStream && this._webrtc._localStream.getVideoTracks()[0]);
    if (!rawTrack) {
      caToast(this.shadowRoot, caT('Keine Kamera aktiv.'), 'error');
      return;
    }
    const next = (effectId === this._faceEffect && effectId !== 'none') ? 'none' : effectId;
    this._faceEffect = next;
    this._renderFaceFxUi();
    try {
      const filteredTrack = next === 'none' ? null : await this._faceFx.start(rawTrack, next);
      await this._webrtc.setVideoFilterTrack(filteredTrack);
      this._bindMediaElements();
      if (this._rt) this._rt.syncDock();
    } catch (err) {
      console.warn('[ChatAssistant] FaceFX failed:', err);
      this._faceFx.stop();
      this._faceEffect = 'none';
      await this._webrtc.setVideoFilterTrack(null).catch(() => {});
      caToast(this.shadowRoot, caT('Gesichtseffekt konnte im Browser nicht gestartet werden.'), 'error');
    }
    this._renderFaceFxUi();
  }

  _renderFaceFxUi() {
    if (this._broadcastSync('_renderFaceFxUi')) return;
    const root = this.shadowRoot;
    if (!root) return;
    const more = root.getElementById('actionMore');
    if (more) more.hidden = !this._moreOpen;
    const btnMore = root.getElementById('btnMore');
    if (btnMore) {
      btnMore.outerHTML = this._moreBtnHtml();
      const freshMore = root.getElementById('btnMore');
      if (freshMore) freshMore.onclick = () => this._toggleMore();
    }
    this._swapCallButton('btnFaceFx', this._faceFxBtnHtml());
    const oldTray = root.getElementById('faceFxTray');
    if (oldTray) {
      oldTray.outerHTML = this._faceFxTrayHtml();
      this._bindFaceFxTray();
    }
  }

  _bindFaceFxTray() {
    const tray = this.shadowRoot && this.shadowRoot.getElementById('faceFxTray');
    if (!tray) return;
    tray.querySelectorAll('[data-fx]').forEach((btn) => {
      btn.onclick = () => this._selectFaceFx(btn.dataset.fx);
    });
    const closeBtn = tray.querySelector('#btnCloseFaceFx');
    if (closeBtn) closeBtn.onclick = () => this._toggleFaceFxTray(false);
  }

