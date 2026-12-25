  _onEvent(event) {
    if (!event || !event.type) return;
    if (event.type === 'scheduled') {
      this._scheduled = Array.isArray(event.items) ? event.items : [];
      this._renderSched();
      return;
    }
    if (event.type === 'status') {
      const idx = this._modules.findIndex((m) => m.key === event.key);
      const mod = {
        key: event.key, name: event.name, status: event.status, error: event.error,
        new_chat: !!event.new_chat,
        capabilities: event.capabilities ?? this._modules[idx]?.capabilities,
        send_typing: event.send_typing ?? this._modules[idx]?.send_typing,
      };
      if (idx >= 0) this._modules[idx] = mod; else this._modules.push(mod);
      if (mod.status !== 'connected') {
        for (const chat of [...this._chats, this._open].filter((c) => c?.module === mod.key)) {
          delete chat.presence;
          this._setTyping(chat.module, chat.id, 0);
        }
        this._renderActivityHeader();
      }
      if (mod.status === 'pairing' && this._qrTimer) this._fetchQr();
      if (this._open?.module === mod.key) {
        if (this._selection) this._syncSelection();
        this._renderComposer();
        if (this._attachPop) {
          if (this._hasAttachmentMenu()) this._openAttachPop();
          else this._closeAttachPop(true);
        }
        for (const message of this._messages) if (message.poll) this._updatePoll(message);
      }
      if (this._chatInfo?.chat.module === mod.key) {
        if (mod.status === 'connected') this._loadChatInfo();
        else this._renderChatInfo();
      }
      this._loadChats();
      return;
    }
    if (event.type === 'call') {
      this._onMessengerCall(event);
      return;
    }
    if (event.type === 'group_changed') {
      const chat = this._chatInfo?.chat;
      if (chat && chat.module === event.module && String(chat.id) === String(event.chat_id)) {
        this._loadChatInfo();
      }
      return;
    }
    if (event.type === 'typing' || event.type === 'presence') {
      const chat = this._findChat(event.module, event.chat_id);
      const open = this._isOpen(event.module, event.chat_id);
      if (!chat && !open) return;
      if (event.type === 'typing') this._setTyping(event.module, event.chat_id, event.typing_remaining_ms);
      else {
        if (chat) chat.presence = event.presence;
        if (open) {
          this._open.presence = event.presence;
          this._renderActivityHeader();
        }
      }
      return;
    }
    if (event.type === 'message' || event.type === 'sent') {
      const msg = event.message;
      if (event.type === 'message') this._scheduleChatInfoRefresh(
        event.chat?.module || msg?.module || event.module, event.chat?.id ?? msg?.chat_id
      );
      // A member tag change refreshes chat info above, but has no message body.
      if (!msg || msg.group_event?.type === 'member_tag_changed') return;
      const module = msg.module || event.module;
      if (msg.deleted || this._isMessageDeleted(module, msg.chat_id, msg.id)) {
        this._messageDeletions.add(this._deletionKey(module, msg.chat_id, msg.id));
        this._clearDeletedMessage(msg);
      }
      let chat = this._findChat(module, msg.chat_id);
      if (!chat) {
        chat = Object.assign({ module, id: msg.chat_id, name: '', unread: 0, kind: 'user' }, event.chat || {});
        this._chats.unshift(chat);
      } else if (event.chat && event.chat.name && !chat.name) {
        chat.name = event.chat.name;
      }
      if (event.chat && Object.hasOwn(event.chat, 'avatar_id') && chat.avatar_id !== event.chat.avatar_id) {
        chat.avatar_id = event.chat.avatar_id;
        if (this._isOpen(module, msg.chat_id)) this._renderHeader();
      }
      chat.last_deleted = !!msg.deleted;
      chat.last_text = msg.deleted ? '' : (event.chat && event.chat.last_text) || msg.text
        || (msg.contact || msg.poll || msg.kind ? this._msgPreview(msg) : chat.last_text);
      chat.last_out = !!msg.out;
      chat.last_ts = msg.ts || chat.last_ts;
      chat.last_message_id = msg.id;
      const open = this._isOpen(module, msg.chat_id);
      if (open) {
        this._appendMessage(msg);
        if (!msg.out && this._visible()) this._markRead(chat);
      } else if (!msg.out && event.type === 'message') {
        chat.unread = (chat.unread || 0) + 1;
        if (msg.mentioned_me) chat.mentioned_me = true;
      }
      if (event.type === 'message' && !msg.out && !msg.deleted) {
        this.onIncomingMessage?.(msg, chat);
      }
      if (!chat.pinned) {
        this._chats = this._chats.filter((c) => c !== chat);
        const firstUnpinned = this._chats.findIndex((c) => !c.pinned);
        this._chats.splice(firstUnpinned < 0 ? this._chats.length : firstUnpinned, 0, chat);
      }
      this._renderList();
      this._emitUnread();
      return;
    }
    if (event.type === 'translation') {
      const key = this._trKey(event.module, event.chat_id, event.message_id);
      this._tlPending.delete(key);
      delete this._tlErrors[key];
      const m = this._messages.find((x) => this._trKey(x.module, x.chat_id, x.id) === key);
      const tl = event.translation;
      if (tl && tl.language && tl.target && tl.language !== tl.target) {
        this._chatLang[this._chatKey(event.module, event.chat_id)] = tl.language;
        if (this._isOpen(event.module, event.chat_id)) this._renderComposer();
      }
      if (m && !m.deleted && event.translation) {
        m.translation = event.translation;
        this._updateTranslation(m);
      }
      return;
    }
    if (event.type === 'transcript') {
      const key = this._trKey(event.module, event.chat_id, event.message_id);
      this._trPending.delete(key);
      delete this._trErrors[key];
      const m = this._messages.find((x) => this._trKey(x.module, x.chat_id, x.id) === key);
      if (m && !m.deleted) {
        m.transcript = event.text || '';
        this._updateTranscript(m);
      }
      return;
    }
    if (event.type === 'reactions' && this._isOpen(event.module, event.chat_id)) {
      const id = String(event.message_id);
      this._reactionUpdates.delete(id);
      this._reactionUpdates.set(id, { event, revision: ++this._reactionRevision });
      if (this._reactionUpdates.size > 200) {
        this._reactionUpdates.delete(this._reactionUpdates.keys().next().value);
      }
      const message = this._msgById(id);
      if (message) this._applyReactionEvent(message, event);
      return;
    }
    if (event.type === 'poll_update' && event.poll && this._isOpen(event.module, event.chat_id)) {
      const id = String(event.message_id);
      if (this._isMessageDeleted(event.module, event.chat_id, id)) return;
      this._pollUpdates.delete(id);
      this._pollUpdates.set(id, { poll: event.poll, revision: ++this._pollRevision });
      if (this._pollUpdates.size > 200) this._pollUpdates.delete(this._pollUpdates.keys().next().value);
      const message = this._msgById(id);
      if (message && !message.deleted) {
        message.poll = event.poll;
        this._updatePoll(message);
      }
      return;
    }
    if (event.type === 'edited') {
      this._onMessageEdit(event);
      return;
    }
    if (event.type === 'deleted') {
      this._onMessageDelete(event);
      return;
    }
    if (event.type === 'read') {
      if (event.outbox) {
        const ids = Array.isArray(event.ids) ? event.ids.map(String) : null;
        if (ids || this._isOpen(event.module, event.chat_id)) {
          // Only the ticks change; redrawing the chat stopped playing media (D9)
          for (const m of this._messages) {
            if (!m.out || m.read || m.module !== event.module) continue;
            if (ids ? ids.includes(String(m.id)) : m.id <= event.max_id) {
              m.read = true;
              const meta = this.shadowRoot.querySelector(`.msg[data-id="${CSS.escape(String(m.id))}"] .meta`);
              if (meta) meta.innerHTML = `${caEscape(caMsgTime(m.ts, false))} <span class="read">✓✓</span>`;
            }
          }
        }
      } else {
        const chat = this._findChat(event.module, event.chat_id);
        if (chat && chat.unread) {
          chat.unread = 0;
          this._renderList();
          this._emitUnread();
        }
      }
    }
  }

  _msgSort(m) {
    return typeof m.sort === 'number' ? m.sort : Number(m.id) || 0;
  }

  _appendMessage(msg) {
    if (msg.id === null || msg.id === undefined) return;
    this._applyMessageUpdates([msg]);
    if (this._jumped) {
      // An older part of the chat is shown; the new message waits behind ↓
      this.shadowRoot.querySelector('.to-latest').classList.add('new');
      return;
    }
    if (this._messages.some((m) => String(m.id) === String(msg.id))) return;
    this._messages.push(msg);
    this._messages.sort((a, b) => this._msgSort(a) - this._msgSort(b));
    // The usual case, a new message at the end, is appended: a full redraw
    // cost time on long chats and stopped a voice message being played (D9)
    const box = this.shadowRoot.querySelector('.msgs');
    const n = this._messages.length;
    if (!box || this._messages[n - 1] !== msg || n < 2 || !box.querySelector('.msg')) {
      this._renderMessages(false);
      return;
    }
    const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
    const prev = this._messages[n - 2];
    const day = msg.ts ? new Date(msg.ts).toDateString() : '';
    const prevDay = prev.ts ? new Date(prev.ts).toDateString() : '';
    let html = day && day !== prevDay ? `<div class="day">${caEscape(caMsgDayLabel(new Date(msg.ts)))}</div>` : '';
    html += this._msgHtml(msg, this._open.kind === 'group');
    box.insertAdjacentHTML('beforeend', html);
    const el = box.lastElementChild;
    if (msg.album_id) this._joinAlbum(el);
    if (this._selection) this._syncSelection();
    this._loadMessageMedia(el);
    if (atBottom || this._stick) box.scrollTop = box.scrollHeight;
    this._observeMessageLinks(el);
    this._autoTranscribe();
  }

  // ---- read aloud (v2.57.0) ----

  _unreadToRead() {
    const mine = this._only ? this._chats.filter((c) => c.module === this._only) : this._chats;
    const skipMuted = !this._readInfo || this._readInfo.skip_muted !== false;
    return mine.filter((c) => c.unread > 0 && !(skipMuted && c.muted) && !String(c.id || '').startsWith('import_'));
  }

  async _readUnread(chats) {
    if (!chats.length) return;
    this._reader.unlock();
    this._readingChat = null;
    const items = [];
    if (chats.length > 1) {
      items.push({ text: caT('{0} ungelesene Chats.', chats.length), label: caT('Ungelesene Chats') });
    }
    for (const chat of chats) {
      let messages = [];
      try {
        const res = await this._hass.callWS({
          type: 'chatassistant/messenger/messages', module: chat.module, chat_id: String(chat.id),
          limit: Math.min(Math.max(chat.unread || 1, 1), 30),
        });
        messages = (res.messages || []).filter((m) => !m.out).slice(-(chat.unread || 1))
          .filter((m) => !m.deleted && !this._isMessageDeleted(chat.module, chat.id, m.id));
      } catch (err) {
        continue;
      }
      if (!messages.length) continue;
      const key = this._chatKey(chat.module, chat.id);
      const n = messages.length;
      const label = chat.name || caT('Unbekannt');
      const group = chat.kind === 'group' && (!this._readInfo || this._readInfo.sender !== false);
      const chatItems = [{ text: `${label}, ${n === 1 ? caT('eine neue Nachricht') : caT('{0} neue Nachrichten', n)}.`, label, group: key, start: key }];
      for (const m of messages) {
        const body = caReadDescribe(m, (this._readInfo && this._readInfo.long) || CA_READ_LONG);
        if (!body) continue;
        chatItems.push({ text: group && m.sender ? `${m.sender}: ${body}` : body, label, group: key,
          module: chat.module, chatId: chat.id, msg: String(m.id) });
      }
      chatItems[chatItems.length - 1].done = () => this._markRead(chat);
      items.push(...chatItems);
    }
    if (items.length > 1) items.push({ text: caT('Das waren alle ungelesenen Nachrichten.'), label: caT('Fertig') });
    this._startReader(items);
  }

  _readMessage(m) {
    if (!m || m.deleted) return;
    this._reader.unlock();
    const body = caReadDescribe(m, 0);
    if (!body) return;
    const named = !this._readInfo || this._readInfo.sender !== false;
    const sender = named && this._open && this._open.kind === 'group' && m.sender ? `${m.sender}: ` : '';
    const label = (this._open && this._open.name) || caT('Nachricht');
    const items = caReadChunks(sender + body).map((text) => ({
      text, label, module: m.module, chatId: m.chat_id, msg: String(m.id),
    }));
    this._startReader(items);
  }

