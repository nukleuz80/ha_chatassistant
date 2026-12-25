  _msgById(id) {
    return this._messages.find((m) => String(m.id) === String(id));
  }

  _msgPreview(m) {
    if (!m) return '';
    if (m.deleted) return caT('Nachricht gelöscht');
    if (m.contact) return m.contact.name || caT('Kontakt');
    if (m.poll) return m.poll.question || caT('Umfrage');
    if (m.kind === 'gif') return caT('GIF');
    const label = m.media ? (CA_MSG_MEDIA_LABELS[m.media] || '📎') : '';
    if (m.file && m.file.name && m.media === 'document') return `📎 ${m.file.name}${m.text ? ` ${m.text}` : ''}`;
    return [label, m.text || ''].filter(Boolean).join(' ');
  }

  _setReply(m) {
    this._reply = m ? { id: m.id, text: this._msgPreview(m).slice(0, 200), sender: m.out ? caT('Du') : (m.sender || this._open?.name || '') } : null;
    const bar = this.shadowRoot.querySelector('.reply-bar');
    bar.hidden = !this._reply;
    bar.innerHTML = this._reply ? `
      <div class="bar-text"><strong>↩ ${caEscape(this._reply.sender || caT('Antwort'))}</strong><span>${caEscape(this._reply.text || '…')}</span></div>
      <button type="button" class="icon-btn" data-act="cancel-reply" aria-label="${caT('Antwort abbrechen')}"><ha-icon icon="mdi:close"></ha-icon></button>` : '';
    if (m) {
      const input = this.shadowRoot.querySelector('textarea');
      if (input) input.focus();
    }
  }

  _canViewOnce(file) {
    const module = this._modules.find((m) => m.key === this._open?.module);
    return !!module?.capabilities?.includes('view_once')
      && /^(image\/(jpeg|png)|video\/.+)$/.test(file?.type || '')
      // Telegram offers it in private chats only
      && (module.key !== 'telegram' || !['group', 'channel'].includes(this._open.kind));
  }

  _setAttach(file) {
    if (file && !this._supports('media_send')) return;
    if (this._attachUrl) { URL.revokeObjectURL(this._attachUrl); this._attachUrl = null; }
    if (file !== this._attach) this._attachOnce = false;
    this._attach = file || null;
    const bar = this.shadowRoot.querySelector('.attach-bar');
    if (!bar) return;
    bar.hidden = !file;
    if (!file) { bar.innerHTML = ''; this._renderComposer(); return; }
    const isImage = file.size <= this._uploadLimit() && /^image\/(jpeg|png|webp|gif)$/.test(file.type);
    if (isImage) this._attachUrl = URL.createObjectURL(file);
    bar.innerHTML = `
      ${isImage ? `<img class="thumb" alt="" src="${caEscape(this._attachUrl)}">` : '<span class="file-icon"><ha-icon class="ca-i" icon="mdi:paperclip"></ha-icon></span>'}
      <div class="bar-text"><strong>${caEscape(file.name || caT('Bild'))}</strong>${caFileMeter(file.size, this._uploadLimit())}<span${this._attachOnce ? ' class="once-note"' : ''} role="status">${this._attachOnce ? caT('Der Empfänger kann das nur einmal ansehen.') : caT('Text wird als Bildunterschrift gesendet')}</span></div>
      ${this._canViewOnce(file) ? `<button type="button" class="icon-btn once-btn${this._attachOnce ? ' on' : ''}" data-act="toggle-once" aria-pressed="${this._attachOnce}" title="${caT('Nur einmal ansehen')}" aria-label="${caT('Nur einmal ansehen')}"><ha-icon icon="mdi:numeric-1-circle-outline"></ha-icon></button>` : ''}
      <button type="button" class="icon-btn" data-act="cancel-attach" aria-label="${caT('Anhang entfernen')}"><ha-icon icon="mdi:close"></ha-icon></button>`;
    this._renderComposer();
  }

  _canRecord() {
    return !!(window.MediaRecorder && navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  }

  _renderComposer() {
    const root = this.shadowRoot;
    const send = root.querySelector('.send');
    const input = root.querySelector('textarea');
    const composer = root.querySelector('.composer');
    const recBar = root.querySelector('.rec-bar');
    if (!send || !input) return;
    const readOnly = !!(this._open && String(this._open.id || '').startsWith('import_'));
    if (composer) composer.hidden = readOnly;
    const recording = !readOnly && !!this._rec;
    recBar.hidden = !recording;
    composer.classList.toggle('recording', recording);
    const mic = !this._attach && !(input.value || '').trim() && this._supports('voice_send') && this._canRecord();
    send.dataset.mode = mic ? 'mic' : 'send';
    send.innerHTML = this._sending ? '…' : `<ha-icon icon="mdi:${mic ? 'microphone' : 'send'}"></ha-icon>`;
    send.setAttribute('aria-label', mic ? caT('Sprachnachricht aufnehmen') : caT('Senden'));
    send.disabled = this._sending || readOnly || this._attach?.size > this._uploadLimit();
    const attach = root.querySelector('.attach');
    const hasMenu = this._hasAttachmentMenu();
    attach.hidden = !this._supports('media_send') && !hasMenu;
    if (hasMenu) {
      attach.setAttribute('aria-haspopup', 'menu');
      attach.setAttribute('aria-expanded', String(this._attachPop));
    } else {
      attach.removeAttribute('aria-haspopup');
      attach.removeAttribute('aria-expanded');
    }
    attach.disabled = this._sending || readOnly;
    const tlBtn = root.querySelector('.translate-out');
    const tlLang = this._open ? this._chatLang[this._chatKey(this._open.module, this._open.id)] : '';
    if (tlBtn) {
      tlBtn.hidden = readOnly || recording || !this._tl?.enabled || !tlLang
        || tlLang === this._tl.language || !(input.value || '').trim();
      const label = `${caT('In {0} übersetzen', String(tlLang || '').toUpperCase())} (${caT('Experimentell')})`;
      tlBtn.title = label;
      tlBtn.setAttribute('aria-label', label);
      tlBtn.disabled = this._sending || this._tlComposing;
    }
    const sched = root.querySelector('.schedule');
    if (sched) sched.hidden = readOnly || recording || !!this._attach || !(input.value || '').trim();
    if (sched && sched.hidden && this._schedPop) this._closeSchedPop();
    const chat = this._open;
    const showPreview = chat && chat.kind !== 'channel' && !readOnly && !recording
      && !this._draftLinkDismissed.has(this._chatKey(chat.module, chat.id));
    this._syncDraftLink(showPreview ? input.value : '');
  }

  // ---------- Scheduled messages (v2.24.0) ----------
  async _loadScheduled() {
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/scheduled' });
      this._scheduled = (res && res.items) || [];
    } catch (err) {
      this._scheduled = [];
    }
    this._renderSched();
  }

  _schedForOpen() {
    if (!this._open) return [];
    return this._scheduled.filter((i) => i.module === this._open.module && String(i.chat_id) === String(this._open.id));
  }

  _renderSched() {
    const bar = this.shadowRoot.querySelector('.sched-bar');
    if (!bar) return;
    const items = this._schedForOpen();
    bar.hidden = !items.length;
    if (!items.length) { bar.innerHTML = ''; return; }
    const failed = items.filter((i) => i.status === 'failed').length;
    const head = `<button type="button" class="sched-head" data-act="sched-toggle" aria-expanded="${this._schedOpen}">
        <ha-icon icon="mdi:clock-outline"></ha-icon>
        <span>${items.length === 1 ? caT('1 geplante Nachricht') : caT('{0} geplante Nachrichten', items.length)}${failed ? ` · <b class="sched-fail">${caT('{0} nicht gesendet', failed)}</b>` : caT(' · nächste {0}', caSchedLabel(items[0].due * 1000))}</span>
        <ha-icon icon="mdi:chevron-${this._schedOpen ? 'up' : 'down'}"></ha-icon>
      </button>`;
    const list = this._schedOpen ? `<div class="sched-list">${items.map((i) => `
        <div class="sched-item ${i.status === 'failed' ? 'failed' : ''}">
          <div class="sched-main">
            <div class="sched-when">${i.status === 'failed' ? caT('Nicht gesendet{0} · ', i.error === 'missed' ? caT(' (HA war aus)') : '') : ''}${caSchedLabel(i.due * 1000)}</div>
            <div class="sched-text">${caEscape(i.text)}</div>
          </div>
          <button type="button" class="icon-btn" data-act="sched-now" data-id="${caEscape(i.id)}" title="${caT('Jetzt senden')}" aria-label="${caT('Jetzt senden')}"><ha-icon icon="mdi:send"></ha-icon></button>
          <button type="button" class="icon-btn" data-act="sched-cancel" data-id="${caEscape(i.id)}" title="${caT('Löschen')}" aria-label="${caT('Geplante Nachricht löschen')}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>
        </div>`).join('')}</div>` : '';
    bar.innerHTML = head + list;
  }

  _openSchedPop() {
    const pop = this.shadowRoot.querySelector('.sched-pop');
    const now = new Date();
    const at = (days, h, m = 0) => { const d = new Date(now); d.setDate(d.getDate() + days); d.setHours(h, m, 0, 0); return d; };
    const chips = [{ label: caT('In 1 Std.'), d: new Date(now.getTime() + 3600e3) }];
    // Shortly after midnight "morning" usually means today
    if (now.getHours() < 6) chips.push({ label: caT('Heute 07:00'), d: at(0, 7) });
    if (now.getHours() < 17) chips.push({ label: caT('Heute 18:00'), d: at(0, 18) });
    chips.push({ label: caT('Morgen 07:00'), d: at(1, 7) }, { label: caT('Morgen 09:00'), d: at(1, 9) });
    const local = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    pop.innerHTML = `
      <div class="sched-pop-title">${caT('Später senden')}</div>
      <div class="sched-chips">${chips.map((c) => `<button type="button" class="sched-chip" data-act="sched-chip" data-due="${local(c.d)}">${c.label}</button>`).join('')}</div>
      <div class="sched-row">
        <input type="datetime-local" class="sched-input" aria-label="${caT('Datum und Uhrzeit')}" min="${local(now)}" value="${local(chips[chips.length > 2 ? 2 : 1].d)}">
        <button type="button" class="sched-ok" data-act="sched-confirm">${caT('Planen')}</button>
        <button type="button" class="icon-btn" data-act="sched-close" aria-label="${caT('Abbrechen')}"><ha-icon icon="mdi:close"></ha-icon></button>
      </div>`;
    pop.hidden = false;
    this._schedPop = true;
    const input = pop.querySelector('.sched-input');
    input.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); this._confirmSched(); }
      if (ev.key === 'Escape') this._closeSchedPop();
    });
  }

  _closeSchedPop() {
    const pop = this.shadowRoot.querySelector('.sched-pop');
    if (pop) { pop.hidden = true; pop.innerHTML = ''; }
    this._schedPop = false;
  }

  async _updateMentionPop(input) {
    const chat = this._open;
    if (!chat || chat.kind !== 'group' || !this._supports('mentions')) {
      this._closeMentionPop();
      return;
    }
    const range = caMentionQuery(input.value, input.selectionStart);
    if (!range) {
      this._closeMentionPop();
      return;
    }
    const key = this._chatKey(chat.module, chat.id);
    let people = this._participantsCache.get(key);
    if (!people) {
      try {
        const res = await this._hass.callWS({
          type: 'chatassistant/messenger/participants',
          module: chat.module,
          chat_id: String(chat.id),
        });
        people = (res && res.participants) || [];
        this._participantsCache.set(key, people);
      } catch (err) {
        people = [];
      }
    }
    if (this._open !== chat) return;
    const needle = range.query.toLowerCase();
    const matches = people.filter((p) => (p.name || p.id || '').toLowerCase().includes(needle)).slice(0, 8);
    if (!matches.length) {
      this._closeMentionPop();
      return;
    }
    this._mentionRange = range;
    this._mentionList = matches;
    this._mentionIdx = Math.min(this._mentionIdx, matches.length - 1);
    const pop = this.shadowRoot.querySelector('.mention-pop');
    if (!pop) return;
    pop.innerHTML = matches.map((p, idx) => `
      <button type="button" role="option" aria-selected="${idx === this._mentionIdx}" class="mention-opt ${idx === this._mentionIdx ? 'on' : ''}" data-idx="${idx}">
        <ha-icon icon="mdi:at"></ha-icon>
        <span>${caEscape(p.name || p.id)}</span>
      </button>`).join('');
    pop.hidden = false;
  }

  _moveMention(delta) {
    if (!this._mentionList.length) return;
    this._mentionIdx = (this._mentionIdx + delta + this._mentionList.length) % this._mentionList.length;
    const pop = this.shadowRoot.querySelector('.mention-pop');
    if (!pop) return;
    pop.querySelectorAll('.mention-opt').forEach((el, idx) => {
      const on = idx === this._mentionIdx;
      el.classList.toggle('on', on);
      el.setAttribute('aria-selected', String(on));
    });
  }

  _pickMention(idx) {
    const p = this._mentionList[idx];
    const input = this.shadowRoot.querySelector('textarea');
    if (!p || !input || !this._mentionRange) {
      this._closeMentionPop();
      return;
    }
    const inserted = caMentionInsert(input.value, this._mentionRange, p);
    input.value = inserted.text;
    input.setSelectionRange(inserted.cursor, inserted.cursor);
    this._pendingMentions.push(inserted.mention);
    this._closeMentionPop();
    this._autoGrow(input);
    this._renderComposer();
    input.focus();
  }

  _closeMentionPop() {
    this._mentionList = [];
    this._mentionIdx = 0;
    this._mentionRange = null;
    const pop = this.shadowRoot.querySelector('.mention-pop');
    if (pop) { pop.hidden = true; pop.innerHTML = ''; }
  }

