  _goHomeTab(tab) {
    if (this._currentTab !== tab) {
      this._navLinked = null;
      this._xploraRefreshOnMount = tab === 'xplora';
      this._disposeCameraView();
      this._cameraPaused = false;
    }
    this._currentTab = tab;
    this._loadHomeTab(tab);
    this._updateView();
    if (tab.startsWith('chat:') && !tab.startsWith('chat:bridge:') && this._messengerEl) this._messengerEl.showLatest();
  }

  _loadHomeTab(tab) {
    if (tab === 'transcripts') this._loadTranscripts();
    if (tab === 'history' || tab === 'stats' || tab === 'phone') this._loadCallLog();
    if (tab === 'phone') this._markPhoneMissedSeen();
    if (tab === 'automations') this._loadAutomations();
  }

  _bindTabBar(container) {
    const tabList = container.querySelector('.ca-tabs');
    this._bindNavDrag(tabList);
    const tabs = Array.from(tabList.querySelectorAll('[data-home-tab]'));
    const selected = tabList.querySelector('[aria-selected="true"]');
    if (selected) container.querySelector('#caHomePanel').setAttribute('aria-labelledby', selected.id);
    for (const tab of tabs) tab.onclick = () => this._goHomeTab(tab.dataset.homeTab);
    tabList.onkeydown = (ev) => {
      if (ev.key === 'Escape') this._cancelNavDrag?.();
      const current = tabs.indexOf(ev.target);
      if (current < 0) return;
      const offsets = { ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: tabs.length - 1 };
      if (!Object.hasOwn(offsets, ev.key)) return;
      ev.preventDefault();
      const next = tabs[(offsets[ev.key] + tabs.length) % tabs.length];
      this._goHomeTab(next.dataset.homeTab);
      this.shadowRoot.getElementById(next.id)?.focus();
    };
  }

  _bindTranscriptRows(container, transcriptFocus) {
    const find = (file) => (this._transcripts || []).find((t) => t.filename === file);
    container.querySelectorAll('.ca-tx-item').forEach((el) => {
      const open = () => this._openTranscriptItem(find(el.dataset.file));
      el.querySelectorAll('.ca-tx-open, .ca-tx-hit').forEach((btn) => { btn.onclick = open; });
      const suggestions = el.querySelector('.ca-tx-suggestions');
      if (suggestions) suggestions.onclick = () => {
        const item = find(el.dataset.file);
        if (item) this._openTranscriptSuggestions(item);
      };
    });
    const linked = this._currentTab === 'transcripts' && !this._txLoading && this._pendingTranscriptLink;
    const focusFile = linked || transcriptFocus?.closest('.ca-tx-item')?.dataset.file;
    if (focusFile) {
      const escaped = CSS.escape(focusFile);
      const row = container.querySelector(`.ca-tx-item[data-file="${escaped}"], .ca-tx-item[data-link-id="${escaped}"]`);
      if (row) {
        if (linked) {
          this._pendingTranscriptLink = null;
          row.scrollIntoView({ block: 'nearest' });
        }
        const selector = !linked && ['.ca-tx-hit', '.ca-tx-suggestions', '.ca-tx-dl', '.ca-tx-del']
          .find((sel) => transcriptFocus?.matches(sel));
        (selector && row.querySelector(selector) || row.querySelector('.ca-tx-open')).focus({ preventScroll: true });
      }
    }
    container.querySelectorAll('.ca-tx-dl').forEach((btn) => {
      btn.onclick = (ev) => { ev.stopPropagation(); const it = find(btn.dataset.file); if (it) this._downloadTranscriptItem(it); };
    });
    container.querySelectorAll('.ca-tx-del').forEach((btn) => {
      btn.onclick = (ev) => { ev.stopPropagation(); const it = find(btn.dataset.file); if (it) this._deleteTranscriptItem(it); };
    });
  }

  _bindHome(container, transcriptFocus) {
    if (this._currentTab === 'stats') this._bindStats(container);
    if (this._currentTab === 'phone') this._bindPhoneTab(container);
    this._bindTabBar(container);
    this._bindNavSettings(container);
    this._bindCameraView(container);
    const all = this.shadowRoot.getElementById('btnAllTranscripts');
    if (all) all.onclick = () => this._goHomeTab('transcripts');
    this._bindTranscriptRows(container, transcriptFocus);
    const automationRefresh = container.querySelector('#btnAutomationRefresh');
    if (automationRefresh) automationRefresh.onclick = () => this._loadAutomations(true);
    container.querySelectorAll('[data-auto-starter]').forEach((button) => {
      button.onclick = () => this._createAutomation(button.dataset.autoStarter);
    });
    container.querySelectorAll('[data-auto-toggle]').forEach((button) => {
      button.onclick = () => this._toggleAutomation(button.dataset.autoToggle, button.dataset.autoEnabled === '1');
    });
    container.querySelectorAll('[data-auto-mark]').forEach((button) => {
      button.onclick = () => this._markAutomation(button.dataset.autoMark, button.dataset.autoMarked === '1');
    });
    container.querySelectorAll('[data-auto-delete]').forEach((button) => {
      button.onclick = () => this._deleteAutomation(button.dataset.autoDelete, button.dataset.autoName);
    });
    const search = this.shadowRoot.getElementById('txSearch');
    if (search) {
      search.oninput = () => this._queueTranscriptSearch(search.value);
    }
    const rename = this.shadowRoot.getElementById('btnRenameSettings');
    if (rename) rename.onclick = () => this._startRename();
    const tabletWake = this.shadowRoot.getElementById('btnTabletWake');
    if (tabletWake) tabletWake.onclick = () => this._openTabletWake();
    const dnd = this.shadowRoot.getElementById('btnDndSettings');
    if (dnd) dnd.onclick = () => this._toggleDnd();
    const presenceBtn = this.shadowRoot.getElementById('btnPresenceSettings');
    if (presenceBtn) presenceBtn.onclick = () => this._changePresence('station');
    const hubPresenceBtn = this.shadowRoot.getElementById('btnHubPresenceSettings');
    if (hubPresenceBtn) hubPresenceBtn.onclick = () => this._changePresence('hub');
    const quiet = this.shadowRoot.getElementById('btnQuietSettings');
    if (quiet) quiet.onclick = () => this._toggleQuiet();
  }

  // Transcript as a file: plain text, Markdown or WebVTT subtitles
  _transcriptExport(text, fmt, title) {
    const rows = String(text || '').split('\n');
    const parsed = rows.map((r) => r.match(/^\[(\d\d:\d\d:\d\d|--:--:--)\] ([^:]+): (.*)$/)).filter(Boolean)
      .map((m) => ({ clock: m[1], who: m[2], text: m[3] }));
    if (fmt === 'md') {
      return `# ${rows[0] || title}\n\n${parsed.map((p) => `**${p.who}** _(${p.clock})_: ${p.text}`).join('\n\n')}\n`;
    }
    if (fmt === 'vtt') {
      const secs = (c) => { const [h, m, s2] = c.split(':').map(Number); return h * 3600 + m * 60 + s2; };
      const fmtT = (v) => { const h = Math.floor(v / 3600); const m = Math.floor((v % 3600) / 60); const s2 = v % 60; return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s2).padStart(2, '0')}.000`; };
      const timed = parsed.filter((p) => p.clock !== '--:--:--');
      if (!timed.length) return 'WEBVTT\n';
      const t0 = secs(timed[0].clock);
      const cues = timed.map((p, i) => {
        let a = secs(p.clock) - t0; if (a < 0) a += 86400;
        let b = i + 1 < timed.length ? secs(timed[i + 1].clock) - t0 : a + 4; if (b < 0) b += 86400;
        if (b <= a) b = a + 2;
        return `${i + 1}\n${fmtT(a)} --> ${fmtT(Math.min(b, a + 10))}\n<v ${p.who}>${p.text}`;
      });
      return `WEBVTT\n\n${cues.join('\n\n')}\n`;
    }
    return text;
  }

