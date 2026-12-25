  _txTitle(item) {
    return String((item && item.title) || caT('Gespräch')).replace(/^Gespräch\s+/, '');
  }

  _txWhen(item) {
    const t = Number(item && item.started) || 0;
    if (!t) return '';
    const d = new Date(t > 1e12 ? t : t * 1000);
    return `${caMsgDayLabel(d)}, ${caFmt({ hour: '2-digit', minute: '2-digit' }).format(d)}`;
  }

  _txDuration(item) {
    const a = Number(item && item.started) || 0;
    const b = Number(item && item.ended) || 0;
    return a && b > a ? caDuration(Math.round(b - a)) : '';
  }

  _txItemHtml(item, compact = false, excerpt = '') {
    const meta = [this._txWhen(item), this._txDuration(item), `${item.lines || 0} ${item.lines === 1 ? caT('Zeile') : caT('Zeilen')}`].filter(Boolean).join(' · ');
    const preview = excerpt ? [] : (item.preview || []).slice(0, compact ? 2 : 3);
    const count = Number(item.suggestion_count) || 0;
    return `
      <div class="ca-tx-item" data-file="${this._escape(item.filename)}" data-link-id="${this._escape(item.link_id || '')}">
        <div class="ca-tx-head">
          <button type="button" class="ca-tx-head ca-tx-open" aria-label="${caT('Protokoll {0} öffnen', this._escape(this._txTitle(item)))}">
          <span class="ca-tx-icon"><ha-icon icon="${item.conference ? 'mdi:account-group' : 'mdi:text-box-outline'}"></ha-icon></span>
          <span class="ca-tx-titles">
            <span class="ca-tx-title">${this._escape(this._txTitle(item))}</span>
            <span class="ca-tx-meta">${item.partial ? `<span class="ca-tag">${caT('Teil')}</span> ` : ''}${item.test ? '<span class="ca-tag">Test</span> ' : ''}${item.brainstorm ? `<span class="ca-tag" title="${caT('In Brainstorm übernommen')}">💡 ${Number(item.brainstorm)}</span> ` : ''}${this._escape(meta)}</span>
          </span>
          </button>
          <button class="ca-icon-btn ghost ca-tx-dl" data-file="${this._escape(item.filename)}" title="${caT('Herunterladen')}" aria-label="${caT('Protokoll herunterladen')}"><ha-icon icon="mdi:download"></ha-icon></button>
          ${!compact && this._hass && this._hass.user && this._hass.user.is_admin ? `<button class="ca-icon-btn ghost ca-tx-del" data-file="${this._escape(item.filename)}" title="${caT('Löschen')}" aria-label="${caT('Protokoll löschen')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>` : ''}
        </div>
        ${excerpt ? `<button type="button" class="ca-tx-hit"><span>${/^\[/.test(excerpt) ? '' : '… '}${caMsgHighlight(excerpt, this._txFilter)}</span></button>` : ''}
        ${preview.length ? `<div class="ca-tx-preview">${preview.map((line) => {
          const i = line.indexOf(': ');
          return i > 0 ? `<div><b>${this._escape(line.slice(0, i))}:</b> ${this._escape(line.slice(i + 2))}</div>` : `<div>${this._escape(line)}</div>`;
        }).join('')}</div>` : ''}
        ${item.suggestion_note ? `<div class="ca-tx-note"><b>${caT('Vorschläge')}:</b> ${this._escape(item.suggestion_note)}</div>` : ''}
        ${count ? `<button type="button" class="ca-subtab ca-tx-suggestions">${count === 1 ? caT('1 Vorschlag') : caT('{0} Vorschläge', count)}</button>` : ''}
      </div>`;
  }

  _lastTranscriptHtml() {
    const last = (this._transcripts || [])[0];
    if (!last || !this._may('history')) return '';
    return `<div class="ca-section-title"><span>${caT('Letztes Protokoll')}</span><button class="ca-link" id="btnAllTranscripts">${caT('Alle anzeigen')}</button></div>${this._txItemHtml(last, true)}`;
  }

  _transcriptsTabHtml() {
    const all = this._transcripts || [];
    return `
      <div class="ca-note"><ha-icon icon="mdi:closed-caption-outline"></ha-icon><span>${caT('Im Gespräch auf')} <b>CC</b> ${caT('tippen: Nach Zustimmung aller wird mitgeschrieben. Jedes Protokoll lässt sich hier ansehen, herunterladen (Text, Markdown, Untertitel) und vom KI-Assistenten auswerten.')}</span></div>
      ${all.length > 4 ? `<input type="search" class="ca-search ca-tx-search" id="txSearch" maxlength="100" placeholder="${caT('Protokolle durchsuchen …')}" aria-label="${caT('Protokolle durchsuchen')}" value="${this._escape(this._txFilter || '')}" />` : ''}
      <div class="ca-tx-status" id="txStatus" role="status">${this._txStatusText()}</div>
      <div class="ca-list" id="txList">${this._txListHtml()}</div>`;
  }

  // The running or finished full-text search, if it still belongs to what is typed
  _currentTxSearch() {
    const search = this._txSearch;
    return search && search.query === (this._txFilter || '').trim() ? search : null;
  }

  _txStatusText() {
    const search = this._currentTxSearch();
    if (search && search.loading) return caT('Der Gesprächstext wird durchsucht …');
    return search && search.error ? caT('Der Gesprächstext ließ sich nicht durchsuchen. Titel, Namen und Vorschau wurden geprüft.') : '';
  }

  _txListHtml() {
    if (this._transcriptsLoaded === false) return `<div class="ca-empty"><ha-icon icon="mdi:timer-sand"></ha-icon><div>${caT('Lädt …')}</div></div>`;
    const all = this._transcripts || [];
    const q = (this._txFilter || '').trim().toLowerCase();
    const search = this._currentTxSearch();
    const hits = (search && search.hits) || new Map();
    const list = q ? all.filter((t) => hits.has(t.link_id) || [t.title, ...(t.names || []), ...(t.preview || [])].join(' ').toLowerCase().includes(q)) : all;
    if (list.length) return list.map((t) => this._txItemHtml(t, false, hits.get(t.link_id))).join('');
    if (search && (search.loading || search.error)) return '';
    return `<div class="ca-empty"><ha-icon icon="mdi:text-box-outline"></ha-icon><div>${q ? caT('Nichts gefunden.') : caT('Noch keine Protokolle.')}</div></div>`;
  }

  // Replaces only the hits, so the keyboard stays open while typing on a phone
  _updateTxList() {
    if (this._broadcastSync('_updateTxList')) return;
    const list = this.shadowRoot && this.shadowRoot.getElementById('txList');
    if (!list) return;
    const focused = this.shadowRoot.activeElement;
    const input = this.shadowRoot.getElementById('txSearch');
    if (input && input !== focused) input.value = this._txFilter || '';
    this.shadowRoot.getElementById('txStatus').textContent = this._txStatusText();
    list.innerHTML = this._txListHtml();
    this._bindTranscriptRows(list, focused);
  }

  _queueTranscriptSearch(value) {
    clearTimeout(this._txSearchTimer);
    this._txFilter = value;
    const query = value.trim();
    const search = query.length > 1 && this._signaling ? { query, loading: true, hits: null, error: false } : null;
    this._txSearch = search;
    this._updateTxList();
    if (search) this._txSearchTimer = setTimeout(() => this._searchTranscripts(search), 300);
  }

  async _searchTranscripts(search) {
    try {
      const res = await this._signaling.searchTranscripts(search.query);
      search.hits = new Map(((res && res.matches) || []).map((m) => [m.link_id, m.excerpt]));
    } catch (_err) {
      search.error = true;
    }
    search.loading = false;
    // Typed on in the meantime: a newer search answers
    if (this._txSearch === search) this._updateTxList();
  }

