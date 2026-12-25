  _roomFriends() {
    return (this._friendList || []).filter((f) => f.kind === 'room');
  }

  async _loadFriends() {
    if (!this._may('chat', 'calls')) return;
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/friends/list' });
      this._friendList = res.friends || [];
    } catch (err) {
      this._friendList = [];
    }
    if (!this._call && this._currentTab === 'stations') this._queueView();
  }

  _roomFriendHtml(f) {
    const active = this._roomId === f.room_id;
    const name = this._escape(f.name);
    let cls = 'offline';
    let text = caT('Tippe auf „Verbinden“');
    const ver = active ? this._roomVersionCompat() : null;
    const crit = Boolean(ver && ver.level === 'critical');
    if (active) {
      cls = this._roomPartnerOnline ? '' : (this._roomRelayBroken ? 'busy' : 'offline');
      text = this._roomPartnerOnline ? caT('Im Raum und bereit') : (this._roomRelayBroken ? caT('Vermittlung gestört') : caT('Wartet auf den Partner …'));
      if (crit) text = caT('Version passt nicht, Update nötig');
    }
    const actions = active ? `
      ${this._contactChatBtn('room_partner', f.name, { room: true, disabled: !this._roomPartnerOnline || !(this._roomClient && this._roomClient._partnerPublicKey) })}
      ${this._contactCallBtn('room_partner', f.name, 'audio', { room: true, disabled: crit })}
      ${this._contactCallBtn('room_partner', f.name, 'video', { room: true, disabled: crit })}`
      : `<button class="ca-icon-btn" data-room-connect="${this._escape(f.friend_id)}" title="${caT('Verbinden')}" aria-label="${caT('Mit {0} verbinden', name)}"><ha-icon icon="mdi:link-variant"></ha-icon></button>`;
    return `
      <div class="ca-row room">
        <div class="indicator ${cls}"></div>
        <div class="ca-row-main">
          <div class="ca-row-name">${name} <span class="room-pill"><ha-icon class="ca-i" icon="mdi:key-variant"></ha-icon> ${caT('Raum{0}', f.shared ? caT(' · gemeinsam') : '')}</span>${caVersionChip(ver)}</div>
          <div class="ca-row-sub${crit ? ' ca-ver-crit' : ''}">${text}</div>
        </div>
        <div class="ca-row-actions${this._rowMoreCls('rf_' + f.friend_id)}">${this._rowMoreBtn('rf_' + f.friend_id, f.name)}
          ${actions}
          <button class="ca-icon-btn" data-friend-menu="${this._escape(f.friend_id)}" title="${caT('Mehr')}" aria-label="${caT('Mehr zu {0}', name)}"><ha-icon icon="mdi:dots-vertical"></ha-icon></button>
        </div>
      </div>`;
  }

  _connectRoomFriend(friendId) {
    const f = this._roomFriends().find((x) => x.friend_id === friendId);
    if (!f || this._call) return;
    this._roomId = f.room_id;
    this._roomName = f.name;
    safeSetStorage('chatassistant_room_id', this._roomId);
    safeSetStorage('chatassistant_room_name', this._roomName);
    this._roomPartnerOnline = false;
    this._roomRelayBroken = false;
    this._initRoomClient();
    this._updateView();
  }

  async _saveRoomFriend() {
    const root = this.shadowRoot;
    const name = await caDialog(root, {
      title: caT('Als Freund speichern'),
      message: caT('Unter diesem Namen steht der Raum-Partner bei deinen Freunden. Später reicht ein Tipp zum Verbinden.'),
      confirmText: caT('Weiter'),
      input: { value: this._roomPartnerName || this._roomName || '' },
    });
    if (!name) return;
    const scope = await caDialog(root, {
      title: caT('Für wen?'),
      message: caT('Eigene Freunde siehst nur du, auf allen deinen Geräten. Gemeinsame Kontakte sehen alle im Haus.'),
      confirmText: caT('Speichern'),
      options: [
        { value: 'me', label: caT('Nur für mich') },
        { value: 'shared', label: caT('Gemeinsame Kontakte') },
      ],
    });
    if (!scope) return;
    try {
      await this._hass.callWS({ type: 'chatassistant/friends/add_room', room_id: this._roomId, name, shared: scope === 'shared' });
      this._roomName = name;
      safeSetStorage('chatassistant_room_name', name);
      caToast(root, caT('{0} ist jetzt dein Freund.', name), 'success');
      await this._loadFriends();
    } catch (err) {
      caToast(root, (err && err.message) || caT('Das hat nicht geklappt.'), 'error', 7000);
    }
  }

  _isContactMuted(targetId) {
    return this._isMutedTarget('contacts', targetId);
  }

  _isMutedTarget(kind, targetId) {
    const targets = this._userMutes?.[kind];
    if (!targetId || !targets || !Object.hasOwn(targets, targetId)) return false;
    const until = targets[targetId];
    return until === null || until === undefined || until > (Date.now() / 1000);
  }

  async _muteContactPrompt(targetId, displayName) {
    if (!this._hass || !targetId) return;
    const muted = this._isContactMuted(targetId);
    const options = [
      { value: '8h', label: caT('8 Stunden stummschalten') },
      { value: '1w', label: caT('1 Woche stummschalten') },
      { value: 'always', label: caT('Immer stummschalten') },
    ];
    if (muted) options.unshift({ value: 'off', label: caT('Stummschaltung aufheben') });
    const duration = await caDialog(this.shadowRoot, {
      title: caT('Kontakt „{0}“ stummschalten', displayName || targetId),
      message: caT('Stummgeschaltete Kontakte zeigen 🔕 in der Liste und klingeln ohne Klingelton/Push-Ton für dein Konto.'),
      confirmText: caT('Speichern'),
      options,
    });
    if (!duration) return;
    try {
      const mutes = await this._hass.callWS({
        type: 'chatassistant/mutes/set',
        kind: 'contacts',
        target: targetId,
        duration,
      });
      this._userMutes = mutes || this._userMutes;
      this._updateView();
      caToast(this.shadowRoot, duration === 'off' ? caT('Stummschaltung aufgehoben.') : caT('Kontakt stummgeschaltet.'), 'success', 3000);
    } catch (_err) {
      caToast(this.shadowRoot, caT('Stummschaltung konnte nicht gespeichert werden.'), 'error');
    }
  }

  _friendsHtml(friends) {
    // Only who may call can invite somebody.
    if (!friends.length && !this._may('calls')) return '';
    const roomRows = (this._may('calls') ? this._roomFriends() : []).map((f) => this._roomFriendHtml(f)).join('');
    const rows = roomRows + friends.map((s) => {
      const st = this._stationState(s);
      const ver = this._stationVersionCompat(s);
      const crit = Boolean(ver && ver.level === 'critical');
      const off = s.status !== 'idle' || !s.online || crit;
      const name = this._escape(s.name);
      const muted = this._isContactMuted(s.station_id);
      return `
        <div class="ca-row">
          <div class="indicator ${st.cls}"></div>
          <div class="ca-row-main">
            <div class="ca-row-name">${name}${muted ? ` <ha-icon class="ca-i" icon="mdi:bell-off-outline" title="${caT('Stummgeschaltet')}"></ha-icon>` : ''} <span class="remote-pill"><ha-icon class="ca-i" icon="mdi:${s.shared ? 'account-group' : 'account'}"></ha-icon> ${s.shared ? caT('Gemeinsam') : caT('Nur ich')}</span>${caVersionChip(ver)}</div>
            <div class="ca-row-sub${crit ? ' ca-ver-crit' : ''}">${crit ? caT('Version passt nicht, Update nötig') : st.text}</div>
          </div>
          <div class="ca-row-actions${this._rowMoreCls(s.station_id)}">${this._rowMoreBtn(s.station_id, s.name)}
            ${this._contactChatBtn(s.station_id, s.name, { disabled: !s.online })}
            ${this._contactCallBtn(s.station_id, s.name, 'audio', { disabled: off })}
            ${this._contactCallBtn(s.station_id, s.name, 'video', { disabled: off })}
            ${!this._may('calls') ? '' : `<button class="ca-icon-btn" data-friend-menu="${this._escape(s.friend_id)}" title="${caT('Mehr')}" aria-label="${caT('Mehr zu {0}', name)}"><ha-icon icon="mdi:dots-vertical"></ha-icon></button>`}
          </div>
        </div>`;
    }).join('');
    return `
      <div class="ca-section-title"><span>${caT('Freunde')}</span>${this._may('calls') ? `<button class="ca-link" id="btnAddFriend"><ha-icon class="ca-i" icon="mdi:account-plus-outline"></ha-icon> ${caT('Hinzufügen')}</button>` : ''}</div>
      <div class="ca-list">
        ${rows || `<div class="ca-empty"><ha-icon icon="mdi:account-heart-outline"></ha-icon>
          <div>${caT('Noch keine Freunde.')}</div>
          <small>${caT('Lade jemanden mit einem eigenen Home Assistant und ChatAssistant ein. Danach reicht ein Tipp zum Anrufen.')}</small></div>`}
      </div>`;
  }

  _openInviteLink() {
    if (!this.isConnected || !this._cardHass || this._isDockExpanded || !window.location.hash.startsWith('#ca_invite=')) return;
    const code = caInviteCode(window.location.href);
    if (!code) return;
    window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search);
    this._addFriend(code);
  }

  async _addFriend(invite = null) {
    const root = this._uiRoot();
    const what = invite ? 'accept' : await caDialog(root, {
      title: caT('Freund hinzufügen'),
      message: caT('Einer von euch erstellt einen Einladungscode, der andere gibt ihn ein. Der Code gilt 24 Stunden und nur einmal.'),
      confirmText: caT('Weiter'),
      options: [
        { value: 'invite', label: caT('Einladungscode erstellen') },
        { value: 'accept', label: caT('Einladungscode eingeben') },
        { value: 'scan', label: caT('QR-Code scannen') },
      ],
    });
    if (!what) return;
    let code;
    if (what !== 'invite') {
      const value = what === 'scan' ? await caScanQr(root) : await caDialog(root, {
        title: invite ? caT('Einladung annehmen') : caT('Einladungscode eingeben'),
        confirmText: caT('Weiter'),
        input: { value: invite, label: caT('Einladungscode'), placeholder: caT('CAF2.… (oder CAF1.…)') },
      });
      if (!value) return;
      code = caInviteCode(value);
      if (!code) {
        caToast(root, caT('Ungültiger Einladungscode.'), 'error');
        return;
      }
    }
    const scope = await caDialog(root, {
      title: caT('Für wen?'),
      message: caT('Eigene Freunde siehst nur du, auf allen deinen Geräten. Gemeinsame Kontakte sehen alle im Haus.'),
      confirmText: caT('Weiter'),
      options: [
        { value: 'me', label: caT('Nur für mich') },
        { value: 'shared', label: caT('Gemeinsame Kontakte') },
      ],
    });
    if (!scope) return;
    const shared = scope === 'shared';
    try {
      if (what === 'invite') {
        const res = await this._hass.callWS({ type: 'chatassistant/friends/invite', shared, card_path: window.location.pathname });
        const pinHint = res.pin ? caT('\n\nEinmal-PIN (am besten getrennt mitteilen): {0}', res.pin) : '';
        const copy = await caDialog(root, {
          title: caT('Einladungscode'),
          message: (res.qr
            ? caT('Dein Freund scannt den QR-Code in seiner eigenen Karte unter Freunde → Hinzufügen. Ist eine externe HA-URL eingerichtet, ist sie im QR-Code sichtbar. Alternativ kannst du den Code kopieren und verschicken.')
            : caT('Schick diesen Code deinem Freund (z. B. per Messenger). Er gibt ihn in seiner ChatAssistant-Karte unter Freunde → Hinzufügen → „Einladungscode eingeben“ ein.')) + pinHint,
          image: res.qr && res.qr.startsWith('data:image/svg+xml') ? res.qr : null,
          pre: res.code,
          confirmText: caT('Code kopieren'),
          cancelText: caT('Schließen'),
        });
        if (copy) await caCopy(root, res.code, caT('Einladungscode'));
      } else {
        let pin;
        if (code.startsWith('CAF2.')) {
          pin = await caDialog(root, {
            title: caT('Einmal-PIN eingeben'),
            message: caT('Dieser Einladungscode schützt die Verbindungsadresse. Gib die 12-stellige PIN deines Freundes ein. Ältere PINs haben 6 Stellen.'),
            confirmText: caT('Freund speichern'),
            input: {
              label: caT('Einmal-PIN eingeben'),
              placeholder: caT('12-stellige PIN'),
              maxLength: 12, required: true, pattern: /^\d{6}(?:\d{6})?$/,
            },
          });
          if (!pin) return;
        }
        const res = await this._hass.callWS({ type: 'chatassistant/friends/accept', code, shared, ...(pin ? { pin } : {}) });
        caToast(root, caT('{0} ist jetzt dein Freund.', res.friend.name), 'success');
      }
    } catch (err) {
      caToast(root, (err && err.message) || caT('Das hat nicht geklappt.'), 'error', 7000);
    }
  }

  async _friendMenu(friendId) {
    const root = this.shadowRoot;
    const room = this._roomFriends().find((f) => f.friend_id === friendId);
    const st = this._stations.find((s) => s.friend_id === friendId) || (room && { name: room.name, device_name: room.name, shared: room.shared });
    if (!st) return;
    const options = [{ value: 'rename', label: caT('Umbenennen') }];
    if (!room && !st.shared) options.push({ value: 'share', label: caT('In gemeinsame Kontakte verschieben') });
    if (!room) options.push({ value: 'visibility', label: caT('Online-Status für diesen Freund') });
    if (st.station_id || (!room && friendId)) options.push({ value: 'mute', label: caT('🔕 Stummschalten / Benachrichtigungen') });
    options.push({ value: 'remove', label: caT('Entfernen') });
    const act = await caDialog(root, { title: st.name, confirmText: caT('Weiter'), options });
    if (!act) return;
    try {
      if (act === 'rename') {
        const name = await caDialog(root, { title: caT('Umbenennen'), confirmText: caT('Speichern'), input: { value: st.device_name || st.name } });
        if (name) await this._hass.callWS({ type: 'chatassistant/friends/update', friend_id: friendId, name });
      } else if (act === 'share') {
        if (await caDialog(root, { title: caT('Gemeinsam nutzen?'), message: caT('{0} sehen dann alle im Haus, und Anrufe klingeln überall. Zurück geht es nicht.', st.name), confirmText: caT('Verschieben') })) {
          await this._hass.callWS({ type: 'chatassistant/friends/update', friend_id: friendId, shared: true });
        }
      } else if (act === 'visibility') {
        const vis = await caDialog(root, {
          title: caT('Sichtbarkeit für {0}', st.name),
          message: caT('Lege fest, ob dieser Freund deinen Online-Status sehen darf.'),
          options: [
            { value: 'follow_hub', label: caT('Wie Haus-Einstellung (Standard)') },
            { value: 'hide', label: caT('👻 Online-Status immer verbergen') },
            { value: 'allow', label: caT('🟢 Immer erlauben (außer bei global Unsichtbar)') },
          ],
          confirmText: caT('Speichern'),
        });
        if (vis) {
          await this._hass.callWS({ type: 'chatassistant/friends/update', friend_id: friendId, visibility: vis });
          caToast(root, caT('Sichtbarkeit gespeichert.'), 'success');
        }
      } else if (act === 'mute') {
        const target = st.station_id || `friend_${friendId}`;
        await this._muteContactPrompt(target, st.name);
      } else if (act === 'remove') {
        const msg = room
          ? caT('{0} wird aus deinen Freunden gelöscht. Der Raum-Code bleibt auf diesem Gerät, bis du den Raum verlässt.', st.name)
          : caT('{0} wird hier und beim anderen Home Assistant gelöscht. Für neue Anrufe braucht ihr wieder einen Einladungscode.', st.name);
        if (await caDialog(root, { title: caT('Freund entfernen?'), message: msg, confirmText: caT('Entfernen'), danger: true })) {
          await this._hass.callWS({ type: 'chatassistant/friends/remove', friend_id: friendId });
        }
      }
    } catch (err) {
      caToast(root, (err && err.message) || caT('Das hat nicht geklappt.'), 'error', 7000);
    }
  }

