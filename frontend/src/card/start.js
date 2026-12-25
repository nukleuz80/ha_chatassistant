  _contactChatBtn(targetId, name, { room = false, disabled = false } = {}) {
    if (!this._may('chat') || this._stationBlocks(targetId, 'accepts_chat')) return '';
    const unread = this._chatThreadUnread(targetId);
    const label = unread
      ? (unread > 1 ? caT('Chat mit {0} – {1} neue Nachrichten', name, unread) : caT('Chat mit {0} – 1 neue Nachricht', name))
      : caT('Chat mit {0}', name);
    return `<button class="ca-icon-btn ca-notify-btn chat-contact-btn${unread ? ' has-unread ca-btn-pulse' : ''}" data-chat="${this._escape(targetId)}" data-name="${this._escape(name)}" data-chat-room="${room ? '1' : '0'}" ${disabled ? 'disabled' : ''} title="${this._escape(label)}" aria-label="${this._escape(label)}"><ha-icon icon="mdi:chat-outline"></ha-icon>${unread ? `<span class="chat-badge" aria-hidden="true">${unread > 9 ? '9+' : unread}</span>` : ''}</button>`;
  }

  /** The other user may not use this area: show no button that only fails. */
  _stationBlocks(targetId, flag) {
    return (this._stations || []).some((s) => s.station_id === targetId && s[flag] === false);
  }

  _contactCallBtn(targetId, name, mode, { room = false, disabled = false, id = '' } = {}) {
    if (!this._may('calls') || this._stationBlocks(targetId, 'accepts_calls')) return '';
    const isVideo = mode === 'video';
    const missed = this._missedCallCount(targetId, isVideo ? 'video' : 'audio');
    const base = isVideo ? caT('Videoanruf') : caT('Sprachanruf');
    const aria = missed
      ? (isVideo
        ? caT('Videoanruf an {0} – {1} verpasst', name, missed)
        : caT('Sprachanruf an {0} – {1} verpasst', name, missed))
      : (isVideo ? caT('Videoanruf an {0}', name) : caT('Sprachanruf an {0}', name));
    const title = missed ? `${base} (${caT('{0} verpasst', missed)})` : base;
    const attr = id
      ? `id="${this._escape(id)}"`
      : (room
        ? `data-room-call="${isVideo ? 'video' : 'audio'}" data-name="${this._escape(name)}"`
        : `data-${isVideo ? 'video' : 'audio'}="${this._escape(targetId)}" data-name="${this._escape(name)}"`);
    return `<button class="ca-icon-btn ca-notify-btn${missed ? ' ca-btn-pulse' : ''}" ${attr} ${disabled ? 'disabled' : ''} title="${this._escape(title)}" aria-label="${this._escape(aria)}"><ha-icon icon="mdi:${isVideo ? 'video' : 'phone'}"></ha-icon>${missed ? `<span class="chat-badge" aria-hidden="true">${missed > 9 ? '9+' : missed}</span>` : ''}</button>`;
  }

  _babyStartTileHtml() {
    const start = caBabyStart(this._rt?.engine || this);
    if (!start) return '';
    const count = caBabyReceivers(start).size;
    return `
        <button type="button" class="ca-quick-tile" id="btnBabyphoneStart">
          <span class="ca-quick-icon"><ha-icon icon="mdi:play"></ha-icon></span>
          <span class="ca-quick-title" style="white-space:normal;overflow-wrap:anywhere">${caT('Babyphone starten')}</span>
          <span class="ca-quick-sub">${count === 1 ? caT('Wie zuletzt · 1 Empfänger')
            : count ? caT('Wie zuletzt · {0} Empfänger', count) : caT('Wie zuletzt · ohne Empfänger')}</span>
        </button>`;
  }

  _startTabHtml(localStations) {
    const n = this._activeConferenceParticipants || 0;
    const plain = this._stations.filter((s) => !s.friend_id);
    const friends = this._stations.filter((s) => s.friend_id);
    const roomSaved = this._roomFriends().some((f) => f.room_id === this._roomId);
    const roomVer = this._roomVersionCompat();
    const roomCrit = Boolean(roomVer && roomVer.level === 'critical');
    const contacts = this._may('chat', 'calls');
    const calls = this._may('calls');
    const roomPartner = calls && this._roomId && !roomSaved ? `
      <div class="ca-row room">
        <div class="indicator ${this._roomPartnerOnline ? '' : (this._roomRelayBroken ? 'busy' : 'offline')}"></div>
        <div class="ca-row-main">
          <div class="ca-row-name">${this._escape(this._roomName || caT('Kumpel (Raum)'))} <span class="room-pill"><ha-icon class="ca-i" icon="mdi:key-variant"></ha-icon> ${caT('Raum')}</span>${caVersionChip(roomVer)}</div>
          <div class="ca-row-sub${roomCrit ? ' ca-ver-crit' : ''}">${roomCrit ? caT('Version passt nicht, Update nötig') : (this._roomPartnerOnline ? caT('Im Raum und bereit') : (this._roomRelayBroken ? caT('Vermittlung gestört') : caT('Wartet auf den Partner …')))}</div>
        </div>
        <div class="ca-row-actions${this._rowMoreCls('room')}">${this._rowMoreBtn('room', this._roomName || caT('Kumpel (Raum)'))}
          ${this._contactChatBtn('room_partner', this._roomName || caT('Kumpel (Raum)'), { room: true, disabled: !this._roomPartnerOnline || !(this._roomClient && this._roomClient._partnerPublicKey) })}
          ${this._contactCallBtn('room_partner', this._roomName || caT('Kumpel'), 'audio', { disabled: roomCrit, id: 'btnCallRoomAudio' })}
          ${this._contactCallBtn('room_partner', this._roomName || caT('Kumpel'), 'video', { disabled: roomCrit, id: 'btnCallRoomVideo' })}
          <button class="ca-icon-btn" id="btnSaveRoomFriend" title="${caT('Als Freund speichern')}" aria-label="${caT('{0} als Freund speichern', this._escape(this._roomName || caT('Kumpel')))}"><ha-icon icon="mdi:star-outline"></ha-icon></button>
        </div>
      </div>` : '';
    let rejoinBanner = '';
    if (calls && !this._call && n > 0) {
      try {
        const saved = JSON.parse(sessionStorage.getItem('chatassistant_rejoin_conf') || 'null');
        if (saved && saved.ts && Date.now() - Number(saved.ts) < 20000) {
          rejoinBanner = `
            <div class="ca-note" style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;">
              <span><ha-icon icon="mdi:account-group"></ha-icon> ${caT('Laufende Hauskonferenz fortsetzen')}</span>
              <button class="chip-btn" id="btnRejoinConf">${caT('Wieder beitreten')}</button>
            </div>`;
        }
      } catch (_e) {}
    }
    return `
      ${window.isSecureContext === false ? `
        <div class="ca-note warn"><ha-icon icon="mdi:lock-alert-outline"></ha-icon><span>${caT('Ohne HTTPS geöffnet: Der Browser sperrt Mikrofon und Kamera. Hier geht nur Zuhören und Zusehen.')}</span></div>
      ` : ''}
      ${this._selfVersionNote()}
      ${rejoinBanner}
      <div class="ca-quick">
        ${this._may('babyphone') ? `<button type="button" class="ca-quick-tile" id="btnBabyphone">
          <span class="ca-quick-icon"><ha-icon icon="mdi:baby-face-outline"></ha-icon></span>
          <span class="ca-quick-title" style="white-space:normal;overflow-wrap:anywhere">${caT('Babyphone und Geräuschwächter (experimentell)')}</span>
          <span class="ca-quick-sub">${caT('Senden oder zusehen')}</span>
        </button>${this._babyStartTileHtml()}` : ''}
        ${calls ? `<button class="ca-quick-tile conf ${n > 0 ? 'live' : ''}" id="btnJoinHauskonferenz">
          <span class="ca-quick-icon"><ha-icon icon="mdi:account-group"></ha-icon></span>
          <span class="ca-quick-title">${caT('Hauskonferenz')}</span>
          <span class="ca-quick-sub" id="confBannerSub">${n > 0 ? caT('{0} im Gespräch · beitreten', n) : caT('Alle Stationen zusammen')}</span>
        </button>` : ''}
        ${calls && localStations.filter((s) => s.status !== 'offline' && s.online !== false).length >= 2 ? `
          <button class="ca-quick-tile ring" id="btnBroadcastCall">
            <span class="ca-quick-icon"><ha-icon icon="mdi:bullhorn-outline"></ha-icon></span>
            <span class="ca-quick-title">${caT('Rundruf')}</span>
            <span class="ca-quick-sub">${caT('Alle Stationen klingeln')}</span>
          </button>
        ` : ''}
      </div>
      ${contacts ? `<div class="ca-section-title"><span>${caT('Stationen')}</span><span>${plain.length + (roomPartner ? 1 : 0)}</span></div>
      <div class="ca-list">
        ${roomPartner}
        ${plain.length === 0 && !roomPartner ? `
          <div class="ca-empty"><ha-icon icon="mdi:tablet-cellphone"></ha-icon>
            <div>${caT('Noch keine weitere Station online.')}</div>
            <small>${caT('Öffne das Dashboard auf einem zweiten Gerät; es erscheint dann hier.')}</small></div>
        ` : plain.map((s) => {
          const st = this._stationState(s);
          const busy = s.status !== 'idle';
          const muted = this._isContactMuted(s.station_id);
          const ver = this._stationVersionCompat(s);
          return `
          <div class="ca-row">
            <div class="indicator ${st.cls}"></div>
            <div class="ca-row-main">
              <div class="ca-row-name">${this._escape(s.name)}${muted ? ` <ha-icon class="ca-i" icon="mdi:bell-off-outline" title="${caT('Stummgeschaltet')}"></ha-icon>` : ''}${s.is_remote ? ' <span class="remote-pill"><ha-icon class="ca-i" icon="mdi:web"></ha-icon> Remote</span>' : ''}${caVersionChip(ver)}</div>
              <div class="ca-row-sub">${st.text}</div>
            </div>
            <div class="ca-row-actions${this._rowMoreCls(s.station_id)}">${this._rowMoreBtn(s.station_id, s.name)}
              <button class="ca-icon-btn" data-contact-mute="${this._escape(s.station_id)}" data-name="${this._escape(s.name)}" title="${muted ? caT('Stummschaltung bearbeiten') : caT('Kontakt stummschalten')}" aria-label="${caT('Stummschaltung für {0}', this._escape(s.name))}"><ha-icon icon="mdi:${muted ? 'bell-off-outline' : 'bell-outline'}"></ha-icon></button>
              ${this._contactChatBtn(s.station_id, s.name, { disabled: !s.public_key })}
              ${this._contactCallBtn(s.station_id, s.name, 'audio', { disabled: busy })}
              ${this._contactCallBtn(s.station_id, s.name, 'video', { disabled: busy })}
            </div>
          </div>`;
        }).join('')}
      </div>
      ${this._friendsHtml(friends)}` : ''}
      ${this._lastTranscriptHtml()}`;
  }

  // Narrow screens: one ⋮ per contact row unfolds its buttons (v2.50.1)
  _rowMoreCls(key) {
    return ` collapsible${this._openRow === String(key) ? ' open' : ''}`;
  }

  _rowMoreBtn(key, name) {
    const open = this._openRow === String(key);
    return `<button class="ca-icon-btn ca-row-more" data-row-more="${this._escape(String(key))}" aria-expanded="${open}" title="${open ? caT('Weniger') : caT('Aktionen')}" aria-label="${caT('{0} für {1}', open ? caT('Aktionen schließen') : caT('Aktionen'), this._escape(name || ''))}"><ha-icon icon="mdi:${open ? 'close' : 'dots-vertical'}"></ha-icon></button>`;
  }

  // Friends: other Home Assistants saved by invite code (v2.14.0)
  _inviteableFriends() {
    return (this._stations || []).filter((st) => st.friend_id && st.online !== false);
  }

  async _inviteFriendToConference() {
    const root = this.shadowRoot;
    const friends = this._inviteableFriends();
    if (!friends.length) return;
    const pick = await caDialog(root, {
      title: caT('Freund einladen'),
      message: caT('Bei deinem Freund klingelt es. Nimmt er an, ist er als Gast in dieser Konferenz dabei (höchstens drei Freunde).'),
      confirmText: caT('Einladen'),
      options: friends.map((st) => ({ value: st.friend_id, label: st.name })),
    });
    if (!pick || !this._isConference) return;
    const st = friends.find((f) => f.friend_id === pick);
    try {
      await this._hass.callWS({ type: 'chatassistant/conference/invite_friend', station_id: this._stationId, friend_id: pick });
      caToast(root, caT('Einladung an {0} ist raus.', st ? st.name : caT('deinen Freund')), 'success');
    } catch (err) {
      caToast(root, (err && err.message) || caT('Die Einladung hat nicht geklappt.'), 'error', 7000);
    }
  }

  async _onConferenceInvite(event, mirrored = false) {
    const root = this.shadowRoot;
    if (this._call || this._confInvite) return;
    // decline_friend also closes the invitation on other stations.
    if (!mirrored && this._rt && !this._rt.allowsIncoming('conference')) return;
    if (!mirrored && !this._isDnd && !this._quiet) this._playIncomingRing('call');
    const invite = { friend_id: event.friend_id, back: null, timer: null, event };
    this._confInvite = invite;
    const shown = caDialog(root, {
      title: caT('Einladung zur Konferenz'),
      message: caT('{0} ({1}) lädt dich in die {2} ein. Du bist dann mit Kamera und Mikrofon dabei.', event.inviter_name, event.friend_name, event.conference || caT('Hauskonferenz')),
      confirmText: caT('Beitreten'),
      cancelText: caT('Ablehnen'),
    });
    // caDialog opens in the active UI root (the dock on pages without a card),
    // so look for the backdrop there, not in the engine's own shadow root (v2.63.4)
    const dialogRoot = (this._uiRoot && this._uiRoot()) || root;
    const backs = dialogRoot.querySelectorAll('.ca-dialog-backdrop');
    invite.back = backs[backs.length - 1] || null;
    if (invite.back && this._rt?.tabs) {
      const actions = invite.back.querySelector('.ca-dialog-actions');
      actions.classList.add('ca-ring-dialog-actions');
      actions.insertAdjacentHTML('beforebegin', caRingNotificationButton(this._rt));
      caWireRingNotification(invite.back, this._rt);
    }
    if (invite.back && dialogRoot === this._rt?.dock?.shadowRoot) {
      const hint = document.createElement('p');
      hint.className = 'ring-audio-hint';
      hint.setAttribute('role', 'status');
      hint.textContent = caT('🔇 Tippen für Klingelton');
      invite.back.querySelector('.ca-dialog-actions').before(hint);
      this._rt.dock.updateRingAudioHint();
    }
    // The invite runs out after 90 s on both sides
    invite.timer = setTimeout(() => this._closeConferenceInvite(event.friend_id), 85000);
    if (!mirrored) this._rt?.tabs?.syncRing();
    const ok = await shown;
    clearTimeout(invite.timer);
    if (!mirrored) this._audioSynth.stop();
    if (this._confInvite === invite) this._confInvite = null;
    if (mirrored) {
      if (!invite.closed) this._rt?.tabs?.act(ok ? 'audio' : 'reject');
      return;
    }
    this._rt?.tabs?.syncRing();
    if (ok && !this._call) {
      this._startConference('hauskonferenz', { friend_id: event.friend_id, name: event.friend_name });
    } else if (!ok && !invite.closed) {
      // Declined here: the other devices stop ringing and the friend hears it (v2.18.1)
      this._hass.callWS({ type: 'chatassistant/conference/decline_friend', station_id: this._stationId, friend_id: event.friend_id }).catch(() => {});
    }
  }

  _closeConferenceInvite(friendId) {
    const invite = this._confInvite;
    if (!invite || invite.friend_id !== friendId) return;
    invite.closed = true;
    const cancel = invite.back && invite.back.querySelector('[data-act="cancel"]');
    if (cancel) {
      cancel.click();
      return;
    }
    // Dialog not found: at least stop ringing and accept the next invite
    clearTimeout(invite.timer);
    this._audioSynth.stop();
    if (this._confInvite === invite) this._confInvite = null;
  }

