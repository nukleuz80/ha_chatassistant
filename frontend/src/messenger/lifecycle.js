class ChatAssistantMessenger extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    caKeyActivate(this.shadowRoot);
    this._modules = [];
    this._only = '';
    this._chats = [];
    this._errors = {};
    this._open = null;
    this._messages = [];
    this._reactionWrites = new Set();
    this._reactionRefreshes = new WeakMap();
    this._reactionUpdates = new Map();
    this._reactionRevision = 0;
    this._reactionPollTimer = null;
    this._reactionPollPending = false;
    this._pollUpdates = new Map();
    this._pollRevision = 0;
    this._pollDrafts = new Map();
    this._pollWrites = new Map();
    this._messageEdits = new Map();
    this._messageDeletions = new Set();
    this._editingMessage = false;
    this._searchRefresh = null;
    this._typing = new Map();
    this._lastTyping = null;
    this._filter = '';
    this._linkPreviewCache = new Map();
    this._linkPreviewQueue = [];
    this._linkPreviewActive = 0;
    this._linkPreviewObserver = null;
    this._draftLink = null;
    this._draftLinkDismissed = new Set();
    this._unsub = null;
    this._started = false;
    this._loadingOlder = false;
    this._noMore = false;
    this._notice = '';
    this._qr = {};
    this._qrTimer = null;
    this._reply = null;
    this._attach = null;
    this._attachOnce = false;
    this._calls = [];
    this._mentionList = [];
    this._mentionIdx = 0;
    this._mentionRange = null;
    this._pendingMentions = [];
    this._participantsCache = new Map();
    this._attachPop = false;
    this._emojiPop = false;
    this._emojiCat = 'smileys';
    this._chatFilter = this._loadChatFilter();
    this._starredList = { items: [], total: 0, has_more: false, loading: false, loaded: false };
    this._scheduled = [];
    this._schedOpen = false;
    this._schedPop = false;
    this._attachUrl = null;
    this._rec = null;
    this._sending = false;
    this._jumped = false;
    this._stick = true;
    this._savedTop = 0;
    this._reader = new CaReader((reader, error) => this._renderReader(error));
    this._restoring = false;
    this._search = null;
    this._gallery = null;
    this._galleryObserver = null;
    this._stt = { available: false };
    this._tl = { enabled: false, language: '' };
    this._tlPending = new Set();
    this._tlErrors = {};
    this._tlHidden = new WeakSet();
    this._chatLang = {};
    this._tlComposing = false;
    this._trPending = new Set();
    this._trErrors = {};
    this._hiddenTranscripts = new WeakSet();
    this._trQueue = [];
    this._trActive = 0;
    this.onUnreadChange = null;
    this._onReady = () => this._reload();
    this._onUrlsReset = (ready) => this._renewMedia(ready);
    this._onVisibility = () => {
      if (this._visible() && this._open && this._open.unread) this._markRead(this._open);
    };
    this._renderShell();
    caUiStyle(this.shadowRoot);
  }

  // The card moves this element on every re-render; a moved scroll box
  // forgets its position and starts at the top, which also loaded older
  // messages again. Put it back where it was, at the end if it was there (v2.56.1)
  connectedCallback() {
    // Moving the messenger out of the card removes an open dialog from the top layer.
    const dialog = this.shadowRoot.querySelector('.messenger-dialog[open]');
    if (dialog && !dialog.matches(':modal')) {
      dialog.removeAttribute('open');
      dialog.showModal();
    }
    this._restoring = true;
    requestAnimationFrame(() => {
      const box = this.shadowRoot.querySelector('.msgs');
      if (box) box.scrollTop = this._stick ? box.scrollHeight : this._savedTop;
      setTimeout(() => { this._restoring = false; }, 100);
    });
  }

  showLatest() {
    if (!this._open || this._jumped) return;
    this._stick = true;
    requestAnimationFrame(() => this._scrollEnd());
  }

  _scrollEnd() {
    const box = this.shadowRoot.querySelector('.msgs');
    if (box) box.scrollTop = box.scrollHeight;
  }

  // Show only one messenger; the card has a tab for each (v2.13.3)
  set module(key) {
    const only = key || '';
    if (only === this._only) return;
    this._only = only;
    this.shadowRoot.querySelector('.group-create-dialog[open]')?.close();
    this.shadowRoot.querySelector('.status-dialog[open]')?.close();
    this._closeGlobalSearch();
    if (this._open && this._only && this._open.module !== this._only) this._closeChat();
    else if (this._started) this._renderList();
  }

  _shownModules() {
    return this._only ? this._modules.filter((m) => m.key === this._only) : this._modules;
  }

  _supports(capability) {
    const capabilities = this._modules.find((m) => m.key === this._open?.module)?.capabilities;
    // Older backends omit capabilities and keep the previous controls.
    return !Array.isArray(capabilities) || capabilities.includes(capability);
  }

  set hass(hass) {
    caSetLang(hass);
    const first = !this._hass;
    this._hass = hass;
    if (first && hass && hass.connection) this._start();
  }

  get _mediaUrls() {
    return caSignedUrls(this._hass);
  }

  destroy() {
    this._closeGlobalSearch();
    this._closeGallery();
    this.shadowRoot.querySelector('.messenger-dialog[open]')?.close();
    if (this._unsub) {
      this._unsub.then((unsub) => unsub && unsub()).catch(() => {});
      this._unsub = null;
    }
    if (this._hass && this._hass.connection) {
      this._hass.connection.removeEventListener('ready', this._onReady);
      this._mediaUrls.unwatch(this._onUrlsReset);
    }
    document.removeEventListener('visibilitychange', this._onVisibility);
    if (this._reader) this._reader.stop(false);
    clearInterval(this._qrTimer);
    this._qrTimer = null;
    clearInterval(this._reactionPollTimer);
    this._reactionPollTimer = null;
    for (const timer of this._typing.values()) clearTimeout(timer);
    this._typing.clear();
    this._lastTyping = null;
    this._stopRec(true);
    this._setAttach(null);
    this._clearDraftLink();
    this._linkPreviewObserver?.disconnect();
    for (const entry of this._linkPreviewQueue.splice(0)) entry.resolve(null);
    this._linkPreviewCache.clear();
    if (this._resizeObserver) this._resizeObserver.disconnect();
    this._started = false;
  }

  async _start() {
    if (this._started) return;
    this._started = true;
    this._mediaUrls.watch(this._onUrlsReset); // before loading anything again
    this._hass.connection.addEventListener('ready', this._onReady);
    document.addEventListener('visibilitychange', this._onVisibility);
    this._unsub = this._hass.connection.subscribeMessage(
      (event) => this._onEvent(event),
      { type: 'chatassistant/messenger/subscribe' }
    );
    this._unsub.catch(() => {});
    this._reactionPollTimer = setInterval(
      () => this._pollTelegramReactions(), CA_TELEGRAM_REACTION_POLL_MS
    );
    await this._reload();
  }

  async _reload() {
    try {
      this._modules = await this._hass.callWS({ type: 'chatassistant/messenger/modules' });
    } catch (err) {
      this._modules = [];
      this._notice = err && err.code === 'unauthorized' ? caT('Chats sind nur für Administratoren sichtbar.') : caT('Messenger nicht erreichbar.');
      this._renderList();
      return;
    }
    try {
      this._stt = await this._hass.callWS({ type: 'chatassistant/stt/info' });
    } catch (err) {
      this._stt = { available: false };
    }
    try {
      this._tl = await this._hass.callWS({ type: 'chatassistant/translate/info' });
    } catch (_err) {
      this._tl = { enabled: false, language: '' };
    }
    this._loadScheduled();
    this._loadCalls();
    try {
      this._readInfo = await this._hass.callWS({ type: 'chatassistant/read/info' });
    } catch (err) {
      this._readInfo = null;
    }
    await this._loadChats();
    if (this._chatInfo) {
      this._loadChatInfo();
      this._syncChatAuto(this._chatInfo);
    }
    if (this._open) await this._loadMessages(true);
  }

  async _loadChats() {
    if (!this._modules.some((m) => m.status === 'connected')) {
      this._chats = [];
      this._renderList();
      return;
    }
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/messenger/chats', limit: 80 });
      this._chats = res.chats || [];
      this._errors = res.errors || {};
      for (const chat of this._chats) {
        this._setTyping(chat.module, chat.id, chat.typing_remaining_ms);
        if (this._isOpen(chat.module, chat.id)) {
          this._open.presence = chat.presence;
          if (chat.upload_max_bytes && chat.upload_max_bytes !== this._open.upload_max_bytes) {
            this._open.upload_max_bytes = chat.upload_max_bytes;
            if (this._attach) this._setAttach(this._attach);
          }
        }
      }
    } catch (err) {
      this._errors = { all: (err && err.message) || caT('Fehler') };
    }
    this._renderList();
    this._renderActivityHeader();
    this._emitUnread();
  }

  _emitUnread() {
    const byModule = {};
    let total = 0;
    for (const c of this._chats) {
      const n = c.muted ? 0 : (c.unread || 0);
      byModule[c.module] = (byModule[c.module] || 0) + n;
      total += n;
    }
    if (typeof this.onUnreadChange === 'function') this.onUnreadChange(total, byModule);
  }

  _chatKey(module, id) {
    return `${module}:${id}`;
  }

  _findChat(module, id) {
    return this._chats.find((c) => c.module === module && String(c.id) === String(id));
  }

  _isOpen(module, chatId) {
    return this._open && this._open.module === module && String(this._open.id) === String(chatId);
  }

  _visible() {
    return this.isConnected && document.visibilityState === 'visible';
  }

  _setTyping(module, id, remaining) {
    const key = this._chatKey(module, id);
    const timer = this._typing.get(key);
    const wasTyping = timer !== undefined;
    const typing = remaining > 0;
    if (!wasTyping && !typing) return;
    clearTimeout(timer);
    this._typing.delete(key);
    if (typing) {
      this._typing.set(key, setTimeout(() => this._setTyping(module, id, 0), Math.min(remaining, 30000)));
    }
    if (wasTyping === typing) return;
    const row = this.shadowRoot.querySelector(
      `.chat[data-module="${CSS.escape(module)}"][data-id="${CSS.escape(String(id))}"]`
    );
    if (row) this._renderTypingPreview(row, module, id);
    if (this._isOpen(module, id)) this._renderActivityHeader();
  }

  _renderTypingPreview(row, module, id) {
    const typing = this._typing.has(this._chatKey(module, id));
    row.querySelector('.preview:not(.typing)').hidden = typing;
    row.querySelector('.preview.typing').hidden = !typing;
  }

  _renderActivityHeader() {
    const sub = this.shadowRoot.querySelector('.chat-head .sub');
    const chat = this._open;
    if (!sub || !chat) return;
    const activity = [];
    if (this._typing.has(this._chatKey(chat.module, chat.id))) activity.push(caT('Schreibt …'));
    if (chat.kind === 'user' && chat.presence) {
      const { online, last_seen: lastSeen } = chat.presence;
      const seen = lastSeen && new Date(lastSeen);
      if (online) activity.push(caT('Online'));
      else if (seen && Number.isFinite(seen.getTime())) {
        const label = caFmt({ dateStyle: 'short', timeStyle: 'short' }).format(seen);
        activity.push(caT('Zuletzt online: {0}', label));
      } else activity.push(caT('Offline'));
    }
    const text = activity.join(' · ') || sub.dataset.label;
    if (sub.textContent !== text) sub.textContent = text;
  }

  _sendTyping(input) {
    const chat = this._open;
    if (!chat || input.disabled || !input.value.trim() || !this._visible()
      || String(chat.id).startsWith('import_') || chat.kind === 'channel') return;
    const module = this._modules.find((m) => m.key === chat.module);
    if (module?.status !== 'connected' || !module.send_typing
      || !module.capabilities?.includes('typing')) return;
    const key = this._chatKey(chat.module, chat.id);
    const now = performance.now();
    if (this._lastTyping?.key === key && now - this._lastTyping.at < CA_MESSENGER_TYPING_INTERVAL_MS) return;
    this._lastTyping = { key, at: now };
    this._hass.callWS({ type: 'chatassistant/messenger/typing', module: chat.module, chat_id: String(chat.id) })
      .catch(() => {});
  }

