  _trKey(module, chatId, id) {
    return `${module}|${chatId}|${id}`;
  }

  async _loadChatLanguage(chat) {
    if (!this._tl?.enabled || !this._hass?.user?.is_admin) return;
    const key = this._chatKey(chat.module, chat.id);
    if (key in this._chatLang) return;
    try {
      const res = await this._hass.callWS({
        type: 'chatassistant/translate/chat_language',
        module: chat.module,
        chat_id: String(chat.id),
      });
      this._chatLang[key] = (res && res.language) || '';
    } catch (_err) {
      this._chatLang[key] = '';
    }
    if (this._open === chat) this._renderComposer();
  }

  async _translateDraft() {
    const chat = this._open;
    const input = this.shadowRoot.querySelector('textarea');
    const text = (input?.value || '').trim();
    const target = chat ? this._chatLang[this._chatKey(chat.module, chat.id)] : '';
    if (!chat || !text || !target || this._tlComposing) return;
    this._tlComposing = true;
    this._renderComposer();
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/translate/text', text, target });
      if (this._open === chat && input.value.trim() === text && res && res.text) {
        input.value = res.text;
        this._saveDraft(chat, res.text);
        this._autoGrow(input);
        caToast(this.shadowRoot, caT('Übersetzt nach {0}. Bitte vor dem Senden prüfen.', target.toUpperCase()), 'info', 5000);
      }
    } catch (err) {
      caToast(this.shadowRoot, caT('Übersetzen nicht möglich'), 'error', 6000);
    } finally {
      this._tlComposing = false;
      this._renderComposer();
    }
  }

  _translationShown(m) {
    const t = m && m.translation;
    return !!(t && t.text && t.language && t.language !== t.target);
  }

  _translationAction(m) {
    if (!m || m.deleted || !this._tl?.enabled || !String(m.text || '').trim()) return '';
    if (this._translationShown(m)) {
      return this._tlHidden.has(m) ? caT('Übersetzung anzeigen') : caT('Original anzeigen');
    }
    if (m.translation) return '';
    const key = this._trKey(m.module, m.chat_id, m.id);
    if (this._tlPending.has(key)) return '';
    return this._tlErrors[key] ? caT('Übersetzung erneut versuchen') : caT('Übersetzen');
  }

  _translationInner(m) {
    if (!m || m.deleted) return '';
    const key = this._trKey(m.module, m.chat_id, m.id);
    if (this._translationShown(m)) {
      if (this._tlHidden.has(m)) return '';
      const lang = String(m.translation.language || '').toUpperCase();
      return `<div class="translation" lang="${caEscape(m.translation.target || '')}" title="${caEscape(caT('Automatisch übersetzt aus {0}', lang))}"><ha-icon class="ca-i" icon="mdi:translate"></ha-icon> <span class="tl-lang">${caEscape(lang)}</span> ${caMsgFormatText(m.translation.text, [])}</div>`;
    }
    if (m.translation && m.translation.language && m.translation.language === m.translation.target && this._tlPending.has(key) === false && this._tlAsked?.has(key)) {
      return `<div class="translation empty"><ha-icon class="ca-i" icon="mdi:translate"></ha-icon> ${caT('Schon in der Haussprache')}</div>`;
    }
    if (this._tlPending.has(key)) return `<div class="translation pending"><ha-icon class="ca-i" icon="mdi:translate"></ha-icon> ${caT('Wird übersetzt …')}</div>`;
    if (this._tlErrors[key]) return `<div class="translation error"><ha-icon class="ca-i" icon="mdi:translate"></ha-icon> ${caT('Übersetzen nicht möglich')}</div>`;
    return '';
  }

  _updateTranslation(m) {
    const el = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"] .tl-slot`);
    if (!el) return;
    const box = this.shadowRoot.querySelector('.msgs');
    const atBottom = box && box.scrollHeight - box.scrollTop - box.clientHeight < 80;
    el.innerHTML = this._translationInner(m);
    if (box && atBottom) box.scrollTop = box.scrollHeight;
  }

  async _translate(m) {
    if (!m || m.deleted || !String(m.text || '').trim()) return;
    const key = this._trKey(m.module, m.chat_id, m.id);
    if (this._tlPending.has(key)) return;
    this._tlPending.add(key);
    (this._tlAsked ||= new Set()).add(key);
    delete this._tlErrors[key];
    this._tlHidden.delete(m);
    this._updateTranslation(m);
    try {
      const res = await this._hass.callWS({
        type: 'chatassistant/translate/message',
        module: m.module,
        chat_id: String(m.chat_id),
        message_id: String(m.id),
        text: String(m.text),
      });
      if (!m.deleted && res) m.translation = res.translation || res;
    } catch (err) {
      if (!m.deleted) this._tlErrors[key] = (err && err.code) || 'error';
    } finally {
      this._tlPending.delete(key);
      this._updateTranslation(m);
    }
  }

  _transcriptAction(m) {
    if (typeof m.transcript === 'string') {
      return this._hiddenTranscripts.has(m) ? caT('Transkript anzeigen') : caT('Transkript ausblenden');
    }
    const key = this._trKey(m.module, m.chat_id, m.id);
    if (!this._stt?.available || this._trPending.has(key)) return '';
    return this._trErrors[key] ? caT('Transkription erneut versuchen') : caT('Transkript anzeigen');
  }

  _transcriptInner(m) {
    if (this._hiddenTranscripts.has(m)) return '';
    const key = this._trKey(m.module, m.chat_id, m.id);
    if (typeof m.transcript === 'string') {
      return m.transcript
        ? `<div class="transcript" title="${caT('Automatisch abgeschrieben')}"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${caEscape(m.transcript)}</div>`
        : `<div class="transcript empty"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${caT('Keine Sprache erkannt')}</div>`;
    }
    if (this._trPending.has(key)) return `<div class="transcript pending"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${caT('Wird abgeschrieben …')}</div>`;
    if (!this._stt || !this._stt.available) return '';
    if (this._trErrors[key]) {
      return `<div class="transcript error"><ha-icon class="ca-i" icon="mdi:text-box-outline"></ha-icon> ${caT('Abschreiben nicht möglich')}</div>`;
    }
    return '';
  }

  _updateTranscript(m) {
    const el = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"] .tr-slot`);
    if (!el) return;
    const box = this.shadowRoot.querySelector('.msgs');
    const atBottom = box && box.scrollHeight - box.scrollTop - box.clientHeight < 80;
    el.innerHTML = this._transcriptInner(m);
    if (box && atBottom) box.scrollTop = box.scrollHeight;
  }

  _autoTranscribe() {
    if (!this._stt || !this._stt.available || !this._stt.voice_auto) return;
    for (const m of this._messages) {
      if (m.media !== 'voice' || m.out || typeof m.transcript === 'string') continue;
      const key = this._trKey(m.module, m.chat_id, m.id);
      if (this._trPending.has(key) || this._trErrors[key] || this._trQueue.includes(m)) continue;
      this._trQueue.push(m);
    }
    this._pumpTranscripts();
  }

  _pumpTranscripts() {
    while (this._trActive < 2 && this._trQueue.length) {
      const m = this._trQueue.pop(); // newest first
      this._trActive += 1;
      this._transcribe(m).finally(() => {
        this._trActive -= 1;
        this._pumpTranscripts();
      });
    }
  }

  async _transcribe(m) {
    if (!m || m.deleted) return;
    const key = this._trKey(m.module, m.chat_id, m.id);
    if (this._trPending.has(key)) return;
    this._trPending.add(key);
    delete this._trErrors[key];
    this._updateTranscript(m);
    try {
      const res = await this._hass.callWS({
        type: 'chatassistant/messenger/transcribe',
        module: m.module,
        chat_id: String(m.chat_id),
        message_id: m.id,
      });
      if (!m.deleted) m.transcript = (res && res.text) || '';
    } catch (err) {
      if (!m.deleted) this._trErrors[key] = (err && err.code) || 'error';
    } finally {
      this._trPending.delete(key);
      this._updateTranscript(m);
    }
  }
}

