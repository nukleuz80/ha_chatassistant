  // ---------- Landline (v2.32.0) ----------
  _phoneInit() {
    if (this._phone || !this._hass || !caMay(this._hass, 'phone')) return;
    this._phone = new CaPhoneClient(this._hass, {
      onState: () => this._onPhoneState(),
      onCall: (call, ended) => this._onPhoneCall(call, ended),
      onRemoteStream: (stream) => this._phoneAudio(stream),
      canRing: () => !this._rt || this._rt.allowsIncoming('phone'),
      shouldAcceptTransfer: () => {
        const hint = this._phoneTransferHint;
        if (!hint || Date.now() > hint.expires) return true;
        return hint.target_station_id === this._stationId;
      },
    });
    this._phone.start(CA_VERSION);
  }

  _phoneStop() {
    clearInterval(this._phoneTick);
    this._phoneTick = null;
    if (this._phone) this._phone.stop();
    this._phone = null;
    if (this._phoneTranscriber) this._phoneTranscriber.reset();
    if (this._phoneRinging) { this._audioSynth.stop(); this._phoneRinging = false; }
    const layer = this.shadowRoot && this.shadowRoot.getElementById('caPhoneLayer');
    if (layer) layer.remove();
  }

  _answerPhone() {
    if (!this._phone) return;
    this._phone.answer();
    this._hass?.callWS({ type: 'chatassistant/phone/answered', station_id: this._stationId }).catch(() => {});
  }

  _phoneEnabled() {
    return Boolean(this._phone && this._phone.config && this._phone.config.enabled);
  }

  _onPhoneState() {
    const had = this._phoneTabShown;
    this._phoneTabShown = this._phoneEnabled();
    if (had !== this._phoneTabShown) this._messengerEl?.updateContactCalls();
    if (this._rt?.tabs?.leader && had !== this._phoneTabShown) {
      this._rt.tabs.post('phone', { enabled: this._phoneTabShown });
    }
    // Names for incoming calls even before the tab was opened (v2.33.0)
    if (this._phoneTabShown) this._phoneLoadContacts();
    if (!this._phoneTabShown && this._currentTab === 'phone') this._currentTab = 'stations';
    if (this._call) return;
    if (had !== this._phoneTabShown || this._currentTab === 'phone') this._updateView();
  }

  _phoneLines() {
    const lines = this._phone && this._phone.config && this._phone.config.lines;
    return Array.isArray(lines) ? lines : [];
  }

  _phoneLineLabel(lineId) {
    if (!lineId || lineId === 'echo') return '';
    const norm = (lineId === 'siptrunk2' || lineId === 'line2') ? 'line2' : ((lineId === 'fritzbox' || lineId === 'siptrunk' || lineId === 'line1') ? 'line1' : lineId);
    const hit = this._phoneLines().find((l) => l.id === norm || l.trunk === lineId);
    if (hit && hit.label) return hit.label;
    if (lineId === 'fritzbox') return caT('FRITZ!Box');
    if (lineId === 'siptrunk2' || lineId === 'line2') return 'SIP 2';
    return 'SIP';
  }

  _phoneSelectedLine() {
    const lines = this._phoneLines();
    if (!lines.length) return '';
    let stored = this._phoneLine || '';
    if (!stored) {
      try { stored = localStorage.getItem('ca_phone_line') || ''; } catch (_err) { /* ignore */ }
    }
    if (stored && lines.some((l) => l.id === stored)) return stored;
    const ok = lines.find((l) => l.registered);
    return (ok || lines[0]).id;
  }

  _phoneSetLine(lineId) {
    this._phoneLine = lineId || '';
    try { localStorage.setItem('ca_phone_line', this._phoneLine); } catch (_err) { /* ignore */ }
  }

  _phoneStatus() {
    const phone = this._phone;
    const cfg = (phone && phone.config) || {};
    const lines = this._phoneLines();
    if (!cfg.connected) return { cls: 'busy', text: caT('Telefon-App nicht erreichbar') };
    if (!phone.registered) return { cls: 'offline', text: caT('Verbindet …') };
    if (lines.length >= 2) {
      const readyLines = lines.filter((l) => l.registered);
      const summary = lines.map((l) => `${l.label} (${l.registered ? caT('Bereit') : caT('Offline')})`).join(' · ');
      const warnLine = lines.find((l) => l.error);
      let warn = '';
      if (warnLine && warnLine.error === 'fritz_auth') warn = caT('Anmeldung bei {0} abgelehnt (Zugangsdaten in App „Telefon“ prüfen).', warnLine.label);
      else if (warnLine) warn = caT('{0} antwortet nicht (Host/IP oder Anbieterdaten in App „Telefon“ prüfen).', warnLine.label);
      return {
        cls: readyLines.length ? '' : 'offline',
        text: readyLines.length ? summary : caT('{0} · Echo-Test bereit', summary),
        warn,
      };
    }
    const lineTag = lines.length === 1 && lines[0].label ? ` (${lines[0].label})` : '';
    if (cfg.fritz_error === 'fritz_auth') {
      return {
        cls: 'offline',
        text: caT('FRITZ!Box{0} lehnt Anmeldung ab (Benutzer/Kennwort prüfen) · Echo-Test bereit', lineTag),
        warn: caT('Prüfe sip_username und sip_password in den Optionen der App „Telefon (ChatAssistant)“.'),
      };
    }
    if (cfg.fritz_error === 'fritz_unreachable' || cfg.fritz_reachable === false || cfg.registered !== true) {
      return {
        cls: 'offline',
        text: caT('{0} antwortet nicht · Echo-Test bereit', lines[0]?.label || caT('FRITZ!Box')),
        warn: caT('Tipp: Trage in den App-Optionen von „Telefon (ChatAssistant)“ unter fritzbox_host direkt die IP-Adresse (z. B. 192.168.178.1) statt fritz.box ein.'),
      };
    }
    return { cls: '', text: caT('Bereit · {0}', lines[0]?.label ? caT('Leitung: {0}', lines[0].label) : caT('Festnetz verbunden')) };
  }

  _onPhoneCall(call, ended) {
    if (call) this._initPhoneTranscriber();
    if (call && (call.state === 'ringing' || call.state === 'calling')
        && this._phoneTranscriber && !this._phoneTranscriber.active
        && this._phoneTranscriber.lines) {
      this._phoneTranscriber.reset();
    }
    if (call && call.direction === 'in' && call.state === 'ringing') {
      if (this._isDnd || this._call || this._isConference) {
        this._phone.hangup(true);
        return;
      }
      if (this._phoneTransferHint && Date.now() <= this._phoneTransferHint.expires && this._phoneTransferHint.target_station_id === this._stationId) {
        call.transferredFrom = this._phoneTransferHint.from_name || '';
        this._phoneTransferHint = null;
      }
      if (!this._quiet && !this._phoneRinging) {
        this._playIncomingRing('phone');
        this._phoneRinging = true;
      }
    } else if (this._phoneRinging) {
      this._audioSynth.stop();
      this._phoneRinging = false;
    }
    if (this._rt && this._rt.dock) {
      this._rt.dock.attachPhoneAudio(null);
    }
    if (call && call.state === 'active' && !this._phoneTick) {
      this._phoneTick = setInterval(() => this._updatePhoneTimer(), 1000);
    }
    if (call && call.state === 'active' && this._phoneTranscriber && this._phoneTranscriber.active) {
      this._phoneTranscriber.setLocalMuted(call.muted);
      this._phoneTranscriber.setStreams(this._phone.audioStreams());
    }
    if (!call) {
      if (ended && this._phoneTranscriber && (this._phoneTranscriber.active || this._phoneTranscriber.lines)) {
        const result = this._phoneTranscriber.finish();
        const transcriptCall = result.call || ended;
        if (result.entries.length && transcriptCall) {
          this._savePhoneTranscript(transcriptCall, result.entries);
        }
      }
      clearInterval(this._phoneTick);
      this._phoneTick = null;
      this._phoneKeypadOpen = false;
      this._phoneTransferOpen = false;
      if (ended && ended.direction === 'out' && !ended.answered && ended.cause && !['Canceled', 'Terminated'].includes(ended.cause)) {
        caToast(this.shadowRoot, ended.cause === 'Busy' ? caT('Besetzt.') : caT('Nicht erreicht ({0}).', ended.cause), 'info');
      }
      setTimeout(() => this._loadCallLog(), 1500);
    }
    if (this._rt) this._rt.syncDock();
    this._renderPhoneOverlay();
  }

  _phoneToggleHold() {
    if (!this._phone || !this._phone.call) return;
    const held = this._phone.toggleHold();
    if (this._rt && this._rt.dock) this._rt.dock.attachPhoneAudio(null);
    if (this._hass) {
      this._hass.callWS({ type: 'chatassistant/phone/hold', station_id: this._stationId, held }).catch(() => {});
    }
    if (this._rt) this._rt.syncDock();
  }

  async _phoneTransferTo(targetStationId, targetName) {
    if (!this._hass || !this._phone || !this._phone.call) return;
    try {
      await this._hass.callWS({
        type: 'chatassistant/phone/transfer',
        station_id: this._stationId,
        target_station_id: targetStationId,
      });
      this._phoneTransferOpen = false;
      caToast(this.shadowRoot, caT('Anruf an {0} weitergeleitet.', targetName || caT('Station')), 'success', 4000);
    } catch (err) {
      const msg = (err && err.code === 'echo_no_transfer')
        ? caT('Echo-Test kann nicht weitergeleitet werden.')
        : caT('Weiterleiten gerade nicht möglich.');
      caToast(this.shadowRoot, msg, 'error');
    }
    this._renderPhoneOverlay();
  }

  _phoneAudio(stream) {
    if (this._phoneTranscriber) this._phoneTranscriber.setRemoteStream(stream);
    if (this._rt && this._rt.dock && !this._isPreviewMode()) {
      this._rt.dock.attachPhoneAudio(stream);
      return;
    }
    const layer = this._phoneLayer();
    let audio = layer.querySelector('audio');
    if (!audio) {
      audio = document.createElement('audio');
      audio.autoplay = true;
      audio.setAttribute('playsinline', '');
      layer.appendChild(audio);
    }
    audio.srcObject = stream;
    const pref = caDevicePref('audiooutput');
    if (pref && pref.id && typeof audio.setSinkId === 'function') audio.setSinkId(pref.id).catch(() => {});
    audio.play().catch(() => {});
  }

  // The call may end while the dialog is open, then the file is known already
  async _phoneKeywords() {
    const call = this._phone?.call;
    if (!call) return;
    const text = await caDialog(this.shadowRoot, {
      title: caT('Deine Stichworte'),
      message: caKeywordsHint(),
      input: { multiline: true, label: caT('Deine Stichworte'), value: call.keywords || '', maxLength: CA_KEYWORDS_MAX },
      confirmText: caT('Speichern'),
    });
    if (typeof text !== 'string') return;
    call.keywords = text;
    if (call.transcriptFile) this._savePhoneKeywords(call);
  }

  _savePhoneKeywords(call) {
    if (caKeywords.set(this._hass?.user?.id, call.transcriptFile, call.keywords)) return;
    caToast(this.shadowRoot, caT('Dieser Browser konnte deine Stichworte nicht speichern.'), 'error');
  }

  async _phoneToggleTranscript() {
    const call = this._phone?.call;
    if (call?.state !== 'active') return;
    const transcriber = this._phoneTranscriber;
    if (!transcriber) return;
    if (!this._phone.config || !this._phone.config.save_transcripts) {
      caToast(this.shadowRoot, caT('Protokolle sind in ChatAssistant deaktiviert. Unter Einstellungen → Transkription zuerst „Gesprächsprotokolle speichern“ aktivieren.'), 'info', 7000);
      return;
    }
    if (transcriber.active) {
      transcriber.stop();
      caToast(this.shadowRoot, caT('Mitschrift beendet. Die vorhandenen Sätze werden beim Auflegen als Protokoll gespeichert.'), 'info', 5500);
      this._renderPhoneOverlay();
      return;
    }
    if (transcriber.lines) {
      caToast(this.shadowRoot, caT('Diese Mitschrift wurde bereits beendet. Beim Auflegen wird sie gespeichert.'), 'info');
      return;
    }
    transcriber.prime();
    const info = await transcriber.info();
    if (this._phone?.call !== call || call.state !== 'active') return;
    if (info && info.call_mode === 'off') {
      caToast(this.shadowRoot, caT('Anruf-Transkription ist in ChatAssistant deaktiviert. Aktivieren unter Einstellungen → Transkription.'), 'info', 7000);
      return;
    }
    if (!info || !info.available) {
      caToast(this.shadowRoot, caT('Für die Festnetz-Mitschrift ist eine Home-Assistant-STT-Engine erforderlich. Bitte zuerst in Assist/Spracherkennung einrichten.'), 'error', 7000);
      return;
    }
    const stationId = this._stationId;
    const binding = await this._hass.callWS({
      type: 'chatassistant/phone/transcript/prepare',
      station_id: stationId,
      number: call.number || '',
      direction: call.direction,
      started: call.started,
    }).catch(() => null);
    if (this._phone?.call !== call || call.state !== 'active' || this._stationId !== stationId) return;
    const notice = await caDialog(this.shadowRoot, {
      title: caT('Telefonat als Text mitschreiben?'),
      message: caT('Bitte die Zustimmung der Gegenseite vorher einholen. Es wird nur Text gespeichert; das Audio selbst wird nicht gespeichert. Die Home-Assistant-Spracherkennung „{0}“ verarbeitet beide Gesprächsspuren; bei einer Cloud-Engine kann Audio an diesen Anbieter gehen. Der Hinweis ersetzt keine Rechtsberatung.', info.engine_name || info.engine || 'HA STT'),
      pre: caT('Vorschlag für die Ansage: „Ich möchte dieses Telefonat als Text protokollieren lassen. Wenn eine automatische KI-Auswertung aktiv ist, kann der Text mit dem Gesprächstitel und der Telefonnummer an einen Cloud-KI-Anbieter gehen. Bist du damit einverstanden?“'),
      confirmText: caT('Zustimmung vorhanden – Mitschreiben'),
      cancelText: caT('Nicht mitschreiben'),
    });
    if (!notice || this._phone?.call !== call || call.state !== 'active' || this._stationId !== stationId) return;
    if (binding?.call_id) {
      call.transcriptCallId = binding.call_id;
      await this._hass.callWS({
        type: 'chatassistant/phone/transcript/consent',
        station_id: stationId,
        call_id: binding.call_id,
      }).catch(() => {});
    }
    if (this._phone?.call !== call || call.state !== 'active' || this._stationId !== stationId) return;
    try {
      await transcriber.start(call, this._phone);
      if (this._phone?.call !== call || call.state !== 'active') return;
      caToast(this.shadowRoot, caT('Text-Mitschrift aktiv ({0}). Bitte die Mitschrift nach dem Gespräch im Protokolle-Tab prüfen.', info.engine_name || info.engine || 'Home Assistant'), 'success', 6000);
    } catch (err) {
      caToast(this.shadowRoot, caT('Mitschrift konnte nicht starten ({0}).', err && err.code ? err.code : caT('STT-Fehler')), 'error', 6500);
    }
    this._renderPhoneOverlay();
  }

  async _savePhoneTranscript(call, entries) {
    if (!this._hass || !call || !entries || !entries.length) return;
    try {
      const result = await this._hass.callWS({
        type: 'chatassistant/phone/transcript/save',
        station_id: this._stationId,
        number: call.number || '',
        direction: call.direction,
        started: call.started,
        ...(call.transcriptCallId ? { call_id: call.transcriptCallId } : {}),
        lines: entries,
      });
      if (result && result.saved) {
        call.transcriptFile = result.filename;
        if (call.keywords) this._savePhoneKeywords(call);
        caToast(this.shadowRoot, caT('Telefonprotokoll gespeichert. Es ist im Tab „Protokolle“ verfügbar.'), 'success', 6500);
        this._transcriptsLoaded = false;
        this._loadTranscripts();
        setTimeout(() => this._loadCallLog(), 500);
      } else {
        caToast(this.shadowRoot, caT('Telefon-Mitschrift wurde nicht gespeichert, da Protokolle in ChatAssistant deaktiviert sind.'), 'info', 6500);
      }
    } catch (err) {
      console.warn('[ChatAssistant] Phone transcript save failed:', err);
      caToast(this.shadowRoot, caT('Das Telefonprotokoll konnte nicht zugeordnet oder gespeichert werden.'), 'error', 6500);
    }
  }

  _phoneLayer() {
    let layer = this.shadowRoot.getElementById('caPhoneLayer');
    if (!layer) {
      layer = document.createElement('div');
      layer.id = 'caPhoneLayer';
      layer.innerHTML = '<div class="ph-box"></div>';
      this.shadowRoot.appendChild(layer);
    }
    return layer;
  }

  _phoneCallLabel(call) {
    if (!call) return '';
    if (call.number === ((this._phone && this._phone.config && this._phone.config.echo_test) || '*43')) return caT('Echo-Test');
    return call.name || this._phoneLookup(call.number) || call.number || caT('Unbekannt');
  }

  /** FRITZ!Box phone book (v2.33.0): loaded with the landline, renewed now and then. */
  async _phoneLoadContacts(force = false) {
    if (!this._hass || !this._phoneEnabled()) return;
    const now = Date.now();
    if (!force && this._phoneContactsAt && now - this._phoneContactsAt < 10 * 60 * 1000) return;
    this._phoneContactsAt = now;
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/phone/contacts' });
      this._phoneContacts = (res && res.contacts) || [];
      this._phoneBook = res || null;
      this._phoneIndex = null;
    } catch (_err) {
      this._phoneContacts = this._phoneContacts || []; // older backend
    }
  }

  _phoneLookup(number) {
    const key = caPhoneKey(number);
    if (!key) return '';
    if (this._phonePickedNames && this._phonePickedNames.has(key)) return this._phonePickedNames.get(key);
    if (!this._phoneContacts || !this._phoneContacts.length) return '';
    if (!this._phoneIndex) {
      this._phoneIndex = new Map();
      this._phoneContacts.forEach((c) => { const k = caPhoneKey(c.number); if (k && !this._phoneIndex.has(k)) this._phoneIndex.set(k, c.name); });
    }
    if (this._phoneIndex.has(key)) return this._phoneIndex.get(key);
    if (key.length < 6) return '';
    const names = new Set();
    this._phoneIndex.forEach((name, k) => { if (k.length >= 6 && (key.endsWith(k) || k.endsWith(key))) names.add(name); });
    return names.size === 1 ? [...names][0] : '';
  }

  /** Contacts matching what was typed: name parts or digits (from 2 characters). */
  _phoneSearch(query) {
    const q = String(query || '').trim().toLowerCase();
    const list = this._phoneContacts || [];
    if (q.length < 2 || !list.length) return [];
    const digits = /^[0-9+*#\s\-/()]+$/.test(q) ? caPhoneKey(q) || q.replace(/\D/g, '') : '';
    const hits = list.filter((c) => (digits
      ? caPhoneKey(c.number).includes(digits) || caPhoneNumber(c.number).includes(caPhoneNumber(q))
      : c.name.toLowerCase().split(/\s+/).some((w) => w.startsWith(q)) || c.name.toLowerCase().includes(q)));
    // Names that start with the query first
    const starts = (c) => (!digits && c.name.toLowerCase().split(/\s+/).some((w) => w.startsWith(q)) ? 0 : 1);
    return hits.sort((x, y) => starts(x) - starts(y)).slice(0, 6);
  }

  _phoneSuggestHtml(query) {
    const ready = Boolean(this._phone && this._phone.registered);
    return this._phoneSearch(query).map((c) => `
      <div class="ph-sug" role="button" tabindex="0" data-phone-pick="${caEscape(c.number)}">
        <ha-icon icon="mdi:account"></ha-icon>
        <div class="ph-sug-main"><span class="ph-sug-name">${caEscape(c.name)}</span><span class="ph-sug-num">${caEscape(c.number)}${c.book ? ` · ${caEscape(c.book)}` : ''}</span></div>
        <button class="ca-icon-btn" data-phone-dial="${caEscape(c.number)}" ${ready ? '' : 'disabled'} title="${caT('Anrufen')}" aria-label="${caT('{0} anrufen', caEscape(c.name))}"><ha-icon icon="mdi:phone"></ha-icon></button>
      </div>`).join('');
  }

  _updatePhoneTimer() {
    const call = this._phone && this._phone.call;
    if (!call || !call.answered) return;
    const text = caDuration(Math.round((Date.now() - call.answered) / 1000));
    const cards = this._rt ? this._rt.uiCards() : [this];
    for (const card of cards) {
      const el = card.shadowRoot && card.shadowRoot.getElementById('phTimer');
      if (el) el.textContent = text;
    }
  }

