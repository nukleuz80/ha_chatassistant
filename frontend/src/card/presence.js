  async _toggleDnd() {
    if (this._isDnd) {
      this._setDnd(false);
      return;
    }
    const pick = await caDialog(this.shadowRoot, {
      title: caT('Nicht stören'),
      message: caT('Wie lange? Anrufe erreichen dieses Gerät dann nicht, Rundrufe überspringen es.'),
      options: CA_QUIET_CHOICES,
      confirmText: caT('Einschalten'),
    });
    if (!pick) return;
    this._setDnd(true, caQuietUntil(pick));
  }

  _setDnd(on, until = null) {
    this._isDnd = !!on;
    this._dndUntil = on ? until : null;
    safeSetStorage(`chatassistant_dnd_${this._stationId}`, this._isDnd ? 'true' : 'false');
    safeSetStorage(`chatassistant_dnd_until_${this._stationId}`, this._dndUntil ? String(this._dndUntil) : '0');
    if (this._signaling) {
      this._signaling.setDnd(this._isDnd);
    }
    this._armDndTimer();
    this._renderHeaderBadges();
    this._updateView();
  }

  // Do not disturb with a duration ends by itself, also after a reload
  _armDndTimer() {
    clearTimeout(this._dndTimer);
    this._dndTimer = null;
    if (!this._isDnd || !this._dndUntil) return;
    const left = this._dndUntil - Date.now();
    if (left <= 0) {
      // Not via _setDnd here: the card may not be drawn yet
      this._isDnd = false;
      this._dndUntil = null;
      safeSetStorage(`chatassistant_dnd_${this._stationId}`, 'false');
      safeSetStorage(`chatassistant_dnd_until_${this._stationId}`, '0');
      if (this._signaling) this._signaling.setDnd(false);
      if (this._rendered) {
        this._renderHeaderBadges();
        this._updateView();
      }
      return;
    }
    // setTimeout overflows past ~24.8 days; check again then
    this._dndTimer = setTimeout(() => this._armDndTimer(), Math.min(left + 200, 2147483000));
  }

  // Quiet mode lives in Home Assistant (switch, service), the list tells us
  _takeQuiet(mine) {
    this._quiet = !!(mine && mine.quiet);
    this._quietUntil = mine && mine.quiet_until ? mine.quiet_until * 1000 : null;
    this._presence = (mine && mine.presence) || 'online';
    this._presenceUntil = mine && mine.presence_until ? mine.presence_until * 1000 : null;
  }

  _presenceLabel(mode) {
    return ({
      online: caT('Online (erreichbar)'),
      away: caT('Abwesend (Away)'),
      dnd: caT('Nicht stören'),
      invisible: caT('Unsichtbar (Online-Status verborgen)'),
    })[mode] || caT('Online');
  }

  _presenceIcon(mode) {
    return ({
      online: 'mdi:account-check-outline',
      away: 'mdi:account-clock-outline',
      dnd: 'mdi:bell-sleep',
      invisible: 'mdi:account-off-outline',
    })[mode] || 'mdi:account-check-outline';
  }

  async _changePresence(scope = 'station') {
    const current = scope === 'hub' ? this._hubPresence : this._presence;
    const picked = await caDialog(this.shadowRoot, {
      title: scope === 'hub' ? caT('Präsenzstatus (Gesamtes Zuhause)') : caT('Präsenzstatus (Dieses Gerät)'),
      message: caT('Aktuell: {0}. „Unsichtbar“ verbirgt den Online-Status vor Freunden und lehnt eingehende Anrufe ab.', this._presenceLabel(current)),
      options: [
        { value: 'online', label: caT('🟢 Online (erreichbar)') },
        { value: 'away', label: caT('🟡 Abwesend (Away)') },
        { value: 'dnd', label: caT('🌙 Nicht stören') },
        { value: 'invisible', label: caT('👻 Online-Status verbergen (keine Anrufe)') },
      ],
      confirmText: caT('Weiter'),
    });
    if (!picked) return;
    let duration = 'always';
    if (picked !== 'online') {
      duration = await caDialog(this.shadowRoot, {
        title: caT('Wie lange?'),
        options: CA_QUIET_CHOICES,
        confirmText: caT('Übernehmen'),
      });
      if (!duration) return;
    }
    try {
      const payload = { type: 'chatassistant/set_presence', presence: picked, duration };
      if (scope !== 'hub') payload.station_id = this._stationId;
      const res = await this._hass.callWS(payload);
      if (scope === 'hub') {
        this._hubPresence = res.presence || picked;
        this._hubPresenceUntil = res.until ? res.until * 1000 : null;
      } else {
        this._presence = res.presence || picked;
        this._presenceUntil = res.until ? res.until * 1000 : null;
      }
      this._renderHeaderBadges();
      this._updateView();
    } catch (err) {
      caToast(this.shadowRoot, (err && err.message) || caT('Präsenzstatus konnte nicht geändert werden.'), 'error');
    }
  }

  async _toggleQuiet() {
    let duration = 'off';
    if (!this._quiet) {
      duration = await caDialog(this.shadowRoot, {
        title: caT('Lautlos'),
        message: caT('Wie lange? Anrufe kommen weiter an, aber ohne Klingelton, Echo-Ansage und Push-Ton.'),
        options: CA_QUIET_CHOICES,
        confirmText: caT('Einschalten'),
      });
      if (!duration) return;
    }
    try {
      const res = await this._hass.callWS({ type: 'chatassistant/set_quiet', station_id: this._stationId, duration });
      this._takeQuiet({ quiet: res.quiet, quiet_until: res.quiet_until });
      this._updateView();
    } catch (err) {
      caToast(this.shadowRoot, (err && err.message) || caT('Lautlos ließ sich nicht umschalten.'), 'error');
    }
  }

  // Generated names get a number when another station already uses the
  // name; of two new stations only the one with the larger id gives way
  _ensureUniqueName() {
    if (!this._stationNameAuto || this._isRenaming) return;
    const devName = (st) => (st.device_name || st.name || '').toLowerCase();
    const taken = new Set((this._stations || []).map(devName));
    const clash = (this._stations || []).some((st) =>
      devName(st) === this._stationName.toLowerCase() && st.station_id < this._stationId);
    if (!clash) return;
    const base = this._stationName.replace(/ \d+$/, '');
    let n = 2;
    while (taken.has(`${base} ${n}`.toLowerCase())) n += 1;
    this._applyStationName(`${base} ${n}`, false);
  }

  _restoreStationName(manualName) {
    if (manualName) {
      this._applyStationName(manualName, true, 'server');
    } else if (manualName === null && this._stationNameManual) {
      // Import a browser-only choice from an older card, unless another tab reset it.
      const saved = caStationIdentity();
      if (saved._stationNameManual && saved._stationName === this._stationName) {
        this._applyStationName(this._stationName, true);
      }
    }
  }

  _applyStationName(name, manual, source = 'local') {
    this._stationName = name;
    this._stationNameAuto = !manual;
    this._stationNameManual = manual;
    safeSetStorage('chatassistant_station_name', name);
    safeSetStorage('chatassistant_station_name_auto', manual ? '' : '1');
    safeSetStorage('chatassistant_station_name_manual', manual ? '1' : '');
    const tabs = this._rt?.tabs;
    if (source !== 'tab') tabs?.post('station-name', { name, manual });
    if (source !== 'server' && (!tabs || tabs.leader) && this._signaling) {
      this._signaling.rename(name, manual).catch((err) =>
        console.warn('[ChatAssistant] Rename failed:', err));
    }
    this._renderHeaderBadges();
  }

  // Tap the name chip: edit it in place
  _startRename() {
    const badge = this.shadowRoot.getElementById('stationBadge');
    if (!badge || this._isRenaming) return;
    this._isRenaming = true;
    // A sibling, not inside the button: iOS does not focus inputs in buttons
    const box = document.createElement('div');
    box.className = 'station-rename';
    badge.style.display = 'none';
    badge.insertAdjacentElement('afterend', box);
    box.innerHTML = `<input id="stationNameInput" class="station-name-input" maxlength="40"
      aria-label="${caT('Name dieses Geräts')}" value="${this._escape(this._stationName)}">
      <button id="stationNameSave" class="station-name-save" aria-label="${caT('Name speichern')}"><ha-icon icon="mdi:check"></ha-icon></button>`;
    const input = this.shadowRoot.getElementById('stationNameInput');
    const finish = (save) => {
      if (!this._isRenaming) return;
      this._isRenaming = false;
      const name = (input.value || '').trim().slice(0, 40);
      box.remove();
      badge.style.display = '';
      if (save && !name) {
        this._applyStationName(caDeviceName(), false);
      } else if (save && name !== this._stationName) {
        this._applyStationName(name, true);
      } else {
        this._renderHeaderBadges();
      }
    };
    input.onkeydown = (ev) => {
      if (ev.key === 'Enter') finish(true);
      else if (ev.key === 'Escape') finish(false);
    };
    input.onblur = () => setTimeout(() => finish(Boolean(input.value.trim())), 150);
    input.onclick = (ev) => ev.stopPropagation();
    const save = box.querySelector('#stationNameSave');
    save.onmousedown = (ev) => ev.preventDefault();
    save.onclick = (ev) => { ev.stopPropagation(); finish(true); };
    input.focus();
    input.select();
  }

  // Own name as the others see it, e.g. "iPhone (Alex)"; until the server
  // confirms a rename, the label still carries the old name (v2.13.2)
  _shownName() {
    const label = this._myLabel || '';
    return label && label.startsWith(this._stationName) ? label : this._stationName;
  }

  _renderHeaderBadges() {
    if (this._broadcastSync('_renderHeaderBadges')) return;
    if (!this.shadowRoot) return;
    const badgeEl = this.shadowRoot.getElementById('stationBadge');
    if (badgeEl) badgeEl.setAttribute('aria-label', caT('Name dieses Geräts: {0}, antippen zum Ändern', this._stationName));
    if (badgeEl) {
      badgeEl.innerHTML = '<ha-icon class="ca-i" icon="mdi:map-marker-outline"></ha-icon>';
      badgeEl.title = caT('Name dieses Geräts ändern: {0}', this._stationName);
    }
    const dndBtn = this.shadowRoot.getElementById('btnToggleDnd');
    if (dndBtn) {
      const dndText = this._isDnd ? caT('Nicht stören an') : caT('Nicht stören aus');
      dndBtn.innerHTML = `<ha-icon icon="mdi:${this._isDnd ? 'bell-sleep' : 'bell-ring-outline'}"></ha-icon>`;
      dndBtn.setAttribute('aria-label', dndText);
      dndBtn.title = dndText;
      dndBtn.className = `chip-btn header-icon-btn ${this._isDnd ? 'dnd-active' : ''}`;
    }
    const collapseBtn = this.shadowRoot.getElementById('btnCollapseTile');
    if (collapseBtn) {
      collapseBtn.hidden = !(this._layout === 'tile' && (this._isTileExpanded || (this._call && !this._tileCollapsedInCall)));
      collapseBtn.onclick = () => {
        this._isTileExpanded = false;
        if (this._call) this._tileCollapsedInCall = true;
        this._rendered = false;
        this._render();
        if (this._rt) this._rt.syncDock(true);
      };
    }
  }

