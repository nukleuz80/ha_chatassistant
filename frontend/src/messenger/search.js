  _queueGlobalSearch(kind, delay = 300) {
    const root = this.shadowRoot;
    const query = root.querySelector('.global-input').value.trim();
    clearTimeout(this._globalSearchTimer);
    this._globalSearch = { query, kind, hits: [], next: null, loading: false, loaded: false, error: false, partial: false };
    const panel = root.querySelector('.global-search');
    root.querySelector('.local-chats').hidden = true;
    root.querySelector('.global-close').hidden = false;
    panel.hidden = false;
    panel.querySelector('.global-results').scrollTop = 0;
    caMsgSelectTab(panel, kind);
    this._renderGlobalSearch();
    if (query.length < 2) return;
    if (delay) this._globalSearchTimer = setTimeout(() => this._fetchGlobalSearch(), delay);
    else this._fetchGlobalSearch();
  }

  _closeGlobalSearch(restoreFocus = false) {
    if (!this._globalSearch) return;
    clearTimeout(this._globalSearchTimer);
    const root = this.shadowRoot;
    const input = root.querySelector('.global-input');
    if (restoreFocus) input.focus();
    input.value = '';
    this._globalSearch = null;
    root.querySelector('.global-close').hidden = true;
    root.querySelector('.global-search').hidden = true;
    root.querySelector('.global-hits').replaceChildren();
    root.querySelector('.local-chats').hidden = false;
  }

  async _fetchGlobalSearch() {
    const search = this._globalSearch;
    if (!search || search.query.length < 2 || search.loading) return;
    clearTimeout(this._globalSearchTimer);
    search.loading = true;
    search.error = false;
    this._renderGlobalSearch();
    try {
      const request = { type: 'chatassistant/messenger/search_all', query: search.query, kinds: [search.kind] };
      if (search.next) request.before = search.next;
      const result = await this._hass.callWS(request);
      if (search !== this._globalSearch) return;
      const known = new Set(search.hits.map((hit) => JSON.stringify([hit.module, hit.chat_id, String(hit.message_id)])));
      for (const hit of result.messages || []) {
        const key = JSON.stringify([hit.module, hit.chat_id, String(hit.message_id)]);
        if (hit.message_id == null || known.has(key) || this._isMessageDeleted(hit.module, hit.chat_id, hit.message_id)) continue;
        search.hits.push(hit);
        known.add(key);
      }
      search.next = result.has_more && result.next_before !== search.next ? result.next_before : null;
      search.partial = Boolean(Object.keys(result.errors || {}).length);
    } catch (err) {
      if (search !== this._globalSearch) return;
      search.error = true;
    }
    search.loaded = true;
    search.loading = false;
    this._renderGlobalSearch();
  }

  _renderGlobalSearch() {
    const search = this._globalSearch;
    const root = this.shadowRoot;
    const list = root.querySelector('.global-results');
    const buttons = list.querySelector('.global-hits');
    const status = list.querySelector('.global-status');
    const more = list.querySelector('.global-more');
    const current = root.activeElement;
    const focusedHit = current?.closest('.global-hit')?.dataset.key;
    const hadMoreFocus = current === more;
    const previousCount = buttons.childElementCount;
    let message = '';
    if (search.query.length < 2) message = caT('Gib mindestens 2 Zeichen für die Suche ein.');
    else if (search.loading || !search.loaded) message = caT('Suche läuft …');
    else if (search.error) message = caT('Die globale Suche ist fehlgeschlagen.');
    else if (!search.hits.length) message = caT('Nichts gefunden für „{0}“.', search.query);
    else message = search.hits.length === 1 ? caT('1 Treffer') : caT('{0} Treffer', search.hits.length);
    if (search.partial) message += ` ${caT('Einige Quellen waren nicht erreichbar.')}`;
    status.textContent = message;
    buttons.setAttribute('aria-busy', String(search.loading));
    buttons.innerHTML = search.hits.map((hit, index) => {
      const module = this._modules.find((mod) => mod.key === hit.module)?.name || CA_MESSENGER_MODULES[hit.module]?.label || hit.module;
      const stamp = typeof hit.ts === 'number' ? hit.ts * 1000 : hit.ts;
      const key = this._deletionKey(hit.module, hit.chat_id, hit.message_id);
      return `<button type="button" class="hit global-hit" data-hit="${index}" data-key="${caEscape(key)}">
        <span class="row"><span class="name">${caEscape(hit.chat_name || hit.chat_id)}</span><span class="time">${caEscape(caMsgTime(stamp, true))}</span></span>
        <span class="hit-text">${caEscape([module, hit.sender].filter(Boolean).join(' · '))}</span>
        <span class="hit-text">${caMsgSearchSnippet(hit.snippet, search.query) || caEscape(caT('Nachricht'))}</span>
      </button>`;
    }).join('');
    more.hidden = !search.next && !search.error;
    more.textContent = search.error ? caT('Nochmal versuchen') : caT('Mehr laden');
    more.setAttribute('aria-disabled', String(search.loading));
    if (focusedHit !== undefined) {
      const hit = Array.from(buttons.children).find((button) => button.dataset.key === focusedHit);
      (hit || root.querySelector('.global-input')).focus();
    }
    else if (hadMoreFocus && !search.loading) (buttons.children[previousCount] || (more.hidden ? root.querySelector('.global-input') : more)).focus();
  }

  async _openGlobalHit(hit) {
    if (!hit) return;
    this._closeGlobalSearch();
    if (this._modules.some((mod) => mod.key === hit.module) && this._only !== hit.module) {
      const card = this.getRootNode().host;
      if (card?._messengerEl === this) {
        card._currentTab = `chat:${hit.module}`;
        card._updateView();
      }
    }
    if (this._isOpen(hit.module, hit.chat_id)) {
      this._closeGallery();
      this._closeSearch();
      return this._jumpTo({ id: hit.message_id, anchor: hit.anchor }, true);
    }
    await this._openChat(hit.module, hit.chat_id, {
      id: hit.chat_id, module: hit.module, name: hit.chat_name || hit.chat_id,
    }, { id: hit.message_id, anchor: hit.anchor });
  }

  _wireGlobalSearch() {
    const root = this.shadowRoot;
    const input = root.querySelector('.global-input');
    const panel = root.querySelector('.global-search');
    input.addEventListener('focus', () => {
      if (!this._globalSearch) this._queueGlobalSearch('text');
    });
    input.addEventListener('click', () => {
      if (!this._globalSearch) this._queueGlobalSearch('text');
    });
    input.addEventListener('input', () => this._queueGlobalSearch(this._globalSearch?.kind || 'text'));
    root.querySelector('.global-close').addEventListener('click', () => this._closeGlobalSearch(true));
    panel.addEventListener('click', (event) => {
      const tab = event.target.closest('.g-tab');
      if (tab && tab.dataset.kind !== this._globalSearch.kind) this._queueGlobalSearch(tab.dataset.kind, 0);
      const hit = event.target.closest('.global-hit');
      if (hit) this._openGlobalHit(this._globalSearch.hits[Number(hit.dataset.hit)]);
      if (event.target.closest('.global-more')) this._fetchGlobalSearch();
    });
    root.querySelector('.list-pane').addEventListener('keydown', (event) => {
      if (event.isComposing) return;
      if (!this._globalSearch && event.target === input && ['Enter', 'ArrowDown'].includes(event.key)) {
        event.preventDefault();
        this._queueGlobalSearch('text', 0);
        return;
      }
      if (!this._globalSearch || caMsgTabKey(event)) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        this._closeGlobalSearch(true);
      } else if (event.target === input && event.key === 'Enter') {
        event.preventDefault();
        if (!this._globalSearch.loaded || this._globalSearch.error) this._fetchGlobalSearch();
        else panel.querySelector('.global-hit')?.focus();
      } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        const hit = event.target.closest('.global-hit');
        if (!hit && event.target !== input) return;
        event.preventDefault();
        const next = event.key === 'ArrowDown'
          ? (hit ? hit.nextElementSibling : panel.querySelector('.global-hit'))
          : (hit ? hit.previousElementSibling || input : panel.querySelector('.global-hit:last-child'));
        next?.focus();
      }
    });
  }

  _openSearch() {
    if (!this._open || this._selection?.busy) return;
    if (this._selection) this._batchAction('cancel');
    const bar = this.shadowRoot.querySelector('.search-bar');
    bar.hidden = false;
    const input = bar.querySelector('input');
    input.focus();
    input.select();
  }

  _closeSearch() {
    clearTimeout(this._searchRefresh);
    this._search = null;
    const root = this.shadowRoot;
    const bar = root.querySelector('.search-bar');
    if (!bar) return;
    bar.hidden = true;
    root.querySelector('.results').hidden = true;
    root.querySelector('.msgs').hidden = false;
  }

  async _runSearch(query, refresh = false) {
    const chat = this._open;
    const q = String(query || '').trim();
    if (!chat) return;
    if (q.length < 2) { this._toast(caT('Bitte mindestens 2 Zeichen eingeben.')); return; }
    const previous = refresh ? this._search : null;
    const search = { query: q, indexResults: previous?.indexResults, results: previous?.results ?? null };
    this._search = search;
    if (!refresh) this._renderResults();
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/search', module: chat.module, chat_id: String(chat.id), query: q, limit: 50 });
      if (this._open !== chat || this._search !== search) return;
      search.indexResults = res.messages || [];
      this._updateSearchResults(search);
    } catch (err) {
      if (this._open !== chat || this._search !== search) return;
      if (refresh && search.indexResults) return;
      search.results = [];
      search.error = (err && err.message) || caT('Fehler');
    }
    this._renderResults();
  }

  _updateSearchResults(search) {
    const query = search.query.toLocaleLowerCase();
    const matches = (m) => [m.text, m.sender, m.file?.name].some((value) =>
      typeof value === 'string' && value.toLocaleLowerCase().includes(query));
    const hits = new Map();
    for (const hit of search.indexResults) {
      if (hit.deleted || this._isMessageDeleted(hit.module, hit.chat_id, hit.id)) continue;
      const id = String(hit.id);
      const edit = this._messageEdits.get(id);
      const message = { ...hit };
      if (edit && this._mergeMessageEdit(message, edit) && message.text !== hit.text && !matches(message)) continue;
      hits.set(id, message);
    }
    const editedMessages = [...this._messageEdits.values()].flatMap((edit) => edit.message ? [edit.message] : []);
    for (const candidate of [...this._messages, ...editedMessages, ...(search.results || [])]) {
      if (candidate.deleted || this._isMessageDeleted(candidate.module, candidate.chat_id, candidate.id)) continue;
      const id = String(candidate.id);
      const edit = this._messageEdits.get(id);
      if (!edit || hits.has(id)) continue;
      const message = { ...candidate };
      if (this._mergeMessageEdit(message, edit) && matches(message)) hits.set(id, message);
    }
    const timestamp = (m) => (typeof m.ts === 'number' ? m.ts * 1000 : Date.parse(m.ts)) || 0;
    search.results = [...hits.values()].sort((a, b) => timestamp(b) - timestamp(a) || this._msgSort(b) - this._msgSort(a)).slice(0, 50);
  }

  _renderResults() {
    const root = this.shadowRoot;
    const box = root.querySelector('.results');
    const msgs = root.querySelector('.msgs');
    const search = this._search;
    box.hidden = !search;
    msgs.hidden = !!search;
    if (!search) return;
    const focused = box.contains(root.activeElement) ? root.activeElement.closest('.hit[data-message-id]') : null;
    const id = focused?.dataset.messageId;
    box.innerHTML = this._searchResultsHtml(search);
    if (id !== undefined) {
      const target = box.querySelector(`.hit[data-message-id="${CSS.escape(id)}"]`)
        || root.querySelector('.search-bar input');
      target.focus({ preventScroll: true });
    }
  }

  _searchResultsHtml(search) {
    if (!search.results) return `<div class="hint">${caT('Suche läuft …')}</div>`;
    if (search.error) return `<div class="hint">${caT('Suche fehlgeschlagen: {0}', caEscape(search.error))}</div>`;
    if (!search.results.length) return `<div class="hint">${caT('Nichts gefunden für „{0}“.', caEscape(search.query))}</div>`;
    const isImported = !!(this._open && String(this._open.id || '').startsWith('import_'));
    const note = isImported ? `<div class="hint small">${caT('SQLite-Archiv: durchsucht den importierten Chatverlauf.')}</div>` : (this._open && this._open.module === 'whatsapp' ? `<div class="hint small">${caT('WhatsApp: durchsucht die letzten 1000 Nachrichten sowie gespeichertes SQLite-Archiv.')}</div>` : (this._open && this._open.module === 'signal' ? `<div class="hint small">${caT('Signal: durchsucht den hier gespeicherten Verlauf.')}</div>` : (this._open && this._open.module === 'matrix' ? `<div class="hint small">${caT('Matrix: Suche auf dem Server &amp; SQLite-Archiv; verschlüsselte Räume lassen sich nicht auf dem Server durchsuchen.')}</div>` : (this._open && this._open.module === 'discord' ? `<div class="hint small">${caT('Discord: durchsucht die letzten 1000 Nachrichten &amp; SQLite-Archiv.')}</div>` : ''))));
    return `<div class="hits-count">${search.results.length === 1 ? caT('1 Treffer') : caT('{0} Treffer', search.results.length)}</div>` + search.results.map((m, i) => `
      <div class="hit" data-idx="${i}" data-message-id="${caEscape(String(m.id))}" role="button" tabindex="0">
        <div class="row"><span class="name">${caEscape(m.out ? caT('Du') : (m.sender || this._open.name || ''))}</span><span class="time">${this._editedLabel(m)}${caEscape(caMsgTime(m.ts, true))}</span></div>
        <div class="hit-text">${caMsgHighlight(this._msgPreview(m), search.query)}</div>
      </div>`).join('') + note;
  }

  _setJumped(on) {
    this._jumped = !!on;
    const btn = this.shadowRoot.querySelector('.to-latest');
    if (!btn) return;
    btn.hidden = !this._jumped;
    if (!this._jumped) btn.classList.remove('new');
  }

  async _jumpTo(hit, focus = false) {
    const chat = this._open;
    if (!chat || !hit) return;
    this._search = null;
    this._renderResults();
    const before = hit.anchor ?? hit.cursor ?? hit.id;
    const archived = hit.archived || String(before).startsWith('arch:');
    if (!archived && this._msgById(hit.id)) { this._highlight(hit.id, focus); return; }
    if (archived) focus = true;
    const box = this.shadowRoot.querySelector('.msgs');
    const revision = this._reactionRevision;
    const pollRevision = this._pollRevision;
    const request = this._historyRequest = {};
    box.dataset.loading = '1';
    try {
      const res = await this._hass.callWS({
        type: 'chatassistant/messenger/messages',
        module: chat.module,
        chat_id: String(chat.id),
        ...(archived ? { archive_context_id: String(hit.id), before } : { limit: 40, before }),
      });
      if (this._open !== chat || this._historyRequest !== request) return;
      const messages = res.messages || [];
      this._applyMessageUpdates(messages, pollRevision);
      const index = messages.findIndex((m) => String(m.id) === String(hit.id) && !m.deleted);
      if (focus && index < 0) {
        this.shadowRoot.querySelector('.info-toggle')?.focus();
        this._toast(caT('Die Nachricht konnte nicht geladen werden.'));
        return;
      }
      this._messages = messages;
      this._noMore = archived ? index < 20 : messages.length < 40;
      this._setJumped(true);
      this._renderMessages(false);
      this._applyReactionUpdates(this._messages, revision);
      this._highlight(hit.id, focus);
    } catch (err) {
      if (this._open !== chat || this._historyRequest !== request) return;
      if (focus) this.shadowRoot.querySelector('.info-toggle')?.focus();
      this._toast(caT('Die Nachricht konnte nicht geladen werden.'));
    } finally {
      if (this._historyRequest === request) delete box.dataset.loading;
    }
  }

  async _scrollToMessage(id) {
    for (let page = 0; page < 10 && !this._msgById(id) && !this._noMore; page += 1) {
      const before = this._messages.length;
      await this._loadOlder();
      if (this._messages.length === before) break;
    }
    if (this._msgById(id)) this._highlight(id);
    else this._toast(caT('Die zitierte Nachricht ist nicht mehr geladen.'));
  }

  _highlight(id, focus = false) {
    const box = this.shadowRoot.querySelector('.msgs');
    const el = Array.from(box.querySelectorAll('.msg[data-id]')).find((x) => x.dataset.id === String(id));
    if (!el) return;
    if (focus) {
      el.tabIndex = -1;
      el.focus({ preventScroll: true });
    }
    el.scrollIntoView({ block: 'center', behavior: 'smooth' });
    el.classList.remove('flash');
    void el.offsetWidth;
    el.classList.add('flash');
  }

