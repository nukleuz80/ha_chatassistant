  async _initMessenger() {
    // Chats tab only for admins with at least one enabled messenger module
    if ((this._originConfig && this._originConfig.show_chats === false) || (this._config && this._config.show_chats === false)) return;
    if (this._messengerRequest || !caMay(this._hass, 'messenger')) return;
    const request = {};
    this._messengerRequest = request;
    let modules = [];
    try {
      modules = await this._hass.callWS({ type: 'chatassistant/messenger/modules' });
    } catch (err) {
      // Not for non-admins; otherwise (Home Assistant still starting) once more
      if (err && err.code !== 'unauthorized' && this._messengerRequest === request) {
        this._messengerRetry = setTimeout(() => {
          this._messengerRetry = null;
          this._messengerRequest = null;
          if (this._modulesReady && !this._messengerEl) this._initMessenger();
        }, 30000);
      }
      return;
    }
    if (this._messengerRequest !== request || !modules.length) return;
    this._messengerAvailable = true;
    // One tab per messenger, named after it: "Telegram", "WhatsApp" … (v2.13.3)
    const order = Object.keys(CA_MESSENGER_MODULES);
    const rank = (key) => (order.includes(key) ? order.indexOf(key) : order.length);
    this._messengerTabs = modules
      .map((m) => ({ key: m.key, name: m.name || (CA_MESSENGER_MODULES[m.key] || {}).label || m.key }))
      .sort((a, b) => rank(a.key) - rank(b.key));
    this._messengerUnread = {};
    this._messengerEl = document.createElement('chatassistant-messenger');
    this._messengerEl.onIncomingMessage = (message, chat) => this._showMessengerMessage(message, chat);
    this._messengerEl.canDialContact = () => this._phoneEnabled() || !!this._rt?.tabs?.phoneEnabled;
    this._messengerEl.onDialContact = (number) => this._phoneDial(number);
    this._messengerEl.onUnreadChange = (_total, byModule) => {
      this._messengerUnread = byModule || {};
      const cards = this._rt ? this._rt.uiCards() : [this];
      for (const card of cards) {
        const hidden = card._rt?._nav?.value?.hidden;
        if (hidden && this._messengerTabs.some((t) => hidden.includes(`chat:${t.key}`))) card._refreshTabBar();
        for (const t of this._messengerTabs) {
          const tab = card.shadowRoot && card.shadowRoot.getElementById(card._chatTabEl(t.key));
          const label = tab && tab.querySelector('.tab-label');
          if (label) {
            label.textContent = card._chatsTabLabel(t);
            tab.title = label.textContent;
            tab.setAttribute('aria-label', label.textContent);
            const count = tab.querySelector('.tab-count');
            if (count) count.textContent = card._messengerUnread[t.key] || '';
          }
        }
      }
    };
    this._messengerEl.onNewBridge = () => this._editBridge(null);
    this._messengerEl.hass = this._hass;
    await this._loadBridges();
    if (this._rt) this._rt.broadcastUi('_updateView');
    else this._updateView();
  }

  // Family group (#439): one tab per bridge
  async _loadBridges() {
    try {
      this._bridges = await this._hass.callWS({ type: 'chatassistant/bridge/list' });
    } catch (err) {
      this._bridges = [];
    }
    if (this._bridgeEl) {
      const id = this._bridgeEl._bridge?.id;
      const bridge = this._bridges.find((b) => b.id === id);
      if (bridge) this._bridgeEl.bridge = bridge;
    }
  }

  async _editBridge(bridge) {
    const res = await caBridgeDialog(this.shadowRoot, this._hass, bridge);
    if (!res) return;
    await this._loadBridges();
    const card = this._rt?.dock?.expandedCard && this._rt.dock.expandedCard._currentTab?.startsWith('chat:') ? this._rt.dock.expandedCard : this;
    card._goHomeTab(res === 'deleted' ? 'stations' : `chat:bridge:${res.id}`);
    if (this._rt) this._rt.broadcastUi('_updateView');
  }

  _bridgeView(id) {
    const bridge = (this._bridges || []).find((b) => b.id === id);
    if (!bridge) return null;
    if (!this._bridgeEl) {
      this._bridgeEl = document.createElement('chatassistant-bridge-view');
      this._bridgeEl.onEdit = (b) => this._editBridge(b);
      this._bridgeEl.onChange = (b) => {
        this._bridges = (this._bridges || []).map((x) => (x.id === b.id ? b : x));
      };
    }
    this._bridgeEl.hass = this._hass;
    this._bridgeEl.bridge = bridge;
    return this._bridgeEl;
  }

  _stopMessenger() {
    this._messengerRequest = null;
    clearTimeout(this._messengerRetry);
    this._messengerRetry = null;
    this._messengerEl?.destroy();
    this._messengerEl = null;
    this._bridgeEl?.remove();
    this._bridgeEl = null;
    this._bridges = [];
    this._messengerAvailable = false;
  }

  _showMessengerMessage(message, chat) {
    const rt = this._rt;
    const target = `${chat.module}:${chat.id}`;
    // The list folds personal mutes into muted. Check their live deadline instead.
    if ((chat.muted && !chat.ca_muted) || this._isMutedTarget('chats', target)) return;
    rt?.showMessage(message.sender || chat.name || caT('Partner'), message.text, () => {
      if (rt.hasActiveSession() || this._isMutedTarget('chats', target)) return;
      const messenger = this._messengerEl;
      if (!messenger) return;
      rt.externalChatOpen = true;
      rt.dock.setMode('expanded');
      const card = rt.dock.expandedCard;
      if (!card) return;
      card._currentTab = `chat:${chat.module}`;
      card._updateView();
      void messenger._openChat(chat.module, chat.id, chat);
      rt.dock.shadowRoot.getElementById('btnDockMinimize').focus();
    });
  }

  _loadStationUi(registered = false) {
    if (!this._rt?.uiCards().length || (!registered && (!this._signaling?._subscribed || this._stationUiLoaded))) return;
    this._stationUiLoaded = true;
    this._loadTranscripts();
    this._loadCallLog();
    this._loadFriends();
    if (!registered) {
      this._phoneInit();
      this._rt.refreshCameras();
    }
  }

  _chatsTabLabel(tab) {
    const unread = (this._messengerUnread || {})[tab.key] || 0;
    return `${tab.name}${unread ? ` (${unread})` : ''}`;
  }

  _chatTabEl(key) {
    return `tabChat_${String(key).replace(/[^a-z0-9_]/gi, '')}`;
  }

