  // '' = this device, else a speaker from the settings (v2.58.0)
  _readTargets() {
    return (this._readInfo && this._readInfo.targets) || [];
  }

  _readTarget() {
    let saved = '';
    try { saved = localStorage.getItem('chatassistant_read_target') || ''; } catch (err) { /* private mode */ }
    return this._readTargets().some((t) => t.entity_id === saved) ? saved : '';
  }

  _setReadTarget(entityId) {
    try { localStorage.setItem('chatassistant_read_target', entityId || ''); } catch (err) { /* private mode */ }
  }

  _toggleReadPop(show) {
    const pop = this.shadowRoot.querySelector('.read-pop');
    const open = show ?? pop.hidden;
    if (!open) { pop.hidden = true; return; }
    const current = this._readTarget();
    const opts = [{ entity_id: '', name: caT('Dieses Gerät'), echo: false }, ...this._readTargets()];
    pop.innerHTML = `<div class="read-pop-title">${caT('Vorlesen auf')}</div>${opts.map((t) => `
      <button type="button" class="read-opt ${t.entity_id === current ? 'on' : ''}" data-target="${caEscape(t.entity_id)}">
        <ha-icon icon="mdi:${t.entity_id ? (t.echo ? 'speaker-message' : 'speaker') : 'cellphone-sound'}"></ha-icon>${caEscape(t.name)}
      </button>`).join('')}`;
    pop.hidden = false;
  }

  async _startReader(items) {
    items = items.filter((it) => !this._isMessageDeleted(it.module, it.chatId, it.msg));
    if (!items.length) return;
    const target = this._readTarget();
    if (target) {
      this._reader.stop();
      const name = (this._readTargets().find((t) => t.entity_id === target) || {}).name || target;
      try {
        await this._hass.callWS({ type: 'chatassistant/read/speak', target, texts: items.map((it) => it.text).slice(0, 200) });
        this._toast(caT('Wird auf {0} vorgelesen.', name), true);
        items.forEach((it) => { if (typeof it.done === 'function') it.done(); });
      } catch (err) {
        this._toast(caT('Vorlesen auf {0} ging nicht: {1}', name, (err && err.message) || ''));
      }
      return;
    }
    try {
      const info = this._readInfo || {};
      this._reader.start(this._hass, items, { engine: info.engine, language: info.language });
    } catch (err) {
      this._toast(err.message);
    }
  }

  _renderReader(error) {
    if (error) this._toast(caT('Vorlesen ging nicht: {0}', error));
    const r = this._reader;
    const bar = this.shadowRoot.querySelector('.reader-bar');
    if (!bar) return;
    bar.hidden = !r.active;
    bar.querySelector('.reader-label').textContent = r.label;
    const pause = bar.querySelector('[data-read="pause"]');
    pause.setAttribute('aria-label', r.paused ? caT('Weiter') : caT('Pause'));
    pause.innerHTML = `<ha-icon icon="mdi:${r.paused ? 'play' : 'pause'}"></ha-icon>`;
    const cur = r._current;
    const chatKey = r.active && cur && cur.group ? cur.group : null;
    if (chatKey !== this._readingChat) {
      this._readingChat = chatKey;
      this._renderList();
    }
    this.shadowRoot.querySelectorAll('.msg.reading').forEach((el) => el.classList.remove('reading'));
    if (r.active && cur && cur.msg && this._isOpen(cur.module, cur.chatId)) {
      const el = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(cur.msg)}"]`);
      if (el) el.classList.add('reading');
    }
  }

  async _markRead(chat) {
    if (!chat) return;
    const had = chat.unread;
    chat.unread = 0;
    if (had) { this._renderList(); this._emitUnread(); }
    try {
      await this._hass.callWS({ type: 'chatassistant/messenger/mark_read', module: chat.module, chat_id: String(chat.id) });
    } catch (err) {
      /* not critical */
    }
  }

