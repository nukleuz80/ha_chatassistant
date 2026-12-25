  _renderHeader() {
    const head = this.shadowRoot.querySelector('.chat-head');
    const chat = this._open;
    if (!chat) {
      head.innerHTML = '';
      return;
    }
    const info = CA_MESSENGER_MODULES[chat.module] || { label: chat.module };
    const isImported = String(chat.id || '').startsWith('import_');
    const kind = isImported ? caT('Archiv (nur Lesen)') : ({ group: caT('Gruppe'), channel: caT('Kanal'), bot: 'Bot', user: '' }[chat.kind] || '');
    const label = caEscape([info.label, kind].filter(Boolean).join(' · '));
    head.innerHTML = `
      <button class="icon-btn back" aria-label="${caT('Zurück')}"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
      <button type="button" class="info-toggle" aria-haspopup="dialog" aria-label="${caEscape(caT('Chat-Info zu {0} öffnen', chat.name || caT('Unbekannt')))}">
        ${this._chatAvatar(chat)}
        <span class="head-main">
          <span class="name">${caEscape(chat.name || caT('Unbekannt'))}</span>
          <span class="sub" role="status" data-label="${label}">${label}</span>
        </span>
        <ha-icon icon="mdi:information-outline" aria-hidden="true"></ha-icon>
      </button>
      <button class="icon-btn search-toggle" title="${caT('Im Chat suchen')}" aria-label="${caT('Im Chat suchen')}"><ha-icon icon="mdi:magnify"></ha-icon></button>`;
    this._renderActivityHeader();
    const avatar = head.querySelector('.chat-avatar-photo');
    if (avatar) this._loadMedia(avatar);
  }

  _openArchive() {
    const panel = this.shadowRoot.querySelector('.archive-panel');
    if (!panel) return;
    panel.hidden = false;
    this._refreshArchive();
  }

  _closeArchive() {
    const panel = this.shadowRoot.querySelector('.archive-panel');
    if (panel) panel.hidden = true;
  }

  async _refreshArchive() {
    if (!this._hass) return;
    const statsEl = this.shadowRoot.querySelector('.arch-stats');
    const chatsEl = this.shadowRoot.querySelector('.arch-chats');
    try {
      const [stats, chatRes] = await Promise.all([
        this._hass.callWS({ type: 'chatassistant/messenger/archive/stats' }),
        this._hass.callWS({ type: 'chatassistant/messenger/archive/chats', limit: 100 }),
      ]);
      const mb = ((stats.db_bytes || 0) / (1024 * 1024)).toFixed(2);
      const stateLabel = stats.enabled
        ? caT('Live-Archivierung aktiv ({0})', stats.retention_days > 0 ? caT('{0} Tage Aufbewahrung', stats.retention_days) : caT('unbegrenzt'))
        : caT('Live-Archivierung aus (in Integration → Datenschutz aktivierbar)');
      statsEl.innerHTML = `<strong>${Number(stats.total_messages || 0)}</strong> ${caT('Nachrichten in')} <strong>${Number(stats.total_chats || 0)}</strong> Chats · ${mb} MB · ${caEscape(stateLabel)}`;
      const rows = (chatRes && chatRes.chats) || [];
      chatsEl.innerHTML = rows.length ? rows.map((c) => {
        const modLabel = (CA_MESSENGER_MODULES[c.module] || {}).label || c.module;
        const label = c.name || c.id;
        return `<div class="arch-chat" data-module="${caEscape(c.module)}" data-id="${caEscape(c.id)}" data-name="${caEscape(label)}" role="button" tabindex="0">
          <div class="arch-meta"><strong>${caEscape(label)}</strong><span>${caEscape(modLabel)} · ${caT('{0} Nachr.', Number(c.count || 0))}</span></div>
          <div class="arch-snip">${caEscape(caMsgTime(c.last_ts, true))}</div>
        </div>`;
      }).join('') : `<div class="hint">${caT('Noch keine archivierten oder importierten Nachrichten.')}</div>`;
    } catch (err) {
      statsEl.textContent = caT('Archiv-Status nicht verfügbar: {0}', (err && err.message) || caT('Adminrechte erforderlich'));
      chatsEl.innerHTML = '';
    }
  }

  async _runArchiveSearch() {
    if (!this._hass) return;
    const q = (this.shadowRoot.querySelector('.arch-q').value || '').trim();
    const resEl = this.shadowRoot.querySelector('.arch-results');
    if (q.length < 2) { this._toast(caT('Bitte mindestens 2 Zeichen eingeben.')); return; }
    resEl.innerHTML = `<div class="hint">${caT('Suche …')}</div>`;
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/archive/search', query: q, limit: 50 });
      const msgs = (res?.messages || []).filter((m) => !m.deleted && !this._isMessageDeleted(m.module, m.chat_id, m.id));
      resEl.innerHTML = msgs.length ? msgs.map((m) => {
        const title = m.chat_name || m.chat_id;
        return `<div class="arch-hit" data-anchor="${caEscape(m.anchor)}" data-module="${caEscape(m.module)}" data-id="${caEscape(m.chat_id)}" data-message-id="${caEscape(String(m.id))}" data-name="${caEscape(title)}" role="button" tabindex="0">
          <div class="arch-meta"><strong>${caEscape(title)}${m.sender ? ` · ${caEscape(m.sender)}` : ''}</strong><span>${caEscape(caMsgTime(m.ts, true))}</span></div>
          <div class="arch-snip">${caMsgHighlight(this._msgPreview(m), q)}</div>
        </div>`;
      }).join('') : `<div class="hint">${caT('Keine Treffer im Archiv für „{0}“.', caEscape(q))}</div>`;
    } catch (err) {
      resEl.innerHTML = `<div class="hint">${caT('Archiv-Suche fehlgeschlagen: {0}', caEscape((err && err.message) || ''))}</div>`;
    }
  }

  async _importWhatsappArchive() {
    if (!this._hass) return;
    const fileInput = this.shadowRoot.querySelector('.arch-file');
    const nameInput = this.shadowRoot.querySelector('.arch-import-name');
    const btn = this.shadowRoot.querySelector('[data-arch="import"]');
    const file = fileInput && fileInput.files && fileInput.files[0];
    if (!file) { this._toast(caT('Bitte zuerst eine .txt- oder .zip-Exportdatei auswählen.')); return; }
    btn.disabled = true;
    try {
      const dataUrl = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ''));
        reader.onerror = () => reject(new Error(caT('Datei konnte nicht gelesen werden')));
        reader.readAsDataURL(file);
      });
      const b64 = dataUrl.includes(',') ? dataUrl.split(',')[1] : dataUrl;
      const res = await this._hass.callWS({
        type: 'chatassistant/messenger/archive/import_whatsapp',
        filename: file.name,
        content_base64: b64,
        chat_name: (nameInput.value || '').trim(),
      });
      const inserted = Number(res.inserted || 0);
      const parsed = Number(res.parsed || 0);
      const skipped = Math.max(0, parsed - inserted);
      this._toast(caT('Importiert: {0} neu, {1} bereits vorhanden.', inserted, skipped), true);
      fileInput.value = '';
      nameInput.value = '';
      await this._refreshArchive();
    } catch (err) {
      this._toast(caT('WhatsApp-Import fehlgeschlagen: {0}', (err && err.message) || ''));
    } finally {
      btn.disabled = false;
    }
  }

  async _openArchivedChat(module, id, name, hit = null) {
    this._closeArchive();
    await this._openChat(module, id, { id, module, name: name || id }, hit);
  }

