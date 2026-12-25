  _muteBtnHtml() {
    const label = this._isMuted ? caT('Mikrofon ist stumm – einschalten (M)') : caT('Mikrofon stummschalten (M)');
    return `<button class="circle-btn ${this._isMuted ? 'off' : ''}" id="btnMute" title="${label}" aria-label="${label}" aria-pressed="${this._isMuted}"><ha-icon icon="mdi:${this._isMuted ? 'microphone-off' : 'microphone'}"></ha-icon></button>`;
  }

  _cameraBtnHtml() {
    const label = this._isVideoDisabled ? caT('Kamera ist aus – einschalten') : caT('Kamera ausschalten');
    return `<button class="circle-btn ${this._isVideoDisabled ? 'off' : ''}" id="btnCamera" title="${label}" aria-label="${label}" aria-pressed="${this._isVideoDisabled}"><ha-icon icon="mdi:${this._isVideoDisabled ? 'video-off' : 'video'}"></ha-icon></button>`;
  }

  // Update the live button in place (keeps its click handler and focus)
  _swapCallButton(id, html) {
    const btn = this.shadowRoot.getElementById(id);
    if (!btn) return;
    const tpl = document.createElement('template');
    tpl.innerHTML = html;
    const fresh = tpl.content.firstElementChild;
    for (const attr of ['class', 'title', 'aria-label', 'aria-pressed']) {
      const value = fresh.getAttribute(attr);
      if (value === null) btn.removeAttribute(attr);
      else btn.setAttribute(attr, value);
    }
    btn.innerHTML = fresh.innerHTML;
  }

  _toggleMute() {
    this._isMuted = !this._isMuted;
    if (this._webrtc) this._webrtc.toggleMicrophone(this._isMuted);
    if (this._transcription) this._transcription.setMuted(this._isMuted);
    this._swapCallButton('btnMute', this._muteBtnHtml());
    this._sendMuteState();
    if (this._isMuted) this._startMuteWatch();
    else this._stopMuteWatch();
    this._renderMuteUi();
  }

  // The others see a muted microphone at once (v2.27.0)
  _sendMuteState() {
    if (!this._call) return;
    const muted = !!this._isMuted;
    if (this._call.is_room && this._roomClient) {
      this._roomClient.sendSignal('MUTE', { muted });
    } else if (this._signaling) {
      this._signaling.sendMuteState(this._isConference ? 'all' : this._call.peerId, muted).catch(() => {});
    }
  }

  _onPeerMuted(event) {
    if (!this._call) return;
    const muted = !!event.muted;
    if (this._isConference) {
      if (!event.sender_id) return;
      this._peerMutes.set(event.sender_id, muted);
    } else {
      this._peerMuted = muted;
    }
    this._renderMuteUi();
  }

  _muteTagsHtml() {
    const peer = this._call ? this._call.peerName : '';
    return `
            <div class="ca-mute-tags" aria-live="polite">
              <div class="ca-mute-tag self" id="selfMuteTag"${this._isMuted ? '' : ' hidden'}><ha-icon icon="mdi:microphone-off"></ha-icon> ${caT('Du bist stumm')}</div>
              ${this._isConference ? '' : `<div class="ca-mute-tag" id="peerMuteTag"${this._peerMuted ? '' : ' hidden'}><ha-icon icon="mdi:microphone-off"></ha-icon> ${caT('{0} ist stumm', this._escape(peer || caT('Gegenüber')))}</div>`}
            </div>`;
  }

  _renderMuteUi() {
    if (this._broadcastSync('_renderMuteUi')) return;
    const root = this.shadowRoot;
    if (!root) return;
    this._swapCallButton('btnMute', this._muteBtnHtml());
    const show = (el, on) => { if (el) el.hidden = !on; };
    show(root.getElementById('selfMuteTag'), this._isMuted);
    show(root.getElementById('selfTileMute'), this._isMuted);
    show(root.getElementById('peerMuteTag'), !!this._peerMuted);
    if (this._isConference) {
      for (const pid of this._remoteStreams.keys()) {
        const tile = root.getElementById(`tile-${pid}`);
        show(tile && tile.querySelector('.ca-tile-mute'), !!this._peerMutes.get(pid));
      }
    }
  }

  // Talking while muted: listen on a copy of the microphone (the muted
  // track itself is silent) and point at the button (v2.27.0)
  _startMuteWatch() {
    this._stopMuteWatch();
    const stream = this._webrtc ? this._webrtc._localStream : null;
    const track = stream ? stream.getAudioTracks()[0] : null;
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!track || !Ctx) return;
    try {
      const probe = track.clone();
      probe.enabled = true;
      const ctx = new Ctx();
      ctx.resume().catch(() => {});
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      ctx.createMediaStreamSource(new MediaStream([probe])).connect(analyser);
      const buf = new Uint8Array(analyser.fftSize);
      let loud = 0;
      const timer = setInterval(() => {
        analyser.getByteTimeDomainData(buf);
        let sum = 0;
        for (const v of buf) { const d = (v - 128) / 128; sum += d * d; }
        loud = Math.sqrt(sum / buf.length) > 0.06 ? loud + 1 : Math.max(0, loud - 1);
        if (loud >= 5 && Date.now() - (this._muteHintAt || 0) > 15000) {
          this._muteHintAt = Date.now();
          loud = 0;
          this._showMutedSpeakingHint();
        }
      }, 200);
      this._muteWatch = { probe, ctx, timer };
    } catch (err) {
      console.warn('[ChatAssistant] Mute watch failed:', err);
    }
  }

  _stopMuteWatch() {
    const watch = this._muteWatch;
    if (!watch) return;
    this._muteWatch = null;
    clearInterval(watch.timer);
    try { watch.probe.stop(); } catch (err) { /* already stopped */ }
    watch.ctx.close().catch(() => {});
  }

  // ---------- Device choice (v2.29.0) ----------
  async _snapshotDevices() {
    const all = [...await caListDevices('audioinput'), ...await caListDevices('videoinput'), ...await caListDevices('audiooutput')];
    const before = this._knownDevices;
    this._knownDevices = new Map(all.map((d) => [`${d.kind}|${d.deviceId}`, d]));
    this._camCount = all.filter((d) => d.kind === 'videoinput').length;
    this._refreshFlipBtn();
    if (!before) return [];
    return all.filter((d) => !before.has(`${d.kind}|${d.deviceId}`));
  }

  async _handleDeviceChange() {
    const added = await this._snapshotDevices();
    if (this._isAudioModalOpen) this._fillDeviceSelects();
    if (!this._call || this._call.state !== 'connected' || !this._webrtc) return;
    const stream = this._webrtc._localStream;
    const mic = stream && stream.getAudioTracks()[0];
    if (mic && mic.readyState === 'ended') {
      // The microphone in use is gone (headset pulled): back to the default one
      try {
        await this._switchDevice('audioinput', '', '', false);
        caToast(this.shadowRoot, caT('Mikrofon getrennt – jetzt das Standard-Mikrofon'), 'info');
      } catch (err) {
        caToast(this.shadowRoot, caT('Kein Mikrofon mehr verfügbar'), 'error');
      }
      return;
    }
    const fresh = added.find((d) => d.kind === 'audioinput' && d.label) || added.find((d) => d.kind === 'videoinput' && d.label && stream && stream.getVideoTracks().length);
    if (fresh) this._offerDevice(fresh);
  }

  _offerDevice(device) {
    const box = this.shadowRoot && this.shadowRoot.querySelector('.ca-mute-tags');
    if (!box) return;
    box.querySelectorAll('.ca-dev-offer').forEach((b) => b.remove());
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'ca-dev-offer';
    const icon = device.kind === 'videoinput' ? 'mdi:webcam' : 'mdi:headset';
    btn.innerHTML = `<ha-icon icon="${icon}"></ha-icon> ${caT('{0} erkannt – wechseln', this._escape(device.label))}`;
    btn.onclick = async (ev) => {
      ev.stopPropagation();
      btn.remove();
      await this._switchDevice(device.kind, device.deviceId, device.label);
    };
    box.appendChild(btn);
    setTimeout(() => btn.remove(), 10000);
  }

  /** Switch during a call; the choice becomes the default of this device. */
  async _switchDevice(kind, deviceId, label = '', remember = true) {
    if (kind === 'audiooutput') {
      if (remember) caSetDevicePref(kind, deviceId, label);
      this._applySink();
      return;
    }
    if (!this._webrtc) return;
    try {
      const ok = await this._webrtc.switchDevice(kind, deviceId);
      if (!ok) return;
    } catch (err) {
      console.warn('[ChatAssistant] Device switch failed:', err);
      caToast(this.shadowRoot, caT('{0} lässt sich nicht öffnen{1}', CA_DEV_NAMES[kind], err && err.name === 'NotReadableError' ? caT(' (von einer anderen App belegt?)') : ''), 'error');
      return;
    }
    if (remember) caSetDevicePref(kind, deviceId, label);
    const localVideo = this.shadowRoot.getElementById('localVideo');
    if (localVideo && this._webrtc.previewStream) {
      localVideo.srcObject = this._webrtc.previewStream;
      localVideo.play().catch(() => {});
    }
    if (kind === 'audioinput') {
      if (this._transcription && this._transcription._running) this._startTranscription();
      if (this._isMuted) this._startMuteWatch();
    }
    if (label) caToast(this.shadowRoot, `${CA_DEV_NAMES[kind]}: ${label}`, 'info');
  }

  /** Remote sound to the chosen speaker or headset (Chrome, Edge, Firefox). */
  _applySink() {
    const sink = caDevicePref('audiooutput');
    if (!this.shadowRoot) return;
    this.shadowRoot.querySelectorAll('video:not(#localVideo), audio').forEach((el) => {
      if (el.setSinkId && el.sinkId !== sink) el.setSinkId(sink).catch(() => {});
      if (el._caDisplaySound) caSyncDisplaySound(el);
    });
  }

  _noteDeviceFallback() {
    // Permission is there now: real camera count for the flip button
    this._snapshotDevices();
    const missing = this._webrtc && this._webrtc.deviceFallback;
    if (missing && missing.length) {
      caToast(this.shadowRoot, caT('{0} nicht angeschlossen – Standardgerät wird benutzt', missing.join(caT(' und '))), 'info', 8000);
    }
  }

  _moreBtnHtml() {
    const label = this._moreOpen ? caT('Weitere Knöpfe schließen') : caT('Weitere Knöpfe');
    return `<button class="circle-btn${this._moreOpen ? ' on' : ''}" id="btnMore" title="${label}" aria-label="${label}" aria-expanded="${!!this._moreOpen}" aria-controls="actionMore"><ha-icon icon="mdi:${this._moreOpen ? 'close' : 'dots-horizontal'}"></ha-icon></button>`;
  }

  _toggleMore(open = !this._moreOpen) {
    this._moreOpen = open;
    const root = this.shadowRoot;
    const row = root.getElementById('actionMore');
    const btn = root.getElementById('btnMore');
    if (row) row.hidden = !open;
    if (btn) btn.outerHTML = this._moreBtnHtml();
    const fresh = root.getElementById('btnMore');
    if (fresh) { fresh.onclick = () => this._toggleMore(); fresh.focus(); }
  }

  /**
   * Front/rear camera (v2.30.0). Shown only where there is a second camera:
   * phones and tablets, or a computer with two cameras.
   */
  _canFlipCamera() {
    if (typeof this._camCount === 'number' && this._camCount > 0) return this._camCount > 1;
    return caIsMobileDevice();
  }

  _flipBtnHtml() {
    return `<button class="circle-btn" id="btnFlipCamera" title="${caT('Kamera wechseln (vorne/hinten)')}" aria-label="${caT('Kamera wechseln (vorne/hinten)')}"${this._canFlipCamera() && !this._isVideoDisabled ? '' : ' hidden'}><ha-icon icon="mdi:camera-flip-outline"></ha-icon></button>`;
  }

  _refreshFlipBtn() {
    const btn = this.shadowRoot && this.shadowRoot.getElementById('btnFlipCamera');
    if (btn) btn.hidden = !this._canFlipCamera() || this._isVideoDisabled;
  }

  async _flipCamera() {
    if (!this._webrtc || this._flipping) return;
    this._flipping = true;
    try {
      const facing = await this._webrtc.flipCamera();
      if (!facing) return;
      const localVideo = this.shadowRoot.getElementById('localVideo');
      if (localVideo && this._webrtc.previewStream) {
        localVideo.srcObject = this._webrtc.previewStream;
        localVideo.play().catch(() => {});
      }
      if (localVideo) localVideo.classList.toggle('rear', facing === 'environment');
      caToast(this.shadowRoot, facing === 'environment' ? caT('Rückkamera') : facing === 'user' ? caT('Frontkamera') : caT('Kamera gewechselt'), 'info', 1800);
    } catch (err) {
      console.warn('[ChatAssistant] Camera flip failed:', err);
      caToast(this.shadowRoot, caT('Kamera lässt sich nicht wechseln'), 'error');
    } finally {
      this._flipping = false;
    }
  }

  _devBtnHtml() {
    return `<button class="circle-btn" id="btnDevices" title="${caT('Mikrofon, Kamera, Lautsprecher wechseln')}" aria-label="${caT('Mikrofon, Kamera, Lautsprecher wechseln')}" aria-haspopup="true"><ha-icon icon="mdi:tune-variant"></ha-icon></button>`;
  }

  async _toggleDeviceMenu() {
    const root = this.shadowRoot;
    const open = root.querySelector('.ca-dev-menu');
    if (open) { open.remove(); return; }
    const stage = root.querySelector('.stage');
    if (!stage || !this._webrtc) return;
    const stream = this._webrtc._localStream;
    const kinds = ['audioinput'];
    if (stream && stream.getVideoTracks().length) kinds.push('videoinput');
    if ('setSinkId' in HTMLMediaElement.prototype) kinds.push('audiooutput');
    const menu = document.createElement('div');
    menu.className = 'ca-dev-menu';
    menu.setAttribute('role', 'menu');
    let html = '';
    for (const kind of kinds) {
      const list = await caListDevices(kind);
      let current = kind === 'audiooutput' ? caDevicePref(kind) : this._webrtc.currentDevice(kind);
      if (current && !list.some((d) => d.deviceId === current)) {
        // "default" alias: mark the real device behind it (same groupId)
        const all = await navigator.mediaDevices.enumerateDevices().catch(() => []);
        const alias = all.find((d) => d.kind === kind && d.deviceId === current);
        const real = alias && alias.groupId && list.find((d) => d.groupId === alias.groupId);
        if (real) current = real.deviceId;
      }
      const items = kind === 'audiooutput' ? [{ deviceId: '', label: caT('Standard des Systems'), kind }, ...list] : list;
      if (!items.length) continue;
      html += `<div class="ca-dev-head">${CA_DEV_NAMES[kind]}</div>`;
      html += items.map((d, i) => {
        const on = d.deviceId === current;
        return `<button type="button" role="menuitemradio" aria-checked="${on}" class="ca-dev-item${on ? ' on' : ''}" data-kind="${kind}" data-id="${this._escape(d.deviceId)}" data-label="${this._escape(d.label || '')}"><ha-icon icon="${on ? 'mdi:check' : 'mdi:blank'}"></ha-icon><span>${this._escape(d.deviceId ? caDeviceLabel(d, kind === 'audiooutput' ? i - 1 : i) : d.label)}</span></button>`;
      }).join('');
    }
    menu.innerHTML = html || `<div class="ca-dev-head">${caT('Keine Geräte gefunden')}</div>`;
    menu.querySelectorAll('.ca-dev-item').forEach((btn) => {
      btn.onclick = async (ev) => {
        ev.stopPropagation();
        menu.remove();
        await this._switchDevice(btn.dataset.kind, btn.dataset.id, btn.dataset.label);
      };
    });
    stage.appendChild(menu);
    // Sit above the highest visible button row (the "more" row can be open,
    // and wraps on narrow screens) instead of a fixed height (v2.61.2)
    const bars = [...stage.querySelectorAll('.action-bar, .action-more')].filter((b) => !b.hidden && b.offsetParent);
    if (bars.length) {
      const sr = stage.getBoundingClientRect();
      const top = Math.min(...bars.map((b) => b.getBoundingClientRect().top));
      menu.style.bottom = `${Math.max(8, Math.round(sr.bottom - top + 8))}px`;
      menu.style.maxHeight = `${Math.max(120, Math.round(top - sr.top - 16))}px`;
    }
    const first = menu.querySelector('.ca-dev-item.on') || menu.querySelector('.ca-dev-item');
    if (first) first.focus();
    // Fade the bottom edge while more entries are below
    const fade = () => menu.classList.toggle('more', menu.scrollTop + menu.clientHeight < menu.scrollHeight - 4);
    menu.addEventListener('scroll', fade, { passive: true });
    requestAnimationFrame(fade);
    // Tap elsewhere or Escape closes it
    const close = () => { menu.remove(); root.removeEventListener('click', close); };
    setTimeout(() => root.addEventListener('click', close), 0);
    menu.addEventListener('click', (ev) => ev.stopPropagation());
    menu.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') { close(); const b = root.getElementById('btnDevices'); if (b) b.focus(); } });
  }

  // Device lists in "Mikrofon & Ton"
  async _fillDeviceSelects() {
    const root = this.shadowRoot;
    let anyLabel = false;
    for (const [kind, id] of [['audioinput', 'selMic'], ['videoinput', 'selCam'], ['audiooutput', 'selOut']]) {
      const sel = root.getElementById(id);
      if (!sel) continue;
      const list = await caListDevices(kind);
      if (list.some((d) => d.label)) anyLabel = true;
      const pref = sel.dataset.touched ? sel.value : (await caResolveDevice(kind)).id;
      const saved = caDevicePref(kind);
      const missing = saved && !list.some((d) => d.deviceId === pref) && list.some((d) => d.label);
      sel.innerHTML = `<option value="">${caT('Standard des Systems')}</option>`
        + list.map((d, i) => `<option value="${this._escape(d.deviceId)}"${d.deviceId === pref ? ' selected' : ''}>${this._escape(caDeviceLabel(d, i))}</option>`).join('')
        + (missing ? `<option value="${this._escape(saved)}" selected>${this._escape(safeGetStorage(`${CA_DEV_KEYS[kind]}_label`, '') || caT('Gespeichertes Gerät'))} ${caT('(nicht angeschlossen)')}</option>` : '');
    }
    const hint = root.getElementById('devLabelHint');
    if (hint) hint.hidden = anyLabel;
    const outRow = root.getElementById('devOutRow');
    if (outRow && !('setSinkId' in HTMLMediaElement.prototype)) outRow.hidden = true;
  }

  async _startDevicePreview() {
    this._stopDevicePreview();
    const gen = (this._devPreviewGen = (this._devPreviewGen || 0) + 1);
    const root = this.shadowRoot;
    const mic = root.getElementById('selMic');
    const cam = root.getElementById('selCam');
    const status = root.getElementById('devPreviewStatus');
    // iOS startet einen AudioContext nur im Tipp selbst; nach dem await bliebe er
    // „suspended“ und der Pegel stünde still (v2.75.8).
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const ctx = Ctx ? new Ctx() : null;
    ctx?.resume?.().catch(() => {});
    try {
      const stream = await caCapture({
        audio: mic && mic.value ? { deviceId: { exact: mic.value } } : true,
        video: cam && cam.value ? { deviceId: { exact: cam.value } } : { facingMode: 'user' },
      }).catch(() => caCapture({ audio: mic && mic.value ? { deviceId: { exact: mic.value } } : true }));
      // Saved, closed or restarted meanwhile: drop this stream
      if (gen !== this._devPreviewGen || !this._isAudioModalOpen) {
        stream.getTracks().forEach((t) => t.stop());
        ctx?.close().catch(() => {});
        return;
      }
      if (!ctx) throw new Error('AudioContext');
      const video = root.getElementById('devPreviewVideo');
      if (video) { video.srcObject = stream; video.hidden = !stream.getVideoTracks().length; video.play().catch(() => {}); }
      if (ctx.state !== 'running') await ctx.resume().catch(() => {});
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      ctx.createMediaStreamSource(stream).connect(analyser);
      // Safari zieht den Graphen nur bis zum Ausgang durch: stumm anschließen.
      const mute = ctx.createGain();
      mute.gain.value = 0;
      analyser.connect(mute).connect(ctx.destination);
      const buf = new Uint8Array(analyser.fftSize);
      const timer = setInterval(() => {
        analyser.getByteTimeDomainData(buf);
        let peak = 0;
        for (const v of buf) peak = Math.max(peak, Math.abs(v - 128) / 128);
        const bar = root.getElementById('devLevel');
        if (bar) bar.style.width = `${Math.min(100, Math.round(peak * 160))}%`;
      }, 80);
      this._devPreview = { stream, ctx, timer };
      if (status) status.textContent = caT('Sprich etwas – der Balken zeigt den Pegel.');
      const btn = root.getElementById('btnDevPreview');
      if (btn) btn.innerHTML = `<ha-icon icon="mdi:stop"></ha-icon> ${caT('Vorschau beenden')}`;
      this._fillDeviceSelects(); // names show up after the first permission
    } catch (err) {
      ctx?.close().catch(() => {});
      if (status) status.textContent = window.isSecureContext === false
        ? caT('Ohne HTTPS gibt der Browser Mikrofon und Kamera nicht frei.')
        : caT('Gerät lässt sich nicht öffnen: {0}', (err && err.message) || err);
    }
  }

  _stopDevicePreview() {
    this._devPreviewGen = (this._devPreviewGen || 0) + 1;
    const p = this._devPreview;
    if (!p) return;
    this._devPreview = null;
    clearInterval(p.timer);
    p.stream.getTracks().forEach((t) => t.stop());
    p.ctx.close().catch(() => {});
    const root = this.shadowRoot;
    const btn = root && root.getElementById('btnDevPreview');
    if (btn) btn.innerHTML = `<ha-icon icon="mdi:play"></ha-icon> ${caT('Vorschau')}`;
    const bar = root && root.getElementById('devLevel');
    if (bar) bar.style.width = '0%';
  }

