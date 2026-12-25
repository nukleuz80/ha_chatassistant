  _chatDrawerHtml({ title = caT('Chat & Medien'), placeholder = caT('Nachricht …'), allowCamera = false, standalone = false, secure = false } = {}) {
    const open = standalone || this._isChatOpen;
    return `
      <div class="chat-drawer ${open ? 'open' : ''}" id="chatDrawer">
        ${standalone ? `
        <div class="chat-top compact">
          <button id="btnCloseChat" class="chat-back" title="${caT('Zurück')}" aria-label="${caT('Chat schließen')}"><ha-icon icon="mdi:arrow-left"></ha-icon></button>
          <div class="chat-top-title">
            <div class="chat-top-name">${this._escape(title)}</div>
            <div class="chat-top-sub"><ha-icon class="ca-i" icon="${this._isDirectChatE2ee(this._directChat && this._directChat.id) || this._directChat?.room ? 'mdi:lock-check' : 'mdi:database-lock-outline'}"></ha-icon> ${this._directChat?.room ? caT('Ende-zu-Ende verschlüsselt, nicht gespeichert') : this._isDirectChatE2ee(this._directChat && this._directChat.id) ? caT('Strikte Ende-zu-Ende-Verschlüsselung aktiv') : caT('Auf Home Assistant gespeichert (Transport E2EE)')}</div>
          </div>
          ${this._directChat && !this._directChat.room ? `
            <button type="button" id="btnChatE2ee" class="chat-round ghost" title="${this._isDirectChatE2ee(this._directChat.id) ? caT('Strikte Verschlüsselung beenden') : caT('Strikte E2EE-Verschlüsselung anfragen')}" aria-label="${caT('Chat-Verschlüsselung')}"><ha-icon icon="${this._isDirectChatE2ee(this._directChat.id) ? 'mdi:lock-check' : 'mdi:lock-open-outline'}"></ha-icon></button>
            <button type="button" id="btnClearDirectChat" class="chat-round ghost" title="${caT('Chatverlauf auf Home Assistant löschen')}" aria-label="${caT('Chatverlauf löschen')}"><ha-icon icon="mdi:delete-sweep-outline"></ha-icon></button>
          ` : ''}
        </div>` : `
        <div class="chat-top">
          <span><ha-icon class="ca-i" icon="${secure ? 'mdi:lock-check' : 'mdi:chat-outline'}"></ha-icon> ${this._escape(title)}</span>
          <button id="btnCloseChat" style="background: none; color: white; padding: 4px;" title="${caT('Chat schließen')}" aria-label="${caT('Chat schließen')}"><ha-icon icon="mdi:close"></ha-icon></button>
        </div>`}
        <div class="chat-list" id="chatList" role="log" aria-live="polite" aria-label="${caT('Chatverlauf')}"></div>
        <div class="chat-activity" id="chatActivity" aria-live="polite">${this._chatActivityText()}</div>
        <div class="chat-emoji-panel" id="chatEmojiPanel" hidden role="listbox" aria-label="${caT('Emoji einfügen')}">
          ${CA_EMOJI_PICKER.map((e) => `<button type="button" data-emoji-insert="${e}" aria-label="${e}">${e}</button>`).join('')}
        </div>
        <div class="chat-reply-bar" id="chatReplyBar"${this._chatReply ? '' : ' hidden'}>${this._replyBarInner()}</div>
        <div class="chat-plus-menu" id="chatPlusMenu" hidden role="menu" aria-label="${caT('Anhängen')}">
          <button type="button" role="menuitem" id="btnSnap"><ha-icon icon="mdi:image-multiple-outline"></ha-icon><span>${caT('Foto, Video oder Audio')}</span></button>
          <button type="button" role="menuitem" id="btnDictateMenu"><ha-icon icon="mdi:microphone-outline"></ha-icon><span>${caT('Diktieren (Sprache zu Text)')}</span></button>
          ${allowCamera ? `<button type="button" role="menuitem" id="btnLiveCamMenu"><ha-icon icon="mdi:camera-flip-outline"></ha-icon><span>${caT('Kamera-Foto (Live)')}</span></button>` : ''}
        </div>
        <div id="callVoiceMeter" style="margin:0 12px" hidden></div>
        <div class="chat-bottom wa" id="chatBottom">
          <input type="file" id="fileInput" accept="image/*,video/*,audio/*" style="display: none;" />
          <button type="button" id="btnChatPlus" class="chat-round ghost" title="${caT('Anhängen')}" aria-label="${caT('Anhängen')}" aria-haspopup="menu" aria-expanded="false"><ha-icon icon="mdi:plus"></ha-icon></button>
          <div class="chat-field">
            <input type="text" id="chatInput" placeholder="${this._escape(placeholder)}" aria-label="${this._escape(placeholder)}" enterkeyhint="send" autocomplete="off" />
            ${this._dictateBtnHtml()}
            <button type="button" id="btnEmoji" class="chat-field-btn" title="${caT('Emoji einfügen')}" aria-label="${caT('Emoji einfügen')}" aria-expanded="false"><ha-icon icon="mdi:sticker-emoji"></ha-icon></button>
          </div>
          ${allowCamera ? `<button type="button" id="btnPhoto" class="chat-round ghost" title="${caT('Foto vom eigenen Bild senden')}" aria-label="${caT('Foto vom eigenen Bild senden')}"><ha-icon icon="mdi:camera-outline"></ha-icon></button>` : `<button type="button" id="btnLiveCam" class="chat-round ghost" title="${caT('Live-Kamerabild aufnehmen und senden')}" aria-label="${caT('Live-Kamerabild aufnehmen und senden')}"><ha-icon icon="mdi:camera-outline"></ha-icon></button>`}
          ${this._callVoiceBtnHtml()}
          <button type="button" id="btnSend" class="chat-round main" title="${caT('Senden')}" aria-label="${caT('Senden')}"><ha-icon icon="mdi:send"></ha-icon></button>
        </div>
      </div>`;
  }

  _bindChatControls() {
    const root = this.shadowRoot;
    if (!root) return;
    this._loadMessageTargets();
    const closeBtn = root.getElementById('btnCloseChat');
    if (closeBtn) {
      closeBtn.onclick = () => this._directChat ? this._closeDirectChat() : this._toggleChat();
    }
    const e2eeBtn = root.getElementById('btnChatE2ee');
    if (e2eeBtn) {
      e2eeBtn.onclick = () => this._toggleDirectChatE2ee();
    }
    const clearChatBtn = root.getElementById('btnClearDirectChat');
    if (clearChatBtn) {
      clearChatBtn.onclick = () => this._clearDirectChatHistory();
    }
    const input = root.getElementById('chatInput');
    const sendBtn = root.getElementById('btnSend');
    const snapBtn = root.getElementById('btnSnap');
    const fileInput = root.getElementById('fileInput');
    if (sendBtn && input) {
      sendBtn.onclick = () => {
        const text = input.value.trim();
        if (text) {
          this._stopDictation();
          if (this._chatEdit) this._sendChatEdit(text);
          else this._sendChatMessage(text);
          input.value = '';
          this._chatDictated = false;
          this._syncChatSendState();
        }
      };
      input.onkeydown = (e) => {
        if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) sendBtn.click();
      };
      // Live status "schreibt …" for the partner (v2.50.0)
      input.oninput = () => {
        this._syncChatSendState();
        if (!input.value.trim()) {
          this._chatDictated = false;
          this._sendChatActivity('idle');
        } else {
          this._sendChatActivity('typing');
        }
      };
      input.onblur = () => { if (!this._dictation && !this._callRec) this._sendChatActivity('idle'); };
    }
    const emojiBtn = root.getElementById('btnEmoji');
    const emojiPanel = root.getElementById('chatEmojiPanel');
    if (emojiBtn && emojiPanel) {
      emojiBtn.onclick = () => {
        const plus = root.getElementById('chatPlusMenu');
        if (plus) plus.hidden = true;
        emojiPanel.hidden = !emojiPanel.hidden;
        emojiBtn.setAttribute('aria-expanded', String(!emojiPanel.hidden));
      };
      emojiPanel.onclick = (ev) => {
        const btn = ev.target.closest && ev.target.closest('[data-emoji-insert]');
        if (!btn || !input) return;
        const start = input.selectionStart ?? input.value.length;
        const end = input.selectionEnd ?? input.value.length;
        input.value = input.value.slice(0, start) + btn.dataset.emojiInsert + input.value.slice(end);
        const pos = start + btn.dataset.emojiInsert.length;
        input.focus({ preventScroll: true });
        try { input.setSelectionRange(pos, pos); } catch (_e) { /* some input types */ }
        this._syncChatSendState();
        this._sendChatActivity('typing');
      };
    }
    const dictateBtn = root.getElementById('btnDictate');
    if (dictateBtn) dictateBtn.onclick = () => this._toggleDictation();
    const replyCancel = root.querySelector('#chatReplyBar [data-reply-cancel]');
    if (replyCancel) replyCancel.onclick = () => this._clearChatReply();
    // WhatsApp-style "+" menu (v2.50.3)
    const plusBtn = root.getElementById('btnChatPlus');
    const plusMenu = root.getElementById('chatPlusMenu');
    const closePlus = () => {
      if (!plusMenu || plusMenu.hidden) return;
      plusMenu.hidden = true;
      if (plusBtn) plusBtn.setAttribute('aria-expanded', 'false');
    };
    if (plusBtn && plusMenu) {
      plusBtn.onclick = () => {
        plusMenu.hidden = !plusMenu.hidden;
        plusBtn.setAttribute('aria-expanded', String(!plusMenu.hidden));
        if (emojiPanel && !plusMenu.hidden) emojiPanel.hidden = true;
      };
      plusMenu.addEventListener('click', closePlus);
    }
    const dictateMenu = root.getElementById('btnDictateMenu');
    if (dictateMenu) dictateMenu.onclick = () => this._toggleDictation();
    const capture = async () => {
      const target = this._chatTarget();
      const photo = await caCaptureCameraPhoto(this._uiRoot() || root);
      if (photo) this._previewChatFile(target, null, photo);
    };
    const liveCamMenu = root.getElementById('btnLiveCamMenu');
    if (liveCamMenu) liveCamMenu.onclick = capture;
    this._syncChatSendState();
    const liveCamBtn = root.getElementById('btnLiveCam');
    if (liveCamBtn) liveCamBtn.onclick = capture;
    const photoBtn = root.getElementById('btnPhoto');
    if (photoBtn) {
      photoBtn.onclick = () => {
        const snapshot = this._chat.captureSnapshot(root.getElementById('localVideo'));
        if (snapshot) this._previewChatFile(this._chatTarget(), null, snapshot);
      };
    }
    const voiceBtn = root.getElementById('btnVoice');
    if (voiceBtn) voiceBtn.onclick = () => this._toggleCallVoice();
    if (snapBtn && fileInput) {
      snapBtn.onclick = () => fileInput.click();
      fileInput.onchange = async (e) => {
        const file = e.target.files[0];
        e.target.value = '';
        if (!file) return;
        const target = this._chatTarget();
        if (!target) return;
        try {
          const image = /^(video|audio)\//.test(file.type) ? null : await caImageToJpeg(file);
          await this._previewChatFile(target, file, image);
        } catch (err) {
          caToast(this.shadowRoot, caT('Diese Datei kann nicht gesendet werden. Bilder als JPG oder PNG, Videos als MP4 oder WebM.'), 'error');
        }
      };
    }
  }

  // Chat button with a badge for messages that arrived while the chat was
  // closed – otherwise they go unnoticed during a call (v2.11.41)
  _chatBtnHtml() {
    const n = this._chat ? this._chat.unreadTotal() : (this._chatUnread || 0);
    const label = n ? (n > 1 ? caT('Chat & Bilder – {0} neue Nachrichten', n) : caT('Chat & Bilder – 1 neue Nachricht')) : caT('Chat & Bilder');
    return `<button class="circle-btn chat-btn" id="btnChatToggle" title="${label}" aria-label="${label}"><ha-icon icon="mdi:chat-outline"></ha-icon>${n ? `<span class="chat-badge" aria-hidden="true">${n > 9 ? '9+' : n}</span>` : ''}</button>`;
  }

  _chatTarget() {
    if (this._isConference) return { id: 'all', name: caT('Hauskonferenz'), room: false, direct: false };
    if (this._call) {
      return {
        id: this._call.peerId,
        name: this._call.peerName || caT('Partner'),
        room: Boolean(this._call.is_room),
        direct: false,
      };
    }
    return this._directChat || null;
  }

  async _openDirectChat(targetId, targetName, room = false) {
    if (!targetId || this._call || this._isConference || !this._may('chat')) return;
    const tabs = this._rt?.tabs;
    if (tabs && !tabs.leader && !await tabs.take()) return;
    if (this._call || this._isConference) return;
    this._initChat();
    if (this._layout === 'tile') {
      this._isTileExpanded = true;
      this._tileCollapsedInCall = false;
    }
    this._directChat = { id: String(targetId), name: targetName || caT('Chat'), room: Boolean(room), direct: true };
    this._chat.activate(this._directChat.id);
    this._isChatOpen = true;
    this._chatUnread = this._chat.unreadTotal();
    this._updateView();
    this._rt && this._rt.syncDock(true);
    if (!room) void this._loadDirectChatHistory(this._directChat.id);
    setTimeout(() => {
      const input = this._uiRoot() && this._uiRoot().getElementById('chatInput');
      if (input) input.focus({ preventScroll: true });
    }, 0);
  }

  _isDirectChatE2ee(threadId) {
    if (!threadId || !this._directChatE2ee) return false;
    return Boolean(this._directChatE2ee.get(String(threadId)));
  }

  async _loadDirectChatHistory(threadId) {
    const key = String(threadId || '');
    if (!key || !this._signaling || !this._stationId) return;
    if (this._directChatLoaded && this._directChatLoaded.has(key)) return;
    try {
      const res = await this._signaling.getDirectChatHistory(key);
      if (!res) return;
      if (!this._directChatE2ee) this._directChatE2ee = new Map();
      this._directChatE2ee.set(key, Boolean(res.e2ee_enabled));
      if (!this._directChatLoaded) this._directChatLoaded = new Set();
      this._directChatLoaded.add(key);
      const restored = [];
      for (const item of (res.messages || [])) {
        if (!item || typeof item !== 'object') continue;
        if (item.encrypted) {
          if (!this._chatCrypto) continue;
          try {
            const opened = await this._chatCrypto.open(item.encrypted, this._stationId, null);
            const p = opened.payload || {};
            restored.push({
              senderName: item.is_me ? 'Ich' : (item.sender_name || caT('Partner')),
              text: item.deleted ? null : (p.text || null),
              image: item.deleted ? null : (p.image || null),
              media: item.deleted ? null : (p.media ? { ...p.media, error: Boolean(p.media.encrypted && !p.media.data) } : null),
              isMe: Boolean(item.is_me),
              mid: item.mid || p.mid || null,
              via: p.via || null,
              reply: item.deleted ? null : (p.reply || null),
              fwd: Boolean(p.fwd),
              secure: true,
              reactions: item.reactions || {},
              edited: Boolean(item.edited),
              deleted: Boolean(item.deleted),
              ts: item.ts || Date.now(),
              contentKey: opened.contentKey,
            });
          } catch (_err) {
            /* encrypted for another device key */
          }
        } else {
          restored.push({
            senderName: item.is_me ? 'Ich' : (item.sender_name || caT('Partner')),
            text: item.text || null,
            image: item.image || null,
            media: item.media || null,
            isMe: Boolean(item.is_me),
            mid: item.mid || null,
            via: item.via || null,
            reply: item.reply || null,
            fwd: Boolean(item.fwd),
            secure: Boolean(item.secure),
            reactions: item.reactions || {},
            edited: Boolean(item.edited),
            deleted: Boolean(item.deleted),
            ts: item.ts || Date.now(),
          });
        }
      }
      const changed = this._chat.restoreMessages(key, restored, res.pin || null);
      if (changed || this._directChat && this._directChat.id === key) {
        this._updateView();
        this._updateChatList();
      }
    } catch (err) {
      console.warn('[ChatAssistant] Direct chat history load failed:', err);
    }
  }

  async _toggleDirectChatE2ee() {
    if (!this._directChat || this._directChat.room || !this._signaling) return;
    const targetId = this._directChat.id;
    const active = this._isDirectChatE2ee(targetId);
    if (active) {
      const ok = await caDialog(this.shadowRoot, {
        title: caT('Strikte Verschlüsselung beenden?'),
        message: caT('Neue Nachrichten werden dann wieder normal über Home Assistant gespeichert.'),
        confirmText: caT('Beenden'),
        danger: true,
      });
      if (!ok) return;
      const response = await this._signaling.sendDirectChatConsent(targetId, 'disable').catch(() => null);
      if (!response?.delivered) {
        caToast(this.shadowRoot, caT('Änderung der Verschlüsselung nicht bestätigt.'), 'error', 5000);
        return;
      }
      this._directChatE2ee.set(targetId, false);
      this._updateView();
      caToast(this.shadowRoot, caT('Strikte Verschlüsselung beendet.'), 'info', 4000);
      return;
    }
    const ok = await caDialog(this.shadowRoot, {
      title: caT('Strikte E2EE-Verschlüsselung anfragen?'),
      message: caT('Nach Zustimmung beider Seiten speichert Home Assistant nur noch Browser-verschlüsselte Nachrichten (für HA selbst nicht lesbar).'),
      confirmText: caT('Anfragen'),
    });
    if (!ok) return;
    const res = await this._signaling.sendDirectChatConsent(targetId, 'request').catch(() => null);
    caToast(
      this.shadowRoot,
      res && res.delivered
        ? caT('Anfrage zur strikten Verschlüsselung gesendet – wird erst nach Zustimmung aktiv.')
        : caT('Gegenstelle ist gerade offline.'),
      res && res.delivered ? 'info' : 'error',
      5000
    );
  }

  async _onChatE2eeConsent(event) {
    const senderId = String(event.sender_id || '');
    const senderName = event.sender_name || caT('Partner');
    const action = event.action;
    if (!senderId || !this._signaling) return;
    if (!this._directChatE2ee) this._directChatE2ee = new Map();
    if (action === 'request') {
      const accept = await caDialog(this.shadowRoot, {
        title: caT('Strikte Chat-Verschlüsselung'),
        message: caT('{0} möchte den gemeinsamen Chatverlauf strikt Ende-zu-Ende verschlüsseln. Home Assistant speichert dann nur noch unlesbaren Ciphertext. Zustimmen?', senderName),
        confirmText: caT('Zustimmen'),
        cancelText: caT('Ablehnen'),
      });
      if (accept) {
        const response = await this._signaling.sendDirectChatConsent(senderId, 'accept').catch(() => null);
        if (!response?.delivered) {
          caToast(this.shadowRoot, caT('Änderung der Verschlüsselung nicht bestätigt.'), 'error', 5000);
          return;
        }
        this._directChatE2ee.set(senderId, true);
        caToast(this.shadowRoot, caT('Strikte Verschlüsselung für {0} aktiviert.', senderName), 'success', 4500);
      } else {
        await this._signaling.sendDirectChatConsent(senderId, 'decline').catch(() => {});
      }
      this._updateView();
    } else if (action === 'accept') {
      this._directChatE2ee.set(senderId, true);
      this._updateView();
      caToast(this.shadowRoot, caT('{0} hat zugestimmt – strikte Verschlüsselung ist jetzt aktiv.', senderName), 'success', 5000);
    } else if (action === 'decline') {
      caToast(this.shadowRoot, caT('{0} hat die strikte Verschlüsselung abgelehnt.', senderName), 'info', 4500);
    } else if (action === 'disable') {
      this._directChatE2ee.set(senderId, false);
      this._updateView();
      caToast(this.shadowRoot, caT('{0} hat die strikte Verschlüsselung beendet.', senderName), 'info', 4500);
    }
  }

  async _clearDirectChatHistory() {
    if (!this._directChat || this._directChat.room || !this._signaling) return;
    const ok = await caDialog(this.shadowRoot, {
      title: caT('Chatverlauf auf Home Assistant löschen?'),
      message: caT('Entfernt den gespeicherten Verlauf mit {0} von deinem Home Assistant.', this._directChat.name),
      confirmText: caT('Löschen'),
      danger: true,
    });
    if (!ok) return;
    await this._signaling.clearDirectChat(this._directChat.id).catch(() => {});
    this._chat.clearThread(this._directChat.id);
    this._updateChatList();
    caToast(this.shadowRoot, caT('Chatverlauf gelöscht.'), 'success', 3500);
  }

  _leaveDirectChat() {
    if (this._directChat) this._closeDirectChat();
  }

  _closeDirectChat() {
    this._chatReply = null;
    this._chatEdit = null;
    this._stopCallVoice(true);
    this._stopDictation();
    this._sendChatActivity('idle');
    this._directChat = null;
    this._isChatOpen = false;
    this._updateView();
    this._rt && this._rt.syncDock(true);
  }

  _missedCallCount(targetId, mode) {
    if (!this._missedCalls || !targetId) return 0;
    const entry = this._missedCalls.get(String(targetId));
    return entry ? Number(entry[mode] || 0) : 0;
  }

  _noteMissedCall(targetId, mode) {
    if (!targetId) return;
    if (!this._missedCalls) this._missedCalls = new Map();
    const key = String(targetId);
    const cur = this._missedCalls.get(key) || { audio: 0, video: 0 };
    const m = mode === 'video' ? 'video' : 'audio';
    this._missedCalls.set(key, { ...cur, [m]: Number(cur[m] || 0) + 1 });
  }

  _clearMissedCalls(targetId, mode = null) {
    if (!this._missedCalls || !targetId) return;
    const key = String(targetId);
    if (!mode) {
      this._missedCalls.delete(key);
      return;
    }
    const cur = this._missedCalls.get(key);
    if (!cur) return;
    const m = mode === 'video' ? 'video' : 'audio';
    const next = { ...cur, [m]: 0 };
    if (!next.audio && !next.video) this._missedCalls.delete(key);
    else this._missedCalls.set(key, next);
  }

  _chatThreadUnread(threadId) {
    return this._chat ? this._chat.unread(threadId) : 0;
  }

  _noteIncomingChat(threadId, senderName, text) {
    const visible = this._isChatOpen
      && (this._directChat || this._call || this._isConference)
      && this._chatTarget()
      && this._chatTarget().id === String(threadId);
    if (visible) return;
    if (this._chat && this._chat._activeThread === String(threadId)) {
      this._chat.markUnread(threadId);
    }
    this._chatUnread = this._chat ? this._chat.unreadTotal() : (this._chatUnread || 0) + 1;
    this._renderChatUi();
    if (!this._call && !this._isConference && !this._directChat) this._updateView();
    const currentTarget = this._chatTarget();
    if (!currentTarget || currentTarget.id !== String(threadId)) {
      const rt = this._rt;
      if (rt && !rt.uiCards().length) {
        if (!this._isContactMuted(threadId)) {
          rt.showMessage(senderName, text, () => {
            if (rt.hasActiveSession() || this._isContactMuted(threadId)) return;
            rt.dock.mode = 'expanded';
            void this._openDirectChat(threadId, senderName, threadId === 'room_partner');
          });
        }
        return;
      }
      const preview = String(text || caT('Neue Mediennachricht')).trim().slice(0, 80);
      caToast(this.shadowRoot, `${senderName || caT('Partner')}: ${preview}`, 'info', 5000);
    }
  }

  _toggleChat() {
    this._isChatOpen = !this._isChatOpen;
    const target = this._chatTarget();
    if (this._isChatOpen && target) {
      this._chat.activate(target.id);
      this._chatUnread = this._chat.unreadTotal();
    }
    this._renderChatUi();
  }

  _renderChatUi() {
    if (this._broadcastSync('_renderChatUi')) return;
    this._swapCallButton('btnChatToggle', this._chatBtnHtml());
    const drawer = this.shadowRoot && this.shadowRoot.getElementById('chatDrawer');
    if (drawer) drawer.classList.toggle('open', this._isChatOpen);
  }

