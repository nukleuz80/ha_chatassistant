  async _loadTranscripts() {
    if (!this._signaling || !this._may('history')) return;
    if (this._txLoading) {
      this._txReload = true;
      return;
    }
    this._txLoading = true;
    try {
      const res = await this._signaling.listTranscripts();
      this._transcripts = (res && res.transcripts) || [];
      caKeywords.sweep(this._hass?.user?.id, this._transcripts.map((t) => t.filename));
    } catch (err) {
      // Older backend: what this device's call history knows
      this._transcripts = (this._callHistory || []).filter((h) => h.transcriptFile).map((h) => ({
        filename: h.transcriptFile, title: h.peerName, started: (h.timestamp || 0) / 1000,
        lines: h.transcriptLines || 0, partial: Boolean(h.transcriptPartial), conference: Boolean(h.conference), preview: [],
      }));
    } finally {
      this._txLoading = false;
      this._transcriptsLoaded = true;
    }
    if (this._txReload) {
      this._txReload = false;
      return this._loadTranscripts();
    }
    if (this._currentTab === 'transcripts') this._markTranscriptsSeen();
    if (!this._call) this._queueView();
  }

  /** The Transcripts tab counts only transcripts newer than the user's last
   *  visit of that tab (v2.77.0-beta.2); the Phone tab does the same for
   *  missed landline calls (v2.77.0-beta.6). The mark lives in the HA user
   *  profile so every device of the user agrees; localStorage is the offline cache. */
  _seenStore(name) {
    const owner = this._hass?.user?.id;
    if (!owner) return null;
    this._seenStores = this._seenStores || {};
    const cached = this._seenStores[name];
    if (cached?.owner === owner) return cached;
    const KEY = `chatassistant_${name}_seen`;
    const localKey = `ca_${name}_seen_${owner}`;
    const local = Number(safeGetStorage(localKey, '0')) || 0;
    const connection = this._hass.connection;
    const state = {
      owner, value: local, loaded: false,
      save: (value) => {
        state.value = value;
        safeSetStorage(localKey, String(value));
        if (this._hass?.user?.id !== owner || this._hass?.connection !== connection) return;
        this._hass.callWS({ type: 'frontend/set_user_data', key: KEY, value })
          .catch((err) => console.warn('[ChatAssistant] Lesestand nicht im Profil gespeichert', name, err));
      },
    };
    this._seenStores[name] = state;
    this._hass.callWS({ type: 'frontend/get_user_data', key: KEY }).then((result) => {
      const remote = Number(result?.value) || 0;
      state.loaded = true;
      if (remote > state.value) {
        state.value = remote;
        safeSetStorage(localKey, String(remote));
      } else if (state.value > remote) {
        state.save(state.value);
      }
      if (this._currentTab === 'transcripts') this._markTranscriptsSeen();
      if (this._currentTab === 'phone') this._markPhoneMissedSeen();
      if (!this._call) this._queueView();
    }).catch(() => { state.loaded = true; });
    return state;
  }

  _transcriptSeenStore() {
    return this._seenStore('transcripts');
  }

  /** Missed incoming landline calls since the user last opened the Phone tab */
  _phoneMissedRecords() {
    return ((this._callLog && this._callLog.records) || [])
      .filter((r) => r.kind === 'phone' && r.status === 'missed' && r.direction !== 'out');
  }

  _phoneMissedCount() {
    if (!this._phoneEnabled()) return 0;
    // Without a read mark yet, calls older than a week are not news
    const weekAgo = Date.now() / 1000 - 7 * 86400;
    const seen = Math.max(this._seenStore('phone_missed')?.value || 0, weekAgo);
    return this._phoneMissedRecords().filter((r) => (Number(r.started) || 0) > seen).length;
  }

  _markPhoneMissedSeen() {
    const store = this._seenStore('phone_missed');
    if (!store) return;
    const newest = this._phoneMissedRecords().reduce((max, r) => Math.max(max, Number(r.started) || 0), 0);
    if (newest > store.value) store.save(newest);
    this._updatePhoneTab();
  }

  _phoneTabLabel(count) {
    return count ? caT('Telefon ({0})', count) : caT('Telefon');
  }

  /** Updates the Phone tab in place; a new missed call pulses it once like Xplora */
  _updatePhoneTab() {
    const count = this._phoneMissedCount();
    const prev = this._phoneMissedPrev;
    this._phoneMissedPrev = count;
    if (this._rt?._nav?.value?.hidden.includes('phone')
        && Boolean(this.shadowRoot?.getElementById('tabPhone')?.classList.contains('ca-phone-unread')) !== Boolean(count)) {
      this._refreshTabBar();
    }
    const tab = this.shadowRoot?.getElementById('tabPhone');
    if (!tab) return;
    const label = this._phoneTabLabel(count);
    const labelEl = tab.querySelector('.tab-label');
    if (labelEl) labelEl.textContent = label;
    const countEl = tab.querySelector('.tab-count');
    if (countEl) countEl.textContent = count || '';
    tab.classList.toggle('ca-phone-unread', count > 0);
    tab.title = label;
    tab.setAttribute('aria-label', label);
    if (!count) {
      this._phoneTabPulse?.cancel();
    } else if (prev !== undefined && count > prev && this._currentTab !== 'phone' &&
        !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches && tab.animate) {
      this._phoneTabPulse?.cancel();
      this._phoneTabPulse = tab.animate([
        { backgroundColor: 'color-mix(in srgb, var(--ca-primary) 36%, transparent)', offset: 0.5 },
      ], { duration: 650, easing: 'ease-in-out', iterations: 3 });
    }
  }

  _unseenTranscriptCount() {
    const list = this._transcripts || [];
    const seen = this._transcriptSeenStore()?.value || 0;
    return list.filter((t) => (Number(t.started) || 0) > seen).length;
  }

  _markTranscriptsSeen() {
    const store = this._transcriptSeenStore();
    if (!store) return;
    const newest = (this._transcripts || []).reduce((max, t) => Math.max(max, Number(t.started) || 0), 0);
    if (newest > store.value) store.save(newest);
  }

  _selectTranscriptLink() {
    const params = new URLSearchParams(window.location.search);
    const file = params.get('ca_tab') === 'transcripts' && params.get('ca_transcript');
    if (!file) {
      this._openedTranscriptLink = null;
      this._pendingTranscriptLink = null;
      return false;
    }
    if (this._isPreviewMode() || this._openedTranscriptLink === file) return false;
    this._openedTranscriptLink = file;
    this._pendingTranscriptLink = file;
    if (this._layout === 'tile') this._isTileExpanded = true;
    this._disposeCameraView();
    this._cameraPaused = false;
    this._currentTab = 'transcripts';
    this._txFilter = '';
    this._txSearch = null;
    this._loadTranscripts();
    return true;
  }

  _refreshNavLink() {
    const link = new URLSearchParams(window.location.search).get('ca_tab');
    if (link !== this._navLink && !this._call && !this._directChat) this._updateView();
  }

  _refreshTranscriptLink() {
    if (this._selectTranscriptLink() && !this._call) this._updateView();
  }

  _openTranscriptSuggestions(item) {
    this._openBrainstormPicker({ filename: item.filename, title: this._txTitle(item), stored: true });
  }

  async _fetchTranscriptText(filename) {
    const res = await this._hass.callWS({ type: 'chatassistant/transcript/get', filename });
    return (res && res.text) || '';
  }

  _openTranscriptItem(item) {
    if (!item) return;
    this._openTranscript({
      transcriptFile: item.filename,
      peerName: this._txTitle(item),
      timestamp: (Number(item.started) || 0) * 1000 || Date.now(),
      transcriptPartial: Boolean(item.partial),
      find: this._currentTab === 'transcripts' ? (this._txFilter || '').trim() : '',
    });
  }

  async _downloadTranscriptItem(item) {
    try {
      const text = await this._fetchTranscriptText(item.filename);
      this._downloadText(text, `Gespraech_${this._fileStamp((Number(item.started) || 0) * 1000)}.txt`);
    } catch (err) {
      caToast(this.shadowRoot, caT('Protokoll konnte nicht geladen werden.'), 'error');
    }
  }

  async _deleteTranscriptItem(item) {
    const ok = await caDialog(this.shadowRoot, {
      title: caT('Protokoll löschen?'),
      message: caT('„{0}“ wird für alle Geräte endgültig gelöscht.', this._txTitle(item)),
      confirmText: caT('Löschen'),
      danger: true,
    });
    if (!ok) return;
    try {
      await this._hass.callWS({ type: 'chatassistant/transcript/delete', filename: item.filename });
      caKeywords.set(this._hass?.user?.id, item.filename, '');
      this._transcripts = (this._transcripts || []).filter((t) => t.filename !== item.filename);
      this._updateView();
    } catch (err) {
      caToast(this.shadowRoot, caT('Löschen ging nicht (nur für Administratoren).'), 'error');
    }
  }

