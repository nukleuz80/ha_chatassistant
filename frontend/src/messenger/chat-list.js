  _renderList() {
    const root = this.shadowRoot;
    root.querySelector('.new-chat').hidden = !this._shownModules().some((m) => m.new_chat && m.status === 'connected');
    root.querySelector('.new-group').hidden = !this._groupCreateModules().length;
    root.querySelector('.status-btn').hidden = !this._statusModules().length;
    root.querySelector('.new-bridge').hidden = !this.onNewBridge || this._hass?.user?.is_admin !== true
      || !this._modules.some((m) => m.status === 'connected');
    this._syncQr();
    root.querySelector('.status').innerHTML = this._statusHtml();
    const list = root.querySelector('.chat-list');
    root.querySelector('.read-unread').hidden = !this._unreadToRead().length;
    if (this._chatFilter === 'starred') {
      if (!this._starredList.loaded && !this._starredList.loading) this._loadStarredList(true);
      this._renderStarredList(list);
      return;
    }
    const copyBox = root.querySelector('.starred-copy');
    if (copyBox) copyBox.hidden = true;
    const mine = this._only ? this._chats.filter((c) => c.module === this._only) : this._chats;
    const chats = caFilterChats(mine, this._chatFilter, this._filter);
    if (!chats.length) {
      list.innerHTML = this._shownModules().some((m) => m.status === 'connected')
        ? `<div class="hint">${this._filter || this._chatFilter !== 'all' ? caT('Kein Chat gefunden.') : caT('Noch keine Chats.')}</div>`
        : '';
      return;
    }
    // Rows that did not change are kept: a new message used to rebuild all
    // rows, about 180 ms per message for 80 chats on a phone (D9)
    const old = new Map();
    for (const el of list.children) if (el._caHtml) old.set(el._caHtml, el);
    const tpl = document.createElement('template');
    const rows = chats.map((c) => {
      const active = this._open && this._chatKey(c.module, c.id) === this._chatKey(this._open.module, this._open.id);
      const reading = this._readingChat === this._chatKey(c.module, c.id);
      const unread = c.unread || 0;
      const prefix = c.last_out ? caT('Du: ') : '';
      // Like WhatsApp: the open chat shows its last message, not its own draft
      const draft = active ? '' : this._getDraft(c.module, c.id);
      const previewHtml = draft
        ? `<span class="preview-draft">${caEscape(caT('Entwurf: '))}</span>${caEscape(draft)}`
        : caEscape(prefix + (c.last_deleted || this._isMessageDeleted(c.module, c.id, c.last_message_id) ? caT('Nachricht gelöscht') : (c.last_text || '')));
      return `
        <div class="chat ${active ? 'active' : ''} ${reading ? 'reading' : ''}" data-module="${caEscape(c.module)}" data-id="${caEscape(c.id)}">
          ${this._chatAvatar(c, true)}
          <div class="chat-main" role="button" tabindex="0">
            <div class="row">
              <span class="name">${c.pinned ? '<ha-icon class="ca-i" icon="mdi:pin"></ha-icon> ' : ''}${caEscape(c.name || caT('Unbekannt'))}${c.muted ? ' <ha-icon class="ca-i" icon="mdi:bell-off-outline"></ha-icon>' : ''}</span>
              <span class="time ${unread && !c.muted ? 'unread' : ''}">${caEscape(caMsgTime(c.last_ts, true))}</span>
            </div>
            <div class="row">
              <span class="preview">${previewHtml}</span>
              <span class="preview typing" hidden>${caT('Schreibt …')}</span>
              ${c.mentioned_me ? `<span class="mention-at" title="${caT('Du wurdest erwähnt')}">@</span>` : ''}
              ${unread ? `<span class="count ${c.muted ? 'muted' : ''}">${unread > 999 ? '999+' : unread}</span>` : ''}
            </div>
          </div>
          ${unread && !String(c.id || '').startsWith('import_') ? `<button type="button" class="icon-btn read-chat" title="${caT('Vorlesen')}" aria-label="${caEscape(caT('{0} vorlesen', c.name || caT('Chat')))}"><ha-icon icon="mdi:volume-high"></ha-icon></button>` : ''}
        </div>`;
    });
    const nodes = rows.map((html) => {
      const key = html.trim();
      const kept = old.get(key);
      if (kept) { old.delete(key); return kept; }
      tpl.innerHTML = key;
      const el = tpl.content.firstElementChild;
      el._caHtml = key;
      return el;
    });
    // Move only what changed place; usually one chat jumps to the top
    let cur = list.firstElementChild;
    for (const el of nodes) {
      if (el === cur) cur = cur.nextElementSibling;
      else list.insertBefore(el, cur);
      if (this._typing.size) this._renderTypingPreview(el, el.dataset.module, el.dataset.id);
      const avatar = el.querySelector('.chat-avatar-photo[data-media]');
      if (avatar) {
        this._loadMedia(avatar);
        avatar.removeAttribute('data-media');
      }
    }
    while (cur) {
      const next = cur.nextElementSibling;
      cur.remove();
      cur = next;
    }
  }

  async _loadStarredList(reset = false) {
    if (!this._hass || this._starredList.loading) return;
    const offset = reset ? 0 : (this._starredList.items?.length || 0);
    this._starredList.loading = true;
    this._renderList();
    try {
      const payload = { type: 'chatassistant/messenger/starred/list', limit: 30, offset };
      if (this._only) payload.module = this._only;
      const res = await this._hass.callWS(payload);
      const next = Array.isArray(res?.items) ? res.items : [];
      this._starredList = {
        items: reset ? next : [...(this._starredList.items || []), ...next],
        total: Number(res?.total || 0),
        has_more: !!res?.has_more,
        loading: false,
        loaded: true,
      };
    } catch (err) {
      this._starredList.loading = false;
      this._starredList.loaded = true;
      this._toast(caT('Markierte Nachrichten konnten nicht geladen werden.'));
    }
    this._renderList();
  }

  _renderStarredList(list) {
    const items = this._starredList.items || [];
    if (this._starredList.loading && !items.length) {
      list.innerHTML = `<div class="hint">${caT('Lade markierte Nachrichten …')}</div>`;
      return;
    }
    const q = String(this._filter || '').trim().toLowerCase();
    const visible = items
      .map((item, idx) => ({ item, idx }))
      .filter(({ item }) => !q || `${item.chat_name || ''} ${item.sender || ''} ${item.text || ''}`.toLowerCase().includes(q));
    if (!visible.length) {
      list.innerHTML = `<div class="hint">${caT('Keine markierten Nachrichten.')}</div>`;
      return;
    }
    list.innerHTML = visible.map(({ item, idx }) => {
      const title = item.chat_name || item.chat_id || caT('Chat');
      const body = `${item.sender ? `${item.sender}: ` : ''}${item.text || (item.media ? caT('Medienanhang') : caT('Nachricht'))}`;
      return `<div class="starred-item" data-sidx="${idx}" role="button" tabindex="0">
        <div class="starred-main">
          <div class="starred-head"><span class="starred-chat">⭐ ${caEscape(title)}</span><span>${caEscape(caMsgTime(item.ts, true))}</span></div>
          <div class="starred-text">${caEscape(body)}</div>
        </div>
        <button type="button" class="icon-btn unstar-btn" title="${caT('Markierung entfernen')}" aria-label="${caT('Markierung entfernen')}"><ha-icon icon="mdi:star-off-outline"></ha-icon></button>
      </div>`;
    }).join('') + (this._starredList.has_more ? `<button type="button" class="starred-more">${caT('Mehr laden')}</button>` : '');
  }

  async _unstarFromList(item) {
    if (!this._hass) return;
    try {
      await this._hass.callWS({
        type: 'chatassistant/messenger/unstar',
        module: item.module,
        chat_id: String(item.chat_id),
        message_id: String(item.message_id),
      });
      this._starredList.items = (this._starredList.items || []).filter(
        (x) => !(x.module === item.module && String(x.chat_id) === String(item.chat_id) && String(x.message_id) === String(item.message_id))
      );
      if (this._open && this._open.module === item.module && String(this._open.id) === String(item.chat_id)) {
        const msg = this._msgById(item.message_id);
        if (msg) {
          msg.starred = false;
          this._renderMessages(false);
        }
      }
      this._renderList();
    } catch (err) {
      this._toast(caT('Markieren fehlgeschlagen: {0}', err?.message || err));
    }
  }

  async _openStarredItem(item) {
    const chat = this._findChat(item.module, item.chat_id);
    if (chat) {
      await this._openChat(chat.module, chat.id);
      if (this._msgById(item.message_id)) {
        const copyBox = this.shadowRoot.querySelector('.starred-copy');
        if (copyBox) copyBox.hidden = true;
        this._highlight(item.message_id);
        return;
      }
    }
    this._showStarredCopy(item);
  }

  _showStarredCopy(item) {
    const box = this.shadowRoot.querySelector('.starred-copy');
    if (!box) return;
    const title = item.chat_name || item.chat_id || caT('Chat');
    const meta = [title, item.sender, caMsgTime(item.ts, true)].filter(Boolean).join(' · ');
    box.innerHTML = `<div class="starred-copy-head"><span>⭐ ${caEscape(meta)}</span><button type="button" class="icon-btn starred-copy-close" aria-label="${caT('Schließen')}"><ha-icon icon="mdi:close"></ha-icon></button></div>
      <div class="starred-copy-body">${caEscape(item.text || (item.media ? caT('Medienanhang') : caT('Nachricht')))}</div>`;
    box.hidden = false;
  }

