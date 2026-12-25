  _openChatInfo() {
    const chat = this._open;
    if (!chat) return;
    this._closeSearch();
    const root = this.shadowRoot;
    const pane = root.querySelector('.gallery');
    this._chatInfo = { chat, kind: 'info', data: null, error: false, busy: false };
    const siblings = root.querySelectorAll('.list-pane, .chat-pane, .reader-bar');
    siblings.forEach((element) => { element.inert = true; });
    pane.hidden = false;
    this._galleryTab('info');
    pane.querySelector('[data-g="close"]').focus({ preventScroll: true });
    this._loadChatInfo();
    this._syncChatAuto(this._chatInfo);
  }

  _chatAutoRequest(chat, auto) {
    return this._hass.callWS({
      type: 'chatassistant/translate/chat_auto', module: chat.module, chat_id: String(chat.id),
      ...(auto === undefined ? {} : { auto }),
    });
  }

  _canSetChatAuto(chat) {
    return this._tl?.enabled && this._tl.auto && this._hass?.user?.is_admin
      && !String(chat.id).startsWith('import_');
  }

  async _syncChatAuto(info, auto) {
    if (!info || info.autoPending || !this._canSetChatAuto(info.chat)) return;
    info.autoPending = true;
    try {
      const result = await this._chatAutoRequest(info.chat, auto);
      info.auto = result.auto;
    } catch {
      if (this._chatInfo === info) this._toast(caT('Automatische Übersetzung konnte nicht aktualisiert werden.'));
    } finally {
      info.autoPending = false;
      if (this._chatInfo === info) this._renderChatInfo();
    }
  }

  _closeGallery(restoreFocus = false) {
    const root = this.shadowRoot;
    const pane = root && root.querySelector('.gallery');
    this._closeViewer();
    clearTimeout(this._chatInfo?.refreshTimer);
    this._chatInfo = null;
    this._gallery = null;
    if (this._galleryObserver) { this._galleryObserver.disconnect(); this._galleryObserver = null; }
    if (!pane || pane.hidden) return;
    pane.hidden = true;
    root.querySelectorAll('.list-pane, .chat-pane, .reader-bar').forEach((element) => { element.inert = false; });
    pane.querySelector('.g-body').innerHTML = '';
    pane.querySelector('.g-info').innerHTML = '';
    if (restoreFocus) root.querySelector('.info-toggle')?.focus({ preventScroll: true });
  }

  _galleryTab(kind) {
    const info = this._chatInfo;
    if (!info) return;
    const { chat } = info;
    info.kind = kind;
    this._galleryObserver?.disconnect();
    this._gallery = null;
    const pane = this.shadowRoot.querySelector('.gallery');
    const body = pane.querySelector('.g-body');
    const details = pane.querySelector('.g-info');
    const isGallery = CA_GALLERY_TABS.some((tab) => tab.kind === kind);
    caMsgSelectTab(pane, kind);
    details.hidden = isGallery;
    body.hidden = !isGallery;
    if (!isGallery) {
      details.scrollTop = 0;
      this._renderChatInfo();
      return;
    }
    this._gallery = { chat, kind, items: [], next: null, done: false, loading: false, error: '', scanned: 0 };
    body.scrollTop = 0;
    this._renderChatInfo();
    this._loadGallery();
  }

  _scheduleChatInfoRefresh(module, id) {
    const info = this._chatInfo;
    if (!info || info.refreshTimer || info.chat.module !== module || String(info.chat.id) !== String(id)
      || !['group', 'channel'].includes(info.data?.kind || info.chat.kind)
      || String(id).startsWith('import_')) return;
    // Chat info also loads message counts. Combine bursts of messages into one refresh.
    const timer = setTimeout(async () => {
      await info.request;
      if (this._chatInfo === info && info.refreshTimer === timer) this._loadChatInfo();
    }, 1000);
    info.refreshTimer = timer;
  }

  _loadChatInfo() {
    const info = this._chatInfo;
    if (!info) return;
    clearTimeout(info.refreshTimer);
    info.refreshTimer = null;
    if (info.request) {
      info.refreshPending = true;
      return info.request;
    }
    info.request = Promise.resolve().then(() => this._refreshChatInfo(info));
    this._renderChatInfo();
    return info.request;
  }

  async _refreshChatInfo(info) {
    const { chat } = info;
    while (this._chatInfo === info) {
      info.refreshPending = false;
      try {
        const data = await this._hass.callWS({
          type: 'chatassistant/messenger/chat_info', module: chat.module, chat_id: String(chat.id),
        });
        if (this._chatInfo !== info) return;
        if (!info.refreshPending) {
          info.data = data;
          info.error = false;
          if (['group', 'channel'].includes(data.kind)) this._updateGroupName(chat, data.name);
        }
      } catch {
        if (this._chatInfo !== info) return;
        info.error = true;
      }
      if (!info.refreshPending) {
        info.request = null;
        this._renderChatInfo();
        return;
      }
    }
  }

  _updateGroupName(chat, name) {
    if (!name || name === String(chat.id)) return;
    const listed = this._findChat(chat.module, chat.id);
    const updateList = listed && listed.name !== name;
    const updateHeader = this._isOpen(chat.module, chat.id) && this._open.name !== name;
    if (updateList) listed.name = name;
    if (updateHeader) {
      this._open.name = name;
      this._renderHeader();
    }
    if (updateList) this._renderList();
  }

  _canManageChat(info) {
    const { chat, data } = info;
    return this._hass?.user?.is_admin === true && !info.error
      && this._modules.some((module) => module.key === chat.module && module.status === 'connected')
      && !String(chat.id).startsWith('import_')
      && ['group', 'channel'].includes(data?.kind)
      && data.can_manage === true && data.is_admin === true;
  }

  _canTagMember(info, member) {
    // In WhatsApp every member sets the own tag and nobody else's
    return member?.id && (info.chat.module === 'whatsapp' ? member.self : this._canManageChat(info))
      && (info.chat.module !== 'telegram' || member.admin)
      && this._modules.some((mod) => mod.key === info.chat.module && mod.capabilities?.includes('member_tags'));
  }

  _renderChatInfo() {
    const info = this._chatInfo;
    if (!info) return;
    const { chat, data, kind } = info;
    const pane = this.shadowRoot.querySelector('.gallery');
    const details = pane.querySelector('.g-info');
    const membersTab = pane.querySelector('.g-tab[data-kind="members"]');
    const hasMembers = Array.isArray(data?.members);
    const name = data?.name && data.name !== String(chat.id) ? data.name : chat.name || String(chat.id);
    pane.querySelector('.g-title').textContent = name;
    membersTab.hidden = !hasMembers;
    if (kind === 'members' && !hasMembers) {
      this._galleryTab('info');
      pane.querySelector('.g-tab[data-kind="info"]').focus();
      return;
    }
    if (details.hidden) return;
    const canManage = this._canManageChat(info);
    const action = (id, label, member = null) => `<button type="button" class="g-action" data-g="${id}"${member
      ? ` data-member="${caEscape(member.id)}" aria-label="${caEscape(`${member.name || member.id} · ${label}`)}"` : ''}
      ${info.busy ? ' aria-disabled="true"' : ''}>${caEscape(label)}</button>`;
    const status = info.request && (!data || info.error) ? caT('Wird geladen …')
      : info.error ? caT('Die Chat-Info konnte nicht geladen werden.') : '';
    const notice = `<div role="status"${status ? ' class="hint"' : ''}>${caEscape(status)}</div>`;
    const current = this.shadowRoot.activeElement;
    if (kind === 'members') {
      details.innerHTML = notice + (canManage ? action('member-add', caT('Mitglied hinzufügen')) : '')
        + (data.members.length ? `<ul class="g-members">${data.members.map((member) => {
          const label = member.name || member.id;
          const grant = member.admin ? caT('Adminrechte entziehen') : caT('Adminrechte vergeben');
          return `<li><div class="g-member-name">${caEscape(label)}${member.tag ? ` <small class="member-tag">${caEscape(member.tag)}</small>` : ''}${member.admin ? ` <small>${caEscape(caT('Admin'))}</small>` : ''}</div>
            ${canManage && member.id || this._canTagMember(info, member) ? `<div class="g-actions">
              ${this._canTagMember(info, member) ? action('member-tag', caT('Mitglieds-Tag bearbeiten'), member) : ''}
              ${canManage ? action('member-admin', grant, member) + action('member-remove', caT('Mitglied entfernen'), member) : ''}
            </div>` : ''}</li>`;
        }).join('')}</ul>` : `<div class="hint">${caT('Keine Mitglieder')}</div>`);
    } else {
      const imported = String(chat.id).startsWith('import_');
      const kindLabel = imported ? caT('Archiv (nur Lesen)') : ({ group: caT('Gruppe'), channel: caT('Kanal') }[data?.kind || chat.kind] || caT('Direktchat'));
      details.innerHTML = notice + `
        ${info.error ? action('info-retry', caT('Nochmal versuchen')) : ''}
        <div class="g-profile">
          ${this._chatAvatar(chat)}
          <div><h3>${caEscape(name)}</h3><span>${caEscape([CA_MESSENGER_MODULES[chat.module]?.label || chat.module, kindLabel].join(' · '))}</span></div>
        </div>
        ${data?.description ? `<p class="g-description">${caEscape(data.description)}</p>` : ''}
        ${data?.counts ? `<dl class="g-counts">${[
          [caT('Medien'), data.counts.media], [caT('Dokumente'), data.counts.documents], [caT('Links'), data.counts.links],
        ].map(([label, count]) => `<div><dt>${caEscape(label)}</dt><dd>${Number(count) || 0}</dd></div>`).join('')}</dl>` : ''}
        <div class="g-actions">
          ${this._canSetChatAuto(chat) && typeof info.auto === 'boolean'
            ? action('chat-auto', info.auto ? caT('Automatisch übersetzen: an') : caT('Automatisch übersetzen: aus')) : ''}
          ${imported ? '' : action('mute', (chat.muted || data?.muted) ? caT('Stummschaltung aufheben') : caT('Chat stummschalten'))}
          ${data?.chat_timer_options?.length ? action('chat-timer', data.chat_timer == null
            ? caT('Ablaufzeit einstellen') : caT('Ablaufzeit: {0}', this._timerLabel(data.chat_timer))) : ''}
          ${(chat.pinned || data?.pinned) ? `<span class="g-pin"><ha-icon class="ca-i" icon="mdi:pin" aria-hidden="true"></ha-icon> ${caT('Angeheftet')}</span>` : ''}
        </div>
        ${canManage ? `<div class="g-actions g-manage">
          ${action('group-name', caT('Namen ändern'))}
          ${action('group-description', caT('Beschreibung ändern'))}
          ${hasMembers ? '' : action('member-add', caT('Mitglied hinzufügen'))}
          ${action('group-leave', caT('Gruppe verlassen'))}
        </div>` : ''}`;
      const avatar = details.querySelector('.chat-avatar-photo');
      if (avatar) this._loadMedia(avatar);
    }
    if (current && !current.isConnected) this._restoreInfoFocus(current);
  }

  _timerLabel(seconds) {
    if (!seconds) return caT('Aus');
    if (seconds === 86400) return caT('24 Stunden');
    if (seconds % 86400 === 0) return caT('{0} Tage', seconds / 86400);
    return seconds >= 3600 ? caT('{0} Std.', Math.round(seconds / 3600)) : caT('{0} Min.', Math.max(1, Math.round(seconds / 60)));
  }

  async _setChatTimer(button) {
    const info = this._chatInfo;
    if (!info?.data?.chat_timer_options || info.busy) return;
    const { chat, data } = info;
    info.busy = true;
    try {
      const value = await caDialog(this.shadowRoot, {
        title: caT('Ablaufzeit'),
        message: data.chat_timer_options.includes(0)
          ? caT('Neue Nachrichten verschwinden nach dieser Zeit bei allen im Chat.')
          : caT('Neue Nachrichten verschwinden nach dieser Zeit bei allen im Chat. Ausschalten geht nur in der App.'),
        confirmText: caT('Speichern'), focusCancel: true,
        options: data.chat_timer_options.map((seconds) => ({
          value: String(seconds), label: this._timerLabel(seconds), selected: seconds === data.chat_timer,
        })),
      });
      if (value === null || this._chatInfo !== info) return;
      const result = await this._hass.callWS({
        type: 'chatassistant/messenger/chat_timer_set', module: chat.module, chat_id: String(chat.id), seconds: Number(value),
      });
      data.chat_timer = result.seconds;
    } catch (err) {
      this._toast(caT('Die Ablaufzeit konnte nicht geändert werden. {0}', err?.message || ''));
    } finally {
      info.busy = false;
      if (this._chatInfo === info) {
        this._renderChatInfo();
        if (this.shadowRoot.activeElement === null) this._restoreInfoFocus(button);
      }
    }
  }

  // ---- calls of the messengers (F23) ---------------------------------

