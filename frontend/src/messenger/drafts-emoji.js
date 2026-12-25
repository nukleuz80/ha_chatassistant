  _loadChatFilter() {
    try {
      const val = localStorage.getItem('ca_chat_filter');
      return ['all', 'unread', 'group', 'channel', 'pinned', 'starred'].includes(val) ? val : 'all';
    } catch (err) {
      return 'all';
    }
  }

  _setChatFilter(kind) {
    if (!['all', 'unread', 'group', 'channel', 'pinned', 'starred'].includes(kind)) return;
    this._chatFilter = kind;
    try { localStorage.setItem('ca_chat_filter', kind); } catch (err) { /* ignore */ }
    this.shadowRoot.querySelectorAll('.chat-filter').forEach((btn) => {
      const on = btn.dataset.cfilter === kind;
      btn.classList.toggle('on', on);
      btn.setAttribute('aria-selected', String(on));
    });
    if (kind === 'starred') this._loadStarredList(true);
    else this._renderList();
  }

  _draftStorageKey() {
    const uid = (this._hass && this._hass.user && this._hass.user.id) || 'anon';
    return `ca_drafts_${uid}`;
  }

  _loadDrafts() {
    try {
      const raw = localStorage.getItem(this._draftStorageKey());
      return caDraftPrune(raw ? JSON.parse(raw) : {});
    } catch (err) {
      return {};
    }
  }

  _getDraft(module, chatId) {
    const map = this._loadDrafts();
    const item = map[`${module}|${String(chatId)}`];
    return item ? item.text : '';
  }

  _saveDraft(chat, text) {
    if (!chat) return;
    const key = `${chat.module}|${String(chat.id)}`;
    const map = this._loadDrafts();
    const trimmed = String(text || '');
    if (trimmed.trim()) map[key] = { text: trimmed, ts: Date.now() };
    else delete map[key];
    try { localStorage.setItem(this._draftStorageKey(), JSON.stringify(caDraftPrune(map))); } catch (err) { /* ignore */ }
  }

  _recentEmojis() {
    try {
      const raw = JSON.parse(localStorage.getItem('ca_recent_emojis') || '[]');
      return Array.isArray(raw) ? raw.slice(0, 16) : [];
    } catch (err) {
      return [];
    }
  }

  _rememberEmoji(emoji) {
    const list = [emoji, ...this._recentEmojis().filter((e) => e !== emoji)].slice(0, 16);
    try { localStorage.setItem('ca_recent_emojis', JSON.stringify(list)); } catch (err) { /* ignore */ }
  }

  _openEmojiPop() {
    this._closeMentionPop();
    this._closeAttachPop();
    this._emojiPop = true;
    this._renderEmojiPop();
  }

  _closeEmojiPop() {
    this._emojiPop = false;
    const pop = this.shadowRoot.querySelector('.emoji-pop');
    if (pop) { pop.hidden = true; pop.innerHTML = ''; }
  }

  _renderEmojiPop() {
    const pop = this.shadowRoot.querySelector('.emoji-pop');
    if (!pop) return;
    const cats = [{ cat: 'recent', label: '🕒', items: this._recentEmojis() }, ...CA_EMOJI_CATALOG];
    pop.innerHTML = `
      <div class="emoji-head">
        <input type="search" class="emoji-search" placeholder="${caT('Emoji suchen')}" aria-label="${caT('Emoji suchen')}">
        <button type="button" class="icon-btn emoji-close" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
      </div>
      <div class="emoji-cats">${cats.map((c) => `<button type="button" class="emoji-cat ${this._emojiCat === c.cat ? 'on' : ''}" data-cat="${c.cat}" aria-label="${caEscape(c.cat)}">${c.label}</button>`).join('')}</div>
      <div class="emoji-grid"></div>`;
    pop.hidden = false;
    this._renderEmojiGrid('');
  }

  _renderEmojiGrid(query) {
    const grid = this.shadowRoot.querySelector('.emoji-grid');
    if (!grid) return;
    const q = String(query || '').trim().toLowerCase();
    let items = [];
    if (q) {
      items = CA_EMOJI_CATALOG.filter((c) => c.cat.includes(q)).flatMap((c) => c.items);
      if (!items.length) items = CA_EMOJI_CATALOG.flatMap((c) => c.items).filter((e) => e.includes(q));
    } else if (this._emojiCat === 'recent') {
      items = this._recentEmojis();
    } else {
      const group = CA_EMOJI_CATALOG.find((c) => c.cat === this._emojiCat) || CA_EMOJI_CATALOG[0];
      items = group.items;
    }
    grid.innerHTML = items.length
      ? items.map((e) => `<button type="button" class="emoji-item" data-emoji="${e}" aria-label="${e}">${e}</button>`).join('')
      : `<div class="hint small">${caT('Keine Emojis gefunden.')}</div>`;
  }

  _insertEmoji(emoji) {
    const input = this.shadowRoot.querySelector('textarea');
    if (!input || !emoji) return;
    const res = caInsertAtCursor(input.value, input.selectionStart, input.selectionEnd, emoji);
    input.value = res.text;
    input.setSelectionRange(res.cursor, res.cursor);
    this._rememberEmoji(emoji);
    this._saveDraft(this._open, input.value);
    this._autoGrow(input);
    this._renderComposer();
    input.focus();
  }

