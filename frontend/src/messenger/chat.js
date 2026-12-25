  async _openChat(module, id, fallbackChat = null, searchHit = null) {
    this._closeMsgMenu();
    const chat = this._findChat(module, id) || fallbackChat;
    if (!chat) return;
    this._closeGlobalSearch();
    this._open = chat;
    chat.mentioned_me = false;
    this._messages = [];
    this._noMore = false;
    this._resetChatState();
    const inputEl = this.shadowRoot.querySelector('textarea');
    const draft = this._getDraft(chat.module, chat.id);
    if (draft && inputEl) {
      inputEl.value = draft;
      this._autoGrow(inputEl);
      this._renderComposer();
    }
    this.shadowRoot.querySelector('.wrap').dataset.mode = 'chat';
    this._renderHeader();
    this._renderList();
    this._renderMessages(true);
    this._renderSched();
    this._loadChatLanguage(chat);
    const loading = this._loadMessages(true);
    const request = this._historyRequest;
    await loading;
    if (this._open !== chat || this._historyRequest !== request) return;
    if (!String(chat.id || '').startsWith('import_')) this._markRead(chat);
    if (searchHit) return this._jumpTo(searchHit, true);
    const input = this.shadowRoot.querySelector('textarea');
    if (input && !String(chat.id || '').startsWith('import_') && window.matchMedia('(pointer: fine)').matches) input.focus();
  }

  _resetChatState() {
    this._selection = null;
    this._syncSelection();
    this._historyRequest = null;
    delete this.shadowRoot.querySelector('.msgs').dataset.loading;
    const input = this.shadowRoot.querySelector('textarea');
    if (input) { input.value = ''; this._autoGrow(input); }
    this._stopRec(true);
    this._closeMsgMenu();
    this._reactionUpdates.clear();
    this._pollUpdates.clear();
    this._pollDrafts.clear();
    this._pollWrites.clear();
    this._messageEdits.clear();
    this._closeSchedPop();
    this._closeMentionPop();
    this._closeAttachPop();
    this.shadowRoot.querySelector('.rich-attachment[open]')?.close();
    this._closeEmojiPop();
    this._pendingMentions = [];
    this._schedOpen = false;
    this._reply = null;
    this._setAttach(null);
    this._closeSearch();
    this._closeGallery();
    this._setJumped(false);
    this._renderComposer();
  }

  _closeChat() {
    this._open = null;
    this._messages = [];
    this._resetChatState();
    this.shadowRoot.querySelector('.wrap').dataset.mode = 'list';
    this._renderHeader();
    this._renderList();
    this._renderMessages(true);
  }

  async _loadMessages(scrollToEnd) {
    const chat = this._open;
    if (!chat) return;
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
        limit: 40,
      });
      if (this._open !== chat || this._historyRequest !== request) return;
      this._messages = res.messages || [];
      this._applyMessageUpdates(this._messages, pollRevision);
      this._noMore = this._messages.length < 40;
      this._setJumped(false);
      this._renderMessages(scrollToEnd);
      this._applyReactionUpdates(this._messages, revision);
    } catch (err) {
      if (this._historyRequest !== request) return;
      this._toast(caT('Nachrichten konnten nicht geladen werden: {0}', (err && err.message) || ''));
    } finally {
      if (this._historyRequest === request) delete box.dataset.loading;
    }
  }

  async _loadOlder() {
    const chat = this._open;
    if (!chat || this._loadingOlder || this._noMore || !this._messages.length) return;
    const box = this.shadowRoot.querySelector('.msgs');
    if (box.dataset.loading) return;
    this._loadingOlder = true;
    const request = this._historyRequest;
    const prevHeight = box.scrollHeight;
    const revision = this._reactionRevision;
    const pollRevision = this._pollRevision;
    try {
      const res = await this._hass.callWS({
        type: 'chatassistant/messenger/messages',
        module: chat.module,
        chat_id: String(chat.id),
        limit: 40,
        before: this._messages[0].cursor ?? this._messages[0].id,
      });
      if (this._open !== chat || this._historyRequest !== request) return;
      const older = (res.messages || []).filter((m) => !this._messages.some((x) => String(x.id) === String(m.id)));
      this._applyMessageUpdates(older, pollRevision);
      this._noMore = (res.messages || []).length < 40 || !older.length;
      this._messages = older.concat(this._messages);
      this._renderMessages(false);
      this._applyReactionUpdates(older, revision);
      box.scrollTop = box.scrollHeight - prevHeight;
    } catch (err) {
      /* try again on next scroll */
    } finally {
      this._loadingOlder = false;
    }
  }

  async _send() {
    const chat = this._open;
    const input = this.shadowRoot.querySelector('textarea');
    const text = (input.value || '').trim();
    if (!chat || this._sending) return;
    const max = this._attach ? CA_MSG_CAPTION_MAX : CA_MSG_TEXT_MAX;
    if (text.length > max) {
      this._toast(this._attach
        ? caT('Die Bildunterschrift ist zu lang: {0} von höchstens {1} Zeichen.', text.length, max)
        : caT('Die Nachricht ist zu lang: {0} von höchstens {1} Zeichen. Teile sie bitte auf.', text.length, max));
      return;
    }
    if (this._attach) {
      const file = this._attach;
      const ok = await this._upload(file, { caption: text, once: this._attachOnce });
      if (ok && this._open === chat) {
        input.value = '';
        this._draftLinkDismissed.delete(this._chatKey(chat.module, chat.id));
        this._autoGrow(input);
        this._setAttach(null);
      }
      return;
    }
    if (!text) return;
    this._sending = true;
    this._renderComposer();
    try {
      const req = { type: 'chatassistant/messenger/send', module: chat.module, chat_id: String(chat.id), text };
      if (this._reply) req.reply_to = String(this._reply.id);
      const validMentions = (this._pendingMentions || []).filter((m) => m && text.includes(`@${m.name}`));
      if (validMentions.length) req.mentions = validMentions;
      const res = await this._hass.callWS(req);
      this._draftLinkDismissed.delete(this._chatKey(chat.module, chat.id));
      input.value = '';
      this._saveDraft(chat, '');
      this._pendingMentions = [];
      this._closeMentionPop();
      this._autoGrow(input);
      this._setReply(null);
      if (res && res.message && res.message.id != null) {
        this._onEvent({ type: 'sent', module: chat.module, message: res.message });
      }
    } catch (err) {
      const toast = caToast(this.shadowRoot, caT('Senden fehlgeschlagen: {0}', err?.message || ''), 'error', 10000);
      if (toast && this._hass?.user?.is_admin) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'ca-report';
        button.textContent = caT('Fehler melden');
        button.onclick = () => {
          toast.remove();
          caErrorReport(this.shadowRoot, this._hass);
        };
        toast.appendChild(button);
      }
    } finally {
      this._sending = false;
      this._renderComposer();
    }
  }

  _uploadLimit() {
    // const.py MESSENGER_UPLOAD_MAX_BYTES, capped by Matrix media config.
    if (this._open?.module !== 'matrix') return CA_MSG_UPLOAD_MAX;
    const server = this._open.upload_max_bytes
      || this._chats.find((chat) => chat.module === 'matrix' && chat.upload_max_bytes)?.upload_max_bytes;
    return server > 0 ? Math.min(server, CA_MSG_UPLOAD_MAX) : CA_MSG_UPLOAD_MAX;
  }

  async _upload(file, { caption = '', voice = false, once = false, reportError } = {}) {
    const chat = this._open;
    if (!chat || !file || !this._supports(voice ? 'voice_send' : 'media_send')) return false;
    const error = reportError || ((text) => this._toast(text));
    if (file.size > this._uploadLimit()) {
      error(caT('Die Datei ist zu groß (höchstens {0}).', caUploadSize(this._uploadLimit())));
      return false;
    }
    const reply = this._reply;
    this._sending = true;
    this._renderComposer();
    if (!reportError) this._toast(voice ? caT('Sprachnachricht wird gesendet …') : caT('Wird gesendet …'), true);
    const form = new FormData();
    form.append('file', file, file.name || (voice ? 'voice.webm' : caT('datei')));
    if (caption) form.append('caption', caption);
    if (reply) form.append('reply_to', String(reply.id));
    if (voice) form.append('voice', '1');
    if (once) form.append('view_once', '1');
    try {
      const resp = await this._hass.fetchWithAuth(
        `/api/chatassistant/messenger/upload/${encodeURIComponent(chat.module)}/${encodeURIComponent(String(chat.id))}`,
        { method: 'POST', body: form }
      );
      let res = null;
      try { res = await resp.json(); } catch (err) { res = null; }
      if (!resp.ok) {
        const detail = typeof res?.message === 'string' ? res.message.trim() : '';
        if (resp.status === 413) {
          throw new Error(caT('Die Datei ({0}) ist für den Server zu groß. Bitte kürze die Aufnahme oder wähle eine kleinere Datei.', caMsgSize(file.size)));
        }
        if ([401, 403].includes(resp.status)) throw new Error(caT('Keine Berechtigung zum Hochladen. Bitte prüfe deine Anmeldung.'));
        if ([408, 504].includes(resp.status)) throw new Error(caT('Zeitüberschreitung beim Senden. Bitte prüfe den Chat vor einem erneuten Versuch.'));
        if (detail && !/^https?\s+\d{3}\b/i.test(detail)) throw new Error(detail);
        throw new Error(caT('Der Server hat den Upload abgelehnt. Bitte prüfe die Verbindung und die Servereinstellungen.'));
      }
      if (!reportError) this._hideToast();
      if (this._open === chat && this._reply === reply) this._setReply(null);
      if (res && res.message && res.message.id != null) {
        this._onEvent({ type: 'sent', module: chat.module, message: res.message });
      }
      return true;
    } catch (err) {
      if (!reportError) this._hideToast();
      error(caT('Senden fehlgeschlagen: {0}', (err && err.message) || ''));
      return false;
    } finally {
      this._sending = false;
      this._renderComposer();
    }
  }

  // ---- answer, attachment, voice recording -------------------------------

