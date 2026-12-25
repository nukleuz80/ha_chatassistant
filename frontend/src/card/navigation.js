  // Share the profile across the cards of this runtime, including pending writes.
  _navProfile() {
    const preview = this._isPreviewMode();
    const host = preview ? this : this._rt || this;
    const owner = this._hass?.user?.id;
    const key = 'chatassistant_nav';
    const local = `${key}:${owner}`;
    if (host._nav && host._nav.owner === owner) return host._nav;
    const valid = (value) => Array.isArray(value?.order) && Array.isArray(value?.hidden);
    const state = host._nav = { owner };
    if (!owner || preview) return state;
    try {
      const cached = JSON.parse(safeGetStorage(local, 'null'));
      if (valid(cached)) state.value = cached;
    } catch { /* Ignore damaged browser data. */ }
    const cache = () => safeSetStorage(local, JSON.stringify(state.value));
    state.save = (card, value) => {
      state.value = value;
      cache();
      safeSetStorage(local + ':pending', '1');
      state.pending = (state.pending || Promise.resolve()).then(async () => {
        if (host._nav !== state || card._hass?.user?.id !== owner) return;
        try {
          await card._hass.callWS({ type: 'frontend/set_user_data', key, value });
          if (state.value === value) safeSetStorage(local + ':pending', '');
        } catch { /* Retry the pending local copy on the next load. */ }
      });
    };
    state.ready = (async () => {
      let result;
      try { result = await this._hass.callWS({ type: 'frontend/get_user_data', key }); }
      catch { return; } // Keep the local copy when the frontend API is unavailable.
      if (host._nav !== state || state.pending || this._hass?.user?.id !== owner) return;
      if (state.value && safeGetStorage(local + ':pending', '')) {
        state.save(this, state.value);
      } else if (valid(result?.value)) {
        state.value = result.value;
        cache();
        this._refreshNavigation();
      }
    })();
    return state;
  }

  _navigation() {
    const defaults = this._defaultTabs();
    const profile = this._navProfile().value;
    const byId = new Map(defaults.map((t) => [t.id, t]));
    const known = [...new Set(profile?.order)].filter((id) => byId.has(id));
    // Reserve the original slots of new tabs, then fill the rest in saved order.
    const saved = new Set(known);
    let next = 0;
    const tabs = defaults.map((t) => saved.has(t.id) ? byId.get(known[next++]) : t);
    const hidden = new Set(profile ? profile.hidden.filter((id) => byId.has(id))
      : defaults.filter((t) => t.camera ? this._cameraHidden(t.camera)
        : t.id === 'stats' && this._showStatsTab === false).map((t) => t.id));
    if (tabs.length && hidden.size === tabs.length) hidden.delete(tabs[0].id);
    return { tabs, hidden };
  }

  _saveNavigation(order, hidden) {
    const profile = this._navProfile();
    const value = { order, hidden: [...hidden] };
    if (profile.save) profile.save(this, value);
    else profile.value = value;
    this._refreshNavigation();
  }

  _refreshNavigation() {
    const cards = this._isPreviewMode() ? [this] : this._rt?.uiCards?.() || [this];
    for (const card of cards) {
      if (!card.shadowRoot?.querySelector?.('.ca-tabs')) continue;
      const navigation = card._navigation();
      if (card._currentTab === 'stations' && navigation.hidden.has('stations')
          && card._navLinked !== 'stations' && !card._call && !card._directChat) {
        card._goHomeTab(card._firstVisibleTab(navigation));
      } else {
        card._refreshTabBar();
        const summary = card.shadowRoot.querySelector('#navSummary');
        if (summary) summary.textContent = card._navSummary(navigation);
        const list = card.shadowRoot.querySelector('.ca-nav-list');
        if (list) list.innerHTML = card._navRows();
      }
    }
  }

  _firstVisibleTab({ tabs, hidden }) {
    return tabs.find((t) => !hidden.has(t.id))?.id || 'settings';
  }

  _refreshTabBar() {
    const old = this.shadowRoot?.querySelector?.('.ca-tabs');
    if (!old) return;
    const focus = old.contains(this.shadowRoot.activeElement) && this.shadowRoot.activeElement.id;
    const left = old.scrollLeft;
    const container = old.parentNode;
    this._cancelNavDrag?.();
    old.outerHTML = this._homeTabs();
    const bar = container.querySelector('.ca-tabs');
    this._bindTabBar(container);
    bar.scrollLeft = left;
    if (focus) (this.shadowRoot.getElementById(focus) || bar.querySelector('.active'))?.focus();
  }

  _navSummary({ tabs, hidden } = this._navigation()) {
    const total = tabs.length + 1; // Settings is always visible.
    return caT('{0} von {1} Reitern sichtbar', total - hidden.size, total);
  }

  _navRows() {
    const { tabs, hidden } = this._navigation();
    return tabs.map(({ id, label, camera }, i) => {
      const shown = !hidden.has(id);
      return `<li class="ca-set-row" data-nav-id="${caEscape(id)}">
        <span class="ca-set-text">${caEscape(label)}</span>
        <button type="button" class="chip-btn" data-nav="up" aria-label="${caEscape(caT('{0} nach oben', label))}" ${i ? '' : 'disabled'}>↑</button>
        <button type="button" class="chip-btn" data-nav="down" aria-label="${caEscape(caT('{0} nach unten', label))}" ${i + 1 === tabs.length ? 'disabled' : ''}>↓</button>
        <button type="button" class="chip-btn" data-nav="toggle" role="switch" aria-checked="${shown}"
          ${camera ? `data-camera-setting="${caEscape(camera.id)}"` : ''}
          aria-label="${caEscape(caT('{0} anzeigen', label))}" ${shown && tabs.length - hidden.size === 1 ? 'disabled' : ''}>
          ${shown ? '✓ ' : ''}${caT('Anzeigen')}</button>
      </li>`;
    }).join('') + `<li class="ca-set-row">${caT('Einstellungen')} · ${caT('Immer sichtbar, letzter Reiter')}</li>`;
  }

  _bindNavSettings(container) {
    const opener = container.querySelector('#btnNavSettings');
    if (!opener) return;
    opener.onclick = async () => {
      const editor = document.createElement('section');
      editor.className = 'ca-nav-editor';
      editor.innerHTML = `
        <ol class="ca-nav-list">${this._navRows()}</ol>
        <button type="button" class="chip-btn" data-nav="reset">${caT('Standard wiederherstellen')}</button>
        <div role="status" aria-live="polite"></div>`;
      this._bindNavEditor(editor);
      await caDialog(this.shadowRoot, {
        title: caT('Navigation anpassen'),
        message: caT('Reiter direkt ziehen, auf dem Handy vorher kurz gedrückt halten. In der Liste mit ↑ und ↓ verschieben.'),
        content: editor, confirmText: caT('Schließen'), cancelText: '',
      });
      opener.focus();
    };
  }

  _bindNavEditor(editor) {
    const change = (button, action) => {
      const { tabs, hidden } = this._navigation();
      const order = tabs.map((t) => t.id);
      const id = button.closest('[data-nav-id]')?.dataset.navId;
      const index = order.indexOf(id);
      const live = editor.querySelector('[aria-live]');
      if (action === 'reset') {
        this._saveNavigation([], []);
        live.textContent = caT('Standard wiederhergestellt');
        return;
      }
      if (index < 0) return;
      let target = index;
      if (action === 'toggle') {
        if (!hidden.delete(id)) {
          if (order.length - hidden.size <= 1) return;
          hidden.add(id);
        }
      } else {
        target += action === 'up' ? -1 : 1;
        if (target < 0 || target >= order.length) return;
        order.splice(index, 1);
        order.splice(target, 0, id);
        live.textContent = caT('{0} auf Position {1} von {2}', tabs[index].label, target + 1, order.length);
      }
      this._saveNavigation(order, hidden);
      const row = editor.querySelectorAll('[data-nav-id]')[target];
      (row.querySelector(`[data-nav="${button.dataset.nav}"]:enabled`) || row.querySelector('button:enabled'))?.focus();
    };
    editor.onclick = (event) => {
      const button = event.target.closest('[data-nav]');
      if (button && !button.disabled) change(button, button.dataset.nav);
    };
    editor.onkeydown = (event) => {
      if (!event.target.closest('[data-nav-id]') || !['ArrowUp', 'ArrowDown'].includes(event.key)) return;
      event.preventDefault();
      change(event.target, event.key === 'ArrowUp' ? 'up' : 'down');
    };
  }

  _bindNavDrag(bar) {
    let drag;
    const finish = (commit = false) => {
      if (!drag) return;
      const { source, timer, frame, before, active, pointer } = drag;
      drag = null;
      this._cancelNavDrag = null;
      clearTimeout(timer);
      if (frame) cancelAnimationFrame(frame);
      if (source.hasPointerCapture?.(pointer)) source.releasePointerCapture(pointer);
      source.classList.remove('ca-dragging');
      before?.classList.remove('ca-insert');
      if (!active || !commit || !before) return;
      const { tabs, hidden } = this._navigation();
      const order = tabs.map((t) => t.id);
      const id = source.dataset.homeTab;
      const from = order.indexOf(id);
      if (from < 0) return;
      order.splice(from, 1);
      const to = order.indexOf(before.dataset.homeTab);
      order.splice(to < 0 ? order.length : to, 0, id);
      if (order[from] !== id) this._saveNavigation(order, hidden);
    };
    const update = () => {
      if (!drag || !bar.isConnected) return finish();
      const { x, source } = drag;
      const rect = bar.getBoundingClientRect();
      const direction = x < rect.left + 32 ? -1 : x > rect.right - 32 ? 1 : 0;
      const previous = bar.scrollLeft;
      if (direction) bar.scrollLeft += direction * 8;
      const before = [...bar.children].find((tab) => {
        if (tab === source) return false;
        const box = tab.getBoundingClientRect();
        return tab.dataset.homeTab === 'settings' || x < box.left + box.width / 2;
      });
      if (before !== drag.before) {
        drag.before?.classList.remove('ca-insert');
        before.classList.add('ca-insert');
        drag.before = before;
      }
      drag.frame = bar.scrollLeft !== previous ? requestAnimationFrame(update) : null;
    };
    const start = () => {
      drag.active = true;
      drag.source.classList.add('ca-dragging');
      if (drag.touch) navigator.vibrate?.(20);
      update();
    };
    bar.onpointerdown = (event) => {
      const source = event.target.closest('[data-home-tab]');
      if (!source || source.dataset.homeTab === 'settings' || event.button !== 0 || !event.isPrimary) return;
      finish();
      const touch = event.pointerType === 'touch';
      this._cancelNavDrag = () => finish();
      drag = { source, touch, pointer: event.pointerId, x: event.clientX, y: event.clientY };
      source.setPointerCapture(event.pointerId);
      if (touch) drag.timer = setTimeout(start, 500);
    };
    bar.onpointermove = (event) => {
      if (drag?.pointer !== event.pointerId) return;
      if (!drag.active) {
        if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 6) return;
        if (drag.touch) return finish();
        drag.x = event.clientX;
        return start();
      }
      drag.x = event.clientX;
      if (!drag.frame) update();
    };
    // Only intercept scrolling after the hold. A normal swipe stays native.
    bar.addEventListener('touchmove', (event) => {
      if (drag?.active && event.cancelable) event.preventDefault();
    }, { passive: false });
    bar.oncontextmenu = (event) => { if (drag?.touch) event.preventDefault(); };
    bar.onpointercancel = bar.onlostpointercapture = (event) => {
      if (drag?.pointer === event.pointerId) finish();
    };
    bar.onpointerup = (event) => {
      if (drag?.pointer !== event.pointerId) return;
      if (drag.active) {
        const suppress = (click) => { if (click.detail) click.stopImmediatePropagation(); };
        bar.addEventListener('click', suppress, true);
        setTimeout(() => bar.removeEventListener('click', suppress, true), 0);
      }
      finish(true);
    };
  }

  _defaultTabs() {
    const txCount = this._unseenTranscriptCount();
    const isAdmin = Boolean(this._hass && this._hass.user && this._hass.user.is_admin);
    const tabs = [];
    // Conference, ring all and the baby monitor start here too.
    if (this._may('chat', 'calls', 'babyphone')) {
      const only = !this._may('chat', 'calls');
      tabs.push({ id: 'stations', el: 'tabStations', icon: only ? 'mdi:baby-face-outline' : this._may('calls') ? 'mdi:phone-outline' : 'mdi:chat-outline', label: only ? caT('Babyphone') : caT('Chat') });
    }
    if (this._may('history')) tabs.push(
      { id: 'transcripts', el: 'tabTranscripts', icon: 'mdi:text-box-multiple-outline', label: txCount ? caT('Protokolle ({0})', txCount) : caT('Protokolle'), count: txCount },
      { id: 'history', el: 'tabHistory', icon: 'mdi:history', label: caT('Anrufe') },
    );
    if (this._may('phone') && this._phoneEnabled()) {
      const missed = this._phoneMissedCount();
      tabs.splice(tabs[0]?.id === 'stations' ? 1 : 0, 0, { id: 'phone', el: 'tabPhone', icon: 'mdi:phone-classic', label: this._phoneTabLabel(missed), count: missed });
    }
    if (isAdmin) tabs.push({ id: 'automations', el: 'tabAutomations', icon: 'mdi:robot-outline', label: caT('Automationen') });
    if (this._statsAvailable()) tabs.push({ id: 'stats', el: 'tabStats', icon: 'mdi:chart-bar', label: caT('Statistik') });
    if (this._messengerAvailable && this._may('messenger')) {
      for (const t of this._messengerTabs || []) {
        tabs.push({ id: `chat:${t.key}`, el: this._chatTabEl(t.key), icon: CA_MESSENGER_TAB_ICONS[t.key] || 'mdi:chat-outline', label: this._chatsTabLabel(t), count: (this._messengerUnread || {})[t.key] || 0 });
      }
      for (const b of this._bridges || []) {
        tabs.push({ id: `chat:bridge:${b.id}`, el: this._chatTabEl(`bridge_${b.id}`), icon: 'mdi:account-group-outline', label: b.name, experimental: true });
      }
    }
    if (this._xploraTabAvailable()) {
      const count = this._xploraUnreadCount();
      tabs.push({ id: 'xplora', el: 'tabXplora', icon: 'mdi:watch-variant', count, label: this._xploraTabLabel(count) });
    }
    for (const camera of (this._may('cameras') && this._rt?.cameras) || []) {
      const id = `cam:${camera.id}`;
      tabs.push({ id, el: id, icon: this._cameraIcon(camera), label: camera.name, camera });
    }
    return tabs;
  }

  _homeTabs({ tabs: all, hidden } = this._navigation()) {
    // Keep an opened temporary tab accessible until the user leaves its panel.
    const tabs = all.filter((t) => {
      t.ringing = t.camera && (this._rt?.dock?._doorbellEvents?.has(t.camera.id)
        || (this._cameraView?.camera.id === t.camera.id && this._cameraView.ringing));
      t.temporary = hidden.has(t.id) && (t.ringing || t.count > 0 || this._navLinked === t.id);
      return !hidden.has(t.id) || t.temporary || this._currentTab === t.id;
    });
    tabs.push({ id: 'settings', el: 'tabSettings', icon: 'mdi:cog-outline', label: caT('Einstellungen') });
    return `<div class="ca-tabs" role="tablist">
      ${tabs.map((t) => {
        const selected = this._currentTab === t.id;
        const ringing = t.ringing;
        const label = t.experimental ? `${t.label} (${caT('Experimentell')})` : t.label;
        const unreadXplora = t.id === 'xplora' && t.count;
        const missedPhone = t.id === 'phone' && t.count;
        return `<button type="button" class="ca-tab ${t.temporary ? 'ca-temporary ' : ''}${selected ? 'active' : ''}${t.id === 'settings' ? ' ca-tab-icon' : ''}${ringing ? ' ca-camera-ringing' : ''}${unreadXplora ? ' ca-xplora-unread' : ''}${missedPhone ? ' ca-phone-unread' : ''}"
          id="${caEscape(t.el)}" data-home-tab="${caEscape(t.id)}" ${t.camera ? 'data-camera-tab' : ''} role="tab" aria-selected="${selected}" aria-controls="caHomePanel" tabindex="${selected ? 0 : -1}"
          title="${caEscape(label)}" aria-label="${caEscape(ringing ? caT('{0} klingelt', label) : label)}"><ha-icon icon="${t.icon}"></ha-icon>${t.id === 'settings' ? '' : `<span class="tab-label">${caEscape(t.label)}${t.experimental ? ` ${caExperimentalBadge()}` : ''}</span><span class="tab-count" aria-hidden="true">${caEscape(String(t.count || ''))}</span>`}</button>`;
      }).join('')}
    </div>`;
  }

  _homeHtml(localStations, remoteStations) {
    if (!this._isPreviewMode() && caAccess.get(this._hass) === undefined) {
      // First visit of this user: wait instead of showing what may be blocked.
      return `<div class="ca-tabs" role="tablist"></div><div class="ca-pane" id="caHomePanel" role="tabpanel" tabindex="0">
        <div class="ca-empty" role="status">${caT('Verbindet …')}</div></div>`;
    }
    const navigation = this._navigation();
    const link = new URLSearchParams(window.location.search).get('ca_tab');
    if (link !== this._navLink) {
      this._navLink = link;
      this._navLinked = null;
      this._navLinkPending = link;
    }
    if (this._navLinkPending && navigation.tabs.some((t) => t.id === link)) {
      this._navLinkPending = null;
      this._navLinked = link;
      if (link !== 'xplora' && this._currentTab !== link) {
        this._disposeCameraView();
        this._cameraPaused = false;
        this._currentTab = link;
        this._loadHomeTab(link);
      }
    }
    const xploraLink = this._xploraLinkPath();
    if (xploraLink && xploraLink !== this._openedXploraLink && this._xploraTabAvailable()) {
      this._openedXploraLink = xploraLink;
      this._xploraLinkedWatch = new URLSearchParams(window.location.search).get('ca_xplora_watch');
      if (this._currentTab !== 'xplora') {
        this._disposeCameraView();
        this._cameraPaused = false;
        this._xploraRefreshOnMount = true;
        this._currentTab = 'xplora';
      }
    }
    if (this._currentTab !== 'settings' && !navigation.tabs.some((t) => t.id === this._currentTab)) {
      this._currentTab = this._may('chat', 'calls', 'babyphone') ? 'stations' : this._firstVisibleTab(navigation);
    }
    if (this._currentTab === 'stations' && this._navLinked !== 'stations' && navigation.hidden.has('stations')) {
      this._currentTab = this._firstVisibleTab(navigation);
      this._loadHomeTab(this._currentTab);
    }
    const camera = this._cameraForTab();
    const tab = this._currentTab;
    let body;
    if (tab.startsWith('chat:bridge:') && this._messengerAvailable) body = '<div id="caBridgeSlot"></div>';
    else if (tab.startsWith('chat:') && this._messengerAvailable) {
      if (this._messengerEl) this._messengerEl.module = tab.slice(5);
      body = '<div id="caMessengerSlot"></div>';
    }
    else if (tab === 'xplora') body = '<div id="caXploraSlot"></div>';
    else if (tab === 'transcripts') body = this._transcriptsTabHtml();
    else if (tab === 'history') body = this._historyTabHtml();
    else if (tab === 'phone' && this._phoneEnabled()) body = this._phoneTabHtml();
    else if (tab === 'automations' && this._hass && this._hass.user && this._hass.user.is_admin) body = this._automationsTabHtml();
    else if (tab === 'stats' && this._statsAvailable()) body = this._statsTabHtml();
    else if (tab === 'settings') body = this._settingsTabHtml(remoteStations);
    else if (camera) body = this._cameraTabHtml(camera);
    else body = this._startTabHtml(localStations);
    return `${this._homeTabs(navigation)}<div class="ca-pane" id="caHomePanel" role="tabpanel" tabindex="0">${body}</div>`;
  }

