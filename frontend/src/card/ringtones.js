  // Ringtones in "Mikrofon & Ton" (v2.34.0)
  async _loadRingtones(force = false) {
    if (this._ringtones && !force) return this._ringtones;
    try {
      const res = await this._hass.connection.sendMessagePromise({ type: 'chatassistant/ringtones/list' });
      this._ringtones = res.tones || [];
    } catch (err) {
      this._ringtones = this._ringtones || [];
    }
    return this._ringtones;
  }

  _ringOptionsHtml(selected) {
    const own = this._ringtones || [];
    const opt = (value, label) => `<option value="${caEscape(value)}"${value === selected ? ' selected' : ''}>${caEscape(label)}</option>`;
    let html = `<optgroup label="Eingebaut">${Object.entries(CA_RING_PATTERNS).map(([id, def]) => opt(id, def.name)).join('')}</optgroup>`;
    if (own.length) html += `<optgroup label="${caT('Eigene')}">${own.map((t) => opt(`custom:${t.id}`, t.name)).join('')}</optgroup>`;
    if (selected.startsWith('custom:') && !own.some((t) => `custom:${t.id}` === selected)) {
      html = opt(selected, caT('Gelöschter Ton (klingelt klassisch)')) + html;
    }
    return html;
  }

  _fillRingtones() {
    const root = this.shadowRoot;
    for (const [id, kind] of [['selRingCall', 'call'], ['selRingPhone', 'phone']]) {
      const sel = root.getElementById(id);
      if (sel) sel.innerHTML = this._ringOptionsHtml(caRingtonePref(kind));
    }
    const list = root.getElementById('ringList');
    if (!list) return;
    const own = this._ringtones || [];
    list.innerHTML = own.length
      ? own.map((t) => `<div class="ca-ring-item"><span title="${caEscape(t.name)}">${caEscape(t.name)}</span>`
          + `<button type="button" class="ca-ring-play" data-ring-try="custom:${caEscape(t.id)}" title="${caT('Probehören')}" aria-label="${caT('{0} probehören', caEscape(t.name))}"><ha-icon icon="mdi:play"></ha-icon></button>`
          + (t.can_delete ? `<button type="button" class="ca-ring-play ca-ring-del" data-ring-del="${caEscape(t.id)}" title="${caT('Löschen')}" aria-label="${caT('{0} löschen', caEscape(t.name))}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>` : '<span></span>')
          + '</div>').join('')
      : `<div class="ca-ring-empty">${caT('Noch keine eigenen Töne.')}</div>`;
  }

  _stopRingPreview() {
    if (this._ringPreviewTimer) clearTimeout(this._ringPreviewTimer);
    this._ringPreviewTimer = null;
    // A real ring that started meanwhile keeps ringing
    if (this._ringPreview && this._audioSynth._ringToken === this._ringPreviewToken) this._audioSynth.stop();
    this._ringPreview = null;
    const root = this.shadowRoot;
    if (root) root.querySelectorAll('.ca-ring-play.playing').forEach((b) => {
      b.classList.remove('playing');
      b.innerHTML = '<ha-icon icon="mdi:play"></ha-icon>';
    });
  }

  _previewRing(tone, btn) {
    const same = this._ringPreview === tone;
    this._stopRingPreview();
    if (same || this._call || this._phoneRinging) return;
    this._ringPreview = tone;
    this._audioSynth.playRingChime(tone);
    this._ringPreviewToken = this._audioSynth._ringToken;
    if (btn) {
      btn.classList.add('playing');
      btn.innerHTML = '<ha-icon icon="mdi:stop"></ha-icon>';
    }
    this._ringPreviewTimer = setTimeout(() => this._stopRingPreview(), 6000);
  }

  _bindRingtones() {
    const root = this.shadowRoot;
    this._fillRingtones();
    this._loadRingtones().then(() => this._fillRingtones());
    for (const [id, kind] of [['selRingCall', 'call'], ['selRingPhone', 'phone']]) {
      const sel = root.getElementById(id);
      if (sel) sel.onchange = () => {
        safeSetStorage(CA_RING_KEYS[kind], sel.value === 'classic' ? '' : sel.value);
        this._previewRing(sel.value, sel.parentElement.querySelector('.ca-ring-play'));
      };
    }
    const box = root.querySelector('.ca-ring-box');
    if (!box) return;
    box.onclick = async (ev) => {
      const btn = ev.target.closest('button');
      if (!btn) return;
      if (btn.dataset.ringPlay) {
        ev.preventDefault();
        const sel = root.getElementById(btn.dataset.ringPlay);
        if (sel) this._previewRing(sel.value, btn);
      } else if (btn.dataset.ringTry) {
        this._previewRing(btn.dataset.ringTry, btn);
      } else if (btn.dataset.ringDel) {
        const tone = (this._ringtones || []).find((t) => t.id === btn.dataset.ringDel);
        const ok = await caDialog(root, {
          title: caT('Klingelton löschen?'),
          message: caT('„{0}“ verschwindet auf allen Geräten. Wo er gewählt ist, klingelt es danach klassisch.', tone ? tone.name : caT('Ton')),
          confirmText: caT('Löschen'),
          danger: true,
        });
        if (!ok) return;
        this._stopRingPreview();
        try {
          await this._hass.connection.sendMessagePromise({ type: 'chatassistant/ringtones/delete', tone_id: btn.dataset.ringDel });
        } catch (err) {
          const st = root.getElementById('ringStatus');
          if (st) st.textContent = caT('Löschen fehlgeschlagen: {0}', err.message || err.code || err);
        }
        await this._loadRingtones(true);
        this._fillRingtones();
      } else if (btn.id === 'btnRingUpload') {
        const input = root.getElementById('ringFile');
        if (input) input.click();
      }
    };
    const input = root.getElementById('ringFile');
    if (input) input.onchange = () => {
      const file = input.files && input.files[0];
      input.value = '';
      if (file) this._uploadRingtone(file);
    };
  }

  async _uploadRingtone(file) {
    const root = this.shadowRoot;
    const status = root.getElementById('ringStatus');
    const say = (text) => { if (status) status.textContent = text; };
    if (file.size > 3 * 1024 * 1024) {
      say(caT('Die Datei ist größer als 3 MB. Kürze den Ton oder wähle eine kleinere Datei.'));
      return;
    }
    say(caT('„{0}“ wird hochgeladen …', file.name));
    const form = new FormData();
    form.append('file', file, file.name);
    form.append('name', file.name);
    try {
      const resp = await this._hass.fetchWithAuth('/api/chatassistant/ringtones', { method: 'POST', body: form });
      const body = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const why = { 413: caT('Die Datei ist zu groß (höchstens 3 MB).'), 415: caT('Dieses Format kennt der Browser nicht. Nimm MP3, M4A, WAV, OGG oder FLAC.'), 409: body.message === 'full' ? caT('Es sind schon 40 eigene Töne gespeichert. Lösche erst einen.') : caT('Die Datei passt nicht.') }[resp.status];
        say(why || caT('Hochladen fehlgeschlagen ({0}).', resp.status));
        return;
      }
      // Check the browser can play it before choosing it
      try {
        const ctx = this._audioSynth._getAudioContext();
        const bytes = await file.arrayBuffer();
        await new Promise((resolve, reject) => {
          const p = ctx.decodeAudioData(bytes, resolve, reject);
          if (p && p.then) p.then(resolve, reject);
        });
      } catch (err) {
        say(caT('„{0}“ ist gespeichert, aber dieser Browser kann es nicht abspielen. Hier klingelt es dann klassisch.', body.name));
        await this._loadRingtones(true);
        this._fillRingtones();
        return;
      }
      await this._loadRingtones(true);
      say(caT('„{0}“ ist gespeichert. Wähle ihn oben für Anrufe oder Festnetz.', body.name));
      this._fillRingtones();
    } catch (err) {
      say(caT('Hochladen fehlgeschlagen: {0}', err.message || err));
    }
  }

  _playTestTone() {
    const sel = this.shadowRoot.getElementById('selOut');
    const sink = sel ? sel.value : '';
    // Short two-tone chime as a WAV, so it can go to the chosen output
    const rate = 22050;
    const len = Math.round(rate * 0.6);
    const data = new Int16Array(len);
    for (let i = 0; i < len; i++) {
      const t = i / rate;
      const f = t < 0.3 ? 660 : 880;
      data[i] = Math.round(Math.sin(2 * Math.PI * f * t) * 9000 * Math.min(1, (0.6 - t) * 10));
    }
    const header = new DataView(new ArrayBuffer(44));
    const w = (o, str) => { for (let i = 0; i < str.length; i++) header.setUint8(o + i, str.charCodeAt(i)); };
    w(0, 'RIFF'); header.setUint32(4, 36 + len * 2, true); w(8, 'WAVEfmt ');
    header.setUint32(16, 16, true); header.setUint16(20, 1, true); header.setUint16(22, 1, true);
    header.setUint32(24, rate, true); header.setUint32(28, rate * 2, true); header.setUint16(32, 2, true);
    header.setUint16(34, 16, true); w(36, 'data'); header.setUint32(40, len * 2, true);
    const blob = new Blob([header, data], { type: 'audio/wav' });
    this._loopback.play(blob, () => {}, sink);
  }

