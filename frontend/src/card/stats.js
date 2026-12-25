  // ---------- Call log & statistics (v2.22.0) ----------
  // Call log or messenger counter switched on in the integration options
  _statsBackendOn() {
    return Boolean(this._callLog && (this._callLog.enabled || (this._callLog.messages && this._callLog.messages.enabled)));
  }

  _statsAvailable() {
    return this._may('history') && (this._statsBackendOn() || Object.keys(this._babyStats || {}).length > 0);
  }

  _callLogMe() {
    return {
      stationId: this._stationId,
      userId: this._hass && this._hass.user ? this._hass.user.id : null,
      everything: Boolean(this._callLog && this._callLog.everything),
    };
  }

  async _loadCallLog() {
    if (!this._hass || this._callLogLoading || !this._may('history')) return;
    this._callLogLoading = true;
    const before = this._callLogKey();
    // Always counted, also without a call log. Missing on an older backend.
    const babyStats = this._hass.callWS({ type: 'chatassistant/babyphone_stats/list', station_id: this._stationId })
      .then((res) => { this._babyStats = res?.days || {}; }, () => {});
    const since = this._loadStatsSince();
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/call_log/list', station_id: this._stationId, limit: 10000 });
      this._callLog = res || { enabled: false, records: [] };
      if (this._callLog.enabled) await this._importCallHistoryOnce();
    } catch (err) {
      // Older backend or the station is not registered yet
      if (!this._callLog) this._callLog = { enabled: false, records: [] };
    } finally {
      await Promise.all([babyStats, since]);
      this._callLogLoading = false;
    }
    if (this._currentTab === 'stats' && !this._statsAvailable()) this._currentTab = 'stations';
    // Opening a tab already drew the list; draw again only if the log changed (D9)
    const changed = this._callLogKey() !== before;
    if (this._currentTab === 'phone') this._markPhoneMissedSeen();
    else this._updatePhoneTab();
    if (changed && !this._call && ['history', 'stats', 'stations', 'phone'].includes(this._currentTab)) this._queueView();
  }

  // "Count from today": each person's own first day, kept in the HA user
  // profile for all devices. It only filters the view and deletes nothing.
  async _loadStatsSince() {
    const saved = this._statsSinceSaved;
    try {
      const res = await this._hass.callWS({ type: 'frontend/get_user_data', key: CA_STATS_SINCE_KEY });
      if (saved !== this._statsSinceSaved) return; // changed here in the meantime
      this._statsSince = /^\d{4}-\d\d-\d\d$/.test(res?.value) ? res.value : '';
    } catch (_err) { /* keep the day we know */ }
  }

  async _setStatsSince(day) {
    if (day && !await caDialog(this.shadowRoot, {
      title: caT('Ab heute neu zählen?'),
      message: caT('Deine Statistik zeigt dann nur noch Anrufe, Nachrichten und Babyphone-Zeiten ab heute, 0 Uhr. Ältere Zahlen, Rekorde und der Vergleich zum Zeitraum davor verschwinden aus der Ansicht. Gelöscht wird nichts: Anrufliste und Protokolle bleiben, andere Personen sehen ihre Statistik wie bisher. Du kannst es jederzeit rückgängig machen.'),
      confirmText: caT('Ab heute zählen'),
    })) return;
    try {
      await this._hass.callWS({ type: 'frontend/set_user_data', key: CA_STATS_SINCE_KEY, value: day });
      this._statsSinceSaved = {};
      this._statsSince = day;
      this._updateView();
    } catch (_err) {
      caToast(this.shadowRoot, caT('Konnte nicht gespeichert werden.'), 'error');
    }
  }

  _statsSinceHtml() {
    const since = this._statsSince;
    const date = since ? new Date(`${since}T00:00:00`).toLocaleDateString(caLocale()) : '';
    return `<div class="st-since">
        ${since ? `<span>${caT('Gezählt seit {0}', date)}</span><button type="button" class="chip-btn" data-since="">${caT('Alles wieder zeigen')}</button>` : ''}
        ${since !== caDayKey(new Date()) ? `<button type="button" class="chip-btn" data-since="today">${caT('Neu zählen ab heute')}</button>` : ''}
      </div>`;
  }

  // Data that arrives in the background (stations, call log, friends,
  // transcripts) is drawn once per frame instead of once per answer (D9)
  _queueView() {
    if (this._viewQueued) return;
    this._viewQueued = true;
    requestAnimationFrame(() => {
      this._viewQueued = false;
      // A call may have started meanwhile; its view must not be rebuilt
      if (!this._call) this._updateView();
    });
  }

  _callLogKey() {
    const log = this._callLog;
    if (!log) return '';
    const recs = log.records || [];
    const first = recs[0] || {};
    const last = recs[recs.length - 1] || {};
    return [log.enabled, log.everything, recs.length, first.id, first.ended, first.transcript_file, last.id, this._statsSince, JSON.stringify(this._babyStats || {})].join('|');
  }

  // The calls this browser remembered before v2.22.0 go to Home Assistant once
  async _importCallHistoryOnce() {
    const flag = `chatassistant_call_log_imported_${this._stationId}`;
    if (safeGetStorage(flag, '') === '1') return;
    const items = (this._callHistory || [])
      .filter((h) => h.status !== 'quick_reply' && h.timestamp)
      .map((h) => ({
        // Local entries carry the end of the call
        timestamp: h.timestamp - (h.duration || 0) * 1000,
        peerName: h.peerName,
        mode: h.mode,
        status: h.status,
        duration: h.duration || 0,
      }));
    try {
      if (items.length) {
        const res = await this._hass.callWS({ type: 'chatassistant/call_log/add', station_id: this._stationId, items: items.slice(0, 200) });
        if (res && res.added) {
          const again = await this._hass.callWS({ type: 'chatassistant/call_log/list', station_id: this._stationId, limit: 10000 });
          if (again) this._callLog = again;
        }
      }
      safeSetStorage(flag, '1');
    } catch (err) {
      // Try again on the next load
    }
  }

  // Call list: the call log from Home Assistant, completed with what only
  // this device has (snapshots, transcript links, AI summaries)
  _historyItems() {
    if (!this._callLog || !this._callLog.enabled) return this._callHistory || [];
    const me = this._callLogMe();
    const local = [...(this._callHistory || [])];
    const items = (this._callLog.records || []).map((r) => {
      const v = caCallView(r, me);
      const ownRecord = Boolean(r.participants && r.participants.some((p) => !p.remote && (p.id === me.stationId || (me.userId && p.user_id === me.userId))));
      const end = (r.ended || r.started) * 1000;
      const idx = local.findIndex((h) => Math.abs((h.timestamp || 0) - end) < 15000);
      if (idx >= 0) {
        const h = local.splice(idx, 1)[0];
        return { ...v, id: h.id, recordId: r.id, ownRecord, snapshotUrl: h.snapshotUrl, snapshotData: h.snapshotData, transcriptFile: r.transcript_file || h.transcriptFile, transcriptLines: r.transcript_lines || h.transcriptLines || 0, transcriptPartial: h.transcriptPartial, summary: v.summary || h.summary };
      }
      return { ...v, recordId: r.id, ownRecord };
    });
    const rest = local.filter((h) => h.status === 'quick_reply');
    return [...items, ...rest].sort((a, b) => b.timestamp - a.timestamp);
  }

  _statsTabHtml() {
    const me = this._callLogMe();
    const callsOn = Boolean(this._callLog.enabled);
    if (!callsOn) me.everything = false;
    const scope = me.everything ? this._statsScope : 'me';
    const st = caCallStats(callsOn ? (this._callLog.records || []) : [], me, this._statsPeriod, scope, this._statsSince);
    const messages = this._statsMessagesHtml() + this._statsBabyphoneHtml();
    const callable = (id) => this._stations.some((s) => s.station_id === id && s.status !== 'offline' && s.accepts_calls !== false) && this._may('calls');
    const periodBtns = CA_STATS_PERIODS.map((p) => `<button class="st-seg ${p.id === st.period.id ? 'on' : ''}" data-period="${p.id}" aria-pressed="${p.id === st.period.id}">${p.label}</button>`).join('');
    const scopeBtns = me.everything ? `<div class="st-segs st-scope">
        <button class="st-seg ${scope === 'me' ? 'on' : ''}" data-scope="me" aria-pressed="${scope === 'me'}">${caT('Ich')}</button>
        <button class="st-seg ${scope === 'house' ? 'on' : ''}" data-scope="house" aria-pressed="${scope === 'house'}">${caT('Haushalt')}</button>
      </div>` : '';
    const head = `<div class="st-toolbar"><div class="st-segs" role="group" aria-label="${caT('Zeitraum')}">${periodBtns}</div>${scopeBtns}</div>${this._statsSinceHtml()}`;
    if (!callsOn) return `${head}${messages || `<div class="ca-empty"><ha-icon icon="mdi:message-text-outline"></ha-icon><div>${caT('Noch keine Nachrichten gezählt.')}</div></div>`}`;
    if (st.empty) {
      return `${head}<div class="ca-empty"><ha-icon icon="mdi:chart-bar"></ha-icon><div>${caT('Im gewählten Zeitraum gab es keine Anrufe.')}</div></div>${this._statsQuietHtml(st, callable)}${messages}`;
    }
    const delta = st.delta == null ? '' : `<span class="st-delta ${st.delta >= 0 ? 'up' : 'down'}">${st.delta >= 0 ? '+' : ''}${st.delta} %</span>`;
    const kpi = (icon, label, value, sub = '') => `<div class="st-kpi"><ha-icon icon="${icon}"></ha-icon><div class="st-kpi-val">${value}</div><div class="st-kpi-label">${label}${sub}</div></div>`;
    const kpis = `<div class="st-kpis">
        ${kpi('mdi:timer-outline', caT('Gesprächszeit'), caTalk(st.total), delta ? ` ${delta}` : '')}
        ${kpi('mdi:phone-check-outline', caT('Gespräche'), st.calls, st.calls ? ` · Ø ${caTalk(st.avg)}` : '')}
        ${kpi('mdi:phone-missed-outline', caT('Verpasst'), st.missed, st.rate != null ? caT(' · {0} % angenommen', st.rate) : '')}
        ${kpi('mdi:bell-ring-outline', caT('Ø bis zur Annahme'), st.ring ? `${Math.round(st.ring)} s` : '–')}
      </div>`;
    const maxP = st.partners.length ? st.partners[0].seconds : 1;
    const partners = st.partners.length ? `<div class="ca-section-title"><span>${caT('Mit wem du sprichst')}</span></div>
      <div class="st-list">${st.partners.slice(0, 8).map((p, i) => `
        <div class="st-prow">
          <div class="st-rank">${i + 1}</div>
          <div class="st-pmain">
            <div class="st-pname">${this._escape(p.name)}</div>
            <div class="st-bar"><span style="width:${Math.max(3, Math.round((p.seconds / maxP) * 100))}%"></span></div>
            <div class="st-psub">${caTalk(p.seconds)} · ${p.calls} ${p.calls === 1 ? caT('Gespräch') : caT('Gespräche')}${p.missed ? caT(' · {0} verpasst', p.missed) : ''}</div>
          </div>
          ${callable(p.id) ? `<button class="st-call" data-call="${this._escape(p.id)}" data-name="${this._escape(p.name)}" title="${caT('{0} anrufen', this._escape(p.name))}" aria-label="${caT('{0} anrufen', this._escape(p.name))}"><ha-icon icon="mdi:phone"></ha-icon></button>` : ''}
        </div>`).join('')}</div>` : '';
    const maxB = Math.max(1, ...st.buckets.map((b) => b.seconds));
    const chart = `<div class="ca-section-title"><span>${caT('Gesprächszeit {0}', st.period.days && st.period.days <= 60 ? caT('pro Tag') : caT('pro Monat'))}</span></div>
      <div class="st-chart" role="img" aria-label="${caT('Gesprächszeit im Verlauf')}">${st.buckets.map((b) => `
        <div class="st-col" title="${this._escape(b.title || b.key)}: ${caTalk(b.seconds)}"><div class="st-colbar" style="height:${b.seconds ? Math.max(4, Math.round((b.seconds / maxB) * 100)) : 0}%"></div><div class="st-collabel">${this._escape(b.label)}</div></div>`).join('')}
      </div>`;
    const maxH = Math.max(1, ...st.heat.flat());
    const dayNames = [caT('Mo'), caT('Di'), caT('Mi'), caT('Do'), caT('Fr'), caT('Sa'), caT('So')];
    const heat = `<div class="ca-section-title"><span>${caT('Wann telefoniert wird')}</span></div>
      <div class="st-heat" role="img" aria-label="${caT('Gesprächszeit nach Wochentag und Uhrzeit')}">
        ${st.heat.map((row, d) => `<div class="st-hlabel">${dayNames[d]}</div>${row.map((sec, h) => `<div class="st-hcell" style="opacity:${sec ? 0.25 + 0.75 * (sec / maxH) : 0.07}" title="${caT('{0} {1}–{2} Uhr: {3}', dayNames[d], h, h + 1, caTalk(sec))}"></div>`).join('')}`).join('')}
        <div></div>${[0, 6, 12, 18].map((h) => `<div class="st-hhour" style="grid-column: span 6">${caT('{0} Uhr', h)}</div>`).join('')}
      </div>`;
    const kindLabels = { video: ['mdi:video', caT('Video')], audio: ['mdi:phone', caT('Audio')], conference: ['mdi:account-group', caT('Konferenz')], broadcast: ['mdi:bullhorn-outline', caT('Rundumruf')], remote: ['mdi:web', caT('Freunde & Remote')] };
    const kindTotal = Object.values(st.kinds).reduce((a, b) => a + b, 0) || 1;
    const kinds = `<div class="ca-section-title"><span>${caT('Anrufarten')}</span></div><div class="st-chips">${Object.entries(st.kinds).filter(([, n]) => n).map(([k, n]) => `<span class="st-chip"><ha-icon icon="${kindLabels[k][0]}"></ha-icon>${kindLabels[k][1]} <b>${Math.round((n / kindTotal) * 100)} %</b></span>`).join('')}</div>`;
    const devices = st.stations.length > 1 ? `<div class="ca-section-title"><span>${caT('Geräte')}</span></div><div class="st-chips">${st.stations.map((s) => `<span class="st-chip"><ha-icon icon="mdi:tablet"></ha-icon>${this._escape(s.name)} <b>${caTalk(s.seconds)}</b></span>`).join('')}</div>` : '';
    const records = [];
    if (st.longest) records.push(['mdi:trophy-outline', caT('Längstes Gespräch'), caT('{0} mit {1}', caTalk(st.longest.duration), this._escape(st.longest.peerName)), new Date(st.longest.timestamp).toLocaleDateString(caLocale())]);
    if (st.streak > 1) records.push(['mdi:fire', caT('Längste Serie'), caT('{0} Tage am Stück telefoniert', st.streak), '']);
    if (st.biggest) records.push(['mdi:account-group', caT('Größte Konferenz'), caT('{0} Teilnehmer', st.biggest.record.participants.length), new Date(st.biggest.timestamp).toLocaleDateString(caLocale())]);
    const recordsHtml = records.length ? `<div class="ca-section-title"><span>${caT('Rekorde')}</span></div><div class="ca-set-group">${records.map(([icon, title, text, when]) => `
        <div class="ca-set-row"><ha-icon icon="${icon}"></ha-icon><div class="ca-set-text"><div>${title}</div><small>${text}${when ? ` · ${when}` : ''}</small></div></div>`).join('')}</div>` : '';
    return `${head}${kpis}${this._statsQuietHtml(st, callable)}${partners}${chart}${heat}${kinds}${devices}${messages}${recordsHtml}
      <div class="st-foot">${caT('Gespeichert in Home Assistant{0}.', this._callLog.retention_days ? caT(' für {0} Tage', this._callLog.retention_days) : '')}</div>`;
  }

  // Messenger counter, administrators only (v2.23.0)
  _statsMessagesHtml() {
    const info = this._callLog && this._callLog.messages;
    if (!info || !info.enabled) return '';
    const ms = caMsgStats(info.days, this._statsPeriod, this._statsSince);
    const title = `<div class="ca-section-title"><span>${caT('Nachrichten (alle Messenger)')}</span></div>`;
    if (ms.empty) return `${title}<div class="st-foot st-left">${caT('Im gewählten Zeitraum wurden keine Nachrichten gezählt. Gezählt wird ab dem Einschalten.')}</div>`;
    const delta = ms.delta == null ? '' : ` <span class="st-delta ${ms.delta >= 0 ? 'up' : 'down'}">${ms.delta >= 0 ? '+' : ''}${ms.delta} %</span>`;
    const fmt = (n) => Number(n).toLocaleString(caLocale());
    const max = ms.chats.length ? ms.chats[0].total : 1;
    const label = (m) => (CA_MESSENGER_MODULES[m] && CA_MESSENGER_MODULES[m].label) || m;
    return `${title}
      <div class="st-kpis">
        <div class="st-kpi"><ha-icon icon="mdi:message-text-outline"></ha-icon><div class="st-kpi-val">${fmt(ms.total)}</div><div class="st-kpi-label">${caT('Nachrichten{0}', delta)}</div></div>
        <div class="st-kpi"><ha-icon icon="mdi:swap-vertical"></ha-icon><div class="st-kpi-val">${fmt(ms.received)} / ${fmt(ms.sent)}</div><div class="st-kpi-label">${caT('Empfangen / gesendet')}</div></div>
      </div>
      <div class="st-list">${ms.chats.slice(0, 6).map((c) => `
        <div class="st-prow">
          <div class="st-rank"><ha-icon icon="${CA_MESSENGER_TAB_ICONS[c.module] || 'mdi:message-outline'}" title="${this._escape(label(c.module))}"></ha-icon></div>
          <div class="st-pmain">
            <div class="st-pname">${this._escape(c.name)}</div>
            <div class="st-bar"><span style="width:${Math.max(3, Math.round((c.total / max) * 100))}%"></span></div>
            <div class="st-psub">${caT('{0} empfangen · {1} gesendet', fmt(c.in), fmt(c.out))}</div>
          </div>
        </div>`).join('')}</div>
      ${Object.keys(ms.modules).length > 1 ? `<div class="st-chips st-gap">${Object.entries(ms.modules).sort((a, b) => b[1] - a[1]).map(([m, n]) => `<span class="st-chip"><ha-icon icon="${CA_MESSENGER_TAB_ICONS[m] || 'mdi:message-outline'}"></ha-icon>${this._escape(label(m))} <b>${fmt(n)}</b></span>`).join('')}</div>` : ''}`;
  }

  // Baby monitor and noise guard: running time, alarms per sound, outages
  _statsBabyphoneHtml() {
    const bs = caBabyStats(this._babyStats, this._statsPeriod, this._statsSince);
    if (bs.empty) return '';
    const kpi = (icon, value, label) => `<div class="st-kpi"><ha-icon icon="${icon}"></ha-icon><div class="st-kpi-val">${value}</div><div class="st-kpi-label">${label}</div></div>`;
    const max = Math.max(1, bs.stations[0].seconds);
    const sounds = Object.entries(bs.sounds).sort((a, b) => b[1] - a[1]);
    return `<div class="ca-section-title"><span>${caT('Babyphone und Geräuschwächter')}</span></div>
      <div class="st-kpis">
        ${kpi('mdi:timer-outline', caTalk(bs.seconds), caT('Laufzeit'))}
        ${kpi('mdi:play-circle-outline', bs.starts, caT('Gestartet'))}
        ${kpi('mdi:bell-ring-outline', bs.alarms, caT('Alarme'))}
        ${kpi('mdi:lan-disconnect', bs.failures, caT('Ausfälle'))}
      </div>
      ${sounds.length ? `<div class="st-chips st-gap">${sounds.map(([id, n]) => `<span class="st-chip"><ha-icon icon="mdi:waveform"></ha-icon>${this._escape(caSoundNames[id] ? caT(caSoundNames[id]) : id)} <b>${n}</b></span>`).join('')}</div>` : ''}
      <div class="st-list st-gap">${bs.stations.slice(0, 6).map((s) => `
        <div class="st-prow">
          <div class="st-rank"><ha-icon icon="mdi:baby-face-outline"></ha-icon></div>
          <div class="st-pmain">
            <div class="st-pname">${this._escape(s.name)}</div>
            <div class="st-bar"><span style="width:${Math.max(3, Math.round((s.seconds / max) * 100))}%"></span></div>
            <div class="st-psub">${caT('{0} · Alarme: {1} · Ausfälle: {2}', caTalk(s.seconds), s.alarms, s.failures)}</div>
          </div>
        </div>`).join('')}</div>`;
  }

  _statsQuietHtml(st, callable) {
    if (!st.quiet.length) return '';
    const days = (ts) => Math.floor((Date.now() - ts) / 86400e3);
    return `<div class="ca-section-title"><span>${caT('Lange nicht gesprochen')}</span></div><div class="ca-set-group">${st.quiet.slice(0, 5).map((p) => `
      <div class="ca-set-row">
        <ha-icon icon="mdi:account-clock-outline"></ha-icon>
        <div class="ca-set-text"><div>${this._escape(p.name)}</div><small>${caT('Zuletzt vor {0} Tagen', days(p.last))}</small></div>
        ${callable(p.id) ? `<button class="chip-btn" data-call="${this._escape(p.id)}" data-name="${this._escape(p.name)}"><ha-icon class="ca-i" icon="mdi:phone"></ha-icon> ${caT('Anrufen')}</button>` : ''}
      </div>`).join('')}</div>`;
  }

  _bindStats(container) {
    container.querySelectorAll('[data-period]').forEach((btn) => {
      btn.onclick = () => {
        this._statsPeriod = btn.dataset.period;
        safeSetStorage('chatassistant_stats_period', this._statsPeriod);
        this._updateView();
      };
    });
    container.querySelectorAll('[data-scope]').forEach((btn) => {
      btn.onclick = () => { this._statsScope = btn.dataset.scope; this._updateView(); };
    });
    container.querySelectorAll('[data-since]').forEach((btn) => {
      btn.onclick = () => this._setStatsSince(btn.dataset.since && caDayKey(new Date()));
    });
    container.querySelectorAll('[data-call]').forEach((btn) => {
      btn.onclick = () => this._startCall(btn.dataset.call, btn.dataset.name, 'video');
    });
  }

